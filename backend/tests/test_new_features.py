from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import init_db
from app.main import app

DEMO_JSON_PATH = Path(__file__).resolve().parents[2] / "demo_data" / "synthetic_scholarships.json"


@pytest.fixture()
def demo_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "feature_test.db"
    monkeypatch.setenv("SCHOLARTRACE_DB_PATH", str(db_file))
    init_db(db_file)
    dataset = json.loads(DEMO_JSON_PATH.read_text(encoding="utf-8"))
    with TestClient(app) as tc:
        r = tc.post(
            "/api/import",
            files={"dataset_file": ("synthetic_scholarships.json", json.dumps(dataset).encode("utf-8"), "application/json")},
            data={"auto_analyze": "true"},
        )
        assert r.status_code == 200, r.text
        yield tc, db_file


def _db_snapshot(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(str(db_path))
    try:
        tables = [
            "scholarships",
            "office_records",
            "messages",
            "field_edits",
            "analysis_runs",
            "field_states",
            "correction_groups",
            "correction_group_members",
            "correction_notes",
            "review_cases",
            "audit_logs",
        ]
        snap = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        snap["active_notes"] = conn.execute("SELECT COUNT(*) FROM correction_notes WHERE status='ACTIVE'").fetchone()[0]
        snap["withdrawn_notes"] = conn.execute("SELECT COUNT(*) FROM correction_notes WHERE status='WITHDRAWN'").fetchone()[0]
        snap["active_offices"] = conn.execute("SELECT COUNT(*) FROM office_records WHERE is_active=1").fetchone()[0]
        return snap
    finally:
        conn.close()


def test_dashboard_cards_and_drilldown_sync(demo_client):
    client, _db = demo_client
    summary = client.get("/api/scholarships").json()
    totals = summary["totals"]
    msgs = client.get("/api/messages").json()
    invalid_msgs = client.get("/api/messages?structural_status=REQUIRES_REVIEW").json()
    ov = client.get("/api/overview/details").json()

    assert totals["scholarships"] == len(summary["scholarships"]) == 5
    assert totals["messages"] == msgs["total"] == 40
    assert totals["invalid_chains"] == invalid_msgs["total"] == len(ov["invalid_messages"]) == 8
    assert totals["review_cases"] == len(ov["review_cases"]) == 5
    assert totals["active_correction_notes"] == 9
    assert totals["active_unknown_clarifications"] == 2
    assert len(ov["active_notes"]) == 11
    assert len(ov["withdrawn_notes"]) == 0
    assert sum(len(d["affected_message_ids"]) for d in ov["incorrect_disputes"]) == totals["incorrect_fields"] == 17
    assert sum(len(u["affected_message_ids"]) for u in ov["unknown_items"]) == totals["unknown_fields"] == 6


def test_explain_incorrect_vs_unknown(demo_client):
    client, _db = demo_client

    inc = client.get(
        "/api/disputes/DEMO-SCH-01/explain",
        params={"group_key": "DEMO-SCH-01|fee|S1-E2-FEE"},
    )
    assert inc.status_code == 200, inc.text
    ib = inc.json()
    assert ib["status"] == "INCORRECT"
    assert ib["official_value"] == "5000"
    assert ib["effective_value"] == "6000"
    assert ib["originating_message_id"] == "S1-M2"
    assert ib["originating_edit_id"] == "S1-E2-FEE"
    assert ib["affected_message_ids"] == ["S1-M2", "S1-M3"]
    assert [p["message_id"] for p in ib["parent_child_path"]] == ["S1-M0", "S1-M1", "S1-M2"]
    assert ib["associated_note"]["status"] == "ACTIVE"
    assert len(ib["timeline"]) >= 4

    unk = client.get(
        "/api/disputes/DEMO-SCH-02/explain",
        params={"group_key": "DEMO-SCH-02|deadline|S2-E4-DL"},
    )
    assert unk.status_code == 200, unk.text
    ub = unk.json()
    assert ub["status"] == "UNKNOWN"
    assert ub["effective_value"] is None
    assert ub["originating_message_id"] == "S2-M4"
    assert ub["affected_message_ids"] == ["S2-M4", "S2-M5", "S2-M6", "S2-M7"]
    assert "UNKNOWN" in ub["explanation"]
    assert "NOT INCORRECT" in ub["explanation"]
    assert ub["associated_note"]["note_category"] == "UNKNOWN_CLARIFICATION"

    missing = client.get("/api/disputes/DEMO-SCH-01/explain", params={"group_key": "NO-SUCH-KEY"})
    assert missing.status_code == 404


def test_office_update_preview_readonly_and_matches_actual(demo_client):
    client, db_file = demo_client
    before_snap = _db_snapshot(db_file)
    audit_before = client.get("/api/audit/DEMO-SCH-05").json()

    payload = {
        "scholarship_id": "DEMO-SCH-05",
        "official_fee": "2000",
        "official_deadline": "2026-10-20",
        "reason": "Preview test circular",
        "actor": "Tester",
    }
    prev = client.post("/api/office-update/preview", json=payload)
    assert prev.status_code == 200, prev.text
    pb = prev.json()
    assert pb["read_only_preview"] is True

    # STRICT READ-ONLY GUARANTEE: database counts & audit logs completely unchanged!
    after_preview_snap = _db_snapshot(db_file)
    audit_after_preview = client.get("/api/audit/DEMO-SCH-05").json()
    assert after_preview_snap == before_snap
    assert audit_after_preview == audit_before

    # Now commit the actual update and verify EXACT equality with preview
    act = client.post("/api/office-update", json=payload)
    assert act.status_code == 200, act.text
    ab = act.json()

    assert pb["recalculation_summary"] == ab["recalculation_summary"]
    assert [w["group_key"] for w in pb["notes_expected_to_withdraw"]] == [w["group_key"] for w in ab["withdrawn_notes"]]
    assert pb["changed_decisions"] == ab["changed_decisions"]
    assert [g["group_key"] for g in pb["new_incorrect_groups_expected"]] == ["DEMO-SCH-05|fee|S5-E0-FEE"]

    # After actual commit, withdrawn history drilldown contains the withdrawn note!
    ov_after = client.get("/api/overview/details").json()
    assert len(ov_after["withdrawn_notes"]) == 1
    assert ov_after["withdrawn_notes"][0]["group_key"] == "DEMO-SCH-05|fee|S5-E1-FEE"

    # No-op preview returns 422 cleanly
    noop = client.post("/api/office-update/preview", json=payload)
    assert noop.status_code == 422


def test_evidence_report_json_and_csv(demo_client):
    client, _db = demo_client
    client.post(
        "/api/office-update",
        json={"scholarship_id": "DEMO-SCH-05", "official_fee": "2000", "reason": "Evidence report update"},
    )
    rj = client.get("/api/evidence-report/DEMO-SCH-05?format=json")
    assert rj.status_code == 200, rj.text
    body = rj.json()
    assert body["project_name"] == "SCHOLARTRACE"
    assert "NOT legally certified" in body["disclaimer"]
    assert body["scholarship_id"] == "DEMO-SCH-05"
    assert body["active_official_record"]["version"] == 2
    assert len(body["withdrawn_correction_notes"]) == 1
    assert len(body["active_correction_notes"]) == 2
    assert len(body["office_update_history"]) == 2
    assert len(body["audit_events"]) >= 5

    rc = client.get("/api/evidence-report/DEMO-SCH-05?format=csv")
    assert rc.status_code == 200, rc.text
    assert "NOT_LEGALLY_CERTIFIED" in rc.text
    assert "WITHDRAWN_NOTE" in rc.text
    assert "OFFICE_VERSION" in rc.text
    assert "AUDIT_EVENT" in rc.text
