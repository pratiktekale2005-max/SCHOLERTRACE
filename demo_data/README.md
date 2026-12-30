# SYNTHETIC DEMO DATA — NOT OFFICIAL EVENT DATA

> **Disclaimer:** Every record in this folder is **fictional, synthetic demonstration data** created exclusively for testing and demonstrating **SCHOLARTRACE** when no organizer-supplied dataset is available. Do **not** represent this data as official PVG Tech-Fiesta Codeathon 2026 event data.

## Files
- `synthetic_scholarships.json` — Combined canonical JSON dataset (**5 fictional scholarships**, **42 message rows** / 41 unique IDs with 1 conflicting duplicate ID).
- `expected_results.json` — Independently derived expected totals, correction-note groups, unknown-clarification groups, isolated review cases, key node checks, and a sample office-update withdrawal scenario.

## Scenario Coverage

| Scholarship ID | Fictional Name | Official v1 (Fee / Deadline) | Scenarios Demonstrated |
|---|---|---|---|
| `DEMO-SCH-01` | Horizon Merit Scholarship | `5000` / `2026-06-30` | Original root, correct forward, multiple branches from `S1-M1`, inherited wrong fee & deadline, **restoration (`S1-M4`)**, **new wrong edit after restoration (`S1-M6`)** |
| `DEMO-SCH-02` | Civic Engineering Grant | `12000` / `2026-07-10` | **Explicit `DELETE` of fee (`S2-M1`)**, restore from `UNKNOWN` (`S2-M3`), **explicit `DELETE` of deadline (`S2-M4`)**, simultaneous `INCORRECT` fee + `UNKNOWN` deadline (`S2-M6`, `S2-M7`) |
| `DEMO-SCH-03` | Open Access Fellowship | `0` / `2026-08-01` | **Valid `fee = 0` free scholarship**, incorrect non-zero fee edit (`S3-M2`), restoration back to `0` (`S3-M4`), independent deadline edit (`S3-M5`) |
| `DEMO-SCH-04` | Regional Science Award | `2500` / `2026-09-15` | Valid independent chain (`S4-M0..M2`) **alongside** missing parent (`S4-O1`, `S4-O2`) and 3-node circular chain + cycle descendant (`S4-C1..C4`) |
| `DEMO-SCH-05` | Community Arts Stipend | `1500` / `2026-10-20` | Valid independent chain (`S5-M0..M4`), **conflicting duplicate ID (`S5-DUP`)**, child of quarantined parent (`S5-D1`), **cross-scholarship parent (`S5-X1` → `S1-M0`)**, ideal live **office-update withdrawal** demo |

## How to Demo
1. Open http://127.0.0.1:5173/ → **Data Import**.
2. Choose `demo_data/synthetic_scholarships.json` under **Combined Dataset (JSON)** and click **Import Dataset** (keep auto-analyze checked).
3. Inspect **Dashboard** (verify `Incorrect = 17` and `Unknown = 6` are shown separately).
4. Inspect **Forwarding Tree** for `DEMO-SCH-01` (restoration & branches), `DEMO-SCH-02` (unknown vs incorrect), `DEMO-SCH-03` (`fee = 0`), `DEMO-SCH-04` (isolated missing parent & cycle).
5. Inspect **Correction Notes** (9 `INCORRECT_CORRECTION` notes, 2 `UNKNOWN_CLARIFICATION` notes).
6. Open **Office & Audit** for `DEMO-SCH-05` → update **New Fee** from `1500` to `2000` → click **Apply Update & Re-evaluate** → confirm `DEMO-SCH-05|fee|S5-E1-FEE` moves to **Withdrawn Notes** while `DEMO-SCH-05|deadline|S5-E3-DL` stays **Active**.
