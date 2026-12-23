# Deploying HireWise AI on Google Cloud Run

This guide explains in **plain English** how to put HireWise AI online using **Google Cloud Run**, and how to upgrade from a personal Gemini API key to **Vertex AI**.

> **Note:** Cloud Run only charges when someone visits your app, and has a generous free tier for student/team demos.

---

## 1. Before You Start (One-Time Setup)

1. Create a Google Cloud project at https://console.cloud.google.com/
2. Enable these APIs in your project:
   - **Cloud Run Admin API**
   - **Cloud Build API**
   - **Artifact Registry API**
   - **Secret Manager API** (to store your API key safely)
3. Install the Google Cloud CLI (`gcloud`) and sign in:
   ```powershell
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```

---

## 2. Store Your Secrets Safely (Never in Code!)

Create your Gemini API key and JWT signing secret in **Secret Manager**:

```powershell
# Save your Gemini API key as a secret
echo -n "YOUR_REAL_GEMINI_API_KEY" | gcloud secrets create GEMINI_API_KEY --data-file=-

# Save a random secret key for recruiter login tokens
echo -n "REPLACE_WITH_A_LONG_RANDOM_STRING" | gcloud secrets create JWT_SECRET_KEY --data-file=-
```

*(If you don't want to attach a Gemini key yet, set `DEMO_MODE=true` when deploying below.)*

---

## 3. Deploy the Backend (FastAPI)

From the root `hirewise-ai` folder:

```powershell
gcloud run deploy hirewise-api `
  --source ./backend `
  --region asia-south1 `
  --allow-unauthenticated `
  --set-env-vars "DEMO_MODE=false,GEMINI_MODEL=gemini-2.5-flash" `
  --set-secrets "GEMINI_API_KEY=GEMINI_API_KEY:latest,JWT_SECRET_KEY=JWT_SECRET_KEY:latest"
```

When it finishes, Google Cloud prints a URL like:
`https://hirewise-api-xxxxx-el.a.run.app`

Test it by opening `https://hirewise-api-xxxxx-el.a.run.app/api/health`.

---

## 4. Deploy the Frontend (React + Vite + Nginx)

Pass your deployed backend URL (plus `/api`) into the frontend build using `--set-build-env-vars`:

```powershell
gcloud run deploy hirewise-web `
  --source ./frontend `
  --region asia-south1 `
  --allow-unauthenticated `
  --set-build-env-vars "VITE_API_BASE_URL=https://hirewise-api-xxxxx-el.a.run.app/api"
```

Then update `FRONTEND_URL` on the backend so CORS allows your live website to call the API:

```powershell
gcloud run services update hirewise-api `
  --region asia-south1 `
  --update-env-vars "FRONTEND_URL=https://hirewise-web-xxxxx-el.a.run.app"
```

*(Tip: `frontend/Dockerfile` accepts `ARG VITE_API_BASE_URL=/api`. If you use a Cloud Build trigger or `cloudbuild.yaml`, pass `--build-arg VITE_API_BASE_URL=https://.../api`.)*

---

## 5. How to Use Vertex AI Instead of a Gemini API Key

Right now, HireWise AI calls Gemini using a personal `GEMINI_API_KEY` from Google AI Studio. That is the **fastest** way for students and beginners to get started.

For a **company or production team**, Google Cloud recommends **Vertex AI** instead of an API key.

### Why Vertex AI is better in production (in simple words)
| Feature | Gemini API Key (AI Studio) | Vertex AI (Google Cloud) |
|---|---|---|
| **How it logs in** | A secret string (`GEMINI_API_KEY`) | Google Cloud identity (IAM service account) — **no key to leak!** |
| **Data privacy & compliance** | Great for prototypes & demos | Enterprise SLA, audit logging, regional data residency |
| **Billing & quotas** | Separate AI Studio key quotas | Unified Google Cloud billing, higher production quotas |

### How to switch HireWise AI to Vertex AI
1. Enable the **Vertex AI API** in Google Cloud Console.
2. Give your Cloud Run service account the role **Vertex AI User** (`roles/aiplatform.user`).
3. Swap `langchain-google-genai` for `langchain-google-vertexai` in `backend/requirements.txt`.
4. Update `get_gemini_chat_model()` in `backend/app/services/gemini_client.py` to:
   ```python
   from langchain_google_vertexai import ChatVertexAI

   def get_gemini_chat_model():
       settings = get_settings()
       return ChatVertexAI(
           model_name=settings.gemini_model,
           project=os.environ["GOOGLE_CLOUD_PROJECT"],
           location=os.environ.get("GOOGLE_CLOUD_REGION", "asia-south1"),
           temperature=0.0,
       )
   ```
5. Remove `GEMINI_API_KEY` — **all 5 LangGraph agents, prompts, scoring, and UI keep working without any other changes!**

---

## 6. Two Simple Upgrades for Real Production Traffic

Because HireWise AI separates its database and storage cleanly:
- **Database (SQLite → Cloud SQL PostgreSQL):** SQLite lives inside the container, so data resets whenever Cloud Run restarts a container. For permanent data, create a **Cloud SQL PostgreSQL** instance and change `DATABASE_URL` in your env vars from `sqlite:///...` to `postgresql+psycopg://USER:PASSWORD@HOST/DBNAME`. Because we used **SQLAlchemy**, your table models don't need to be rewritten.
- **Resume Files (Local Disk → Google Cloud Storage):** Instead of saving uploaded PDFs/DOCX files to `/app/uploads`, store them in a private **Google Cloud Storage** bucket with signed URLs.
