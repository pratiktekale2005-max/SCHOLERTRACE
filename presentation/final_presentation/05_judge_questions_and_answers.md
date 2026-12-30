# SCHOLARTRACE — Difficult Judge Questions & Answers (24 Q&A)

**Integrity Guarantee:** Every technical fact, count, and test claim matches `FINAL_DEMO_READINESS_REPORT.md` and `DEMO_SCRIPT_VERIFICATION.md`. Zero unverified claims.

---

### 1. Problem & Value
**Q1. What exact problem does SCHOLARTRACE solve, and why does it matter?**  
It answers *which scholarship forwards still need a correction* when fees and deadlines drift across forwarded messages and office records change. It prevents alert spam (minimal grouped notes), stops misleading students (separating missing/deleted details from wrong values), and keeps a complete audit trail when official notices change.

**Q2. What happens if someone sends a forward saying the exact same thing as its parent — does it get counted twice?**  
No. First, omitted fields inherit without creating edit rows. Second, for an explicit no-op `SET` matching the parent's current known value, `DEFAULT_NOOP_PRESERVES_ORIGIN = True` preserves the parent's originating edit, literally honoring *"last message that changed the field."* That rule is isolated as a single configurable flag in `engine.py` (`AMB-10`).

---

### 2. Core Algorithm & Minimality
**Q3. Prove why your correction notes are the smallest necessary set.**  
Every valid message has at most one parent and thus exactly one effective state and `originating_edit_id` per field. Grouping by `(scholarship_id, field_name, originating_edit_id)` partitions incorrect `(message_id, field_name)` pairs into disjoint equivalence classes. Merging different origins loses edit attribution; splitting one origin creates redundant notes. So 1 note per group is the exact minimum — turning `17` incorrect fields into `9` notes on our synthetic dataset.

**Q4. Why didn't you merge `UNKNOWN` fields into the same correction notes?**  
`UNKNOWN` means the field was **explicitly deleted** (or absent at root) — missing information, not a false stated value. Mixing them falsifies what the sender wrote. We separate them in DB categories (`INCORRECT_CORRECTION` vs `UNKNOWN_CLARIFICATION`), API payloads, Dashboard KPI cards, Dispute tabs, and Note tabs.

**Q5. How do you guarantee `NULL` isn't confused between omitted and deleted fields?**  
An omitted field produces **zero rows** in `field_edits` (meaning inherit parent state). An explicit deletion creates a row with `operation = 'DELETE'` and `new_value = NULL`. SQLite enforces `CHECK ((operation = 'SET' AND new_value IS NOT NULL) OR (operation = 'DELETE' AND new_value IS NULL))`.

**Q6. What happens if a message restores a field to the official value, and a later forward corrupts it again?**  
Restoration (`S1-M4`, `5000`) creates a new `SET` origin matching the office record, so it and inheriting descendants (`S1-M5`) evaluate `CORRECT` and leave `S1-E2-FEE`. When `S1-M6` later edits fee to `6500`, it creates a **new** originating edit `S1-E6-FEE` and a separate correction note.

**Q7. Why isn't `fee = 0` treated as empty or unknown?**  
Fee parsing uses Python `Decimal` and checks explicitly for `None`/blank strings — never truthiness (`if not fee:`). `DEMO-SCH-03` tests `official_fee = "0"`, and both root `S3-M0` and restoration `S3-M4` evaluate `CORRECT` (`T-29`).

**Q8. Why won't circular chains cause infinite recursion or hang the server?**  
We never use recursive DFS. Module B runs iterative BFS from isolated faults, then iterative BFS from valid roots. Because `in-degree ≤ 1`, any leftover unvisited node **must** sit on or hang off a cycle. We classify `CIRCULAR_CHAIN` vs `DESCENDANT_OF_CYCLE` via a `seen` path map. Even a 5,000-node deep chain completes with zero `RecursionError` (`T-23`).

**Q9. If one scholarship has broken chains, does it block other valid scholarships?**  
No. Broken, circular, cross-scholarship, and quarantined components are isolated per component as `REQUIRES_REVIEW`. Valid independent chains (like `S4-M0..M2` alongside `S4-O1/O2` and `S4-C1..C4` in `DEMO-SCH-04`) still process normally.

**Q10. How do you guarantee identical outputs regardless of upload row order?**  
We sort office records, message IDs, adjacency lists, BFS queues, group keys, and member IDs lexicographically; use explicit `ORDER BY` on all SQLite reads; and quarantine conflicting duplicate IDs instead of letting first/last row win. Verified across **10 random permutations** (`T-20`).

**Q11. What is the algorithmic time and space complexity?**  
`O(V log V)` time and `O(V)` space (`V` = messages, `E ≤ V` edges, 2 fields). Graph traversal and state propagation themselves are linear `O(V)`; canonical sorting gives the `log V` factor.

**Q12. What happens with identical vs conflicting duplicate `message_id`s?**  
We compute a canonical SHA-256 fingerprint of `(message_id, scholarship_id, parent_message_id, sorted edits)`. Identical duplicates are deduplicated with a `DUPLICATE_IDENTICAL_MESSAGE` warning. Conflicting duplicates (like `S5-DUP` with fee `1800` vs `2200`) are **all quarantined** into `review_cases` (`CONFLICTING_DUPLICATE_ID`), and descendants (`S5-D1`) are flagged `PARENT_QUARANTINED`.

---

### 3. Office Updates, Versioning & Persistence
**Q13. What happens if the office updates a fee from `1500` to `2000`, and later reverts back to `1500`?**  
Office records are append-only (`v1 → v2 → v3`) — prior versions and `WITHDRAWN` notes are never erased or overwritten. When `1500 → 2000` runs on `DEMO-SCH-05`, `S5-E1-FEE` moves to `WITHDRAWN` with an explicit reason, `S5-E3-DL` stays `ACTIVE`, and `S5-E0-FEE` becomes a new `ACTIVE` note. On a later revert to `1500`, the partial unique index (`WHERE status = 'ACTIVE'`) allows creating a new active note for `v3` while preserving `v2`'s withdrawal record intact.

**Q14. What prevents duplicate `ACTIVE` notes if someone clicks "Re-analyze All" repeatedly?**  
Both application-level reconciliation in `repository.py` and the SQLite partial unique index `CREATE UNIQUE INDEX idx_active_note_group_key ON correction_notes (group_key) WHERE status = 'ACTIVE'`. Verified both in `T-25` and in the real DB (`analysis_runs: 2`, `correction_notes: 11` unchanged).

**Q15. How do you ensure a crash mid-import or mid-office-update doesn't corrupt the database?**  
Every mutating operation runs inside an explicit SQLite `BEGIN ... COMMIT` transaction with `ROLLBACK` on any exception, `PRAGMA foreign_keys = ON`, and WAL journaling.

---

### 4. Architecture, Offline & Stack Decisions
**Q16. Why modular monolith + SQLite instead of microservices + MongoDB/PostgreSQL?**  
Microservices and cloud DBs add network latency, deployment fragility, and external failure modes with zero benefit for single-machine offline trust analysis. SQLite enforces strict relational constraints (`FK`, `CHECK`, partial unique indexes), persists cleanly in one local file (`data/scholartrace.db`), and needs zero external servers.

**Q17. Why no AI/LLM in the processing engine?**  
Digital trust verification requires **exact, deterministic, auditable** answers. An LLM can hallucinate values or vary outputs across runs. Our rule-based engine explains every classification deterministically using exact values and originating edit IDs.

**Q18. Is your app verified to run with Wi-Fi completely turned off?**  
We want to be strictly accurate: our static scan of `frontend/dist/assets/index-*.js` confirmed **zero external CDNs, Google Fonts, remote images, telemetry, or cloud APIs**, and both servers bind to `127.0.0.1` using local SQLite. However, a **physical Wi-Fi-OFF / Airplane-Mode browser test** is honestly marked **`NOT TESTED`** in `FINAL_DEMO_READINESS_REPORT.md` — we can run it manually before finalizing submission.

**Q19. Why can't the React frontend compute statuses itself?**  
Centralizing all rules in FastAPI guarantees one authoritative source of truth across UI, API exports (`/api/export`), Swagger (`/docs`), and automated Pytest tests — preventing client-side drift or spoofing.

**Q20. How do you safely support repeated live office-update demos without ruining your initial DB?**  
`backend/app/db.py` checks `SCHOLARTRACE_DB_PATH`, so we can copy `data/scholartrace.db` to a disposable file and launch Uvicorn against the copy — leaving the original database untouched.

---

### 5. Testing, Limitations & Future Scope
**Q21. What exact tests have you actually run and passed?**  
- **Pytest:** `16 passed, 1 warning in 1.38s` (`T-01`–`T-26`, `T-29`, CSV import/export, 10-way shuffle, 5,000-node tree).  
- **Dataset verification:** `MISMATCH_COUNT=0` against `expected_results.json`.  
- **Safe DB-copy tests:** Duplicate re-import idempotency and real Uvicorn stop/start restart persistence (`AUDIT_EQUAL=True`, `CORR_EQUAL=True`).  
- **Original DB check:** `PRAGMA integrity_check = ok`, `0` FK errors.  
- **Frontend build:** `vite build` (`114 modules`, `1.17s`).  
- **Live HTTP probes:** `/health`, all read endpoints, CSV export, and `404` handling.

**Q22. Is your dataset official organizer data?**  
No — no organizer dataset was supplied. `demo_data/synthetic_scholarships.json` is clearly labelled **SYNTHETIC DEMO DATA — NOT OFFICIAL EVENT DATA**.

**Q23. What are your honest current limitations?**  
Structured JSON/CSV inputs only (no raw WhatsApp prose NLP), single-operator local tool (no user login/RBAC), broken/circular chains require manual review rather than guessing, and no automatic external messaging broadcast. Also note two minor UI polish items: click the React Flow **fit-view icon** when switching scholarships, and avoid switching scholarships right after an office update if you don't want the previous `Recalculation Summary` banner shown until reload.

**Q24. What happens when an official organizer dataset arrives with different column names?**  
All format parsing lives exclusively inside `backend/app/adapter.py`. Mapping new JSON keys or CSV headers touches only that thin adapter boundary — zero changes required in the graph, field-state, grouping, DB, or UI layers.
