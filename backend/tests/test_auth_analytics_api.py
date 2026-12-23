"""Automated tests for Phase 9: Auth (scrypt hashing & tokens), analytics, CSV & PDF exports."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
SAMPLE_DATA = BACKEND_DIR.parent / "sample-data"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("DEMO_MODE", "true")
    get_settings.cache_clear()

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
    get_settings.cache_clear()


def test_register_login_me_and_bad_password(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Meera Recruiter",
            "email": "meera@example.com",
            "password": "StrongPassword123",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert "password_hash" not in reg.json()["user"]

    # Duplicate email blocked
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Meera Again",
            "email": "meera@example.com",
            "password": "StrongPassword123",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad = client.post(
        "/api/auth/login",
        json={"email": "meera@example.com", "password": "wrong"},
    )
    assert bad.status_code == 401

    # Valid login + /me
    login = client.post(
        "/api/auth/login",
        json={"email": "meera@example.com", "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "meera@example.com"


def test_analytics_csv_and_pdf_exports(client: TestClient):
    job = client.post("/api/jobs/seed-samples").json()["jobs"][0]
    pdf_path = SAMPLE_DATA / "resumes" / "resume_01_aarav_mehta.pdf"
    client.post(
        "/api/resumes/upload",
        data={"job_id": str(job["id"])},
        files=[("files", (pdf_path.name, pdf_path.read_bytes(), "application/pdf"))],
    )
    client.post(f"/api/screening/run/{job['id']}")
    screening_id = client.get("/api/screening").json()["items"][0]["id"]

    # Analytics summary
    summary = client.get("/api/analytics/summary")
    assert summary.status_code == 200
    assert summary.json()["total_screened"] == 1
    assert len(summary.json()["job_distribution"]) == 2

    # CSV export
    csv_res = client.get("/api/analytics/export/csv", params={"job_id": job["id"]})
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Aarav Mehta" in csv_res.text

    # PDF export (normal & blind)
    pdf_res = client.get(f"/api/analytics/export/pdf/{screening_id}")
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF")

    blind_pdf = client.get(f"/api/analytics/export/pdf/{screening_id}", params={"blind": "true"})
    assert blind_pdf.status_code == 200
    assert blind_pdf.content.startswith(b"%PDF")
