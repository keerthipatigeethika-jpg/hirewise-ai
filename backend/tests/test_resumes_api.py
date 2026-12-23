"""Automated tests for Phase 3: Resume upload and PDF/DOCX extraction using sample-data."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
SAMPLE_DATA = PROJECT_ROOT / "sample-data"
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
    """Create a fresh in-memory SQLite DB and temporary upload folder per test."""
    test_upload_dir = tmp_path / "uploads"
    test_upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("UPLOAD_DIR", str(test_upload_dir))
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


def _seed_one_job(client: TestClient) -> int:
    res = client.post("/api/jobs/seed-samples")
    assert res.status_code == 200
    return res.json()["jobs"][0]["id"]


def test_upload_all_10_sample_resumes(client: TestClient):
    """All 7 PDF and 3 DOCX sample resumes should extract cleanly."""
    job_id = _seed_one_job(client)
    resumes_dir = SAMPLE_DATA / "resumes"
    resume_files = sorted(resumes_dir.iterdir())
    assert len(resume_files) == 10

    multipart_files = [
        ("files", (path.name, path.read_bytes(), "application/octet-stream"))
        for path in resume_files
    ]
    res = client.post(
        "/api/resumes/upload",
        data={"job_id": str(job_id)},
        files=multipart_files,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["total"] == 10
    assert body["succeeded"] == 10
    assert body["failed"] == 0

    # Check detail endpoint returns extracted text for a PDF and a DOCX.
    list_res = client.get("/api/resumes", params={"job_id": job_id})
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert len(items) == 10
    assert all(item["word_count"] > 20 for item in items)

    first_id = items[0]["id"]
    detail_res = client.get(f"/api/resumes/{first_id}")
    assert detail_res.status_code == 200
    assert len(detail_res.json()["extracted_text"]) > 100


def test_invalid_files_fail_gracefully_without_crashing(client: TestClient):
    """corrupt_resume.pdf, empty_resume.docx, and wrong_format_resume.txt should fail cleanly."""
    job_id = _seed_one_job(client)
    invalid_dir = SAMPLE_DATA / "invalid-tests"
    valid_pdf = SAMPLE_DATA / "resumes" / "resume_01_aarav_mehta.pdf"

    multipart_files = [
        ("files", (valid_pdf.name, valid_pdf.read_bytes(), "application/pdf")),
        (
            "files",
            (
                "corrupt_resume.pdf",
                (invalid_dir / "corrupt_resume.pdf").read_bytes(),
                "application/pdf",
            ),
        ),
        (
            "files",
            (
                "empty_resume.docx",
                (invalid_dir / "empty_resume.docx").read_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
        ),
        (
            "files",
            (
                "wrong_format_resume.txt",
                (invalid_dir / "wrong_format_resume.txt").read_bytes(),
                "text/plain",
            ),
        ),
    ]

    res = client.post(
        "/api/resumes/upload",
        data={"job_id": str(job_id)},
        files=multipart_files,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["total"] == 4
    assert body["succeeded"] == 1
    assert body["failed"] == 3

    by_name = {item["filename"]: item for item in body["results"]}
    assert by_name["resume_01_aarav_mehta.pdf"]["success"] is True
    assert by_name["corrupt_resume.pdf"]["success"] is False
    assert "corrupt" in by_name["corrupt_resume.pdf"]["error_message"].lower()
    assert by_name["empty_resume.docx"]["success"] is False
    assert "no readable text" in by_name["empty_resume.docx"]["error_message"].lower()
    assert by_name["wrong_format_resume.txt"]["success"] is False
    assert "unsupported file format" in by_name["wrong_format_resume.txt"]["error_message"].lower()


def test_upload_to_missing_job_returns_404(client: TestClient):
    valid_pdf = SAMPLE_DATA / "resumes" / "resume_01_aarav_mehta.pdf"
    res = client.post(
        "/api/resumes/upload",
        data={"job_id": "9999"},
        files=[("files", (valid_pdf.name, valid_pdf.read_bytes(), "application/pdf"))],
    )
    assert res.status_code == 404


def test_delete_resume(client: TestClient):
    job_id = _seed_one_job(client)
    valid_pdf = SAMPLE_DATA / "resumes" / "resume_01_aarav_mehta.pdf"
    upload_res = client.post(
        "/api/resumes/upload",
        data={"job_id": str(job_id)},
        files=[("files", (valid_pdf.name, valid_pdf.read_bytes(), "application/pdf"))],
    )
    resume_id = upload_res.json()["results"][0]["resume_id"]

    del_res = client.delete(f"/api/resumes/{resume_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/resumes/{resume_id}").status_code == 404
