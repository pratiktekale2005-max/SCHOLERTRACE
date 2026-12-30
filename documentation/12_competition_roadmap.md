# 12 — Competition-Day Execution Roadmap: SCHOLARTRACE

**Guiding Rule:** *Correctness before visual appearance.* Never trade away validation, field-state accuracy, grouping minimality, or offline reliability for decorative features.

---

## 1. Priority Tiers (Scope Guardrails)

### MUST HAVE (Build & Verify First — Non-Negotiable)
1. Event-issued dataset import & validation (`Module A`, `POST /api/import`).
2. Iterative graph reconstruction & invalid chain isolation (`Module B`).
3. Independent `fee` and `deadline` state tracking honoring inheritance, explicit `SET`, explicit `DELETE`, and restoration (`Module C`).
4. Discrepancy detection keeping `UNKNOWN` strictly separate from `INCORRECT` and `REQUIRES_REVIEW` (`Module D`).
5. Minimal correction grouping `(scholarship_id, field_name, originating_edit_id)` generating 1 note per group (`Module E`).
6. Deterministic output independent of upload order (`Module G`).
7. Local SQLite persistence of decisions across restarts.
8. Working clean UI displaying Dashboard, Import, Disputes, and Correction Notes.
9. Passing core Pytest suite.

### SHOULD HAVE (Build Immediately After Must-Have Passes)
1. Interactive React Flow Forwarding Tree (`Screen 3`) with node inspector & isolated review panel.
2. Versioned Office Record Updates & Note Withdrawal (`Module F`, `POST /api/office-update`).
3. Full Audit History timeline (`GET /api/audit/{scholarship_id}`, `Screen 6`).
4. Restart durability test & Airplane-Mode offline proof.

### NICE TO HAVE (Only If Time Remains & Zero P0/P1 Bugs Exist)
1. Local JSON/CSV report export download button.
2. Advanced filtering/search on tree & dispute tables.
3. Multilingual note templates *(only offline local templates — zero external translation APIs!)*.
4. Local printable/PDF report styling (`window.print()` CSS — zero external services).
5. Advanced summary charts rendered locally.

---

## 2. Phase-by-Phase Execution Plan

*(Percentages adapt automatically whether the Codeathon is 8, 12, or 24 hours!)*

| Phase | Share of Time | Key Activities | Exit Gate |
|---|---|---|---|
| **1. Dataset Inspection & Compliance Check** | ~7% | • Confirm AI-tool policy with organizers.<br>• Inspect event-issued files carefully (keys, types, deletion encoding, duplicate edge cases).<br>• Ask organizer questions from `03_organizer_questions.md`. | Decision log filled; exact adapter mapping agreed by all 3 members. |
| **2. Requirement & Contract Confirmation** | ~5% | • Freeze DB columns, API endpoints/shapes, and canonical enums across all 3 members.<br>• Initialize empty project folders (`backend/`, `frontend/`, `data/`). | Everyone agrees on exact JSON contracts. |
| **3. Core Algorithm Implementation (M1)** | ~20% | • Write Modules A–E cleanly with iterative BFS & canonical sorting.<br>• Pair-check `OMITTED` vs `DELETE` and restoration handling. | Core engine runs cleanly on sample event cases. |
| **4. Database & Import Integration (M3)** | ~15% | • Create SQLite schema with foreign keys & partial unique index.<br>• Build event Ingestion Adapter & repository functions.<br>• Wire `POST /api/import` and persist decisions. | Event dataset imports accurately into local SQLite. |
| **5. Backend API Layer (M1 + M3)** | ~10% | • Expose all 8 REST endpoints cleanly with Pydantic DTOs & structured error handling.<br>• Implement `Module F` (office update & note withdrawal). | Swagger/local curl/Pytest verifies all 8 endpoints. |
| **6. Frontend Implementation (M2)** | *(Parallel w/ 3–5)* | • Build clean royal-blue/white/navy app shell & 6 screens.<br>• Wire Axios to `http://127.0.0.1:8000`.<br>• Build React Flow forwarding tree & node inspector. | All Must-Have & Should-Have screens display live backend data. |
| **7. Integration & Testing (All, led by M3)** | ~18% | • Run full Pytest suite (`T-01`–`T-26`).<br>• Run shuffled-order determinism test.<br>• Test process restart persistence.<br>• Turn Wi-Fi OFF and verify 100% offline run. | All P0 tests pass; zero external network requests. |
| **8. Bug Fixing & Code Freeze** | ~15% | • Fix P0/P1 defects only.<br>• Tighten note wording & empty/error states.<br>• Verify clean startup from scratch.<br>• **Freeze code** before final hour/slot. | Stable repeatable demo backup (`scholartrace.db` snapshot + clean run). |
| **9. Presentation & Submission** | ~10% | • Prepare 8–10 slide deck with screenshots of *real* app output.<br>• Rehearse 4–5 min live demo twice.<br>• Run `14_submission_checklist.md`. | Ready for judges with backup plan. |

---

## 3. Codeathon Safety Rules

- **Backup Working Milestones:** After CP-3, CP-5, and CP-6, save a local Git commit (or copy a clean folder snapshot). Never risk breaking a working demo in the final 30 minutes!
- **Feature Cutoff:** Stop adding new features when ~25% of time remains — switch strictly to testing, bug fixing, offline verification, and rehearsal.
- **No Unapproved Dependencies:** Do not `pip install` or `npm install` random new packages mid-event when venue Wi-Fi may be unreliable.
- **Explainability Spot-Check:** Pick 3 real event messages manually, trace their fee/deadline by hand on paper, and confirm SCHOLARTRACE agrees 100%.

---

## 4. Consistency Check Against Official Problem Statement

- [x] Includes all 9 required phases from dataset inspection through presentation.
- [x] Clear Must-Have / Should-Have / Nice-to-Have prioritization protecting core correctness.
- [x] Explicitly flags organizer AI-policy confirmation before coding begins.
