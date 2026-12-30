# SCHOLARTRACE — Judge Q&A Preparation (24 Likely Questions)

**Honesty Rule:** Every answer below reflects verified project behavior — zero invented features or unverified claims.

---

### A. Problem Understanding

**Q1. What real-world problem does SCHOLARTRACE solve?**  
Scholarship announcements spread through forwarded messages. Over multiple hops, a fee or deadline gets changed, omitted (so recipients rely on the previous forward), or explicitly deleted (leaving it unknown). Meanwhile, the scholarship office can update its official notice. SCHOLARTRACE finds *which* forwarded chains still need a correction, traces each issue to its exact originating edit, keeps unknown details separate from wrong details, and withdraws outdated notes after an office update.

**Q2. Why not just compare every message individually against the office record and send one alert per wrong message?**  
Two reasons: (1) sending individual alerts spams students when 10 forwards all inherited one single mistake, and (2) you lose accountability of *who* actually introduced the error. Grouping by `(scholarship_id, field_name, originating_edit_id)` generates the smallest set of notes while preserving exact origin attribution.

---

### B. Algorithm & Core Semantics

**Q3. Walk us through your processing pipeline in order.**  
1. **Module A (Validation):** Validates IDs, types, allowed ops (`SET`/`DELETE`), and detects duplicate IDs (quarantining conflicts).  
2. **Module B (Graph Builder):** Builds parent→child adjacency lists per scholarship, isolates missing parents, self-loops, cycles, cycle descendants, cross-scholarship links, and quarantined subtrees via iterative BFS.  
3. **Module C (Field-State Engine):** Propagates `fee` and `deadline` independently along valid trees in BFS order.  
4. **Module D (Discrepancy Detection):** Compares effective states against the active official office version (`CORRECT`, `INCORRECT`, `UNKNOWN`, `REQUIRES_REVIEW`).  
5. **Module E (Correction Grouping):** Groups affected valid message IDs by `(scholarship_id, field_name, originating_edit_id)` and emits 1 minimal note per group.  
6. **Module F (Office Update):** Appends a new immutable office version, re-evaluates, withdraws obsolete notes with explicit reasons, and writes `audit_logs`.

**Q4. How do you model parent–child message relationships?**  
Each forward carries `parent_message_id` (roots have `null`). Because each message has at most one parent (`in-degree ≤ 1`), valid components are strict rooted trees. We build reverse adjacency (`parent → children`), sort all child lists lexicographically, and traverse iteratively with BFS — so even a 5,000-node deep chain cannot hit Python's recursion limit (verified in `T-23`).

**Q5. How do you handle omitted fields vs explicitly deleted fields?**  
We never overload `NULL` for both. An **omitted field** has **zero rows** in the `field_edits` table, meaning *inherit the parent's full state (value, knowledge status, originating edit, last changing message)*. An **explicit deletion** has a row in `field_edits` with `operation = 'DELETE'` and `new_value = NULL` (enforced by a SQLite `CHECK` constraint), which transitions the field to `UNKNOWN`.

**Q6. What is the difference between `INCORRECT` and `UNKNOWN`?**  
`INCORRECT` means a message states a **known value** that disagrees with the official office record (e.g., fee `15000` instead of `12000`). `UNKNOWN` means the field was **explicitly deleted** (or missing at root) — the message has *missing information*, not *wrong information*. We separate them in the database, API payloads, Dashboard KPI cards, Dispute Analysis tabs, and Correction Notes (`INCORRECT_CORRECTION` vs `UNKNOWN_CLARIFICATION`).

**Q7. What happens when a descendant restores the correct value?**  
It issues a new `SET` edit matching the active office record, giving it a new `originating_edit_id` and evaluating to `CORRECT`. All downstream inheriting messages stay `CORRECT` and are excluded from the ancestor's discrepancy group. If a *later* forward changes the field to a wrong value again — like `S1-M6` in `DEMO-SCH-01` — it starts a **separate** group.

**Q8. What is an `originating_edit_id`, and why do you track it?**  
It is the ID of the exact explicit edit that established a message's current effective value. When a child omits a field, it inherits its parent's `originating_edit_id` unchanged. That lets us trace a wrong fee three hops later back to the exact message and edit that introduced it.

**Q9. What if a forward explicitly sets the *same* value as its parent (a no-op edit)?**  
In `backend/app/engine.py`, we made that configurable with `DEFAULT_NOOP_PRESERVES_ORIGIN = True` — honoring the literal wording *"Trace discrepancies to the last message that **changed** the field."* If organizers define it as "last explicit edit," flipping that single boolean changes the behavior cleanly.

**Q10. How do you detect and handle circular chains and missing parents?**  
Because every message has at most one parent, after isolating missing parents, self-loops, cross-scholarship links, and quarantined parents (plus propagating `ANCESTOR_INVALID` to all their descendants via iterative BFS), any remaining node not reachable from a valid root **must** sit inside a cycle or descend from a cycle. We classify direct loop members as `CIRCULAR_CHAIN` and downstream branches as `DESCENDANT_OF_CYCLE` — all marked `REQUIRES_REVIEW` while valid independent trees still process cleanly.

**Q11. How do you prove your generated correction notes are minimal?**  
Every valid affected message has exactly one effective state and one `originating_edit_id` per field. Grouping by `(scholarship_id, field_name, originating_edit_id)` partitions the incorrect `(message_id, field_name)` occurrences into disjoint equivalence classes. Merging two different origins would destroy attribution; splitting one origin would create duplicate notes. Therefore, one note per group is the exact minimum under the grouping rule.

**Q12. What is your algorithm's time and space complexity?**  
With `V` messages and at most `V` edges (`E ≤ V`) and 2 tracked fields (`fee`, `deadline`), sorting dominates at **`O(V log V)` time** and **`O(V)` space**. Field-state propagation itself is linear `O(V)`.

**Q13. Why won't shuffling the input upload order change your results?**  
We sort office records, message IDs, child lists, BFS queues, group keys, and affected message ID lists lexicographically; every SQLite query uses explicit `ORDER BY`; and conflicting duplicate IDs are quarantined rather than letting "first/last row wins." We verified byte-equivalent results across **10 random permutations** (`T-20`).

---

### C. Dataset, Duplicates & Office Updates

**Q14. Is the data shown today official organizer data?**  
No — we disclose clearly that no organizer dataset was supplied, so `demo_data/synthetic_scholarships.json` is **SYNTHETIC DEMO DATA — NOT OFFICIAL EVENT DATA**, created solely to demonstrate all 15 edge cases (`5` fictional scholarships, `42` raw rows, `40` accepted).

**Q15. How do you handle duplicate message IDs?**  
- **Identical duplicates** (same canonical SHA-256 fingerprint): deduplicated deterministically to one record with a `DUPLICATE_IDENTICAL_MESSAGE` warning.  
- **Conflicting duplicates** (e.g., `S5-DUP` with fee `1800` vs `2200`): neither overwrites the other — all variants are quarantined into `review_cases` (`CONFLICTING_DUPLICATE_ID`), and descendants like `S5-D1` are isolated as `PARENT_QUARANTINED`.

**Q16. What happens when the scholarship office updates its official record?**  
We **never overwrite** the previous version. We mark v1 inactive, append an immutable v2 row, create a new `analysis_runs` snapshot, re-evaluate affected chains, and diff prior `ACTIVE` notes against new groups:
- Groups now matching official values move to **`WITHDRAWN`** with an explicit `withdrawal_reason`.
- Groups still mismatched remain **`ACTIVE`** (no duplicate created, original `note_id` preserved).
- Previously correct messages that now mismatch get fresh **`ACTIVE`** notes (like `S5-M0, S5-M3, S5-M4` in `DEMO-SCH-05`).
- Everything is logged permanently in `audit_logs`.

---

### D. Tech Stack & Offline Architecture

**Q17. Why SQLite instead of MongoDB or PostgreSQL?**  
This is an offline-first single-machine tool with strict relational integrity needs. Standard-library `sqlite3` requires zero external servers, zero cloud accounts, enforces `PRAGMA foreign_keys = ON`, supports `CHECK` constraints and partial unique indexes (`WHERE status = 'ACTIVE'`), runs in WAL mode, and persists cleanly to one local file (`data/scholartrace.db`).

**Q18. Why FastAPI on the backend and React + React Flow on the frontend?**  
FastAPI gives clean REST routing, Pydantic validation, automatic OpenAPI docs (`/docs`), and fast Python graph processing while keeping **100% of business rules on the backend**. React + Vite + Tailwind + `@xyflow/react` delivers a responsive, interactive local tree visualization with zero external runtime dependencies.

**Q19. Does the app truly work completely offline?**  
Yes. Backend binds to `127.0.0.1:8000`, frontend runs locally on `127.0.0.1:5173` (using system fonts — no Google Fonts, no CDNs, no external images, no cloud DBs, no external AI APIs). A static bundle scan of `frontend/dist/` confirmed zero external runtime asset or API URLs. *(Note: during our audit we noted the physical Wi-Fi-OFF browser test as a quick manual pre-demo check.)*

---

### E. Security, Data Integrity & Testing

**Q20. How do you ensure data integrity and prevent partial failures?**  
Every import, analysis run, and office update runs inside an explicit SQLite `BEGIN ... COMMIT` / `ROLLBACK` transaction. Foreign keys are enabled on every connection, `field_edits` enforces `SET` vs `DELETE` via `CHECK`, and a partial unique index prevents duplicate `ACTIVE` notes per `group_key`.

**Q21. How did you test SCHOLARTRACE?**  
- **16 Pytest tests** (`backend/tests/test_scholartrace.py`, all passing in `1.38s`) covering `T-01`–`T-26`, `T-29` (`fee = 0`), CSV import/export, 10-way shuffled determinism, and a 5,000-node tree.  
- **Standalone verification script** matching `demo_data/expected_results.json` with **`MISMATCH_COUNT=0`**.  
- **Safe DB-copy tests** verifying duplicate re-import idempotency and real Uvicorn stop/start restart persistence.  
- **Live HTTP probes** across health, read endpoints, CSV export, and `404` handling.

---

### F. Limitations, Future Scope & Process

**Q22. What are the honest limitations of your current version?**  
1. It processes structured JSON/CSV forwarding records — free-text NLP parsing from raw WhatsApp prose is intentionally out of scope.  
2. No user authentication/RBAC (designed as a single-operator local tool).  
3. Broken/circular chains and conflicting duplicates are quarantined for human review rather than auto-guessed.  
4. Does not auto-broadcast notes to messaging apps; exports local JSON/CSV for authorized staff to publish.

**Q23. What would you add next?**  
Multilingual offline note templates (English, Marathi, Hindi), cryptographic hash-chained audit exports for tamper-evident archival, an interactive human-triage UI to resolve `review_cases`, and offline printable PDF circulars.

**Q24. How did you use AI assistance and follow hackathon development practices?**  
We started by producing complete architecture, algorithm pseudocode, database design, API contract, testing, and compliance documentation (`documentation/01`–`15`). We used AI assistance as a coding and verification partner under human architectural review, explicitly keeping all core logic deterministic, rule-based (no runtime AI/LLM calls), and verified by independent Pytest tests and an independently computed `expected_results.json`.
