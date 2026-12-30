# 10 — Testing Plan: SCHOLARTRACE

**Test Framework:** Pytest (local, offline, isolated temporary SQLite DB per test case).  
**Test Strategy:** Unit tests for Modules A–F, API integration tests via FastAPI `TestClient`, determinism shuffle tests, DB constraint/restart tests, and manual offline UI walkthrough.  
**Compliance Note:** Test specifications only — executable Pytest test files will be written during the Codeathon using event-issued schemas (and synthetic unit fixtures built during the event).

---

## 1. Mandatory Test Matrix (All 23 Required Scenarios)

| Test ID | Scenario | Input Setup (Conceptual) | Expected Result | Pass / Fail Criteria |
|---|---|---|---|---|
| **T-01** | Correct original message | Root `M0` with `fee` and `deadline` matching active office record | Both fields `CORRECT`; `0` correction groups, `0` notes, `0` review cases | Exact status match & zero notes |
| **T-02** | Incorrect fee | Root `M0` (ok) → `M1` sets `fee` wrong; `deadline` omitted | `M1.fee = INCORRECT` (origin `M1:fee`); `M1.deadline = CORRECT` (origin `M0:deadline`); `1` correction note for `fee` | `deadline` unaffected; 1 note only |
| **T-03** | Incorrect deadline | Root `M0` (ok) → `M1` sets `deadline` wrong; `fee` omitted | `M1.deadline = INCORRECT` (origin `M1:deadline`); `M1.fee = CORRECT`; `1` correction note for `deadline` | `fee` unaffected; 1 note only |
| **T-04** | Both fields incorrect | `M1` sets both `fee` and `deadline` wrong | `2` separate correction groups (`fee` and `deadline`); `2` independent notes | Never merged into 1 ambiguous note |
| **T-05** | Omitted fee | `M1` sets wrong `fee` → `M2` omits `fee` and edits `deadline` | `M2.fee` inherits `M1`'s wrong value AND `originating_edit_id = M1:fee`; `M1, M2` in **1** group | Single fee note covers `[M1, M2]` |
| **T-06** | Omitted deadline | `M1` sets wrong `deadline` → `M2` omits `deadline` | `M2.deadline` inherits `M1`'s wrong deadline and origin `M1:deadline` | Single deadline note covers `[M1, M2]` |
| **T-07** | Explicit fee deletion | `M0` (ok) → `M1` sends `DELETE fee` → `M2` omits `fee` | `M1.fee` and `M2.fee` both `UNKNOWN` (origin `M1:fee`); **0** `INCORRECT` notes for `fee`; separate `UNKNOWN` group | Never classified as `INCORRECT` |
| **T-08** | Explicit deadline deletion | `M0` (ok) → `M1` sends `DELETE deadline` → `M2` omits `deadline` | `M1.deadline` and `M2.deadline` both `UNKNOWN` (origin `M1:deadline`); `fee` remains `CORRECT` | Strict separation from `INCORRECT` |
| **T-09** | Correct restoration | `M0` (5000) → `M1` (6000) → `M2` (inherits 6000) → `M3` (restores 5000) → `M4` (inherits 5000) | `M1, M2 = INCORRECT` (group `M1:fee`); `M3, M4 = CORRECT` (origin `M3:fee`) | Restoration ends issue; `M3, M4` NOT in `M1`'s note |
| **T-10** | Repeated incorrect edit | `M0` (5000) → `M1` (6000) → `M2` (restores 5000) → `M3` (6500) | `2` separate `fee` groups: `M1:fee` (`[M1]`) and `M3:fee` (`[M3]`) | Distinct origins produce 2 distinct notes |
| **T-11** | Multiple branches | `M0` → branch A (`M1` wrong 6000 → `M2`), branch B (`M3` wrong 7000 → `M4`), branch C (ok `M5`) | Branch A in 1 group `[M1, M2]`; Branch B in 1 group `[M3, M4]`; Branch C `CORRECT` | Exactly 2 notes; zero cross-branch bleed |
| **T-12** | Missing parent | `M9` cites absent parent `M999`; `M10` cites `M9`; valid tree `M0→M1` also present | `M9, M10` isolated as `REQUIRES_REVIEW` (`MISSING_PARENT` / `ANCESTOR_INVALID`); `M0, M1` still evaluated normally | Valid tree unaffected; orphan isolated |
| **T-13** | Circular chain | Cycle `C1→C2→C1` + branch child `C3` (parent `C2`) + self-loop `S1→S1` + valid tree `M0→M1` | `C1, C2` = `CIRCULAR_CHAIN`; `C3` = `DESCENDANT_OF_CYCLE`; `S1` = `SELF_LOOP`; all `REQUIRES_REVIEW`; no infinite loop; `M0, M1` valid | Terminates cleanly; valid tree evaluated |
| **T-14** | Duplicate IDs (identical) | Message `M5` appears twice with exact same scholarship, parent, and edits | Deduplicated to 1 canonical `M5` + info warning (per AMB-01) | Message count = 1, no crash, deterministic |
| **T-15** | Conflicting records | Message `M5` appears twice with different fee values (or different parents) | Quarantined into `review_cases` (`CONFLICTING_DUPLICATE_ID`); neither overwrites the other; children marked `PARENT_QUARANTINED` | Identical result regardless of row order |
| **T-16** | Cross-scholarship reference | Message `B1` (`SCH-02`) has parent `A1` (`SCH-01`) | `B1` (and descendants) isolated as `REQUIRES_REVIEW` (`CROSS_SCHOLARSHIP_PARENT`) | Never inherits `SCH-01`'s fee/deadline |
| **T-17** | Office fee update | Initial v1 fee `5000`; `M1, M2` have `6000` (active note #1); update office to v2 fee `6000` | v1 preserved; v2 active; Note #1 → `WITHDRAWN` with reason; `M0` (5000) becomes `INCORRECT` with new note; `audit_logs` records all transitions | Zero lost history; exact withdrawal reason |
| **T-18** | Office deadline update | Update official `deadline` only (fee unchanged) | Only deadline groups re-evaluated; obsolete deadline notes withdrawn; fee notes untouched & not duplicated | Fee notes preserve IDs & `ACTIVE` status |
| **T-19** | Multiple office updates | Sequential updates v1 → v2 → v3 (including reverting back to v1 value) | All 3 versions retained; withdrawal records from v2 remain immutable; v3 accurately reflects active state per AMB-11 | Complete version chain in `/api/audit` |
| **T-20** | Shuffled upload order | Same valid + invalid dataset uploaded in 10+ random permutations | Identical `field_states`, `review_cases`, `group_key`s, sorted `affected_message_ids`, note order, and counts across every run | Deep equality across all 10 permutations |
| **T-21** | Empty input | Empty messages list / empty file / blank payload | Returns structured `400`/`422` (or clean `0`-record summary per file type); DB stays uncorrupted | Zero `500` crashes |
| **T-22** | Invalid values | Negative/non-numeric fee, malformed date, unknown `operation`, unknown `field_name`, `DELETE` with value | Structured validation error citing row/record ref and error code; invalid rows never corrupt valid tree | Zero unhandled exceptions |
| **T-23** | Large forwarding tree | Synthetic deep chain (e.g., 5,000–10,000 messages) + wide branching | Completes without `RecursionError`; finishes within a few seconds; exact group & note counts | Zero stack overflow; acceptable latency |

---

## 2. Additional Critical Tests

| Test ID | Scenario | Expected Result |
|---|---|---|
| **T-24** | No-op explicit edit (AMB-10) | Verify chosen organizer policy (keep parent origin vs new origin) behaves consistently and deterministically. |
| **T-25** | Re-running `POST /api/analyze` twice | Idempotent — does **not** create duplicate `ACTIVE` correction notes (partial unique index enforced). |
| **T-26** | Process restart persistence | Import → Analyze → Office Update → stop Uvicorn → restart Uvicorn → `GET /api/scholarships`, `/corrections`, `/audit` return identical persisted state. |
| **T-27** | Offline Airplane Mode E2E | Wi-Fi/Ethernet OFF; DevTools Network tab shows zero external domain calls and zero console errors. |
| **T-28** | Frontend authority audit | Inspect UI logic to confirm React never computes correctness/inheritance/grouping locally. |
| **T-29** | `fee = 0` boundary (AMB-08) | Free scholarship (`fee = 0`) is treated as valid known value `0`, not falsy/missing/unknown! |

---

## 3. Pass Criteria & Bug Triage Rules

- **Go-Live Gate (Before Demo):** 100% of `T-01` through `T-22`, plus `T-25`, `T-26`, and `T-27` must pass.
- **Zero Tolerance Bugs:** Any test that (a) mixes `UNKNOWN` with `INCORRECT`, (b) drops a cycle into infinite recursion, (c) changes output when input is shuffled, or (d) loses history on office update is a **P0 blocker** and must be fixed before adding any UI polish.

---

## 4. Consistency Check Against Official Problem Statement

- [x] Every single requested test scenario included (`T-01` to `T-23`) with clear expected results and pass/fail criteria.
- [x] Covers restart durability, idempotency, offline verification, and `fee = 0` falsy trap.
