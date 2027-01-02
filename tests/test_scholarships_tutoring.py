"""Scholarship reasons, tutor briefs and pictures. Uses a throwaway SQLite file and no network.

Run: pytest tests/test_scholarships_tutoring.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

_db = Path(tempfile.mkdtemp()) / "st.db"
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
from app import scholarship_match, tutor_brief  # noqa: E402
from app.auth import create_access_token, engine  # noqa: E402
from app.models import (  # noqa: E402
    PersonalizedStatement, Scholarship, TutoringAppointment, TutoringCourse, TutoringEnrollment,
    TutoringPicture, TutoringSection, User,
)

assert engine.url.get_backend_name() == "sqlite", "refusing to run against a real database"

client = TestClient(index.app)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


@pytest.fixture(autouse=True)
def data():
    SQLModel.metadata.drop_all(engine)
    # The live database has no picture table until the first upload.
    SQLModel.metadata.create_all(engine, tables=[
        t for t in SQLModel.metadata.sorted_tables if t.name != TutoringPicture.__tablename__
    ])
    soon = datetime.utcnow() + timedelta(days=30)
    with Session(engine) as s:
        for i, name in enumerate(("student", "ta", "teacher", "other"), start=1):
            s.add(User(id=i, email=f"{name}@example.edu", password_hash="x", full_name=name,
                       is_faculty=name == "teacher", gpa=3.2 if name == "student" else 0,
                       major="Computer Science", interests="I volunteer at the food bank"))
        s.add(Scholarship(id=1, title="Makers Award", provider="Maker Trust", description="d",
                          amount=5000, deadline=soon, category="STEM", requirements="GPA 3.5+, STEM Major"))
        s.add(Scholarship(id=2, title="Helpers", provider="Local Trust", description="d", amount=500, deadline=soon,
                          category="Merit", requirements="Community service, Open to all majors, GPA 3.0+"))
        s.add(Scholarship(id=3, title="Closed", provider="P", description="d", amount=1,
                          deadline=datetime.utcnow() - timedelta(days=3), category="Merit", requirements="GPA 2.0"))
        s.add(Scholarship(id=4, title="Aumtech Tech Scholarship", provider="Aumtech.ai", description="d", amount=1,
                          deadline=datetime(2026, 5, 10), category="Merit", requirements="GPA 3.5+"))
        s.add(TutoringCourse(id=1, code="MATH201", name="Calculus II", department="Math"))
        s.add(TutoringSection(id=1, course_id=1, instructor_id=3))
        s.add(TutoringEnrollment(user_id=1, section_id=1))
        s.add(TutoringEnrollment(user_id=2, section_id=1, role="ta"))
        s.commit()


def auth(name):
    return {"Authorization": f"Bearer {create_access_token({'sub': f'{name}@example.edu'})}"}


def fake_ai(monkeypatch, module, answer):
    calls = []

    async def ask(session, prompt, schema, image=None, timeout=30):
        calls.append({"prompt": prompt, "image": image})
        return answer
    monkeypatch.setattr(module, "ask_gemini_json", ask)
    return calls


def match(use_ai=False, who="student"):
    data = client.post("/api/ai/scholarships/match", json={"use_ai": use_ai}, headers=auth(who)).json()
    return data, {r["scholarship"]["title"]: r for r in data["results"]}


def test_rules_work_without_ai_and_nothing_is_sent(monkeypatch):
    calls = fake_ai(monkeypatch, scholarship_match, None)
    data, by_title = match()
    assert calls == [] and data["ai"] == "off" and data["closed_count"] == 1
    assert [r["scholarship"]["title"] for r in data["results"]] == ["Helpers", "Makers Award"]
    helpers = by_title["Helpers"]
    assert (helpers["fit"], helpers["met"], helpers["total"], helpers["is_sample"]) == ("some_met", 2, 3, False)
    assert helpers["checks"][0]["status"] == "check"
    assert helpers["checks"][2]["reason"] == "Your GPA is 3.20."
    stem = by_title["Makers Award"]
    assert stem["fit"] == "not_met" and not stem["is_sample"]
    assert "score" not in stem


def test_examples_show_only_until_a_real_scholarship_exists():
    with Session(engine) as s:
        for real in s.exec(select(Scholarship).where(Scholarship.id != 4)).all():
            s.delete(real)
        s.commit()
    data, by_title = match()
    assert list(by_title) == ["Aumtech Tech Scholarship"] and data["closed_count"] == 0
    assert by_title["Aumtech Tech Scholarship"]["is_sample"]


@pytest.mark.parametrize("rule,gpa,status", [
    ("GPA > 3.5", 3.5, "not_met"), ("GPA 3.5+", 3.5, "met"), ("GPA >= 3.5", 3.5, "met"), ("GPA > 3.5", 3.6, "met"),
])
def test_gpa_rules(rule, gpa, status):
    assert scholarship_match.check_by_rule(rule, gpa)["status"] == status


def test_ai_failure_is_reported_and_not_filled_in(monkeypatch):
    fake_ai(monkeypatch, scholarship_match, None)
    data, by_title = match(use_ai=True)
    assert data["ai"] == "unavailable"
    assert by_title["Helpers"]["checks"][0]["status"] == "check"


def test_missing_gpa_is_not_a_failed_gpa():
    _, by_title = match(who="other")
    assert by_title["Makers Award"]["checks"][0]["status"] == "check"


def test_ai_reasons_must_quote_the_profile(monkeypatch):
    calls = fake_ai(monkeypatch, scholarship_match, {"answers": [
        {"id": "2-0", "status": "met", "field": "interests", "quote": "volunteer at the food bank"},
        {"id": "1-1", "status": "met", "field": "background", "quote": "won a robotics prize"},
    ]})
    data, by_title = match(use_ai=True)
    assert data["ai"] == "used" and "student@example.edu" not in calls[0]["prompt"]
    assert by_title["Helpers"]["fit"] == "all_met"
    assert "volunteer at the food bank" in by_title["Helpers"]["checks"][0]["reason"]
    assert by_title["Makers Award"]["checks"][1]["status"] == "check"


def test_only_a_major_can_rule_a_student_out():
    profile = {"major": "Nursing", "interests": "music", "background": ""}
    accept = scholarship_match.accept_ai_answer
    assert accept({"status": "not_met", "field": "major", "quote": "Nursing"}, profile)["status"] == "not_met"
    assert accept({"status": "not_met", "field": "interests", "quote": "music"}, profile) is None
    assert accept({"status": "met", "field": "background", "quote": ""}, profile) is None


def test_draft_is_saved_or_fails_openly(monkeypatch):
    fake_ai(monkeypatch, scholarship_match, None)
    body = {"scholarship_id": 2}
    assert client.post("/api/ai/scholarships/draft", json=body, headers=auth("student")).status_code == 503
    fake_ai(monkeypatch, scholarship_match, {"statement": "I study [add detail]."})
    res = client.post("/api/ai/scholarships/draft", json=body, headers=auth("student"))
    assert res.json() == {"draft": "I study [add detail]."}
    with Session(engine) as s:
        assert s.exec(select(PersonalizedStatement)).one().draft_content == "I study [add detail]."


BRIEF = {"topic": "Integration by parts", "stuck_on": "Choosing u.", "picture_shows": "A sign slip.", "ask_first": ["How did you pick u?"]}


def book(picture=None, use_ai="true", who="student", **extra):
    form = {"section_id": 1, "start_time": "2027-02-01T10:00", "triage_note": "I keep picking the wrong u", "use_ai": use_ai, **extra}
    files = {"triage_image": ("x.png", picture, "image/png")} if picture else None
    return client.post("/api/tutoring/book-appointment", data=form, files=files, headers=auth(who))


def test_brief_and_picture_reach_the_tutor_and_teacher_only(monkeypatch):
    calls = fake_ai(monkeypatch, tutor_brief, BRIEF)
    res = book(PNG).json()
    assert res["brief_status"] == "ready" and res["picture_saved"] and res["assigned_tutor_id"] == 2
    assert calls[0]["image"] == ("image/png", PNG)

    seen = client.get("/api/tutoring/my-sessions", headers=auth("ta")).json()["tutoring"][0]
    assert seen["brief"] == BRIEF and seen["has_picture"] and seen["with"] == "student"
    assert client.get("/api/faculty/appointments", headers=auth("teacher")).json()[0]["brief"] == BRIEF
    assert client.get("/api/tutoring/my-sessions", headers=auth("student")).json()["booked"][0]["with"] == "ta"
    assert client.get("/api/tutoring/my-sessions", headers=auth("other")).json() == {"booked": [], "tutoring": []}

    path = f"/api/tutoring/appointments/{res['appointment_id']}/picture"
    for who, code in (("student", 200), ("ta", 200), ("teacher", 200), ("other", 404)):
        assert client.get(path, headers=auth(who)).status_code == code
    assert client.get(path).status_code == 401
    assert client.get(path, headers=auth("ta")).content == PNG


def test_booking_survives_ai_failure_and_opt_out(monkeypatch):
    calls = fake_ai(monkeypatch, tutor_brief, None)
    assert book().json()["brief_status"] == "unavailable"
    assert len(calls) == 1
    assert book(use_ai="false").json()["brief_status"] == "off"
    assert len(calls) == 1
    with Session(engine) as s:
        assert [a.ai_summary for a in s.exec(select(TutoringAppointment)).all()] == [None, None]


@pytest.mark.parametrize("picture,code", [(b"<svg onload=x>", 415), (PNG + b"0" * 4_000_000, 413)])
def test_bad_pictures_are_refused_before_booking(picture, code):
    assert book(picture).status_code == code
    with Session(engine) as s:
        assert s.exec(select(TutoringAppointment)).all() == []


def test_bad_time_and_wrong_section_are_refused():
    assert book(start_time="soon").status_code == 400
    assert book(who="other").status_code == 403


def test_old_failure_messages_and_links_are_hidden():
    assert tutor_brief.read_brief("AI Analysis Failed") is None
    assert tutor_brief.read_brief("Student is struggling with limits")["stuck_on"] == "Student is struggling with limits"
    assert not tutor_brief.has_picture(TutoringAppointment(id=1, triage_image_url="https://mock-storage.com/a.png"))


@pytest.mark.parametrize("picture", [None, PNG])
def test_deleting_an_account_deletes_its_sessions(monkeypatch, picture):
    fake_ai(monkeypatch, tutor_brief, None)
    book(picture)
    assert client.delete("/api/users/me", headers=auth("student")).status_code == 200
    with Session(engine) as s:
        assert s.exec(select(TutoringAppointment)).all() == []
        if picture:
            assert s.exec(select(TutoringPicture)).all() == []
