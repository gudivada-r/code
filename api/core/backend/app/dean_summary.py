"""College-wide figures for deans, worked out only from student records Aura holds.

Nothing here is estimated: a figure Aura cannot measure yet is returned as None,
and `data_source` is "none" when there are no student records at all.
"""
from collections import defaultdict
from typing import Dict, List

from sqlmodel import Session, select

from app.models import User

LOW_GPA = 2.5


def _students(session: Session) -> List[User]:
    return [
        u for u in session.exec(select(User)).all()
        if not (u.is_admin or u.is_advisor or u.is_faculty or u.is_dean or u.is_exec)
    ]


def _plural(n: int, one: str, many: str) -> str:
    return f"{n:,} {one if n == 1 else many}"


def build_dean_summary(session: Session) -> Dict:
    students = _students(session)
    # New accounts start at GPA 0, which means "not recorded", not "failing".
    with_gpa = [s for s in students if s.gpa]
    low = [s for s in with_gpa if s.gpa < LOW_GPA]

    groups = defaultdict(list)
    for s in students:
        groups[(s.major or "").strip() or "No major listed"].append(s)

    programs = []
    for name, members in groups.items():
        gpas = [s.gpa for s in members if s.gpa]
        programs.append({
            "name": name,
            "students": len(members),
            "with_gpa": len(gpas),
            "gpa": round(sum(gpas) / len(gpas), 2) if gpas else None,
            "at_risk": sum(1 for g in gpas if g < LOW_GPA),
        })
    programs.sort(key=lambda p: (-p["students"], p["name"]))

    attention = []
    for p in sorted(programs, key=lambda p: (-p["at_risk"], p["name"])):
        if not p["at_risk"]:
            continue
        share = round(p["at_risk"] / p["with_gpa"] * 100)
        attention.append({
            "id": f"low-gpa-{p['name']}",
            "level": "urgent" if share >= 25 and p["at_risk"] >= 5 else "watch",
            "title": f"{p['name']}: {_plural(p['at_risk'], 'student is', 'students are')} below a {LOW_GPA} GPA",
            "why": f"That is {share}% of the {_plural(p['with_gpa'], 'student', 'students')} in this group with a "
                   f"recorded GPA. The group average is {p['gpa']:.2f}.",
            "next_step": "Ask the advisors for this group to contact these students this week.",
        })
    missing = len(students) - len(with_gpa)
    if missing:
        attention.append({
            "id": "missing-gpa",
            "level": "info",
            "title": f"{_plural(missing, 'student has', 'students have')} no GPA recorded",
            "why": "Aura cannot tell whether these students need help until their grades are loaded.",
            "next_step": "Ask your data team to check the grade import.",
        })

    return {
        "status": "success",
        "data_source": "live" if students else "none",
        "institutional_stats": {
            "total_students": len(students),
            "at_risk_count": len(low),
            "average_gpa": round(sum(s.gpa for s in with_gpa) / len(with_gpa), 2) if with_gpa else None,
            # Aura does not receive these yet.
            "graduation_rate": None,
            "employment_rate": None,
            "retention_rate": None,
        },
        "college_breakdown": programs,
        "attention": attention,
    }


def dean_facts(summary: Dict) -> str:
    """The same figures as plain text, so the chatbot answers from what the page shows. Totals only, no names."""
    if summary["data_source"] != "live":
        return (
            "No student records are connected to Aura yet. Any figures the user sees on the page are samples, "
            "not their college's data."
        )
    s = summary["institutional_stats"]
    lines = [
        f"Students with an account in Aura: {s['total_students']}",
        f"Students below a {LOW_GPA} GPA: {s['at_risk_count']}",
        f"Average GPA: {s['average_gpa'] if s['average_gpa'] is not None else 'not recorded'}",
        "Graduation, retention and employment rates: not available in Aura yet",
        "By program:",
    ]
    lines += [
        f"- {p['name']}: {p['students']} students, {p['at_risk']} below {LOW_GPA}, "
        f"average GPA {p['gpa'] if p['gpa'] is not None else 'not recorded'}"
        for p in summary["college_breakdown"][:40]
    ]
    if summary["attention"]:
        lines.append("Needs attention today:")
        lines += [f"- {a['title']}. {a['why']} Suggested next step: {a['next_step']}" for a in summary["attention"][:20]]
    return "\n".join(lines)
