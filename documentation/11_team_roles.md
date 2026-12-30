# 11 — Three-Member Team Plan: SCHOLARTRACE

**Team Size:** 3 Members  
**Core Principle:** Every member must read and understand the full problem statement, [05_algorithm_pseudocode.md](./05_algorithm_pseudocode.md), and [07_data_dictionary.md](./07_data_dictionary.md) so there are zero integration misunderstandings.

---

## 1. Responsibility Matrix

| Member | Primary Role | Core Deliverables (Written During Codeathon) | Secondary Support |
|---|---|---|---|
| **Member 1** | **Backend & Core Algorithms Lead** | • FastAPI app skeleton & routing (`POST /api/analyze`, `GET /api/tree`, `GET /api/disputes`, `GET /api/corrections`, `POST /api/office-update`)<br>• Module A: Validation rules<br>• Module B: Iterative graph reconstruction & cycle/orphan isolation<br>• Module C: Independent `fee` & `deadline` state engine<br>• Module D: Discrepancy detection<br>• Module E: Minimal correction grouping & note wording<br>• Module F: Office update & note withdrawal diffing<br>• Pydantic request/response DTOs | Pair-debug edge cases with Member 3; verify API contract alignment with Member 2 |
| **Member 2** | **Frontend & Visualization Lead** | • React + Vite + Tailwind offline app shell (royal blue/white/navy theme)<br>• Axios local API client + error/loading/empty states<br>• Screen 1: Dashboard<br>• Screen 2: Data Import & Validation Summary<br>• Screen 3: Interactive Forwarding Tree (`@xyflow/react`) + node inspector + isolated review panel<br>• Screen 4: Dispute Analysis (separate tabs for Incorrect / Unknown / Review)<br>• Screen 5: Correction Notes (Active / Unknown Clarifications / Withdrawn)<br>• Screen 6: Office Updates & Audit Timeline | Rehearse demo flow; verify visual contrast & accessibility (icon+text+color) |
| **Member 3** | **Data Management, Database, Integration & Testing Lead** | • Event-issued dataset inspection & mapping notes<br>• SQLite schema initialization (`PRAGMA foreign_keys = ON`, constraints, indexes)<br>• Repository / persistence layer (all 9 entities + helper tables)<br>• Ingestion Adapter (`POST /api/import` parsing event JSON/CSV without confusing omitted vs `DELETE`)<br>• `GET /api/scholarships` & `GET /api/audit/{scholarship_id}`<br>• Full Pytest suite (`T-01` through `T-26`) + shuffle determinism test<br>• Offline Airplane-Mode test & local report export | Integration coordinator; tracks organizer Q&A answers; runs submission checklist |

---

## 2. Shared Ownership & Rules

- **API Contract Freeze:** All 3 members agree on [08_api_contracts.md](./08_api_contracts.md) right after inspecting the event dataset. Any field change must be announced to all members immediately.
- **No Frontend Business Logic:** Member 2 consumes statuses, explanations, and counts straight from FastAPI responses.
- **Git / Backup Discipline:** Commit clean working milestones after every phase (or keep dated local backups if offline without a remote).
- **Mandatory Code Review on Core Engine:** Member 3 reviews Member 1's `OMITTED` vs `DELETE` and restoration logic against `T-05`–`T-10`.

---

## 3. Dependency Graph & Critical Path

```mermaid
flowchart LR
    Q["All 3: Dataset Inspection\n& Organizer Q&A"] --> Schema["M3: SQLite Schema &\nIngestion Adapter"]
    Q --> Core["M1: Core Engine\n(Modules A-E)"]
    Q --> Shell["M2: UI Shell &\nStatic Screens"]

    Schema --> ImportAPI["M3+M1: POST /api/import\n& Persistence Wiring"]
    Core --> AnalyzeAPI["M1: Analyze, Tree,\nDisputes, Corrections APIs"]
    ImportAPI --> AnalyzeAPI

    AnalyzeAPI --> WireUI["M2: Connect Screens 1-5\nto Real Local FastAPI"]
    Core --> OfficeAPI["M1+M3: Office Update &\nAudit APIs"]
    OfficeAPI --> WireUI2["M2: Connect Screen 6\n(Office & Audit)"]

    WireUI & WireUI2 --> Tests["M3: Full Pytest + Offline\nAirplane-Mode Test"]
    Tests --> Demo["All 3: Rehearsal &\nFinal Submission"]
```

> **Unblocking Tip:** Member 2 does **not** wait for Member 1 to finish algorithms — Member 2 builds the 6 UI layouts immediately using the exact JSON shapes from [08_api_contracts.md](./08_api_contracts.md), then switches Axios straight to `http://127.0.0.1:8000` once Member 1 exposes each endpoint.

---

## 4. Integration Schedule (Relative Checkpoints)

| Checkpoint | Target Milestone | Verification Gate |
|---|---|---|
| **CP-1** | Dataset inspection & organizer Q&A complete | Decision log in `03_organizer_questions.md` filled; exact edit/delete mapping agreed |
| **CP-2** | SQLite schema + `POST /api/import` working | Real event file imports cleanly into SQLite; zero `NULL` overloading |
| **CP-3** | Core Engine (`Modules B–E`) + `POST /api/analyze` passing unit tests | `T-01`–`T-16` and `T-20` (shuffled order!) pass in Pytest |
| **CP-4** | Frontend Screens 1–5 connected to live FastAPI | Real event data renders Dashboard, Tree, Disputes, and Notes end-to-end |
| **CP-5** | `POST /api/office-update` + `GET /api/audit` + Screen 6 wired | `T-17`–`T-19` pass; withdrawn note + reason visible in UI |
| **CP-6** | Restart durability & Airplane-Mode E2E test | Zero network calls; full restart retains all decisions & audit logs |
| **CP-7** | Final freeze, rehearsal & submission check | Demo runs smoothly in 4–5 minutes; checklist verified |

---

## 5. Team Communication Plan

- **Short 3-minute syncs** at each checkpoint (`CP-1` through `CP-7`): *What works? What's blocked? Did any contract field change?*
- **Immediate escalation rule:** If any member hits an ambiguity in the event dataset, pause assumptions and ask the organizers (or agree together and document it).
- **Bug board (whiteboard/markdown note):** Tag every bug `P0` (correctness/crash/offline), `P1` (missing Should-Have), or `P2` (cosmetic). Always fix `P0` first.
- **Role during Demo:**
  - **Member 1:** Explains algorithm correctness, minimal grouping proof, and answers technical judge Q&A.
  - **Member 2:** Drives the live UI demo smoothly while narrating what appears on screen.
  - **Member 3:** Introduces the problem/compliance, runs/shows Pytest proof & offline Airplane-Mode verification, and answers DB/audit questions.

---

## 6. Consistency Check Against Official Problem Statement

- [x] Balanced 3-member workload matching requested role split.
- [x] Clear dependencies, checkpoints, communication rules, and individual deliverables.
- [x] Every member shares accountability for understanding the complete problem statement.
