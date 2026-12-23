"""Automated tests for Phase 7: Human review overrides, audit trail, and candidate comparison."""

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


def test_compare_and_human_override_audit_trail(client: TestClient):
    job = client.post("/api/jobs/seed-samples").json()["jobs"][0]
    p1 = SAMPLE_DATA / "resumes" / "resume_01_aarav_mehta.pdf"
    p5 = SAMPLE_DATA / "resumes" / "resume_05_karan_malhotra.pdf"

    client.post(
        "/api/resumes/upload",
        data={"job_id": str(job["id"])},
        files=[
            ("files", (p1.name, p1.read_bytes(), "application/pdf")),
            ("files", (p5.name, p5.read_bytes(), "application/pdf")),
        ],
    )
    client.post(f"/api/screening/run/{job['id']}")
    ranked = client.get("/api/screening", params={"job_id": job["id"]}).json()["items"]
    assert len(ranked) == 2

    top_id = ranked[0]["id"]
    low_id = ranked[1]["id"]

    # Side-by-side compare
    cmp_res = client.post("/api/screening/compare", json={"screening_ids": [top_id, low_id]})
    assert cmp_res.status_code == 200
    assert cmp_res.json()["total"] == 2

    # Override without reason must be rejected
    bad_override = client.post(
        f"/api/reviews/{low_id}",
        json={"new_status": "Shortlisted", "reviewer_name": "Priya HR", "is_override": True, "reason": ""},
    )
    assert bad_override.status_code == 422

    # Valid override with reason is saved and logged
    good_override = client.post(
        f"/api/reviews/{low_id}",
        json={
            "new_status": "Shortlisted",
            "reviewer_name": "Priya HR",
            "is_override": True,
            "reason": "Candidate has strong adjacent problem-solving background worth a phone screen.",
        },
    )
    assert good_override.status_code == 201
    assert good_override.json()["screening"]["status"] == "Shortlisted"
    assert good_override.json()["decision"]["is_override"] is True

    history = client.get(f"/api/reviews/{low_id}/history").json()
    assert len(history) == 1
    assert history[0]["reviewer_name"] == "Priya HR"
