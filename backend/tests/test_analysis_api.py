"""Automated tests for Phase 4: Structured resume analysis, JSON retry, error handling, and Demo Mode."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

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
from app.schemas.candidate import ParsedResumeData
from app.services.gemini_client import (
    AIRateLimitError,
    AIServiceError,
    invoke_json_with_retry,
)
from app.services.resume_analyzer import analyze_resume_demo


class _FakeLLM:
    """Tiny stand-in LLM to test JSON retry and error translation without hitting Google's servers."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def invoke(self, _messages):
        self.calls += 1
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(content=item)


def test_invoke_json_retries_once_after_invalid_json():
    valid_json = json.dumps(
        {
            "full_name": "Aarav Mehta",
            "technical_skills": ["Python", "FastAPI", "SQL"],
            "total_experience_years": 2.0,
        }
    )
    fake = _FakeLLM(["Sorry, here is not valid JSON {{{", f"```json\n{valid_json}\n```"])
    parsed = invoke_json_with_retry([], ParsedResumeData, max_retries=1, llm=fake)
    assert fake.calls == 2
    assert parsed.full_name == "Aarav Mehta"
    assert "FastAPI" in parsed.technical_skills


def test_invoke_json_fails_cleanly_after_retry_exhausted():
    fake = _FakeLLM(["invalid 1", "invalid 2"])
    with pytest.raises(AIServiceError, match="invalid data format"):
        invoke_json_with_retry([], ParsedResumeData, max_retries=1, llm=fake)
    assert fake.calls == 2


def test_rate_limit_translates_to_friendly_error():
    fake = _FakeLLM([RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")])
    with pytest.raises(AIRateLimitError, match="rate limit"):
        invoke_json_with_retry([], ParsedResumeData, max_retries=1, llm=fake)


def test_demo_mode_never_mentions_protected_attributes():
    sample_resume = """
    Ananya Sharma
    Email: ananya@example.com
    Gender: Female
    Age: 24
    Marital Status: Single
    Experience: 1.5 years of experience as Python Developer building REST APIs with FastAPI and SQL.
    Skills: Python, FastAPI, SQL, Git
    Education: B.Tech in Computer Science, 2023
    """
    parsed = analyze_resume_demo(sample_resume)
    blob = json.dumps(parsed.model_dump()).lower()
    assert "python" in blob
    assert "fastapi" in blob
    assert "female" not in blob
    assert "marital" not in blob
    assert "single" not in blob
    assert parsed.total_experience_years == 1.5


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


def test_analyze_resume_endpoints_with_sample_data(client: TestClient):
    job_id = client.post("/api/jobs/seed-samples").json()["jobs"][0]["id"]
    pdf9 = SAMPLE_DATA / "resumes" / "resume_09_ananya_sharma.pdf"
    pdf10 = SAMPLE_DATA / "resumes" / "resume_10_rahul_khanna.pdf"

    upload = client.post(
        "/api/resumes/upload",
        data={"job_id": str(job_id)},
        files=[
            ("files", (pdf9.name, pdf9.read_bytes(), "application/pdf")),
            ("files", (pdf10.name, pdf10.read_bytes(), "application/pdf")),
        ],
    )
    assert upload.status_code == 201
    batch = client.post(f"/api/resumes/analyze-job/{job_id}")
    assert batch.status_code == 200
    body = batch.json()
    assert body["succeeded"] == 2
    assert body["is_demo_mode"] is True

    candidates = client.get("/api/candidates").json()["items"]
    assert len(candidates) == 2
    # Fairness check: identical profiles must yield identical extracted skills & experience.
    assert set(candidates[0]["technical_skills"]) == set(candidates[1]["technical_skills"])
    assert candidates[0]["total_experience_years"] == candidates[1]["total_experience_years"]
