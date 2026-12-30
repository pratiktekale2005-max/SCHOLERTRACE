from __future__ import annotations

import csv
import io
import json
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from .adapter import (
    AdapterError,
    extract_dataset_from_json,
    normalize_raw_message,
    normalize_raw_office,
    parse_csv_bytes,
    parse_json_bytes,
)
from .db import get_connection, init_db
from .models import AnalyzeRequest, OfficeUpdateRequest
from .repository import (
    analyze_and_persist,
    apply_office_update,
    build_evidence_report,
    explain_dispute,
    get_audit,
    get_corrections,
    get_disputes,
    get_messages_list,
    get_overview_details,
    get_scholarships_summary,
    get_tree,
    import_dataset,
    preview_office_update,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="SCHOLARTRACE API",
    version="1.0.0",
    description="Offline-first scholarship forwarding-chain analysis & minimal correction generator.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _err(status_code: int, code: str, message: str, details: dict[str, Any] | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details or {}}},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        return _err(exc.status_code, exc.detail["code"], exc.detail.get("message", str(exc.detail)), exc.detail.get("details"))
    return _err(exc.status_code, f"HTTP_{exc.status_code}", str(exc.detail))


@app.get("/health")
def health() -> dict[str, str]:
    conn = get_connection()
    try:
        conn.execute("SELECT 1").fetchone()
        return {"status": "ok", "db": "connected"}
    finally:
        conn.close()


def _parse_upload_file_to_list(filename: str, content: bytes, kind: str) -> list[dict[str, Any]]:
    lower = (filename or "").lower()
    if lower.endswith(".json"):
        parsed = parse_json_bytes(content)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            key = "office_records" if kind == "office" else "messages"
            if key in parsed and isinstance(parsed[key], list):
                return parsed[key]
        raise AdapterError(f"Expected JSON array in {filename}.")
    if lower.endswith(".csv"):
        return parse_csv_bytes(content)
    raise AdapterError(f"Unsupported file type for '{filename}'. Use .json or .csv.")


@app.post("/api/import")
async def api_import(
    request: Request,
    dataset_file: Optional[UploadFile] = File(default=None),
    office_file: Optional[UploadFile] = File(default=None),
    messages_file: Optional[UploadFile] = File(default=None),
    auto_analyze: bool = Form(default=False),
):
    content_type = (request.headers.get("content-type") or "").lower()
    raw_offices: list[dict[str, Any]] = []
    raw_messages: list[dict[str, Any]] = []
    do_analyze = auto_analyze

    try:
        if "application/json" in content_type:
            body = await request.json()
            raw_offices, raw_messages = extract_dataset_from_json(body)
            do_analyze = bool(body.get("auto_analyze", False))
        else:
            if dataset_file is not None:
                data = parse_json_bytes(await dataset_file.read())
                raw_offices, raw_messages = extract_dataset_from_json(data)
            else:
                if office_file is not None:
                    raw_offices = _parse_upload_file_to_list(office_file.filename or "", await office_file.read(), "office")
                if messages_file is not None:
                    raw_messages = _parse_upload_file_to_list(messages_file.filename or "", await messages_file.read(), "messages")
                if office_file is None and messages_file is None:
                    return _err(422, "MISSING_INPUT", "Provide a JSON body, dataset_file, or office_file/messages_file.")

        norm_offices = [normalize_raw_office(r) for r in raw_offices]
        norm_messages = [normalize_raw_message(m) for m in raw_messages]
    except AdapterError as exc:
        return _err(400, "INVALID_INPUT_FORMAT", str(exc))
    except json.JSONDecodeError as exc:
        return _err(400, "INVALID_JSON", f"Malformed JSON body: {exc.msg}")

    if not norm_offices and not norm_messages:
        return _err(422, "EMPTY_INPUT", "Uploaded dataset contains zero office records and zero messages.")

    conn = get_connection()
    try:
        result = import_dataset(conn, norm_offices, norm_messages, auto_analyze=do_analyze)
        return result
    finally:
        conn.close()


@app.post("/api/analyze")
def api_analyze(payload: Optional[AnalyzeRequest] = None):
    sch_id = payload.scholarship_id if payload else None
    conn = get_connection()
    try:
        return analyze_and_persist(conn, scholarship_id=sch_id, trigger_type="MANUAL_ANALYZE")
    except LookupError:
        return _err(409, "NO_DATA", "No scholarships have been imported yet.")
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{sch_id}' was not found.")
    finally:
        conn.close()


@app.get("/api/scholarships")
def api_scholarships():
    conn = get_connection()
    try:
        return get_scholarships_summary(conn)
    finally:
        conn.close()


@app.get("/api/tree/{scholarship_id}")
def api_tree(scholarship_id: str):
    conn = get_connection()
    try:
        return get_tree(conn, scholarship_id)
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{scholarship_id}' was not found.")
    finally:
        conn.close()


@app.get("/api/disputes/{scholarship_id}")
def api_disputes(
    scholarship_id: str,
    status: Optional[str] = Query(default=None),
):
    if status is not None and status not in ("INCORRECT", "UNKNOWN", "REQUIRES_REVIEW"):
        return _err(422, "INVALID_STATUS_FILTER", "status must be INCORRECT, UNKNOWN, or REQUIRES_REVIEW.")
    conn = get_connection()
    try:
        return get_disputes(conn, scholarship_id, status_filter=status)
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{scholarship_id}' was not found.")
    finally:
        conn.close()


@app.get("/api/corrections/{scholarship_id}")
def api_corrections(
    scholarship_id: str,
    status: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
):
    if status is not None and status not in ("ACTIVE", "WITHDRAWN"):
        return _err(422, "INVALID_STATUS_FILTER", "status must be ACTIVE or WITHDRAWN.")
    if category is not None and category not in ("INCORRECT_CORRECTION", "UNKNOWN_CLARIFICATION"):
        return _err(422, "INVALID_CATEGORY_FILTER", "category must be INCORRECT_CORRECTION or UNKNOWN_CLARIFICATION.")
    conn = get_connection()
    try:
        return get_corrections(conn, scholarship_id, status_filter=status, category_filter=category)
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{scholarship_id}' was not found.")
    finally:
        conn.close()


@app.post("/api/office-update")
def api_office_update(payload: OfficeUpdateRequest):
    conn = get_connection()
    try:
        return apply_office_update(
            conn=conn,
            scholarship_id=payload.scholarship_id.strip(),
            new_fee_raw=payload.official_fee,
            new_deadline_raw=payload.official_deadline,
            reason=payload.reason,
            actor=payload.actor or "Local Operator",
        )
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{payload.scholarship_id}' was not found.")
    except ValueError as exc:
        return _err(422, "INVALID_OFFICE_UPDATE", str(exc))
    finally:
        conn.close()


@app.get("/api/audit/{scholarship_id}")
def api_audit(scholarship_id: str):
    conn = get_connection()
    try:
        return get_audit(conn, scholarship_id)
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{scholarship_id}' was not found.")
    finally:
        conn.close()


@app.get("/api/messages")
def api_messages(
    scholarship_id: Optional[str] = Query(default=None),
    structural_status: Optional[str] = Query(default=None),
):
    if structural_status is not None and structural_status not in ("VALID", "REQUIRES_REVIEW"):
        return _err(422, "INVALID_STATUS_FILTER", "structural_status must be VALID or REQUIRES_REVIEW.")
    conn = get_connection()
    try:
        return get_messages_list(conn, scholarship_id=scholarship_id, structural_status=structural_status)
    finally:
        conn.close()


@app.get("/api/overview/details")
def api_overview_details():
    conn = get_connection()
    try:
        return get_overview_details(conn)
    finally:
        conn.close()


@app.get("/api/disputes/{scholarship_id}/explain")
def api_explain_dispute(scholarship_id: str, group_key: str = Query(...)):
    conn = get_connection()
    try:
        return explain_dispute(conn, scholarship_id, group_key)
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{scholarship_id}' was not found.")
    except LookupError as exc:
        return _err(404, str(exc), f"Dispute group '{group_key}' was not found for '{scholarship_id}'.")
    finally:
        conn.close()


@app.post("/api/office-update/preview")
def api_office_update_preview(payload: OfficeUpdateRequest):
    conn = get_connection()
    try:
        return preview_office_update(
            conn=conn,
            scholarship_id=payload.scholarship_id.strip(),
            new_fee_raw=payload.official_fee,
            new_deadline_raw=payload.official_deadline,
            reason=payload.reason,
        )
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{payload.scholarship_id}' was not found.")
    except ValueError as exc:
        return _err(422, "INVALID_OFFICE_UPDATE", str(exc))
    finally:
        conn.close()


@app.get("/api/evidence-report/{scholarship_id}")
def api_evidence_report(scholarship_id: str, format: str = Query(default="json")):
    if format not in ("json", "csv"):
        return _err(422, "INVALID_FORMAT", "format must be 'json' or 'csv'.")
    conn = get_connection()
    try:
        report = build_evidence_report(conn, scholarship_id)
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{scholarship_id}' was not found.")
    finally:
        conn.close()

    if format == "json":
        return Response(
            content=json.dumps(report, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="scholartrace_evidence_{scholarship_id}.json"'},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["SECTION", "ID_OR_KEY", "FIELD_OR_TYPE", "STATUS", "OFFICIAL_OR_VERSION", "EFFECTIVE_OR_REASON", "ORIGIN_OR_ACTOR", "AFFECTED_OR_TIMESTAMP"])
    writer.writerow(["DISCLAIMER", scholarship_id, "NOTICE", "INFO", "NOT_LEGALLY_CERTIFIED", report["disclaimer"], report["project_name"], report["generated_at"]])
    o = report["active_official_record"]
    writer.writerow(["OFFICIAL_RECORD", scholarship_id, f"v{o['version']}", "ACTIVE", o["official_fee"], o["official_deadline"], "", ""])
    ms = report["message_summary"]
    writer.writerow(["MESSAGE_SUMMARY", scholarship_id, "COUNTS", "INFO", ms["total_messages"], f"valid={ms['valid_messages']};invalid={ms['invalid_chain_messages']}", "", ""])
    for d in report["incorrect_disputes"]:
        writer.writerow(["INCORRECT_DISPUTE", d["group_key"], d["field_name"], "INCORRECT", d["official_value"], d["effective_value"], d["originating_edit_id"], ";".join(d["affected_message_ids"])])
    for u in report["unknown_clarifications"]:
        writer.writerow(["UNKNOWN_CLARIFICATION", u["group_key"], u["field_name"], "UNKNOWN", u["official_value"], "UNKNOWN", u["originating_edit_id"], ";".join(u["affected_message_ids"])])
    for rc in report["review_cases"]:
        writer.writerow(["REVIEW_CASE", rc["case_id"], rc["case_type"], "REQUIRES_REVIEW", rc["root_message_id"], rc["details"], "", ";".join(rc["affected_message_ids"])])
    for n in report["active_correction_notes"]:
        writer.writerow(["ACTIVE_NOTE", n["note_id"], n["note_category"], "ACTIVE", f"v{n['created_office_version']}", n["note_text"], n["originating_edit_id"], ";".join(n["affected_message_ids"])])
    for n in report["withdrawn_correction_notes"]:
        writer.writerow(["WITHDRAWN_NOTE", n["note_id"], n["note_category"], "WITHDRAWN", f"v{n['created_office_version']}->v{n['withdrawn_office_version']}", n["withdrawal_reason"] or "", n["originating_edit_id"], ";".join(n["affected_message_ids"])])
    for v in report["office_update_history"]:
        writer.writerow(["OFFICE_VERSION", scholarship_id, f"v{v['version']}", "ACTIVE" if v["is_active"] else "SUPERSEDED", v["official_fee"], v["official_deadline"], v["created_by"] or "", v["created_at"]])
    for a in report["audit_events"]:
        writer.writerow(["AUDIT_EVENT", a["audit_id"], a["event_type"], a["entity_type"] or "", a["entity_id"] or "", a["reason"], a["actor"] or "", a["created_at"]])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="scholartrace_evidence_{scholarship_id}.csv"'},
    )


@app.get("/api/export/{scholarship_id}")
def api_export(scholarship_id: str, format: str = Query(default="json")):
    if format not in ("json", "csv"):
        return _err(422, "INVALID_FORMAT", "format must be 'json' or 'csv'.")
    conn = get_connection()
    try:
        corrections = get_corrections(conn, scholarship_id)
        disputes = get_disputes(conn, scholarship_id)
        audit = get_audit(conn, scholarship_id)
    except KeyError:
        return _err(404, "SCHOLARSHIP_NOT_FOUND", f"Scholarship '{scholarship_id}' was not found.")
    finally:
        conn.close()

    if format == "json":
        payload = {"scholarship_id": scholarship_id, "corrections": corrections, "disputes": disputes, "audit": audit}
        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="scholartrace_{scholarship_id}.json"'},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "note_id",
            "group_key",
            "field_name",
            "note_category",
            "status",
            "originating_edit_id",
            "affected_message_ids",
            "created_office_version",
            "withdrawn_office_version",
            "withdrawal_reason",
            "note_text",
        ]
    )
    for n in corrections["notes"]:
        writer.writerow(
            [
                n["note_id"],
                n["group_key"],
                n["field_name"],
                n["note_category"],
                n["status"],
                n["originating_edit_id"],
                ";".join(n["affected_message_ids"]),
                n["created_office_version"],
                n["withdrawn_office_version"] or "",
                n["withdrawal_reason"] or "",
                n["note_text"],
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="scholartrace_{scholarship_id}_notes.csv"'},
    )
