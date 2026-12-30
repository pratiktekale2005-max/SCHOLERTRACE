from __future__ import annotations

import json
import random
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.engine import (
    DEFAULT_NOOP_PRESERVES_ORIGIN,
    compute_field_states,
    detect_discrepancies,
    group_and_generate_notes,
    run_full_analysis,
    validate_and_normalize,
)
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_scholartrace.db"
    monkeypatch.setenv("SCHOLARTRACE_DB_PATH", str(db_file))
    init_db(db_file)
    with TestClient(app) as tc:
        yield tc


def _office(sch_id: str = "SCH-1", fee: str | int = 5000, deadline: str = "2026-06-30", name: str = "Unit Test Scholarship"):
    return {"scholarship_id": sch_id, "name": name, "official_fee": fee, "official_deadline": deadline}


def _msg(msg_id: str, sch_id: str = "SCH-1", parent_id: str | None = None, edits: list[dict] | None = None):
    return {
        "message_id": msg_id,
        "scholarship_id": sch_id,
        "parent_message_id": parent_id,
        "edits": edits or [],
    }


def _set(field: str, value: str | int, edit_id: str | None = None):
    d = {"field_name": field, "operation": "SET", "value": value}
    if edit_id:
        d["edit_id"] = edit_id
    return d


def _del(field: str, edit_id: str | None = None):
    d = {"field_name": field, "operation": "DELETE"}
    if edit_id:
        d["edit_id"] = edit_id
    return d


def _import_and_analyze(client: TestClient, offices: list[dict], messages: list[dict]):
    r = client.post("/api/import", json={"office_records": offices, "messages": messages, "auto_analyze": True})
    assert r.status_code == 200, r.text
    return r.json()


# T-01: Correct original message
def test_t01_correct_original_message(client: TestClient):
    res = _import_and_analyze(
        client,
        [_office()],
        [_msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")])],
    )
    counts = res["analysis"]["counts"]
    assert counts["correct_fields"] == 2
    assert counts["incorrect_fields"] == 0
    assert counts["unknown_fields"] == 0
    assert counts["active_correction_notes"] == 0
    assert counts["active_unknown_clarifications"] == 0


# T-02, T-03, T-04: Independent fee/deadline errors
def test_t02_t03_t04_independent_fields(client: TestClient):
    _import_and_analyze(
        client,
        [_office()],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M1", parent_id="M0", edits=[_set("fee", 6000)]),
            _msg("M2", parent_id="M0", edits=[_set("deadline", "2026-07-15")]),
            _msg("M3", parent_id="M0", edits=[_set("fee", 7000), _set("deadline", "2026-08-01")]),
        ],
    )
    disputes = client.get("/api/disputes/SCH-1").json()
    inc = disputes["incorrect_disputes"]
    assert len(inc) == 4  # M1:fee, M2:deadline, M3:fee, M3:deadline
    assert len(disputes["unknown_items"]) == 0
    corr = client.get("/api/corrections/SCH-1").json()
    assert corr["summary"]["active_incorrect_notes"] == 4
    assert corr["summary"]["active_unknown_clarifications"] == 0


# T-05 & T-06: Omitted fee/deadline inherit value AND originating edit
def test_t05_t06_omitted_inheritance_and_grouping(client: TestClient):
    _import_and_analyze(
        client,
        [_office()],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M1", parent_id="M0", edits=[_set("fee", 6000)]),
            _msg("M2", parent_id="M1", edits=[_set("deadline", "2026-07-01")]),
            _msg("M3", parent_id="M2", edits=[]),
        ],
    )
    disputes = client.get("/api/disputes/SCH-1").json()["incorrect_disputes"]
    by_origin = {d["originating_edit_id"]: d for d in disputes}
    assert by_origin["M1:fee"]["affected_message_ids"] == ["M1", "M2", "M3"]
    assert by_origin["M2:deadline"]["affected_message_ids"] == ["M2", "M3"]
    assert len(disputes) == 2


# T-07 & T-08: Explicit DELETE -> UNKNOWN (never INCORRECT)
def test_t07_t08_explicit_deletion_unknown_separate(client: TestClient):
    _import_and_analyze(
        client,
        [_office()],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M1", parent_id="M0", edits=[_del("fee")]),
            _msg("M2", parent_id="M1", edits=[]),
            _msg("M3", parent_id="M0", edits=[_del("deadline")]),
            _msg("M4", parent_id="M3", edits=[]),
        ],
    )
    disputes = client.get("/api/disputes/SCH-1").json()
    assert disputes["incorrect_disputes"] == []
    unk = {u["originating_edit_id"]: u for u in disputes["unknown_items"]}
    assert unk["M1:fee"]["affected_message_ids"] == ["M1", "M2"]
    assert unk["M3:deadline"]["affected_message_ids"] == ["M3", "M4"]

    corr = client.get("/api/corrections/SCH-1").json()
    assert corr["summary"]["active_incorrect_notes"] == 0
    assert corr["summary"]["active_unknown_clarifications"] == 2


# T-09 & T-10: Correct restoration closes branch; later wrong edit creates new group
def test_t09_t10_restoration_and_repeated_incorrect_edit(client: TestClient):
    _import_and_analyze(
        client,
        [_office()],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M1", parent_id="M0", edits=[_set("fee", 6000)]),
            _msg("M2", parent_id="M1", edits=[]),
            _msg("M3", parent_id="M2", edits=[_set("fee", 5000)]),  # restoration!
            _msg("M4", parent_id="M3", edits=[]),
            _msg("M5", parent_id="M4", edits=[_set("fee", 6500)]),  # new wrong edit!
        ],
    )
    disputes = client.get("/api/disputes/SCH-1").json()["incorrect_disputes"]
    by_origin = {d["originating_edit_id"]: d for d in disputes}
    assert set(by_origin.keys()) == {"M1:fee", "M5:fee"}
    assert by_origin["M1:fee"]["affected_message_ids"] == ["M1", "M2"]
    assert by_origin["M5:fee"]["affected_message_ids"] == ["M5"]

    tree = client.get("/api/tree/SCH-1").json()
    nodes = {n["message_id"]: n for n in tree["nodes"]}
    assert nodes["M3"]["fields"]["fee"]["evaluation_status"] == "CORRECT"
    assert nodes["M4"]["fields"]["fee"]["evaluation_status"] == "CORRECT"


# T-11: Multiple branches stay isolated
def test_t11_multiple_branches(client: TestClient):
    _import_and_analyze(
        client,
        [_office()],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("A1", parent_id="M0", edits=[_set("fee", 6000)]),
            _msg("A2", parent_id="A1"),
            _msg("B1", parent_id="M0", edits=[_set("fee", 7000)]),
            _msg("B2", parent_id="B1"),
            _msg("C1", parent_id="M0"),
        ],
    )
    inc = client.get("/api/disputes/SCH-1").json()["incorrect_disputes"]
    assert len(inc) == 2
    by_origin = {d["originating_edit_id"]: d["affected_message_ids"] for d in inc}
    assert by_origin == {"A1:fee": ["A1", "A2"], "B1:fee": ["B1", "B2"]}


# T-12, T-13, T-16: Missing parent, cycles, self-loop, cross-scholarship isolated while valid trees run
def test_t12_t13_t16_broken_circular_and_cross_scholarship(client: TestClient):
    _import_and_analyze(
        client,
        [_office("SCH-1"), _office("SCH-2", fee=2000, deadline="2026-09-01")],
        [
            # Valid tree SCH-1
            _msg("M0", "SCH-1", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M1", "SCH-1", parent_id="M0", edits=[_set("fee", 5500)]),
            # Missing parent + child
            _msg("O1", "SCH-1", parent_id="MISSING_X"),
            _msg("O2", "SCH-1", parent_id="O1"),
            # Cycle + descendant of cycle
            _msg("C1", "SCH-1", parent_id="C2"),
            _msg("C2", "SCH-1", parent_id="C1"),
            _msg("C3", "SCH-1", parent_id="C2"),
            # Self-loop
            _msg("S1", "SCH-1", parent_id="S1"),
            # Valid tree SCH-2 + cross-scholarship link
            _msg("R0", "SCH-2", edits=[_set("fee", 2000), _set("deadline", "2026-09-01")]),
            _msg("X1", "SCH-2", parent_id="M0"),
            _msg("X2", "SCH-2", parent_id="X1"),
        ],
    )
    d1 = client.get("/api/disputes/SCH-1").json()
    assert len(d1["incorrect_disputes"]) == 1
    assert d1["incorrect_disputes"][0]["affected_message_ids"] == ["M1"]
    rev_types_1 = {r["case_type"] for r in d1["requires_review"]}
    assert "MISSING_PARENT" in rev_types_1
    assert "CIRCULAR_CHAIN" in rev_types_1
    assert "SELF_LOOP" in rev_types_1

    d2 = client.get("/api/disputes/SCH-2").json()
    assert d2["incorrect_disputes"] == []
    assert any(r["case_type"] == "CROSS_SCHOLARSHIP_PARENT" and r["affected_message_ids"] == ["X1", "X2"] for r in d2["requires_review"])


# T-14 & T-15: Identical duplicate vs conflicting duplicate quarantine
def test_t14_t15_duplicates(client: TestClient):
    res = _import_and_analyze(
        client,
        [_office()],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),  # identical dup
            _msg("M5", parent_id="M0", edits=[_set("fee", 6000)]),
            _msg("M5", parent_id="M0", edits=[_set("fee", 7000)]),  # conflicting dup
            _msg("M6", parent_id="M5"),  # child of quarantined parent
        ],
    )
    assert res["import_summary"]["duplicate_identical_warnings"] == 1
    assert res["import_summary"]["conflicting_duplicate_review_cases"] == 1
    d = client.get("/api/disputes/SCH-1").json()
    case_types = {r["case_type"] for r in d["requires_review"]}
    assert "CONFLICTING_DUPLICATE_ID" in case_types
    assert "PARENT_QUARANTINED" in case_types


# T-17, T-18, T-19: Office fee update, deadline update, multiple updates (v1 -> v2 -> v3)
def test_t17_t18_t19_office_updates_and_withdrawals(client: TestClient):
    _import_and_analyze(
        client,
        [_office("SCH-1", fee=5000, deadline="2026-06-30")],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M1", parent_id="M0", edits=[_set("fee", 6000)]),
            _msg("M2", parent_id="M1"),
            _msg("M3", parent_id="M0", edits=[_set("deadline", "2026-07-31")]),
        ],
    )
    # v1 -> v2: fee changes 5000 -> 6000 (deadline unchanged)
    u2 = client.post(
        "/api/office-update",
        json={"scholarship_id": "SCH-1", "official_fee": 6000, "reason": "Revised fee circular #2"},
    )
    assert u2.status_code == 200, u2.text
    body2 = u2.json()
    assert body2["previous_version"]["version"] == 1
    assert body2["new_version"]["version"] == 2
    assert body2["recalculation_summary"]["notes_withdrawn"] == 1
    assert body2["withdrawn_notes"][0]["group_key"] == "SCH-1|fee|M1:fee"
    assert body2["recalculation_summary"]["notes_kept_active"] == 1  # M3:deadline kept!

    # v2 -> v3: deadline changes 2026-06-30 -> 2026-07-31
    u3 = client.post(
        "/api/office-update",
        json={"scholarship_id": "SCH-1", "official_deadline": "2026-07-31", "reason": "Deadline extended"},
    )
    assert u3.status_code == 200, u3.text
    body3 = u3.json()
    assert body3["new_version"]["version"] == 3
    assert any(w["group_key"] == "SCH-1|deadline|M3:deadline" for w in body3["withdrawn_notes"])

    audit = client.get("/api/audit/SCH-1").json()
    assert [v["version"] for v in audit["office_versions"]] == [3, 2, 1]
    assert sum(1 for v in audit["office_versions"] if v["is_active"]) == 1
    assert any(a["event_type"] == "NOTE_WITHDRAWN" for a in audit["audit_logs"])


# T-20: Shuffled upload order produces identical output
def test_t20_shuffled_upload_order_determinism():
    offices = [_office("SCH-1"), _office("SCH-2", fee=1000, deadline="2026-12-01")]
    base_messages = [
        _msg("M0", "SCH-1", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
        _msg("M1", "SCH-1", parent_id="M0", edits=[_set("fee", 6000)]),
        _msg("M2", "SCH-1", parent_id="M1"),
        _msg("M3", "SCH-1", parent_id="M2", edits=[_set("fee", 5000)]),
        _msg("M4", "SCH-1", parent_id="M3", edits=[_del("deadline")]),
        _msg("M5", "SCH-1", parent_id="M0", edits=[_set("fee", 7000)]),
        _msg("M5", "SCH-1", parent_id="M0", edits=[_set("fee", 8000)]),
        _msg("C1", "SCH-1", parent_id="C2"),
        _msg("C2", "SCH-1", parent_id="C1"),
        _msg("O1", "SCH-1", parent_id="NO_SUCH"),
        _msg("R0", "SCH-2", edits=[_set("fee", 1000), _set("deadline", "2026-12-01")]),
    ]

    from app.adapter import normalize_raw_message, normalize_raw_office

    rng = random.Random(42)
    baseline = None
    for _ in range(10):
        shuffled_msgs = list(base_messages)
        shuffled_offs = list(offices)
        rng.shuffle(shuffled_msgs)
        rng.shuffle(shuffled_offs)
        norm_o = [normalize_raw_office(o) for o in shuffled_offs]
        norm_m = [normalize_raw_message(m) for m in shuffled_msgs]
        new_o, clean_m, q_ids, _errs, _rc, _rej = validate_and_normalize(norm_o, norm_m)
        _vo, _inv, evals, groups, rcs = run_full_analysis(new_o, clean_m, q_ids)
        snapshot = (
            [(e.scholarship_id, e.message_id, e.field_name, e.evaluation_status, e.originating_edit_id) for e in evals],
            [(g.group_key, g.status_category, g.affected_message_ids, g.note_text) for g in groups],
            [(r.scholarship_id, r.case_type, r.root_message_id, r.affected_message_ids) for r in rcs],
        )
        if baseline is None:
            baseline = snapshot
        else:
            assert snapshot == baseline


# T-21 & T-22: Empty input & invalid values
def test_t21_t22_empty_and_invalid_inputs(client: TestClient):
    r_empty = client.post("/api/import", json={"office_records": [], "messages": []})
    assert r_empty.status_code == 422

    r_bad = client.post(
        "/api/import",
        json={
            "office_records": [_office()],
            "messages": [
                _msg("BAD1", edits=[{"field_name": "fee", "operation": "SET", "value": -100}]),
                _msg("BAD2", edits=[{"field_name": "deadline", "operation": "SET", "value": "2026-13-45"}]),
                _msg("BAD3", edits=[{"field_name": "fee", "operation": "MERGE", "value": 100}]),
                _msg("BAD4", edits=[{"field_name": "amount", "operation": "SET", "value": 100}]),
                _msg("GOOD", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            ],
            "auto_analyze": True,
        },
    )
    assert r_bad.status_code == 200
    body = r_bad.json()
    assert body["import_summary"]["messages_accepted"] == 1
    assert body["import_summary"]["messages_rejected"] == 4
    assert body["analysis"]["counts"]["correct_fields"] == 2


# T-23: Large forwarding chain (no RecursionError)
def test_t23_large_forwarding_tree():
    from app.adapter import normalize_raw_message, normalize_raw_office

    n = 5000
    offices = [normalize_raw_office(_office("SCH-BIG", fee=5000, deadline="2026-06-30"))]
    msgs = [normalize_raw_message(_msg("M0000", "SCH-BIG", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]))]
    for i in range(1, n):
        edits = [_set("fee", 6000)] if i == 1000 else ([_set("fee", 5000)] if i == 3000 else [])
        msgs.append(normalize_raw_message(_msg(f"M{i:04d}", "SCH-BIG", parent_id=f"M{i-1:04d}", edits=edits)))

    new_o, clean_m, q_ids, _errs, _rc, _rej = validate_and_normalize(offices, msgs)
    _vo, inv, _evals, groups, _rcs = run_full_analysis(new_o, clean_m, q_ids)
    assert inv == {}
    assert len(groups) == 1
    assert len(groups[0].affected_message_ids) == 2000  # M1000..M2999


# T-25 & T-26: Idempotent re-analyze & persistence across fresh DB connection
def test_t25_t26_idempotency_and_persistence(client: TestClient):
    _import_and_analyze(
        client,
        [_office()],
        [
            _msg("M0", edits=[_set("fee", 5000), _set("deadline", "2026-06-30")]),
            _msg("M1", parent_id="M0", edits=[_set("fee", 6000)]),
        ],
    )
    r2 = client.post("/api/analyze", json={})
    assert r2.status_code == 200
    assert r2.json()["counts"]["active_correction_notes"] == 1
    assert r2.json()["note_changes"]["notes_created"] == 0
    assert r2.json()["note_changes"]["notes_kept_active"] == 1

    # Fresh connection check (simulates restart reading SQLite file)
    conn = get_connection()
    try:
        cnt = conn.execute("SELECT COUNT(*) FROM correction_notes WHERE status='ACTIVE'").fetchone()[0]
        assert cnt == 1
    finally:
        conn.close()


# T-29: fee = 0 is valid (never treated as falsy/missing!)
def test_t29_zero_fee_is_valid(client: TestClient):
    res = _import_and_analyze(
        client,
        [_office("SCH-FREE", fee=0, deadline="2026-06-30")],
        [
            _msg("M0", "SCH-FREE", edits=[_set("fee", 0), _set("deadline", "2026-06-30")]),
            _msg("M1", "SCH-FREE", parent_id="M0", edits=[_set("fee", 500)]),
        ],
    )
    assert res["analysis"]["counts"]["correct_fields"] == 3  # M0 fee, M0 deadline, M1 deadline
    assert res["analysis"]["counts"]["incorrect_fields"] == 1  # M1 fee
    assert res["analysis"]["counts"]["unknown_fields"] == 0


# CSV import + local export test
def test_csv_import_and_export(client: TestClient):
    office_csv = "scholarship_id,name,official_fee,official_deadline\nSCH-CSV,CSV Grant,1000,2026-05-01\n"
    msg_csv = (
        "message_id,scholarship_id,parent_message_id,fee_op,fee_value,deadline_op,deadline_value\n"
        "M0,SCH-CSV,,SET,1000,SET,2026-05-01\n"
        "M1,SCH-CSV,M0,SET,1500,,\n"
        "M2,SCH-CSV,M1,,,DELETE,\n"
    )
    r = client.post(
        "/api/import",
        files={
            "office_file": ("office.csv", office_csv.encode("utf-8"), "text/csv"),
            "messages_file": ("messages.csv", msg_csv.encode("utf-8"), "text/csv"),
        },
        data={"auto_analyze": "true"},
    )
    assert r.status_code == 200, r.text
    d = client.get("/api/disputes/SCH-CSV").json()
    assert len(d["incorrect_disputes"]) == 1
    assert d["incorrect_disputes"][0]["affected_message_ids"] == ["M1", "M2"]
    assert len(d["unknown_items"]) == 1
    assert d["unknown_items"][0]["affected_message_ids"] == ["M2"]

    exp_json = client.get("/api/export/SCH-CSV?format=json")
    assert exp_json.status_code == 200
    exp_csv = client.get("/api/export/SCH-CSV?format=csv")
    assert exp_csv.status_code == 200
    assert "M1;M2" in exp_csv.text


# AMB-10 configurable sanity check
def test_t24_noop_origin_flag():
    assert DEFAULT_NOOP_PRESERVES_ORIGIN is True
