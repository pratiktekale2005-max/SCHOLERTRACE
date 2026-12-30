# SCHOLARTRACE — 5-Minute Live Demo Script

**Event:** PVG Tech-Fiesta Hackathon 2026  
**Theme:** Theme 3 — Digital Trust | Problem Statement 1 (*Which scholarship forwards still need a correction?*)  
**Tagline:** *Trace the Change. Verify the Truth. Correct Only What Matters.*  
**Dataset Disclosure:** **SYNTHETIC DEMONSTRATION DATA — NOT OFFICIAL EVENT DATA** (`demo_data/synthetic_scholarships.json`).

---

## Time Budget Overview (Exact 5:00)

| Window | Duration | Step | Screen | Scholarship / Focus |
|---|---:|---|---|---|
| `0:00–0:30` | 30s | 1. Intro & Problem Statement | **Dashboard** | Overview & tagline |
| `0:30–0:50` | 20s | 2. Synthetic Dataset Explanation | **Dashboard** | Disclose synthetic data & 5 scholarships |
| `0:50–1:10` | 20s | 3. Dataset Import | **Data Import** | Show `synthetic_scholarships.json` import summary / ready state |
| `1:10–2:00` | 50s | 4. Forwarding Tree Demo | **Forwarding Tree** | `DEMO-SCH-01` (`S1-M4`, `S1-M6`), `DEMO-SCH-03` (`fee = 0`), `DEMO-SCH-04` (missing parent & cycle) |
| `2:00–2:40` | 40s | 5. Incorrect vs UNKNOWN | **Dispute Analysis** | `DEMO-SCH-02` (`S2-M1`, `S2-M3`, `S2-M6`) |
| `2:40–3:10` | 30s | 6. Originating Edit Attribution | **Dispute Analysis** | `DEMO-SCH-05` (`S5-E1-FEE`, `S5-E3-DL`, `S5-DUP`, `S5-D1`, `S5-X1`) |
| `3:10–3:40` | 30s | 7. Correction Notes Generation | **Correction Notes** | 9 corrections vs 2 unknown clarifications; Export CSV/JSON |
| `3:40–4:20` | 40s | 8. Office Update & Withdrawal | **Office & Audit** → **Correction Notes** | `DEMO-SCH-05` fee `1500 → 2000` |
| `4:20–4:45` | 25s | 9. Audit History | **Office & Audit** | Timeline & SQLite persistence |
| `4:45–5:00` | 15s | 10. Conclusion & Impact | **Dashboard** | Closing summary & Q&A |

---

## Full Word-for-Word Speaking Script

### Step 1 — Introduction & Problem Statement (`0:00–0:30`)
- **Screen:** `Dashboard`
- **Scholarship / ID:** All scholarships
- **Judge observes:** Clean royal-blue/white **SCHOLARTRACE** dashboard, **Offline Local DB Ready** indicator in bottom-left sidebar.
- **Say:**
  > "Good morning judges. We built **SCHOLARTRACE** — *Trace the Change. Verify the Truth. Correct Only What Matters.* When scholarship announcements get forwarded across student groups, people edit the fee or deadline, leave other fields blank, or accidentally delete details. Meanwhile, the scholarship office can update the official record later. Sending a warning for every single message spams students — and calling a *deleted* field 'wrong' misleads them. SCHOLARTRACE is an offline-first, local-only, deterministic system — zero external CDNs or cloud APIs — that traces every discrepancy to the exact originating edit, isolates broken and circular chains, keeps UNKNOWN separate from INCORRECT, and withdraws outdated notes when the office updates its record."
- **Why it matters:** Sets the trust problem, offline guarantee, and core difference from naive row-by-row comparison.

---

### Step 2 — Synthetic Dataset Explanation (`0:30–0:50`)
- **Screen:** `Dashboard`
- **Scholarship / ID:** Scholarship Overview Table (`DEMO-SCH-01` to `DEMO-SCH-05`)
- **Judge observes:** UI shows `5` scholarships, `40` accepted messages (note: source JSON has `42` raw rows — `2` conflicting `S5-DUP` rows quarantined), `Incorrect Fields = 17` and `Unknown Fields (Separate) = 6`, `Invalid / Review Chains = 8`, `Active Correction Notes = 9`, `Unknown Clarifications = 2`, `Withdrawn Notes = 0`.
- **Say:**
  > "First, a clear disclosure: since no organizer dataset was provided, we created a clearly labelled **synthetic demonstration dataset** with **5 fictional scholarships** and **42 raw message rows** — 40 accepted cleanly and 1 conflicting duplicate ID quarantined. It covers every edge case: normal inheritance, restorations, explicit deletions, a valid zero-fee scholarship, a missing parent, a circular chain, a cross-scholarship link, and a live office update."
- **Why it matters:** Establishes honesty/compliance upfront and frames the numbers on screen.
- **Expected result:** Judges immediately notice `Incorrect Fields (17)` and `Unknown Fields (6)` occupy **separate KPI cards**.

---

### Step 3 — Dataset Import (`0:50–1:10`)
- **Screen:** `Data Import`
- **Scholarship / ID:** File `demo_data/synthetic_scholarships.json`
- **Judge observes:** Combined JSON upload zone, auto-analyze checkbox, **Import Dataset** and **Run Analysis** buttons *(if already imported before judging, briefly show the import screen & explain what happens on upload without duplicating your demo state; if starting from a clean backup DB, upload `demo_data/synthetic_scholarships.json` live)*.
- **Say:**
  > "On **Data Import**, the operator uploads local JSON or CSV files straight to our FastAPI backend on `127.0.0.1` — zero cloud, zero internet. Before saving anything, Module A validates types, IDs, and edit operations. Crucially, our schema never uses the same `NULL` for both omitted and deleted fields: an omitted field creates **zero** edit rows so it inherits from its parent, while an explicit deletion is saved as `operation = DELETE`. Conflicting duplicate IDs are quarantined instead of letting 'first or last row win', so upload order never changes the result."
- **Why it matters:** Explains data integrity, determinism, and offline ingestion.
- **Expected result:** If importing fresh: `Accepted Messages = 40`, `Rejected = 0`, `Quarantined Conflicts = 1`.

---

### Step 4 — Forwarding Tree Demonstration (`1:10–2:00`)
- **Screen:** `Forwarding Tree`
- **Scholarships & Exact IDs:**
  1. **`DEMO-SCH-01`** → click the **fit-view icon** (bottom-left React Flow controls) → click **`S1-M4`**, then **`S1-M6`**
  2. **`DEMO-SCH-03`** → click the **fit-view icon** → click **`S3-M0`**, then **`S3-M4`**
  3. **`DEMO-SCH-04`** → click the **fit-view icon** → point to valid branch (`S4-M0..M2`) and isolated purple nodes (`S4-O1/O2`, `S4-C1..C4`)
- **Judge observes:** Interactive React Flow tree, colored borders (green = Correct, red = Incorrect, amber = Unknown, purple = Review), Node Inspector on the right, and **Isolated Review Cases** panel.
- **Say:**
  > "Let's inspect the **Forwarding Tree** built with React Flow.
  > First, in **`DEMO-SCH-01`** (official fee `5000`, deadline `2026-06-30`), `S1-M2` changes fee to `6000` and `S1-M3` inherits that error. Look at **`S1-M4`** — it restores fee back to `5000`, closing the error for this branch! Then **`S1-M6`** edits fee to `6500`, which opens a **brand-new** originating edit `S1-E6-FEE`.
  > Next, **`DEMO-SCH-03`** proves a boundary trap we handled: the official fee is **`0`** — a free scholarship. `S3-M0` is marked `CORRECT` (never treated as empty or falsy), `S3-M2` wrongly changes it to `500`, and **`S3-M4`** restores it back to `0`.
  > Finally, **`DEMO-SCH-04`** shows our resilience: on the right in purple, a missing-parent chain (`S4-O1`, `S4-O2`) and a 3-node circular chain plus its descendant (`S4-C1` to `S4-C4`) are cleanly isolated as `REQUIRES_REVIEW` using iterative BFS — no infinite loops, and the valid tree `S4-M0..M2` keeps working normally."
- **Why it matters:** Visually proves the hardest algorithmic rules (restoration, zero-fee boundary, cycle/orphan isolation) in under 50 seconds.
- **Expected result:**
  - `S1-M4`: Fee `5000`, `✓ Correct`, Origin `S1-E4-FEE`
  - `S1-M6`: Fee `6500`, `✕ Incorrect`, Origin `S1-E6-FEE`
  - `S3-M0` & `S3-M4`: Fee `0`, `✓ Correct`
  - `DEMO-SCH-04` right panel: `2` Isolated Review Cases (`CIRCULAR_CHAIN` and `MISSING_PARENT`).

---

### Step 5 — Incorrect vs UNKNOWN Analysis (`2:00–2:40`)
- **Screen:** `Dispute Analysis`
- **Scholarship / Tab:** **`DEMO-SCH-02`** (official fee `12000`, deadline `2026-07-10`) → check **Incorrect Disputes (1)** tab, then **Unknown / Missing (2)** tab
- **Judge observes:** Separate tabs; `S2-M1` & `S2-M2` under `UNKNOWN` (fee), `S2-M4..S2-M7` under `UNKNOWN` (deadline), and `S2-M6, S2-M7` under `INCORRECT` (fee = `15000`).
- **Say:**
  > "Now let's switch to **Dispute Analysis** for **`DEMO-SCH-02`**. Here, `S2-M1` explicitly **deleted** the fee, so `S2-M1` and `S2-M2` are marked **`UNKNOWN`** — not incorrect — until `S2-M3` restores the fee to `12000`. Meanwhile, `S2-M4` explicitly **deleted** the deadline. Look at **`S2-M6`** and **`S2-M7`**: they appear in **both** tabs independently — **`fee` is `INCORRECT` (`15000` vs `12000`)** while **`deadline` is `UNKNOWN` (deleted at `S2-M4`)**. Missing information is never confused with wrong information."
- **Why it matters:** Directly proves two critical requirements: independent field tracking and `UNKNOWN` ≠ `INCORRECT`.
- **Expected result:** `Incorrect Disputes (1)` shows `S2-E6-FEE` (`S2-M6, S2-M7`); `Unknown / Missing (2)` shows `S2-E1-FEE` (`S2-M1, S2-M2`) and `S2-E4-DL` (`S2-M4, S2-M5, S2-M6, S2-M7`).

---

### Step 6 — Originating Edit Identification & Quarantined Cases (`2:40–3:10`)
- **Screen:** `Dispute Analysis`
- **Scholarship / Tab:** **`DEMO-SCH-05`** → **Incorrect Disputes (2)** tab, then **Requires Review (3)** tab
- **Judge observes:** `S5-E1-FEE` (`S5-M1, S5-M2`), `S5-E3-DL` (`S5-M3, S5-M4`), and 3 distinct review cases: `CONFLICTING_DUPLICATE_ID` (`S5-DUP`), `CROSS_SCHOLARSHIP_PARENT` (`S5-X1` pointing to `S1-M0`), and `PARENT_QUARANTINED` (`S5-D1` whose parent is `S5-DUP`).
- **Say:**
  > "Every dispute carries its exact **originating edit ID** — so even downstream messages that didn't edit the field point straight back to who changed it. On **`DEMO-SCH-05`**, look at **Requires Review (3)**: **`S5-DUP`** appeared twice with conflicting fees (`1800` vs `2200`), so SCHOLARTRACE quarantined both variants instead of overwriting one. Its child **`S5-D1`** is flagged `PARENT_QUARANTINED`. And **`S5-X1`** tried to inherit from `S1-M0` in a *different* scholarship, so it's isolated as `CROSS_SCHOLARSHIP_PARENT`."
- **Why it matters:** Shows complete defensive engineering for messy real-world forwarding data.
- **Expected result:** Exact 3 review cases visible with clear root cause and affected IDs.

---

### Step 7 — Correction Notes Generation (`3:10–3:40`)
- **Screen:** `Correction Notes`
- **Scholarship:** **`DEMO-SCH-01`** (then mention total `9` vs `2` across dataset)
- **Judge observes:** 3 separate tabs (**Active Corrections**, **Unknown Clarifications**, **Withdrawn Notes**), 1 note card per unique `(scholarship_id, field_name, originating_edit_id)` group, affected message ID chips, **Export JSON** / **Export CSV** buttons.
- **Say:**
  > "On **Correction Notes**, we group affected messages by `(scholarship_id, field_name, originating_edit_id)` and generate the **smallest possible set of notes** — exactly one note per group. Across the whole dataset, instead of sending **17** separate alerts for 17 incorrect fields, SCHOLARTRACE generates just **9** `INCORRECT_CORRECTION` notes — and keeps the **2** `UNKNOWN_CLARIFICATION` notes in a separate tab. On `DEMO-SCH-01`, notice `S1-M2` and `S1-M3` share 1 note, `S1-M4` and `S1-M5` need zero notes because they were restored, and `S1-M6` gets its own separate note. Operators can export notes locally as JSON or CSV with zero external services."
- **Why it matters:** Clearly proves the *minimal correction note* principle.
- **Expected result:** `Active Corrections (3)`, `Unknown Clarifications (0)`, `Withdrawn Notes (0)` on `DEMO-SCH-01`.

---

### Step 8 — Office Record Update & Note Withdrawal (`3:40–4:20`)
- **Screen:** `Office & Audit` → then `Correction Notes` (**Withdrawn Notes** tab)
- **Scholarship:** **`DEMO-SCH-05`**
- **Action:** In **Submit New Official Record Version**, change **New Fee** from `1500` to **`2000`** (leave deadline `2026-10-20`), enter reason `"Official circular revised fee"`, click **Apply Update & Re-evaluate**.
- **Judge observes:** Blue **Recalculation Summary: v1 → v2** banner (`Notes Withdrawn = 1`, `Notes Kept Active = 1`, `New Notes Created = 1`, `Changed Decisions = 5`), changed decisions table, and on **Correction Notes → Withdrawn Notes (1)** the strikethrough note with explicit **Withdrawal Reason**.
- **Say:**
  > "Here is the real-world magic of office updates. In **`DEMO-SCH-05`**, suppose the office issues **version 2**, officially raising the fee from **`1500` to `2000`**, leaving the deadline unchanged. Watch what happens when I click **Apply Update & Re-evaluate**. Version 1 is **never overwritten** — version 2 is appended. The old note for `S5-E1-FEE` (messages `S5-M1, S5-M2`) is immediately marked **`WITHDRAWN`** with an explicit reason because `2000` now matches the official record! Meanwhile, the deadline note `S5-E3-DL` stays **`ACTIVE`** untouched, and `S5-M0, S5-M3, S5-M4` — which still carry `1500` — automatically get flagged as newly incorrect under `S5-E0-FEE`."
- **Why it matters:** This is the biggest "wow" moment of the demo — dynamic, non-destructive trust maintenance.
- **Expected result:** `Withdrawn Notes (1)` shows `DEMO-SCH-05|fee|S5-E1-FEE`; `Active Corrections (2)` shows `DEMO-SCH-05|deadline|S5-E3-DL` and `DEMO-SCH-05|fee|S5-E0-FEE`.

---

### Step 9 — Audit History (`4:20–4:45`)
- **Screen:** `Office & Audit` (stay on **`DEMO-SCH-05`**, scroll down to **Audit History**)
- **Judge observes:** Chronological list showing `OFFICE_UPDATE_APPLIED`, `NOTE_WITHDRAWN`, `NOTE_CREATED`, `ANALYSIS_COMPLETED`, `REVIEW_CASE_OPENED`, and `DATA_IMPORTED`, with timestamps and actor.
- **Say:**
  > "Every import, analysis run, review case, office version update, note creation, and withdrawal is recorded permanently in SQLite's `audit_logs`. If we stop and restart the backend right now, every single decision, withdrawn note, and audit entry persists intact — we verified that directly with a real Uvicorn restart test."
- **Why it matters:** Proves auditability and durable local persistence.

---

### Step 10 — Conclusion & Impact (`4:45–5:00`)
- **Screen:** `Dashboard` (quick glance showing `Withdrawn Notes = 1`, `Incorrect Fields = 18`, `Active Correction Notes = 9`)
- **Say:**
  > "To wrap up: **SCHOLARTRACE** is offline-first, local-only, deterministic, explainable, and verified by **16 passing Pytest tests** and **`MISMATCH_COUNT=0`** on our synthetic benchmark. *Trace the Change. Verify the Truth. Correct Only What Matters.* Thank you — we're ready for your questions!"
- **Why it matters:** Ends crisply on verified metrics and tagline.

---

## Safe Disposable-Copy Launch Tip (Protects `data/scholartrace.db`)
To rehearse or run Step 8 (`DEMO-SCH-05` office update) without touching your original database:
```powershell
Copy-Item "D:\My Data\Desktop\SCHOLERTRACE\data\scholartrace.db" "D:\My Data\Desktop\SCHOLERTRACE\data\demo_disposable.db"
$env:SCHOLARTRACE_DB_PATH="D:\My Data\Desktop\SCHOLERTRACE\data\demo_disposable.db"
cd "D:\My Data\Desktop\SCHOLERTRACE\backend"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

---

## Quick Timing Safety Valve
- **If running 30 seconds behind:** Skip clicking `S3-M4` on `DEMO-SCH-03` (just mention `S3-M0` has valid `fee = 0`) and keep Step 9 to one sentence on **Audit History**.
- **Never skip:** Step 4 (`S1-M4` restoration + `DEMO-SCH-04` cycle isolation), Step 5 (`UNKNOWN` vs `INCORRECT` on `DEMO-SCH-02`), Step 7 (minimal note grouping), and Step 8 (live office update withdrawal on `DEMO-SCH-05`).
