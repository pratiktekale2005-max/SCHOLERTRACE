# SCHOLARTRACE — Algorithm Explanation (Judge Defense Sheet)

**Source of Truth:** `backend/app/engine.py`  
**Core Properties:** Rule-based (no runtime AI/LLM), deterministic regardless of upload order, iterative (stack-safe), independent per field (`fee`, `deadline`).

---

## 1. Parent–Child Forwarding & Field Inheritance

- Every original message (`parent_message_id = null`) sets baseline `fee` and `deadline`.
- Every forward declares `parent_message_id` and records **only** explicitly edited fields.
- Each valid message carries **two independent `FieldState` objects** (`fee` and `deadline`), each storing:
  1. `effective_value` (normalized string, e.g., `"5000"`, `"0"`, `"2026-06-30"`, or `None` if `UNKNOWN`)
  2. `knowledge_status` (`KNOWN` | `UNKNOWN` | `UNDETERMINED`)
  3. `originating_edit_id` (the explicit edit ID that established this value)
  4. `last_changing_message_id` (the message ID owning that edit)
- **Propagation rules (parent processed strictly before child via iterative BFS):**
  - **Omitted field** → inherit **all 4 attributes** from parent unchanged.
  - **Explicit `SET`** → `knowledge_status = KNOWN`, update `effective_value`; new origin (unless no-op — see Section 6).
  - **Explicit `DELETE`** → `knowledge_status = UNKNOWN`, `effective_value = None`, new origin = delete edit ID.

---

## 2. Why `INCORRECT` and `UNKNOWN` Are Strictly Separate

| Property | `INCORRECT` | `UNKNOWN` |
|---|---|---|
| Cause | Explicit `SET` (or inherited `SET`) whose value differs from active office record | Explicit `DELETE` (or missing baseline at root) |
| Effective Value | Concrete wrong value (e.g., `"15000"` vs `"12000"`) | `None` (no value stated) |
| Note Category | `INCORRECT_CORRECTION` | `UNKNOWN_CLARIFICATION` |
| Meaning to Student | "This forward states the **wrong** value." | "This detail is **missing/removed** — verify official value." |

**Verified Example (`DEMO-SCH-02`, official fee `12000`, deadline `2026-07-10`):**
- `S2-M1` deletes `fee` (`S2-E1-FEE`) → `fee = UNKNOWN`, `deadline = CORRECT`.
- `S2-M3` restores `fee = 12000` (`S2-E3-FEE`) → closes `S2-E1-FEE`.
- `S2-M4` deletes `deadline` (`S2-E4-DL`) → `deadline = UNKNOWN`.
- `S2-M6` sets `fee = 15000` (`S2-E6-FEE`) → **simultaneously `fee = INCORRECT` AND `deadline = UNKNOWN`** (`S2-M7` inherits both).

**Boundary Trap Handled (`DEMO-SCH-03`, official fee `0`):**
- `normalize_fee` uses `Decimal` and never uses falsy checks (`if not fee:`). Free scholarship `fee = 0` is stored as canonical `"0"` and evaluates **`CORRECT`** (verified in `T-29`, `S3-M0`, and restoration `S3-M4`).

---

## 3. Identifying the Originating Edit & Handling Restoration

Because omitted fields inherit `originating_edit_id`:
- If `S1-M2` changes fee from `5000 → 6000` (`S1-E2-FEE`) and `S1-M3` omits fee, **both** `S1-M2` and `S1-M3` trace to `S1-E2-FEE`.
- When **`S1-M4`** explicitly sets fee back to `5000` (`S1-E4-FEE`), it matches the office record → **`CORRECT`**, closing `S1-E2-FEE` for that branch (`S1-M5` inherits `5000 CORRECT`).
- When **`S1-M6`** later edits fee to `6500` (`S1-E6-FEE`), it opens a **separate** group from `S1-E2-FEE`.

---

## 4. Minimal Correction-Note Grouping Proof

- Grouping key: **`(scholarship_id, field_name, originating_edit_id)`**
- Each valid message has **at most one parent** and therefore **exactly one** effective state and **one** `originating_edit_id` per field.
- Thus, the grouping **partitions** all `INCORRECT` `(message_id, field_name)` evaluations into disjoint equivalence classes.
- Merging two groups with different `originating_edit_id` values destroys exact edit attribution; splitting one group creates duplicate notes.
- Therefore, emitting **1 note per distinct qualifying group** is the unique minimum under the official grouping rule.
- **On the synthetic dataset:** `17` incorrect field evaluations → **`9` `INCORRECT_CORRECTION` notes** (+ `2` separate `UNKNOWN_CLARIFICATION` notes for `6` unknown fields).

---

## 5. Handling Broken Chains, Cycles & Conflicting Duplicates

Because every message has `in-degree ≤ 1`, the dataset graph partitions cleanly into three disjoint regions:

1. **Immediate faults** (`SELF_LOOP`, `MISSING_PARENT`, `CROSS_SCHOLARSHIP_PARENT`, `PARENT_QUARANTINED`): isolated first; iterative BFS marks all reachable descendants `ANCESTOR_INVALID`.
2. **Valid rooted trees:** traversed via sorted iterative BFS from valid roots → guaranteed acyclic topological order.
3. **Unvisited leftover nodes:** mathematically **must** belong to a pure cycle (`CIRCULAR_CHAIN`) or branch off a cycle (`DESCENDANT_OF_CYCLE`) — classified by walking parent pointers with a `seen` path map.

- **Verified on `DEMO-SCH-04`:** Missing parent (`S4-O1` → `S4-GHOST-999`, `S4-O2`) and 3-node cycle + descendant (`S4-C1←S4-C3←S4-C2←S4-C1`, `S4-C4←S4-C2`) are isolated as `REQUIRES_REVIEW`, while valid chain `S4-M0..M2` still evaluates normally.
- **Verified on `DEMO-SCH-05`:** Conflicting duplicate `S5-DUP` (fees `1800` vs `2200`) is quarantined at import time (`CONFLICTING_DUPLICATE_ID`) instead of overwriting; its child `S5-D1` becomes `PARENT_QUARANTINED`; `S5-X1` (parent `S1-M0` in `DEMO-SCH-01`) becomes `CROSS_SCHOLARSHIP_PARENT`.

---

## 6. Office Record Updates & Note Withdrawal

When `POST /api/office-update` runs (verified on **`DEMO-SCH-05`**, fee `1500 → 2000`, deadline unchanged):
1. Mark `v1` inactive (never delete/overwrite) and append immutable `v2`.
2. Re-run discrepancy detection & grouping for that scholarship.
3. Diff prior `ACTIVE` notes against new qualifying groups by `group_key`:
   - Resolved group (`DEMO-SCH-05|fee|S5-E1-FEE`) → **`WITHDRAWN`** with explicit reason (`"Office record updated v1 -> v2: fee changed from '1500' to '2000'; effective value '2000' now matches official record."`).
   - Unchanged group (`DEMO-SCH-05|deadline|S5-E3-DL`) → **kept `ACTIVE`** (no duplicate created).
   - Newly failing group (`DEMO-SCH-05|fee|S5-E0-FEE` covering `S5-M0, S5-M3, S5-M4`) → **new `ACTIVE` note created**.
4. Persist snapshot + `changed_decisions` (`5` fee flips) + immutable `audit_logs`.

### Configurable Ambiguity Note (`AMB-10`)
- `DEFAULT_NOOP_PRESERVES_ORIGIN = True` in `backend/app/engine.py`: if a forward explicitly sets the **same** value as its parent, it keeps the parent's `originating_edit_id`, matching *"last message that **changed** the field."*

---

## 7. Determinism & Complexity

- **Upload-order determinism:** All IDs, child lists, BFS queues, group keys, and member lists are sorted lexicographically; conflicting duplicates are quarantined (no first/last wins); SQL queries use explicit `ORDER BY`. Verified across **10 random permutations** (`T-20`).
- **Time complexity:** **`O(V log V)`** (sorting dominates; BFS & field propagation are linear `O(V)` since `E ≤ V`).
- **Space complexity:** **`O(V)`**.
- **Stack safety:** Iterative BFS handles a **5,000-node deep chain** (`T-23`) with zero `RecursionError`.
