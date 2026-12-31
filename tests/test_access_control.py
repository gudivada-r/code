"""Access checks for the core API. Uses a throwaway SQLite file and no network.

Run: pytest tests/test_access_control.py
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

_db = Path(tempfile.mkdtemp()) / "access.db"
os.environ.update(
    SECRET_KEY="local-test-only-secret-key-32-bytes!",
    DATABASE_URL=f"sqlite:///{_db}",
    SUPABASE_URL="",
    SUPABASE_KEY="",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api" / "core"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel, select  # noqa: E402

import index  # noqa: E402
from app.auth import create_access_token, engine, get_admin_user, get_current_user  # noqa: E402
from app.models import User  # noqa: E402

assert engine.url.get_backend_name() == "sqlite", "refusing to run against a real database"

client = TestClient(index.app)

# Routes that are meant to work without signing in.
PUBLIC = {
    "/api/health", "/api/env-check", "/api/debug/path", "/api/debug/swarm-check",
    "/api/auth/register", "/api/auth/login", "/api/auth/google", "/api/auth/change-password",
    "/api/advisors", "/api/tutors", "/api/scholarships",
    "/api/ai/parse-syllabus", "/api/ai/transcribe", "/api/faculty/announcements",
    "/api/lms/calendar.ics", "/api/cron/nudges",
    "/api/ednex/context",  # checks the token inside the handler
}


@pytest.fixture(scope="module", autouse=True)
def users():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        for name in ("student", "faculty", "dean", "admin"):
            flags = {} if name == "student" else {f"is_{name}": True}
            s.add(User(email=f"{name}@example.edu", password_hash="x", full_name=name, **flags))
        s.commit()


def auth(name):
    return {"Authorization": f"Bearer {create_access_token({'sub': f'{name}@example.edu'})}"}


def _needs_user(dependant):
    return any(d.call in (get_current_user, get_admin_user) or _needs_user(d) for d in dependant.dependencies)


def test_every_route_needs_sign_in_unless_listed():
    unprotected = {
        r.path for r in index.app.routes if hasattr(r, "dependant") and not _needs_user(r.dependant)
    }
    assert unprotected - PUBLIC == set()


@pytest.mark.parametrize("path", ["study-groups", "mentors", "marketplace"])
def test_social_lists_need_sign_in(path):
    assert client.get(f"/api/social/{path}").status_code == 401
    assert client.get(f"/api/social/{path}", headers=auth("student")).status_code == 200


@pytest.mark.parametrize("path,allowed", [
    ("/api/faculty/my-students", "faculty"),
    ("/api/faculty/appointments", "faculty"),
    ("/api/tutoring/analytics/dashboard", "dean"),
])
def test_staff_pages_need_a_staff_role(path, allowed):
    assert client.get(path).status_code == 401
    assert client.get(path, headers=auth("student")).status_code == 403
    assert client.get(path, headers=auth(allowed)).status_code == 200
    assert client.get(path, headers=auth("admin")).status_code == 200


def test_registration_creates_a_student_account():
    body = {"email": "new@example.edu", "password_hash": "a-password", "full_name": "New",
            "is_admin": True, "is_faculty": True, "is_advisor": True, "is_dean": True, "is_exec": True}
    assert client.post("/api/auth/register", json=body).status_code == 200
    with Session(engine) as s:
        u = s.exec(select(User).where(User.email == "new@example.edu")).one()
    assert not any((u.is_admin, u.is_faculty, u.is_advisor, u.is_dean, u.is_exec))
