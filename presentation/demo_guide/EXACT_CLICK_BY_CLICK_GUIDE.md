# SCHOLARTRACE — Exact Click-by-Click Demo Guide

**Dataset Disclosure:** **SYNTHETIC DEMO DATA — NOT OFFICIAL EVENT DATA** (`demo_data/synthetic_scholarships.json`).  
**Live URLs:** Frontend `http://127.0.0.1:5173/` | Backend `http://127.0.0.1:8000/`

> **Important Pre-Demo Tip (Protect Your Clean Snapshot):**  
> Your live `data/scholartrace.db` currently has the synthetic dataset loaded at **office v1** (`Withdrawn Notes = 0`). Before practising Step 8 (office update on `DEMO-SCH-05`), copy `data/scholartrace.db` to `data/scholartrace_v1_backup.db` so you can restore a clean v1 snapshot between judge rounds if needed.

---

## Click Sequence Table (Exact Labels Verified from `App.jsx` & `TreeScreen.jsx`)

| # | Time | Click / Select Action | Exact Value / Target | What Must Appear on Screen |
|---:|---|---|---|---|
| 1 | `0:00` | Open browser tab | `http://127.0.0.1:5173/` | Sidebar shows green dot: **Offline Local DB Ready**. Top screen: **Dashboard**. |
| 2 | `0:30` | Point at Dashboard KPI cards | Read totals | `Scholarships = 5`, `Messages = 40`, `Incorrect Fields = 17`, `Unknown Fields (Separate) = 6`, `Invalid / Review Chains = 8`, `Active Correction Notes = 9`, `Unknown Clarifications = 2`, `Withdrawn Notes = 0`. |
| 3 | `0:50` | Left sidebar → click **Data Import** | — | Three upload boxes (**Combined Dataset (JSON)**, **Office Records (JSON / CSV)**, **Messages (JSON / CSV)**), checkbox **Automatically run analysis after import**, buttons **Import Dataset** and **Run Analysis**. *(Only upload `demo_data/synthetic_scholarships.json` if starting from an empty DB!)* |
| 4 | `1:10` | Left sidebar → click **Forwarding Tree** | Top dropdown: **`DEMO-SCH-01 — Horizon Merit Scholarship [SYNTHETIC]`** | Graph loads. Click **Fit View** (bottom-left React Flow controls). |
| 5 | `1:20` | Click node **`S1-M4`** | Message node `S1-M4` | Right **Node Inspector**: Parent `S1-M3`, Fee Effective **`5000`**, Status **`✓ Correct`**, Source `Explicit SET here`, Origin Edit **`S1-E4-FEE`**. |
| 6 | `1:28` | Click node **`S1-M6`** | Message node `S1-M6` | Right **Node Inspector**: Parent `S1-M5`, Fee Effective **`6500`**, Status **`✕ Incorrect`**, Origin Edit **`S1-E6-FEE`**. |
| 7 | `1:36` | Top dropdown → select **`DEMO-SCH-03`** | **`DEMO-SCH-03 — Open Access Fellowship (Zero Fee) [SYNTHETIC]`** | Click **Fit View**. Click **`S3-M0`** → Fee Effective **`0`**, **`✓ Correct`**. Click **`S3-M4`** → Fee Effective **`0`**, **`✓ Correct`**, Origin **`S3-E4-FEE`**. |
| 8 | `1:48` | Top dropdown → select **`DEMO-SCH-04`** | **`DEMO-SCH-04 — Regional Science Award [SYNTHETIC]`** | Click **Fit View**. Left side: green/red valid chain `S4-M0..M2`. Right side (purple): `S4-O1`, `S4-O2`, `S4-C1..C4`. **Isolated Review Cases (2)**: `CIRCULAR_CHAIN — S4-C1` and `MISSING_PARENT — S4-O1`. |
| 9 | `2:00` | Left sidebar → click **Dispute Analysis** | Top dropdown: **`DEMO-SCH-02 — Civic Engineering Grant [SYNTHETIC]`** | Tab **Incorrect Disputes (1)** shows `fee`, origin `S2-E6-FEE (S2-M6)`, Official `12000`, Effective `15000`, Affected **`S2-M6, S2-M7`**. |
| 10 | `2:18` | Click tab **Unknown / Missing (2)** | — | Shows 2 rows: `deadline` origin `S2-E4-DL (S2-M4)` affecting **`S2-M4, S2-M5, S2-M6, S2-M7`**; and `fee` origin `S2-E1-FEE (S2-M1)` affecting **`S2-M1, S2-M2`**. Point out `S2-M6, S2-M7` appear independently in both tabs! *(Optional: mention `S2-M3` restored fee to `12000`, closing `S2-E1-FEE`.)* |
| 11 | `2:40` | Top dropdown → select **`DEMO-SCH-05`** | **`DEMO-SCH-05 — Community Arts Stipend [SYNTHETIC]`** | Click **Incorrect Disputes (2)** (shows `S5-E3-DL` and `S5-E1-FEE`). |
| 12 | `2:50` | Click tab **Requires Review (3)** | — | Shows: (1) `CONFLICTING_DUPLICATE_ID — Root: S5-DUP`, (2) `CROSS_SCHOLARSHIP_PARENT — Root: S5-X1`, (3) `PARENT_QUARANTINED — Root: S5-D1`. |
| 13 | `3:10` | Left sidebar → click **Correction Notes** | Top dropdown: **`DEMO-SCH-01`** | Tab **Active Corrections (3)** shows 3 cards: `DEMO-SCH-01|deadline|S1-E7-DL`, `DEMO-SCH-01|fee|S1-E2-FEE`, `DEMO-SCH-01|fee|S1-E6-FEE`. Point at **Export JSON** and **Export CSV** buttons. *(Optional: switch scholarship to `DEMO-SCH-02` → click **Unknown Clarifications (2)** to show separate note category.)* |
| 14 | `3:40` | Left sidebar → click **Office & Audit** | Top dropdown: **`DEMO-SCH-05`** | Current card shows **v1 — ACTIVE**, Fee **`1500`**, Deadline **`2026-10-20`**. |
| 15 | `3:48` | Fill **Submit New Official Record Version** form | New Fee: **`2000`**<br>New Deadline: `2026-10-20` *(leave unchanged)*<br>Change Reason: `Official circular revised fee`<br>Operator: `Scholarship Officer` | Click **Apply Update & Re-evaluate**. |
| 16 | `3:56` | Observe recalculation banner | — | **Recalculation Summary: v1 → v2**: `Notes Withdrawn = 1`, `Notes Kept Active = 1`, `New Notes Created = 1`, `Changed Decisions = 5` (`S5-M0`, `S5-M1`, `S5-M2`, `S5-M3`, `S5-M4` on `fee`). |
| 17 | `4:06` | Left sidebar → click **Correction Notes** (stay on **`DEMO-SCH-05`**) | Click tab **Withdrawn Notes (1)** | Strikethrough note **`DEMO-SCH-05|fee|S5-E1-FEE`** (`Created v1 → Withdrawn v2`) with **Withdrawal Reason** explaining `1500 → 2000`. Briefly click **Active Corrections (2)** to show `S5-E3-DL` stayed active and `S5-E0-FEE` was newly created! |
| 18 | `4:20` | Left sidebar → click **Office & Audit** (stay on **`DEMO-SCH-05`**) | Scroll to **Audit History** | Shows `OFFICE_UPDATE_APPLIED`, `NOTE_WITHDRAWN`, `NOTE_CREATED`, `ANALYSIS_COMPLETED`, `REVIEW_CASE_OPENED`, `DATA_IMPORTED`. |
| 19 | `4:45` | Left sidebar → click **Dashboard** | — | Wrap up: `Withdrawn Notes = 1` updated live across the whole system! |

---

## Live-Demo UI Watchouts (From Audit Report)
1. **Always click `Fit View`** on React Flow bottom-left Controls after switching scholarships on **Forwarding Tree** (so the tree centers perfectly on projector screens).
2. **Do the `DEMO-SCH-05` office update near the end (Step 15)** because the blue `Recalculation Summary` card stays visible if you switch scholarships on Screen 6 before reloading the page.
3. **Never click `Import Dataset` twice expecting a fresh reset** — our backend is idempotent and safely deduplicates/preserves existing data (`messages_accepted = 0`). To start fresh before the next judge group, restore your clean v1 DB backup file while the backend is stopped.
4. **`S5-DUP` is intentionally quarantined** at import time, so it appears in **Requires Review (3)** and **Isolated Review Cases**, NOT as a regular valid message node in the graph.
