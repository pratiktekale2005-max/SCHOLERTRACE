# SCHOLARTRACE — Final 8-Slide Presentation Content

**Event:** PVG Tech-Fiesta Hackathon 2026  
**Theme:** Theme 3 — Digital Trust | Problem Statement 1 (*Which scholarship forwards still need a correction?*)  
**Tagline:** *Trace the Change. Verify the Truth. Correct Only What Matters.*  
**Dataset Notice:** All dataset figures below come from **`demo_data/synthetic_scholarships.json` — SYNTHETIC DEMONSTRATION DATA (not official event data)**.

---

## Slide 1 — Title & Problem Statement
- **Project Title:** **SCHOLARTRACE**
- **Tagline:** *Trace the Change. Verify the Truth. Correct Only What Matters.*
- **Event:** PVG Tech-Fiesta 2026 — Theme 3: Digital Trust
- **Problem Statement 1:** *Which scholarship forwards still need a correction?*
- **Team:** 3 Members *(Backend & Algorithms • Frontend & Visualization • Data, DB, Integration & Testing)*
- **Visual Suggestion:** Clean royal-blue header banner, subtle node-chain graphic, tagline prominently displayed.

---

## Slide 2 — Existing Problem & Motivation
- **Why scholarship forwarding errors matter:**
  - Critical details (**fee** and **deadline**) drift across multi-hop student forwards.
  - Recipients see **omitted fields** (silently relying on the previous message) and **explicitly deleted fields** (missing facts).
  - Scholarship offices revise official fees or deadlines after messages have already circulated.
- **Why naive checks fail:**
  - Alerting on every individual message **spams recipients** when one mistake was simply inherited downstream.
  - Treating a **deleted (`UNKNOWN`)** field as **incorrect (`INCORRECT`)** misleads students about what was actually stated.
  - Broken chains (missing parents, cycles, cross-scholarship links, conflicting duplicates) cause crashes or false conclusions if not isolated.
  - Updating an official record without **withdrawal logic** leaves stale warnings active and erases audit history.

---

## Slide 3 — SCHOLARTRACE Solution
- **One-line pitch:** An **offline-first, local-only, deterministic** modular monolith that finds *which* forwarded chains still need a correction — and generates the **smallest defensible set** of notes.
- **Key Differentiators:**
  1. **Independent Field Tracking:** `fee` and `deadline` evaluated separately (`fee = 0` valid).
  2. **`OMITTED` ≠ `DELETE`:** Omitted fields create **zero** edit rows (inherit parent); explicit deletion uses `operation = DELETE` (`UNKNOWN`).
  3. **`UNKNOWN` ≠ `INCORRECT`:** Separated in database, API, Dashboard KPIs, Dispute tabs, and note categories.
  4. **Exact Attribution & Branch Restoration:** Traces discrepancies to the originating edit; a correct restoration closes that branch.
  5. **Defensive Isolation:** Missing parents, cycles, descendants of cycles, cross-scholarship links, and conflicting duplicate IDs are quarantined as `REQUIRES_REVIEW`.
  6. **Dynamic Office Updates:** Append-only versions withdraw obsolete notes with explicit reasons while preserving full audit history.
- **No runtime AI/LLM:** Pure deterministic rule-based graph logic — exact, repeatable, auditable.

---

## Slide 4 — Core Algorithm & Workflow
- **6-Stage Deterministic Pipeline (`backend/app/engine.py`):**
  1. **Module A — Validation & Canonicalization:** Checks IDs, types, allowed ops (`SET`/`DELETE`); deduplicates identical duplicates; **quarantines conflicting duplicate IDs** (never first/last-row wins).
  2. **Module B — Graph Builder & Isolation (Iterative BFS):** Reconstructs rooted trees per scholarship; isolates `MISSING_PARENT`, `SELF_LOOP`, `CIRCULAR_CHAIN`, `DESCENDANT_OF_CYCLE`, `CROSS_SCHOLARSHIP_PARENT`, `PARENT_QUARANTINED`, and `ANCESTOR_INVALID`.
  3. **Module C — Field-State Engine:** Propagates `effective_value`, `knowledge_status`, `originating_edit_id`, and `last_changing_message_id` independently for `fee` and `deadline` (omitted inherits; `DELETE` → `UNKNOWN`; `SET` updates state).
  4. **Module D — Discrepancy Detection:** Classifies every field as `CORRECT`, `INCORRECT`, `UNKNOWN`, or `REQUIRES_REVIEW` against the active official office record.
  5. **Module E — Minimal Correction Grouping:** Key = `(scholarship_id, field_name, originating_edit_id)` — **1 note per group** (`INCORRECT_CORRECTION` vs `UNKNOWN_CLARIFICATION`).
  6. **Module F — Office Update & Withdrawal:** Appends immutable `v(n+1)`, re-evaluates, transitions resolved active notes to `WITHDRAWN` with explicit reason, keeps unchanged notes active, logs every event in `audit_logs`.
- **Visual Diagram (Slide Mini-Tree using `DEMO-SCH-01`):**
  - `S1-M0` (`5000` ✓) → `S1-M1` (inherit ✓) → `S1-M2` (`6000` ✕, `S1-E2-FEE`) → `S1-M3` (inherit ✕, `S1-E2-FEE`) → `S1-M4` (**restored `5000` ✓**, `S1-E4-FEE`) → `S1-M5` (inherit ✓) → `S1-M6` (`6500` ✕, **new `S1-E6-FEE`**)
- **Complexity:** **`O(V log V)` time**, **`O(V)` space** (dominated by canonical sorting; iterative BFS avoids recursion limits).

---

## Slide 5 — Architecture & Technology Stack
- **Architectural Pattern:** Simple Modular Monolith — **FastAPI owns 100% of correctness logic**; React UI is strictly presentational/interactive.
- **Data Flow:**
  `User` → `React + Vite UI (127.0.0.1:5173)` → `Axios Local REST` → `FastAPI + Pydantic (127.0.0.1:8000)` → `Modules A–F` → `SQLite (data/scholartrace.db, PRAGMA foreign_keys = ON)`
- **Technology Stack:**
  - **Frontend:** React 18, Vite `6.4.6`, Tailwind CSS v4, React Flow (`@xyflow/react`), Axios
  - **Backend:** Python `3.11.9`, FastAPI `0.141.1`, Pydantic `2.13.5`, Uvicorn `0.52.4`
  - **Database:** Local SQLite 3 (WAL mode, `CHECK` constraints separating `SET` vs `DELETE`, partial unique index on `ACTIVE` notes)
  - **Testing:** Pytest `9.1.1` + standalone verification script
- **Offline-First Local-Only Design:**
  - Static bundle scan of `frontend/dist/` confirmed **zero external CDNs, remote fonts, remote images, telemetry, or cloud APIs**.
  - Runs on `127.0.0.1` with local SQLite file and local JSON/CSV import & export.
  - *(Accurate note: physical Wi-Fi-OFF browser test is pending manual check — not claimed as passed.)*

---

## Slide 6 — Demonstration Results & Dataset
- **Explicit Disclosure:** *Synthetic demonstration dataset (`demo_data/synthetic_scholarships.json`) — **NOT official event data**.*
- **Verified Dataset Totals (`MISMATCH_COUNT=0` against `expected_results.json`):**

| Metric | Count | Highlights |
|---|---:|---|
| Fictional scholarships | **5** | `DEMO-SCH-01` to `DEMO-SCH-05` |
| Raw JSON message rows / Accepted | **42 / 40** | `S5-DUP` (2 conflicting rows) quarantined |
| Valid / Invalid-chain messages | **32 / 8** | Valid trees run unaffected beside faults |
| `INCORRECT_CORRECTION` groups | **9** | Compresses **17** incorrect fields into **9** minimal notes |
| `UNKNOWN_CLARIFICATION` groups | **2** | **6** unknown fields kept strictly separate |
| Review cases | **5** | `CIRCULAR_CHAIN`, `MISSING_PARENT`, `CONFLICTING_DUPLICATE_ID`, `CROSS_SCHOLARSHIP_PARENT`, `PARENT_QUARANTINED` |

- **Live Office Update Result (`DEMO-SCH-05`, fee `1500 → 2000`, deadline unchanged):**
  - `Notes Withdrawn = 1` (`DEMO-SCH-05|fee|S5-E1-FEE`, explicit reason saved)
  - `Notes Kept Active = 1` (`DEMO-SCH-05|deadline|S5-E3-DL`)
  - `New Notes Created = 1` (`DEMO-SCH-05|fee|S5-E0-FEE` covering `S5-M0, S5-M3, S5-M4`)
  - `Changed Decisions = 5` (`S5-M0..S5-M4` on `fee`)
  - Post-update Dashboard totals: `Withdrawn Notes = 1`, `Incorrect Fields = 18`, `Active Correction Notes = 9`.
- **Key Edge Cases Verified:** Restoration (`S1-M4`), new edit post-restoration (`S1-M6`), explicit `DELETE` (`S2-M1`, `S2-M4`), simultaneous `INCORRECT` fee + `UNKNOWN` deadline (`S2-M6`, `S2-M7`), valid `fee = 0` (`S3-M0`, `S3-M4`).

---

## Slide 7 — Testing, Reliability & Limitations
- **Verified Automated & Runtime Checks (`FINAL_DEMO_READINESS_REPORT.md`):**
  - **Pytest Suite:** **`16 passed, 1 warning in 1.38s`** (`T-01`–`T-26`, `T-29`, CSV import/export, 10-way shuffled determinism, 5,000-node deep tree with zero recursion errors).
  - **Synthetic Dataset Verification:** **`MISMATCH_COUNT=0`** (`17/17` node checks + exact office update).
  - **Duplicate Re-import Check (DB copy):** HTTP `200`, `messages_accepted=0`, identical totals, `review_cases=5`, `fk_errors=0`.
  - **Restart Persistence (DB copy, real Uvicorn stop → start):** `versions=[2,1]`, `withdrawn_notes=1`, `AUDIT_EQUAL=True`, `CORR_EQUAL=True`.
  - **Original SQLite Integrity:** `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = 0 errors`.
  - **Frontend Build:** `vite build` — `114 modules transformed`, built in **`1.17s`**.
  - **Live API Probes:** `/health`, `/api/scholarships`, `/api/tree`, `/api/disputes`, `/api/corrections`, `/api/audit`, `/api/export?format=csv`, `404` handling.
- **Explicitly Unverified / Manual Checks Remaining:**
  - Physical Wi-Fi-OFF / Airplane-Mode browser test (`NOT TESTED`).
  - Interactive Chrome click-through of all 6 screens (`NOT TESTED` by automation).
- **Honest Limitations:**
  - Structured JSON/CSV input only (no raw WhatsApp free-text NLP).
  - Single-operator local tool (no user authentication / RBAC).
  - Structural anomalies (missing parents, cycles, conflicting duplicates) require human review.
  - Local JSON/CSV export only — no automated external broadcast dispatch.

---

## Slide 8 — Team, Impact & Conclusion
- **3-Member Team Roles (`documentation/11_team_roles.md`):**
  - **Member 1 — Backend & Core Algorithms Lead:** FastAPI routing, Modules A–F, Pydantic DTOs, minimal grouping logic.
  - **Member 2 — Frontend & Visualization Lead:** React + Vite + Tailwind UI (6 screens), React Flow tree & node inspector, Axios integration.
  - **Member 3 — Data, Database, Integration & Testing Lead:** SQLite schema & constraints, JSON/CSV adapter, Pytest suite, audit & verification checks.
- **Practical Impact:** Reduces correction noise (`17` incorrect fields → `9` minimal targeted notes), prevents misleading students about missing vs wrong data, isolates broken/circular chains safely, and preserves a complete auditable history through office updates.
- **Practical Future Scope:** Offline multilingual templates (English/Marathi/Hindi), hash-chained tamper-evident audit exports, human-triage UI for `review_cases`, offline printable PDF circulars.
- **Closing Line:**
  > **SCHOLARTRACE** — *Trace the Change. Verify the Truth. Correct Only What Matters.*  
  > **Thank you — we welcome your questions!**
