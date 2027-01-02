"""Column matching and file loading for college imports. Made-up data, no network.

Run: pytest tests/test_file_import.py
The full load needs PostgreSQL. Point TEST_DATABASE_URL at an empty local one to include it.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

_db = Path(tempfile.mkdtemp()) / "import.db"
os.environ.update(
    SECRET_KEY="local-test-only-secret-key-32-bytes!",
    DATABASE_URL=f"sqlite:///{_db}",
    SUPABASE_URL="",
    SUPABASE_KEY="",
    GOOGLE_API_KEY="",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api" / "core"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

import index  # noqa: E402
from app.auth import get_current_user  # noqa: E402
from app.integrations import column_matching as cm  # noqa: E402
from app.integrations import file_loading as fl  # noqa: E402
from app.integrations import onboarding  # noqa: E402
from app.models import User  # noqa: E402

PROFILE = cm.TABLES["mod01_student_profiles"]
COLUMNS = ["Student_UID", "CUM_GPA_EARNED", "major", "Shoe Size"]
ROWS = [{"Student_UID": "STU-77", "CUM_GPA_EARNED": "3.91", "major": "Welding", "Shoe Size": "9"}]


def suggest(monkeypatch, answer):
    def fake(prompt, key):
        if isinstance(answer, Exception):
            raise answer
        return {"matches": answer}
    monkeypatch.setattr(cm, "ask_gemini", fake)
    result = cm.suggest_mappings("mod01_student_profiles", PROFILE, COLUMNS, ROWS, "key")
    return result, {m["source"]: m["target"] for m in result["mappings"]}


def test_ai_answer_is_used_and_checked(monkeypatch):
    result, targets = suggest(monkeypatch, [
        {"column": "Student_UID", "field": "user_id", "confidence": 95},
        {"column": "CUM_GPA_EARNED", "field": "gpa", "confidence": 88},
        {"column": "Shoe Size", "field": "password_hash", "confidence": 99},  # not a field
        {"column": "Invented", "field": "program_id", "confidence": 99},  # not a column
        "junk",
    ])
    assert result["engine"] == "ai" and result["notice"] is None
    assert targets == {"Student_UID": "user_id", "CUM_GPA_EARNED": "gpa", "major": "major", "Shoe Size": None}


def test_one_field_is_never_matched_twice(monkeypatch):
    _, targets = suggest(monkeypatch, [
        {"column": "Student_UID", "field": "gpa", "confidence": 60},
        {"column": "CUM_GPA_EARNED", "field": "gpa", "confidence": 90},
        {"column": "Shoe Size", "field": "major", "confidence": 99},  # loses to the exact name
    ])
    assert targets == {"Student_UID": None, "CUM_GPA_EARNED": "gpa", "major": "major", "Shoe Size": None}


def test_falls_back_to_names_and_says_so(monkeypatch):
    result, targets = suggest(monkeypatch, RuntimeError("down"))
    assert result["engine"] == "names" and "could not be reached" in result["notice"]
    assert targets["Student_UID"] == "user_id" and targets["CUM_GPA_EARNED"] is None


def test_student_values_are_not_sent_to_the_ai():
    rows = [{"Name": "Zelda Quark", "Mail": "zelda@x.edu", "ID": "STU-4471", "GPA": "3.917", "Born": "2001-02-03"}]
    prompt = cm.build_prompt("mod00_users", cm.TABLES["mod00_users"], list(rows[0]), rows)
    for value in rows[0].values():
        assert value not in prompt
    assert "email addresses" in prompt


def test_reads_awkward_csv_files():
    columns, rows = fl.read_csv(b"\xef\xbb\xbfID;Name;;Name\r\n1;Ann;x;y\r\n;;;\r\n2;Bo\r\n")
    assert columns == ["ID", "Name", "Column 3", "Name (2)"]
    assert [r["Name"] for _, r in rows] == ["Ann", "Bo"]


def test_converts_values_and_reports_problems():
    gpa, grad = (next(f for f in PROFILE if f.name == n) for n in ("gpa", "expected_graduation"))
    assert fl.convert(gpa, "N/A", "s") is None
    assert fl.convert(gpa, " 3.5 ", "s") == "3.5"
    assert fl.convert(grad, "05/15/2027", "s") == "2027-05-15"
    for bad in ("35.0", "abc"):
        with pytest.raises(ValueError):
            fl.convert(gpa, bad, "s")
    assert fl.stable_id("a", "person", "STU-1") == fl.stable_id("a", "person", "stu-1")
    assert fl.stable_id("a", "person", "STU-1") != fl.stable_id("b", "person", "STU-1")


@pytest.fixture
def client(request):
    admin = getattr(request, "param", True)
    index.app.dependency_overrides[get_current_user] = lambda: User(email="t@x.edu", password_hash="x", is_admin=admin)
    yield TestClient(index.app)
    index.app.dependency_overrides.clear()


def post(client, path, table, csv_text, schema="demo_ednex", **extra):
    return client.post(f"/api/integration/{path}", data={"schema_name": schema, "table_name": table, **extra},
                       files={"csv_file": ("f.csv", csv_text.encode(), "text/csv")})


@pytest.mark.parametrize("client", [False], indirect=True)
def test_only_admins_can_import(client):
    for path in ("map-columns", "ingest"):
        assert post(client, path, "mod00_users", "id\n1\n", mappings_json="{}").status_code == 403


def test_other_tables_and_schemas_are_refused(client):
    assert post(client, "map-columns", "user", "id\n1\n").status_code == 400
    assert post(client, "map-columns", "mod00_users", "id\n1\n", schema='public"; --').status_code == 400


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")
def test_full_load(client, monkeypatch):
    pg = create_engine(os.environ["TEST_DATABASE_URL"])
    assert pg.url.host in (None, "", "localhost", "127.0.0.1"), "refusing to run against a remote database"
    monkeypatch.setattr(onboarding, "engine", pg)
    monkeypatch.setattr(onboarding, "get_gemini_api_key", lambda session: None)
    with pg.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS test_college_ednex CASCADE"))
    schema = client.post("/api/integration/onboard", json={"institution_name": "Test College"}).json()["schema_name"]
    assert schema == "test_college_ednex"
    assert client.get("/api/integration/institutions").json()["schemas"].count(schema) == 1

    def load(table, csv_text, create=()):
        found = post(client, "map-columns", table, csv_text, schema).json()
        mapping = {m["source"]: m["target"] for m in found["mappings"]} | {c: c for c in create}
        return post(client, "ingest", table, csv_text, schema, mappings_json=json.dumps(mapping),
                    create_columns_json=json.dumps(list(create)))

    people = "Student_ID,Given_Name,Surname,Contact_Email\nSTU-1,Ann,Lee,ann@x.edu\nSTU-2,Bo,Ray,bo@x.edu\n"
    profiles = "Student_ID,GPA,Program,Home Town\nSTU-1,3.5,Nursing,Waco\nSTU-2,N/A,Welding,Hutto\n"

    early = load("mod01_student_profiles", profiles)
    assert early.status_code == 400 and "not loaded yet" in early.json()["detail"]
    assert load("mod00_users", people).json()["rows_ingested"] == 2
    assert "already loaded" in load("mod00_users", people).json()["detail"]
    bad = load("mod01_student_profiles", profiles.replace("3.5", "high"))
    assert "Line 2: GPA is not a number" in bad.json()["detail"]
    assert load("mod01_student_profiles", profiles, create=["Home Town"]).json()["rows_ingested"] == 2

    assert load("mod04_courses", "Course ID,Course,Title,Units\n9,MATH 1314,College Algebra,3\n").status_code == 200
    assert load("mod04_sections", "CRN,Course ID,Semester\n555,9,Fall 2026\n").status_code == 200
    assert load("mod04_enrollments", "Student ID,CRN,Grade,Status\nSTU-1,555,B,Enrolled\n").status_code == 200

    with pg.connect() as conn:
        rows = conn.execute(text(
            f"SELECT u.first_name, p.gpa, p.major, p.home_town, u.metadata->'source_ids'->>'id', c.code, e.status "
            f"FROM {schema}.mod00_users u JOIN {schema}.mod01_student_profiles p ON p.user_id = u.id "
            f"LEFT JOIN {schema}.mod04_enrollments e ON e.student_id = u.id "
            f"LEFT JOIN {schema}.mod04_sections s ON s.id = e.section_id "
            f"LEFT JOIN {schema}.mod04_courses c ON c.id = s.course_id ORDER BY 1")).all()
    assert [tuple(r) for r in rows] == [
        ("Ann", pytest.approx(3.5), "Nursing", "Waco", "STU-1", "MATH 1314", "active"),
        ("Bo", None, "Welding", "Hutto", "STU-2", None, None),
    ]
