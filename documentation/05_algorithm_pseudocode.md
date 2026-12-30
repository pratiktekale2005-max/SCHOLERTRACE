# 05 — Core Algorithm Pseudocode: SCHOLARTRACE

**Notice:** Language-independent pseudocode strictly for design and planning. Contains **zero** executable application code.  
**Core Invariants:** Deterministic regardless of upload order; iterative (stack-safe); `fee` and `deadline` completely independent; `OMITTED` ≠ `DELETE`; `UNKNOWN` ≠ `INCORRECT`.

---

## Canonical Data Concepts Used in Pseudocode

- `FieldName ∈ { "fee", "deadline" }`
- `EditOp ∈ { "SET", "DELETE" }`
- `KnowledgeStatus ∈ { "KNOWN", "UNKNOWN" }`
- `EvalStatus ∈ { "CORRECT", "INCORRECT", "UNKNOWN", "REQUIRES_REVIEW" }`
- `NoteCategory ∈ { "INCORRECT_CORRECTION", "UNKNOWN_CLARIFICATION" }` *(kept strictly separate; confirm treatment of `UNKNOWN` per AMB-12)*
- `FieldState = { effective_value, knowledge_status, originating_edit_id, last_changing_message_id }`

> **Canonical Sorting Helper:** Whenever any list of IDs, messages, edits, components, or groups is processed or returned, sort lexicographically using tuple comparison (e.g., by `scholarship_id`, then `message_id`, then `field_name`, then `edit_id`). Never iterate over unordered hash sets when emitting state or output.

---

## MODULE A — Input Validation & Canonicalization

```text
FUNCTION ValidateAndNormalize(raw_office_records, raw_messages):
    errors = []
    review_cases = []
    valid_offices = MAP<scholarship_id, OfficeRecord>
    messages_by_id = MAP<message_id, LIST<CanonicalMessage>>

    // 1. Validate official office records
    FOR EACH rec IN SORT(raw_office_records, by canonical key):
        IF is_blank(rec.scholarship_id):
            APPEND Error("MISSING_SCHOLARSHIP_ID", rec) TO errors
            CONTINUE
        IF NOT valid_fee(rec.fee) OR NOT valid_deadline(rec.deadline):
            APPEND Error("INVALID_OFFICE_FIELD", rec) TO errors
            CONTINUE
        IF rec.scholarship_id EXISTS IN valid_offices:
            IF canonical_equal(valid_offices[rec.scholarship_id], rec):
                APPEND Warning("DUPLICATE_IDENTICAL_OFFICE", rec) TO errors
            ELSE:
                APPEND Error("CONFLICTING_OFFICE_RECORD", rec) TO errors
            CONTINUE
        valid_offices[rec.scholarship_id] = normalize_office(rec)

    // 2. Validate messages & explicit field edits
    FOR EACH raw_msg IN raw_messages:
        IF is_blank(raw_msg.message_id):
            APPEND Error("MISSING_MESSAGE_ID", raw_msg) TO errors
            CONTINUE
        IF is_blank(raw_msg.scholarship_id):
            APPEND Error("MISSING_SCHOLARSHIP_ID", raw_msg) TO errors
            CONTINUE
        IF raw_msg.scholarship_id NOT IN valid_offices:
            APPEND Error("UNKNOWN_SCHOLARSHIP", raw_msg) TO errors
            CONTINUE

        parsed_edits = []
        edit_failed = FALSE
        seen_fields = SET()

        FOR EACH edit IN raw_msg.explicit_edits:
            // Omitted fields MUST NOT appear in explicit_edits
            IF edit.field_name NOT IN {"fee", "deadline"}:
                APPEND Error("INVALID_FIELD_NAME", raw_msg, edit) TO errors
                edit_failed = TRUE
                CONTINUE
            IF edit.operation NOT IN {"SET", "DELETE"}:
                APPEND Error("INVALID_OPERATION", raw_msg, edit) TO errors
                edit_failed = TRUE
                CONTINUE
            IF edit.field_name IN seen_fields:
                // See AMB-09: handle repeated edits to same field per confirmed rule
                APPEND ReviewCase("DUPLICATE_FIELD_EDIT", raw_msg.message_id) TO review_cases
                edit_failed = TRUE
                CONTINUE
            seen_fields.ADD(edit.field_name)

            IF edit.operation == "SET":
                IF edit.value is invalid for edit.field_name:
                    APPEND Error("INVALID_FIELD_VALUE", raw_msg, edit) TO errors
                    edit_failed = TRUE
                    CONTINUE
                norm_val = normalize_value(edit.field_name, edit.value)
                APPEND CanonicalEdit(edit.edit_id, edit.field_name, "SET", norm_val) TO parsed_edits
            ELSE IF edit.operation == "DELETE":
                IF edit.value is non-empty:
                    APPEND Warning("DELETE_HAS_VALUE_IGNORED", raw_msg, edit) TO errors
                APPEND CanonicalEdit(edit.edit_id, edit.field_name, "DELETE", NONE) TO parsed_edits

        IF edit_failed:
            CONTINUE

        // Canonical deterministic edit_id if dataset does not supply one:
        //   edit_id = "{message_id}:{field_name}" (unique per message & field)
        canonical_msg = CanonicalMessage(
            message_id = raw_msg.message_id,
            scholarship_id = raw_msg.scholarship_id,
            parent_message_id = null_if_empty(raw_msg.parent_message_id),
            edits = SORT(parsed_edits, by field_name)
        )
        APPEND canonical_msg TO messages_by_id[canonical_msg.message_id]

    // 3. Resolve duplicates deterministically (upload-order independent!)
    clean_messages = MAP<message_id, CanonicalMessage>
    quarantined_ids = SET()

    FOR EACH msg_id IN SORT(keys(messages_by_id)):
        variants = messages_by_id[msg_id]
        IF LENGTH(variants) == 1:
            clean_messages[msg_id] = variants[0]
        ELSE:
            canonical_signatures = UNIQUE_SET(fingerprint(v) FOR v IN variants)
            IF LENGTH(canonical_signatures) == 1:
                // Identical duplicate (AMB-01)
                clean_messages[msg_id] = variants[0]
                APPEND Warning("DUPLICATE_IDENTICAL_MESSAGE", msg_id) TO errors
            ELSE:
                // Conflicting duplicate (AMB-02) -> Quarantine ALL variants
                quarantined_ids.ADD(msg_id)
                APPEND ReviewCase("CONFLICTING_DUPLICATE_ID", msg_id, variants) TO review_cases

    RETURN (valid_offices, clean_messages, quarantined_ids, errors, review_cases)
```

---

## MODULE B — Graph Reconstruction & Invalid Chain Isolation

```text
FUNCTION BuildGraphAndIsolate(clean_messages, quarantined_ids):
    all_ids = SORT(keys(clean_messages))
    children_map = MAP<message_id, SORTED_LIST<message_id>>
    invalid_reason = MAP<message_id, (reason_code, detail)>
    roots_by_scholarship = MAP<scholarship_id, SORTED_LIST<message_id>>

    // 1. Build reverse adjacency (parent -> children) & spot immediate link errors
    FOR EACH msg_id IN all_ids:
        msg = clean_messages[msg_id]
        p = msg.parent_message_id

        IF p IS NONE:
            APPEND msg_id TO roots_by_scholarship[msg.scholarship_id]
            CONTINUE

        IF p == msg_id:
            invalid_reason[msg_id] = ("SELF_LOOP", "Message references itself as parent")
            CONTINUE

        IF p IN quarantined_ids:
            invalid_reason[msg_id] = ("PARENT_QUARANTINED", "Parent " + p + " has conflicting duplicate records")
            CONTINUE

        IF p NOT IN clean_messages:
            invalid_reason[msg_id] = ("MISSING_PARENT", "Parent " + p + " not found in dataset")
            CONTINUE

        parent_msg = clean_messages[p]
        IF parent_msg.scholarship_id != msg.scholarship_id:
            invalid_reason[msg_id] = ("CROSS_SCHOLARSHIP_PARENT", "Parent " + p + " belongs to " + parent_msg.scholarship_id)
            CONTINUE

        APPEND msg_id TO children_map[p]

    // Sort children lists for guaranteed deterministic traversal
    FOR EACH p IN keys(children_map):
        children_map[p] = SORT(children_map[p])

    // 2. Propagate invalid status to ALL descendants of immediately invalid nodes (iterative BFS)
    //    (Valid roots and their valid subtrees are completely untouched!)
    queue = SORT(keys(invalid_reason))
    WHILE queue IS NOT EMPTY:
        curr = POP_FRONT(queue)
        FOR EACH child_id IN children_map[curr]:
            IF child_id NOT IN invalid_reason:
                parent_code, _ = invalid_reason[curr]
                invalid_reason[child_id] = ("ANCESTOR_INVALID", "Inherits from invalid chain (" + parent_code + " via " + curr + ")")
                PUSH_BACK(queue, child_id)

    // 3. Detect valid traversal order from valid roots using iterative BFS
    //    Since every valid non-root node has exactly 1 parent, any node
    //    reachable from a valid root is strictly acyclic!
    valid_order_by_scholarship = MAP<scholarship_id, LIST<message_id>>
    visited_valid = SET()

    FOR EACH sch_id IN SORT(keys(roots_by_scholarship)):
        bfs_queue = SORT(roots_by_scholarship[sch_id])
        valid_order = []
        WHILE bfs_queue IS NOT EMPTY:
            curr = POP_FRONT(bfs_queue)
            IF curr IN invalid_reason OR curr IN visited_valid:
                CONTINUE
            visited_valid.ADD(curr)
            APPEND curr TO valid_order
            FOR EACH child_id IN children_map[curr]:
                IF child_id NOT IN invalid_reason:
                    PUSH_BACK(bfs_queue, child_id)
        valid_order_by_scholarship[sch_id] = valid_order

    // 4. ANY remaining unvisited message NOT in invalid_reason belongs to:
    //    - a pure circular chain (cycle), OR
    //    - a branch hanging off a circular chain!
    //    Proof: finite graph where every node has in-degree <= 1;
    //    if not reachable from a root (in-degree 0) or missing/invalid parent,
    //    following parent pointers backwards MUST enter a cycle.
    FOR EACH msg_id IN all_ids:
        IF msg_id NOT IN visited_valid AND msg_id NOT IN invalid_reason:
            // Distinguish direct cycle members from downstream cycle descendants
            IF is_in_cycle(msg_id, clean_messages):
                invalid_reason[msg_id] = ("CIRCULAR_CHAIN", "Message is part of a parent-child cycle")
            ELSE:
                invalid_reason[msg_id] = ("DESCENDANT_OF_CYCLE", "Message descends from a circular parent-child cycle")

    // 5. Group invalid messages into deterministic review cases by root component
    review_cases = build_review_cases_deterministically(invalid_reason, clean_messages)

    RETURN (valid_order_by_scholarship, children_map, invalid_reason, review_cases)
```

> **Correctness Note on Step 4:** Because every message has **at most one parent** (`in-degree ≤ 1`), a functional graph decomposes cleanly into:
> 1. Rooted trees (valid — processed in Step 3),
> 2. Orphan/cross-scholarship/quarantined trees (isolated in Steps 1–2), and
> 3. Pure cycles + trees hanging off cycles (isolated in Step 4).  
> Checking `is_in_cycle(u)` simply walks parent pointers with a `seen` set until repeating a node; `u` is a direct cycle member iff `u` itself is on the repeated loop. Total complexity stays `O(V + E)` with memoization!

---

## MODULE C — Independent Field-State Tracking Engine

```text
FUNCTION ComputeFieldStates(valid_order_by_scholarship, clean_messages):
    // Key: (message_id, field_name) -> FieldState
    field_states = MAP<(message_id, field_name), FieldState>
    FIELDS = ["fee", "deadline"]

    FOR EACH sch_id IN SORT(keys(valid_order_by_scholarship)):
        FOR EACH msg_id IN valid_order_by_scholarship[sch_id]:
            msg = clean_messages[msg_id]
            edit_by_field = MAP_BY_FIELD(msg.edits)

            FOR EACH field IN FIELDS:
                IF msg.parent_message_id IS NONE:
                    // Root (Original) Message
                    IF field IN edit_by_field AND edit_by_field[field].operation == "SET":
                        e = edit_by_field[field]
                        state = FieldState(
                            effective_value = e.value,
                            knowledge_status = "KNOWN",
                            originating_edit_id = e.edit_id,
                            last_changing_message_id = msg_id
                        )
                    ELSE IF field IN edit_by_field AND edit_by_field[field].operation == "DELETE":
                        e = edit_by_field[field]
                        state = FieldState(
                            effective_value = NONE,
                            knowledge_status = "UNKNOWN",
                            originating_edit_id = e.edit_id,
                            last_changing_message_id = msg_id
                        )
                    ELSE:
                        // Root omitted a required baseline field (see AMB-05)
                        state = FieldState(
                            effective_value = NONE,
                            knowledge_status = "UNKNOWN",
                            originating_edit_id = msg_id + ":" + field + ":MISSING_ROOT",
                            last_changing_message_id = msg_id
                        )
                ELSE:
                    // Forwarded Message (parent GUARANTEED already processed in BFS order)
                    parent_state = field_states[(msg.parent_message_id, field)]

                    IF field NOT IN edit_by_field:
                        // OMITTED FIELD -> Inherit COMPLETE parent state (value, knowledge, origin!)
                        state = FieldState(
                            effective_value = parent_state.effective_value,
                            knowledge_status = parent_state.knowledge_status,
                            originating_edit_id = parent_state.originating_edit_id,
                            last_changing_message_id = parent_state.last_changing_message_id
                        )
                    ELSE:
                        e = edit_by_field[field]
                        IF e.operation == "DELETE":
                            // Explicit DELETE -> UNKNOWN with delete edit as origin
                            state = FieldState(
                                effective_value = NONE,
                                knowledge_status = "UNKNOWN",
                                originating_edit_id = e.edit_id,
                                last_changing_message_id = msg_id
                            )
                        ELSE IF e.operation == "SET":
                            // Check AMB-10 (explicit no-op setting same value as parent)
                            IF NOOP_PRESERVES_ORIGIN AND parent_state.knowledge_status == "KNOWN" AND e.value == parent_state.effective_value:
                                state = FieldState(
                                    effective_value = parent_state.effective_value,
                                    knowledge_status = "KNOWN",
                                    originating_edit_id = parent_state.originating_edit_id,
                                    last_changing_message_id = parent_state.last_changing_message_id
                                )
                            ELSE:
                                // Value changed (or restoration, or explicit new origin policy)
                                state = FieldState(
                                    effective_value = e.value,
                                    knowledge_status = "KNOWN",
                                    originating_edit_id = e.edit_id,
                                    last_changing_message_id = msg_id
                                )

                field_states[(msg_id, field)] = state

    RETURN field_states
```

---

## MODULE D — Discrepancy Detection

```text
FUNCTION DetectDiscrepancies(valid_order_by_scholarship, field_states, invalid_reason, active_offices):
    evaluations = []
    FIELDS = ["fee", "deadline"]

    // 1. Evaluate valid messages field-by-field against active office record version
    FOR EACH sch_id IN SORT(keys(valid_order_by_scholarship)):
        office = active_offices[sch_id]
        FOR EACH msg_id IN SORT(valid_order_by_scholarship[sch_id]):
            FOR EACH field IN FIELDS:
                state = field_states[(msg_id, field)]
                official_val = office.get_field(field)

                IF state.knowledge_status == "UNKNOWN":
                    status = "UNKNOWN"
                    explanation = "Field '" + field + "' is unknown (explicitly deleted or absent at root via " + state.last_changing_message_id + "). Kept separate from incorrect values."
                ELSE IF state.effective_value == official_val:
                    status = "CORRECT"
                    explanation = "Effective " + field + " (" + state.effective_value + ") matches official record v" + office.version + "."
                ELSE:
                    status = "INCORRECT"
                    explanation = "Effective " + field + " (" + state.effective_value + ") differs from official " + field + " (" + official_val + ") in record v" + office.version + "; last changed by " + state.last_changing_message_id + "."

                APPEND Evaluation(
                    scholarship_id = sch_id,
                    message_id = msg_id,
                    field_name = field,
                    office_version = office.version,
                    official_value = official_val,
                    effective_value = state.effective_value,
                    knowledge_status = state.knowledge_status,
                    status = status,
                    originating_edit_id = state.originating_edit_id,
                    last_changing_message_id = state.last_changing_message_id,
                    explanation = explanation
                ) TO evaluations

    // 2. Mark invalid-structure messages as REQUIRES_REVIEW (never mix with CORRECT/INCORRECT/UNKNOWN)
    FOR EACH msg_id IN SORT(keys(invalid_reason)):
        reason_code, detail = invalid_reason[msg_id]
        FOR EACH field IN FIELDS:
            APPEND Evaluation(
                scholarship_id = lookup_scholarship(msg_id),
                message_id = msg_id,
                field_name = field,
                status = "REQUIRES_REVIEW",
                explanation = "Cannot safely evaluate: " + reason_code + " - " + detail
            ) TO evaluations

    RETURN evaluations
```

---

## MODULE E — Correction Grouping & Minimal Note Generation

```text
FUNCTION GroupAndGenerateNotes(evaluations):
    // Group key strictly follows official rule:
    //   (scholarship_id, field_name, originating_edit_id)
    // Status is stored explicitly so INCORRECT and UNKNOWN NEVER mix.
    // (Note: a single originating_edit_id can only ever produce ONE status:
    //  either all affected messages share the same wrong effective_value -> INCORRECT,
    //  or it was a DELETE/missing root -> UNKNOWN.)
    groups_map = MAP<(scholarship_id, field_name, originating_edit_id), GroupAccumulator>

    FOR EACH ev IN evaluations:
        IF ev.status NOT IN {"INCORRECT", "UNKNOWN"}:
            // CORRECT (including restored branches!) and REQUIRES_REVIEW do NOT enter correction groups
            CONTINUE

        key = (ev.scholarship_id, ev.field_name, ev.originating_edit_id)
        IF key NOT EXISTS IN groups_map:
            groups_map[key] = GroupAccumulator(
                scholarship_id = ev.scholarship_id,
                field_name = ev.field_name,
                originating_edit_id = ev.originating_edit_id,
                originating_message_id = ev.last_changing_message_id,
                status_category = ev.status,       // "INCORRECT" or "UNKNOWN"
                effective_value = ev.effective_value,
                official_value = ev.official_value,
                office_version = ev.office_version,
                affected_message_ids = []
            )
        APPEND ev.message_id TO groups_map[key].affected_message_ids

    // Deterministic sorting of groups and message ID lists
    groups = []
    notes = []

    FOR EACH key IN SORT(keys(groups_map)):
        g = groups_map[key]
        g.affected_message_ids = SORT(UNIQUE(g.affected_message_ids))
        group_key_str = g.scholarship_id + "|" + g.field_name + "|" + g.originating_edit_id

        IF g.status_category == "INCORRECT":
            note_category = "INCORRECT_CORRECTION"
            note_text = build_correction_note(g)
            // e.g., "CORRECTION [SCH-1 | fee]: Messages [M1, M2, M3] carry fee 6000
            //        (changed at M1, edit E1). Official fee (v1) is 5000."
        ELSE:
            // status_category == "UNKNOWN" (kept strictly separate!)
            note_category = "UNKNOWN_CLARIFICATION"
            note_text = build_clarification_note(g)
            // e.g., "CLARIFICATION [SCH-1 | deadline]: Deadline is UNKNOWN for messages
            //        [M7, M8] (removed at M7, edit E7). Please confirm official deadline (v1): 2026-06-30."

        APPEND GroupRecord(group_key_str, g) TO groups
        APPEND NoteRecord(group_key_str, note_category, status="ACTIVE", note_text, g) TO notes

    RETURN (groups, notes)
```

### Why This Produces the Minimum Necessary Correction Notes
Under the official problem statement rule:
1. Every valid affected message has **exactly one** `(scholarship_id, field_name, originating_edit_id)` tuple per field (proven because each message has exactly one parent and one active state per field).
2. Therefore, the grouping partitions the set of `INCORRECT` `(message_id, field_name)` occurrences into **disjoint equivalence classes** indexed by originating edit.
3. Restored descendants change `originating_edit_id` and evaluate to `CORRECT`, so they are automatically excluded.
4. Merging two groups with **different** `originating_edit_id` values would lose exact attribution required by *"Group affected message IDs by disputed field and originating edit."*
5. Splitting a single group would produce duplicate notes for the same root edit.
6. Hence, emitting **exactly one note per distinct qualifying `(scholarship_id, field_name, originating_edit_id)`** is provably the unique minimum under the official rule!

---

## MODULE F — Office Update & Note Withdrawal

```text
FUNCTION ApplyOfficeUpdate(scholarship_id, new_fee, new_deadline, reason, actor):
    BEGIN SQLITE TRANSACTION:
        prev_office = get_active_office_record(scholarship_id)
        IF prev_office IS NONE:
            RAISE NotFound("Scholarship not found")

        // Enforce change exists
        IF new_fee == prev_office.fee AND new_deadline == prev_office.deadline:
            RAISE ValidationError("Office update specifies no changes")

        // 1. Deactivate previous flag (NEVER delete/overwrite prior row)
        mark_office_version_superseded(prev_office.id)

        // 2. Append immutable new office record version
        new_version = prev_office.version + 1
        new_office = insert_office_record(scholarship_id, new_version, new_fee, new_deadline, is_active=TRUE, reason)

        // 3. Create new analysis_run linked to new_office.id
        run_id = create_analysis_run(trigger="OFFICE_UPDATE", scholarship_id, new_office.id)

        // 4. Re-run Modules B-E deterministically for this scholarship
        //    (Note: graph structure & field_states don't depend on office value,
        //     only Modules D & E depend on new_office!)
        new_evaluations = DetectDiscrepancies(valid_order, field_states, invalid_reason, {scholarship_id: new_office})
        (new_groups, new_note_candidates) = GroupAndGenerateNotes(new_evaluations)

        // 5. Diff prior ACTIVE notes vs new_note_candidates by group_key_str
        prev_active_notes = get_active_notes(scholarship_id)   // keyed by group_key_str
        new_keys = keys(new_note_candidates)

        withdrawn_count = 0
        kept_count = 0
        created_count = 0

        // 5a. Withdraw notes no longer needed
        FOR EACH old_key IN SORT(keys(prev_active_notes)):
            old_note = prev_active_notes[old_key]
            IF old_key NOT IN new_keys:
                withdrawal_reason = (
                    "Office record updated v" + prev_office.version + " -> v" + new_version +
                    ": " + old_note.field_name + " changed from " + prev_office.get(old_note.field_name) +
                    " to " + new_office.get(old_note.field_name) +
                    "; effective value " + old_note.effective_value + " now matches official record."
                )
                UPDATE old_note SET status = "WITHDRAWN",
                                    withdrawn_by_office_version = new_version,
                                    withdrawn_at_run_id = run_id,
                                    withdrawal_reason = withdrawal_reason
                APPEND AuditLog("NOTE_WITHDRAWN", scholarship_id, old_note.id, withdrawal_reason, actor)
                withdrawn_count += 1

        // 5b. Keep still-needed active notes (do NOT duplicate!)
        FOR EACH new_key IN SORT(new_keys):
            cand = new_note_candidates[new_key]
            IF new_key IN prev_active_notes:
                // Update run snapshot link / refreshed note text for new official value, preserving original created_at & note ID
                kept_note = prev_active_notes[new_key]
                log_if_official_value_changed(kept_note, new_office, run_id)
                kept_count += 1
            ELSE:
                // Brand new discrepancy caused by the office update (e.g., previously CORRECT value now wrong)
                created_note = insert_correction_note(cand, status="ACTIVE", created_at_run_id=run_id)
                APPEND AuditLog("NOTE_CREATED", scholarship_id, created_note.id, "Triggered by office update v" + new_version, actor)
                created_count += 1

        // 6. Save updated evaluations snapshot + audit summary
        persist_evaluations_and_groups(run_id, new_evaluations, new_groups)
        APPEND AuditLog("OFFICE_UPDATE_APPLIED", scholarship_id, new_office.id, summary_diff, actor)

    COMMIT TRANSACTION
    RETURN OfficeUpdateSummary(prev_office, new_office, withdrawn_count, kept_count, created_count, changed_decisions)
```

---

## MODULE G — Determinism & Complexity Analysis

### Determinism Guarantees
| Pipeline Stage | Source of Potential Non-Determinism | Guarantee Applied |
|---|---|---|
| Record Validation | Upload row order / duplicate arrival | Sort keys before emitting; quarantine conflicting duplicates (never "first/last wins"). |
| Graph Building | Hash map iteration order | Sort `all_ids`, `roots`, `children_map[p]`, and initial invalid queue lexicographically. |
| Field-State Propagation | Arbitrary parent-child visit order | Iterative BFS with sorted queues produces identical visit order across runs. |
| Discrepancy Detection | Set order | Iterate sorted `scholarship_id`, sorted `message_id`, fixed field list `["fee", "deadline"]`. |
| Grouping & Notes | Hash-group iteration / message list order | Sort group keys `(scholarship_id, field_name, originating_edit_id)` and sort `affected_message_ids`. |
| API Responses | SQLite implicit row order | Explicit `ORDER BY` clauses on every `SELECT` query. |

### Time & Space Complexity
Let `V` = number of messages, `E` = number of parent→child edges (`E ≤ V` since every message has at most one parent), `F = 2` (tracked fields: `fee`, `deadline`), `G` = number of unique correction/unknown groups (`G ≤ V × F`).

| Module | Time Complexity | Space Complexity | Notes |
|---|---|---|---|
| A — Validation | `O(V log V)` | `O(V)` | Dominated by canonical sorting. |
| B — Graph Reconstruction & Cycle Isolation | `O(V log V)` | `O(V)` | Iterative BFS; sorting children lists gives `log V` factor (`E ≤ V`). |
| C — Field-State Tracking | `O(V × F) = O(V)` | `O(V)` | Single pass per valid tree; each state inherits in `O(1)`. |
| D — Discrepancy Detection | `O(V × F) = O(V)` | `O(V)` | Constant-time equality check per field. |
| E — Correction Grouping | `O(V log V)` | `O(V)` | Sorting group keys & affected message ID lists. |
| F — Office Update | `O(V_s log V_s)` | `O(V_s)` | Scoped to only the updated scholarship (`V_s ≪ V` when multiple scholarships exist). |

Because `V` with `E ≤ V` is linear in message count and all traversals are **iterative**, even a 50,000-message forwarding chain executes in well under a second in Python with zero stack-overflow risk.

---

## Consistency Check Against Official Problem Statement

- [x] Omitted inherits parent state including `originating_edit_id`.
- [x] Explicit `DELETE` produces `UNKNOWN` (never `INCORRECT`).
- [x] Restoration stops ancestor discrepancy for that branch only.
- [x] Later incorrect edit starts a fresh origin & separate group.
- [x] Broken chains and cycles isolated without blocking valid components.
- [x] Minimal grouping key `(scholarship_id, field_name, originating_edit_id)`.
- [x] Office update withdraws obsolete notes with explicit reasons and preserves history.
- [x] Zero executable code present.
