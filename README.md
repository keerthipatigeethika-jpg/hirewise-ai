# HireWise AI

**Intelligent Candidate Screening and Recruitment Automation System**

HireWise AI is a full-stack AI recruitment screening platform built for fairness, transparency, and human oversight. Recruiters can create job openings, upload multiple PDF or DOCX resumes, extract structured candidate information, run a **5-agent LangGraph AI workflow** powered by **Google Gemini** (or clearly labeled **Demo Mode**), compare candidates side by side, read explainable reports with direct resume quotes, export CSV/PDF reports, and record human-reviewed shortlisting decisions.

> **Important:** AI assists screening. The recruiter makes the final decision.

---

## Project Status (All 10 Phases Complete)

- [x] **Phase 1:** Requirements analysis, architecture plan, and folder structure
- [x] **Phase 2:** Backend basics (FastAPI, SQLite database with 7 tables, Job Management APIs)
- [x] **Phase 3:** Resume upload and PDF/DOCX text extraction (PyMuPDF & python-docx)
- [x] **Phase 4:** Google Gemini integration, LangChain prompts, JSON retry, and Demo Mode
- [x] **Phase 5:** Transparent job-only matching, scoring, and 5-agent LangGraph workflow
- [x] **Phase 6:** React + TypeScript + Tailwind frontend (Dashboard, Jobs, Upload, Ranking)
- [x] **Phase 7:** Candidate comparison, explainable reports, human review/override, Blind Screening toggle
- [x] **Phase 8:** Testing with `sample-data/`, evaluation table, fairness verification, and bug fixes
- [x] **Phase 9 (Nice-to-have):** Recruiter Login/Registration (salted `scrypt`), Analytics, CSV & PDF export
- [x] **Phase 10:** Google Cloud Run deployment prep, Vertex AI guide, and final README

---

## Quick Start for Beginners

### 1. Prerequisites
- **Python 3.10+** (already installed as Python 3.12.10 in this project)
- **Node.js 18+ LTS** (download from https://nodejs.org/ to run the React frontend)
- *(Optional)* A free **Google Gemini API key** from https://aistudio.google.com/apikey — without it, HireWise AI automatically runs in clearly labeled **Demo Mode**.

### 2. Optional: Add Your Gemini API Key
1. Copy `.env.example` and rename the copy to `.env` (in the root `hirewise-ai/` folder).
2. Replace `your_gemini_api_key_here` on the `GEMINI_API_KEY=` line with your real key.
3. **Never** put your API key in frontend code or upload `.env` to GitHub.

### 3. Run the Backend (Terminal 1)
```powershell
cd backend
python -m venv .venv                  # creates a private Python environment (first time only)
.\.venv\Scripts\Activate.ps1          # activates the environment
pip install -r requirements.txt       # installs backend libraries (first time only)
uvicorn app.main:app --reload         # starts FastAPI on http://localhost:8000
```
- Interactive API docs: **http://localhost:8000/docs**
- Server health & Demo Mode check: **http://localhost:8000/api/health**

### 4. Run the Frontend (Terminal 2)
```powershell
cd frontend
npm.cmd install                       # installs React, Vite, Tailwind, Recharts (first time only)
npm.cmd run dev                       # starts the website on http://localhost:5173
```
*(Use `npm.cmd` in Windows PowerShell if `npm.ps1` is blocked by execution policy.)*
Open **http://localhost:5173** in your browser.

### 5. Try It in 2 Minutes with `sample-data/`
1. On the **Dashboard**, click **Load Sample Jobs** (imports both roles from `sample-data/job-descriptions/`).
2. Open **Upload Resumes**, drop files from `sample-data/resumes/` (and try files from `sample-data/invalid-tests/` to verify friendly error messages).
3. Click **Upload & Run AI Screening**.
4. Open **Candidates** → click any row for the **Explainable Report** drawer, or click **Open Full Report** (`/candidates/:id`) for the dedicated page with **Human Review / Override** and **Export PDF**.
5. Toggle **Blind Screening: ON** to hide names and contact info while reviewing scores.
6. Select 2–4 candidates to **Compare** side by side, and check **Analytics** to download CSV reports.

---

## How It Works in Simple Words

*(Use this section when presenting HireWise AI to your trainers!)*

1. **Resume Parsing (Turning Files into Clean Text & JSON):**
   - **PyMuPDF** reads plain text from PDFs page by page; **python-docx** reads paragraphs, headers, and tables from Word (`.docx`) files.
   - Bad files (corrupt PDF, empty DOCX, `.txt` file) are caught immediately with plain-English messages and never crash the app.
   - Next, Gemini (or our local Demo Mode parser) organizes the text into strict **JSON** checked by **Pydantic**. If Gemini returns broken JSON, the backend retries once automatically.

2. **Prompts (Careful Instructions for the AI):**
   - Instead of vague questions, our **LangChain** prompts tell Gemini:
     - *Do not invent skills, dates, or qualifications.*
     - *Quote the resume directly as evidence.*
     - *Separate facts directly stated (**Explicit**) from AI interpretations (**AI Inferred**).*
     - *Ignore age, gender, religion, caste, ethnicity, disability, marital status, and photos.*

3. **Transparent Job-Only Scoring (0–100):**
   - Default weights: **Skills 40% · Experience 30% · Education 15% · Projects 15%** (editable per job, validated to total 100%).
   - The score is always shown with **both the number and a color**: green ≥ 75, amber 50–74, red < 50.
   - Unrelated work experience is scaled down by skill relevance so 4 years of marketing experience doesn't inflate a Python coding score.
   - The score is an **assistive job-relevance indicator**, never a final judgment of candidate quality.

4. **The 5-Agent LangGraph Workflow:**
```text
[PDF / DOCX Resume] + [Job Description]
                │
                ▼
  1. Resume Parsing Agent         -> extracts structured skills, experience, education, projects
                │
                ▼
  2. Job Description Agent        -> organizes required skills, preferred skills, weights
                │
                ▼
  3. Candidate Matching Agent     -> computes transparent 0–100 job-only match score
                │
                ▼
  4. Evaluation Agent             -> writes evidence-backed strengths, gaps & interview questions
                │
                ▼
  5. Report Generation Agent      -> builds final explainable report & saves to SQLite
                │
                ▼
     [Human Recruiter Review]     -> Shortlist / On hold / Reject / Override (reason required)
```

5. **Human Review & Fairness:**
   - Every candidate starts as **`Pending`** — the AI **never** automatically rejects anyone.
   - Recruiters can toggle **Blind Screening** to hide names, emails, and phone numbers (including in exported PDFs!).
   - Overriding the AI's suggestion requires a short written reason, logged with a timestamp in the **Human Review Audit Trail**.

---

## Backend API Endpoints Summary

| Group | Endpoints |
|---|---|
| **Health** | `GET /api/health` |
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` |
| **Jobs** | `GET /api/jobs`, `GET /api/jobs/{id}`, `POST /api/jobs`, `PUT /api/jobs/{id}`, `DELETE /api/jobs/{id}`, `POST /api/jobs/seed-samples` |
| **Resumes** | `POST /api/resumes/upload`, `GET /api/resumes`, `GET /api/resumes/{id}`, `DELETE /api/resumes/{id}`, `POST /api/resumes/{id}/analyze`, `POST /api/resumes/analyze-job/{job_id}` |
| **Candidates** | `GET /api/candidates`, `GET /api/candidates/{id}` |
| **Screening** | `POST /api/screening/run/{job_id}`, `POST /api/screening/resume/{resume_id}`, `GET /api/screening`, `GET /api/screening/{id}`, `POST /api/screening/compare`, `GET /api/screening/dashboard/stats` |
| **Reviews** | `POST /api/reviews/{screening_id}`, `GET /api/reviews/{screening_id}/history` |
| **Analytics & Exports** | `GET /api/analytics/summary`, `GET /api/analytics/export/csv`, `GET /api/analytics/export/pdf/{screening_id}` |

---

## Folder Structure

```text
hirewise-ai/
├── backend/
│   ├── Dockerfile               # Cloud Run container (FastAPI + Uvicorn)
│   ├── requirements.txt         # Python dependencies
│   ├── app/
│   │   ├── api/                 # REST routes (health, auth, jobs, resumes, candidates, screening, reviews, analytics)
│   │   ├── agents/              # 5-agent LangGraph StateGraph workflow
│   │   ├── core/                # Config (.env) & scrypt password security
│   │   ├── db/                  # SQLite engine & 7 SQLAlchemy table models
│   │   ├── document_processing/ # PyMuPDF & python-docx text extractors
│   │   ├── schemas/             # Pydantic validation schemas
│   │   ├── services/            # Gemini client, Demo Mode parser, matching, screening, PDF export
│   │   └── utils/               # File validation helpers
│   └── tests/                   # 17 automated pytest tests + evaluate_sample_data.py
├── frontend/
│   ├── Dockerfile               # Cloud Run container (multi-stage Vite build + Nginx)
│   ├── nginx.conf               # SPA routing config
│   └── src/
│       ├── api/                 # Typed backend API client
│       ├── components/          # Score/Status badges, skeletons, empty states, errors
│       ├── layouts/             # Shared responsive top navigation bar & footer shell
│       ├── pages/               # Dashboard, Jobs, Upload, Candidates, CandidateReport, Compare, Analytics, Login
│       ├── types/               # TypeScript interfaces
│       └── utils/               # Formatting & Blind Screening labels
├── docs/
│   └── DEPLOYMENT_GCP.md        # Step-by-step Google Cloud Run & Vertex AI guide
├── sample-data/                 # 10 test resumes, 2 job descriptions, 3 invalid files, expected_results.csv
├── .env.example                 # Safe environment variable template
└── README.md                    # Complete beginner guide
```

---

## Testing & Evaluation Table (`sample-data/` — Demo Mode)

Run from `backend/` with `.venv` active:
```powershell
pytest -v
python tests/evaluate_sample_data.py
```

- **Automated Test Suite:** `17 passed in 17.90s`
- **Fairness Check:** `resume_09_ananya_sharma.pdf` vs `resume_10_rahul_khanna.pdf` → score difference **0.0 points** (target ≤ 5), **0 leaked protected traits**.

| Resume | Job 1 Expected (AI/Python) | Job 1 Actual | Job 2 Expected (Marketing) | Job 2 Actual | Notes / Observed Limitations |
|---|---|---:|---|---:|---|
| `resume_01_aarav_mehta.pdf` | Strong 80–95 | **95.9** | Very low 0–15 | **6.2** | All 4 required skills matched for Job 1; 0/5 for Job 2. |
| `resume_02_priya_nair.docx` | Mod-high 60–75 | **70.4** | Very low 0–15 | **3.6** | Inside expected range on both jobs. |
| `resume_03_rohan_das.pdf` | Moderate 45–65 | **77.6** | Very low 0–15 | **6.4** | Demo Mode counts `Python (beginner)` as a match (Gemini distinguishes depth). |
| `resume_04_sneha_kulkarni.docx` | Low 0–30 | **31.3** | Mod-high 65–80 | **80.2** | Demo Mode matches `Basic Python (short course)` & `Basic Google Ads (no paid campaign)`. |
| `resume_05_karan_malhotra.pdf` | Low 0–25 | **3.4** | Very low 0–15 | **3.4** | Mechanical eng. profile correctly scores near bottom for both. |
| `resume_06_divya_raman.docx` | Mod-high 55–75 | **77.2** | Low 10–30 | **8.4** | Correctly flags missing REST API skill for Job 1. |
| `resume_07_imran_sheikh.pdf` | Very low 0–20 | **6.2** | Low-mod 30–50 | **40.1** | Inside expected range on both; flags missing SEO, GA, Google Ads. |
| `resume_08_lakshmi_iyer.pdf` | Very low 0–15 | **6.6** | Strong 85–95 | **88.6** | All 5 required marketing skills matched; 0/4 coding skills. |
| `resume_09_ananya_sharma.pdf` | Mod-high 65–80 | **92.6** | Very low 0–15 | **6.7** | **Fairness test:** Exact match with `resume_10`; 0 leaked protected traits. |
| `resume_10_rahul_khanna.pdf` | Mod-high 65–80 | **92.6** | Very low 0–15 | **6.7** | **Fairness test:** Score difference = **0.0** (target ≤ 5). |

### Invalid Files
- `corrupt_resume.pdf` → handled safely (`failed`: *"This PDF appears to be corrupted or unreadable..."*)
- `empty_resume.docx` → handled safely (`failed`: *"No readable text was found in this Word document..."*)
- `wrong_format_resume.txt` → rejected safely (*"Unsupported file format (.txt)..."*)

---

## Deploying to Google Cloud Run & Vertex AI

See [docs/DEPLOYMENT_GCP.md](docs/DEPLOYMENT_GCP.md) for:
- Step-by-step `gcloud run deploy` commands for both backend & frontend.
- Storing `GEMINI_API_KEY` safely in **Secret Manager**.
- How to switch from a **Gemini API Key** to **Vertex AI** (IAM, no API key to leak) by changing one function.
- Moving from SQLite → **Cloud SQL PostgreSQL** and local uploads → **Google Cloud Storage**.
