# 07 — Data Dictionary: SCHOLARTRACE

**Purpose:** Single authoritative glossary of domain terms, canonical enums, field meanings, and invariants shared by all three team members (Backend, Frontend, DB/Testing).

---

## 1. Domain Terms

| Term | Exact Definition |
|---|---|
| **Scholarship** | A distinct scholarship program identified by `scholarship_id`, governed by versioned official office records. |
| **Office Record** | An authoritative versioned snapshot of a scholarship's official `fee` and `deadline`. |
| **Original Message (Root)** | A message with no `parent_message_id` that establishes baseline values for `fee` and `deadline`. |
| **Forward Message** | A message specifying a `parent_message_id` and recording **only** the fields it explicitly edits (`SET` or `DELETE`). |
| **Omitted Field** | A field **not present** in a forward's edits. It inherits the parent's entire field state (`effective_value`, `knowledge_status`, `originating_edit_id`, `last_changing_message_id`). |
| **Explicit Deletion (`DELETE`)** | An intentional edit removing a field's value. Makes the field's effective status **`UNKNOWN`** (never `INCORRECT`, never inherited). |
| **Effective Value** | The resolved value of `fee` or `deadline` at a valid message after inheritance and explicit edits are applied. |
| **Originating Edit (`originating_edit_id`)** | The specific `field_edits.edit_id` responsible for establishing a message's current effective state for that field. |
| **Last Changing Message** | The `message_id` that owns `originating_edit_id`. |
| **Restoration** | An explicit `SET` edit on a descendant that brings a previously `INCORRECT` (or `UNKNOWN`) field back to match the active official office record, closing the issue for that branch. |
| **Broken / Circular Chain** | Any message with a missing parent, self-loop, cycle, cross-scholarship parent, conflicting duplicate ID, or any descendant inheriting from such a message. Marked `REQUIRES_REVIEW`. |
| **Correction Group** | Unique equivalence class of valid affected messages sharing `(scholarship_id, field_name, originating_edit_id)` and status category. |
| **Correction Note** | The single actionable message generated per `INCORRECT` correction group explaining what is wrong, official value, originating edit, and affected message IDs. |
| **Clarification Note (Unknown)** | A strictly separate note category for `UNKNOWN` (deleted/missing) groups so recipients are never falsely told an unknown field is "incorrect". |
| **Withdrawn Note** | A previously `ACTIVE` note that is no longer valid after an office record update makes the group's effective value match the new official value. Preserved with `withdrawal_reason`. |

---

## 2. Canonical Enumerations

### 2.1 `FieldName`
| Value | Meaning | Normalization Note |
|---|---|---|
| `fee` | Scholarship fee amount | Normalize format only after confirming event rules (e.g., numeric integer/decimal string; keep `0` valid unless prohibited). |
| `deadline` | Scholarship application deadline | Normalize to canonical ISO-8601 `YYYY-MM-DD` (or full timestamp if event data includes time). |

### 2.2 `EditOperation`
| Value | `new_value` Rule | Semantic Effect |
|---|---|---|
| `SET` | **Required (NOT NULL)** | Updates effective value; `knowledge_status = KNOWN`; sets new `originating_edit_id` (subject to AMB-10 for no-op restatements). |
| `DELETE` | **Must be NULL** | Clears value; `knowledge_status = UNKNOWN`; sets new `originating_edit_id`. |
| *(no row)* | N/A | Omitted field — inherits full parent state unchanged. |

### 2.3 `KnowledgeStatus`
| Value | Meaning |
|---|---|
| `KNOWN` | Valid message has a concrete effective value (either set or inherited). |
| `UNKNOWN` | Valid message's value is absent due to explicit `DELETE` (or missing baseline at root). |
| `UNDETERMINED` | Structural chain is invalid (`REQUIRES_REVIEW`), so effective value cannot be safely computed. |

### 2.4 `EvaluationStatus` (Authoritative Backend Classification)
| Value | UI Badge Color Hint | UI Label | Description |
|---|---|---|---|
| `CORRECT` | Green (`#15803D`) | `✓ Correct` | Effective known value matches active office record version. |
| `INCORRECT` | Red (`#B91C1C`) | `✕ Incorrect` | Effective known value differs from active office record version. |
| `UNKNOWN` | Amber (`#B45309`) | `? Unknown` | Field explicitly deleted or missing at root — NOT counted as incorrect. |
| `REQUIRES_REVIEW` | Slate/Purple (`#6D28D9`) | `⚠ Review` | Message is in an isolated broken/circular/quarantined chain. |

### 2.5 `NoteCategory`
| Value | Applies To | Description |
|---|---|---|
| `INCORRECT_CORRECTION` | `INCORRECT` groups | Actionable correction specifying disputed value vs official value. |
| `UNKNOWN_CLARIFICATION` | `UNKNOWN` groups | Separate clarification notice flagging missing/deleted information. |

### 2.6 `NoteStatus`
| Value | Meaning |
|---|---|
| `ACTIVE` | Note currently applies against the active office record version. |
| `WITHDRAWN` | Note retired by a subsequent office update; preserved with explicit `withdrawal_reason`. |

### 2.7 `ReviewCaseType`
| Code | Trigger |
|---|---|
| `MISSING_PARENT` | Forward references a `parent_message_id` not present in the dataset. |
| `SELF_LOOP` | `parent_message_id == message_id`. |
| `CIRCULAR_CHAIN` | Message sits directly on a cycle of length ≥ 2. |
| `DESCENDANT_OF_CYCLE` | Valid-looking forward whose ancestor chain enters a cycle. |
| `CROSS_SCHOLARSHIP_PARENT` | Child belongs to a different `scholarship_id` than its parent. |
| `CONFLICTING_DUPLICATE_ID` | Multiple imported rows share `message_id` with conflicting contents. |
| `PARENT_QUARANTINED` | Forward references a parent quarantined for conflicting duplicate ID. |
| `ANCESTOR_INVALID` | Forward descends from a `MISSING_PARENT` or `CROSS_SCHOLARSHIP_PARENT` node. |
| `DUPLICATE_FIELD_EDIT` | Same message contains multiple unsequenced edits for the same field. |

### 2.8 `AuditEventType`
| Code | Logged When |
|---|---|
| `DATA_IMPORTED` | Local file import completes |
| `VALIDATION_WARNING` | Non-fatal warning recorded (e.g., identical duplicate message) |
| `ANALYSIS_COMPLETED` | Graph/state/discrepancy/grouping run completes |
| `OFFICE_UPDATE_APPLIED` | New office record version appended & re-evaluated |
| `NOTE_CREATED` | New `ACTIVE` correction/clarification note generated |
| `NOTE_WITHDRAWN` | Existing `ACTIVE` note transitioned to `WITHDRAWN` |
| `REVIEW_CASE_OPENED` | Broken/circular/duplicate anomaly isolated |

---

## 3. Canonical Key Formats

| Identifier | Format | Example |
|---|---|---|
| Synthetic `edit_id` (when event omits edit ID) | `{message_id}:{field_name}` | `M12:fee` |
| Root-missing synthetic origin (if AMB-05 occurs) | `{message_id}:{field_name}:MISSING_ROOT` | `M0:deadline:MISSING_ROOT` |
| Correction `group_key` | `{scholarship_id}\|{field_name}\|{originating_edit_id}` | `SCH-01\|fee\|M12:fee` |

*(Delimiter `|` must be avoided inside raw IDs or safely escaped if event IDs contain `|` — verify during dataset inspection!)*

---

## 4. Consistency Check Against Official Problem Statement

- [x] Exact status distinctions prevent `UNKNOWN` ↔ `INCORRECT` confusion across Backend, DB, and UI.
- [x] Shared canonical names align `04_architecture.md`, `05_algorithm_pseudocode.md`, `06_database_design.md`, and `08_api_contracts.md`.
- [x] Event-specific raw field mappings deliberately left open pending dataset inspection.
