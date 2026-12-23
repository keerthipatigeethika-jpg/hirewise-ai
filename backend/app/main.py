"""Main FastAPI application entry point for HireWise AI."""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import analytics, auth, candidates, health, jobs, resumes, reviews, screening
from app.core.config import get_settings
from app.db.database import init_db


settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Run startup tasks before serving requests."""
    # Ensure upload folder and database tables exist automatically on startup.
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Intelligent Candidate Screening and Recruitment Automation System. "
        "AI assists screening. The recruiter makes the final decision."
    ),
    lifespan=lifespan,
)

# Allow the React frontend to communicate with this backend during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def friendly_validation_error_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Turn Pydantic validation errors into clear, readable messages."""
    messages = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        msg = err.get("msg", "Invalid value").replace("Value error, ", "")
        messages.append(f"{loc}: {msg}" if loc else msg)

    return JSONResponse(
        status_code=422,
        content={
            "detail": "Please check your input and try again.",
            "errors": messages,
        },
    )


@app.exception_handler(Exception)
async def friendly_server_error_handler(
    _request: Request,
    _exc: Exception,
) -> JSONResponse:
    """Return a safe, friendly message instead of exposing raw server tracebacks."""
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Something went wrong on the server. Please try again or check the backend terminal for details."
        },
    )


# Register API routers
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(resumes.router, prefix="/api")
app.include_router(candidates.router, prefix="/api")
app.include_router(screening.router, prefix="/api")
app.include_router(reviews.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")


@app.get("/", tags=["Welcome"])
def root() -> dict[str, str]:
    """Friendly landing message when someone visits http://localhost:8000."""
    return {
        "message": "Welcome to HireWise AI API!",
        "docs": "Open /docs to try all endpoints interactively.",
        "health": "Open /api/health to check server and database status.",
        "note": "AI assists screening. The recruiter makes the final decision.",
    }
