# SCHOLARTRACE — Speaker Notes (Aligned With 5-Minute Live Demo)

**Format:** 8 slides supporting the verified 5-minute walkthrough in [FIVE_MINUTE_DEMO_SCRIPT.md](file:///d:/My%20Data/Desktop/SCHOLERTRACE/presentation/demo_guide/FIVE_MINUTE_DEMO_SCRIPT.md).  
**Suggested Total Pitch Timing:** ~2 min concise slide framing **OR** weave slides 1–6 directly around the 5-minute live demo (`0:00–5:00`) shown below.

---

## Slide 1 — Title & Problem Statement (`0:00–0:20`, with **Dashboard** open)
- "Good morning judges. We are presenting **SCHOLARTRACE** — *Trace the Change. Verify the Truth. Correct Only What Matters.* — built for Theme 3: Digital Trust, Problem Statement 1: *Which scholarship forwards still need a correction?*"
- Keep eye contact; point briefly at the tagline and the **Offline Local DB Ready** status dot *(note internally: indicator checks local `/health`, not OS Wi-Fi)*.

## Slide 2 — Existing Problem & Motivation (`0:20–0:40`)
- "When scholarship messages get forwarded across student groups, people edit the fee or deadline, leave unchanged fields blank, or delete details completely. Later, the scholarship office may update the official notice."
- "If you blindly alert on every wrong message, you spam students with duplicates. If you treat a *deleted* field as *wrong*, you misinform them. And if a chain is broken or circular, a naive script crashes or guesses."

## Slide 3 — SCHOLARTRACE Solution (`0:40–1:00`)
- "SCHOLARTRACE solves this with a deterministic, rule-based, offline-first, local-only engine — zero runtime AI or cloud APIs."
- "Six core guarantees: `fee` and `deadline` tracked independently; omitted fields inherit via zero edit rows while deletions use explicit `operation = DELETE`; `UNKNOWN` stays strictly separate from `INCORRECT`; restorations close that branch; broken/circular chains isolate safely; and office updates withdraw outdated notes while preserving audit history."

## Slide 4 — Core Algorithm & Workflow (`1:00–1:30`, bridges into **Forwarding Tree**)
- "Data flows through six deterministic modules — Validation (A), Iterative Graph Isolation (B), Field-State Engine (C), Discrepancy Detection (D), Minimal Grouping (E), and Office Update Manager (F)."
- "Point at the mini-tree (`DEMO-SCH-01`): `S1-M2` edits fee to `6000`, `S1-M3` inherits it, **`S1-M4` restores `5000`** (closing the error on that branch), and **`S1-M6` edits to `6500`**, starting a brand-new group `S1-E6-FEE`."
- "Because sorting dominates and traversals are iterative BFS, complexity is `O(V log V)` time and `O(V)` space — no recursion stack overflow."

## Slide 5 — Architecture & Technology Stack (`1:30–1:55`)
- "It's a clean modular monolith: React 18 + Vite + Tailwind + React Flow on `127.0.0.1:5173`, talking via Axios to FastAPI + Pydantic + Uvicorn on `127.0.0.1:8000`, persisted in local SQLite (`data/scholartrace.db`)."
- "Crucially, **FastAPI owns 100% of correctness decisions** — React never computes validity locally."
- "Our bundle scan of `frontend/dist/` confirmed zero external CDNs, remote fonts, images, or cloud APIs." *(Honest caveat if asked: say clearly that physical Wi-Fi-OFF browser verification is still a quick manual check, not yet executed automatically.)*

## Slide 6 — Demonstration Results & Dataset (`1:55–4:20`, LIVE DEMO WINDOW)
- **State Disclosure First:** "Because no organizer dataset was provided, we built a clearly labelled **synthetic demonstration dataset** (`demo_data/synthetic_scholarships.json`) — **not official event data**."
- Walk directly through the live UI using exact verified beats from [FIVE_MINUTE_DEMO_SCRIPT.md](file:///d:/My%20Data/Desktop/SCHOLERTRACE/presentation/demo_guide/FIVE_MINUTE_DEMO_SCRIPT.md):
  1. **Dashboard:** `5` scholarships, `40` accepted messages (from `42` raw JSON rows), `Incorrect = 17` vs `Unknown = 6` separate, `9` active correction notes, `2` unknown clarifications, `8` invalid-chain messages, `0` withdrawn.
  2. **Forwarding Tree:** `DEMO-SCH-01` (`S1-M4`, `S1-M6`) → `DEMO-SCH-03` (`fee = 0` at `S3-M0` & `S3-M4`) → `DEMO-SCH-04` (missing parent `S4-O1/O2` & cycle `S4-C1..C4` isolated beside valid chain `S4-M0..M2`). Click the **fit-view icon** in bottom-left Controls after switching scholarships.
  3. **Dispute Analysis:** `DEMO-SCH-02` (`S2-M1`, `S2-M3`, `S2-M6` wrong fee + unknown deadline independently) → `DEMO-SCH-05` (**Requires Review (3)**: `S5-DUP`, `S5-X1`, `S5-D1`).
  4. **Correction Notes:** `DEMO-SCH-01` (`3` active notes; mention `9` total vs `17` incorrect fields across dataset) + local **Export JSON / Export CSV**.
  5. **Office & Audit (`DEMO-SCH-05`):** Update **New Fee** `1500 → 2000` (deadline `2026-10-20` unchanged) → **Apply Update & Re-evaluate** → show `Withdrawn = 1` (`S5-E1-FEE`), `Kept Active = 1` (`S5-E3-DL`), `New Created = 1` (`S5-E0-FEE`), `Changed Decisions = 5` → inspect **Withdrawn Notes (1)** and **Audit History**.

## Slide 7 — Testing, Reliability & Limitations (`4:20–4:45`)
- "Every claim here is verified by actual test runs: **16 passed Pytest tests in `1.38s`** (including 10-way shuffled determinism and a 5,000-node deep chain), **`MISMATCH_COUNT=0`** on our synthetic dataset, duplicate re-import idempotency, SQLite `integrity_check = ok` with `0` FK errors, and a real Uvicorn stop-and-start persistence test on a database copy."
- "Honest limitations: structured JSON/CSV input only (no raw WhatsApp NLP), single-operator local tool (no auth/RBAC), broken chains require human review, and no automated message broadcasting. Also, physical Wi-Fi-OFF browser testing and full automated browser clicking remain manual checks."

## Slide 8 — Team, Impact & Conclusion (`4:45–5:00`)
- "Our three-member team split backend/algorithms, frontend/visualization, and database/integration/testing cleanly."
- "Impact: `17` incorrect fields compressed into `9` targeted notes, zero confusion between missing and wrong facts, safe isolation of faulty chains, and complete auditability after office updates."
- "Thank you — **SCHOLARTRACE**: *Trace the Change. Verify the Truth. Correct Only What Matters.* We're happy to take your questions!"

---

## Delivery Guardrails
- Always disclose **synthetic demo data** upfront (never imply it is official organizer data).
- Never claim `"100% offline tested with Wi-Fi off"` — say `"offline-first, local-only, zero external CDNs or cloud APIs in the built bundle."`
- Never claim runtime AI/ML features exist.
- If rehearsing Slide 6's live office update, use a disposable copy via `SCHOLARTRACE_DB_PATH` so `data/scholartrace.db` stays at clean v1.
