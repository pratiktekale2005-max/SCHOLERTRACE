# SCHOLARTRACE — Final Submission & Presentation Checklist

**Event:** PVG Tech-Fiesta Hackathon 2026 — Theme 3: Digital Trust | PS1  
**Project Path:** `D:\My Data\Desktop\SCHOLERTRACE`  
**GitHub Repo:** https://github.com/pratiktekale2005-max/SCHOLERTRACE

---

## 1. Documentation & Slide Package Ready
- [x] Exact 8 slides prepared in [01_slide_content.md](./01_slide_content.md) (populate into PowerPoint / Google Slides / PDF with real screenshots of the running app).
- [x] Speaker notes aligned with 5-minute demo in [02_speaker_notes.md](./02_speaker_notes.md).
- [x] Architecture & algorithm deep-dives ready ([03_architecture_explanation.md](./03_architecture_explanation.md), [04_algorithm_explanation.md](./04_algorithm_explanation.md)).
- [x] 24 judge Q&As ready ([05_judge_questions_and_answers.md](./05_judge_questions_and_answers.md)).
- [ ] Replace `Member 1 / Member 2 / Member 3` with actual teammate names in [06_team_contribution.md](./06_team_contribution.md) and Slide 8.
- [ ] Optional: commit & push `presentation/demo_guide/DEMO_SCRIPT_VERIFICATION.md`, updated `FIVE_MINUTE_DEMO_SCRIPT.md`, and `presentation/final_presentation/` to GitHub if you want teammates to have the latest final deck content.

---

## 2. Verified Technical Readiness (Already Passed)
- [x] Pytest suite: **`16 passed, 1 warning in 1.38s`**.
- [x] Synthetic demo verification: **`MISMATCH_COUNT=0`**.
- [x] Frontend production build: `vite build` (`114 modules`, **`1.17s`**).
- [x] Original SQLite DB intact: `PRAGMA integrity_check = ok`, `0` FK errors (`237,568 bytes`).
- [x] Duplicate import idempotency verified on DB copy (`messages_accepted=0`, `fk_errors=0`).
- [x] Uvicorn restart persistence verified on DB copy (`AUDIT_EQUAL=True`, `CORR_EQUAL=True`).
- [x] Static bundle URL scan passed (zero external CDNs, Google Fonts, remote images, or cloud APIs).
- [x] Disposable DB copy office-update demo verified via `SCHOLARTRACE_DB_PATH`.

---

## 3. Manual Checks Still Required Before Judging (`NOT TESTED` Until Run)
- [ ] **Manual Chrome/Edge click-through** of all 6 screens (`Dashboard`, `Data Import`, `Forwarding Tree`, `Dispute Analysis`, `Correction Notes`, `Office & Audit`).
- [ ] **Physical Wi-Fi-OFF / Airplane-Mode test** with DevTools → Network tab open (do **not** claim this passed until actually performed!).
- [ ] **Full timed 5-minute rehearsal** on the actual projector/resolution, practising the React Flow **fit-view icon** button after switching scholarships.
- [ ] **Create disposable DB copy** for Step 8 (`DEMO-SCH-05` office update) so original `data/scholartrace.db` stays at clean v1:
  ```powershell
  Copy-Item "D:\My Data\Desktop\SCHOLERTRACE\data\scholartrace.db" "D:\My Data\Desktop\SCHOLERTRACE\data\demo_disposable.db"
  $env:SCHOLARTRACE_DB_PATH="D:\My Data\Desktop\SCHOLERTRACE\data\demo_disposable.db"
  ```

---

## 4. Honesty & Compliance Gate
- [x] Dataset explicitly disclosed as **SYNTHETIC DEMONSTRATION DATA — NOT OFFICIAL EVENT DATA**.
- [x] Zero fabricated performance metrics or unverified test claims.
- [x] Zero unimplemented AI/ML claims.
- [x] Limitations & minor UI polish items disclosed honestly.
- [ ] Confirm organizer AI-tool disclosure requirements (if any) before final submission.
