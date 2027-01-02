"""Made-up college records, so the alerts and the radar can be shown before a college loads its own.

Every person is called "Sample Student" with a number. Dates are set around the day it is built.
"""
from datetime import date, datetime, timedelta
from random import Random
from typing import Dict, List

from app.campus import tables as t

LAST, NOW, NEXT = 1, 2, 3
DAYS_INTO_TERM = 63

PLANS = [
    # name, credential, hours, high demand, credential of value, share of students, low-GPA share
    ("General Studies", "associate", 60, False, True, 34, .10),
    ("Business", "associate", 60, False, True, 20, .11),
    ("Nursing", "associate", 60, True, True, 15, .21),
    ("Computer and IT", "associate", 60, True, True, 14, .09),
    ("Welding", "level1_cert", 30, True, True, 9, .08),
    ("Medical Assisting", "level1_cert", 30, False, True, 5, .09),
    ("Office Skills", "level1_cert", 24, False, False, 3, .09),
]
COURSES = [
    # code, title, sections, withdrawal share last term and this term, share now absent two weeks
    ("ENGL 1301", "Composition I", 8, .05, .05, .01),
    ("MATH 1314", "College Algebra", 8, .07, .08, .12),
    ("BIOL 2401", "Anatomy and Physiology I", 6, .06, .15, .03),
    ("HIST 1301", "United States History I", 7, .04, .04, .01),
    ("PSYC 2301", "General Psychology", 7, .04, .05, .01),
    ("GOVT 2305", "Federal Government", 6, .04, .03, .01),
    ("ACCT 2301", "Principles of Accounting I", 4, .07, .07, .07),
    ("COSC 1336", "Programming Fundamentals I", 4, .06, .11, .01),
    ("SPCH 1315", "Public Speaking", 5, .03, .03, .01),
    ("WLDG 1421", "Welding Fundamentals", 3, .03, .03, .01),
]


def build(as_of: date, seed: int = 2027) -> Dict[str, List[dict]]:
    rng = Random(seed)
    # Class days depend on the weekday, so attendance gets its own numbers and the rest never changes
    attendance_rng = Random(seed + 1)
    start = as_of - timedelta(days=DAYS_INTO_TERM)
    last_start = start - timedelta(days=140)
    rows: Dict[str, List[dict]] = {table.name: [] for table in t.metadata.sorted_tables}

    def add(table, **values):
        rows[table].append(values)
        return values.get("id")

    def chance(p):
        return rng.random() < p

    add("load_run", id=1, kind="sample", institution_name="Sample Community College", as_of=as_of,
        loaded_at=datetime.combine(as_of, datetime.min.time()))
    add("academic_period", id=LAST, name="Last term", starts_on=last_start, ends_on=last_start + timedelta(days=112),
        withdraw_by=last_start + timedelta(days=84), registration_closes=last_start - timedelta(days=3))
    add("academic_period", id=NOW, name="This term", starts_on=start, ends_on=start + timedelta(days=112),
        withdraw_by=as_of + timedelta(days=10), registration_closes=start - timedelta(days=3))
    add("academic_period", id=NEXT, name="Next term", starts_on=as_of + timedelta(days=70),
        ends_on=as_of + timedelta(days=182), withdraw_by=None, registration_closes=as_of + timedelta(days=12))

    for i, (name, credential, hours, demand, value, _, _) in enumerate(PLANS, 1):
        add("study_plan", id=i, name=name, credential=credential, hours_required=hours, high_demand=demand,
            credential_of_value=value)
    sections = {}
    for c, (code, title, count, *_rest) in enumerate(COURSES, 1):
        add("course", id=c, code=code, title=title)
        for period in (LAST, NOW, NEXT):
            sections[c, period] = [
                add("class_section", id=len(rows["class_section"]) + 1, course_id=c, academic_period_id=period)
                for _ in range(count)
            ]
    meetings = [as_of - timedelta(days=d) for d in range(1, 22) if (as_of - timedelta(days=d)).weekday() in (0, 2)]

    def enroll(learner, period, count):
        """Returns the hours the student is still taking."""
        kept = 0
        for c in rng.sample(range(1, len(COURSES) + 1), count):
            _, _, _, old, new, absent = COURSES[c - 1]
            begins = {LAST: last_start, NOW: start, NEXT: as_of - timedelta(days=rng.randint(1, 20))}[period]
            status, when = ("completed", last_start + timedelta(days=112)) if period == LAST else ("enrolled", begins)
            if period != NEXT and chance(old if period == LAST else new):
                status, when = "withdrawn", begins + timedelta(days=rng.randint(15, DAYS_INTO_TERM))
            row = add("class_enrollment", id=len(rows["class_enrollment"]) + 1, learner_record_id=learner,
                      class_section_id=rng.choice(sections[c, period]), status=status, status_date=when, hours=3)
            if status != "withdrawn":
                kept += 3
            if period == NOW and status == "enrolled":
                gone = attendance_rng.random() < absent
                for day in meetings:
                    recent = (as_of - day).days <= 14
                    add("attendance", class_enrollment_id=row, met_on=day, present=not (gone and recent) and (
                        # A student who is not "gone" always attended lately, so only planned absences raise an alert
                        day == meetings[0] or attendance_rng.random() < .9))
        return kept

    def student(n, plan, high_school=False, stopped=False):
        _, _, required, _, _, _, low = PLANS[plan - 1]
        age = rng.randint(16, 17) if high_school else (rng.randint(18, 24) if chance(.62) else rng.randint(25, 52))
        add("person", id=n, display_name=f"Sample Student {n:04d}", birth_date=as_of - timedelta(days=age * 365 + rng.randint(1, 360)))
        if high_school:
            earned = rng.choice([0, 3, 3, 6, 6, 6, 9, 9, 12, 12, 15, 18])
        elif stopped:
            earned = rng.randrange(int(required * .3), required, 3)
        else:
            earned = rng.randrange(0, required, 3)
        no_gpa = earned == 0 and chance(.5)
        gpa = None if no_gpa else round(rng.uniform(1.4, 2.49) if chance(low) else rng.uniform(2.5, 4.0), 2)
        add("learner_record", id=n, person_id=n, campus_id=f"S{100000 + n}", gpa=gpa, hours_earned=earned,
            high_school_student=high_school, dual_credit_hours=earned if high_school else (15 if chance(.06) and earned >= 15 else 0),
            college_ready=chance(.6), plans_transfer=not high_school and plan in (1, 2) and chance(.2),
            transferred_on=as_of - timedelta(days=90) if stopped and chance(.12) else None)
        if not high_school and chance(.45):
            add("aid_award", id=len(rows["aid_award"]) + 1, learner_record_id=n, fund="Pell Grant", aid_year=as_of.year)
        if stopped:
            progress = 0
        else:
            if earned:
                enroll(n, LAST, rng.randint(2, 3))
            progress = enroll(n, NOW, 1 if high_school else rng.choice([2, 3, 3, 4]))
        if not high_school:
            add("degree_progress", learner_record_id=n, study_plan_id=plan, hours_applied=earned, hours_in_progress=progress)
            if chance(.11):
                kind = rng.choice(["Unpaid balance"] * 5 + ["Missing transcript"] * 2 + ["Advising required"] * 2)
                add("hold", id=len(rows["hold"]) + 1, learner_record_id=n, type=kind,
                    amount=rng.choice([45, 80, 120, 150, 190, 260, 480, 900]) if kind == "Unpaid balance" else None,
                    blocks_registration=True, placed_on=as_of - timedelta(days=rng.randint(5, 50)), released_on=None)
                blocked = True
            else:
                blocked = False
            if not stopped and not blocked and earned + progress < required and chance(.74):
                enroll(n, NEXT, rng.choice([2, 3, 4]))
            # A few already hold the same credential, which the state will not pay for twice in five years
            if chance(.03):
                add("credential_earned", id=len(rows["credential_earned"]) + 1, learner_record_id=n, study_plan_id=plan,
                    conferred_on=as_of - timedelta(days=rng.randint(200, 1500)))

    plan_pool = [i for i, p in enumerate(PLANS, 1) for _ in range(p[5])]
    n = 0
    for _ in range(1100):
        n += 1
        student(n, rng.choice(plan_pool))
    for _ in range(90):
        n += 1
        student(n, 1, high_school=True)
    for _ in range(110):
        n += 1
        student(n, rng.choice(plan_pool), stopped=True)
    return rows
