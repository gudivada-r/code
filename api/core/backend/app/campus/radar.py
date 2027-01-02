"""Texas funding radar: students one step from an outcome the state pays the college for.

Values are the state's standard rate for one outcome. They leave out the extra weights and any
state adjustment, and say what an outcome pays, not that Aura or the college will get it.
"""
from datetime import date
from typing import List, Optional

from sqlalchemy.engine import Connection

from app.campus import texas_funding as tx
from app.campus.alerts import count
from app.campus.records import Campus, Learner, read_campus

CLOSE_HOURS = 15  # about one full-time term
NEAR_HOURS = 6  # one or two classes short of the 15 a transfer or dual credit outcome needs

GROUPS = {
    "credential": "Finish a degree or certificate",
    "transfer": "Transfer to a university",
    "dual_credit": "Reach 15 hours of dual credit",
}


def _years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # February 29
        return day.replace(year=day.year - years, day=28)


def _already_paid(s: Learner, credential: str, as_of: date) -> bool:
    since = _years_before(as_of, tx.REPEAT_YEARS)
    earned = sum(1 for c in s.credentials if c["credential"] == credential and c["on"] > since)
    return earned >= tx.REPEAT_LIMIT.get(credential, 1)


def _next_step(s: Learner, left: int, in_progress: int) -> Optional[str]:
    """What is still in the way, or None when the student is on course."""
    if not s.enrolled:
        return f"Invite back to finish the last {count(left, 'hour', 'hours')}"
    if s.holds:
        return f"Clear the hold: {s.holds[0]['type'].lower()}"
    after = left - in_progress
    if after <= 0:
        return None
    if not s.registered_next:
        return f"Register for the last {count(after, 'hour', 'hours')}"
    if s.hours_next < after:
        return f"Add {count(after - s.hours_next, 'more hour', 'more hours')} next term"
    return None


def _entry(s: Learner, kind: str, outcome: str, value: int, left: int, reason: str, step: Optional[str]) -> dict:
    return {"name": s.name, "campus_id": s.campus_id, "program": s.program, "kind": kind, "outcome": outcome,
            "value": value, "hours_left": left, "reason": reason, "next_step": step, "on_course": step is None}


def _credential(s: Learner, c: Campus) -> Optional[dict]:
    close = [p for p in s.plans if p["credential_of_value"] and p["hours_left"] <= CLOSE_HOURS
             and not _already_paid(s, p["credential"], c.as_of)]
    if not close:
        return None
    plan = min(close, key=lambda p: (p["hours_left"], -tx.credential_rate(p["credential"], p["high_demand"])))
    left, doing = plan["hours_left"], plan["hours_in_progress"]
    if left == 0:
        reason, step = "Has all the hours, but no credential is recorded", "Check for a missing graduation application"
    else:
        reason = f"{count(left, 'hour', 'hours')} left"
        if s.enrolled:
            reason += ", all in this term's classes" if doing >= left else f", {doing} of them in this term's classes"
        else:
            reason += ", not enrolled this term"
        step = _next_step(s, left, doing)
    entry = _entry(s, "credential", tx.LABELS[plan["credential"]] + (", high-demand field" if plan["high_demand"] else ""),
                   tx.credential_rate(plan["credential"], plan["high_demand"]), left, reason, step)
    return {**entry, "program": plan["name"]}


def _transfer(s: Learner) -> Optional[dict]:
    if not (s.plans_transfer and s.enrolled):
        return None
    # Hours the state already counted for a dual credit outcome can't count again for a transfer
    hours = s.hours_earned - (s.dual_credit_hours if s.dual_credit_hours >= tx.OUTCOME_HOURS else 0)
    left = max(tx.OUTCOME_HOURS - hours, 0)
    if left > NEAR_HOURS:
        return None
    if left == 0:
        reason = f"Plans to transfer and has {hours} hours. It counts once they enroll at a university"
        step = (f"Clear the hold: {s.holds[0]['type'].lower()}" if s.holds else "Help with the university application")
    else:
        reason = f"Plans to transfer, and is {count(left, 'hour', 'hours')} short of the 15 that count, with {s.hours_now} in progress"
        step = _next_step(s, left, s.hours_now)
    return _entry(s, "transfer", "University transfer", tx.TRANSFER_RATE, left, reason, step)


def _dual_credit(s: Learner) -> Optional[dict]:
    left = tx.OUTCOME_HOURS - s.dual_credit_hours
    if not (s.high_school and s.enrolled and 0 < left <= NEAR_HOURS):
        return None
    return _entry(s, "dual_credit", "15 dual credit hours", tx.DUAL_CREDIT_RATE, left,
                  f"Has {s.dual_credit_hours} of 15 dual credit hours, and {s.hours_now} in progress",
                  _next_step(s, left, s.hours_now))


def _has_extra_weight(s: Learner, as_of: date) -> bool:
    september = date(as_of.year if as_of.month >= 9 else as_of.year - 1, 9, 1)
    adult = bool(s.birth_date) and s.birth_date <= _years_before(september, 25)
    return s.has_pell or s.college_ready is False or adult


def build_radar(conn: Connection) -> dict:
    campus = read_campus(conn)
    students: List[dict] = []
    weighted = 0
    for s in campus.learners.values():
        if s.transferred:
            continue
        # One outcome per student, the nearest first, so the totals never count anyone twice
        entry = _dual_credit(s) if s.high_school else (_credential(s, campus) or _transfer(s))
        if entry:
            students.append(entry)
            weighted += _has_extra_weight(s, campus.as_of)
    students.sort(key=lambda e: (e["on_course"], e["kind"] == "transfer", e["hours_left"], -e["value"], e["campus_id"]))

    def total(items):
        items = list(items)
        return {"students": len(items), "value": sum(e["value"] for e in items)}

    return {
        "data_source": "sample" if campus.is_sample else "college",
        "institution_name": campus.name,
        "as_of": campus.as_of.isoformat(),
        "totals": {
            "all": total(students),
            "needs_step": total(e for e in students if not e["on_course"]),
            "on_course": total(e for e in students if e["on_course"]),
        },
        "groups": [{"kind": k, "label": label, **total(e for e in students if e["kind"] == k)} for k, label in GROUPS.items()],
        "students": students,
        # A total only: financial need and readiness are not shown for one student
        "extra_weight_students": weighted,
        "weights_text": tx.WEIGHTS_TEXT,
        "rates": tx.rate_table(),
        "source": tx.SOURCE,
    }
