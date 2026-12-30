# SCHOLARTRACE — Local Offline Application

**PVG Tech-Fiesta Codeathon 2026 | Theme 3: Digital Trust | Problem Statement 1**

> *Trace the Change. Verify the Truth. Correct Only What Matters.*

## Structure
- `backend/` — FastAPI backend, Modules A–F core engine, SQLite persistence (`sqlite3`), Pytest suite.
- `frontend/` — React + Vite + Tailwind CSS + React Flow (`@xyflow/react`) + Axios local UI.
- `documentation/` — All 15 planning & architecture documents.
- `data/scholartrace.db` — Created automatically on backend startup (persists across restarts).

## Run Backend (Offline)
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Run Frontend (Offline)
```powershell
cd frontend
npm run dev
```
Open `http://127.0.0.1:5173`.

## Run Tests
```powershell
cd backend
python -m pytest -v
```

## Official Dataset Adapter Note
The ingestion adapter (`backend/app/adapter.py`) supports JSON (`office_records` + `messages`) and CSV (`office_file` + `messages_file`) while strictly separating **omitted** (inherited) fields from **explicit `DELETE`** (`UNKNOWN`) fields. Once the organizer-issued dataset file is added to the workspace, inspect its exact column/key names and adjust only `backend/app/adapter.py` if any field names differ.

## Configurable Ambiguity Default
- `DEFAULT_NOOP_PRESERVES_ORIGIN = True` in `backend/app/engine.py` (`AMB-10`: keeps the parent's originating edit when a forward restates the same value, matching *"last message that changed the field"*). Flip to `False` if organizers specify otherwise.
