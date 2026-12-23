# HireWise AI — Verification Notes

Date: 2026-12-23  
Project path: `C:\Users\geeth\OneDrive\hirewise-ai`  
Mode: Demo Mode (`demo_mode: true`, `gemini_key_configured: false`)

## Run Commands (Windows PowerShell)

### 1. Run backend tests
```powershell
cd C:\Users\geeth\OneDrive\hirewise-ai\backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 2. Start backend (Terminal 1)
```powershell
cd C:\Users\geeth\OneDrive\hirewise-ai\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### 3. Start frontend (Terminal 2)
```powershell
cd C:\Users\geeth\OneDrive\hirewise-ai\frontend
npm.cmd run dev -- --host --port 5173
```

### 4. Quick URL checks
- Backend health: `http://localhost:8000/api/health`
- API docs: `http://localhost:8000/docs`
- Frontend app: `http://localhost:5173`

## Verification Results

### Passed
- **Backend pytest (`-v`)**: `17 passed, 1 warning in 8.18s` (Python 3.12.10, pytest 8.4.2).
  - Non-blocking warning: `LangChainPendingDeprecationWarning` on `allowed_objects` in `langgraph/cache/base/__init__.py`.
- **Backend startup**: Uvicorn started cleanly on `http://127.0.0.1:8000` (`Application startup complete`).
- **Frontend startup**: Vite `v5.4.21` started cleanly on `http://localhost:5173/`.
- **Health endpoint (`http://localhost:8000/api/health`)**: Returned `status: "ok"`, `database: "connected"`, all 7 SQLite tables present, `demo_mode: true`.
- **Frontend URL (`http://localhost:5173`)**: Returned HTTP `200`.
- **Vite API proxy (`http://localhost:5173/api/health`)**: Proxied cleanly to FastAPI and returned `status: "ok"`.
- **Load sample jobs (`POST /api/jobs/seed-samples` via Vite proxy)**: Succeeded idempotently (`created: 0`, `skipped_existing: 2` — `Junior AI / Python Developer` #1 and `Digital Marketing Executive` #2 already existed in `hirewise.db`).
- **Upload sample resumes (`POST /api/resumes/upload` via Vite proxy)**: Uploaded 3 files from `sample-data/resumes` to job `#1` (`3 succeeded, 0 failed`):
  - `resume_01_aarav_mehta.pdf` -> `resume_id: 13` (`extracted`, 234 words)
  - `resume_02_priya_nair.docx` -> `resume_id: 14` (`extracted`, 150 words)
  - `resume_03_rohan_das.pdf` -> `resume_id: 15` (`extracted`, 162 words)
- **Screening results (`POST /api/screening/run/1` and `GET /api/screening?job_id=1` via Vite proxy)**: `3 succeeded, 0 failed`, all persisted in SQLite (`Pending` human review):
  - Aarav Mehta (`screening_id: 11`): `95.9`
  - Rohan Das (`screening_id: 13`): `77.6`
  - Priya Nair (`screening_id: 12`): `70.4`

### Not Verified / Blocked
- **Live browser UI click-through at `http://localhost:5173`**: Could not connect to Chrome (`ENOENT: no such file or directory, open 'C:\Users\geeth\AppData\Local\Google\Chrome\User Data\DevToolsActivePort'`). Sample jobs, upload, and screening were verified against the live frontend Vite proxy (`/api/...`) instead of clicking through the React UI. Open `http://localhost:5173` in your browser to visually inspect pages.

## Minor Observations (No Code Changes Made)
- Both dev server background processes were stopped by the environment restart at the end of the check, so run Terminal 1 and Terminal 2 above to use the app again.
- In Demo Mode regex parsing, phone numbers such as `+91 90000 10001` were extracted as `+91 90000 1000` (missing the last digit). Everything still ran without errors.
- No files were deleted, no packages were installed, and no application code was modified.
