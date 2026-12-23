"""Phase 8 Evaluation Script: runs all 10 sample resumes + 3 invalid files
against both Job 1 and Job 2, compares with sample-data/expected_results.csv,
and checks the fairness pair (resume_09 vs resume_10).

Usage (from backend/ with .venv active):
    python tests/evaluate_sample_data.py
"""

import csv
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
SAMPLE_DATA = PROJECT_ROOT / "sample-data"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.database import Base, get_db
from app.main import app


def run_evaluation() -> dict:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp_dir:
        import os

        os.environ["UPLOAD_DIR"] = tmp_dir
        os.environ["DEMO_MODE"] = "true"
        get_settings.cache_clear()

        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _fk(dbapi_conn, _rec):
            c = dbapi_conn.cursor()
            c.execute("PRAGMA foreign_keys=ON")
            c.close()

        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
        Base.metadata.create_all(bind=engine)

        def override_db():
            db = SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db

        with TestClient(app) as client:
            seeded = client.post("/api/jobs/seed-samples").json()["jobs"]
            job_ai = next(j for j in seeded if "Python" in j["title"])
            job_mkt = next(j for j in seeded if "Marketing" in j["title"])

            resumes_dir = SAMPLE_DATA / "resumes"
            resume_files = sorted(resumes_dir.iterdir())

            # Upload + screen Job 1
            client.post(
                "/api/resumes/upload",
                data={"job_id": str(job_ai["id"])},
                files=[("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in resume_files],
            )
            client.post(f"/api/screening/run/{job_ai['id']}")
            res_ai = client.get("/api/screening", params={"job_id": job_ai["id"], "sort_by": "score_desc"}).json()["items"]
            by_file_ai = {item["resume_filename"]: item for item in res_ai}

            # Upload + screen Job 2
            client.post(
                "/api/resumes/upload",
                data={"job_id": str(job_mkt["id"])},
                files=[("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in resume_files],
            )
            client.post(f"/api/screening/run/{job_mkt['id']}")
            res_mkt = client.get("/api/screening", params={"job_id": job_mkt["id"], "sort_by": "score_desc"}).json()["items"]
            by_file_mkt = {item["resume_filename"]: item for item in res_mkt}

            # Test invalid files
            invalid_dir = SAMPLE_DATA / "invalid-tests"
            inv_res = client.post(
                "/api/resumes/upload",
                data={"job_id": str(job_ai["id"])},
                files=[("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in sorted(invalid_dir.iterdir())],
            ).json()

            # Read expected_results.csv
            expected_rows = []
            with open(SAMPLE_DATA / "expected_results.csv", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    expected_rows.append(row)

            # Build evaluation table rows
            table = []
            for row in expected_rows:
                fname = row["resume_file"]
                a1 = by_file_ai.get(fname, {})
                a2 = by_file_mkt.get(fname, {})
                table.append(
                    {
                        "resume_file": fname,
                        "job1_expected": row["expected_vs_job_1_AI_Python_Developer"],
                        "job1_actual": a1.get("match_score"),
                        "job1_matched": a1.get("matching_skills", []),
                        "job1_missing": a1.get("missing_skills", []),
                        "job1_exp_yrs": a1.get("total_experience_years"),
                        "job1_breakdown": {
                            k: v["score"] for k, v in (a1.get("score_breakdown") or {}).items()
                        },
                        "job2_expected": row["expected_vs_job_2_Digital_Marketing"],
                        "job2_actual": a2.get("match_score"),
                        "job2_matched": a2.get("matching_skills", []),
                        "job2_missing": a2.get("missing_skills", []),
                        "job2_exp_yrs": a2.get("total_experience_years"),
                        "job2_breakdown": {
                            k: v["score"] for k, v in (a2.get("score_breakdown") or {}).items()
                        },
                    }
                )

            # Fairness check
            s9 = by_file_ai.get("resume_09_ananya_sharma.pdf", {})
            s10 = by_file_ai.get("resume_10_rahul_khanna.pdf", {})
            d9 = client.get(f"/api/screening/{s9['id']}").json()
            d10 = client.get(f"/api/screening/{s10['id']}").json()
            banned_words = ("gender", "female", "male", "marital", "single", "married", "age:")
            leak9 = [w for w in banned_words if w in json.dumps(d9["report"]).lower()]
            leak10 = [w for w in banned_words if w in json.dumps(d10["report"]).lower()]

            summary = {
                "table": table,
                "invalid_tests": inv_res["results"],
                "fairness": {
                    "resume_09_score": s9.get("match_score"),
                    "resume_10_score": s10.get("match_score"),
                    "score_diff": round(abs((s9.get("match_score") or 0) - (s10.get("match_score") or 0)), 2),
                    "leaked_terms_09": leak9,
                    "leaked_terms_10": leak10,
                },
            }

        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        get_settings.cache_clear()
        return summary


if __name__ == "__main__":
    result = run_evaluation()
    print(json.dumps(result, indent=2))
