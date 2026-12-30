from __future__ import annotations

import csv
import io
import json
from typing import Any

DELETE_MARKERS = {"DELETE", "DELETED", "__DELETE__"}


class AdapterError(ValueError):
    """Raised when uploaded file bytes cannot be parsed into raw records."""


def _pick(d: dict[str, Any], *keys: str) -> tuple[bool, Any]:
    """Return (present, value) for the first matching key in dict."""
    for k in keys:
        if k in d:
            return True, d[k]
    return False, None


def normalize_raw_office(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise AdapterError("Each office record must be an object.")
    _, sch_id = _pick(raw, "scholarship_id", "scholarshipId", "id")
    _, name = _pick(raw, "name", "scholarship_name", "title")
    _, fee = _pick(raw, "official_fee", "fee")
    _, deadline = _pick(raw, "official_deadline", "deadline")
    _, reason = _pick(raw, "change_reason", "reason")
    return {
        "scholarship_id": sch_id,
        "name": name,
        "official_fee": fee,
        "official_deadline": deadline,
        "change_reason": reason or "Initial import",
        "raw": raw,
    }


def extract_explicit_edits(raw: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Extract explicit field edits strictly distinguishing OMITTED from DELETE.

    Supported explicit shapes:
    1) `edits` / `field_edits` list:
       [{"edit_id"?, "field_name"|"field", "operation"|"op": "SET"|"DELETE", "value"|"new_value"?}]
    2) Explicit per-field op/value columns (typical CSV/flat JSON):
       fee_op / fee_operation + fee_value / fee
       deadline_op / deadline_operation + deadline_value / deadline
    3) Flat JSON delta keys (`fee`, `deadline`) where:
       - key ABSENT -> omitted (inherits parent; zero edit emitted)
       - key present with explicit `null` -> DELETE
       - key present with {"operation"|"op": "DELETE"} -> DELETE
       - key present with DELETE sentinel ("DELETE" / "DELETED" / "__DELETE__") -> DELETE
       - key present with value -> SET
    """
    warnings: list[str] = []
    edits: list[dict[str, Any]] = []

    has_edits_list, edits_list = _pick(raw, "edits", "field_edits")
    if has_edits_list and edits_list is not None:
        if not isinstance(edits_list, list):
            raise AdapterError("Message 'edits' field must be a list.")
        for idx, item in enumerate(edits_list, start=1):
            if not isinstance(item, dict):
                edits.append({"edit_id": None, "field_name": None, "operation": None, "value": item, "seq": idx})
                continue
            _, edit_id = _pick(item, "edit_id", "id")
            _, field_name = _pick(item, "field_name", "field")
            _, operation = _pick(item, "operation", "op", "action")
            has_val, val = _pick(item, "new_value", "value")
            _, seq = _pick(item, "edit_sequence", "seq", "sequence")
            edits.append(
                {
                    "edit_id": edit_id,
                    "field_name": field_name,
                    "operation": operation,
                    "value": val if has_val else None,
                    "has_value_key": has_val,
                    "seq": seq if seq is not None else idx,
                }
            )
        return edits, warnings

    # Check explicit op columns or flat delta keys for fee & deadline
    for field in ("fee", "deadline"):
        has_op, op_val = _pick(raw, f"{field}_op", f"{field}_operation")
        if has_op and op_val is not None and str(op_val).strip() != "":
            op_clean = str(op_val).strip().upper()
            if op_clean in ("OMIT", "OMITTED", "INHERIT", "NONE"):
                continue
            has_v, v = _pick(raw, f"{field}_value", field)
            edits.append(
                {
                    "edit_id": raw.get(f"{field}_edit_id"),
                    "field_name": field,
                    "operation": op_clean,
                    "value": v if has_v else None,
                    "has_value_key": has_v and v is not None and str(v).strip() != "",
                    "seq": 1,
                }
            )
            continue

        has_flat, flat_val = _pick(raw, field)
        if not has_flat:
            # Key absent -> strictly OMITTED (inherit parent state)
            continue

        if isinstance(flat_val, dict):
            _, op = _pick(flat_val, "operation", "op", "action")
            has_v, v = _pick(flat_val, "new_value", "value")
            edits.append(
                {
                    "edit_id": flat_val.get("edit_id"),
                    "field_name": field,
                    "operation": str(op).strip().upper() if op is not None else None,
                    "value": v if has_v else None,
                    "has_value_key": has_v and v is not None,
                    "seq": 1,
                }
            )
        elif flat_val is None:
            # Key explicitly present as JSON null -> explicit DELETE
            edits.append(
                {
                    "edit_id": None,
                    "field_name": field,
                    "operation": "DELETE",
                    "value": None,
                    "has_value_key": False,
                    "seq": 1,
                }
            )
        elif isinstance(flat_val, str) and flat_val.strip().upper() in DELETE_MARKERS:
            edits.append(
                {
                    "edit_id": None,
                    "field_name": field,
                    "operation": "DELETE",
                    "value": None,
                    "has_value_key": False,
                    "seq": 1,
                }
            )
        elif isinstance(flat_val, str) and flat_val.strip() == "":
            # In CSV flat mode empty cell means omitted; in JSON empty string is ambiguous so let validator flag it
            if raw.get("_from_csv"):
                continue
            edits.append(
                {
                    "edit_id": None,
                    "field_name": field,
                    "operation": "SET",
                    "value": flat_val,
                    "has_value_key": True,
                    "seq": 1,
                }
            )
        else:
            edits.append(
                {
                    "edit_id": None,
                    "field_name": field,
                    "operation": "SET",
                    "value": flat_val,
                    "has_value_key": True,
                    "seq": 1,
                }
            )

    return edits, warnings


def normalize_raw_message(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise AdapterError("Each message record must be an object.")
    _, msg_id = _pick(raw, "message_id", "messageId", "id")
    _, sch_id = _pick(raw, "scholarship_id", "scholarshipId")
    _, parent_id = _pick(raw, "parent_message_id", "parentMessageId", "parent_id", "parentId", "parent")
    explicit_edits, _ = extract_explicit_edits(raw)
    clean_raw = {k: v for k, v in raw.items() if k != "_from_csv"}
    return {
        "message_id": msg_id,
        "scholarship_id": sch_id,
        "parent_message_id": parent_id,
        "explicit_edits": explicit_edits,
        "raw": clean_raw,
    }


def parse_json_bytes(content: bytes) -> dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AdapterError(f"File must be UTF-8 encoded: {exc}") from exc
    if not text.strip():
        raise AdapterError("Uploaded JSON file is empty.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AdapterError(f"Invalid JSON syntax: {exc.msg} (line {exc.lineno}, col {exc.colno})") from exc
    return data


def parse_csv_bytes(content: bytes) -> list[dict[str, Any]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AdapterError(f"File must be UTF-8 encoded: {exc}") from exc
    if not text.strip():
        raise AdapterError("Uploaded CSV file is empty.")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise AdapterError("CSV file has no header row.")
    rows: list[dict[str, Any]] = []
    for row in reader:
        cleaned = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k is not None}
        cleaned["_from_csv"] = True
        rows.append(cleaned)
    return rows


def extract_dataset_from_json(payload: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not isinstance(payload, dict):
        raise AdapterError("Combined JSON dataset must be an object with office_records and messages arrays.")
    _, offices = _pick(payload, "office_records", "offices", "scholarships")
    _, messages = _pick(payload, "messages", "forwards", "records")
    if offices is None and messages is None:
        raise AdapterError("JSON payload must contain 'office_records' and/or 'messages' arrays.")
    if offices is not None and not isinstance(offices, list):
        raise AdapterError("'office_records' must be a JSON array.")
    if messages is not None and not isinstance(messages, list):
        raise AdapterError("'messages' must be a JSON array.")
    return offices or [], messages or []
