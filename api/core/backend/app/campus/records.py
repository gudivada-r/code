"""Reads the campus tables once per request into the shape the alerts and the radar both need."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.engine import Connection

from app.campus import tables as t


@dataclass
class Learner:
    id: int
    name: str
    campus_id: str
    gpa: Optional[float]
    hours_earned: int
    high_school: bool
    dual_credit_hours: int
    college_ready: Optional[bool]
    plans_transfer: bool
    transferred: bool
    birth_date: Optional[date]
    has_pell: bool = False
    plans: List[dict] = field(default_factory=list)
    holds: List[dict] = field(default_factory=list)  # active and blocking registration
    hours_now: int = 0
    hours_next: int = 0
    credentials: List[dict] = field(default_factory=list)

    @property
    def enrolled(self) -> bool:
        return self.hours_now > 0

    @property
    def registered_next(self) -> bool:
        return self.hours_next > 0

    @property
    def finishing(self) -> bool:
        return any(p["hours_left"] <= p["hours_in_progress"] for p in self.plans)

    @property
    def program(self) -> str:
        if self.plans:
            return self.plans[0]["name"]
        return "Dual credit" if self.high_school else "No program listed"


@dataclass
class Campus:
    is_sample: bool
    name: str
    as_of: date
    now: dict
    last: Optional[dict]
    next: Optional[dict]
    learners: Dict[int, Learner]


def read_campus(conn: Connection) -> Campus:
    load = conn.execute(select(t.load_run)).mappings().one()
    as_of = load["as_of"]
    periods = [dict(p) for p in conn.execute(select(t.academic_period).order_by(t.academic_period.c.starts_on)).mappings()]
    # Between terms, the one that most recently started still counts as "now"
    started = [p for p in periods if p["starts_on"] <= as_of]
    if not started:
        raise ValueError("No term has started yet in the campus records")
    now, last = started[-1], started[-2] if len(started) > 1 else None
    following = next((p for p in periods if p["starts_on"] > as_of), None)

    lr = t.learner_record.c
    learners = {
        r.id: Learner(
            r.id, r.display_name, r.campus_id, float(r.gpa) if r.gpa is not None else None, r.hours_earned,
            r.high_school_student, r.dual_credit_hours, r.college_ready, r.plans_transfer,
            bool(r.transferred_on), r.birth_date,
        )
        for r in conn.execute(select(
            lr.id, t.person.c.display_name, lr.campus_id, lr.gpa, lr.hours_earned, lr.high_school_student,
            lr.dual_credit_hours, lr.college_ready, lr.plans_transfer, lr.transferred_on, t.person.c.birth_date,
        ).join_from(t.learner_record, t.person))
    }
    for r in conn.execute(select(t.degree_progress, t.study_plan).join_from(t.degree_progress, t.study_plan)
                          .order_by(t.study_plan.c.id)).mappings():
        learners[r["learner_record_id"]].plans.append({
            "id": r["study_plan_id"], "name": r["name"], "credential": r["credential"],
            "high_demand": r["high_demand"], "credential_of_value": r["credential_of_value"],
            "hours_left": max(r["hours_required"] - r["hours_applied"], 0), "hours_in_progress": r["hours_in_progress"],
        })
    for r in conn.execute(select(t.hold).where(
        t.hold.c.blocks_registration, t.hold.c.placed_on <= as_of,
        t.hold.c.released_on.is_(None) | (t.hold.c.released_on > as_of),
    ).order_by(t.hold.c.id)).mappings():
        learners[r["learner_record_id"]].holds.append(
            {"type": r["type"], "amount": float(r["amount"]) if r["amount"] is not None else None})
    for (learner_id,) in conn.execute(select(t.aid_award.c.learner_record_id).where(t.aid_award.c.fund == "Pell Grant")):
        learners[learner_id].has_pell = True
    for r in conn.execute(select(t.credential_earned.c.learner_record_id, t.credential_earned.c.conferred_on,
                                 t.study_plan.c.credential).join_from(t.credential_earned, t.study_plan)):
        learners[r.learner_record_id].credentials.append({"credential": r.credential, "on": r.conferred_on})
    ce, cs = t.class_enrollment.c, t.class_section.c
    for period, attr in ((now, "hours_now"), (following, "hours_next")):
        if period:
            for learner_id, hours in conn.execute(
                select(ce.learner_record_id, func.sum(ce.hours)).join_from(t.class_enrollment, t.class_section)
                .where(cs.academic_period_id == period["id"], ce.status != "withdrawn").group_by(ce.learner_record_id)
            ):
                setattr(learners[learner_id], attr, int(hours))
    return Campus(load["kind"] != "college", load["institution_name"], as_of, now, last, following, learners)


def by_course(conn: Connection, period_id: int) -> Dict[int, dict]:
    """Every enrollment in a term, grouped by course."""
    groups: Dict[int, dict] = defaultdict(lambda: {"rows": []})
    for r in conn.execute(
        select(t.course.c.id, t.course.c.code, t.course.c.title, t.class_enrollment.c.id.label("enrollment_id"),
               t.class_enrollment.c.learner_record_id, t.class_enrollment.c.status, t.class_enrollment.c.status_date)
        .select_from(t.class_enrollment.join(t.class_section).join(t.course))
        .where(t.class_section.c.academic_period_id == period_id)
    ):
        groups[r.id]["code"], groups[r.id]["title"] = r.code, r.title
        groups[r.id]["rows"].append(r)
    return groups
