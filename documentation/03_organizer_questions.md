# 03 — Organizer Clarification Questions: SCHOLARTRACE

**Purpose:** Resolve all ambiguities before writing application code on competition day. Do **not** invent assumptions about the event-issued dataset.

**Competition Compliance First:**
- **AI-Tool Policy Question (CRITICAL):** *What is the organizer's official policy on AI-assisted code generation during the Codeathon? Is AI allowed only for planning/reference, or also for scaffolding/debugging/code generation, and are disclosures required?*

---

## Ambiguity Register (All 13 Mandatory Investigations)

| ID | Topic | Question for Organizers | Why It Matters | Safe Fallback (If Unspecified) |
|---|---|---|---|---|
| **AMB-01** | **Duplicate message IDs (identical)** | If the exact same `message_id` appears multiple times with identical content, should we silently deduplicate it or log a warning/review case? | Affects message counts and determinism. | Deduplicate deterministically keeping one canonical record and log a `DUPLICATE_IDENTICAL` info warning. |
| **AMB-02** | **Conflicting duplicate records** | If the same `message_id` appears twice with *different* parent, scholarship, or edits, which rule applies: reject the upload, keep first, keep last, or quarantine both? | Keeping first/last breaks upload-order determinism! | Quarantine **all** conflicting records for that `message_id` into `REQUIRES_REVIEW` (never overwrite; preserves determinism). |
| **AMB-03** | **Missing parents** | When a forward references a `parent_message_id` not present in the dataset, should only that message be `REQUIRES_REVIEW`, or also its entire descendant subtree? | Descendants inherit from an unverified ancestor, so their true values cannot be proven. | Isolate **both** the orphan message and all its reachable descendants as `REQUIRES_REVIEW` (document root cause as the missing parent). |
| **AMB-04** | **Circular parent relationships** | Should cycles include both the loop nodes *and* any branching descendants hanging off the loop? What about self-loops (`parent == self`)? | Prevents infinite loops and ensures unprovable descendants aren't falsely marked `CORRECT`/`INCORRECT`. | Isolate self-loops, all cycle members, and all downstream descendants of cycle members as `REQUIRES_REVIEW`. |
| **AMB-05** | **Multiple roots** | Can a single scholarship have more than one valid original (root) message? Must every root specify both `fee` and `deadline`, or can a root omit one? | Affects root validation and initial field states. | Support multiple independent roots per scholarship; if a root omits a field, treat it as `UNKNOWN` (origin = root initialization) and flag a review warning unless event rules say otherwise. |
| **AMB-06** | **Cross-scholarship references** | If message `B` (under `SCH-2`) lists parent `A` (under `SCH-1`), is `B` invalid (`REQUIRES_REVIEW`) or can forwarding cross scholarships? | Cross-scholarship inheritance risks comparing wrong office records. | Treat cross-scholarship parent links as invalid and isolate `B` (and its subtree) as `REQUIRES_REVIEW`. |
| **AMB-07** | **Explicit deletion representation** | How does the event dataset represent (a) an **omitted/inherited** field vs (b) an **explicitly deleted** field? (e.g., absent JSON key vs `null`, empty string `""`, sentinel `"DELETED"`, or explicit `op: "delete"`?) | Conflating omitted with deleted breaks the core algorithm completely. | Keep the ingestion adapter decoupled; map omitted → no edit row, explicit deletion marker → `operation = DELETE`. Confirm exact marker immediately upon inspecting event data. |
| **AMB-08** | **Empty values** | How should empty strings `""`, whitespace-only values, `0`, or `null` be interpreted for `fee` and `deadline`? Specifically, is `fee = 0` a valid free scholarship or invalid? | `fee = 0` is very common for legitimate fee waivers; `""` may mean deleted, omitted, or malformed. | Treat numeric `0` as a valid fee value (unless rules say otherwise). Treat `""` / whitespace strictly per confirmed event spec; otherwise flag for review instead of guessing. |
| **AMB-09** | **Repeated edits to the same field** | Can a single message contain multiple edit entries for the same field (e.g., two `fee` edits inside one message)? If so, is there an edit sequence number/timestamp, or is it invalid? | Determines whether `originating_edit_id` requires intra-message ordering. | If sequenced, apply in deterministic order and verify last wins; if unsequenced conflict inside one message, flag `REQUIRES_REVIEW`. |
| **AMB-10** | **No-op edit (setting same value as parent)** | If parent has fee `6000` (wrong, origin `E1`) and child explicitly sets fee to `6000` again (edit `E2`), does `E2` become the **new originating edit** (splitting the group into `E1` and `E2`) or inherit `E1`? | Directly changes the number of correction groups ("last message that changed the field" vs "last explicit edit"). | Re-read exact wording during event Q&A! Default interpretation: if value *actually changed* vs parent, new origin; if explicit no-op (`new == parent`), confirm whether to preserve `E1` ("changed") or switch to `E2` ("explicitly restated"). Record chosen rule visibly in UI & docs. |
| **AMB-11** | **Office-record version changes** | Can the office record update retroactively affect all existing messages, or do messages have timestamps meaning only messages *after* an update are judged against the new version? Also, can a withdrawn note ever be **re-activated** if the office reverts its value? | Dramatically alters comparison rules and withdrawal behavior. | Default per problem statement ("Show which notes can be withdrawn after an office update"): compare current chains against the **latest active official record version**; keep old versions and withdrawn notes immutable, and document reversion handling clearly (create new active note referencing v3 rather than silently mutating v1 history). |
| **AMB-12** | **Unknown fields & correction-note treatment** | Should `UNKNOWN` (deleted) fields generate a **separate clarification/review note group** (distinct from `INCORRECT` correction notes), or appear only in an "Unknown / Needs Verification" list without counting as correction notes? | Affects exact "smallest set of correction notes" count! | Keep `UNKNOWN` groups strictly separate in DB and UI (`note_category = UNKNOWN_CLARIFICATION` vs `INCORRECT_CORRECTION`), with separate dashboard counts and clearly labeled API outputs so judges can read both totals unambiguously. |
| **AMB-13** | **Historical decision retention** | When an office update runs, should withdrawn notes remain visible with status `WITHDRAWN` and a `withdrawal_reason`, and should prior analysis runs remain inspectable? What if the user edits/imports updated forwarding batches later? | Governs retention policy and audit trail structure. | Never delete prior `office_records`, `correction_notes`, or `audit_logs`. Use soft lifecycle transitions (`ACTIVE` → `WITHDRAWN`) linked to `analysis_run_id` and `office_record_version`. |

---

## Additional Operational Questions (Event-Day Inspection)

1. **Exact Data Format & Encoding:** Are files JSON, CSV, or both? UTF-8? Single combined file or separate office-records and messages files?
2. **Data Types:** Is `fee` an integer/decimal currency value (e.g., INR `5000` vs `5000.00` vs `"₹5,000"`)? Is `deadline` ISO-8601 (`YYYY-MM-DD`), timestamp with timezone, or locale date (`DD/MM/YYYY`)?
3. **Formatting Normalization:** Should `"5000"` and `"5000.00"` (or `"2026-05-01"` and `"01-05-2026"`) be considered equal once normalized?
4. **Canonical Case:** Are `message_id` and `scholarship_id` case-sensitive?
5. **Evaluation Rubric:** Are automated tests run against CLI/API output, or is evaluation via live demo + judge Q&A?
6. **Expected Scale:** Approximate number of scholarships and messages in the event dataset (e.g., 50 vs 50,000)?

---

## Quick Decision Log (Fill In During Event Day)

| Ambiguity ID | Confirmed Organizer Answer | Recorded By | Timestamp |
|---|---|---|---|
| AI Policy | *(Confirm before coding)* | | |
| AMB-01 .. AMB-13 | *(Fill after inspecting event dataset & Q&A)* | | |
