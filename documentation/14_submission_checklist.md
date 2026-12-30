# 14 — Submission Checklist: SCHOLARTRACE

**Event:** PVG Tech-Fiesta Codeathon 2026 — Theme 3 (Digital Trust), Problem Statement 1  
**Purpose:** Final gate check before presenting and submitting.

---

## 1. Compliance & Integrity Verification
- [ ] All application source code was written by the team **during** the Codeathon.
- [ ] Organizer's AI-tool policy was confirmed and followed (with disclosure if required).
- [ ] Event-issued fictional forwarding dataset was used (no fabricated cheat/hard-coded results).
- [ ] Decision log in [03_organizer_questions.md](./03_organizer_questions.md) records every confirmed organizer rule.
- [ ] No API keys, secrets, personal credentials, or external cloud accounts exist in the repository.

---

## 2. Core Functional Verification
- [ ] Original messages establish baseline `fee` and `deadline`.
- [ ] Omitted fields inherit parent's complete state (including `originating_edit_id`).
- [ ] Explicit `DELETE` marks field `UNKNOWN` (distinct from omitted AND distinct from `INCORRECT`).
- [ ] `fee` and `deadline` are evaluated independently.
- [ ] Discrepancies trace to the last changing message / originating edit.
- [ ] Correct restoration stops the ancestor discrepancy for that branch.
- [ ] Later incorrect edit after restoration opens a separate group.
- [ ] Missing parents, self-loops, cycles, descendants of cycles, cross-scholarship references, and conflicting duplicates are isolated as `REQUIRES_REVIEW`.
- [ ] Valid independent scholarships/trees still process cleanly when invalid chains exist.
- [ ] Correction groups use `(scholarship_id, field_name, originating_edit_id)` and generate exactly **1 note per group** (zero duplicates).
- [ ] `UNKNOWN` items are kept strictly separate from `INCORRECT` items everywhere (DB, API, UI).
- [ ] Office record update stores a new immutable version, withdraws obsolete notes with explicit reasons, and retains prior history.
- [ ] All decisions and audit history survive application restart in local SQLite.

---

## 3. Technical & Offline Verification
- [ ] Complete app starts and runs with **Wi-Fi / Ethernet disabled** (Airplane Mode tested).
- [ ] Zero external CDNs, Google Fonts, remote images, or cloud API calls in browser DevTools Network tab.
- [ ] Frontend contains zero independent correctness logic (FastAPI backend is authoritative).
- [ ] `PRAGMA foreign_keys = ON` active in SQLite; partial unique index prevents duplicate active notes.
- [ ] Pytest suite passes (`T-01`–`T-22`, `T-25`, `T-26`), including **shuffled upload order** determinism test.
- [ ] Large tree test finishes cleanly with zero recursion/stack-overflow errors.
- [ ] Zero console errors or raw stack traces shown in UI.

---

## 4. Packaging & Presentation Readiness
- [ ] Repository folder is clean (no stray temp files, cache clutter, or broken prototypes).
- [ ] `README.md` (written during event) explains exact local offline startup commands, prerequisites, dataset format, and test command.
- [ ] Clean sample database backup ready in case a quick reset is needed between judge rounds.
- [ ] Slide deck (8–10 slides) finalized with real screenshots of the working app.
- [ ] 4–5 minute live demo rehearsed at least twice covering all 8 required steps.
- [ ] All 3 team members can explain the problem statement, architecture, and core algorithm.
- [ ] Submission form/link/upload package verified before deadline.

---

## 5. Pre-Demo Quick Sanity Check (5 Minutes Before Judging)
1. Confirm Wi-Fi is OFF (or confirm zero external network requests).
2. Confirm FastAPI (`127.0.0.1:8000`) and React frontend (`127.0.0.1:5173` / static) are both running cleanly.
3. Have the event-issued input file(s) staged on the desktop/folder for quick file picking.
4. Close unrelated tabs and notifications; set browser zoom to 100%–110% for projector readability.
5. Keep a terminal tab ready to run `pytest` on request if judges ask for proof of edge-case coverage.
