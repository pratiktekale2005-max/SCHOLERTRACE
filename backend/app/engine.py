from __future__ import annotations

import hashlib
import json
from collections import deque
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from .models import (
    VALID_FIELDS,
    VALID_OPERATIONS,
    CanonicalEdit,
    CanonicalMessage,
    CanonicalOffice,
    EvaluationRecord,
    FieldStateRecord,
    GroupRecord,
    ReviewCaseRecord,
)

# Configurable per AMB-10 ("last message that changed the field" vs "explicit no-op restatement").
# Default True honors literal wording: "Trace discrepancies to the last message that changed the field."
DEFAULT_NOOP_PRESERVES_ORIGIN = True


def _is_blank(val: Any) -> bool:
    return val is None or (isinstance(val, str) and val.strip() == "")


def normalize_id(val: Any) -> Optional[str]:
    if _is_blank(val):
        return None
    return str(val).strip()


def normalize_fee(val: Any) -> str:
    """
    Normalize fee deterministically using Decimal (never float rounding).
    IMPORTANT: fee = 0 is valid (free scholarship / fee waiver) and must NOT be treated as falsy/empty!
    """
    if val is None or isinstance(val, bool):
        raise ValueError("Fee cannot be empty or boolean.")
    raw = str(val).strip()
    if raw == "":
        raise ValueError("Fee cannot be blank.")
    # Strip common harmless currency separators/symbols only if strictly numeric after stripping
    cleaned = raw.replace(",", "")
    if cleaned.startswith(("₹", "$")):
        cleaned = cleaned[1:].strip()
    if cleaned.upper().startswith("INR"):
        cleaned = cleaned[3:].strip()
    try:
        dec = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Fee '{raw}' is not a valid number.") from exc
    if not dec.is_finite():
        raise ValueError(f"Fee '{raw}' must be a finite number.")
    if dec < 0:
        raise ValueError(f"Fee '{raw}' cannot be negative.")
    # Canonical string: "5000" for 5000 or 5000.00; "5000.5" for 5000.50
    normalized = dec.normalize()
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def normalize_deadline(val: Any) -> str:
    """Normalize deadline to canonical ISO-8601 YYYY-MM-DD (preserving time if explicitly non-midnight)."""
    if val is None or isinstance(val, bool):
        raise ValueError("Deadline cannot be empty or boolean.")
    raw = str(val).strip()
    if raw == "":
        raise ValueError("Deadline cannot be blank.")

    # Try strict ISO date first
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError:
        pass

    # Try ISO datetime
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.hour == 0 and dt.minute == 0 and dt.second == 0 and dt.microsecond == 0 and dt.tzinfo is None:
            return dt.date().isoformat()
        return dt.isoformat()
    except ValueError:
        pass

    # Try common unambiguous DD/MM/YYYY or DD-MM-YYYY
    for fmt in ("%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue

    raise ValueError(f"Deadline '{raw}' is not a valid date (expected YYYY-MM-DD).")


def normalize_field_value(field_name: str, val: Any) -> str:
    if field_name == "fee":
        return normalize_fee(val)
    if field_name == "deadline":
        return normalize_deadline(val)
    raise ValueError(f"Unsupported field '{field_name}'.")


def message_fingerprint(msg: CanonicalMessage) -> str:
    """Order-independent canonical content hash for identical-vs-conflicting duplicate detection."""
    payload = {
        "message_id": msg.message_id,
        "scholarship_id": msg.scholarship_id,
        "parent_message_id": msg.parent_message_id,
        "edits": [
            {
                "field_name": e.field_name,
                "operation": e.operation,
                "new_value": e.new_value,
                "edit_sequence": e.edit_sequence,
            }
            for e in sorted(msg.edits, key=lambda x: (x.field_name, x.edit_sequence, x.operation, x.new_value or ""))
        ],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


# ==============================================================================
# MODULE A — Input Validation & Canonicalization
# ==============================================================================

def validate_and_normalize(
    raw_office_records: list[dict[str, Any]],
    raw_messages: list[dict[str, Any]],
    existing_scholarships: dict[str, CanonicalOffice] | None = None,
    existing_messages: dict[str, CanonicalMessage] | None = None,
) -> tuple[
    dict[str, CanonicalOffice],
    dict[str, CanonicalMessage],
    set[str],
    list[dict[str, Any]],
    list[ReviewCaseRecord],
    int,
]:
    """
    Returns:
      (valid_offices, clean_messages, quarantined_ids, errors_and_warnings, review_cases, rejected_msg_count)
    """
    errors: list[dict[str, Any]] = []
    review_cases: list[ReviewCaseRecord] = []
    valid_offices: dict[str, CanonicalOffice] = dict(existing_scholarships or {})
    new_offices: dict[str, CanonicalOffice] = {}
    rejected_msg_count = 0

    # 1. Validate official office records (deterministically sorted by key)
    indexed_offices = list(enumerate(raw_office_records, start=1))
    indexed_offices.sort(key=lambda pair: str(pair[1].get("scholarship_id") or ""))

    for row_idx, rec in indexed_offices:
        sch_id = normalize_id(rec.get("scholarship_id"))
        if sch_id is None:
            errors.append({"record_ref": f"office[{row_idx}]", "severity": "ERROR", "code": "MISSING_SCHOLARSHIP_ID", "message": "Office record is missing scholarship_id."})
            continue
        try:
            norm_fee = normalize_fee(rec.get("official_fee"))
            norm_dl = normalize_deadline(rec.get("official_deadline"))
        except ValueError as exc:
            errors.append({"record_ref": f"office[{sch_id}]", "severity": "ERROR", "code": "INVALID_OFFICE_FIELD", "message": str(exc)})
            continue

        candidate = CanonicalOffice(
            scholarship_id=sch_id,
            official_fee=norm_fee,
            official_deadline=norm_dl,
            name=normalize_id(rec.get("name")),
            version=1,
            change_reason=normalize_id(rec.get("change_reason")) or "Initial import",
        )
        if sch_id in valid_offices:
            existing = valid_offices[sch_id]
            if existing.official_fee == candidate.official_fee and existing.official_deadline == candidate.official_deadline:
                errors.append({"record_ref": f"office[{sch_id}]", "severity": "WARNING", "code": "DUPLICATE_IDENTICAL_OFFICE", "message": f"Identical office record for '{sch_id}' deduplicated."})
            else:
                errors.append({"record_ref": f"office[{sch_id}]", "severity": "ERROR", "code": "CONFLICTING_OFFICE_RECORD", "message": f"Conflicting office record for '{sch_id}'; existing record retained."})
            continue

        valid_offices[sch_id] = candidate
        new_offices[sch_id] = candidate

    # 2. Validate messages & explicit field edits
    messages_by_id: dict[str, list[CanonicalMessage]] = {}
    if existing_messages:
        for mid, emsg in existing_messages.items():
            messages_by_id.setdefault(mid, []).append(emsg)

    for row_idx, raw_msg in enumerate(raw_messages, start=1):
        msg_id = normalize_id(raw_msg.get("message_id"))
        if msg_id is None:
            rejected_msg_count += 1
            errors.append({"record_ref": f"message[{row_idx}]", "severity": "ERROR", "code": "MISSING_MESSAGE_ID", "message": "Message record is missing message_id."})
            continue

        sch_id = normalize_id(raw_msg.get("scholarship_id"))
        if sch_id is None:
            rejected_msg_count += 1
            errors.append({"record_ref": msg_id, "severity": "ERROR", "code": "MISSING_SCHOLARSHIP_ID", "message": f"Message '{msg_id}' is missing scholarship_id."})
            continue

        if sch_id not in valid_offices:
            rejected_msg_count += 1
            errors.append({"record_ref": msg_id, "severity": "ERROR", "code": "UNKNOWN_SCHOLARSHIP", "message": f"Message '{msg_id}' references unknown scholarship_id '{sch_id}'."})
            continue

        parent_id = normalize_id(raw_msg.get("parent_message_id"))
        parsed_edits: list[CanonicalEdit] = []
        edit_failed = False
        seen_field_seq: set[tuple[str, int]] = set()
        seen_fields_unsequenced: set[str] = set()
        raw_edits = raw_msg.get("explicit_edits") or []

        for e_idx, edit in enumerate(raw_edits, start=1):
            field_raw = normalize_id(edit.get("field_name"))
            field_name = field_raw.lower() if field_raw is not None else None
            if field_name not in VALID_FIELDS:
                errors.append({"record_ref": msg_id, "severity": "ERROR", "code": "INVALID_FIELD_NAME", "message": f"Unsupported field '{field_raw}' in message '{msg_id}' (expected fee or deadline)."})
                edit_failed = True
                continue

            op_raw = normalize_id(edit.get("operation"))
            op = op_raw.upper() if op_raw is not None else None
            if op not in VALID_OPERATIONS:
                errors.append({"record_ref": msg_id, "severity": "ERROR", "code": "INVALID_OPERATION", "message": f"Invalid operation '{op_raw}' for field '{field_name}' in message '{msg_id}' (expected SET or DELETE)."})
                edit_failed = True
                continue

            try:
                seq = int(edit.get("seq") or e_idx)
            except (TypeError, ValueError):
                seq = e_idx

            if (field_name, seq) in seen_field_seq or field_name in seen_fields_unsequenced:
                review_cases.append(
                    ReviewCaseRecord(
                        scholarship_id=sch_id,
                        case_type="DUPLICATE_FIELD_EDIT",
                        root_message_id=msg_id,
                        affected_message_ids=(msg_id,),
                        details=f"Message '{msg_id}' contains multiple edits for field '{field_name}'. Isolated for manual review.",
                        raw_variants=[raw_msg.get("raw", raw_msg)],
                    )
                )
                edit_failed = True
                continue

            seen_field_seq.add((field_name, seq))
            seen_fields_unsequenced.add(field_name)

            raw_edit_id = normalize_id(edit.get("edit_id"))
            edit_id = raw_edit_id if raw_edit_id else (f"{msg_id}:{field_name}" if seq == 1 else f"{msg_id}:{field_name}:{seq}")
            raw_val = edit.get("value")

            if op == "SET":
                try:
                    norm_val = normalize_field_value(field_name, raw_val)
                except ValueError as exc:
                    errors.append({"record_ref": msg_id, "severity": "ERROR", "code": "INVALID_FIELD_VALUE", "message": f"Message '{msg_id}' ({field_name}): {exc}"})
                    edit_failed = True
                    continue
                parsed_edits.append(
                    CanonicalEdit(
                        edit_id=edit_id,
                        field_name=field_name,
                        operation="SET",
                        new_value=norm_val,
                        raw_value=None if raw_val is None else str(raw_val),
                        edit_sequence=seq,
                    )
                )
            else:
                # Explicit DELETE -> new_value MUST be None
                if edit.get("has_value_key") and not _is_blank(raw_val):
                    errors.append({"record_ref": msg_id, "severity": "WARNING", "code": "DELETE_HAS_VALUE_IGNORED", "message": f"DELETE edit for '{field_name}' in message '{msg_id}' included value '{raw_val}', which was ignored."})
                parsed_edits.append(
                    CanonicalEdit(
                        edit_id=edit_id,
                        field_name=field_name,
                        operation="DELETE",
                        new_value=None,
                        raw_value=None if raw_val is None else str(raw_val),
                        edit_sequence=seq,
                    )
                )

        if edit_failed:
            rejected_msg_count += 1
            continue

        sorted_edits = tuple(sorted(parsed_edits, key=lambda e: (e.field_name, e.edit_sequence, e.edit_id)))
        canonical_msg = CanonicalMessage(
            message_id=msg_id,
            scholarship_id=sch_id,
            parent_message_id=parent_id,
            edits=sorted_edits,
            raw_payload=raw_msg.get("raw", raw_msg),
        )
        messages_by_id.setdefault(msg_id, []).append(canonical_msg)

    # 3. Deterministic duplicate resolution (upload-order independent!)
    clean_messages: dict[str, CanonicalMessage] = {}
    quarantined_ids: set[str] = set()

    for msg_id in sorted(messages_by_id.keys()):
        variants = messages_by_id[msg_id]
        if len(variants) == 1:
            clean_messages[msg_id] = variants[0]
            continue

        fingerprints = {message_fingerprint(v) for v in variants}
        if len(fingerprints) == 1:
            # Identical duplicate (AMB-01) -> keep single canonical record + warning
            clean_messages[msg_id] = variants[0]
            errors.append(
                {
                    "record_ref": msg_id,
                    "severity": "WARNING",
                    "code": "DUPLICATE_IDENTICAL_MESSAGE",
                    "message": f"Message '{msg_id}' appeared {len(variants)} times with identical content; deduplicated.",
                }
            )
        else:
            # Conflicting duplicate (AMB-02) -> quarantine ALL variants (never first/last wins!)
            quarantined_ids.add(msg_id)
            sch_set = sorted({v.scholarship_id for v in variants})
            sorted_variants = sorted(
                [v.raw_payload for v in variants],
                key=lambda d: json.dumps(d, sort_keys=True, default=str),
            )
            review_cases.append(
                ReviewCaseRecord(
                    scholarship_id=sch_set[0] if len(sch_set) == 1 else None,
                    case_type="CONFLICTING_DUPLICATE_ID",
                    root_message_id=msg_id,
                    affected_message_ids=(msg_id,),
                    details=f"Message ID '{msg_id}' appeared {len(variants)} times with conflicting content. All variants quarantined for manual review.",
                    raw_variants=sorted_variants,
                )
            )

    return new_offices, clean_messages, quarantined_ids, errors, review_cases, rejected_msg_count


# ==============================================================================
# MODULE B — Graph Reconstruction & Invalid Chain Isolation
# ==============================================================================

def _classify_cycle_membership(start_id: str, clean_messages: dict[str, CanonicalMessage]) -> str:
    """Distinguish direct cycle members from nodes descending off a cycle."""
    path: list[str] = []
    pos: dict[str, int] = {}
    curr: Optional[str] = start_id
    while curr is not None and curr in clean_messages:
        if curr in pos:
            cycle_nodes = set(path[pos[curr] :])
            return "CIRCULAR_CHAIN" if start_id in cycle_nodes else "DESCENDANT_OF_CYCLE"
        pos[curr] = len(path)
        path.append(curr)
        curr = clean_messages[curr].parent_message_id
    return "CIRCULAR_CHAIN"


def _find_invalid_root(msg_id: str, invalid_reason: dict[str, tuple[str, str]], clean_messages: dict[str, CanonicalMessage]) -> str:
    """Find the canonical root node of an invalid component deterministically."""
    curr = msg_id
    seen: set[str] = set()
    while curr not in seen:
        seen.add(curr)
        code, _ = invalid_reason[curr]
        if code in ("SELF_LOOP", "MISSING_PARENT", "PARENT_QUARANTINED", "CROSS_SCHOLARSHIP_PARENT"):
            return curr
        parent = clean_messages[curr].parent_message_id
        if parent is None or parent not in invalid_reason:
            return curr
        if code == "CIRCULAR_CHAIN" and invalid_reason.get(parent, ("", ""))[0] == "CIRCULAR_CHAIN":
            # For pure cycles, pick lexicographically smallest node in loop
            cycle: list[str] = []
            c: Optional[str] = curr
            c_seen: set[str] = set()
            while c is not None and c not in c_seen and c in clean_messages:
                c_seen.add(c)
                cycle.append(c)
                c = clean_messages[c].parent_message_id
            return min(cycle)
        curr = parent
    return min(seen)


def build_graph_and_isolate(
    clean_messages: dict[str, CanonicalMessage],
    quarantined_ids: set[str],
) -> tuple[
    dict[str, list[str]],
    dict[str, list[str]],
    dict[str, tuple[str, str]],
    list[ReviewCaseRecord],
]:
    all_ids = sorted(clean_messages.keys())
    children_map: dict[str, list[str]] = {}
    invalid_reason: dict[str, tuple[str, str]] = {}
    roots_by_scholarship: dict[str, list[str]] = {}

    # 1. Build reverse adjacency & detect immediate link faults
    for msg_id in all_ids:
        msg = clean_messages[msg_id]
        p = msg.parent_message_id

        if p is None:
            roots_by_scholarship.setdefault(msg.scholarship_id, []).append(msg_id)
            continue

        if p == msg_id:
            invalid_reason[msg_id] = ("SELF_LOOP", f"Message '{msg_id}' references itself as its own parent.")
            continue

        if p in quarantined_ids:
            invalid_reason[msg_id] = ("PARENT_QUARANTINED", f"Parent '{p}' is quarantined due to conflicting duplicate records.")
            continue

        if p not in clean_messages:
            invalid_reason[msg_id] = ("MISSING_PARENT", f"Parent message '{p}' was not found in the dataset.")
            continue

        parent_msg = clean_messages[p]
        if parent_msg.scholarship_id != msg.scholarship_id:
            invalid_reason[msg_id] = (
                "CROSS_SCHOLARSHIP_PARENT",
                f"Parent '{p}' belongs to scholarship '{parent_msg.scholarship_id}', not '{msg.scholarship_id}'.",
            )
            continue

        children_map.setdefault(p, []).append(msg_id)

    for p in list(children_map.keys()):
        children_map[p].sort()

    # 2. Propagate invalid status to ALL descendants of invalid nodes (iterative BFS)
    q: deque[str] = deque(sorted(invalid_reason.keys()))
    while q:
        curr = q.popleft()
        parent_code, _ = invalid_reason[curr]
        for child_id in children_map.get(curr, []):
            if child_id not in invalid_reason:
                invalid_reason[child_id] = (
                    "ANCESTOR_INVALID",
                    f"Descends from invalid message '{curr}' ({parent_code}).",
                )
                q.append(child_id)

    # 3. Valid BFS traversal from valid roots (guaranteed acyclic)
    valid_order_by_scholarship: dict[str, list[str]] = {}
    visited_valid: set[str] = set()

    for sch_id in sorted(roots_by_scholarship.keys()):
        bfs = deque(sorted(roots_by_scholarship[sch_id]))
        order: list[str] = []
        while bfs:
            curr = bfs.popleft()
            if curr in invalid_reason or curr in visited_valid:
                continue
            visited_valid.add(curr)
            order.append(curr)
            for child_id in children_map.get(curr, []):
                if child_id not in invalid_reason:
                    bfs.append(child_id)
        valid_order_by_scholarship[sch_id] = order

    # 4. Any remaining unvisited non-invalid message belongs to a cycle or descends from a cycle
    for msg_id in all_ids:
        if msg_id not in visited_valid and msg_id not in invalid_reason:
            code = _classify_cycle_membership(msg_id, clean_messages)
            if code == "CIRCULAR_CHAIN":
                invalid_reason[msg_id] = ("CIRCULAR_CHAIN", f"Message '{msg_id}' is part of a circular parent-child chain.")
            else:
                invalid_reason[msg_id] = ("DESCENDANT_OF_CYCLE", f"Message '{msg_id}' descends from a circular parent-child chain.")

    # 5. Group invalid nodes deterministically into review cases by root component
    components: dict[str, list[str]] = {}
    for msg_id in sorted(invalid_reason.keys()):
        root_id = _find_invalid_root(msg_id, invalid_reason, clean_messages)
        components.setdefault(root_id, []).append(msg_id)

    review_cases: list[ReviewCaseRecord] = []
    for root_id in sorted(components.keys()):
        members = tuple(sorted(components[root_id]))
        root_code, root_detail = invalid_reason[root_id]
        sch_id = clean_messages[root_id].scholarship_id
        review_cases.append(
            ReviewCaseRecord(
                scholarship_id=sch_id,
                case_type=root_code,
                root_message_id=root_id,
                affected_message_ids=members,
                details=root_detail + (f" ({len(members)} message(s) isolated in this component.)" if len(members) > 1 else ""),
            )
        )

    return valid_order_by_scholarship, children_map, invalid_reason, review_cases


# ==============================================================================
# MODULE C — Independent Field-State Tracking Engine
# ==============================================================================

def compute_field_states(
    valid_order_by_scholarship: dict[str, list[str]],
    clean_messages: dict[str, CanonicalMessage],
    noop_preserves_origin: bool = DEFAULT_NOOP_PRESERVES_ORIGIN,
) -> dict[tuple[str, str], FieldStateRecord]:
    field_states: dict[tuple[str, str], FieldStateRecord] = {}

    for sch_id in sorted(valid_order_by_scholarship.keys()):
        for msg_id in valid_order_by_scholarship[sch_id]:
            msg = clean_messages[msg_id]
            # Sort edits by sequence so last edit wins if multiple sequenced edits exist
            edit_by_field: dict[str, CanonicalEdit] = {}
            for e in sorted(msg.edits, key=lambda x: x.edit_sequence):
                edit_by_field[e.field_name] = e

            for field_name in VALID_FIELDS:
                if msg.parent_message_id is None:
                    if field_name in edit_by_field:
                        e = edit_by_field[field_name]
                        if e.operation == "SET":
                            state = FieldStateRecord(
                                effective_value=e.new_value,
                                knowledge_status="KNOWN",
                                originating_edit_id=e.edit_id,
                                last_changing_message_id=msg_id,
                            )
                        else:
                            state = FieldStateRecord(
                                effective_value=None,
                                knowledge_status="UNKNOWN",
                                originating_edit_id=e.edit_id,
                                last_changing_message_id=msg_id,
                            )
                    else:
                        # Root omitted baseline field (AMB-05 safe fallback -> UNKNOWN, never silently skipped)
                        state = FieldStateRecord(
                            effective_value=None,
                            knowledge_status="UNKNOWN",
                            originating_edit_id=f"{msg_id}:{field_name}:MISSING_ROOT",
                            last_changing_message_id=msg_id,
                        )
                else:
                    parent_state = field_states[(msg.parent_message_id, field_name)]
                    if field_name not in edit_by_field:
                        # OMITTED -> Inherit COMPLETE parent state (value, knowledge, origin!)
                        state = FieldStateRecord(
                            effective_value=parent_state.effective_value,
                            knowledge_status=parent_state.knowledge_status,
                            originating_edit_id=parent_state.originating_edit_id,
                            last_changing_message_id=parent_state.last_changing_message_id,
                        )
                    else:
                        e = edit_by_field[field_name]
                        if e.operation == "DELETE":
                            # Explicit DELETE -> UNKNOWN (distinct from omitted & distinct from INCORRECT)
                            state = FieldStateRecord(
                                effective_value=None,
                                knowledge_status="UNKNOWN",
                                originating_edit_id=e.edit_id,
                                last_changing_message_id=msg_id,
                            )
                        else:
                            if (
                                noop_preserves_origin
                                and parent_state.knowledge_status == "KNOWN"
                                and e.new_value == parent_state.effective_value
                            ):
                                state = FieldStateRecord(
                                    effective_value=parent_state.effective_value,
                                    knowledge_status="KNOWN",
                                    originating_edit_id=parent_state.originating_edit_id,
                                    last_changing_message_id=parent_state.last_changing_message_id,
                                )
                            else:
                                state = FieldStateRecord(
                                    effective_value=e.new_value,
                                    knowledge_status="KNOWN",
                                    originating_edit_id=e.edit_id,
                                    last_changing_message_id=msg_id,
                                )

                field_states[(msg_id, field_name)] = state

    return field_states


# ==============================================================================
# MODULE D — Discrepancy Detection
# ==============================================================================

def detect_discrepancies(
    valid_order_by_scholarship: dict[str, list[str]],
    field_states: dict[tuple[str, str], FieldStateRecord],
    invalid_reason: dict[str, tuple[str, str]],
    clean_messages: dict[str, CanonicalMessage],
    active_offices: dict[str, CanonicalOffice],
) -> list[EvaluationRecord]:
    evaluations: list[EvaluationRecord] = []

    for sch_id in sorted(valid_order_by_scholarship.keys()):
        office = active_offices[sch_id]
        for msg_id in sorted(valid_order_by_scholarship[sch_id]):
            for field_name in VALID_FIELDS:
                state = field_states[(msg_id, field_name)]
                official_val = office.official_fee if field_name == "fee" else office.official_deadline

                if state.knowledge_status == "UNKNOWN":
                    status = "UNKNOWN"
                    explanation = (
                        f"Field '{field_name}' is UNKNOWN (explicitly deleted or missing at root via "
                        f"'{state.last_changing_message_id}'). Kept strictly separate from incorrect values."
                    )
                elif state.effective_value == official_val:
                    status = "CORRECT"
                    explanation = (
                        f"Effective {field_name} ({state.effective_value}) matches official record "
                        f"v{office.version} ({official_val})."
                    )
                else:
                    status = "INCORRECT"
                    explanation = (
                        f"Effective {field_name} ({state.effective_value}) differs from official {field_name} "
                        f"({official_val}) in record v{office.version}; last changed by "
                        f"'{state.last_changing_message_id}' (edit {state.originating_edit_id})."
                    )

                evaluations.append(
                    EvaluationRecord(
                        scholarship_id=sch_id,
                        message_id=msg_id,
                        field_name=field_name,
                        office_version=office.version,
                        official_value=official_val,
                        effective_value=state.effective_value,
                        knowledge_status=state.knowledge_status,
                        evaluation_status=status,
                        originating_edit_id=state.originating_edit_id,
                        last_changing_message_id=state.last_changing_message_id,
                        explanation=explanation,
                    )
                )

    for msg_id in sorted(invalid_reason.keys()):
        code, detail = invalid_reason[msg_id]
        sch_id = clean_messages[msg_id].scholarship_id
        office = active_offices.get(sch_id)
        for field_name in VALID_FIELDS:
            official_val = None
            if office is not None:
                official_val = office.official_fee if field_name == "fee" else office.official_deadline
            evaluations.append(
                EvaluationRecord(
                    scholarship_id=sch_id,
                    message_id=msg_id,
                    field_name=field_name,
                    office_version=office.version if office else None,
                    official_value=official_val,
                    effective_value=None,
                    knowledge_status="UNDETERMINED",
                    evaluation_status="REQUIRES_REVIEW",
                    originating_edit_id=None,
                    last_changing_message_id=None,
                    explanation=f"Cannot safely evaluate: {code} — {detail}",
                )
            )

    evaluations.sort(key=lambda e: (e.scholarship_id, e.message_id, e.field_name))
    return evaluations


# ==============================================================================
# MODULE E — Correction Grouping & Minimal Note Generation
# ==============================================================================

def _format_note_text(
    scholarship_id: str,
    field_name: str,
    status_category: str,
    origin_msg: str,
    origin_edit: str,
    effective_value: Optional[str],
    official_value: str,
    office_version: int,
    affected_ids: tuple[str, ...],
) -> str:
    ids_str = ", ".join(affected_ids)
    if status_category == "INCORRECT":
        return (
            f"CORRECTION [{scholarship_id} | {field_name}]: Messages [{ids_str}] carry {field_name} "
            f"'{effective_value}' (last changed at {origin_msg}, edit {origin_edit}). "
            f"Official {field_name} (v{office_version}) is '{official_value}'."
        )
    return (
        f"CLARIFICATION [{scholarship_id} | {field_name}]: Field '{field_name}' is UNKNOWN for messages "
        f"[{ids_str}] (deleted/missing at {origin_msg}, edit {origin_edit}). "
        f"Please verify against official {field_name} (v{office_version}): '{official_value}'."
    )


def group_and_generate_notes(evaluations: list[EvaluationRecord]) -> list[GroupRecord]:
    buckets: dict[tuple[str, str, str], dict[str, Any]] = {}

    for ev in evaluations:
        if ev.evaluation_status not in ("INCORRECT", "UNKNOWN"):
            continue
        assert ev.originating_edit_id is not None
        assert ev.last_changing_message_id is not None
        assert ev.official_value is not None
        assert ev.office_version is not None

        key = (ev.scholarship_id, ev.field_name, ev.originating_edit_id)
        if key not in buckets:
            buckets[key] = {
                "scholarship_id": ev.scholarship_id,
                "field_name": ev.field_name,
                "originating_edit_id": ev.originating_edit_id,
                "originating_message_id": ev.last_changing_message_id,
                "status_category": ev.evaluation_status,
                "effective_value": ev.effective_value,
                "official_value": ev.official_value,
                "office_version": ev.office_version,
                "affected_ids": set(),
            }
        buckets[key]["affected_ids"].add(ev.message_id)

    groups: list[GroupRecord] = []
    for key in sorted(buckets.keys()):
        b = buckets[key]
        affected = tuple(sorted(b["affected_ids"]))
        group_key = f"{b['scholarship_id']}|{b['field_name']}|{b['originating_edit_id']}"
        note_cat = "INCORRECT_CORRECTION" if b["status_category"] == "INCORRECT" else "UNKNOWN_CLARIFICATION"
        note_text = _format_note_text(
            scholarship_id=b["scholarship_id"],
            field_name=b["field_name"],
            status_category=b["status_category"],
            origin_msg=b["originating_message_id"],
            origin_edit=b["originating_edit_id"],
            effective_value=b["effective_value"],
            official_value=b["official_value"],
            office_version=b["office_version"],
            affected_ids=affected,
        )
        groups.append(
            GroupRecord(
                group_key=group_key,
                scholarship_id=b["scholarship_id"],
                field_name=b["field_name"],
                originating_edit_id=b["originating_edit_id"],
                originating_message_id=b["originating_message_id"],
                status_category=b["status_category"],
                effective_value=b["effective_value"],
                official_value=b["official_value"],
                office_version=b["office_version"],
                affected_message_ids=affected,
                note_category=note_cat,
                note_text=note_text,
            )
        )

    return groups


def run_full_analysis(
    active_offices: dict[str, CanonicalOffice],
    clean_messages: dict[str, CanonicalMessage],
    quarantined_ids: set[str],
    noop_preserves_origin: bool = DEFAULT_NOOP_PRESERVES_ORIGIN,
) -> tuple[
    dict[str, list[str]],
    dict[str, tuple[str, str]],
    list[EvaluationRecord],
    list[GroupRecord],
    list[ReviewCaseRecord],
]:
    valid_order, _children, invalid_reason, review_cases = build_graph_and_isolate(clean_messages, quarantined_ids)
    field_states = compute_field_states(valid_order, clean_messages, noop_preserves_origin=noop_preserves_origin)
    evaluations = detect_discrepancies(valid_order, field_states, invalid_reason, clean_messages, active_offices)
    groups = group_and_generate_notes(evaluations)
    return valid_order, invalid_reason, evaluations, groups, review_cases
