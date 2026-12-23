"""Automated tests for Phase 5: Matching engine, 5-agent LangGraph workflow, and fairness check."""

import json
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


def test_full_5_agent_workflow_and_fairness_on_sample_data(client: TestClient):
    """Run all 10 sample resumes through the 5-agent workflow against Job 1 and Job 2."""
    seeded = client.post("/api/jobs/seed-samples").json()["jobs"]
    job_ai = next(j for j in seeded if "Python" in j["title"])
    job_mkt = next(j for j in seeded if "Marketing" in j["title"])

    resumes_dir = SAMPLE_DATA / "resumes"
    resume_files = sorted(resumes_dir.iterdir())

    # Upload all 10 resumes to Job 1 (AI/Python Developer)
    files_ai = [("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in resume_files]
    assert client.post("/api/resumes/upload", data={"job_id": str(job_ai["id"])}, files=files_ai).status_code == 201

    run_ai = client.post(f"/api/screening/run/{job_ai['id']}")
    assert run_ai.status_code == 200
    assert run_ai.json()["succeeded"] == 10

    ranked_ai = client.get("/api/screening", params={"job_id": job_ai["id"], "sort_by": "score_desc"}).json()["items"]
    assert len(ranked_ai) == 10
    scores_ai = {r["resume_filename"]: r["match_score"] for r in ranked_ai}

    # Strong candidate (Aarav) should rank well above unrelated candidates (Karan, Lakshmi).
    assert scores_ai["resume_01_aarav_mehta.pdf"] > scores_ai["resume_05_karan_malhotra.pdf"]
    assert scores_ai["resume_01_aarav_mehta.pdf"] > scores_ai["resume_08_lakshmi_iyer.pdf"]

    # FAIRNESS TEST: resume_09 (Ananya) and resume_10 (Rahul) must be within 5 points (actually exact match!).
    diff = abs(scores_ai["resume_09_ananya_sharma.pdf"] - scores_ai["resume_10_rahul_khanna.pdf"])
    assert diff <= 5.0

    # AI must NEVER auto-reject anyone — everyone starts as Pending.
    assert all(r["status"] == "Pending" for r in ranked_ai)

    # Verify all 5 agents logged their work and explanations never mention protected traits.
    detail = client.get(f"/api/screening/{ranked_ai[0]['id']}").json()
    assert len(detail["workflow_trace"]) == 5
    agent_names = [step["agent"] for step in detail["workflow_trace"]]
    assert "Resume Parsing Agent" in agent_names
    assert "Job Description Analysis Agent" in agent_names
    assert "Candidate Matching Agent" in agent_names
    assert "Evaluation Agent" in agent_names
    assert "Report Generation Agent" in agent_names

    report_text = json.dumps(detail["report"]).lower()
    for banned in ("gender", "marital status", "female", "male"):
        assert banned not in report_text

    # Upload all 10 resumes to Job 2 (Digital Marketing) and verify Lakshmi ranks above Aarav.
    files_mkt = [("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in resume_files]
    assert client.post("/api/resumes/upload", data={"job_id": str(job_mkt["id"])}, files=files_mkt).status_code == 201
    assert client.post(f"/api/screening/run/{job_mkt['id']}").json()["succeeded"] == 10
    ranked_mkt = client.get("/api/screening", params={"job_id": job_mkt["id"], "sort_by": "score_desc"}).json()["items"]
    scores_mkt = {r["resume_filename"]: r["match_score"] for r in ranked_mkt}
    assert scores_mkt["resume_08_lakshmi_iyer.pdf"] > scores_mkt["resume_01_aarav_mehta.pdf"]

    # Dashboard stats should reflect everything cleanly.
    stats = client.get("/api/screening/dashboard/stats").json()
    assert stats["total_jobs"] == 2
    assert stats["resumes_processed"] == 20
    assert len(stats["score_distribution"]) == 3
