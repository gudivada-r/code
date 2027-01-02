"""Flashcards, lecture notes and syllabus reader. Throwaway SQLite file, Gemini faked.

Run: pytest tests/test_study_tools.py
"""
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import pytest

_db = Path(tempfile.mkdtemp()) / "study.db"
os.environ.update(
    SECRET_KEY="local-test-only-secret-key-32-bytes!",
    DATABASE_URL=f"sqlite:///{_db}",
    SUPABASE_URL="",
    SUPABASE_KEY="",
    GOOGLE_API_KEY="fake",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api" / "core"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlmodel import Session, SQLModel, select  # noqa: E402

import index  # noqa: E402
from app import study_tools  # noqa: E402
from app.auth import create_access_token, engine  # noqa: E402
from app.models import CalendarEvent, Course, User  # noqa: E402

assert engine.url.get_backend_name() == "sqlite", "refusing to run against a real database"
event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))  # as strict as Postgres
engine.dispose()
client = TestClient(index.app)


class Reply:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body, headers or {}

    def json(self):
        return self._body


def answer(data, finish="STOP"):
    return Reply(body={"candidates": [{"finishReason": finish, "content": {"parts": [{"text": json.dumps(data)}]}}]})


@pytest.fixture(autouse=True)
def fresh_db():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        for name in ("ana", "ben"):
            s.add(User(email=f"{name}@example.edu", password_hash="x", full_name=name))
        s.commit()
        s.add(Course(user_id=1, name="Geology", code="GEO101", grade="A", credits=3))
        s.commit()


@pytest.fixture
def gemini(monkeypatch):
    """Queue replies with gemini(...). Sent requests are kept in gemini.sent."""
    replies, sent = [], []

    def post(url, **kw):
        sent.append({"url": url, **kw})
        return replies.pop(0)

    monkeypatch.setattr(study_tools.requests, "post", post)
    queue = lambda *r: replies.extend(r)  # noqa: E731
    queue.sent = sent
    return queue


def auth(name="ana"):
    return {"Authorization": "Bearer " + create_access_token({"sub": f"{name}@example.edu"})}


SYLLABUS = {"events": [
    {"title": "Final", "date": "2027-05-10", "type": "exam", "source_text": "Final May 10", "year_assumed": False},
    {"title": "Essay", "date": "2027-02-01", "type": "assignment", "source_text": "Essay Feb 1", "year_assumed": False},
    {"title": "Essay", "date": "2027-02-01", "type": "assignment", "source_text": "Essay Feb 1", "year_assumed": False},
    {"title": "Quiz 2", "date": None, "type": "quiz", "source_text": "Week 5", "year_assumed": False},
]}


def scan(name="s.pdf", data=b"%PDF-1", mime="application/pdf"):
    return client.post("/api/ai/parse-syllabus", headers=auth(), files={"file": (name, data, mime)})


@pytest.mark.parametrize("path", ["/api/ai/parse-syllabus", "/api/ai/transcribe", "/api/ai/flashcards", "/api/ai/uploads"])
def test_sign_in_needed(path):
    assert client.post(path, json={}).status_code == 401


def test_syllabus_sends_the_file_and_sorts_dates(gemini):
    gemini(answer(SYLLABUS))
    data = scan().json()
    assert [(e["title"], e["date"]) for e in data["events"]] == [("Essay", "2027-02-01"), ("Final", "2027-05-10")]
    assert [u["title"] for u in data["undated"]] == ["Quiz 2"]
    part = gemini.sent[0]["json"]["contents"][0]["parts"][1]
    assert part["inlineData"]["mimeType"] == "application/pdf" and part["inlineData"]["data"]
    assert "key=" not in gemini.sent[0]["url"]
    with Session(engine) as s:
        assert s.exec(select(CalendarEvent)).all() == []


def test_word_file_keeps_table_rows_together(gemini):
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    cell = "<w:tc><w:p><w:r><w:t>{}</w:t></w:r></w:p></w:tc>"
    xml = f"<w:document {w}><w:body><w:p><w:r><w:t>Geology</w:t></w:r></w:p><w:tbl><w:tr>{cell.format('Feb 1')}{cell.format('Essay')}</w:tr></w:tbl></w:body></w:document>"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    gemini(answer(SYLLABUS))
    assert scan("s.docx", buf.getvalue(), study_tools.DOCX).status_code == 200
    assert "Geology\nFeb 1 | Essay" in gemini.sent[0]["json"]["contents"][0]["parts"][1]["text"]


def test_failures_are_errors_not_examples(gemini, monkeypatch):
    monkeypatch.setattr(study_tools.time, "sleep", lambda s: None)
    gemini(Reply(503), Reply(500), Reply(503))
    assert scan().status_code == 502
    gemini(answer({"events": []}))
    assert scan().status_code == 422
    assert scan(data=b"").status_code == 422
    assert scan("s.exe", b"MZ", "application/x-msdownload").status_code == 415
    gemini(answer([]))
    assert client.post("/api/ai/flashcards", headers=auth(), json={"note_content": "zzqx"}).status_code == 422


def test_second_model_is_used_when_the_first_is_busy(gemini):
    gemini(Reply(503), answer([{"front": "Q", "back": "A"}]))
    res = client.post("/api/ai/flashcards", headers=auth(), json={"note_content": "n" * 150})
    assert res.json()["source"] == "notes" and len(gemini.sent) == 2


def test_flashcards_use_all_of_the_notes(gemini):
    gemini(answer([{"front": "Q", "back": "A"}]))
    client.post("/api/ai/flashcards", headers=auth(), json={"note_content": "a " * 20_000 + "LAST FACT"})
    assert "LAST FACT" in gemini.sent[0]["json"]["contents"][0]["parts"][0]["text"]


def test_topic_cards_say_so(gemini):
    gemini(answer([{"front": "Q", "back": "A"}]))
    res = client.post("/api/ai/flashcards", headers=auth(), json={"course_name": "Geology", "topic": "Faults"})
    assert res.json()["source"] == "topic"


def test_recording_is_sent(gemini):
    gemini(heard(("00:00", "Hello"), seconds=5))
    res = client.post("/api/ai/transcribe", headers=auth(), data={"language": "Spanish"},
                      files={"file": ("r.webm", b"sound", "audio/webm;codecs=opus")})
    assert res.json()["transcript"] == "Hello"
    text, audio = gemini.sent[0]["json"]["contents"][0]["parts"]
    assert "Spanish" in text["text"]
    assert audio["inlineData"] == {"mimeType": "audio/webm", "data": "c291bmQ="}


def test_recordings_never_go_to_the_model_that_invents_speech(gemini, monkeypatch):
    monkeypatch.setattr(study_tools.time, "sleep", lambda s: None)
    gemini(*[Reply(429)] * 4)
    res = client.post("/api/ai/transcribe", headers=auth(), files={"file": ("r.webm", b"sound", "audio/webm")})
    assert res.status_code == 502
    assert all("flash-lite" in r["url"] for r in gemini.sent)


def test_too_long_a_recording_is_refused_not_cut_short(gemini):
    gemini(heard(("00:00", "Only the start"), seconds=53 * 60))
    assert transcribe().status_code == 413


def heard(*lines, seconds=60, speech=True):
    reply = answer({"sounds_heard": "x", "has_speech": speech, "lines": [{"start": a, "text": b} for a, b in lines]})
    reply._body["usageMetadata"] = {"promptTokensDetails": [{"modality": "AUDIO", "tokenCount": 25 * seconds}]}
    return reply


def transcribe():
    return client.post("/api/ai/transcribe", headers=auth(), files={"file": ("r.webm", b"sound", "audio/webm")})


def test_silence_gives_no_words(gemini):
    gemini(heard(("00:00", "Made up"), speech=False))
    assert transcribe().json() == {"transcript": "", "may_be_incomplete": False}


def test_a_transcript_that_stops_early_is_retried_then_flagged(gemini):
    gemini(heard(("00:00", "Start"), seconds=240), heard(("00:00", "Start"), ("03:50", "end"), seconds=240))
    assert transcribe().json() == {"transcript": "Start end", "may_be_incomplete": False}
    gemini(heard(("00:00", "Start"), ("01:00", "more"), seconds=240), heard(("00:00", "Start"), seconds=240))
    assert transcribe().json() == {"transcript": "Start more", "may_be_incomplete": True}


def test_summary_of_a_transcript(gemini):
    gemini(answer({"summary": ["A"], "action_items": [], "keywords": [], "follow_up_questions": []}))
    assert client.post("/api/ai/lecture-summary", headers=auth(), json={"transcript": "Hello"}).json()["summary"] == ["A"]


def test_big_upload_belongs_to_one_student(gemini, monkeypatch):
    gemini(Reply(headers={"X-Goog-Upload-URL": "https://upload.example/once"}))
    start = client.post("/api/ai/uploads", headers=auth(), json={"kind": "audio", "size": 9_000_000, "mime_type": "audio/mp4"}).json()
    assert start["upload_url"] == "https://upload.example/once"
    gone = []
    monkeypatch.setattr(study_tools.requests, "get", lambda url, **k: Reply(body={"state": "ACTIVE", "sizeBytes": "9000000", "mimeType": "audio/mp4", "uri": "https://files/x"}))
    monkeypatch.setattr(study_tools.requests, "delete", lambda url, **k: gone.append(url))
    other = client.post("/api/ai/transcribe", headers=auth("ben"), data={"file_id": start["file_id"]})
    assert other.status_code == 404 and gone == []
    gemini(heard(("00:00", "Hello"), seconds=5))
    assert client.post("/api/ai/transcribe", headers=auth(), data={"file_id": start["file_id"]}).status_code == 200
    assert gone and gone[0].endswith(start["file_id"])


def test_confirmed_dates_are_saved_once():
    body = {"events": [{"title": "Essay", "date": "2027-02-01", "type": "assignment", "source_text": "Essay Feb 1"}],
            "course_id": 1, "syllabus_name": "s.pdf"}
    assert client.post("/api/calendar/events", headers=auth(), json=body).json()["added"] == 1
    assert client.post("/api/calendar/events", headers=auth(), json=body).json() == {"status": "success", "added": 0, "already_there": 1}
    saved = client.get("/api/calendar/events", headers=auth()).json()
    assert [(e["title"], e["event_date"][:10], e["course_id"]) for e in saved] == [("Essay", "2027-02-01", 1)]
    assert client.post("/api/calendar/events", headers=auth("ben"), json=body).status_code == 404


def test_same_syllabus_scanned_with_and_without_a_course():
    with Session(engine) as s:
        s.add(Course(user_id=1, name="Art", code="ART1", grade="A", credits=3))
        s.commit()
    event = {"title": "Midterm", "date": "2027-03-11", "type": "exam"}
    save = lambda **course: client.post("/api/calendar/events", headers=auth(), json={"events": [event], **course}).json()["added"]  # noqa: E731
    assert [save(), save(course_id=1), save(), save(course_id=2)] == [1, 0, 0, 1]
    assert sorted(e["course_id"] for e in client.get("/api/calendar/events", headers=auth()).json()) == [1, 2]


def test_saved_dates_do_not_block_deleting_a_course_or_account():
    body = {"events": [{"title": "Essay", "date": "2027-02-01", "type": "assignment"}], "course_id": 1}
    client.post("/api/calendar/events", headers=auth(), json=body)
    assert client.delete("/api/courses/1", headers=auth()).status_code == 200
    assert client.get("/api/calendar/events", headers=auth()).json() == []
    with Session(engine) as s:
        s.add(Course(user_id=1, name="Art", code="ART1", grade="A", credits=3))
        s.commit()
    client.post("/api/calendar/events", headers=auth(), json={**body, "course_id": 2})
    assert client.delete("/api/users/me", headers=auth()).status_code == 200
    with Session(engine) as s:
        assert s.exec(select(CalendarEvent)).all() == [] and s.exec(select(Course)).all() == []
