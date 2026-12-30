# SCHOLARTRACE — Team Contribution Breakdown (3 Members)

**Project:** SCHOLARTRACE — PVG Tech-Fiesta Hackathon 2026  
**Team Structure Reference:** `documentation/11_team_roles.md`

---

## Responsibility Matrix

| Member | Role | Core Ownership | Key Files / Deliverables |
|---|---|---|---|
| **Member 1** | **Backend & Core Algorithms Lead** | • FastAPI routing & error handling<br>• Module A: Validation & duplicate quarantine<br>• Module B: Iterative graph builder & cycle/orphan isolation<br>• Module C: Independent `fee` & `deadline` state engine<br>• Module D: Discrepancy detection (`CORRECT`, `INCORRECT`, `UNKNOWN`, `REQUIRES_REVIEW`)<br>• Module E: Minimal grouping & note text generation<br>• Module F: Office update & note withdrawal diffing<br>• Pydantic DTOs & Swagger docs | `backend/app/engine.py`<br>`backend/app/models.py`<br>`backend/app/main.py`<br>`documentation/04_architecture.md`<br>`documentation/05_algorithm_pseudocode.md`<br>`documentation/08_api_contracts.md` |
| **Member 2** | **Frontend & Visualization Lead** | • React 18 + Vite 6 + Tailwind v4 local app shell<br>• Axios local API client & error/loading states<br>• Screen 1: Dashboard (separate KPI cards for Incorrect vs Unknown)<br>• Screen 2: Data Import & validation summary table<br>• Screen 3: Interactive React Flow Forwarding Tree + Node Inspector + Isolated Review Cases panel<br>• Screen 4: Dispute Analysis (3 separate tabs)<br>• Screen 5: Correction Notes (3 separate tabs + local export links)<br>• Screen 6: Office & Audit (update form, diff banner, changed decisions, audit history) | `frontend/src/App.jsx`<br>`frontend/src/components/TreeScreen.jsx`<br>`frontend/src/components/StatusBadge.jsx`<br>`frontend/src/api.js`<br>`frontend/vite.config.js`<br>`documentation/09_ui_wireframes.md` |
| **Member 3** | **Data Management, Database, Integration & Testing Lead** | • Normalized SQLite schema (`PRAGMA foreign_keys = ON`, `CHECK` separating `SET`/`DELETE`, partial unique indexes, WAL mode)<br>• Transactional repository & audit logging<br>• Flexible JSON/CSV ingestion adapter (`adapter.py`)<br>• Synthetic demo dataset & independently derived `expected_results.json`<br>• Pytest suite (`16 passed`), shuffle determinism, restart persistence, duplicate-import check & readiness audit<br>• Demo script, Q&A & checklist coordination | `backend/app/db.py`<br>`backend/app/repository.py`<br>`backend/app/adapter.py`<br>`backend/tests/test_scholartrace.py`<br>`demo_data/*`<br>`FINAL_DEMO_READINESS_REPORT.md`<br>`presentation/demo_guide/*` |

---

## Shared Team Contributions
- All 3 members align on the problem statement, `OMITTED` ≠ `DELETE`, `UNKNOWN` ≠ `INCORRECT`, and API contracts.
- Cross-review of core restoration/deletion rules and end-to-end live demo rehearsal.
- **Note for Presenters:** Replace `Member 1 / Member 2 / Member 3` with your team members' actual names on Slide 8 before presenting.

---

## Suggested Live Demo Speaking Split
- **Member 1:** Slide 3–4 (approach, algorithm, minimality proof) & technical algorithm Q&A.
- **Member 2:** Live UI walkthrough on Screen 1–6 (Slide 6) & frontend/React Flow Q&A.
- **Member 3:** Slide 1–2 (problem, synthetic dataset disclosure), Slide 7 (testing/limitations), & DB/audit/offline Q&A.
