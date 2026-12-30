# SCHOLARTRACE — Final Presentation Checklist

**Event:** PVG Tech-Fiesta Hackathon 2026  
**Target Duration:** 5 Minutes Live Demo + Judge Q&A  
**Dataset Notice:** Disclose clearly that `demo_data/synthetic_scholarships.json` is **SYNTHETIC DEMO DATA — NOT OFFICIAL EVENT DATA**.

---

## 1. 15 Minutes Before Judging
- [ ] Save a clean v1 backup copy of your DB (optional safety net for multiple judge rounds):
  ```powershell
  Copy-Item "D:\My Data\Desktop\SCHOLERTRACE\data\scholartrace.db" "D:\My Data\Desktop\SCHOLERTRACE\data\scholartrace_v1_backup.db"
  ```
- [ ] Confirm backend responds: `http://127.0.0.1:8000/health` → `{"status":"ok","db":"connected"}`.
- [ ] Confirm frontend loads: `http://127.0.0.1:5173/` → green **Offline Local DB Ready** dot visible.
- [ ] Run **Dashboard** check: `5` scholarships, `40` messages, `17` incorrect, `6` unknown, `8` invalid/review, `9` active corrections, `2` unknown clarifications, `0` withdrawn.
- [ ] Keep **3 tabs ready**:
  1. `http://127.0.0.1:5173/` (SCHOLARTRACE UI)
  2. `http://127.0.0.1:8000/docs` (Swagger API backup)
  3. PowerShell terminal at `D:\My Data\Desktop\SCHOLERTRACE\backend` ready to run `python -m pytest -v` if asked.
- [ ] Test **Airplane Mode / Wi-Fi OFF** once in DevTools → Network tab (optional check marked `NOT TESTED` in `FINAL_DEMO_READINESS_REPORT.md`).
- [ ] Do one full 5-minute walkthrough clicking every screen so you're comfortable with **Fit View** on **Forwarding Tree**.

## 2. 2 Minutes Before Judging
- [ ] Close unrelated browser tabs, chat apps, and desktop notifications.
- [ ] Set browser zoom to **100%–110%** for projector readability.
- [ ] Keep **Dashboard** open on screen as your opening slide.
- [ ] Plug laptop charger in!
- [ ] Confirm who drives the laptop, who speaks, and who answers DB/test/Q&A questions.

## 3. Must-Hit Demo Moments (During the 5 Minutes)
- [ ] Disclose upfront: synthetic demo dataset (not official event data).
- [ ] Show `Incorrect (17)` and `Unknown (6)` kept strictly separate on **Dashboard**.
- [ ] **`DEMO-SCH-01`:** Show restoration at **`S1-M4`** and new incorrect edit at **`S1-M6`**.
- [ ] **`DEMO-SCH-02`:** Show explicit `DELETE` at **`S2-M1`**, restoration at **`S2-M3`**, and **`S2-M6`** appearing independently under both `Incorrect` (fee) and `Unknown` (deadline).
- [ ] **`DEMO-SCH-03`:** Show valid **`fee = 0`** (`S3-M0`) and restoration back to `0` (`S3-M4`).
- [ ] **`DEMO-SCH-04`:** Show missing parent (`S4-O1/O2`) & circular chain (`S4-C1..C4`) isolated beside valid chain (`S4-M0..M2`).
- [ ] **`DEMO-SCH-05`:** Show `S5-DUP`, `S5-D1`, `S5-X1` under **Requires Review (3)**.
- [ ] **Correction Notes:** Emphasize **9** minimal notes for **17** incorrect fields (1 per originating edit group) + **2** separate unknown clarifications.
- [ ] **Office & Audit (`DEMO-SCH-05`):** Update fee **`1500 → 2000`** → show **Withdrawn Notes (1)** (`S5-E1-FEE`) + explicit withdrawal reason + **Audit History**.

## 4. Honest Claims Guardrail (Remember During Q&A)
- ✅ Do cite: **16/16 Pytest tests passed**, **`MISMATCH_COUNT=0`**, **10-way shuffled determinism**, **5,000-node iterative test**, **DB-copy Uvicorn restart persistence**, **zero external runtime URLs in bundle**.
- ❌ Do NOT claim: NLP parsing of raw WhatsApp text, user login/RBAC, or official organizer-provided data.
