# SCHOLARTRACE — Synthetic Dataset Explanation Sheet

> **DISCLOSURE:** `demo_data/synthetic_scholarships.json` is **SYNTHETIC DEMONSTRATION DATA — NOT OFFICIAL EVENT DATA**. It was created solely to test and demonstrate every requirement of SCHOLARTRACE when no organizer-supplied dataset is available.

---

## High-Level Totals (Verified: `MISMATCH_COUNT=0`)

| Metric | Value | Why This Number? |
|---|---:|---|
| Fictional scholarships | **5** | `DEMO-SCH-01` through `DEMO-SCH-05` |
| Raw message rows in JSON | **42** | Includes **2 conflicting rows** sharing ID `S5-DUP` |
| Accepted message rows in SQLite | **40** | `41` unique IDs minus quarantined `S5-DUP` |
| Rejected message rows | **0** | All records follow valid schema types |
| Valid messages evaluated | **32** | `9 + 8 + 7 + 3 + 5 = 32` |
| Invalid-chain messages isolated | **8** | `6` in `DEMO-SCH-04` + `2` in `DEMO-SCH-05` |
| `INCORRECT_CORRECTION` groups | **9** | Minimum 1 note per `(scholarship, field, originating_edit)` |
| Incorrect field evaluations | **17** | `2+2+1+2+2+2+2+2+2 = 17` |
| `UNKNOWN_CLARIFICATION` groups | **2** | Strictly separate from incorrect groups |
| Unknown field evaluations | **6** | `S2-M1, S2-M2` (fee) + `S2-M4, S2-M5, S2-M6, S2-M7` (deadline) |
| Review cases | **5** | `2` in `DEMO-SCH-04` + `3` in `DEMO-SCH-05` |

---

## Scholarship-by-Scholarship Breakdown

### 1. `DEMO-SCH-01` — Horizon Merit Scholarship
- **Official v1:** Fee = `5000` | Deadline = `2026-06-30`
- **Messages (`9` valid, `0` invalid):**
  - `S1-M0` (root): SET fee `5000`, SET deadline `2026-06-30` → both `CORRECT`
  - `S1-M1` (← `S1-M0`): omitted → inherits `CORRECT` / `CORRECT`
  - **Branch A (Fee error → inheritance → restoration → new error):**
    - `S1-M2` (← `S1-M1`): SET fee `6000` (`S1-E2-FEE`) → `INCORRECT`
    - `S1-M3` (← `S1-M2`): omitted → inherits `6000 INCORRECT` (`S1-E2-FEE`)
    - `S1-M4` (← `S1-M3`): **SET fee `5000` (`S1-E4-FEE`)** → **RESTORED (`CORRECT`)**
    - `S1-M5` (← `S1-M4`): omitted → inherits `5000 CORRECT` (`S1-E4-FEE`)
    - `S1-M6` (← `S1-M5`): **SET fee `6500` (`S1-E6-FEE`)** → **NEW `INCORRECT` GROUP**
  - **Branch B (Independent deadline error):**
    - `S1-M7` (← `S1-M1`): SET deadline `2026-07-15` (`S1-E7-DL`) → `INCORRECT`
    - `S1-M8` (← `S1-M7`): omitted → inherits `2026-07-15 INCORRECT` (`S1-E7-DL`)
- **Generated Groups (`3` incorrect, `0` unknown, `0` review):**
  - `DEMO-SCH-01|fee|S1-E2-FEE` → `["S1-M2", "S1-M3"]`
  - `DEMO-SCH-01|fee|S1-E6-FEE` → `["S1-M6"]`
  - `DEMO-SCH-01|deadline|S1-E7-DL` → `["S1-M7", "S1-M8"]`

### 2. `DEMO-SCH-02` — Civic Engineering Grant
- **Official v1:** Fee = `12000` | Deadline = `2026-07-10`
- **Messages (`8` valid, `0` invalid):**
  - `S2-M0` (root): SET fee `12000`, SET deadline `2026-07-10` → both `CORRECT`
  - **Branch A (Fee deletion → inheritance → restoration):**
    - `S2-M1` (← `S2-M0`): **`DELETE fee` (`S2-E1-FEE`)** → `fee UNKNOWN`, `deadline CORRECT`
    - `S2-M2` (← `S2-M1`): omitted → inherits `fee UNKNOWN` (`S2-E1-FEE`)
    - `S2-M3` (← `S2-M2`): SET fee `12000` (`S2-E3-FEE`) → **restored from `UNKNOWN` to `CORRECT`!**
  - **Branch B (Deadline deletion + simultaneous incorrect fee):**
    - `S2-M4` (← `S2-M0`): **`DELETE deadline` (`S2-E4-DL`)** → `deadline UNKNOWN`
    - `S2-M5` (← `S2-M4`): omitted → inherits `deadline UNKNOWN` (`S2-E4-DL`)
    - `S2-M6` (← `S2-M5`): SET fee `15000` (`S2-E6-FEE`) → **`fee INCORRECT` AND `deadline UNKNOWN`**
    - `S2-M7` (← `S2-M6`): omitted → inherits both!
- **Generated Groups (`1` incorrect, `2` unknown, `0` review):**
  - `INCORRECT`: `DEMO-SCH-02|fee|S2-E6-FEE` → `["S2-M6", "S2-M7"]`
  - `UNKNOWN`: `DEMO-SCH-02|fee|S2-E1-FEE` → `["S2-M1", "S2-M2"]`
  - `UNKNOWN`: `DEMO-SCH-02|deadline|S2-E4-DL` → `["S2-M4", "S2-M5", "S2-M6", "S2-M7"]`

### 3. `DEMO-SCH-03` — Open Access Fellowship (Zero Fee)
- **Official v1:** Fee = **`0`** | Deadline = `2026-08-01`
- **Messages (`7` valid, `0` invalid):**
  - `S3-M0` (root): SET fee `0`, SET deadline `2026-08-01` → both `CORRECT` (proves `0` ≠ falsy/missing!)
  - `S3-M1` (← `S3-M0`): omitted → inherits `fee = 0 CORRECT`
  - `S3-M2` (← `S3-M1`): SET fee `500` (`S3-E2-FEE`) → `INCORRECT`
  - `S3-M3` (← `S3-M2`): omitted → inherits `500 INCORRECT`
  - `S3-M4` (← `S3-M3`): **SET fee `0` (`S3-E4-FEE`)** → **restored back to `0` (`CORRECT`)**
  - `S3-M5` (← `S3-M0`): SET deadline `2026-08-15` (`S3-E5-DL`) → `INCORRECT` (`fee = 0` stays `CORRECT`!)
  - `S3-M6` (← `S3-M5`): omitted → inherits `2026-08-15 INCORRECT`
- **Generated Groups (`2` incorrect, `0` unknown, `0` review):**
  - `DEMO-SCH-03|fee|S3-E2-FEE` → `["S3-M2", "S3-M3"]`
  - `DEMO-SCH-03|deadline|S3-E5-DL` → `["S3-M5", "S3-M6"]`

### 4. `DEMO-SCH-04` — Regional Science Award
- **Official v1:** Fee = `2500` | Deadline = `2026-09-15`
- **Messages (`3` valid, `6` isolated):**
  - Valid independent chain: `S4-M0` → `S4-M1` (SET fee `3000`, `S4-E1-FEE`) → `S4-M2`
  - Missing parent chain: `S4-O1` (parent **`S4-GHOST-999`**) → `S4-O2`
  - Circular chain + descendant: `S4-C1` ← `S4-C3` ← `S4-C2` (SET fee `9999`) ← `S4-C1`, plus `S4-C4` (parent `S4-C2`)
- **Generated Groups (`1` incorrect, `0` unknown, `2` review cases):**
  - `DEMO-SCH-04|fee|S4-E1-FEE` → `["S4-M1", "S4-M2"]`
  - Review: `MISSING_PARENT` (`S4-O1`) → `["S4-O1", "S4-O2"]`
  - Review: `CIRCULAR_CHAIN` (`S4-C1`) → `["S4-C1", "S4-C2", "S4-C3", "S4-C4"]`

### 5. `DEMO-SCH-05` — Community Arts Stipend
- **Official v1:** Fee = `1500` | Deadline = `2026-10-20`
- **Messages (`5` valid, `2` isolated in `messages`, `1` quarantined duplicate ID across `2` raw rows):**
  - Valid chain: `S5-M0` → `S5-M1` (SET fee `2000`, `S5-E1-FEE`) → `S5-M2`; `S5-M0` → `S5-M3` (SET deadline `2026-11-01`, `S5-E3-DL`) → `S5-M4`
  - Conflicting duplicate: **`S5-DUP`** appears twice (fee `1800` vs fee `2200`) → quarantined!
  - Child of quarantined parent: `S5-D1` (parent `S5-DUP`) → `PARENT_QUARANTINED`
  - Cross-scholarship reference: `S5-X1` (parent `S1-M0` from `DEMO-SCH-01`!) → `CROSS_SCHOLARSHIP_PARENT`
- **Generated Groups (`2` incorrect, `0` unknown, `3` review cases):**
  - `DEMO-SCH-05|fee|S5-E1-FEE` → `["S5-M1", "S5-M2"]`
  - `DEMO-SCH-05|deadline|S5-E3-DL` → `["S5-M3", "S5-M4"]`
  - Review: `CONFLICTING_DUPLICATE_ID` (`S5-DUP`), `PARENT_QUARANTINED` (`S5-D1`), `CROSS_SCHOLARSHIP_PARENT` (`S5-X1`)
- **Live Office Update (`1500 → 2000`):**
  - Withdrawn: `DEMO-SCH-05|fee|S5-E1-FEE`
  - Kept Active: `DEMO-SCH-05|deadline|S5-E3-DL`
  - Newly Incorrect: `DEMO-SCH-05|fee|S5-E0-FEE` (`["S5-M0", "S5-M3", "S5-M4"]`)
