"""Dean alerts and the Texas funding radar, on a small hand-made college. Uses SQLite and no network.

Run: pytest tests/test_campus_alerts.py
Set CAMPUS_TEST_DATABASE_URL to an empty PostgreSQL database to check the loader there too.
"""
import os
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

_db = Path(tempfile.mkdtemp()) / "app.db"
os.environ.update(
    SECRET_KEY="local-test-only-secret-key-32-bytes!",
    DATABASE_URL=f"sqlite:///{_db}",
    SUPABASE_URL="",
    SUPABASE_KEY="",
    CAMPUS_DATABASE_URL="",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api" / "core"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlmodel import Session, SQLModel, delete  # noqa: E402

import index  # noqa: E402
from app.auth import create_access_token, engine  # noqa: E402
from app.campus import facts, sample, tables as t  # noqa: E402
from app.campus.alerts import alert_students, build_brief  # noqa: E402
from app.campus.radar import build_radar  # noqa: E402
from app.campus.store import fill  # noqa: E402
from app.models import User  # noqa: E402
from load_sample_campus import load, same_database  # noqa: E402

client = TestClient(index.app)
TODAY = date(2027, 3, 31)
START = date(2027, 2, 1)
LAST_START = date(2026, 9, 1)


class College:
    """Builds rows by hand. The one course meets on four of the last fourteen days."""

    def __init__(self, kind="college"):
        self.rows = {table.name: [] for table in t.metadata.sorted_tables}
        self.add("load_run", id=1, kind=kind, institution_name="Test College", as_of=TODAY, loaded_at=datetime(2027, 3, 31))
        for i, name, starts, closes in ((1, "Fall", LAST_START, None), (2, "Spring", START, None),
                                        (3, "Summer", date(2027, 6, 1), TODAY + timedelta(days=10))):
            self.add("academic_period", id=i, name=name, starts_on=starts, ends_on=starts + timedelta(days=110),
                     withdraw_by=TODAY + timedelta(days=5) if i == 2 else None, registration_closes=closes)
            self.add("class_section", id=i, course_id=1, academic_period_id=i)
        self.add("course", id=1, code="MATH 1314", title="College Algebra")
        for i, name, credential, hours, demand, value in (
            (1, "Business", "associate", 60, False, True), (2, "Nursing", "associate", 60, True, True),
            (3, "Welding", "level1_cert", 30, True, True), (4, "Office Skills", "level1_cert", 24, False, False),
        ):
            self.add("study_plan", id=i, name=name, credential=credential, hours_required=hours, high_demand=demand,
                     credential_of_value=value)
        self.n = 0

    def add(self, table, **row):
        self.rows[table].append(row)

    def enroll(self, learner, period, hours=3, status="enrolled", day=None, present=None):
        row = len(self.rows["class_enrollment"]) + 1
        self.add("class_enrollment", id=row, learner_record_id=learner, class_section_id=period, status=status,
                 status_date=day or START, hours=hours)
        if present is not None:
            for back in (2, 5, 9, 12):
                self.add("attendance", class_enrollment_id=row, met_on=TODAY - timedelta(days=back), present=present)
            self.add("attendance", class_enrollment_id=row, met_on=TODAY - timedelta(days=20), present=True)

    def student(self, plan=1, earned=0, doing=3, next_hours=3, gpa=3.0, hold=None, amount=None, born=date(2006, 1, 1), **kw):
        self.n += 1
        n = self.n
        fields = {"high_school_student": False, "dual_credit_hours": 0, "college_ready": True, "plans_transfer": False,
                  "transferred_on": None, **kw}
        self.add("person", id=n, display_name=f"Name {n}", birth_date=born)
        self.add("learner_record", id=n, person_id=n, campus_id=f"T{n:03d}", gpa=gpa, hours_earned=earned, **fields)
        if plan:
            self.add("degree_progress", learner_record_id=n, study_plan_id=plan, hours_applied=earned, hours_in_progress=doing)
        if doing:
            self.enroll(n, 2, doing)
        if next_hours:
            self.enroll(n, 3, next_hours)
        if hold:
            self.add("hold", id=n, learner_record_id=n, type=hold, amount=amount, blocks_registration=True,
                     placed_on=START, released_on=None)
        return n

    def connect(self):
        eng = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False},
                            execution_options={"schema_translate_map": {t.SCHEMA: None}})
        t.metadata.create_all(eng)
        with eng.begin() as conn:
            fill(conn, self.rows)
        return eng


def brief_of(college):
    with college.connect().connect() as conn:
        return build_brief(conn)


def radar_of(college):
    with college.connect().connect() as conn:
        return build_radar(conn)


def alert(brief, kind):
    return next((a for a in brief["attention"] if a["kind"] == kind), None)


def test_quiet_college_has_no_alerts():
    c = College()
    for _ in range(30):
        c.student()
    brief = brief_of(c)
    assert brief["attention"] == []
    assert brief["data_source"] == "college"
    assert brief["stats"] == {"students": 30, "flagged": 0, "average_gpa": 3.0}


def test_withdrawals_compare_with_the_same_day_last_term():
    c = College()
    for i in range(40):
        n = c.student(doing=0, next_hours=0)
        c.enroll(n, 2, status="withdrawn" if i < 10 else "enrolled", day=TODAY - timedelta(days=3))
    for i in range(40):
        n = c.student(doing=0, next_hours=0)
        # Two left by this point last term. Ten more left later and must not hide this term's jump.
        late = LAST_START + timedelta(days=100)
        c.enroll(n, 1, status="withdrawn" if i < 12 else "completed", day=LAST_START + timedelta(days=20) if i < 2 else late)
    a = alert(brief_of(c), "withdrawals")
    assert (a["level"], a["student_count"]) == ("urgent", 10)
    assert a["why"] == ("That is 25% of the 40 students who started MATH 1314. "
                        "At the same point last term it was 5% (2 of 40).")


def test_attendance_needs_every_meeting_missed():
    c = College()
    for i in range(20):
        n = c.student(doing=0)
        c.enroll(n, 2, present=i >= 6)
    a = alert(brief_of(c), "attendance")
    assert a["student_count"] == 6
    assert "30% of the 20 students still enrolled" in a["why"] and "in 5 days" in a["why"]


def test_registration_and_hold_alerts():
    c = College()
    for _ in range(6):
        c.student(next_hours=0)
    for amount in (50, 50, 50, 50, 900):
        c.student(next_hours=0, hold="Unpaid balance", amount=amount)
    c.student(earned=57, next_hours=0)  # finishing this term, so not expected back
    c.student(hold="Unpaid balance", amount=20)  # already registered
    brief = brief_of(c)
    missing, holds = alert(brief, "not-registered"), alert(brief, "holds")
    assert missing["student_count"] == 11
    assert "92% of the 12 students expected back" in missing["why"] and "5 of them have a hold" in missing["why"]
    assert holds["student_count"] == 5 and "4 of them owe less than $200" in holds["why"]
    assert brief["stats"]["flagged"] == 11  # a student in two alerts counts once


def test_low_gpa_ignores_students_without_one():
    c = College()
    for i in range(20):
        c.student(plan=2, gpa=2.0 if i < 6 else None if i < 10 else 3.0)
    a = alert(brief_of(c), "low-gpa")
    assert a["student_count"] == 6 and "38% of the 16 students" in a["why"]


def test_alert_students_match_the_count():
    c = College()
    for _ in range(7):
        c.student(next_hours=0)
    with c.connect().connect() as conn:
        students = alert_students(conn, "not-registered-next-term")
        assert [s["campus_id"] for s in students] == [f"T{i:03d}" for i in range(1, 8)]
        assert alert_students(conn, "no-such-alert") is None


def one(**kw):
    c = College()
    c.student(**kw)
    students = radar_of(c)["students"]
    return students[0] if students else None


@pytest.mark.parametrize("student,value,step", [
    (dict(earned=57), 3500, None),
    (dict(plan=2, earned=57), 4500, None),
    (dict(plan=3, earned=27), 3500, None),
    (dict(earned=57, hold="Unpaid balance"), 3500, "Clear the hold: unpaid balance"),
    (dict(earned=51, doing=3, next_hours=0), 3500, "Register for the last 6 hours"),
    (dict(earned=51, doing=3, next_hours=3), 3500, "Add 3 more hours next term"),
    (dict(earned=51, doing=3, next_hours=6), 3500, None),
    (dict(earned=54, doing=0, next_hours=0), 3500, "Invite back to finish the last 6 hours"),
    (dict(earned=60), 3500, "Check for a missing graduation application"),
    (dict(earned=18, plans_transfer=True), 3500, "Help with the university application"),
    (dict(earned=12, plans_transfer=True), 3500, None),
    (dict(plan=None, earned=12, high_school_student=True, dual_credit_hours=12), 3500, None),
])
def test_radar_value_and_next_step(student, value, step):
    entry = one(**student)
    assert (entry["value"], entry["next_step"]) == (value, step)
    assert entry["on_course"] is (step is None)


@pytest.mark.parametrize("student", [
    dict(earned=42),  # more than 15 hours to go
    dict(plan=4, earned=21),  # not a credential of value
    dict(earned=6, plans_transfer=True),
    dict(earned=57, transferred_on=date(2027, 1, 10)),
    dict(earned=20, plans_transfer=True, dual_credit_hours=15),  # 15 of these already counted as dual credit
    dict(plan=None, earned=15, high_school_student=True, dual_credit_hours=15),
])
def test_radar_leaves_out(student):
    assert one(**student) is None


@pytest.mark.parametrize("plan,earned,dates,counted", [
    (1, 57, [date(2024, 5, 1)], False),
    (1, 57, [date(2021, 5, 1)], True),
    (3, 27, [date(2024, 5, 1)], True),  # two Level 1 certificates count in five years
    (3, 27, [date(2024, 5, 1), date(2025, 5, 1)], False),
])
def test_radar_five_year_limit(plan, earned, dates, counted):
    c = College()
    n = c.student(plan=plan, earned=earned)
    for i, day in enumerate(dates):
        c.add("credential_earned", id=i, learner_record_id=n, study_plan_id=plan, conferred_on=day)
    assert bool(radar_of(c)["students"]) is counted


def test_radar_totals_count_each_student_once_and_keep_need_private():
    c = College()
    c.student(earned=57, plans_transfer=True, born=date(1990, 1, 1))  # a degree and a transfer: counted once
    c.student(plan=2, earned=57, hold="Missing transcript")
    c.add("aid_award", id=1, learner_record_id=2, fund="Pell Grant", aid_year=2027)
    radar = radar_of(c)
    assert radar["totals"] == {"all": {"students": 2, "value": 8000}, "needs_step": {"students": 1, "value": 4500},
                               "on_course": {"students": 1, "value": 3500}}
    assert radar["extra_weight_students"] == 2
    assert "pell" not in str(radar["students"]).lower()


@pytest.fixture
def users():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.exec(delete(User))
        for role in ("faculty", "advisor", "dean", "exec", "admin", "student"):
            flag = {} if role == "student" else {f"is_{role}": True}
            s.add(User(email=f"{role}@example.edu", password_hash="x", full_name=role, **flag))
        s.commit()


def get(path, role):
    token = create_access_token({"sub": f"{role}@example.edu"})
    return client.get(path, headers={"Authorization": f"Bearer {token}"})


@pytest.mark.parametrize("path", ["/api/dean/brief", "/api/dean/brief/holds-registration/students", "/api/dean/funding-radar"])
def test_only_leaders_can_read(users, path):
    assert client.get(path).status_code == 401
    for role in ("student", "faculty", "advisor"):
        assert get(path, role).status_code == 403
    for role in ("dean", "exec", "admin"):
        assert get(path, role).status_code == 200


def test_without_a_campus_database_everything_is_marked_sample(users):
    brief = get("/api/dean/brief", "dean").json()
    assert brief["data_source"] == get("/api/dean/funding-radar", "dean").json()["data_source"] == "sample"
    assert {a["kind"] for a in brief["attention"]} == {"withdrawals", "attendance", "holds", "not-registered", "low-gpa"}
    assert "Sample Student" not in str(brief)  # names only come from the students call
    for a in brief["attention"]:
        students = get(f"/api/dean/brief/{a['id']}/students", "dean").json()
        assert len(students) == a["student_count"]
        assert all(s["name"].startswith("Sample Student") for s in students)


def test_a_failed_campus_database_never_falls_back_to_samples(users, monkeypatch):
    monkeypatch.setenv("CAMPUS_DATABASE_URL", f"sqlite:///{_db.parent / 'empty.db'}")
    assert get("/api/dean/brief", "dean").status_code == 503
    assert get("/api/dean/funding-radar", "dean").status_code == 503
    with Session(engine) as s:
        text, source = facts.staff_facts(s)
    assert "could not be read" in text and source == ""


def test_chat_facts_use_one_source_and_no_names(users):
    with Session(engine) as s:
        s.exec(delete(User).where(User.email == "student@example.edu"))
        s.commit()
        text, source = facts.staff_facts(s)
        assert "SAMPLE" in text and source.startswith("Sample data")
        assert "Sample Student" not in text
        assert "have a hold to clear" in text and "left before finishing" in text
        s.add(User(email="real@example.edu", password_hash="x", full_name="Real", major="Nursing", gpa=2.1))
        s.commit()
        text, source = facts.staff_facts(s)
    assert "SAMPLE" not in text and "funding" not in text.lower() and source.startswith("Student accounts")


def test_campus_tables_never_reach_the_app_database():
    assert not set(t.metadata.tables) & set(SQLModel.metadata.tables)


def test_sample_counts_do_not_depend_on_the_day():
    def shape(day):
        rows = sample.build(day)
        return {k: len(v) for k, v in rows.items() if k != "attendance"}
    assert shape(date(2027, 1, 2)) == shape(date(2028, 2, 29)) == shape(date(2027, 7, 14))


def test_loader_refuses_the_main_database():
    main = "postgresql://u:p@ep-x-pooler.example.com/app?sslmode=require"
    assert same_database("postgresql://other:q@ep-x.example.com:5432/app", main)
    assert not same_database("postgresql://u:p@ep-x.example.com/campus", main)
    with pytest.raises(SystemExit):
        load(main, main)


@pytest.mark.skipif(not os.getenv("CAMPUS_TEST_DATABASE_URL"), reason="needs an empty PostgreSQL database")
def test_loader_on_postgresql():
    url = os.environ["CAMPUS_TEST_DATABASE_URL"]
    load(url)
    load(url)
    pg = create_engine(url)
    with pg.connect() as conn:
        brief, radar = build_brief(conn), build_radar(conn)
    assert brief["data_source"] == "sample" and brief["attention"] and radar["students"]
    with pg.begin() as conn:
        conn.execute(t.load_run.update().values(kind="college"))
    try:
        with pytest.raises(SystemExit):
            load(url)
    finally:
        with pg.begin() as conn:
            t.metadata.drop_all(conn)
