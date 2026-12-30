# 08 — API Contract Design: SCHOLARTRACE

**Base URL (Local Offline):** `http://127.0.0.1:8000`  
**Content Type:** `application/json` (except `POST /api/import` supporting `multipart/form-data` for local file upload as well as raw JSON body).  
**Determinism Guarantee:** All returned lists (`scholarships`, `nodes`, `edges`, `disputes`, `groups`, `notes`, `affected_message_ids`, `audit_logs`) are sorted deterministically by canonical keys.

> **Schema Note:** Exact uploaded file keys/CSV headers inside `POST /api/import` will be mapped by the Ingestion Adapter once the official event-issued dataset format is inspected on competition day.

---

## Standard Error Response Format (All Endpoints)

```json
{
  "error": {
    "code": "STRING_ERROR_CODE",
    "message": "Human-readable explanation",
    "details": {}
  }
}
```

---

## 1. `POST /api/import`

- **Purpose:** Ingest local event-issued scholarship office records and forwarding messages, validate them (Module A), persist accepted records, record duplicate conflicts/validation errors, and return an import report.
- **Request Format:**
  - *Option A (preferred UI upload):* `multipart/form-data` containing local file(s) (`office_file`, `messages_file`, or single combined `dataset_file`) and optional `auto_analyze` boolean (default `false` so import and analyze remain explicitly testable).
  - *Option B (JSON payload for testing):* `{ "office_records": [...], "messages": [...] }`.
- **Response Format (`200 OK` or `201 Created`):**
  ```json
  {
    "import_summary": {
      "scholarships_imported": 3,
      "office_records_imported": 3,
      "messages_accepted": 48,
      "messages_rejected": 2,
      "duplicate_identical_warnings": 1,
      "conflicting_duplicate_review_cases": 1,
      "edits_recorded": 61
    },
    "validation_errors": [
      { "record_ref": "row 17", "code": "INVALID_OPERATION", "message": "Expected SET or DELETE" }
    ],
    "review_cases_opened": [
      { "case_id": 1, "case_type": "CONFLICTING_DUPLICATE_ID", "root_message_id": "M19", "details": "..." }
    ]
  }
  ```
- **Validation:** File syntax/format check, required IDs, types, allowed operations (`SET` / `DELETE`), duplicate detection (AMB-01 / AMB-02), scholarship existence.
- **Error Codes:** `400` malformed JSON/CSV, `415` unsupported file type, `422` missing required top-level fields, `500` unexpected DB error.
- **DB Interaction:** Transactional write into `scholarships`, `office_records` (v1), `messages`, `field_edits`, `review_cases`, and `audit_logs` (`DATA_IMPORTED`).
- **Processing Behaviour:** Never overwrites conflicting duplicate `message_id`s; preserves omitted vs `DELETE` strictly.

---

## 2. `POST /api/analyze`

- **Purpose:** Execute Modules B–E (graph build, invalid chain isolation, independent field-state propagation, discrepancy detection, minimal correction grouping, and note generation).
- **Request Format:**
  ```json
  {
    "scholarship_id": null
  }
  ```
  *(Pass a specific `scholarship_id` to analyze one scholarship, or `null`/empty body to analyze all imported scholarships.)*
- **Response Format (`200 OK`):**
  ```json
  {
    "run_id": 1,
    "scholarships_processed": 3,
    "messages_processed": 48,
    "valid_messages": 42,
    "invalid_chain_messages": 6,
    "counts": {
      "correct_fields": 64,
      "incorrect_fields": 14,
      "unknown_fields": 6,
      "review_cases": 3,
      "active_correction_notes": 4,
      "active_unknown_clarifications": 2,
      "withdrawn_notes": 0
    }
  }
  ```
- **Validation:** If `scholarship_id` is supplied, confirm it exists in `scholarships`. Confirm at least one scholarship exists.
- **Error Codes:** `404` unknown `scholarship_id`, `409` no imported data to analyze, `500` unexpected error.
- **DB Interaction:** Creates `analysis_runs` row; updates `messages.structural_status`/`structural_reason`; inserts `field_states`, `correction_groups`, `correction_group_members`, `correction_notes` (deduplicated against active notes), `review_cases`, and `audit_logs` (`ANALYSIS_COMPLETED`).
- **Processing Behaviour:** Fully deterministic and idempotent (re-running without data/office change does not create duplicate active notes).

---

## 3. `GET /api/scholarships`

- **Purpose:** List all imported scholarships with their active office record version and latest dashboard summary counts (used by Dashboard & navigation dropdowns).
- **Request Format:** No body; optional query params none required.
- **Response Format (`200 OK`):**
  ```json
  {
    "totals": {
      "scholarships": 3,
      "messages": 48,
      "incorrect_fields": 14,
      "unknown_fields": 6,
      "invalid_chains": 6,
      "active_correction_notes": 4,
      "active_unknown_clarifications": 2,
      "withdrawn_notes": 1
    },
    "scholarships": [
      {
        "scholarship_id": "SCH-01",
        "name": "Example Scholarship",
        "active_office_version": 2,
        "official_fee": "6000",
        "official_deadline": "2026-06-30",
        "message_count": 18,
        "valid_count": 15,
        "review_count": 3,
        "incorrect_fields": 4,
        "unknown_fields": 2,
        "active_correction_notes": 1,
        "active_unknown_clarifications": 1,
        "withdrawn_notes": 1
      }
    ]
  }
  ```
- **Validation:** None required.
- **Error Codes:** `500` DB error.
- **DB Interaction:** Read-only joins across `scholarships`, active `office_records`, latest `analysis_runs`, `field_states`, `correction_notes`, and `review_cases`. Ordered by `scholarship_id ASC`.

---

## 4. `GET /api/tree/{scholarship_id}`

- **Purpose:** Supply nodes, parent–child edges, per-field states, originating edits, and isolated broken/circular components for React Flow visualization.
- **Request Format:** Path parameter `scholarship_id`.
- **Response Format (`200 OK`):**
  ```json
  {
    "scholarship_id": "SCH-01",
    "office_record": { "version": 1, "official_fee": "5000", "official_deadline": "2026-06-30" },
    "nodes": [
      {
        "message_id": "M1",
        "parent_message_id": "M0",
        "is_root": false,
        "structural_status": "VALID",
        "structural_reason": null,
        "fields": {
          "fee": {
            "effective_value": "6000",
            "knowledge_status": "KNOWN",
            "evaluation_status": "INCORRECT",
            "originating_edit_id": "M1:fee",
            "last_changing_message_id": "M1",
            "is_explicit_edit_here": true,
            "edit_operation_here": "SET"
          },
          "deadline": {
            "effective_value": "2026-06-30",
            "knowledge_status": "KNOWN",
            "evaluation_status": "CORRECT",
            "originating_edit_id": "M0:deadline",
            "last_changing_message_id": "M0",
            "is_explicit_edit_here": false,
            "edit_operation_here": null
          }
        }
      }
    ],
    "edges": [
      { "source": "M0", "target": "M1", "edge_status": "VALID" }
    ],
    "review_cases": [
      { "case_id": 2, "case_type": "CIRCULAR_CHAIN", "root_message_id": "M10", "affected_message_ids": ["M10", "M11"], "details": "..." }
    ]
  }
  ```
- **Validation:** Verify `scholarship_id` exists.
- **Error Codes:** `404` scholarship not found.
- **DB Interaction:** Read-only queries on `scholarships`, active `office_records`, `messages`, `field_edits`, latest `field_states`, `review_cases`. Sorted by `message_id ASC`.

---

## 5. `GET /api/disputes/{scholarship_id}`

- **Purpose:** Return detailed grouped dispute analysis (and separately labeled unknown items & review cases) with official value, effective value, originating edit, affected message IDs, and explanation.
- **Request Format:** Path parameter `scholarship_id`; optional query param `status` (`INCORRECT`, `UNKNOWN`, `REQUIRES_REVIEW`, or omitted for all).
- **Response Format (`200 OK`):**
  ```json
  {
    "scholarship_id": "SCH-01",
    "office_version": 1,
    "incorrect_disputes": [
      {
        "group_key": "SCH-01|fee|M1:fee",
        "field_name": "fee",
        "status": "INCORRECT",
        "official_value": "5000",
        "effective_value": "6000",
        "originating_edit_id": "M1:fee",
        "originating_message_id": "M1",
        "affected_message_ids": ["M1", "M2", "M3"],
        "explanation": "Effective fee (6000) differs from official fee (5000) in record v1; last changed by M1."
      }
    ],
    "unknown_items": [
      {
        "group_key": "SCH-01|deadline|M7:deadline",
        "field_name": "deadline",
        "status": "UNKNOWN",
        "official_value": "2026-06-30",
        "effective_value": null,
        "originating_edit_id": "M7:deadline",
        "originating_message_id": "M7",
        "affected_message_ids": ["M7", "M8"],
        "explanation": "Deadline was explicitly deleted at M7. Kept separate from incorrect values."
      }
    ],
    "requires_review": [
      { "case_id": 2, "case_type": "CIRCULAR_CHAIN", "affected_message_ids": ["M10", "M11"], "details": "..." }
    ]
  }
  ```
- **Validation:** Validate `scholarship_id` and optional `status` filter enum.
- **Error Codes:** `404` scholarship not found, `422` invalid filter value.
- **DB Interaction:** Read-only across `correction_groups`, `correction_group_members`, `review_cases`. Sorted deterministically.

---

## 6. `GET /api/corrections/{scholarship_id}`

- **Purpose:** Return the minimal set of correction notes (separating `INCORRECT_CORRECTION` from `UNKNOWN_CLARIFICATION`) and both `ACTIVE` and `WITHDRAWN` notes with withdrawal reasons.
- **Request Format:** Path parameter `scholarship_id`; optional query params `status` (`ACTIVE`, `WITHDRAWN`), `category` (`INCORRECT_CORRECTION`, `UNKNOWN_CLARIFICATION`).
- **Response Format (`200 OK`):**
  ```json
  {
    "scholarship_id": "SCH-01",
    "summary": {
      "active_incorrect_notes": 1,
      "active_unknown_clarifications": 1,
      "withdrawn_notes": 1
    },
    "notes": [
      {
        "note_id": 12,
        "group_key": "SCH-01|fee|M1:fee",
        "field_name": "fee",
        "note_category": "INCORRECT_CORRECTION",
        "originating_edit_id": "M1:fee",
        "affected_message_ids": ["M1", "M2", "M3"],
        "note_text": "CORRECTION [SCH-01 | fee]: Messages [M1, M2, M3] state fee 6000 (last changed at M1). Official fee (v1) is 5000.",
        "status": "WITHDRAWN",
        "created_office_version": 1,
        "withdrawn_office_version": 2,
        "withdrawal_reason": "Office record updated v1 -> v2: fee changed from 5000 to 6000; effective value 6000 now matches official record.",
        "created_at": "2026-12-30T06:00:00Z",
        "withdrawn_at": "2026-12-30T06:15:00Z"
      }
    ]
  }
  ```
- **Validation:** Validate `scholarship_id` and optional enum filters.
- **Error Codes:** `404` scholarship not found, `422` invalid filter.
- **DB Interaction:** Read-only join `correction_notes` → `correction_groups` → `correction_group_members`. Ordered by `status ASC, note_category ASC, group_key ASC`.

---

## 7. `POST /api/office-update`

- **Purpose:** Submit a new official `fee` and/or `deadline` for a scholarship, persist an immutable new `office_records` version, re-evaluate affected chains, create newly needed notes, **withdraw** obsolete notes with reasons, and log audit history (Module F).
- **Request Format:**
  ```json
  {
    "scholarship_id": "SCH-01",
    "official_fee": "6000",
    "official_deadline": "2026-06-30",
    "reason": "Official circular #2026-04 revised fee",
    "actor": "Scholarship Officer"
  }
  ```
- **Response Format (`200 OK`):**
  ```json
  {
    "scholarship_id": "SCH-01",
    "previous_version": { "version": 1, "official_fee": "5000", "official_deadline": "2026-06-30" },
    "new_version": { "version": 2, "official_fee": "6000", "official_deadline": "2026-06-30" },
    "run_id": 2,
    "recalculation_summary": {
      "notes_withdrawn": 1,
      "notes_kept_active": 1,
      "notes_created": 2,
      "messages_changed_decision": 6
    },
    "withdrawn_notes": [
      { "note_id": 12, "group_key": "SCH-01|fee|M1:fee", "withdrawal_reason": "..." }
    ],
    "changed_decisions": [
      { "message_id": "M1", "field_name": "fee", "previous_status": "INCORRECT", "new_status": "CORRECT" }
    ]
  }
  ```
- **Validation:** `scholarship_id` must exist; at least one of `official_fee` / `official_deadline` must differ from current active version; valid normalized fee & deadline types.
- **Error Codes:** `404` scholarship not found, `422` invalid field value or no change submitted, `500` unexpected error.
- **DB Interaction:** Single atomic transaction updating `is_active`, appending `office_records`, inserting `analysis_runs`, `field_states`, `correction_groups`, `correction_group_members`, creating/withdrawing `correction_notes`, and appending `audit_logs`.

---

## 8. `GET /api/audit/{scholarship_id}`

- **Purpose:** Return chronological office-record version history and full audit trail of imports, analyses, office updates, note creations, and note withdrawals for a scholarship.
- **Request Format:** Path parameter `scholarship_id`.
- **Response Format (`200 OK`):**
  ```json
  {
    "scholarship_id": "SCH-01",
    "office_versions": [
      { "version": 2, "official_fee": "6000", "official_deadline": "2026-06-30", "is_active": true, "change_reason": "...", "created_at": "..." },
      { "version": 1, "official_fee": "5000", "official_deadline": "2026-06-30", "is_active": false, "change_reason": "Initial import", "created_at": "..." }
    ],
    "audit_logs": [
      {
        "audit_id": 15,
        "event_type": "NOTE_WITHDRAWN",
        "entity_type": "correction_note",
        "entity_id": "12",
        "previous_state": { "status": "ACTIVE" },
        "new_state": { "status": "WITHDRAWN", "office_version": 2 },
        "reason": "Office record updated v1 -> v2...",
        "actor": "Scholarship Officer",
        "created_at": "..."
      }
    ]
  }
  ```
- **Validation:** Verify `scholarship_id` exists.
- **Error Codes:** `404` scholarship not found.
- **DB Interaction:** Read-only queries on `office_records` (`ORDER BY version DESC`) and `audit_logs` (`ORDER BY created_at DESC, audit_id DESC`).

---

## Optional Utility Endpoints (Nice to Have)
- `GET /health` — Lightweight readiness probe for offline startup check (`{ "status": "ok", "db": "connected" }`).
- `GET /api/export/{scholarship_id}?format=json|csv` — Local report download of correction notes, disputes, and audit trail (zero external services).

---

## Consistency Check Against Official Problem Statement

- [x] All 8 required endpoints specified with purpose, request, response, validation, errors, DB interaction, and behavior.
- [x] All endpoints honor offline localhost architecture and backend authority.
- [x] `UNKNOWN` vs `INCORRECT` vs `REQUIRES_REVIEW` kept strictly separate in every payload.
- [x] No event dataset schema invented prematurely.
