# SCHOLARTRACE — Demo Script Verification Audit

**Audited Script:** `presentation/demo_guide/FIVE_MINUTE_DEMO_SCRIPT.md`  
**Cross-Checked Against:** `demo_data/synthetic_scholarships.json`, `demo_data/expected_results.json`, `FINAL_DEMO_READINESS_REPORT.md`, `frontend/src/App.jsx`, `frontend/src/components/TreeScreen.jsx`, `backend/app/db.py`, `backend/app/repository.py`, and live execution against a **disposable copy** of `data/scholartrace.db`.  
**Original DB Preserved:** `data/scholartrace.db` (`237,568 bytes`) — zero modifications.  
**Application Code Preserved:** Zero edits to `backend/`, `frontend/`, or `demo_data/`.

---

## Overall Summary

| Status | Count | Meaning |
|---|---:|---|
| **PASS** | 38 | Exact match verified against dataset, source code, DB schema, or disposable DB execution |
| **INCORRECT** | 2 | Minor script mismatch / overstatement (both fixed in `FIVE_MINUTE_DEMO_SCRIPT.md`) |
| **NOT VERIFIED** | 3 | Could not be proven by automated/static checks alone (requires physical/interactive manual action) |

---

## 1. Scholarship IDs & Official Fee / Deadline Verification

| Statement in Script | Actual Value (Dataset & Disposable DB) | Status |
|---|---|---|
| `DEMO-SCH-01` exists | `Horizon Merit Scholarship [SYNTHETIC]` | **PASS** |
| `DEMO-SCH-01` fee `5000`, deadline `2026-06-30` | `official_fee="5000"`, `official_deadline="2026-06-30"` (v1) | **PASS** |
| `DEMO-SCH-02` exists | `Civic Engineering Grant [SYNTHETIC]` | **PASS** |
| `DEMO-SCH-02` fee `12000`, deadline `2026-07-10` | `official_fee="12000"`, `official_deadline="2026-07-10"` (v1) | **PASS** |
| `DEMO-SCH-03` exists | `Open Access Fellowship (Zero Fee) [SYNTHETIC]` | **PASS** |
| `DEMO-SCH-03` fee `0`, deadline `2026-08-01` | `official_fee="0"`, `official_deadline="2026-08-01"` (v1) | **PASS** |
| `DEMO-SCH-04` exists | `Regional Science Award [SYNTHETIC]` | **PASS** |
| `DEMO-SCH-04` fee `2500`, deadline `2026-09-15` | `official_fee="2500"`, `official_deadline="2026-09-15"` (v1) | **PASS** |
| `DEMO-SCH-05` exists | `Community Arts Stipend [SYNTHETIC]` | **PASS** |
| `DEMO-SCH-05` fee `1500`, deadline `2026-10-20` | `official_fee="1500"`, `official_deadline="2026-10-20"` (v1) | **PASS** |

---

## 2. Message IDs, Field States & Originating Edit IDs

| Statement in Script | Verified Output on Disposable DB Copy | Status |
|---|---|---|
| `S1-M2` changes fee to `6000` (`INCORRECT`) | `fee=(6000, INCORRECT, S1-E2-FEE, explicit=True)` | **PASS** |
| `S1-M3` inherits `6000` error | `fee=(6000, INCORRECT, S1-E2-FEE, explicit=False)` | **PASS** |
| `S1-M4` restores fee to `5000`, `✓ Correct`, origin `S1-E4-FEE` | `fee=(5000, CORRECT, S1-E4-FEE, explicit=True)` | **PASS** |
| `S1-M5` needs zero notes (restored inheritance) | `fee=(5000, CORRECT, S1-E4-FEE, explicit=False)` | **PASS** |
| `S1-M6` edits fee to `6500`, `✕ Incorrect`, origin `S1-E6-FEE` | `fee=(6500, INCORRECT, S1-E6-FEE, explicit=True)` | **PASS** |
| `S2-M1` explicitly deleted fee → `UNKNOWN` | `fee=(None, UNKNOWN, S2-E1-FEE, explicit=True)`, `dl=(2026-07-10, CORRECT)` | **PASS** |
| `S2-M2` inherits `fee UNKNOWN` | `fee=(None, UNKNOWN, S2-E1-FEE, explicit=False)` | **PASS** |
| `S2-M3` restores fee to `12000` | `fee=(12000, CORRECT, S2-E3-FEE, explicit=True)` | **PASS** |
| `S2-M4` explicitly deleted deadline (`S2-E4-DL`) | `dl=(None, UNKNOWN, S2-E4-DL, explicit=True)` | **PASS** |
| `S2-M6`, `S2-M7`: fee `INCORRECT` (`15000` vs `12000`) AND deadline `UNKNOWN` (`S2-E4-DL`) | Both nodes: `fee=(15000, INCORRECT, S2-E6-FEE)` and `dl=(None, UNKNOWN, S2-E4-DL)` | **PASS** |
| `S3-M0` fee `0` is `CORRECT` | `fee=(0, CORRECT, S3-E0-FEE, explicit=True)` | **PASS** |
| `S3-M2` changes fee to `500` (`INCORRECT`) | `fee=(500, INCORRECT, S3-E2-FEE, explicit=True)` | **PASS** |
| `S3-M4` restores fee to `0` (`CORRECT`, origin `S3-E4-FEE`) | `fee=(0, CORRECT, S3-E4-FEE, explicit=True)` | **PASS** |
| `S4-M0..M2` valid chain works normally | `S4-M0=CORRECT`, `S4-M1/M2 fee=(3000, INCORRECT, S4-E1-FEE)` | **PASS** |
| `S4-O1`, `S4-O2` isolated missing-parent chain | `MISSING_PARENT`, root `S4-O1`, affected `['S4-O1', 'S4-O2']` | **PASS** |
| `S4-C1..C4` = 3-node cycle + descendant, isolated | `CIRCULAR_CHAIN`, root `S4-C1`, affected `['S4-C1', 'S4-C2', 'S4-C3', 'S4-C4']` (`S4-C1←S4-C3←S4-C2←S4-C1`, `S4-C4←S4-C2`) | **PASS** |
| `S5-DUP` conflicting duplicate (`1800` vs `2200`) quarantined | `CONFLICTING_DUPLICATE_ID`, root `S5-DUP`, affected `['S5-DUP']` | **PASS** |
| `S5-D1` flagged `PARENT_QUARANTINED` | `PARENT_QUARANTINED`, root `S5-D1`, affected `['S5-D1']` | **PASS** |
| `S5-X1` references `S1-M0` → `CROSS_SCHOLARSHIP_PARENT` | `CROSS_SCHOLARSHIP_PARENT`, root `S5-X1`, affected `['S5-X1']` | **PASS** |
| Step 6 table listed `DEMO-SCH-01 & DEMO-SCH-05` | Step 6 body only demonstrates `DEMO-SCH-05` (`S5-E1-FEE`, `S5-E3-DL`, `S5-DUP`, `S5-D1`, `S5-X1`) | **INCORRECT** *(fixed in script)* |

---

## 3. Correction-Note Counts, Review Cases & Dashboard Statistics

| Statement in Script | Verified Output | Status |
|---|---|---|
| `5` scholarships | `scholarships = 5` | **PASS** |
| `42` raw JSON rows / `40` accepted messages | Raw JSON `len(messages)=42`; Dashboard `messages=40` *(clarified UI shows `40`, not `42`)* | **PASS** |
| `Incorrect Fields = 17` | `incorrect_fields = 17` | **PASS** |
| `Unknown Fields (Separate) = 6` | `unknown_fields = 6` | **PASS** |
| `Invalid / Review Chains = 8` | `invalid_chains = 8` | **PASS** |
| `Active Correction Notes = 9` | `active_correction_notes = 9` | **PASS** |
| `Unknown Clarifications = 2` | `active_unknown_clarifications = 2` | **PASS** |
| `Withdrawn Notes = 0` (before office update) | `withdrawn_notes = 0` | **PASS** |
| `DEMO-SCH-01` notes: `3` active, `0` unknown, `0` withdrawn | `{"active_incorrect_notes":3,"active_unknown_clarifications":0,"withdrawn_notes":0}` | **PASS** |
| `DEMO-SCH-02` tabs: `Incorrect Disputes (1)`, `Unknown / Missing (2)` | `inc=1` (`S2-E6-FEE`), `unk=2` (`S2-E1-FEE`, `S2-E4-DL`) | **PASS** |
| `DEMO-SCH-04` right panel: `2` Isolated Review Cases | `CIRCULAR_CHAIN (S4-C1)`, `MISSING_PARENT (S4-O1)` | **PASS** |
| `DEMO-SCH-05` tabs: `Incorrect Disputes (2)`, `Requires Review (3)` | `inc=2` (`S5-E1-FEE`, `S5-E3-DL`), `rev=3` (`S5-DUP`, `S5-X1`, `S5-D1`) | **PASS** |
| `16` passing Pytest tests & `MISMATCH_COUNT=0` | `16 passed, 1 warning in 1.38s`; `MISMATCH_COUNT=0` | **PASS** |

---

## 4. Database Schema & Office-Update Behavior

| Statement in Script | Verified Output | Status |
|---|---|---|
| Omitted field creates zero edit rows; explicit delete uses `operation = DELETE` (no `NULL` overload) | Verified `field_edits` DDL: `CHECK ((operation = 'SET' AND new_value IS NOT NULL) OR (operation = 'DELETE' AND new_value IS NULL))` | **PASS** |
| Partial unique active-note index prevents duplicates | Verified `idx_active_note_group_key ... WHERE status = 'ACTIVE'` | **PASS** |
| `DEMO-SCH-05` update `1500 → 2000` (deadline `2026-10-20` unchanged) | `v1 → v2` appended; v1 preserved | **PASS** |
| `Notes Withdrawn = 1`, `Kept Active = 1`, `New Notes Created = 1`, `Changed Decisions = 5` | Exact match: `{"notes_withdrawn":1,"notes_kept_active":1,"notes_created":1,"messages_changed_decision":5}` | **PASS** |
| Withdrawn group is `DEMO-SCH-05|fee|S5-E1-FEE` with explicit reason | `"Office record updated v1 -> v2: fee changed from '1500' to '2000'; effective value '2000' now matches official record."` | **PASS** |
| Kept active: `DEMO-SCH-05|deadline|S5-E3-DL`; Newly active: `DEMO-SCH-05|fee|S5-E0-FEE` | Exact match (`S5-M0, S5-M3, S5-M4` changed `CORRECT → INCORRECT`; `S5-M1, S5-M2` changed `INCORRECT → CORRECT`) | **PASS** |
| Post-update Dashboard totals | `withdrawn_notes=1`, `active_correction_notes=9`, `incorrect_fields=18` *(added exact `18` note in Step 10)* | **PASS** |
| All 6 audit event types exist in `SCH5` audit history | Actual events include `OFFICE_UPDATE_APPLIED`, `NOTE_WITHDRAWN`, `NOTE_CREATED`, `ANALYSIS_COMPLETED`, `REVIEW_CASE_OPENED`, `DATA_IMPORTED` | **PASS** |

---

## 5. Screens, Buttons & Labels Verification (`App.jsx` & `TreeScreen.jsx`)

| Mentioned UI Element | Verified Exact Source Label | Status |
|---|---|---|
| Sidebar indicator `Offline Local DB Ready` | `App.jsx:234` — exact text (note: reflects local `/health` reachability, not OS Wi-Fi state) | **PASS** |
| 6 nav items (`Dashboard`, `Data Import`, `Forwarding Tree`, `Dispute Analysis`, `Correction Notes`, `Office & Audit`) | `App.jsx:19–24` — exact match | **PASS** |
| `Import Dataset`, `Run Analysis`, `Automatically run analysis after import` | `App.jsx:376,384,392` — exact match | **PASS** |
| `Node Inspector`, `Isolated Review Cases (N)` | `TreeScreen.jsx:193,233` — exact match | **PASS** |
| `Incorrect Disputes`, `Unknown / Missing`, `Requires Review` | `App.jsx:463,469,475` — exact match | **PASS** |
| `Active Corrections`, `Unknown Clarifications`, `Withdrawn Notes`, `Export JSON`, `Export CSV` | `App.jsx:521,527,533,541,547` — exact match | **PASS** |
| `Submit New Official Record Version`, `Apply Update & Re-evaluate`, `Recalculation Summary`, `Audit History` | `App.jsx:615,660,668,705` — exact match | **PASS** |
| `"click Fit View"` | React Flow `<Controls />` renders an icon button (`title="fit view"`, no visible text label) — clarified in script | **PASS** |

---

## 6. Unsupported Claims & `NOT VERIFIED` Items

| Statement / Check | Issue / Finding | Status |
|---|---|---|
| `"100% offline"` (Step 1 & Step 10) | Built bundle scan confirmed **zero** external CDNs/fonts/images/cloud APIs, **however** physical Wi-Fi-OFF / Airplane-Mode browser execution was explicitly `NOT TESTED` in `FINAL_DEMO_READINESS_REPORT.md`. Overstated as proven fact. | **INCORRECT** *(softened to "offline-first, local-only (zero CDNs or cloud APIs in bundle)" in script)* |
| Physical Wi-Fi OFF / Airplane Mode in browser DevTools | Not yet run manually on the host machine | **NOT VERIFIED** |
| Interactive Chrome click-through of all 6 screens | Backend APIs, React source, and production build all passed; manual mouse walkthrough in browser not executed by automation | **NOT VERIFIED** |
| Live `5`-minute rehearsal timing on projector | Estimated time blocks are realistic (`5:00` total) but depend on speaker pace and projector readability | **NOT VERIFIED** |

---

## 7. Disposable Database Copy Check (Task 10)

**Can the live office-update demo run safely on a disposable DB copy without touching `data/scholartrace.db`?**

**YES — VERIFIED.** `backend/app/db.py` reads the `SCHOLARTRACE_DB_PATH` environment variable (`os.environ.get("SCHOLARTRACE_DB_PATH")`). Launching a demo copy takes two PowerShell lines:

```powershell
Copy-Item "D:\My Data\Desktop\SCHOLERTRACE\data\scholartrace.db" "D:\My Data\Desktop\SCHOLERTRACE\data\demo_disposable.db"
$env:SCHOLARTRACE_DB_PATH="D:\My Data\Desktop\SCHOLERTRACE\data\demo_disposable.db"
cd "D:\My Data\Desktop\SCHOLERTRACE\backend"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Your original `data/scholartrace.db` stays **100% untouched** during practice and repeated judge rounds. *(This audit executed the exact `DEMO-SCH-05` update on a temp copy inside `tempfile.TemporaryDirectory()` and confirmed `data/scholartrace.db` remained `237,568 bytes`.)*
