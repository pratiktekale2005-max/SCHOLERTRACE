# 06 — Database Design (Normalized SQLite): SCHOLARTRACE

**Database Engine:** Local SQLite 3 (single file: `./data/scholartrace.db`)  
**Integrity Requirement:** Enable foreign key enforcement on every connection (`PRAGMA foreign_keys = ON`) and wrap mutations in explicit transactions.  
**Compliance Note:** Logical/conceptual design specification only — no executable SQL migration scripts included.

---

## 1. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    scholarships ||--o{ office_records : "has versions"
    scholarships ||--o{ messages : "contains"
    scholarships ||--o{ review_cases : "isolates"
    scholarships ||--o{ correction_groups : "groups"
    scholarships ||--o{ audit_logs : "tracks"

    messages ||--o{ messages : "parent_message_id (optional)"
    messages ||--o{ field_edits : "declares explicit"
    messages ||--o{ field_states : "evaluated per run"

    office_records ||--o{ analysis_runs : "evaluated against"
    analysis_runs ||--o{ field_states : "produces"
    analysis_runs ||--o{ correction_groups : "produces"

    field_edits ||--o{ field_states : "originates (optional)"
    correction_groups ||--o{ correction_group_members : "includes"
    messages ||--o{ correction_group_members : "member of"
    correction_groups ||--o| correction_notes : "generates 1 note"
    office_records ||--o{ correction_notes : "created / withdrawn by"
```

---

## 2. Core Design Rule: Omitted vs Explicitly Deleted

> **Mandatory Rule:** Never represent both an **omitted (inherited)** field and an **explicitly deleted (`UNKNOWN`)** field using the same `NULL` value.

- **Omitted field:** **NO row** exists in `field_edits` for `(message_id, field_name)`. Module C inherits the parent's `field_states` row.
- **Explicitly deleted field:** **A row exists** in `field_edits` with `operation = 'DELETE'` and `new_value = NULL`. Module C sets `knowledge_status = 'UNKNOWN'`.
- **Explicitly set field:** **A row exists** in `field_edits` with `operation = 'SET'` and non-null normalized `new_value`. Module C sets `knowledge_status = 'KNOWN'`.

---

## 3. Entity / Table Specifications

*(Includes all 9 requested entities plus 2 thin junction/version-tracking helper tables — `analysis_runs` and `correction_group_members` — for strict 3NF normalization and complete auditability.)*

### 3.1 `scholarships`
Master identity record for each scholarship.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `scholarship_id` | TEXT | **PK**, NOT NULL | Event-supplied canonical scholarship ID |
| `name` | TEXT | NULLABLE | Display name if supplied by event data |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC timestamp |

### 3.2 `office_records`
Append-only versioned official scholarship facts. Never overwrite a row on office update.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | INTEGER | **PK** (auto) | Surrogate version row ID |
| `scholarship_id` | TEXT | **FK** → `scholarships.scholarship_id`, NOT NULL | |
| `version` | INTEGER | NOT NULL, CHECK (`version >= 1`) | Sequential per scholarship |
| `official_fee` | TEXT / REAL | NOT NULL | Store exact decimal string or integer minor units to avoid float rounding (confirm event type) |
| `official_deadline` | TEXT | NOT NULL | Canonical ISO-8601 date (`YYYY-MM-DD`) |
| `is_active` | INTEGER | NOT NULL, CHECK (`is_active IN (0,1)`) | Exactly one active version per scholarship (enforced via partial unique index) |
| `change_reason` | TEXT | NULLABLE | Reason for initial import or update |
| `created_by` | TEXT | NULLABLE | Local operator label if entered |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC timestamp |

- **Unique Constraints:** `(scholarship_id, version)`; **Partial Unique Index:** `scholarship_id` where `is_active = 1`.

### 3.3 `analysis_runs` *(Helper for Historical Snapshots)*
Records each execution of analysis (initial import analysis or office-update re-evaluation).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `run_id` | INTEGER | **PK** (auto) | |
| `scholarship_id` | TEXT | **FK** → `scholarships.scholarship_id`, NULLABLE | NULL if full-dataset run |
| `office_record_id` | INTEGER | **FK** → `office_records.id`, NULLABLE | Version used for evaluation |
| `trigger_type` | TEXT | NOT NULL, CHECK IN (`INITIAL_IMPORT`, `MANUAL_ANALYZE`, `OFFICE_UPDATE`) | |
| `summary_json` | TEXT | NULLABLE | Aggregated counts snapshot |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC timestamp |

### 3.4 `messages`
Validated messages (originals and forwards). Conflicting duplicates are quarantined into `review_cases` rather than overwriting rows here.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `message_id` | TEXT | **PK**, NOT NULL | Event-supplied canonical message ID |
| `scholarship_id` | TEXT | **FK** → `scholarships.scholarship_id`, NOT NULL | |
| `parent_message_id` | TEXT | NULLABLE | Logical parent reference (kept without hard self-FK on import so missing-parent/orphan records can be stored and isolated safely!) |
| `is_root` | INTEGER | NOT NULL, CHECK IN (`0,1`) | `1` when `parent_message_id IS NULL` |
| `raw_payload_json` | TEXT | NULLABLE | Original record snapshot for auditability |
| `structural_status` | TEXT | NOT NULL, CHECK IN (`VALID`, `REQUIRES_REVIEW`) | Updated by Module B |
| `structural_reason` | TEXT | NULLABLE | e.g., `MISSING_PARENT`, `CIRCULAR_CHAIN`, `CROSS_SCHOLARSHIP_PARENT` |
| `imported_at` | TEXT | NOT NULL | ISO-8601 UTC timestamp |

> **Why no strict self-FK on `messages.parent_message_id`?** Event datasets may contain *missing-parent* forwards. Allowing the raw `parent_message_id` string to persist while marking `structural_status = 'REQUIRES_REVIEW'` guarantees those invalid forwards remain inspectable in the database and UI instead of failing SQLite insertion.

### 3.5 `field_edits`
Explicit edits declared by a message. **Zero rows** = field omitted (inherited).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `edit_id` | TEXT | **PK**, NOT NULL | Event edit ID or deterministic `{message_id}:{field_name}` |
| `message_id` | TEXT | **FK** → `messages.message_id`, NOT NULL | |
| `field_name` | TEXT | NOT NULL, CHECK IN (`fee`, `deadline`) | Independent fields |
| `operation` | TEXT | NOT NULL, CHECK IN (`SET`, `DELETE`) | Distinguishes value set from explicit deletion |
| `new_value` | TEXT | NULLABLE | Normalized string; **must be NOT NULL** when `SET`, **must be NULL** when `DELETE` |
| `raw_value` | TEXT | NULLABLE | Original pre-normalization token for audit |
| `edit_sequence` | INTEGER | NOT NULL, DEFAULT `1` | Supports deterministic intra-message ordering if AMB-09 allows repeated edits |

- **Unique Constraint:** `(message_id, field_name, edit_sequence)`.
- **Check Constraint:** `(operation = 'SET' AND new_value IS NOT NULL) OR (operation = 'DELETE' AND new_value IS NULL)`.

### 3.6 `field_states`
Computed effective state & evaluation for every `(run_id, message_id, field_name)`.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | INTEGER | **PK** (auto) | |
| `run_id` | INTEGER | **FK** → `analysis_runs.run_id`, NOT NULL | Ties evaluation to exact office version |
| `message_id` | TEXT | **FK** → `messages.message_id`, NOT NULL | |
| `field_name` | TEXT | NOT NULL, CHECK IN (`fee`, `deadline`) | |
| `effective_value` | TEXT | NULLABLE | NULL if `UNKNOWN` or `REQUIRES_REVIEW` |
| `knowledge_status` | TEXT | NOT NULL, CHECK IN (`KNOWN`, `UNKNOWN`, `UNDETERMINED`) | `UNDETERMINED` for invalid chains |
| `originating_edit_id` | TEXT | NULLABLE | Links to `field_edits.edit_id` (or synthetic root-missing token) |
| `last_changing_message_id` | TEXT | NULLABLE | Message ID that created the effective state |
| `official_value_snapshot` | TEXT | NULLABLE | Office value compared against during this run |
| `evaluation_status` | TEXT | NOT NULL, CHECK IN (`CORRECT`, `INCORRECT`, `UNKNOWN`, `REQUIRES_REVIEW`) | Authoritative classification |
| `explanation` | TEXT | NOT NULL | Human-readable reason |

- **Unique Constraint:** `(run_id, message_id, field_name)`.

### 3.7 `correction_groups`
Minimal grouping of valid affected messages by `(scholarship_id, field_name, originating_edit_id)`.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `group_id` | INTEGER | **PK** (auto) | |
| `run_id` | INTEGER | **FK** → `analysis_runs.run_id`, NOT NULL | |
| `group_key` | TEXT | NOT NULL | Canonical string: `{scholarship_id}|{field_name}|{originating_edit_id}` |
| `scholarship_id` | TEXT | **FK** → `scholarships.scholarship_id`, NOT NULL | |
| `field_name` | TEXT | NOT NULL, CHECK IN (`fee`, `deadline`) | |
| `originating_edit_id` | TEXT | NOT NULL | Root edit causing discrepancy or deletion |
| `originating_message_id` | TEXT | NOT NULL | Message ID owning that edit |
| `status_category` | TEXT | NOT NULL, CHECK IN (`INCORRECT`, `UNKNOWN`) | Strictly separates unknown from incorrect |
| `effective_value` | TEXT | NULLABLE | Disputed value (NULL for `UNKNOWN`) |
| `official_value_snapshot` | TEXT | NOT NULL | Official value at evaluation time |
| `office_record_id` | INTEGER | **FK** → `office_records.id`, NOT NULL | |
| `affected_count` | INTEGER | NOT NULL | Cached count of members |

- **Unique Constraint:** `(run_id, group_key)`.

### 3.8 `correction_group_members` *(Normalized Junction)*
Avoids comma-separated ID strings so queries and joins stay clean, indexed, and deterministic.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `group_id` | INTEGER | **FK** → `correction_groups.group_id`, NOT NULL | |
| `message_id` | TEXT | **FK** → `messages.message_id`, NOT NULL | |

- **Primary Key:** `(group_id, message_id)`.

### 3.9 `correction_notes`
Actionable correction (or separate unknown-clarification) notes — strictly 1 note per qualifying group lifecycle.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `note_id` | INTEGER | **PK** (auto) | |
| `group_key` | TEXT | NOT NULL | Canonical `(scholarship_id|field_name|originating_edit_id)` |
| `group_id` | INTEGER | **FK** → `correction_groups.group_id`, NOT NULL | Originating group record |
| `scholarship_id` | TEXT | **FK** → `scholarships.scholarship_id`, NOT NULL | |
| `field_name` | TEXT | NOT NULL, CHECK IN (`fee`, `deadline`) | |
| `note_category` | TEXT | NOT NULL, CHECK IN (`INCORRECT_CORRECTION`, `UNKNOWN_CLARIFICATION`) | Keeps unknown strictly separate |
| `note_text` | TEXT | NOT NULL | Human-readable actionable correction text |
| `status` | TEXT | NOT NULL, CHECK IN (`ACTIVE`, `WITHDRAWN`) | Lifecycle state |
| `created_office_version` | INTEGER | NOT NULL | Office version that triggered note creation |
| `withdrawn_office_version` | INTEGER | NULLABLE | Office version that withdrew this note |
| `withdrawal_reason` | TEXT | NULLABLE | Explicit explanation why note was withdrawn |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC timestamp |
| `withdrawn_at` | TEXT | NULLABLE | ISO-8601 UTC timestamp |

- **Partial Unique Index:** `(group_key)` where `status = 'ACTIVE'` — guarantees **at most one active note per group** (zero duplicates!).

### 3.10 `review_cases`
Isolated structural anomalies and conflicting duplicates requiring human inspection.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `case_id` | INTEGER | **PK** (auto) | |
| `run_id` | INTEGER | **FK** → `analysis_runs.run_id`, NULLABLE | |
| `scholarship_id` | TEXT | NULLABLE | Nullable if missing/unknown scholarship error |
| `case_type` | TEXT | NOT NULL | `MISSING_PARENT`, `SELF_LOOP`, `CIRCULAR_CHAIN`, `DESCENDANT_OF_CYCLE`, `ANCESTOR_INVALID`, `CROSS_SCHOLARSHIP_PARENT`, `CONFLICTING_DUPLICATE_ID`, `PARENT_QUARANTINED`, `DUPLICATE_FIELD_EDIT` |
| `root_message_id` | TEXT | NOT NULL | Primary offending message ID |
| `affected_message_ids_json` | TEXT | NOT NULL | Sorted JSON array of isolated message IDs |
| `details` | TEXT | NOT NULL | Human-readable diagnostic explanation |
| `raw_variants_json` | TEXT | NULLABLE | Stores conflicting duplicate variants for audit |
| `resolution_status` | TEXT | NOT NULL, DEFAULT `'OPEN'` | `OPEN` / `REVIEWED` |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC timestamp |

### 3.11 `audit_logs`
Append-only chronological record of every decision, import, analysis, office update, and note lifecycle transition.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `audit_id` | INTEGER | **PK** (auto) | |
| `scholarship_id` | TEXT | NULLABLE | Scoped scholarship (NULL for global imports) |
| `event_type` | TEXT | NOT NULL | `DATA_IMPORTED`, `VALIDATION_WARNING`, `ANALYSIS_COMPLETED`, `OFFICE_UPDATE_APPLIED`, `NOTE_CREATED`, `NOTE_WITHDRAWN`, `REVIEW_CASE_OPENED` |
| `entity_type` | TEXT | NULLABLE | `office_record`, `correction_note`, `review_case`, `analysis_run`, etc. |
| `entity_id` | TEXT | NULLABLE | Affected record ID |
| `previous_state_json` | TEXT | NULLABLE | Prior value/status snapshot |
| `new_state_json` | TEXT | NULLABLE | New value/status snapshot |
| `reason` | TEXT | NOT NULL | Explainable rationale |
| `actor` | TEXT | NULLABLE | Local user label (no auth required) |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC timestamp |

---

## 4. Indexing Recommendations

| Table | Recommended Index | Purpose |
|---|---|---|
| `office_records` | `(scholarship_id, is_active)` + unique `(scholarship_id, version)` | Fast active official lookup & version ordering |
| `messages` | `(scholarship_id, structural_status)` | Fast per-scholarship tree loading |
| `messages` | `(parent_message_id)` | Fast child/subtree lookup |
| `field_edits` | `(message_id, field_name)` | Fast edit resolution |
| `field_states` | `(run_id, message_id, field_name)` (unique) + `(run_id, evaluation_status)` | Fast dispute & dashboard aggregations |
| `correction_groups` | `(scholarship_id, run_id, status_category)` | Fast grouped dispute & note queries |
| `correction_group_members` | `(message_id)` | Reverse lookup: "which groups affect message X?" |
| `correction_notes` | `(scholarship_id, status, note_category)` + partial unique `(group_key) WHERE status='ACTIVE'` | Prevent duplicate active notes; instant active vs withdrawn filtering |
| `audit_logs` | `(scholarship_id, created_at)` | Fast chronological audit history |

---

## 5. Historical Record & Durability Strategy

- **Append-only `office_records`:** Prior official versions remain readable forever.
- **Snapshot-scoped `field_states` & `correction_groups`:** Tied to `run_id`, so past evaluations are inspectable alongside current evaluations.
- **Soft-transitioned `correction_notes`:** Never `DELETE` obsolete notes; set `status = 'WITHDRAWN'`, `withdrawn_office_version`, `withdrawal_reason`, and `withdrawn_at`.
- **Immutable `audit_logs`:** Every state change appends a new row; never update/delete audit logs.
- **SQLite Operational Choice:** Plain Python standard-library `sqlite3` is recommended over SQLAlchemy for minimal complexity, zero extra dependency risk, and transparent deterministic SQL ordering. (SQLAlchemy remains acceptable if the team prefers it.)

---

## 6. Consistency Check Against Official Problem Statement

- [x] All 9 requested entities present (`scholarships`, `office_records`, `messages`, `field_edits`, `field_states`, `correction_groups`, `correction_notes`, `review_cases`, `audit_logs`).
- [x] Omitted fields and explicit `DELETE` are structurally impossible to confuse.
- [x] `UNKNOWN` and `INCORRECT` separated at DB constraint level.
- [x] Unique partial index prevents duplicate active correction notes per group.
- [x] Full versioned history supports office updates, note withdrawals, and restart persistence.
