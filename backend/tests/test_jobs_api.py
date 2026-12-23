"""Automated tests for Phase 2: Health check, SQLite DB, and Job Management APIs."""

import sys
from pathlib import Path

# Make `app` importable when running pytest from backend/ or project root.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    """Create a fresh in-memory SQLite database for every test."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(test_engine, "connect")
    def _enable_fk(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine, future=True
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def test_welcome_and_health(client: TestClient):
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert "HireWise AI" in root_res.json()["message"]

    health_res = client.get("/api/health")
    assert health_res.status_code == 200
    body = health_res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["demo_mode"] is True


def test_job_crud_lifecycle(client: TestClient):
    # Create
    payload = {
        "title": "Junior Python Developer",
        "department": "Engineering",
        "required_skills": ["Python", "FastAPI", "SQL", "python"],  # duplicate cleaned
        "preferred_skills": "Git, Docker",  # comma-separated accepted
        "min_experience_years": 1,
        "education_requirement": "Bachelor's in CS or related field",
        "description": "Build REST APIs and connect AI services cleanly.",
        "weight_skills": 40,
        "weight_experience": 30,
        "weight_education": 15,
        "weight_projects": 15,
    }
    create_res = client.post("/api/jobs", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    job_id = created["id"]
    assert created["required_skills"] == ["Python", "FastAPI", "SQL"]
    assert created["preferred_skills"] == ["Git", "Docker"]
    assert created["resume_count"] == 0

    # List & search
    list_res = client.get("/api/jobs", params={"search": "FastAPI"})
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1

    # Get single
    get_res = client.get(f"/api/jobs/{job_id}")
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "Junior Python Developer"

    # Update
    update_res = client.put(
        f"/api/jobs/{job_id}",
        json={"title": "Associate Python Developer", "status": "closed"},
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["title"] == "Associate Python Developer"
    assert updated["status"] == "closed"

    # Delete
    del_res = client.delete(f"/api/jobs/{job_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted_id"] == job_id

    # Confirm deleted
    missing_res = client.get(f"/api/jobs/{job_id}")
    assert missing_res.status_code == 404


def test_weights_must_sum_to_100(client: TestClient):
    bad_payload = {
        "title": "Data Analyst",
        "description": "Analyze data and build clean executive dashboards.",
        "weight_skills": 50,
        "weight_experience": 30,
        "weight_education": 15,
        "weight_projects": 15,  # Total = 110 (invalid)
    }
    res = client.post("/api/jobs", json=bad_payload)
    assert res.status_code == 422
    assert any("100" in msg for msg in res.json()["errors"])


def test_seed_sample_jobs_is_idempotent(client: TestClient):
    first = client.post("/api/jobs/seed-samples")
    assert first.status_code == 200
    assert first.json()["created"] == 2
    assert first.json()["skipped_existing"] == 0

    second = client.post("/api/jobs/seed-samples")
    assert second.status_code == 200
    assert second.json()["created"] == 0
    assert second.json()["skipped_existing"] == 2
