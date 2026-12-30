# 13 — Presentation & Demo Plan: SCHOLARTRACE

**Target Slide Count:** 9 Slides (8–10 slide range)  
**Live Demo Duration:** 4–5 minutes  
**Core Story:** *Trace the Change. Verify the Truth. Correct Only What Matters.*

---

## 1. Slide Deck Outline (9 Slides)

| Slide # | Title | Key Points / Visuals | Speaker |
|---|---|---|---|
| **1** | **SCHOLARTRACE** | Title, tagline (*Trace the Change. Verify the Truth. Correct Only What Matters.*), PVG Tech-Fiesta Codeathon 2026, Theme 3 — Digital Trust, PS1, 3 team members. | M3 |
| **2** | **The Problem** | How scholarship forwards drift across hops: omitted fields inherit errors, explicit deletions leave blanks, broken/circular chains mislead, office updates turn old warnings stale, and ungrouped alerts spam everyone. | M3 |
| **3** | **Our Approach & Principles** | Core design pillars: Independent `fee` & `deadline` tracking • `OMITTED` ≠ `DELETE` • `UNKNOWN` ≠ `INCORRECT` • Iterative isolation of broken/circular chains • Minimal grouping `(scholarship_id, field_name, originating_edit_id)` • 100% offline & deterministic. | M1 |
| **4** | **Offline Modular Architecture** | Clean diagram (`React + Vite + React Flow` → `FastAPI` → Modules A–F → `SQLite`). Emphasize backend owns 100% of truth; zero cloud/AI/CDN runtime calls. | M1 |
| **5** | **Core Algorithm: Field-State & Minimal Grouping** | Visual mini-tree showing: root → wrong edit `E1` (inherited downstream) → restoration `E4` (closes branch!) → later wrong edit `E6` (new group) + deleted branch (`UNKNOWN`) + cycle (`REQUIRES_REVIEW`). Highlight why 1 note per group is provably minimal. | M1 |
| **6** | **Database & Auditability** | Simplified ERD emphasizing `field_edits` (`SET` vs `DELETE` — no NULL ambiguity), append-only `office_records` versions, `correction_notes` (`ACTIVE` → `WITHDRAWN`), and `audit_logs`. | M3 |
| **7** | **Live Demo Transition** | Quick checklist slide of the 8 steps judges are about to see live. | M2 |
| **8** | **Verification, Testing & Limitations** | Real Pytest results summary (23+ scenarios incl. shuffled determinism, cycles, missing parents, office updates, restart durability, Airplane Mode). Honest limitations & assumptions made on ambiguous event cases. | M3 |
| **9** | **Future Scope & Conclusion** | Practical next steps (see Section 5) + closing tagline + Thank You / Q&A. | All |

---

## 2. Live Demo Script (4–5 Minutes — Hits All 8 Mandatory Points)

*(Keep Wi-Fi visibly **OFF** during the demo to prove offline capability!)*

| Time | Step | Action on Screen | What to Say |
|---|---|---|---|
| `0:00–0:35` | **1. Import Event Data** | Open **Data Import** screen → select event-issued local file(s) → click **Import Dataset** → show accepted/rejected/duplicate counts & **Run Analysis**. | *"We start offline on `127.0.0.1` with event-issued data. Validation catches malformed records and quarantines conflicting duplicate IDs instead of overwriting them."* |
| `0:35–1:25` | **2. Reconstruct Forwarding Chains** | Open **Forwarding Tree** (React Flow) → zoom/fit → click root, an inheriting child, a restored node, and highlight the isolated broken/circular chain panel. | *"Each parent-child chain is rebuilt iteratively. Broken and circular chains are isolated as `REQUIRES_REVIEW` so valid independent scholarships keep working safely."* |
| `1:25–2:10` | **3. Find Incorrect & Unknown Fields** | Open **Dashboard** (separate KPI cards) → open **Dispute Analysis** tabs: switch from `Incorrect` to `Unknown` to `Requires Review`. | *"Notice `UNKNOWN` (explicit deletion) is never counted as `INCORRECT`. Fee and deadline are tracked completely independently."* |
| `2:10–2:40` | **4. Identify Originating Edits** | Click a downstream inherited message in Tree/Disputes → highlight its `originating_edit_id` and show the restored branch excluded from the ancestor dispute. | *"Even three hops later, SCHOLARTRACE points back to the exact edit that changed the field — and stops at any branch where a forward restores the official value."* |
| `2:40–3:15` | **5. Generate Grouped Correction Notes** | Open **Correction Notes** → show **1 note per unique `(scholarship, field, originating_edit)`** with sorted affected message IDs, and separate `UNKNOWN_CLARIFICATION` tab. | *"Instead of spamming duplicate warnings per message, we emit the smallest necessary set of notes — one per disputed origin."* |
| `3:15–4:00` | **6. Update Office Record & 7. Withdraw Obsolete Notes** | Open **Office Updates & Audit** → enter a new official fee/deadline + reason → click **Apply Update & Re-evaluate** → show recalculation diff → switch to **Correction Notes → Withdrawn** tab. | *"When the office issues v2, we never overwrite v1. Affected messages re-evaluate immediately, obsolete notes move to `WITHDRAWN` with an explicit reason, and newly mismatched values get fresh notes."* |
| `4:00–4:30` | **8. Preserve Audit History** | Scroll **Audit Timeline** & office version history (and optionally show quick local export / mention restart persistence). | *"Every import, decision, version change, note creation, and withdrawal is preserved in local SQLite — surviving restarts with zero internet."* |

---

## 3. Judge Question Bank (Prepared Answers)

| Likely Judge Question | Concise, Accurate Answer |
|---|---|
| **Why is your set of correction notes the *smallest* necessary set?** | Under the official rule, affected messages are grouped by `(scholarship_id, field_name, originating_edit_id)`. Each valid message has exactly one effective state and origin per field, so groups partition affected messages cleanly. Merging different origins loses attribution; splitting one origin creates duplicate notes. One note per group is the exact minimum. |
| **How do you distinguish an omitted field from a deleted field?** | In both our ingestion adapter and SQLite `field_edits` table, an omitted field produces **zero rows** (meaning inherit parent state), whereas an explicit deletion creates a row with `operation = 'DELETE'` and `new_value = NULL` (meaning `UNKNOWN`). We never overload `NULL` for both. |
| **What happens if a message restores a field back to the official value?** | It creates a new `SET` origin matching the office record, so it and its inheriting descendants evaluate to `CORRECT` and are excluded from the ancestor's discrepancy group. If a *later* descendant edits it wrong again, that creates a brand-new group. |
| **What if a dataset has cycles or missing parents?** | Module B detects self-loops, missing parents, cross-scholarship links, cycles, and all downstream descendants of invalid nodes via iterative BFS before state propagation runs. They are isolated as `REQUIRES_REVIEW` while valid independent trees still process cleanly. |
| **Why doesn't upload order change your results?** | We quarantine conflicting duplicate IDs instead of letting "first/last wins", sort all keys and children lists lexicographically, traverse iteratively with sorted BFS queues, and apply explicit `ORDER BY` on every SQLite query. Verified by our shuffled-order Pytest suite. |
| **Does your app work without internet?** | Yes. Local React + Vite static assets (system fonts, no CDNs), local FastAPI on `127.0.0.1`, local SQLite file, zero external APIs/auth/cloud DBs. We tested with Wi-Fi off. |
| **What happens if the office updates a fee and later reverts it?** | All office versions (`v1`, `v2`, `v3`) remain immutable in SQLite. Obsolete notes stay preserved as `WITHDRAWN` with their withdrawal reason, and a new active note reflects the current office version without erasing history. |
| **Why didn't you use an LLM / AI to read the messages?** | This problem requires *exact, deterministic, auditable* trust guarantees — an LLM could hallucinate values or change answers across runs. Our rule-based graph engine is 100% deterministic, explainable, fast, and offline. |
| **What happens if a message explicitly sets the same wrong value as its parent?** | *(Answer based on the confirmed organizer rule recorded in `03_organizer_questions.md`, `AMB-10`!)* |
| **What if the event dataset uses unexpected formatting?** | All format translation is isolated inside a single thin Ingestion Adapter module, so schema changes require updating only one boundary without touching the graph, state, or grouping engines. |

---

## 4. Honest Limitations

1. Evaluates structured forwarding records supplied in confirmed schemas (free-text NLP extraction from arbitrary chat prose is outside PS1 scope).
2. Does not authenticate external users (designed as a single-operator local offline tool — zero cloud auth dependencies).
3. Ambiguous structural anomalies (missing parents, cycles, conflicting duplicate IDs) require human review because effective inherited values cannot be mathematically proven.
4. No automatic WhatsApp/Telegram/SMS broadcast dispatch (correction notes are generated and exported locally for authorized staff to publish).

---

## 5. Practical Future Scope

- Multilingual offline correction note templates (English, Marathi, Hindi) for wider student accessibility.
- Signed cryptographic hash-chain export on audit logs for tamper-evident archival.
- Batch diff comparison across multiple forwarding snapshots over time.
- Optional rule-assisted human triage workflow for resolving `REQUIRES_REVIEW` orphan/cycle cases.
- Offline PDF/print-ready circular generation.

---

## 6. Consistency Check Against Official Problem Statement

- [x] 9 slides (within 8–10 requirement).
- [x] 4–5 minute demo covers all 8 required showcase steps.
- [x] Strong, honest judge Q&A bank, limitations, and future scope included.
