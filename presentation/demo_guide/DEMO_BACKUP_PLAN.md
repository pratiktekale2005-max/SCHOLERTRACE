# SCHOLARTRACE — Live Demo Backup Plan

**Goal:** Recover in under 20 seconds from any demo-day hiccup using only verified project functionality.

---

### Scenario 1: Internet Is Unavailable / Venue Wi-Fi Drops
- **Impact:** **Zero impact.** SCHOLARTRACE is 100% offline-first (`127.0.0.1:8000` + `127.0.0.1:5173` + local SQLite + zero CDNs/remote fonts).
- **Action:** Keep presenting normally! Mention it as a live strength to judges.

### Scenario 2: Backend Stops or Crashes
- **Symptom:** Bottom-left sidebar dot turns red (**Local API Unreachable**).
- **Fix (<10s):** Open a PowerShell terminal and run:
  ```powershell
  cd "D:\My Data\Desktop\SCHOLERTRACE\backend"
  python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- **Verify:** Refresh `http://127.0.0.1:8000/health` → `{"status":"ok","db":"connected"}`, then refresh browser tab. All saved SQLite data persists automatically.

### Scenario 3: Frontend Fails to Load (`5173` Unreachable)
- **Fix A (<10s):** Restart Vite dev server:
  ```powershell
  cd "D:\My Data\Desktop\SCHOLERTRACE\frontend"
  npm run dev
  ```
- **Fix B (If Vite dev has trouble):** Serve the already-built production bundle (`frontend/dist/`):
  ```powershell
  cd "D:\My Data\Desktop\SCHOLERTRACE\frontend"
  npm run preview
  ```
  Open `http://127.0.0.1:4173/` (CORS already allows port `4173`!).
- **Fix C (API-only fallback):** Open Swagger UI directly at **`http://127.0.0.1:8000/docs`** and execute `GET /api/scholarships`, `GET /api/disputes/DEMO-SCH-02`, `GET /api/corrections/DEMO-SCH-01`, and `POST /api/office-update` live.

### Scenario 4: Dataset Import Fails or Someone Uploads Twice
- **Duplicate upload:** Completely safe — backend deduplicates cleanly (`messages_accepted = 0`, zero duplicate active notes, `fk_errors = 0`).
- **Wrong file / corrupt JSON:** Structured HTTP `400`/`422` banner displays cleanly; existing DB data is untouched.
- **Need to reset to clean v1 before next judge round:** Stop backend (`Ctrl+C`), copy your pre-demo backup `data/scholartrace_v1_backup.db` back to `data/scholartrace.db` (keep a copy of the original first), restart backend.

### Scenario 5: Projector Resolution Is Poor / Nodes Look Tiny or Off-Center
- **Action 1:** Press **`Ctrl +` / `Ctrl -`** in browser (`110%` works well on 1280×720).
- **Action 2:** On **Forwarding Tree**, click the **Fit View** icon on React Flow's bottom-left Controls bar, or zoom into just the nodes being discussed (`S1-M4`, `S1-M6`, or `S4-C1..C4`).
- **Action 3:** If the graph is cramped on a low-res projector, switch immediately to **Dispute Analysis** and **Correction Notes** — high-contrast tables are razor-sharp at any resolution.

### Scenario 6: Judge Asks for a Specific Edge Case Live
| Judge Asks About... | Fast Verified Proof |
|---|---|
| *Shuffled upload order determinism?* | Show `test_t20_shuffled_upload_order_determinism` in `cd backend; python -m pytest -v` (10 random permutations). |
| *5,000-node deep chain / no stack overflow?* | Point to `test_t23_large_forwarding_tree` passing in Pytest (`1.38s` total suite). |
| *Does `fee = 0` break anything?* | Switch **Forwarding Tree** to **`DEMO-SCH-03`** → click `S3-M0` and `S3-M4`. |
| *What happens if you upload CSV instead of JSON?* | Cite `test_csv_import_and_export` passing in Pytest + show **Export CSV** on **Correction Notes**. |
| *Does it survive a restart?* | Stop & restart Uvicorn live (takes 5 seconds!) and reload `Office & Audit` on `DEMO-SCH-05`. |
| *Show exact API contract / JSON output?* | Open `http://127.0.0.1:8000/docs` or click **Export JSON** on **Correction Notes**. |
| *Show automated proof right now?* | Run `cd "D:\My Data\Desktop\SCHOLERTRACE\backend"; python -m pytest -v` (16/16 passed). |
