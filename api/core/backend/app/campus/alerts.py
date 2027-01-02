"""The dean's morning brief: what changed, why it matters and what to do next.

Each alert comes from one written rule, shown to the dean as `rule`. There is no hidden score.
"""
from collections import Counter
from datetime import timedelta
from typing import Dict, List

from sqlalchemy import case, func, select
from sqlalchemy.engine import Connection

from app.campus import tables as t
from app.campus.records import Campus, Learner, by_course, read_campus

LOW_GPA = 2.5
MIN_STUDENTS = 5  # smaller groups are noise, and could point to one person
ABSENT_DAYS = 14
LEVEL_ORDER = {"urgent": 0, "watch": 1, "info": 2}


def count(n: int, one: str = "student", many: str = "students") -> str:
    return f"{n:,} {one if n == 1 else many}"


def _in_days(day, as_of) -> str:
    left = (day - as_of).days
    return "today" if left == 0 else "tomorrow" if left == 1 else f"in {left} days"


def _student(learner: Learner, detail: str) -> dict:
    return {"name": learner.name, "campus_id": learner.campus_id, "program": learner.program, "detail": detail}


def _alert(kind, key, level, title, why, next_step, rule, students) -> dict:
    return {"id": f"{kind}-{key}", "kind": kind, "level": level, "title": title, "why": why, "next_step": next_step,
            "rule": rule, "student_count": len(students), "students": students}


def _withdrawals(conn: Connection, c: Campus) -> List[dict]:
    days_in = (c.as_of - c.now["starts_on"]).days
    before = by_course(conn, c.last["id"]) if c.last else {}
    alerts = []
    for course_id, group in by_course(conn, c.now["id"]).items():
        gone = [r for r in group["rows"] if r.status == "withdrawn" and r.status_date <= c.as_of]
        share = len(gone) / len(group["rows"])
        old_rows = before.get(course_id, {}).get("rows", [])
        cutoff = c.last["starts_on"] + timedelta(days=days_in) if c.last else None
        old = sum(1 for r in old_rows if r.status == "withdrawn" and r.status_date <= cutoff)
        old_share = old / len(old_rows) if old_rows else None
        if len(gone) < MIN_STUDENTS or share < .08 or (old_share is not None and share < old_share * 1.5):
            continue
        compare = (f"At the same point last term it was {old_share:.0%} ({old:,} of {len(old_rows):,})."
                   if old_share is not None else "There is no earlier term to compare with.")
        urgent = len(gone) >= 10 and old_share is not None and share >= old_share * 2
        alerts.append(_alert(
            "withdrawals", group["code"].replace(" ", "-"), "urgent" if urgent else "watch",
            f"{group['title']}: {count(len(gone))} withdrew this term",
            f"That is {share:.0%} of the {count(len(group['rows']))} who started {group['code']}. {compare}",
            "Ask the department chair what changed, and whether tutoring or a late-start class can help.",
            "Shown when at least 5 students and 8% of a course have withdrawn, and that is at least 1.5 times last "
            "term's share on the same day of the term.",
            [_student(c.learners[r.learner_record_id], f"Withdrew {r.status_date:%b} {r.status_date.day}") for r in gone]))
    return alerts


def _attendance(conn: Connection, c: Campus) -> List[dict]:
    since = c.as_of - timedelta(days=ABSENT_DAYS)
    a = t.attendance.c
    missed = {
        enrollment_id: meetings for enrollment_id, meetings, present in conn.execute(
            select(a.class_enrollment_id, func.count(), func.max(case((a.present, 1), else_=0)))
            .where(a.met_on >= since, a.met_on <= c.as_of).group_by(a.class_enrollment_id))
        if meetings >= 3 and not present
    }
    if not missed:
        return []
    deadline = c.now["withdraw_by"]
    alerts = []
    for group in by_course(conn, c.now["id"]).values():
        active = [r for r in group["rows"] if r.status == "enrolled"]
        absent = [r for r in active if r.enrollment_id in missed]
        share = len(absent) / len(active) if active else 0
        if len(absent) < MIN_STUDENTS or share < .05:
            continue
        soon = bool(deadline) and 0 <= (deadline - c.as_of).days <= 14
        timing = (f" The last day to withdraw is {_in_days(deadline, c.as_of)}, so there is still time to reach them."
                  if soon else "")
        alerts.append(_alert(
            "attendance", group["code"].replace(" ", "-"), "urgent" if share >= .1 and len(absent) >= 10 else "watch",
            f"{group['title']}: {count(len(absent))} missed two weeks of class",
            f"That is {share:.0%} of the {count(len(active))} still enrolled in {group['code']}.{timing}",
            "Ask the instructors to contact these students this week, and offer tutoring.",
            "Shown when at least 5 students and 5% of a course missed every meeting in the last 14 days, and the class met at "
            "least 3 times.",
            [_student(c.learners[r.learner_record_id], f"Missed the last {missed[r.enrollment_id]} meetings") for r in absent]))
    return alerts


HOLD_STEPS = {
    "Unpaid balance": "Ask the business office about a short payment plan, starting with the smallest balances.",
    "Missing transcript": "Ask the registrar to tell these students which transcripts are missing.",
    "Advising required": "Ask the advising office to add appointments before registration closes.",
}


def _registration_left(c: Campus):
    """Days until registration for the next term closes, or None when it is unknown or already over."""
    closes = c.next and c.next["registration_closes"]
    return (closes - c.as_of).days if closes and closes >= c.as_of else None


def _returning(c: Campus) -> List[Learner]:
    """Students expected back next term who have not registered."""
    return [s for s in c.learners.values()
            if s.enrolled and not s.high_school and not s.finishing and not s.registered_next]


def _closing(c: Campus) -> str:
    return f"Registration for {c.next['name'].lower() if c.is_sample else c.next['name']} closes " \
           f"{_in_days(c.next['registration_closes'], c.as_of)}."


def _holds(c: Campus) -> List[dict]:
    left = _registration_left(c)
    members = [s for s in _returning(c) if s.holds]
    if left is None or len(members) < MIN_STUDENTS:
        return []
    kinds = Counter(kind for s in members for kind in {h["type"] for h in s.holds}).most_common()
    owed = {s.id: sum(h["amount"] or 0 for h in s.holds) for s in members}
    small = sum(1 for v in owed.values() if 0 < v < 200)
    why = f"{_closing(c)} By type of hold: {', '.join(f'{k.lower()} {n:,}' for k, n in kinds[:4])}."
    if small:
        why += f" {small:,} of them owe less than $200."

    def detail(s: Learner) -> str:
        names = " and ".join(dict.fromkeys(h["type"] for h in s.holds))
        return f"{names}, ${owed[s.id]:,.0f}" if owed[s.id] else names

    return [_alert(
        "holds", "registration", "urgent" if left <= 14 and len(members) >= 10 else "watch",
        f"{count(len(members))} can't register because of a hold", why,
        HOLD_STEPS.get(kinds[0][0], "Ask the offices that placed the holds to contact these students."),
        "Shown when at least 5 current students have no classes next term and a hold that stops them registering.",
        [_student(s, detail(s)) for s in members])]


def _not_registered(c: Campus) -> List[dict]:
    left = _registration_left(c)
    members = _returning(c)
    if left is None or len(members) < MIN_STUDENTS:
        return []
    expected = sum(1 for s in c.learners.values() if s.enrolled and not s.high_school and not s.finishing)
    held = sum(1 for s in members if s.holds)
    name, most = Counter(s.program for s in members).most_common(1)[0]
    why = (f"{_closing(c)} That is {len(members) / expected:.0%} of the {count(expected)} expected back. "
           f"The largest group is {name} ({most:,}).")
    if held:
        why += f" {held:,} of them have a hold to clear first."
    return [_alert(
        "not-registered", "next-term", "urgent" if left <= 14 else "watch",
        f"{count(len(members), 'current student has', 'current students have')} not registered for next term", why,
        "Ask advisors to contact the students without a hold first, because they can register today.",
        "Shown when at least 5 students who are enrolled now, and won't finish this term, have no classes next term.",
        [_student(s, "Has a hold" if s.holds else "No hold, can register now") for s in members])]


def _low_gpa(c: Campus) -> List[dict]:
    groups: Dict[str, List[Learner]] = {}
    for s in c.learners.values():
        if s.enrolled and s.gpa is not None and not s.high_school:
            groups.setdefault(s.program, []).append(s)
    alerts = []
    for name, members in groups.items():
        low = [s for s in members if s.gpa < LOW_GPA]
        share = len(low) / len(members)
        if len(low) < MIN_STUDENTS or share < .15:
            continue
        average = sum(s.gpa for s in members) / len(members)
        alerts.append(_alert(
            "low-gpa", name.lower().replace(" ", "-"), "urgent" if share >= .25 else "watch",
            f"{name}: {count(len(low), 'student is', 'students are')} below a {LOW_GPA} GPA",
            f"That is {share:.0%} of the {count(len(members))} in this program with a recorded GPA. "
            f"The program average is {average:.2f}.",
            "Ask the advisors for this program to contact these students this week.",
            f"Shown when at least 5 students and 15% of a program are below a {LOW_GPA} GPA.",
            [_student(s, f"GPA {s.gpa:.2f}") for s in low]))
    return alerts


def build_alerts(conn: Connection, campus: Campus) -> List[dict]:
    alerts = (_withdrawals(conn, campus) + _attendance(conn, campus) + _holds(campus)
              + _not_registered(campus) + _low_gpa(campus))
    alerts.sort(key=lambda a: (LEVEL_ORDER[a["level"]], -a["student_count"], a["id"]))
    for a in alerts:
        a["students"].sort(key=lambda s: s["campus_id"])
    return alerts


def build_brief(conn: Connection) -> dict:
    """Totals and alerts without names. Names are only sent when a dean opens one alert."""
    campus = read_campus(conn)
    alerts = build_alerts(conn, campus)
    current = [s for s in campus.learners.values() if s.enrolled]
    gpas = [s.gpa for s in current if s.gpa is not None]
    return {
        "data_source": "sample" if campus.is_sample else "college",
        "institution_name": campus.name,
        "as_of": campus.as_of.isoformat(),
        "stats": {
            "students": len(current),
            "flagged": len({s["campus_id"] for a in alerts for s in a["students"]}),
            "average_gpa": round(sum(gpas) / len(gpas), 2) if gpas else None,
        },
        "attention": [{k: v for k, v in a.items() if k != "students"} for a in alerts],
    }


def alert_students(conn: Connection, alert_id: str) -> List[dict] | None:
    return next((a["students"] for a in build_alerts(conn, read_campus(conn)) if a["id"] == alert_id), None)
