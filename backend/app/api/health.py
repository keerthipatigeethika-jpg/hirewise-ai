"""Health check endpoint to verify the server, database, and AI mode."""

from fastapi import APIRouter, Depends
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db


router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check backend and database health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Return a simple status report showing whether the API and SQLite DB are working."""
    settings = get_settings()

    # Run a tiny query to confirm the database connection is alive.
    db.execute(text("SELECT 1"))
    tables = sorted(inspect(db.get_bind()).get_table_names())

    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "database": "connected",
        "tables": tables,
        "demo_mode": settings.is_demo_mode,
        "gemini_key_configured": settings.has_real_gemini_key,
        "note": "AI assists screening. The recruiter makes the final decision.",
    }
