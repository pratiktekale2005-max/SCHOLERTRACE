# 15 — Offline Architecture Plan: SCHOLARTRACE

**Purpose:** Guarantee 100% offline-first operation on competition day — zero internet dependency at runtime after permitted setup.

---

## 1. Offline Operating Guarantee

Once permitted dependencies are installed locally, SCHOLARTRACE operates completely inside a single machine (`localhost` / `127.0.0.1`) with Wi-Fi and Ethernet disconnected.

| Capability | Offline Mechanism | Internet Needed at Runtime? |
|---|---|---|
| Frontend UI delivery | Local Vite dev server **or** built static assets served locally (no CDN) | **No** |
| Styling & typography | Local Tailwind CSS build + OS/system font stack (no Google Fonts CDN) | **No** |
| Icons & images | Local inline SVG / locally bundled icon package only | **No** |
| Tree visualization | Locally installed `@xyflow/react` package bundled into frontend | **No** |
| API communication | Axios calling `http://127.0.0.1:<BACKEND_PORT>/api/...` | **No** |
| Business logic & processing | Local Python FastAPI + Uvicorn server | **No** |
| Data persistence | Local SQLite database file (`./data/scholartrace.db`) | **No** |
| File import | Local browser file picker uploading JSON/CSV directly to local FastAPI | **No** |
| Report export | Local FastAPI/browser download (JSON/CSV) to local filesystem | **No** |
| Testing | Local `pytest` executing against temporary/in-memory or test SQLite DB | **No** |
| Restart durability | SQLite WAL/file flush persists all records across server & OS restarts | **No** |

---

## 2. Prohibited Dependencies (Strict Exclusion List)

Do **not** introduce any of the following:
- MongoDB Atlas, Firebase, Supabase, or any hosted database
- External authentication providers (OAuth, Auth0, Clerk, Firebase Auth)
- External AI / LLM APIs (OpenAI, Gemini, Anthropic, etc.)
- Remote CDNs (cdnjs, unpkg, jsdelivr, Tailwind CDN script tag)
- Remote font services (Google Fonts, Adobe Fonts)
- Remote image URLs or telemetry/analytics scripts
- Microservices, Docker orchestration dependencies, or message brokers

---

## 3. Local Runtime Topology

```mermaid
flowchart LR
    Browser["Local Browser\n(http://127.0.0.1:5173 or static)"]
    Frontend["Local React + Vite Assets\n(Tailwind + React Flow + Axios)"]
    Backend["Local FastAPI + Uvicorn\n(http://127.0.0.1:8000)"]
    Engine["Core Python Modules\n(Validation, Graph, State, Grouping)"]
    DB[("Local SQLite File\nscholartrace.db")]
    Files["Event-Issued Local Files\n(JSON / CSV)"]

    Files -->|"File Picker"| Browser
    Browser <-->|"Local Loopback"| Frontend
    Browser -->|"HTTP REST (127.0.0.1)"| Backend
    Backend <--> Engine
    Engine <-->|"sqlite3 / SQLAlchemy"| DB
```

### CORS & Binding Details (Planning Spec)
- Bind FastAPI to `127.0.0.1` (loopback only — safer and avoids firewall prompts).
- Configure FastAPI CORS allow-list specifically for local frontend origins (e.g., `http://127.0.0.1:5173`, `http://localhost:5173`).
- Use relative/configurable local base URL in Axios so no hard-coded remote host exists.
- Prefer `127.0.0.1` consistently over `localhost` if Windows IPv6 resolution causes slow connects.

---

## 4. Advance Dependency Preparation Checklist

*(Verify what is permitted to be installed prior to the Codeathon — keep **zero** project source code prebuilt.)*

### Backend Environment (Python)
- Python 3.10+ installed locally (verify `python --version`)
- Virtual environment tool (`venv`) available
- Permitted packages available (or offline wheel cache if venue lacks Wi-Fi):
  - `fastapi`
  - `uvicorn`
  - `pydantic`
  - `python-multipart` (needed by FastAPI for local file upload endpoints)
  - `pytest`
  - `httpx` (needed for FastAPI `TestClient` in Pytest)
  - `sqlalchemy` *(optional — plain standard-library `sqlite3` is simpler and has zero extra dependency!)*

### Frontend Environment (Node.js)
- Node.js LTS & `npm` installed locally
- Permitted npm packages installed/cached before disconnecting:
  - `react`, `react-dom`
  - `vite`, `@vitejs/plugin-react`
  - `tailwindcss`, `@tailwindcss/vite` (or `postcss` + `autoprefixer` depending on Tailwind v3/v4)
  - `@xyflow/react`
  - `axios`
- Optional local icon library (e.g., `lucide-react`) or simple inline SVGs — never remote icon URLs.

> **Compliance Reminder:** Installing empty generic runtime tools (Python, Node, standard libraries) is distinct from creating prebuilt application code. Verify with organizers if pre-caching dependencies is allowed.

---

## 5. Local Startup & Shutdown Plan (Conceptual)

### Startup Sequence
1. Confirm no prior stray process is holding port `8000` (backend) or `5173` (frontend).
2. Activate Python virtual environment.
3. Ensure local `./data/` directory exists for SQLite database storage.
4. Start FastAPI backend with Uvicorn bound to `127.0.0.1:8000`.
5. Verify local health endpoint responds (`GET http://127.0.0.1:8000/health` or `GET /api/scholarships`).
6. Start frontend locally (Vite dev server on `127.0.0.1:5173`, **or** for final demo, build static bundle and serve locally).
7. Open browser at local URL and confirm zero failed network requests in DevTools (Network tab).

### Shutdown & Restart Durability Sequence
1. Confirm no import/office-update transaction is in progress.
2. Stop frontend process cleanly (`Ctrl+C`).
3. Stop Uvicorn backend cleanly (`Ctrl+C`) — ensures SQLite commits and closes cleanly.
4. Optionally back up `data/scholartrace.db` by copying the file locally before major demo resets.
5. **Restart Check:** Re-launch backend + frontend, open Dashboard without re-importing, and verify all scholarships, correction notes, withdrawn notes, and audit logs load identically from SQLite.

---

## 6. Offline Verification Test (Demo-Day Rehearsal)

Before presenting to judges:
1. Turn **Airplane Mode ON** (disconnect Wi-Fi & Ethernet).
2. Open browser DevTools → Network tab (disable cache).
3. Perform full workflow: Startup → Import local file → Analyze → View Tree → View Disputes → View Correction Notes → Submit Office Update → Verify Withdrawn Note → Verify Audit History → Export local report.
4. Confirm **zero** external domains contacted and **zero** 4xx/5xx errors.
5. Restart backend process and confirm persisted decisions remain intact.

---

## 7. Consistency Check Against Official Problem Statement

- [x] Zero cloud/external runtime services required.
- [x] Works completely locally with React + Vite + Tailwind + React Flow + Axios, FastAPI + Pydantic + Uvicorn, and SQLite.
- [x] Local persistence across restarts explicitly verified.
- [x] Local file import and export supported.
- [x] Respects pre-event compliance (no code prebuilt).
