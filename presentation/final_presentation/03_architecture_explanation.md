# SCHOLARTRACE — Architecture Explanation (Judge Reference)

**Pattern:** Modular Monolith (Offline-First, Local-Only, Single-Machine Deployment)  
**Authoritative Logic Owner:** FastAPI Python Backend — React never computes validity, inheritance, or grouping.

---

## 1. End-to-End Architecture Flow

```mermaid
flowchart TD
    User(["Operator / Judge"])
    UI["React 18 + Vite 6 Frontend\n(Tailwind v4, React Flow, Axios)\nhttp://127.0.0.1:5173"]
    API["FastAPI + Pydantic REST Layer\nhttp://127.0.0.1:8000"]

    subgraph Core["Authoritative Backend Core Engine (Python 3.11)"]
        A["adapter.py\nJSON / CSV Normalization"]
        MA["Module A: Validation &\nDuplicate Quarantine"]
        MB["Module B: Graph Builder &\nIterative Fault Isolation"]
        MC["Module C: Field-State Engine\n(fee & deadline independent)"]
        MD["Module D: Discrepancy Detection\n(vs active office version)"]
        ME["Module E: Minimal Grouping &\nNote Generation"]
        MF["Module F: Office Update &\nNote Withdrawal"]
    end

    Repo["repository.py\nTransactional SQLite CRUD"]
    DB[("Local SQLite 3\ndata/scholartrace.db\nWAL mode • FK ON")]

    User --> UI
    UI <-->|"Local Loopback REST"| API
    API --> A --> MA --> MB --> MC --> MD --> ME
    API --> MF --> MD
    MA & MB & MC & MD & ME & MF <--> Repo <--> DB
```

---

## 2. Why This Architecture Fits the Problem

| Layer | Technology | Why Chosen |
|---|---|---|
| **Frontend** | React 18, Vite `6.4.6`, Tailwind CSS v4, `@xyflow/react`, Axios | Fast local build (`1.17s`), interactive parent–child tree visualization, zero external runtime dependencies, system font stack |
| **Backend** | Python `3.11.9`, FastAPI `0.141.1`, Pydantic `2.13.5`, Uvicorn `0.52.4` | Strict DTO validation, automatic OpenAPI docs (`/docs`), single authoritative engine, clean error responses (`400`, `404`, `409`, `422`) |
| **Persistence** | Standard-library `sqlite3` (no ORM overhead) | Zero external server, ACID transactions, `PRAGMA foreign_keys = ON`, `CHECK` constraints, partial unique indexes, WAL mode, transparent SQL ordering |
| **Deployment** | Localhost loopback (`127.0.0.1`) | Eliminates cloud DBs, authentication services, CDNs, and external AI APIs |

---

## 3. Database Integrity Highlights (`backend/app/db.py`)

Normalized SQLite schema covering all 9 domain entities (`scholarships`, `office_records`, `messages`, `field_edits`, `field_states`, `correction_groups`, `correction_notes`, `review_cases`, `audit_logs`) plus 2 thin normalization helpers (`analysis_runs`, `correction_group_members`):

1. **No `NULL` overloading between omitted and deleted fields:**
   - **Omitted field:** **Zero rows** in `field_edits` → inherits parent's full state.
   - **Explicit `DELETE`:** Row with `operation = 'DELETE'` and `new_value = NULL`.
   - **Explicit `SET`:** Row with `operation = 'SET'` and non-null normalized value.
   - Enforced at the DB level:
     `CHECK ((operation = 'SET' AND new_value IS NOT NULL) OR (operation = 'DELETE' AND new_value IS NULL))`
2. **At most one active office version per scholarship:** Partial unique index on `office_records(scholarship_id) WHERE is_active = 1`. Prior versions are never overwritten or deleted.
3. **Zero duplicate active correction notes:** Partial unique index `idx_active_note_group_key` on `correction_notes(group_key) WHERE status = 'ACTIVE'`.
4. **Why `messages.parent_message_id` has no hard self-FK:** Broken/orphan forwards reference *missing* parents; storing the raw reference allows isolating them as `REQUIRES_REVIEW` instead of rejecting insertion.
5. **Disposable DB support:** `SCHOLARTRACE_DB_PATH` environment variable redirects storage to any safe copy (used in Pytest, audit tests, and safe demo rehearsals).

---

## 4. API Surface (`backend/app/main.py`)

| Method & Path | Purpose | Verified Behavior |
|---|---|---|
| `GET /health` | Local DB readiness check | Returns `{"status":"ok","db":"connected"}` |
| `POST /api/import` | Upload combined JSON or separate JSON/CSV | Transactional validation, quarantine, optional auto-analyze |
| `POST /api/analyze` | Execute Modules B–E deterministically | Idempotent (no duplicate active notes on re-run) |
| `GET /api/scholarships` | Dashboard KPIs & per-scholarship summary | Separates `incorrect_fields` from `unknown_fields` |
| `GET /api/tree/{scholarship_id}` | React Flow nodes, edges, inspector metadata | Includes isolated review cases; `404` on unknown ID |
| `GET /api/disputes/{scholarship_id}` | Grouped `incorrect_disputes`, `unknown_items`, `requires_review` | Strict category separation |
| `GET /api/corrections/{scholarship_id}` | Minimal notes (`ACTIVE` / `WITHDRAWN`) | Includes `withdrawal_reason` & office versions |
| `POST /api/office-update` | Append new office version & reconcile notes | Atomic diff returning withdrawn, kept, created & changed decisions |
| `GET /api/audit/{scholarship_id}` | Version history & chronological `audit_logs` | Preserves all imports, analyses, updates, creations, withdrawals |
| `GET /api/export/{scholarship_id}?format=json\|csv` | Local file export | Zero external services |

---

## 5. Offline-First Local-Only Reality Check

- **Verified by static scan (`frontend/dist/assets/index-*.js`):** Only `127.0.0.1`, `localhost`, `w3.org` (SVG XML namespace), `reactflow.dev` & `reactjs.org` (bundled library doc/error strings). **Zero** external CDNs, Google Fonts, external images, telemetry, or cloud APIs.
- **Honestly flagged `NOT TESTED`:** Physical Wi-Fi-OFF / Airplane-Mode browser execution in DevTools has not yet been run manually on the host machine. Do not claim it passed until executed.
- **Sidebar Indicator Nuance:** `Offline Local DB Ready` turns green when `GET /health` succeeds on `127.0.0.1:8000` (it reflects local API/DB availability, not the OS network adapter).
