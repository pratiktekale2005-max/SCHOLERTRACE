# 01 — Problem Analysis: SCHOLARTRACE

**Event:** PVG Tech-Fiesta Codeathon 2026  
**Theme:** Theme 3 — Digital Trust  
**Problem Statement:** Problem Statement 1 — *Which scholarship forwards still need a correction?*  
**Project Name:** SCHOLARTRACE  
**Tagline:** *Trace the Change. Verify the Truth. Correct Only What Matters.*  
**Team Size:** 3 Members  
**Compliance Status:** Planning documentation only — no application source code, prebuilt backend/frontend, or executable solution is included.

---

## 1. Executive Summary

Scholarship announcements commonly circulate across student groups as forwarded messages. Over multiple hops, individuals may accidentally or intentionally alter critical fields such as the **scholarship fee** or **application deadline**, omit unchanged fields (relying on prior message context), or delete fields (leaving recipients unsure). Meanwhile, the scholarship office may update its official record after forwards have already spread.

**SCHOLARTRACE** is an offline-first, deterministic, explainable application that:

1. Ingests event-issued fictional forwarding records and official scholarship records.
2. Reconstructs parent–child forwarding chains per scholarship while isolating broken and circular chains for manual review.
3. Tracks effective field state (`fee`, `deadline`) independently along valid forwarding trees, strictly separating **omitted (inherited)** from **explicitly deleted (unknown)**.
4. Compares each valid message's effective field values against the active official office record version.
5. Traces every discrepancy back to the exact **last message/edit that introduced the disputed state** (originating edit), closing branches where a descendant restores the correct value.
6. Groups affected valid message IDs by `(scholarship_id, field_name, originating_edit_id)` and generates the **smallest necessary set of correction notes** — exactly one note per group.
7. Keeps **unknown** details strictly separate from **incorrect** details.
8. Saves all decisions durably in a local SQLite database and, when an office record changes, re-evaluates affected states, identifies obsolete notes, **withdraws** them with documented reasons, and preserves the full audit history.

---

## 2. Official Requirements Breakdown

| # | Official Requirement | Core Meaning | Architectural Implication |
|---|---|---|---|
| R1 | Use fictional forwarding records supplied during the event. | No hard-coded fabricated dataset assumptions. | Adapter/import layer must stay flexible until event data schema is inspected on-site. |
| R2 | Original messages contain scholarship fee and deadline. | Root messages establish baseline values for both tracked fields. | Validate root presence/baseline completeness; flag missing root fields as ambiguous/review cases per event rules. |
| R3 | Each forward identifies its parent. | Directed edge `parent_message_id → message_id`. | Build directed graph; detect missing parents, self-loops, and cycles. |
| R4 | Each forward records only the fields it edits. | Delta/patch representation rather than full snapshots. | Store explicit edit rows per changed field (`SET` / `DELETE`), never fabricate edits for omitted fields. |
| R5 | Omitted fields inherit their parent's values. | Absence of a field edit means carry forward parent's effective state (including value, knowledge status, and originating edit). | Separate absence of an edit record from an explicit `DELETE` operation. |
| R6 | Explicit deletion makes a field unknown. | Deleted field transitions to `UNKNOWN` state (not `NULL`-equals-inherited, not `INCORRECT`). | Must use explicit `operation = DELETE`; track `originating_edit_id` for the deletion too. |
| R7 | Compare every field with the scholarship's office record. | Independent verification of `fee` and `deadline` against the applicable official record version. | Compare field-by-field; never short-circuit one field when the other fails. |
| R8 | Trace discrepancies to the last message that changed the field. | Attribution goes to the originating edit that produced the message's effective state, not merely the root or immediate parent. | Propagate `(originating_edit_id, last_changing_message_id)` during inheritance; reset only on explicit edit (`SET`/`DELETE`). |
| R9 | A correct restoration ends the issue for that branch. | If a descendant explicitly sets the field back to match the office record, that descendant and its inheriting subtree are `CORRECT`. | Descendants after restoration must not be included in the ancestor's discrepancy group. |
| R10 | Isolate broken and circular chains for review. | Missing-parent chains and cycles cannot safely inherit field state. | Mark affected components `REQUIRES_REVIEW`; continue processing all valid independent trees unaffected. |
| R11 | Group affected message IDs by disputed field and originating edit. | Grouping key: `(scholarship_id, field_name, originating_edit_id)` (scoped to active discrepancy/unknown classification). | Deterministic grouping prevents duplicate notes and pinpoints exact root cause. |
| R12 | Generate the smallest set of correction notes, one per group. | Minimal intervention principle: one actionable note per unique `(scholarship_id, field_name, originating_edit_id)` group. | Under the official rule, grouping partitions affected messages by unique origin + field; merging across origins would obscure attribution, splitting within one origin would create redundant notes. |
| R13 | Keep unknown details separate from incorrect details. | `UNKNOWN` ≠ `INCORRECT`. Users must not be told a deleted/unknown field is "wrong". | Separate status enum, separate dashboard counters, separate dispute/correction views and note wording. |
| R14 | Save decisions. | Decisions must survive restarts and remain auditable. | Persist runs, states, groups, notes, review cases, and audit logs in local SQLite. |
| R15 | Show which notes can be withdrawn after an office update. | Versioned office updates may make previously wrong values correct (or previously correct values wrong). | Store versioned `office_records`; re-evaluate; transition obsolete active notes to `WITHDRAWN` with reason and trigger version; retain history. |
| R16 | All application code must be written by the team during the Codeathon using event-issued data. | Strict compliance rule. | Zero source code written before event; confirm AI-tool policy with organizers before coding. |

---

## 3. Domain Mental Model

### 3.1 Two Independent Dimensions per Message
Every message in a forwarding dataset is evaluated along two orthogonal axes:

1. **Structural Integrity (Graph Dimension):**
   - Is the message part of a valid tree rooted at an original message?
   - Or is it isolated due to a missing parent, cycle, descendant of a cycle/orphan, duplicate conflict, or cross-scholarship reference (`REQUIRES_REVIEW`)?
2. **Semantic Validity (Field-State Dimension, valid messages only):**
   - Evaluated **independently** for `fee` and `deadline`.
   - Possible outcomes: `CORRECT`, `INCORRECT`, `UNKNOWN`.
   - Invalid-structure messages receive `REQUIRES_REVIEW` for their field evaluation because effective inherited state cannot be proven.

### 3.2 Why "Originating Edit" Matters (Minimal Correction Principle)
Suppose Root `M0` has fee `5000` (matches office `5000`).
- `M1` (child of `M0`) edits fee to `6000` (edit `E1`).
- `M2` (child of `M1`) edits deadline only (inherits fee `6000` from `E1`).
- `M3` (child of `M2`) edits nothing (inherits fee `6000` from `E1`).
- `M4` (child of `M1`) edits fee back to `5000` (edit `E4` — restoration!).
- `M5` (child of `M4`) edits nothing (inherits fee `5000` from `E4`).
- `M6` (child of `M5`) edits fee to `6500` (edit `E6` — new incorrect edit!).

Resulting fee states:
- `M0`: `CORRECT` (origin: `M0`'s initial fee)
- `M1`, `M2`, `M3`: `INCORRECT` (origin: `E1` at `M1`) → **1 correction group** covering `[M1, M2, M3]`
- `M4`, `M5`: `CORRECT` (origin: `E4` at `M4`) → **restoration closes `E1` on this branch**
- `M6`: `INCORRECT` (origin: `E6` at `M6`) → **separate correction group** covering `[M6]`

Instead of sending 4 separate ungrouped warnings for `M1, M2, M3, M6` (or mistakenly warning `M4, M5`), SCHOLARTRACE generates exactly **2 minimal, accurately attributed correction notes**: one for `E1` (`M1, M2, M3`) and one for `E6` (`M6`).

### 3.3 Why Unknown Must Stay Separate from Incorrect
If a message explicitly deletes `deadline`:
- The recipient has *missing information*, not *wrong information*.
- Issuing a "WRONG DEADLINE" correction confuses fact with omission and misstates what the sender actually wrote.
- Instead, the message is classified as `UNKNOWN`, tracked separately, and handled with an explicit missing-information clarification/review workflow (subject to organizer confirmation on whether unknown groups emit clarification notes distinct from correction notes — see [03_organizer_questions.md](./03_organizer_questions.md)).

### 3.4 Office Record Evolution (Withdrawal Logic)
Continuing the example above, suppose the scholarship office later issues Official Record **v2** changing fee from `5000` to `6000`:
- `M1, M2, M3` (effective fee `6000`) are now **`CORRECT`**! The note for `E1` is **eligible for withdrawal** (`WITHDRAWN`, reason: *Office record updated from v1 to v2; effective value 6000 now matches official value 6000*).
- `M0, M4, M5` (effective fee `5000`) now become **`INCORRECT`**! New active correction groups are created for their respective originating edits (e.g., `M0`'s original edit and `E4` at `M4`).
- `M6` (effective fee `6500`) remains **`INCORRECT`** (still mismatches `6000`). Its note remains `ACTIVE` (referencing updated official value `6000`).
- **All prior v1 decisions and withdrawn notes remain preserved** in SQLite for full auditability.

---

## 4. Compliance Verification & Pre-Event Boundaries

### Permitted Before the Event (What We Are Producing Now)
- System architecture & diagrams
- Requirements analysis & organizer clarification list
- Database schema design (conceptual/logical tables & ERD)
- Data dictionary
- Language-independent algorithm pseudocode
- API contract specifications
- UI wireframes & component specifications
- Comprehensive test plan
- Team roles, competition roadmap, presentation plan, and submission checklist
- Offline deployment architecture documentation

### Strictly Prohibited Before the Event (Not Done)
- Application source code (`.py`, `.js`, `.jsx`, `.css`, `.html`, `.sql` scripts)
- Prebuilt FastAPI backend or React frontend
- Executable algorithm implementations
- Hidden scripts or fabricated competition dataset solutions

### Mandatory Organizer Check Before Coding Begins
> **Action Required for Team:** Confirm PVG Tech-Fiesta Codeathon 2026's **AI-tool usage policy** with the organizers before asking any AI assistant to generate application code during the event.

---

## 5. Key Risks & Mitigations

| Risk | Impact | Mitigation Strategy |
|---|---|---|
| Ambiguous event dataset format (JSON vs CSV, deletion encoding, duplicate policy) | High | Prepare adapter design and confirm organizer questions in the first 30 minutes of the event. |
| Conflating `NULL` (missing/omitted) with explicit `DELETE` | Critical | Enforce explicit `operation` discriminator (`SET` / `DELETE`) in both parser and database schema. |
| Cycle or orphan crashing tree traversal (infinite recursion / stack overflow) | Critical | Use iterative BFS/topological queue + explicit visited/in-degree cycle detection; isolate broken components before field propagation. |
| Non-deterministic output order across upload shuffles | High | Canonicalize sort keys at every pipeline stage (ingestion, graph traversal, grouping, note generation). |
| Over-building UI at the expense of core correctness | High | Follow strict Must-Have / Should-Have / Nice-to-Have roadmap; verify Pytest suite passes before polishing UI. |
| Accidental internet dependency on demo day (CDN, fonts, remote packages) | High | Pre-install approved stack dependencies; bundle all assets locally; test with Wi-Fi disabled. |
| Office update overwriting historical decisions | High | Use append-only versioning for `office_records`, run snapshots, `WITHDRAWN` status transitions, and `audit_logs`. |

---

## 6. Consistency Check Against Official Problem Statement

- [x] Fictional event-supplied data respected — zero fabricated competition schema assumed.
- [x] Fee and deadline tracked independently.
- [x] Inheritance (omitted) vs explicit deletion (unknown) explicitly separated.
- [x] Originating edit attribution and branch restoration accurately modeled.
- [x] Broken and circular chains isolated as `REQUIRES_REVIEW`.
- [x] Minimal correction grouping key `(scholarship_id, field_name, originating_edit_id)` preserved.
- [x] Unknown kept strictly separate from incorrect.
- [x] Decision persistence, office updates, and note withdrawal covered.
- [x] Codeathon compliance verified (zero executable code generated).
