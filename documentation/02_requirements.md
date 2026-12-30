# 02 — Requirements Matrix: SCHOLARTRACE

**Event:** PVG Tech-Fiesta Codeathon 2026 — Theme 3 (Digital Trust), PS1  
**Baseline:** Official problem statement only. Ambiguities are explicitly flagged with `AMB-XX` references to [03_organizer_questions.md](./03_organizer_questions.md).

---

## 1. Functional Requirements (FR)

| ID | Requirement | Description | Priority | Ambiguity Ref |
|---|---|---|---|---|
| FR-01 | Event Dataset Import | Import fictional scholarship office records and forwarding message records from local JSON/CSV file(s) supplied during the event. | Must Have | AMB-07, AMB-08 |
| FR-02 | Structural & Schema Validation | Validate required IDs (`scholarship_id`, `message_id`), parent references, edit operations, data types, and duplicate identifiers before processing. | Must Have | AMB-01, AMB-02 |
| FR-03 | Original (Root) Message Support | Recognize root messages containing baseline `fee` and `deadline` values for their scholarship. | Must Have | AMB-05 |
| FR-04 | Explicit Edit Recording | Store only fields explicitly edited by each forward using explicit operation codes (`SET` or `DELETE`). Never create edit rows for omitted fields. | Must Have | AMB-07, AMB-08 |
| FR-05 | Graph Reconstruction | Reconstruct parent → child forwarding chains per scholarship using `parent_message_id`. | Must Have | AMB-03, AMB-04, AMB-06 |
| FR-06 | Broken & Circular Chain Isolation | Detect missing parents, circular references (cycles), descendants of invalid nodes, and cross-scholarship parent links; mark them `REQUIRES_REVIEW` without blocking valid independent chains. | Must Have | AMB-03, AMB-04, AMB-06 |
| FR-07 | Independent Field-State Propagation | Compute effective state (`value`, `knowledge_status`, `originating_edit_id`, `last_changing_message_id`) independently for `fee` and `deadline`. | Must Have | AMB-09, AMB-10 |
| FR-08 | Inheritance vs Deletion Semantics | Omitted fields inherit parent's complete field state (including originating edit). Explicit `DELETE` sets effective state to `UNKNOWN` with the delete edit as its new origin. | Must Have | AMB-07, AMB-08 |
| FR-09 | Official Record Comparison | Compare every valid message's effective `fee` and `deadline` independently against the active official office record version for that scholarship. | Must Have | AMB-11 |
| FR-10 | Discrepancy Classification | Assign field status from `{CORRECT, INCORRECT, UNKNOWN, REQUIRES_REVIEW}`. Never merge `UNKNOWN` with `INCORRECT`. | Must Have | AMB-12 |
| FR-11 | Originating Edit Attribution | Trace each `INCORRECT` (and `UNKNOWN`) field state to the last message/edit that established that effective state. | Must Have | AMB-09, AMB-10 |
| FR-12 | Correct Restoration Handling | When a message explicitly sets a field to match the active office record, mark it `CORRECT` and stop the ancestor discrepancy from propagating down that branch. | Must Have | AMB-10 |
| FR-13 | Minimal Correction Grouping | Group affected valid message IDs by `(scholarship_id, field_name, originating_edit_id)` and status category so `INCORRECT` and `UNKNOWN` never mix. | Must Have | AMB-12 |
| FR-14 | One Note per Group | Generate the smallest set of correction notes: exactly one note per unique qualifying group, with zero duplicate notes. | Must Have | AMB-12 |
| FR-15 | Decision Persistence | Save all imported records, computed states, review cases, correction groups, correction notes, and audit logs to local SQLite. | Must Have | AMB-13 |
| FR-16 | Office Record Updates | Accept updates to a scholarship's official `fee` and/or `deadline` as a new immutable version (never overwriting prior versions). | Should Have | AMB-11 |
| FR-17 | Note Re-evaluation & Withdrawal | Upon office update, re-evaluate affected chains, recalculate groups, mark obsolete active notes as `WITHDRAWN` with explicit reason, activate needed new notes, and preserve prior history. | Should Have | AMB-11, AMB-13 |
| FR-18 | Audit History Inspection | Expose chronological history of imports, analyses, office updates, note creations, and note withdrawals per scholarship. | Should Have | AMB-13 |
| FR-19 | Interactive Tree Visualization | Display forwarding chains, parent-child edges, statuses, and originating edits locally in React Flow. | Should Have | — |
| FR-20 | Local Report Export | Export correction notes, dispute summaries, and audit records locally (JSON/CSV) without external services. | Nice to Have | — |

---

## 2. Non-Functional Requirements (NFR)

| ID | Category | Requirement | Verification Method |
|---|---|---|---|
| NFR-01 | Offline Operation | Complete runtime must work with zero internet access (no CDNs, remote fonts, cloud DBs, external AI/auth APIs). | Disable network adapter and run full import → analyze → update → restart demo. |
| NFR-02 | Determinism | Identical dataset uploaded in any row/message order must yield byte-equivalent logical outputs, group IDs/keys, message ID lists, and note ordering. | Shuffled-order automated Pytest suite. |
| NFR-03 | Explainability | Every classification (`CORRECT`, `INCORRECT`, `UNKNOWN`, `REQUIRES_REVIEW`) and every note creation/withdrawal must carry a human-readable reason citing official value, effective value, and originating edit/message. | Inspection of API responses & UI screens. |
| NFR-04 | Backend Authority | FastAPI backend owns all validation, graph building, state propagation, discrepancy detection, grouping, and persistence. React UI is purely presentational/interactive. | Architectural review; no business-rule evaluation inside React components. |
| NFR-05 | Data Integrity | Enforce primary keys, foreign keys (`PRAGMA foreign_keys = ON`), unique constraints, and transactional writes in SQLite. | DB constraint tests & crash/rollback checks. |
| NFR-06 | Auditability | Historical office record versions, prior decisions, and withdrawn notes must never be silently deleted or overwritten. | Office-update & restart persistence tests. |
| NFR-07 | Performance | Handle typical hackathon datasets (hundreds to tens of thousands of messages) in a few seconds locally using iterative O(V + E) graph algorithms. | Large synthetic tree benchmark test during event. |
| NFR-08 | Resilience | Malformed rows, missing parents, cycles, or cross-scholarship references must be isolated safely without crashing processing of valid components. | Invalid-chain isolation tests. |
| NFR-09 | Usability | Clear royal-blue/white/navy interface with unambiguous color + text/icon status badges (not color alone). | Visual walkthrough & accessibility check. |
| NFR-10 | Compliance | All executable code written strictly during the Codeathon using event-issued data. | Manual review before submission. |

---

## 3. Input Requirements (INP)

| ID | Input Artifact | Required Conceptual Elements | Constraints / Notes |
|---|---|---|---|
| INP-01 | Office Scholarship Records | `scholarship_id`, scholarship name/title (optional if omitted), official `fee`, official `deadline`, effective version/timestamp. | Exact column/key names determined by event dataset. |
| INP-02 | Original (Root) Messages | `message_id`, `scholarship_id`, no parent reference, baseline `fee` edit/value, baseline `deadline` edit/value. | Check event rules if a root omits fee or deadline (AMB-05). |
| INP-03 | Forward Messages | `message_id`, `scholarship_id`, `parent_message_id`, zero or more field edits (`fee`, `deadline`) with explicit operation (`SET` or `DELETE`). | Omitted field ≠ deleted field. |
| INP-04 | Office Update Request | `scholarship_id`, updated `fee` and/or `deadline`, update reason/reference. | Must create a new version rather than mutate history. |

> **Important:** Do **not** assume exact JSON field names, CSV column headers, date formats, or currency formatting until the event-issued files are inspected.

---

## 4. Output Requirements (OUT)

| ID | Output | Must Contain |
|---|---|---|
| OUT-01 | Import & Validation Report | Counts of accepted, rejected, and review-flagged records; structured validation error list with row/message identifiers and reasons. |
| OUT-02 | Forwarding Graph Summary | Per-scholarship nodes, parent-child edges, roots, isolated broken/circular components, per-node field states, and originating edits. |
| OUT-03 | Dispute Analysis | Per-field breakdown showing `official_value`, `effective_value`, `status` (`CORRECT` / `INCORRECT` / `UNKNOWN` / `REQUIRES_REVIEW`), `originating_edit_id`, `last_changing_message_id`, affected message IDs (sorted), and explanation. |
| OUT-04 | Minimal Correction Notes | Grouped notes (1 per qualifying group) with unique group key, field name, status category (`INCORRECT` vs `UNKNOWN` kept separate), originating edit, sorted affected message IDs, note text, lifecycle status (`ACTIVE` / `WITHDRAWN`), and withdrawal reason if withdrawn. |
| OUT-05 | Review Cases | Isolated anomalies (missing parent, cycle, duplicate conflict, cross-scholarship link, invalid data) with affected IDs and recommended manual action. |
| OUT-06 | Office Update & Withdrawal Report | Previous office version vs new version, counts of newly created/kept/withdrawn notes, changed message decisions, and timestamped audit log entries. |

---

## 5. Validation Requirements (VAL)

| ID | Check | Behavior on Failure |
|---|---|---|
| VAL-01 | Missing/blank `message_id` or `scholarship_id` | Reject record with structured error; log in import report. |
| VAL-02 | Unknown `scholarship_id` (no matching office record) | Flag/reject pending organizer rule (do not silently invent official values). |
| VAL-03 | Duplicate `message_id` (identical content) | Deduplicate deterministically or flag warning per AMB-01. |
| VAL-04 | Conflicting duplicate `message_id` | Do NOT overwrite; quarantine both into `review_cases` per AMB-02. |
| VAL-05 | Self-parent (`parent_message_id == message_id`) | Mark as cycle; isolate in `review_cases` (`REQUIRES_REVIEW`). |
| VAL-06 | Missing parent (`parent_message_id` not found) | Isolate node and its descendants in `review_cases` (`REQUIRES_REVIEW`). |
| VAL-07 | Cross-scholarship parent link | Isolate child (and subtree) in `review_cases` (`REQUIRES_REVIEW`) per AMB-06. |
| VAL-08 | Circular chain (cycle length ≥ 2) | Detect all cycle members AND all nodes reachable downstream from the cycle; isolate as `REQUIRES_REVIEW`. |
| VAL-09 | Invalid field name (not `fee` or `deadline`) | Reject edit or record validation warning (configurable after dataset inspection). |
| VAL-10 | Invalid `operation` (not `SET` or `DELETE`) | Reject record/edit with error; never guess `DELETE`. |
| VAL-11 | `SET` with unparseable/negative fee or invalid deadline format | Record validation error / review case depending on AMB-08. |
| VAL-12 | `DELETE` carrying a non-empty value | Reject or ignore payload value only after confirming rule (flag as validation warning). |

---

## 6. Error-Handling Requirements (ERR)

- Return structured local JSON error objects (`error_code`, `message`, `details`, `record_ref`) — never raw stack traces to the UI.
- Wrap every import, analysis run, and office update inside an explicit SQLite transaction so partial failures roll back cleanly.
- Record-level data anomalies (broken chains, cycles) are **domain states** (`REQUIRES_REVIEW`), not HTTP 500 crashes.
- Return appropriate HTTP status codes (`400` malformed request, `404` unknown scholarship/resource, `409` duplicate conflict if blocking, `422` schema validation failure, `500` unexpected internal error).

---

## 7. Data Integrity, Determinism, Offline & Auditability Summary

- **Data Integrity:** `PRAGMA foreign_keys = ON`, explicit `UNIQUE` constraints, normalized `field_edits` distinguishing omitted vs `DELETE`, immutable `office_records` versions.
- **Determinism:** Canonical lexicographical sorting of `scholarship_id`, `message_id`, `field_name`, `edit_id`, and group keys at every step; zero reliance on Python `set` iteration order or file upload order.
- **Offline:** Zero outbound network calls at runtime; Vite serves bundled local assets (or static build served locally), FastAPI listens on `127.0.0.1`, SQLite file stored on local disk.
- **Auditability:** Every analysis run and office update appends immutable records linking prior state, new state, trigger reason, and timestamp.

---

## 8. Consistency Check Against Official Problem Statement

- [x] Every official requirement maps cleanly to `FR-01` through `FR-18`.
- [x] Non-functional constraints match offline-first, deterministic, explainable goals.
- [x] All 13 specified edge cases are explicitly cross-referenced to `03_organizer_questions.md`.
- [x] No assumptions invented about exact event dataset syntax.
