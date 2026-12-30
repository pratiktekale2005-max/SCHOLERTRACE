from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from .engine import (
    DEFAULT_NOOP_PRESERVES_ORIGIN,
    normalize_deadline,
    normalize_fee,
    run_full_analysis,
    validate_and_normalize,
)
from .models import (
    CanonicalEdit,
    CanonicalMessage,
    CanonicalOffice,
    EvaluationRecord,
    GroupRecord,
    ReviewCaseRecord,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _log_audit(
    conn: sqlite3.Connection,
    event_type: str,
    reason: str,
    scholarship_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    previous_state: Optional[dict[str, Any]] = None,
    new_state: Optional[dict[str, Any]] = None,
    actor: Optional[str] = "System",
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (
            scholarship_id, event_type, entity_type, entity_id,
            previous_state_json, new_state_json, reason, actor, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            scholarship_id,
            event_type,
            entity_type,
            entity_id,
            json.dumps(previous_state, sort_keys=True) if previous_state is not None else None,
            json.dumps(new_state, sort_keys=True) if new_state is not None else None,
            reason,
            actor,
            utc_now(),
        ),
    )


def _load_active_offices(conn: sqlite3.Connection, scholarship_id: Optional[str] = None) -> dict[str, CanonicalOffice]:
    if scholarship_id is not None:
        rows = conn.execute(
            """
            SELECT s.scholarship_id, s.name, o.id, o.version, o.official_fee, o.official_deadline, o.change_reason
            FROM scholarships s
            JOIN office_records o ON s.scholarship_id = o.scholarship_id AND o.is_active = 1
            WHERE s.scholarship_id = ?
            ORDER BY s.scholarship_id ASC
            """,
            (scholarship_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT s.scholarship_id, s.name, o.id, o.version, o.official_fee, o.official_deadline, o.change_reason
            FROM scholarships s
            JOIN office_records o ON s.scholarship_id = o.scholarship_id AND o.is_active = 1
            ORDER BY s.scholarship_id ASC
            """
        ).fetchall()
    return {
        r["scholarship_id"]: CanonicalOffice(
            scholarship_id=r["scholarship_id"],
            name=r["name"],
            record_id=r["id"],
            version=r["version"],
            official_fee=r["official_fee"],
            official_deadline=r["official_deadline"],
            change_reason=r["change_reason"],
        )
        for r in rows
    }


def _load_messages(conn: sqlite3.Connection, scholarship_id: Optional[str] = None) -> dict[str, CanonicalMessage]:
    if scholarship_id is not None:
        # Still load ALL messages if checking cross-scholarship references, so caller filters outputs by scholarship
        msg_rows = conn.execute(
            "SELECT message_id, scholarship_id, parent_message_id, raw_payload_json FROM messages ORDER BY message_id ASC"
        ).fetchall()
    else:
        msg_rows = conn.execute(
            "SELECT message_id, scholarship_id, parent_message_id, raw_payload_json FROM messages ORDER BY message_id ASC"
        ).fetchall()

    edit_rows = conn.execute(
        """
        SELECT edit_id, message_id, field_name, operation, new_value, raw_value, edit_sequence
        FROM field_edits
        ORDER BY message_id ASC, field_name ASC, edit_sequence ASC
        """
    ).fetchall()
    edits_by_msg: dict[str, list[CanonicalEdit]] = {}
    for er in edit_rows:
        edits_by_msg.setdefault(er["message_id"], []).append(
            CanonicalEdit(
                edit_id=er["edit_id"],
                field_name=er["field_name"],
                operation=er["operation"],
                new_value=er["new_value"],
                raw_value=er["raw_value"],
                edit_sequence=er["edit_sequence"],
            )
        )

    messages: dict[str, CanonicalMessage] = {}
    for mr in msg_rows:
        raw_payload = json.loads(mr["raw_payload_json"]) if mr["raw_payload_json"] else {}
        messages[mr["message_id"]] = CanonicalMessage(
            message_id=mr["message_id"],
            scholarship_id=mr["scholarship_id"],
            parent_message_id=mr["parent_message_id"],
            edits=tuple(edits_by_msg.get(mr["message_id"], [])),
            raw_payload=raw_payload,
        )
    return messages


def _load_quarantined_ids(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute(
        "SELECT root_message_id FROM review_cases WHERE case_type = 'CONFLICTING_DUPLICATE_ID'"
    ).fetchall()
    return {r["root_message_id"] for r in rows}


def import_dataset(
    conn: sqlite3.Connection,
    raw_office_records: list[dict[str, Any]],
    raw_messages: list[dict[str, Any]],
    auto_analyze: bool = False,
    actor: str = "Local Operator",
) -> dict[str, Any]:
    existing_offices = _load_active_offices(conn)
    existing_messages = _load_messages(conn)
    existing_quarantined = _load_quarantined_ids(conn)

    new_offices, clean_messages, quarantined_ids, errors_warnings, review_cases, rejected_count = validate_and_normalize(
        raw_office_records=raw_office_records,
        raw_messages=raw_messages,
        existing_scholarships=existing_offices,
        existing_messages=existing_messages,
    )

    now = utc_now()
    newly_inserted_messages = 0
    newly_inserted_edits = 0
    opened_cases_out: list[dict[str, Any]] = []

    conn.execute("BEGIN")
    try:
        for sch_id in sorted(new_offices.keys()):
            o = new_offices[sch_id]
            conn.execute(
                "INSERT INTO scholarships (scholarship_id, name, created_at) VALUES (?, ?, ?)",
                (sch_id, o.name, now),
            )
            conn.execute(
                """
                INSERT INTO office_records (
                    scholarship_id, version, official_fee, official_deadline,
                    is_active, change_reason, created_by, created_at
                ) VALUES (?, 1, ?, ?, 1, ?, ?, ?)
                """,
                (sch_id, o.official_fee, o.official_deadline, o.change_reason or "Initial import", actor, now),
            )

        for msg_id in sorted(clean_messages.keys()):
            if msg_id in existing_messages:
                continue
            m = clean_messages[msg_id]
            conn.execute(
                """
                INSERT INTO messages (
                    message_id, scholarship_id, parent_message_id, is_root,
                    raw_payload_json, structural_status, structural_reason, imported_at
                ) VALUES (?, ?, ?, ?, ?, 'VALID', NULL, ?)
                """,
                (
                    m.message_id,
                    m.scholarship_id,
                    m.parent_message_id,
                    1 if m.parent_message_id is None else 0,
                    json.dumps(m.raw_payload, sort_keys=True, default=str),
                    now,
                ),
            )
            newly_inserted_messages += 1
            for e in m.edits:
                conn.execute(
                    """
                    INSERT INTO field_edits (
                        edit_id, message_id, field_name, operation, new_value, raw_value, edit_sequence
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (e.edit_id, m.message_id, e.field_name, e.operation, e.new_value, e.raw_value, e.edit_sequence),
                )
                newly_inserted_edits += 1

        # Remove any existing messages that just became conflicting duplicates in this batch?
        # Keep DB integrity: log new quarantine cases cleanly.
        for rc in review_cases:
            if rc.case_type == "CONFLICTING_DUPLICATE_ID" and rc.root_message_id in existing_quarantined:
                continue
            cur = conn.execute(
                """
                INSERT INTO review_cases (
                    run_id, scholarship_id, case_type, root_message_id,
                    affected_message_ids_json, details, raw_variants_json, resolution_status, created_at
                ) VALUES (NULL, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
                """,
                (
                    rc.scholarship_id,
                    rc.case_type,
                    rc.root_message_id,
                    json.dumps(list(rc.affected_message_ids)),
                    rc.details,
                    json.dumps(rc.raw_variants, sort_keys=True, default=str) if rc.raw_variants is not None else None,
                    now,
                ),
            )
            case_id = cur.lastrowid
            opened_cases_out.append(
                {
                    "case_id": case_id,
                    "case_type": rc.case_type,
                    "scholarship_id": rc.scholarship_id,
                    "root_message_id": rc.root_message_id,
                    "affected_message_ids": list(rc.affected_message_ids),
                    "details": rc.details,
                }
            )
            _log_audit(
                conn,
                event_type="REVIEW_CASE_OPENED",
                scholarship_id=rc.scholarship_id,
                entity_type="review_case",
                entity_id=str(case_id),
                new_state={"case_type": rc.case_type, "root_message_id": rc.root_message_id},
                reason=rc.details,
                actor=actor,
            )

        dup_warnings = sum(1 for e in errors_warnings if e["code"] == "DUPLICATE_IDENTICAL_MESSAGE")
        conflict_count = sum(1 for rc in review_cases if rc.case_type == "CONFLICTING_DUPLICATE_ID")
        val_errors_only = [e for e in errors_warnings if e["severity"] == "ERROR"]
        val_warnings_only = [e for e in errors_warnings if e["severity"] == "WARNING"]

        summary = {
            "scholarships_imported": len(new_offices),
            "office_records_imported": len(new_offices),
            "messages_accepted": newly_inserted_messages,
            "messages_rejected": rejected_count,
            "duplicate_identical_warnings": dup_warnings,
            "conflicting_duplicate_review_cases": conflict_count,
            "edits_recorded": newly_inserted_edits,
        }

        _log_audit(
            conn,
            event_type="DATA_IMPORTED",
            scholarship_id=None,
            entity_type="import",
            entity_id=None,
            new_state=summary,
            reason=f"Imported {len(new_offices)} scholarship(s), {newly_inserted_messages} message(s), {newly_inserted_edits} explicit edit(s).",
            actor=actor,
        )
        for sch_id in sorted(new_offices.keys()):
            _log_audit(
                conn,
                event_type="DATA_IMPORTED",
                scholarship_id=sch_id,
                entity_type="office_record",
                entity_id=f"{sch_id}:v1",
                new_state={
                    "version": 1,
                    "official_fee": new_offices[sch_id].official_fee,
                    "official_deadline": new_offices[sch_id].official_deadline,
                },
                reason=f"Initial official record v1 imported for {sch_id}.",
                actor=actor,
            )
        for w in val_warnings_only:
            _log_audit(
                conn,
                event_type="VALIDATION_WARNING",
                scholarship_id=None,
                entity_type="message",
                entity_id=w["record_ref"],
                reason=f"{w['code']}: {w['message']}",
                actor=actor,
            )

        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise

    result: dict[str, Any] = {
        "import_summary": summary,
        "validation_errors": val_errors_only + val_warnings_only,
        "review_cases_opened": opened_cases_out,
    }

    if auto_analyze and (existing_offices or new_offices):
        result["analysis"] = analyze_and_persist(conn, scholarship_id=None, trigger_type="INITIAL_IMPORT", actor=actor)

    return result


def _latest_run_id_for_scholarship(conn: sqlite3.Connection, scholarship_id: str) -> Optional[int]:
    row = conn.execute(
        """
        SELECT run_id FROM analysis_runs
        WHERE scholarship_id = ? OR scholarship_id IS NULL
        ORDER BY run_id DESC LIMIT 1
        """,
        (scholarship_id,),
    ).fetchone()
    return row["run_id"] if row else None


def _persist_evaluations_and_reconcile_notes(
    conn: sqlite3.Connection,
    run_id: int,
    target_scholarships: list[str],
    active_offices: dict[str, CanonicalOffice],
    evaluations: list[EvaluationRecord],
    groups: list[GroupRecord],
    trigger_type: str,
    prev_office_versions: dict[str, CanonicalOffice] | None = None,
    actor: str = "System",
) -> dict[str, Any]:
    now = utc_now()
    target_set = set(target_scholarships)

    # Filter evaluations & groups to target scholarships
    scoped_evals = [e for e in evaluations if e.scholarship_id in target_set]
    scoped_groups = [g for g in groups if g.scholarship_id in target_set]

    for ev in scoped_evals:
        conn.execute(
            """
            INSERT INTO field_states (
                run_id, message_id, field_name, effective_value, knowledge_status,
                originating_edit_id, last_changing_message_id, official_value_snapshot,
                evaluation_status, explanation
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                ev.message_id,
                ev.field_name,
                ev.effective_value,
                ev.knowledge_status,
                ev.originating_edit_id,
                ev.last_changing_message_id,
                ev.official_value,
                ev.evaluation_status,
                ev.explanation,
            ),
        )

    group_id_by_key: dict[str, int] = {}
    for g in scoped_groups:
        office = active_offices[g.scholarship_id]
        cur = conn.execute(
            """
            INSERT INTO correction_groups (
                run_id, group_key, scholarship_id, field_name, originating_edit_id,
                originating_message_id, status_category, effective_value,
                official_value_snapshot, office_record_id, affected_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                g.group_key,
                g.scholarship_id,
                g.field_name,
                g.originating_edit_id,
                g.originating_message_id,
                g.status_category,
                g.effective_value,
                g.official_value,
                office.record_id,
                len(g.affected_message_ids),
            ),
        )
        gid = cur.lastrowid
        group_id_by_key[g.group_key] = gid
        for mid in g.affected_message_ids:
            conn.execute(
                "INSERT INTO correction_group_members (group_id, message_id) VALUES (?, ?)",
                (gid, mid),
            )

    # Reconcile ACTIVE correction notes deterministically (idempotent + withdrawal logic)
    new_groups_by_key = {g.group_key: g for g in scoped_groups}
    placeholders = ",".join("?" for _ in target_scholarships)
    prev_active_rows = conn.execute(
        f"""
        SELECT n.note_id, n.group_key, n.scholarship_id, n.field_name, n.note_category,
               n.note_text, n.created_office_version, g.effective_value, g.official_value_snapshot
        FROM correction_notes n
        JOIN correction_groups g ON n.group_id = g.group_id
        WHERE n.status = 'ACTIVE' AND n.scholarship_id IN ({placeholders})
        ORDER BY n.group_key ASC
        """,
        tuple(target_scholarships),
    ).fetchall()
    prev_active_by_key = {r["group_key"]: r for r in prev_active_rows}

    withdrawn_notes_out: list[dict[str, Any]] = []
    kept_count = 0
    created_count = 0

    for old_key in sorted(prev_active_by_key.keys()):
        if old_key not in new_groups_by_key:
            old_row = prev_active_by_key[old_key]
            sch_id = old_row["scholarship_id"]
            new_office = active_offices[sch_id]
            prev_office = prev_office_versions.get(sch_id) if prev_office_versions else None
            if prev_office is not None:
                prev_val = prev_office.official_fee if old_row["field_name"] == "fee" else prev_office.official_deadline
                new_val = new_office.official_fee if old_row["field_name"] == "fee" else new_office.official_deadline
                reason = (
                    f"Office record updated v{prev_office.version} -> v{new_office.version}: "
                    f"{old_row['field_name']} changed from '{prev_val}' to '{new_val}'; "
                    f"effective value '{old_row['effective_value']}' now matches official record."
                )
            else:
                reason = f"Group no longer active as of office record v{new_office.version} ({trigger_type})."

            conn.execute(
                """
                UPDATE correction_notes
                SET status = 'WITHDRAWN',
                    withdrawn_office_version = ?,
                    withdrawal_reason = ?,
                    withdrawn_at = ?
                WHERE note_id = ?
                """,
                (new_office.version, reason, now, old_row["note_id"]),
            )
            withdrawn_notes_out.append(
                {
                    "note_id": old_row["note_id"],
                    "group_key": old_key,
                    "field_name": old_row["field_name"],
                    "withdrawal_reason": reason,
                }
            )
            _log_audit(
                conn,
                event_type="NOTE_WITHDRAWN",
                scholarship_id=sch_id,
                entity_type="correction_note",
                entity_id=str(old_row["note_id"]),
                previous_state={"status": "ACTIVE", "group_key": old_key},
                new_state={"status": "WITHDRAWN", "office_version": new_office.version},
                reason=reason,
                actor=actor,
            )

    for new_key in sorted(new_groups_by_key.keys()):
        g = new_groups_by_key[new_key]
        gid = group_id_by_key[new_key]
        if new_key in prev_active_by_key:
            kept = prev_active_by_key[new_key]
            # Keep original note_id, created_office_version, created_at; point to latest group snapshot & updated wording
            conn.execute(
                "UPDATE correction_notes SET group_id = ?, note_text = ? WHERE note_id = ?",
                (gid, g.note_text, kept["note_id"]),
            )
            kept_count += 1
        else:
            cur = conn.execute(
                """
                INSERT INTO correction_notes (
                    group_key, group_id, scholarship_id, field_name, note_category,
                    note_text, status, created_office_version, withdrawn_office_version,
                    withdrawal_reason, created_at, withdrawn_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?, NULL, NULL, ?, NULL)
                """,
                (
                    g.group_key,
                    gid,
                    g.scholarship_id,
                    g.field_name,
                    g.note_category,
                    g.note_text,
                    g.office_version,
                    now,
                ),
            )
            nid = cur.lastrowid
            created_count += 1
            _log_audit(
                conn,
                event_type="NOTE_CREATED",
                scholarship_id=g.scholarship_id,
                entity_type="correction_note",
                entity_id=str(nid),
                new_state={"status": "ACTIVE", "group_key": g.group_key, "note_category": g.note_category, "office_version": g.office_version},
                reason=f"Created {g.note_category} note for group {g.group_key} (v{g.office_version}).",
                actor=actor,
            )

    return {
        "notes_withdrawn": len(withdrawn_notes_out),
        "notes_kept_active": kept_count,
        "notes_created": created_count,
        "withdrawn_notes": withdrawn_notes_out,
    }


def analyze_and_persist(
    conn: sqlite3.Connection,
    scholarship_id: Optional[str] = None,
    trigger_type: str = "MANUAL_ANALYZE",
    actor: str = "Local Operator",
    noop_preserves_origin: bool = DEFAULT_NOOP_PRESERVES_ORIGIN,
) -> dict[str, Any]:
    active_offices = _load_active_offices(conn)
    if not active_offices:
        raise LookupError("NO_DATA")
    if scholarship_id is not None and scholarship_id not in active_offices:
        raise KeyError(scholarship_id)

    target_scholarships = [scholarship_id] if scholarship_id is not None else sorted(active_offices.keys())
    clean_messages = _load_messages(conn)
    quarantined_ids = _load_quarantined_ids(conn)

    # Exclude quarantined message IDs from clean graph map (in case a later batch added a conflict)
    graph_messages = {mid: m for mid, m in clean_messages.items() if mid not in quarantined_ids}

    valid_order, invalid_reason, evaluations, groups, review_cases = run_full_analysis(
        active_offices=active_offices,
        clean_messages=graph_messages,
        quarantined_ids=quarantined_ids,
        noop_preserves_origin=noop_preserves_origin,
    )

    now = utc_now()
    conn.execute("BEGIN")
    try:
        office_record_id = active_offices[scholarship_id].record_id if scholarship_id is not None else None
        cur = conn.execute(
            """
            INSERT INTO analysis_runs (scholarship_id, office_record_id, trigger_type, summary_json, created_at)
            VALUES (?, ?, ?, NULL, ?)
            """,
            (scholarship_id, office_record_id, trigger_type, now),
        )
        run_id = cur.lastrowid

        target_set = set(target_scholarships)
        for q_id in sorted(quarantined_ids):
            if q_id in clean_messages and clean_messages[q_id].scholarship_id in target_set:
                conn.execute(
                    "UPDATE messages SET structural_status = 'REQUIRES_REVIEW', structural_reason = 'CONFLICTING_DUPLICATE_ID: Message ID has conflicting duplicate variants.' WHERE message_id = ?",
                    (q_id,),
                )
        for msg_id, msg in sorted(graph_messages.items()):
            if msg.scholarship_id not in target_set:
                continue
            if msg_id in invalid_reason:
                code, detail = invalid_reason[msg_id]
                conn.execute(
                    "UPDATE messages SET structural_status = 'REQUIRES_REVIEW', structural_reason = ? WHERE message_id = ?",
                    (f"{code}: {detail}", msg_id),
                )
            else:
                conn.execute(
                    "UPDATE messages SET structural_status = 'VALID', structural_reason = NULL WHERE message_id = ?",
                    (msg_id,),
                )

        # Replace structural review cases for target scholarships (keep import-time DUPLICATE cases immutable!)
        placeholders = ",".join("?" for _ in target_scholarships)
        conn.execute(
            f"""
            DELETE FROM review_cases
            WHERE case_type NOT IN ('CONFLICTING_DUPLICATE_ID', 'DUPLICATE_FIELD_EDIT')
              AND scholarship_id IN ({placeholders})
            """,
            tuple(target_scholarships),
        )
        for rc in review_cases:
            if rc.scholarship_id in target_set:
                conn.execute(
                    """
                    INSERT INTO review_cases (
                        run_id, scholarship_id, case_type, root_message_id,
                        affected_message_ids_json, details, raw_variants_json, resolution_status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, NULL, 'OPEN', ?)
                    """,
                    (
                        run_id,
                        rc.scholarship_id,
                        rc.case_type,
                        rc.root_message_id,
                        json.dumps(list(rc.affected_message_ids)),
                        rc.details,
                        now,
                    ),
                )

        reconcile = _persist_evaluations_and_reconcile_notes(
            conn=conn,
            run_id=run_id,
            target_scholarships=target_scholarships,
            active_offices=active_offices,
            evaluations=evaluations,
            groups=groups,
            trigger_type=trigger_type,
            actor=actor,
        )

        scoped_evals = [e for e in evaluations if e.scholarship_id in target_set]
        valid_msgs = sum(len(valid_order.get(s, [])) for s in target_scholarships)
        invalid_msgs = sum(1 for mid in invalid_reason if graph_messages[mid].scholarship_id in target_set)
        active_corr = conn.execute(
            f"SELECT COUNT(*) FROM correction_notes WHERE status='ACTIVE' AND note_category='INCORRECT_CORRECTION' AND scholarship_id IN ({placeholders})",
            tuple(target_scholarships),
        ).fetchone()[0]
        active_unk = conn.execute(
            f"SELECT COUNT(*) FROM correction_notes WHERE status='ACTIVE' AND note_category='UNKNOWN_CLARIFICATION' AND scholarship_id IN ({placeholders})",
            tuple(target_scholarships),
        ).fetchone()[0]
        withdrawn_cnt = conn.execute(
            f"SELECT COUNT(*) FROM correction_notes WHERE status='WITHDRAWN' AND scholarship_id IN ({placeholders})",
            tuple(target_scholarships),
        ).fetchone()[0]
        rev_cnt = conn.execute(
            f"SELECT COUNT(*) FROM review_cases WHERE scholarship_id IN ({placeholders})",
            tuple(target_scholarships),
        ).fetchone()[0]

        result = {
            "run_id": run_id,
            "scholarships_processed": len(target_scholarships),
            "messages_processed": valid_msgs + invalid_msgs,
            "valid_messages": valid_msgs,
            "invalid_chain_messages": invalid_msgs,
            "counts": {
                "correct_fields": sum(1 for e in scoped_evals if e.evaluation_status == "CORRECT"),
                "incorrect_fields": sum(1 for e in scoped_evals if e.evaluation_status == "INCORRECT"),
                "unknown_fields": sum(1 for e in scoped_evals if e.evaluation_status == "UNKNOWN"),
                "review_cases": rev_cnt,
                "active_correction_notes": active_corr,
                "active_unknown_clarifications": active_unk,
                "withdrawn_notes": withdrawn_cnt,
            },
            "note_changes": {
                "notes_withdrawn": reconcile["notes_withdrawn"],
                "notes_kept_active": reconcile["notes_kept_active"],
                "notes_created": reconcile["notes_created"],
            },
        }
        conn.execute("UPDATE analysis_runs SET summary_json = ? WHERE run_id = ?", (json.dumps(result), run_id))
        _log_audit(
            conn,
            event_type="ANALYSIS_COMPLETED",
            scholarship_id=scholarship_id,
            entity_type="analysis_run",
            entity_id=str(run_id),
            new_state=result["counts"],
            reason=f"Analysis run #{run_id} completed ({trigger_type}).",
            actor=actor,
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise

    return result


def apply_office_update(
    conn: sqlite3.Connection,
    scholarship_id: str,
    new_fee_raw: Any,
    new_deadline_raw: Any,
    reason: Optional[str] = None,
    actor: str = "Local Operator",
) -> dict[str, Any]:
    active_offices = _load_active_offices(conn)
    if scholarship_id not in active_offices:
        raise KeyError(scholarship_id)

    prev_office = active_offices[scholarship_id]
    new_fee = normalize_fee(new_fee_raw) if new_fee_raw is not None else prev_office.official_fee
    new_deadline = normalize_deadline(new_deadline_raw) if new_deadline_raw is not None else prev_office.official_deadline

    if new_fee == prev_office.official_fee and new_deadline == prev_office.official_deadline:
        raise ValueError("Office update specifies no changes to official fee or deadline.")

    prev_run_id = _latest_run_id_for_scholarship(conn, scholarship_id)
    prev_states: dict[tuple[str, str], str] = {}
    if prev_run_id is not None:
        prev_rows = conn.execute(
            """
            SELECT fs.message_id, fs.field_name, fs.evaluation_status
            FROM field_states fs
            JOIN messages m ON fs.message_id = m.message_id
            WHERE fs.run_id = ? AND m.scholarship_id = ?
            """,
            (prev_run_id, scholarship_id),
        ).fetchall()
        prev_states = {(r["message_id"], r["field_name"]): r["evaluation_status"] for r in prev_rows}

    clean_messages = _load_messages(conn)
    quarantined_ids = _load_quarantined_ids(conn)
    graph_messages = {mid: m for mid, m in clean_messages.items() if mid not in quarantined_ids}

    new_version = prev_office.version + 1
    change_reason = (reason or "").strip() or f"Official record updated from v{prev_office.version} to v{new_version}"
    now = utc_now()

    conn.execute("BEGIN")
    try:
        conn.execute("UPDATE office_records SET is_active = 0 WHERE id = ?", (prev_office.record_id,))
        cur = conn.execute(
            """
            INSERT INTO office_records (
                scholarship_id, version, official_fee, official_deadline,
                is_active, change_reason, created_by, created_at
            ) VALUES (?, ?, ?, ?, 1, ?, ?, ?)
            """,
            (scholarship_id, new_version, new_fee, new_deadline, change_reason, actor, now),
        )
        new_office_record_id = cur.lastrowid

        new_office = CanonicalOffice(
            scholarship_id=scholarship_id,
            name=prev_office.name,
            record_id=new_office_record_id,
            version=new_version,
            official_fee=new_fee,
            official_deadline=new_deadline,
            change_reason=change_reason,
        )
        updated_offices = dict(active_offices)
        updated_offices[scholarship_id] = new_office

        run_cur = conn.execute(
            """
            INSERT INTO analysis_runs (scholarship_id, office_record_id, trigger_type, summary_json, created_at)
            VALUES (?, ?, 'OFFICE_UPDATE', NULL, ?)
            """,
            (scholarship_id, new_office_record_id, now),
        )
        run_id = run_cur.lastrowid

        valid_order, invalid_reason, evaluations, groups, _review_cases = run_full_analysis(
            active_offices=updated_offices,
            clean_messages=graph_messages,
            quarantined_ids=quarantined_ids,
        )

        # Ensure structural_status is synced
        for msg_id, msg in sorted(graph_messages.items()):
            if msg.scholarship_id != scholarship_id:
                continue
            if msg_id in invalid_reason:
                code, detail = invalid_reason[msg_id]
                conn.execute(
                    "UPDATE messages SET structural_status = 'REQUIRES_REVIEW', structural_reason = ? WHERE message_id = ?",
                    (f"{code}: {detail}", msg_id),
                )
            else:
                conn.execute(
                    "UPDATE messages SET structural_status = 'VALID', structural_reason = NULL WHERE message_id = ?",
                    (msg_id,),
                )

        reconcile = _persist_evaluations_and_reconcile_notes(
            conn=conn,
            run_id=run_id,
            target_scholarships=[scholarship_id],
            active_offices=updated_offices,
            evaluations=evaluations,
            groups=groups,
            trigger_type="OFFICE_UPDATE",
            prev_office_versions={scholarship_id: prev_office},
            actor=actor,
        )

        changed_decisions: list[dict[str, Any]] = []
        for ev in evaluations:
            if ev.scholarship_id != scholarship_id:
                continue
            old_st = prev_states.get((ev.message_id, ev.field_name))
            if old_st is not None and old_st != ev.evaluation_status:
                changed_decisions.append(
                    {
                        "message_id": ev.message_id,
                        "field_name": ev.field_name,
                        "previous_status": old_st,
                        "new_status": ev.evaluation_status,
                        "effective_value": ev.effective_value,
                        "official_value": ev.official_value,
                    }
                )
        changed_decisions.sort(key=lambda d: (d["message_id"], d["field_name"]))

        recalc_summary = {
            "notes_withdrawn": reconcile["notes_withdrawn"],
            "notes_kept_active": reconcile["notes_kept_active"],
            "notes_created": reconcile["notes_created"],
            "messages_changed_decision": len(changed_decisions),
        }
        conn.execute("UPDATE analysis_runs SET summary_json = ? WHERE run_id = ?", (json.dumps(recalc_summary), run_id))

        _log_audit(
            conn,
            event_type="OFFICE_UPDATE_APPLIED",
            scholarship_id=scholarship_id,
            entity_type="office_record",
            entity_id=f"{scholarship_id}:v{new_version}",
            previous_state={
                "version": prev_office.version,
                "official_fee": prev_office.official_fee,
                "official_deadline": prev_office.official_deadline,
            },
            new_state={
                "version": new_version,
                "official_fee": new_fee,
                "official_deadline": new_deadline,
                "recalculation": recalc_summary,
            },
            reason=change_reason,
            actor=actor,
        )

        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise

    return {
        "scholarship_id": scholarship_id,
        "previous_version": {
            "version": prev_office.version,
            "official_fee": prev_office.official_fee,
            "official_deadline": prev_office.official_deadline,
        },
        "new_version": {
            "version": new_version,
            "official_fee": new_fee,
            "official_deadline": new_deadline,
        },
        "run_id": run_id,
        "recalculation_summary": recalc_summary,
        "withdrawn_notes": reconcile["withdrawn_notes"],
        "changed_decisions": changed_decisions,
    }


def get_scholarships_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    offices = _load_active_offices(conn)
    items: list[dict[str, Any]] = []

    totals = {
        "scholarships": len(offices),
        "messages": 0,
        "incorrect_fields": 0,
        "unknown_fields": 0,
        "invalid_chains": 0,
        "review_cases": 0,
        "active_correction_notes": 0,
        "active_unknown_clarifications": 0,
        "withdrawn_notes": 0,
    }

    for sch_id in sorted(offices.keys()):
        o = offices[sch_id]
        msg_cnt = conn.execute("SELECT COUNT(*) FROM messages WHERE scholarship_id = ?", (sch_id,)).fetchone()[0]
        valid_cnt = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE scholarship_id = ? AND structural_status = 'VALID'", (sch_id,)
        ).fetchone()[0]
        review_cnt = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE scholarship_id = ? AND structural_status = 'REQUIRES_REVIEW'", (sch_id,)
        ).fetchone()[0]

        run_id = _latest_run_id_for_scholarship(conn, sch_id)
        inc_cnt = 0
        unk_cnt = 0
        if run_id is not None:
            inc_cnt = conn.execute(
                """
                SELECT COUNT(*) FROM field_states fs
                JOIN messages m ON fs.message_id = m.message_id
                WHERE fs.run_id = ? AND m.scholarship_id = ? AND fs.evaluation_status = 'INCORRECT'
                """,
                (run_id, sch_id),
            ).fetchone()[0]
            unk_cnt = conn.execute(
                """
                SELECT COUNT(*) FROM field_states fs
                JOIN messages m ON fs.message_id = m.message_id
                WHERE fs.run_id = ? AND m.scholarship_id = ? AND fs.evaluation_status = 'UNKNOWN'
                """,
                (run_id, sch_id),
            ).fetchone()[0]

        act_corr = conn.execute(
            "SELECT COUNT(*) FROM correction_notes WHERE scholarship_id = ? AND status = 'ACTIVE' AND note_category = 'INCORRECT_CORRECTION'",
            (sch_id,),
        ).fetchone()[0]
        act_unk = conn.execute(
            "SELECT COUNT(*) FROM correction_notes WHERE scholarship_id = ? AND status = 'ACTIVE' AND note_category = 'UNKNOWN_CLARIFICATION'",
            (sch_id,),
        ).fetchone()[0]
        wd_cnt = conn.execute(
            "SELECT COUNT(*) FROM correction_notes WHERE scholarship_id = ? AND status = 'WITHDRAWN'",
            (sch_id,),
        ).fetchone()[0]
        rc_cnt = conn.execute(
            "SELECT COUNT(*) FROM review_cases WHERE scholarship_id = ?",
            (sch_id,),
        ).fetchone()[0]

        items.append(
            {
                "scholarship_id": sch_id,
                "name": o.name or sch_id,
                "active_office_version": o.version,
                "official_fee": o.official_fee,
                "official_deadline": o.official_deadline,
                "message_count": msg_cnt,
                "valid_count": valid_cnt,
                "review_count": review_cnt,
                "review_case_count": rc_cnt,
                "incorrect_fields": inc_cnt,
                "unknown_fields": unk_cnt,
                "active_correction_notes": act_corr,
                "active_unknown_clarifications": act_unk,
                "withdrawn_notes": wd_cnt,
            }
        )
        totals["messages"] += msg_cnt
        totals["incorrect_fields"] += inc_cnt
        totals["unknown_fields"] += unk_cnt
        totals["invalid_chains"] += review_cnt
        totals["review_cases"] += rc_cnt
        totals["active_correction_notes"] += act_corr
        totals["active_unknown_clarifications"] += act_unk
        totals["withdrawn_notes"] += wd_cnt

    return {"totals": totals, "scholarships": items}


def get_tree(conn: sqlite3.Connection, scholarship_id: str) -> dict[str, Any]:
    offices = _load_active_offices(conn, scholarship_id)
    if scholarship_id not in offices:
        raise KeyError(scholarship_id)
    o = offices[scholarship_id]
    run_id = _latest_run_id_for_scholarship(conn, scholarship_id)

    msg_rows = conn.execute(
        """
        SELECT message_id, parent_message_id, is_root, structural_status, structural_reason
        FROM messages WHERE scholarship_id = ? ORDER BY message_id ASC
        """,
        (scholarship_id,),
    ).fetchall()

    edit_rows = conn.execute(
        """
        SELECT fe.message_id, fe.field_name, fe.operation, fe.new_value
        FROM field_edits fe
        JOIN messages m ON fe.message_id = m.message_id
        WHERE m.scholarship_id = ?
        ORDER BY fe.message_id ASC, fe.field_name ASC, fe.edit_sequence ASC
        """,
        (scholarship_id,),
    ).fetchall()
    edits_map: dict[tuple[str, str], str] = {}
    for er in edit_rows:
        edits_map[(er["message_id"], er["field_name"])] = er["operation"]

    states_map: dict[tuple[str, str], sqlite3.Row] = {}
    if run_id is not None:
        srows = conn.execute(
            """
            SELECT fs.message_id, fs.field_name, fs.effective_value, fs.knowledge_status,
                   fs.originating_edit_id, fs.last_changing_message_id, fs.evaluation_status, fs.explanation
            FROM field_states fs
            JOIN messages m ON fs.message_id = m.message_id
            WHERE fs.run_id = ? AND m.scholarship_id = ?
            """,
            (run_id, scholarship_id),
        ).fetchall()
        for sr in srows:
            states_map[(sr["message_id"], sr["field_name"])] = sr

    msg_ids = {r["message_id"] for r in msg_rows}
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for mr in msg_rows:
        mid = mr["message_id"]
        fields_obj: dict[str, Any] = {}
        for fname in ("fee", "deadline"):
            sr = states_map.get((mid, fname))
            edit_op = edits_map.get((mid, fname))
            if sr is not None:
                fields_obj[fname] = {
                    "effective_value": sr["effective_value"],
                    "knowledge_status": sr["knowledge_status"],
                    "evaluation_status": sr["evaluation_status"],
                    "originating_edit_id": sr["originating_edit_id"],
                    "last_changing_message_id": sr["last_changing_message_id"],
                    "is_explicit_edit_here": edit_op is not None,
                    "edit_operation_here": edit_op,
                    "explanation": sr["explanation"],
                }
            else:
                fields_obj[fname] = {
                    "effective_value": None,
                    "knowledge_status": "UNDETERMINED",
                    "evaluation_status": "REQUIRES_REVIEW" if mr["structural_status"] != "VALID" else "UNKNOWN",
                    "originating_edit_id": None,
                    "last_changing_message_id": None,
                    "is_explicit_edit_here": edit_op is not None,
                    "edit_operation_here": edit_op,
                    "explanation": "Not yet analyzed.",
                }

        nodes.append(
            {
                "message_id": mid,
                "parent_message_id": mr["parent_message_id"],
                "is_root": bool(mr["is_root"]),
                "structural_status": mr["structural_status"],
                "structural_reason": mr["structural_reason"],
                "fields": fields_obj,
            }
        )
        if mr["parent_message_id"] is not None and mr["parent_message_id"] in msg_ids:
            edges.append(
                {
                    "source": mr["parent_message_id"],
                    "target": mid,
                    "edge_status": mr["structural_status"],
                }
            )

    edges.sort(key=lambda e: (e["source"], e["target"]))
    review_cases = _get_review_cases_for_scholarship(conn, scholarship_id)

    return {
        "scholarship_id": scholarship_id,
        "office_record": {
            "version": o.version,
            "official_fee": o.official_fee,
            "official_deadline": o.official_deadline,
        },
        "nodes": nodes,
        "edges": edges,
        "review_cases": review_cases,
    }


def _get_review_cases_for_scholarship(conn: sqlite3.Connection, scholarship_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT case_id, case_type, root_message_id, affected_message_ids_json, details, resolution_status
        FROM review_cases
        WHERE scholarship_id = ?
        ORDER BY case_type ASC, root_message_id ASC, case_id ASC
        """,
        (scholarship_id,),
    ).fetchall()
    return [
        {
            "case_id": r["case_id"],
            "case_type": r["case_type"],
            "root_message_id": r["root_message_id"],
            "affected_message_ids": json.loads(r["affected_message_ids_json"]),
            "details": r["details"],
            "resolution_status": r["resolution_status"],
        }
        for r in rows
    ]


def get_disputes(conn: sqlite3.Connection, scholarship_id: str, status_filter: Optional[str] = None) -> dict[str, Any]:
    offices = _load_active_offices(conn, scholarship_id)
    if scholarship_id not in offices:
        raise KeyError(scholarship_id)
    o = offices[scholarship_id]
    run_id = _latest_run_id_for_scholarship(conn, scholarship_id)

    incorrect_disputes: list[dict[str, Any]] = []
    unknown_items: list[dict[str, Any]] = []

    if run_id is not None:
        grows = conn.execute(
            """
            SELECT group_id, group_key, field_name, originating_edit_id, originating_message_id,
                   status_category, effective_value, official_value_snapshot
            FROM correction_groups
            WHERE run_id = ? AND scholarship_id = ?
            ORDER BY status_category ASC, field_name ASC, group_key ASC
            """,
            (run_id, scholarship_id),
        ).fetchall()

        for gr in grows:
            mrows = conn.execute(
                "SELECT message_id FROM correction_group_members WHERE group_id = ? ORDER BY message_id ASC",
                (gr["group_id"],),
            ).fetchall()
            affected = [m["message_id"] for m in mrows]
            if gr["status_category"] == "INCORRECT":
                explanation = (
                    f"Effective {gr['field_name']} ({gr['effective_value']}) differs from official "
                    f"{gr['field_name']} ({gr['official_value_snapshot']}) in record v{o.version}; "
                    f"last changed by '{gr['originating_message_id']}'."
                )
                item = {
                    "group_key": gr["group_key"],
                    "field_name": gr["field_name"],
                    "status": "INCORRECT",
                    "official_value": gr["official_value_snapshot"],
                    "effective_value": gr["effective_value"],
                    "originating_edit_id": gr["originating_edit_id"],
                    "originating_message_id": gr["originating_message_id"],
                    "affected_message_ids": affected,
                    "explanation": explanation,
                }
                incorrect_disputes.append(item)
            else:
                explanation = (
                    f"Field '{gr['field_name']}' is UNKNOWN (explicitly deleted or missing at root via "
                    f"'{gr['originating_message_id']}'). Kept strictly separate from incorrect values."
                )
                item = {
                    "group_key": gr["group_key"],
                    "field_name": gr["field_name"],
                    "status": "UNKNOWN",
                    "official_value": gr["official_value_snapshot"],
                    "effective_value": None,
                    "originating_edit_id": gr["originating_edit_id"],
                    "originating_message_id": gr["originating_message_id"],
                    "affected_message_ids": affected,
                    "explanation": explanation,
                }
                unknown_items.append(item)

    requires_review = _get_review_cases_for_scholarship(conn, scholarship_id)

    if status_filter == "INCORRECT":
        unknown_items = []
        requires_review = []
    elif status_filter == "UNKNOWN":
        incorrect_disputes = []
        requires_review = []
    elif status_filter == "REQUIRES_REVIEW":
        incorrect_disputes = []
        unknown_items = []

    return {
        "scholarship_id": scholarship_id,
        "office_version": o.version,
        "incorrect_disputes": incorrect_disputes,
        "unknown_items": unknown_items,
        "requires_review": requires_review,
    }


def get_corrections(
    conn: sqlite3.Connection,
    scholarship_id: str,
    status_filter: Optional[str] = None,
    category_filter: Optional[str] = None,
) -> dict[str, Any]:
    offices = _load_active_offices(conn, scholarship_id)
    if scholarship_id not in offices:
        raise KeyError(scholarship_id)

    all_rows = conn.execute(
        """
        SELECT n.note_id, n.group_key, n.group_id, n.field_name, n.note_category, n.note_text,
               n.status, n.created_office_version, n.withdrawn_office_version,
               n.withdrawal_reason, n.created_at, n.withdrawn_at,
               g.originating_edit_id, g.originating_message_id, g.effective_value, g.official_value_snapshot
        FROM correction_notes n
        JOIN correction_groups g ON n.group_id = g.group_id
        WHERE n.scholarship_id = ?
        ORDER BY n.status ASC, n.note_category ASC, n.group_key ASC, n.note_id ASC
        """,
        (scholarship_id,),
    ).fetchall()

    summary = {
        "active_incorrect_notes": sum(1 for r in all_rows if r["status"] == "ACTIVE" and r["note_category"] == "INCORRECT_CORRECTION"),
        "active_unknown_clarifications": sum(1 for r in all_rows if r["status"] == "ACTIVE" and r["note_category"] == "UNKNOWN_CLARIFICATION"),
        "withdrawn_notes": sum(1 for r in all_rows if r["status"] == "WITHDRAWN"),
    }

    notes: list[dict[str, Any]] = []
    for r in all_rows:
        if status_filter and r["status"] != status_filter:
            continue
        if category_filter and r["note_category"] != category_filter:
            continue
        mrows = conn.execute(
            "SELECT message_id FROM correction_group_members WHERE group_id = ? ORDER BY message_id ASC",
            (r["group_id"],),
        ).fetchall()
        notes.append(
            {
                "note_id": r["note_id"],
                "group_key": r["group_key"],
                "field_name": r["field_name"],
                "note_category": r["note_category"],
                "originating_edit_id": r["originating_edit_id"],
                "originating_message_id": r["originating_message_id"],
                "effective_value": r["effective_value"],
                "official_value": r["official_value_snapshot"],
                "affected_message_ids": [m["message_id"] for m in mrows],
                "note_text": r["note_text"],
                "status": r["status"],
                "created_office_version": r["created_office_version"],
                "withdrawn_office_version": r["withdrawn_office_version"],
                "withdrawal_reason": r["withdrawal_reason"],
                "created_at": r["created_at"],
                "withdrawn_at": r["withdrawn_at"],
            }
        )

    return {"scholarship_id": scholarship_id, "summary": summary, "notes": notes}


def get_audit(conn: sqlite3.Connection, scholarship_id: str) -> dict[str, Any]:
    offices = _load_active_offices(conn, scholarship_id)
    if scholarship_id not in offices:
        raise KeyError(scholarship_id)

    version_rows = conn.execute(
        """
        SELECT version, official_fee, official_deadline, is_active, change_reason, created_by, created_at
        FROM office_records
        WHERE scholarship_id = ?
        ORDER BY version DESC
        """,
        (scholarship_id,),
    ).fetchall()
    log_rows = conn.execute(
        """
        SELECT audit_id, event_type, entity_type, entity_id, previous_state_json,
               new_state_json, reason, actor, created_at
        FROM audit_logs
        WHERE scholarship_id = ? OR scholarship_id IS NULL
        ORDER BY audit_id DESC
        """,
        (scholarship_id,),
    ).fetchall()

    return {
        "scholarship_id": scholarship_id,
        "office_versions": [
            {
                "version": r["version"],
                "official_fee": r["official_fee"],
                "official_deadline": r["official_deadline"],
                "is_active": bool(r["is_active"]),
                "change_reason": r["change_reason"],
                "created_by": r["created_by"],
                "created_at": r["created_at"],
            }
            for r in version_rows
        ],
        "audit_logs": [
            {
                "audit_id": r["audit_id"],
                "event_type": r["event_type"],
                "entity_type": r["entity_type"],
                "entity_id": r["entity_id"],
                "previous_state": json.loads(r["previous_state_json"]) if r["previous_state_json"] else None,
                "new_state": json.loads(r["new_state_json"]) if r["new_state_json"] else None,
                "reason": r["reason"],
                "actor": r["actor"],
                "created_at": r["created_at"],
            }
            for r in log_rows
        ],
    }


def get_messages_list(
    conn: sqlite3.Connection,
    scholarship_id: Optional[str] = None,
    structural_status: Optional[str] = None,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if scholarship_id:
        clauses.append("m.scholarship_id = ?")
        params.append(scholarship_id)
    if structural_status:
        clauses.append("m.structural_status = ?")
        params.append(structural_status)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    rows = conn.execute(
        f"""
        SELECT m.message_id, m.scholarship_id, m.parent_message_id, m.is_root,
               m.raw_payload_json, m.structural_status, m.structural_reason, m.imported_at
        FROM messages m
        {where_sql}
        ORDER BY m.scholarship_id ASC, m.message_id ASC
        """,
        tuple(params),
    ).fetchall()

    edit_rows = conn.execute(
        """
        SELECT edit_id, message_id, field_name, operation, new_value, edit_sequence
        FROM field_edits
        ORDER BY message_id ASC, field_name ASC, edit_sequence ASC
        """
    ).fetchall()
    edits_by_msg: dict[str, list[dict[str, Any]]] = {}
    for er in edit_rows:
        edits_by_msg.setdefault(er["message_id"], []).append(
            {
                "edit_id": er["edit_id"],
                "field_name": er["field_name"],
                "operation": er["operation"],
                "new_value": er["new_value"],
            }
        )

    messages_out: list[dict[str, Any]] = []
    for r in rows:
        raw = json.loads(r["raw_payload_json"]) if r["raw_payload_json"] else {}
        sender = raw.get("sender") or raw.get("from") or raw.get("author") or None
        timestamp = raw.get("timestamp") or raw.get("sent_at") or r["imported_at"]
        messages_out.append(
            {
                "message_id": r["message_id"],
                "scholarship_id": r["scholarship_id"],
                "parent_message_id": r["parent_message_id"],
                "is_root": bool(r["is_root"]),
                "sender": sender,
                "timestamp": timestamp,
                "imported_at": r["imported_at"],
                "structural_status": r["structural_status"],
                "structural_reason": r["structural_reason"],
                "changed_fields": edits_by_msg.get(r["message_id"], []),
            }
        )

    return {"total": len(messages_out), "messages": messages_out}


def get_overview_details(conn: sqlite3.Connection) -> dict[str, Any]:
    """Aggregate real DB records behind every Dashboard KPI card (reuses existing helpers)."""
    offices = _load_active_offices(conn)
    incorrect_disputes: list[dict[str, Any]] = []
    unknown_items: list[dict[str, Any]] = []
    review_cases: list[dict[str, Any]] = []
    active_notes: list[dict[str, Any]] = []
    withdrawn_notes: list[dict[str, Any]] = []

    for sch_id in sorted(offices.keys()):
        d = get_disputes(conn, sch_id)
        for item in d["incorrect_disputes"]:
            incorrect_disputes.append({**item, "scholarship_id": sch_id, "office_version": d["office_version"]})
        for item in d["unknown_items"]:
            unknown_items.append({**item, "scholarship_id": sch_id, "office_version": d["office_version"]})
        for rc in d["requires_review"]:
            review_cases.append({**rc, "scholarship_id": sch_id})

        c = get_corrections(conn, sch_id)
        for n in c["notes"]:
            enriched = {**n, "scholarship_id": sch_id}
            if n["status"] == "ACTIVE":
                active_notes.append(enriched)
            else:
                withdrawn_notes.append(enriched)

    # Also include any global (NULL scholarship_id) review cases if present
    null_rc_rows = conn.execute(
        """
        SELECT case_id, case_type, root_message_id, affected_message_ids_json, details, resolution_status
        FROM review_cases WHERE scholarship_id IS NULL ORDER BY case_id ASC
        """
    ).fetchall()
    for r in null_rc_rows:
        review_cases.append(
            {
                "case_id": r["case_id"],
                "scholarship_id": None,
                "case_type": r["case_type"],
                "root_message_id": r["root_message_id"],
                "affected_message_ids": json.loads(r["affected_message_ids_json"]),
                "details": r["details"],
                "resolution_status": r["resolution_status"],
            }
        )

    invalid_msgs = get_messages_list(conn, structural_status="REQUIRES_REVIEW")["messages"]

    return {
        "incorrect_disputes": incorrect_disputes,
        "unknown_items": unknown_items,
        "review_cases": review_cases,
        "invalid_messages": invalid_msgs,
        "active_notes": active_notes,
        "withdrawn_notes": withdrawn_notes,
    }


def explain_dispute(conn: sqlite3.Connection, scholarship_id: str, group_key: str) -> dict[str, Any]:
    """Build factual, DB-backed provenance & explanation for a dispute or unknown group."""
    offices = _load_active_offices(conn, scholarship_id)
    if scholarship_id not in offices:
        raise KeyError(scholarship_id)
    o = offices[scholarship_id]
    run_id = _latest_run_id_for_scholarship(conn, scholarship_id)
    if run_id is None:
        raise LookupError("NO_ANALYSIS_RUN")

    gr = conn.execute(
        """
        SELECT group_id, group_key, scholarship_id, field_name, originating_edit_id,
               originating_message_id, status_category, effective_value, official_value_snapshot
        FROM correction_groups
        WHERE run_id = ? AND scholarship_id = ? AND group_key = ?
        """,
        (run_id, scholarship_id, group_key),
    ).fetchone()
    if gr is None:
        raise LookupError("GROUP_NOT_FOUND")

    affected_rows = conn.execute(
        "SELECT message_id FROM correction_group_members WHERE group_id = ? ORDER BY message_id ASC",
        (gr["group_id"],),
    ).fetchall()
    affected_ids = [r["message_id"] for r in affected_rows]

    # Walk parent->child chain from originating_message_id back to root
    all_msgs = _load_messages(conn)
    chain_reversed: list[CanonicalMessage] = []
    seen: set[str] = set()
    curr_id: Optional[str] = gr["originating_message_id"]
    while curr_id is not None and curr_id not in seen and curr_id in all_msgs:
        seen.add(curr_id)
        m = all_msgs[curr_id]
        chain_reversed.append(m)
        curr_id = m.parent_message_id
    chain = list(reversed(chain_reversed))

    field_name = gr["field_name"]
    path_steps: list[dict[str, Any]] = []
    timeline: list[dict[str, Any]] = []

    for idx, m in enumerate(chain):
        matching_edits = [e for e in m.edits if e.field_name == field_name]
        if matching_edits:
            last_edit = matching_edits[-1]
            op = last_edit.operation
            val = last_edit.new_value
            eid = last_edit.edit_id
            if idx == 0 and m.parent_message_id is None:
                event_label = "ROOT_INITIALIZATION"
                detail = f"Original message {m.message_id} set {field_name} to '{val}' (edit {eid})."
            elif op == "DELETE":
                event_label = "EXPLICIT_DELETE"
                detail = f"Message {m.message_id} explicitly deleted {field_name} (edit {eid}), making the value UNKNOWN."
            else:
                event_label = "EXPLICIT_SET"
                detail = f"Message {m.message_id} set {field_name} to '{val}' (edit {eid})."
        else:
            op = "INHERIT"
            val = None
            eid = None
            event_label = "INHERITED"
            detail = f"Message {m.message_id} omitted {field_name}, inheriting its parent's state."

        path_steps.append(
            {
                "message_id": m.message_id,
                "parent_message_id": m.parent_message_id,
                "is_root": m.parent_message_id is None,
                "operation": op,
                "edit_id": eid,
                "value": val,
                "is_origin": m.message_id == gr["originating_message_id"],
            }
        )
        timeline.append({"step_type": event_label, "message_id": m.message_id, "edit_id": eid, "detail": detail})

    downstream_only = [mid for mid in affected_ids if mid != gr["originating_message_id"]]
    if downstream_only:
        timeline.append(
            {
                "step_type": "DOWNSTREAM_INHERITANCE",
                "message_id": ", ".join(downstream_only),
                "edit_id": gr["originating_edit_id"],
                "detail": f"Downstream message(s) [{', '.join(downstream_only)}] omitted {field_name} and inherited this state without changing it.",
            }
        )

    official_val = gr["official_value_snapshot"]
    effective_val = gr["effective_value"]
    status = gr["status_category"]

    if status == "INCORRECT":
        explanation = (
            f"Classified as INCORRECT because effective {field_name} '{effective_val}' differs from active "
            f"official record v{o.version} ('{official_val}'). Introduced by message '{gr['originating_message_id']}' "
            f"(edit {gr['originating_edit_id']})."
        )
        timeline.append(
            {
                "step_type": "OFFICIAL_COMPARISON",
                "message_id": gr["originating_message_id"],
                "edit_id": gr["originating_edit_id"],
                "detail": f"Compared '{effective_val}' against official v{o.version} value '{official_val}' -> INCORRECT mismatch.",
            }
        )
    else:
        explanation = (
            f"Classified as UNKNOWN (NOT INCORRECT) because {field_name} was explicitly deleted or absent at root "
            f"via message '{gr['originating_message_id']}' (edit {gr['originating_edit_id']}). Official v{o.version} "
            f"value is '{official_val}', which should be confirmed with students rather than calling the field wrong."
        )
        timeline.append(
            {
                "step_type": "UNKNOWN_CLASSIFICATION",
                "message_id": gr["originating_message_id"],
                "edit_id": gr["originating_edit_id"],
                "detail": f"Field {field_name} cannot be established as a known value -> UNKNOWN (kept strictly separate from INCORRECT).",
            }
        )

    note_row = conn.execute(
        """
        SELECT note_id, note_category, status, note_text, created_office_version,
               withdrawn_office_version, withdrawal_reason, created_at, withdrawn_at
        FROM correction_notes
        WHERE group_key = ?
        ORDER BY note_id DESC LIMIT 1
        """,
        (group_key,),
    ).fetchone()
    associated_note = (
        {
            "note_id": note_row["note_id"],
            "note_category": note_row["note_category"],
            "status": note_row["status"],
            "note_text": note_row["note_text"],
            "created_office_version": note_row["created_office_version"],
            "withdrawn_office_version": note_row["withdrawn_office_version"],
            "withdrawal_reason": note_row["withdrawal_reason"],
            "created_at": note_row["created_at"],
            "withdrawn_at": note_row["withdrawn_at"],
        }
        if note_row
        else None
    )
    if associated_note:
        timeline.append(
            {
                "step_type": f"NOTE_{associated_note['status']}",
                "message_id": f"Note #{associated_note['note_id']}",
                "edit_id": gr["originating_edit_id"],
                "detail": (
                    associated_note["withdrawal_reason"]
                    if associated_note["status"] == "WITHDRAWN" and associated_note["withdrawal_reason"]
                    else f"Associated {associated_note['note_category']} Note #{associated_note['note_id']} is {associated_note['status']} (created v{associated_note['created_office_version']})."
                ),
            }
        )

    return {
        "scholarship_id": scholarship_id,
        "field_name": field_name,
        "office_version": o.version,
        "official_value": official_val,
        "effective_value": effective_val,
        "status": status,
        "originating_message_id": gr["originating_message_id"],
        "originating_edit_id": gr["originating_edit_id"],
        "parent_child_path": path_steps,
        "affected_message_ids": affected_ids,
        "explanation": explanation,
        "associated_note": associated_note,
        "timeline": timeline,
    }


def preview_office_update(
    conn: sqlite3.Connection,
    scholarship_id: str,
    new_fee_raw: Any,
    new_deadline_raw: Any,
    reason: Optional[str] = None,
) -> dict[str, Any]:
    """
    Strictly READ-ONLY impact simulation of a proposed office record update.
    Guarantees ZERO writes to SQLite (no office_records, correction_notes, field_states, or audit_logs mutations).
    Uses the exact same run_full_analysis() logic as apply_office_update().
    """
    active_offices = _load_active_offices(conn)
    if scholarship_id not in active_offices:
        raise KeyError(scholarship_id)

    prev_office = active_offices[scholarship_id]
    new_fee = normalize_fee(new_fee_raw) if new_fee_raw is not None else prev_office.official_fee
    new_deadline = normalize_deadline(new_deadline_raw) if new_deadline_raw is not None else prev_office.official_deadline

    if new_fee == prev_office.official_fee and new_deadline == prev_office.official_deadline:
        raise ValueError("Proposed office values match the current active record (no changes to preview).")

    prev_run_id = _latest_run_id_for_scholarship(conn, scholarship_id)
    prev_states: dict[tuple[str, str], str] = {}
    if prev_run_id is not None:
        prev_rows = conn.execute(
            """
            SELECT fs.message_id, fs.field_name, fs.evaluation_status
            FROM field_states fs
            JOIN messages m ON fs.message_id = m.message_id
            WHERE fs.run_id = ? AND m.scholarship_id = ?
            """,
            (prev_run_id, scholarship_id),
        ).fetchall()
        prev_states = {(r["message_id"], r["field_name"]): r["evaluation_status"] for r in prev_rows}

    clean_messages = _load_messages(conn)
    quarantined_ids = _load_quarantined_ids(conn)
    graph_messages = {mid: m for mid, m in clean_messages.items() if mid not in quarantined_ids}

    proposed_version = prev_office.version + 1
    proposed_office = CanonicalOffice(
        scholarship_id=scholarship_id,
        name=prev_office.name,
        record_id=prev_office.record_id,
        version=proposed_version,
        official_fee=new_fee,
        official_deadline=new_deadline,
        change_reason=reason,
    )
    sim_offices = dict(active_offices)
    sim_offices[scholarship_id] = proposed_office

    _valid_order, _invalid_reason, evaluations, groups, _review_cases = run_full_analysis(
        active_offices=sim_offices,
        clean_messages=graph_messages,
        quarantined_ids=quarantined_ids,
    )

    scoped_groups = [g for g in groups if g.scholarship_id == scholarship_id]
    new_groups_by_key = {g.group_key: g for g in scoped_groups}

    prev_active_rows = conn.execute(
        """
        SELECT n.note_id, n.group_key, n.field_name, n.note_category, n.note_text,
               n.created_office_version, g.effective_value, g.official_value_snapshot
        FROM correction_notes n
        JOIN correction_groups g ON n.group_id = g.group_id
        WHERE n.status = 'ACTIVE' AND n.scholarship_id = ?
        ORDER BY n.group_key ASC
        """,
        (scholarship_id,),
    ).fetchall()
    prev_active_by_key = {r["group_key"]: r for r in prev_active_rows}

    existing_active_notes = [
        {
            "note_id": r["note_id"],
            "group_key": r["group_key"],
            "field_name": r["field_name"],
            "note_category": r["note_category"],
            "effective_value": r["effective_value"],
            "official_value": r["official_value_snapshot"],
            "created_office_version": r["created_office_version"],
        }
        for r in prev_active_rows
    ]

    expected_withdraw: list[dict[str, Any]] = []
    expected_keep: list[dict[str, Any]] = []
    expected_new_incorrect: list[dict[str, Any]] = []
    expected_new_unknown: list[dict[str, Any]] = []

    for old_key in sorted(prev_active_by_key.keys()):
        old_row = prev_active_by_key[old_key]
        if old_key not in new_groups_by_key:
            prev_val = prev_office.official_fee if old_row["field_name"] == "fee" else prev_office.official_deadline
            new_val = proposed_office.official_fee if old_row["field_name"] == "fee" else proposed_office.official_deadline
            expected_withdraw.append(
                {
                    "note_id": old_row["note_id"],
                    "group_key": old_key,
                    "field_name": old_row["field_name"],
                    "effective_value": old_row["effective_value"],
                    "expected_reason": (
                        f"Office record updated v{prev_office.version} -> v{proposed_version}: "
                        f"{old_row['field_name']} changed from '{prev_val}' to '{new_val}'; "
                        f"effective value '{old_row['effective_value']}' now matches official record."
                    ),
                }
            )
        else:
            expected_keep.append(
                {
                    "note_id": old_row["note_id"],
                    "group_key": old_key,
                    "field_name": old_row["field_name"],
                    "note_category": old_row["note_category"],
                    "affected_message_ids": list(new_groups_by_key[old_key].affected_message_ids),
                }
            )

    for new_key in sorted(new_groups_by_key.keys()):
        if new_key not in prev_active_by_key:
            g = new_groups_by_key[new_key]
            item = {
                "group_key": g.group_key,
                "field_name": g.field_name,
                "originating_edit_id": g.originating_edit_id,
                "originating_message_id": g.originating_message_id,
                "effective_value": g.effective_value,
                "official_value": g.official_value,
                "affected_message_ids": list(g.affected_message_ids),
                "note_category": g.note_category,
            }
            if g.status_category == "INCORRECT":
                expected_new_incorrect.append(item)
            else:
                expected_new_unknown.append(item)

    changed_decisions: list[dict[str, Any]] = []
    for ev in evaluations:
        if ev.scholarship_id != scholarship_id:
            continue
        old_st = prev_states.get((ev.message_id, ev.field_name))
        if old_st is not None and old_st != ev.evaluation_status:
            changed_decisions.append(
                {
                    "message_id": ev.message_id,
                    "field_name": ev.field_name,
                    "previous_status": old_st,
                    "new_status": ev.evaluation_status,
                    "effective_value": ev.effective_value,
                    "official_value": ev.official_value,
                }
            )
    changed_decisions.sort(key=lambda d: (d["message_id"], d["field_name"]))

    return {
        "read_only_preview": True,
        "scholarship_id": scholarship_id,
        "current_office": {
            "version": prev_office.version,
            "official_fee": prev_office.official_fee,
            "official_deadline": prev_office.official_deadline,
        },
        "proposed_office": {
            "version": proposed_version,
            "official_fee": proposed_office.official_fee,
            "official_deadline": proposed_office.official_deadline,
            "reason": reason,
        },
        "existing_active_notes": existing_active_notes,
        "notes_expected_to_withdraw": expected_withdraw,
        "notes_expected_to_stay_active": expected_keep,
        "new_incorrect_groups_expected": expected_new_incorrect,
        "new_unknown_groups_expected": expected_new_unknown,
        "changed_decisions": changed_decisions,
        "recalculation_summary": {
            "notes_withdrawn": len(expected_withdraw),
            "notes_kept_active": len(expected_keep),
            "notes_created": len(expected_new_incorrect) + len(expected_new_unknown),
            "messages_changed_decision": len(changed_decisions),
        },
    }


def build_evidence_report(conn: sqlite3.Connection, scholarship_id: str) -> dict[str, Any]:
    """Assemble factual local evidence report from real SQLite records (not legally certified)."""
    offices = _load_active_offices(conn, scholarship_id)
    if scholarship_id not in offices:
        raise KeyError(scholarship_id)
    o = offices[scholarship_id]
    msgs = get_messages_list(conn, scholarship_id=scholarship_id)["messages"]
    valid_count = sum(1 for m in msgs if m["structural_status"] == "VALID")
    invalid_count = sum(1 for m in msgs if m["structural_status"] != "VALID")
    disputes = get_disputes(conn, scholarship_id)
    corrections = get_corrections(conn, scholarship_id)
    audit = get_audit(conn, scholarship_id)

    return {
        "project_name": "SCHOLARTRACE",
        "event": "PVG Tech-Fiesta 2026 — Digital Trust (PS1)",
        "disclaimer": "Generated locally from SCHOLARTRACE SQLite records for operational review and demonstration. This report is NOT legally certified.",
        "generated_at": utc_now(),
        "scholarship_id": scholarship_id,
        "scholarship_name": o.name or scholarship_id,
        "active_official_record": {
            "version": o.version,
            "official_fee": o.official_fee,
            "official_deadline": o.official_deadline,
        },
        "message_summary": {
            "total_messages": len(msgs),
            "valid_messages": valid_count,
            "invalid_chain_messages": invalid_count,
        },
        "invalid_chains": [m for m in msgs if m["structural_status"] != "VALID"],
        "incorrect_disputes": disputes["incorrect_disputes"],
        "unknown_clarifications": disputes["unknown_items"],
        "review_cases": disputes["requires_review"],
        "active_correction_notes": [n for n in corrections["notes"] if n["status"] == "ACTIVE"],
        "withdrawn_correction_notes": [n for n in corrections["notes"] if n["status"] == "WITHDRAWN"],
        "office_update_history": audit["office_versions"],
        "audit_events": audit["audit_logs"],
    }
