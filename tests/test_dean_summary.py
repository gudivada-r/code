"""Dean figures come only from stored records. Uses a throwaway SQLite file and no network.

Run: pytest tests/test_dean_summary.py
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

_db = Path(tempfile.mkdtemp()) / "dean.db"
os.environ.update(
    SECRET_KEY="local-test-only-secret-key-32-bytes!",
    DATABASE_URL=f"sqlite:///{_db}",
    SUPABASE_URL="",
    SUPABASE_KEY="",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api" / "core"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel, delete  # noqa: E402

import index  # noqa: E402
from app.auth import create_access_token, engine  # noqa: E402
from app.dean_summary import build_dean_summary, dean_facts  # noqa: E402
from app.models import User  # noqa: E402

assert engine.url.get_backend_name() == "sqlite", "refusing to run against a real database"

client = TestClient(index.app)


def add(session, email, **fields):
    session.add(User(email=email, password_hash="x", full_name=email.split("@")[0], **fields))


@pytest.fixture(autouse=True)
def staff_only():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.exec(delete(User))
        for role in ("faculty", "advisor", "dean", "exec", "admin"):
            add(s, f"{role}@example.edu", gpa=1.0, **{f"is_{role}": True})
        s.commit()


def get(path, role):
    token = create_access_token({"sub": f"{role}@example.edu"})
    return client.get(path, headers={"Authorization": f"Bearer {token}"})


def test_no_students_gives_no_numbers():
    data = get("/api/dean/stats", "dean").json()
    assert data["data_source"] == "none"
    assert data["institutional_stats"]["total_students"] == 0
    assert data["institutional_stats"]["at_risk_count"] == 0
    assert data["attention"] == []


def test_counts_students_and_explains_alerts():
    with Session(engine) as s:
        for i, gpa in enumerate([2.0, 2.2, 3.5, 0.0]):
            add(s, f"b{i}@example.edu", major="Business", gpa=gpa)
        add(s, "n@example.edu", major="Nursing", gpa=3.8)
        s.commit()
    data = get("/api/dean/stats", "dean").json()
    stats = data["institutional_stats"]
    assert data["data_source"] == "live"
    assert (stats["total_students"], stats["at_risk_count"], stats["average_gpa"]) == (5, 2, 2.88)
    assert stats["graduation_rate"] is stats["retention_rate"] is stats["employment_rate"] is None
    titles = [a["title"] for a in data["attention"]]
    assert titles == ["Business: 2 students are below a 2.5 GPA", "1 student has no GPA recorded"]
    assert "67% of the 3 students" in data["attention"][0]["why"]


def test_chat_facts_have_totals_but_no_names():
    with Session(engine) as s:
        assert "No student records are connected" in dean_facts(build_dean_summary(s))
        add(s, "pat.private@example.edu", major="Nursing", gpa=2.1)
        s.commit()
        facts = dean_facts(build_dean_summary(s))
    assert "Nursing: 1 students, 1 below 2.5" in facts
    assert "pat" not in facts.lower()


@pytest.mark.parametrize("path,role", [
    ("/api/advisor/students", "advisor"),
    ("/api/advisor/appointments", "advisor"),
    ("/api/faculty/my-students", "faculty"),
    ("/api/faculty/appointments", "faculty"),
])
def test_staff_lists_are_empty_without_records(path, role):
    res = get(path, role)
    assert res.status_code == 200
    assert res.json() == []


def test_migration_tracker_is_empty_without_records():
    assert get("/api/dean/migration-tracker", "dean").json()["data"] == []


def test_student_cannot_read_dean_stats():
    with Session(engine) as s:
        add(s, "student@example.edu")
        s.commit()
    assert get("/api/dean/stats", "student").status_code == 403
