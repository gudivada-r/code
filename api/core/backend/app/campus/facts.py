"""What the chat may say about campus records. Totals only, never a name or a student ID."""
from collections import Counter
from typing import Tuple

from sqlmodel import Session

from app.campus.alerts import build_brief
from app.campus.radar import build_radar
from app.campus.store import campus_engine, holds_college_records
from app.dean_summary import build_dean_summary, dean_facts


STEPS = {  # the first word of a radar next step, and what it means for a group
    "Clear": "have a hold to clear",
    "Register": "have not registered for next term",
    "Add": "need more hours next term than they registered for",
    "Invite": "left before finishing",
    "Help": "have the hours to transfer and need to enroll at a university",
    "Check": "have all the hours but no credential recorded",
}


def _campus_facts() -> str:
    with campus_engine().connect() as conn:
        brief, radar = build_brief(conn), build_radar(conn)
    s = brief["stats"]
    steps = Counter(e["next_step"].split()[0] for e in radar["students"] if e["next_step"])
    lines = [
        f"As of {brief['as_of']}, students enrolled this term: {s['students']}",
        f"Average GPA: {s['average_gpa'] if s['average_gpa'] is not None else 'not recorded'}",
        "Needs attention today:",
        *[f"- {a['title']}. {a['why']} Suggested next step: {a['next_step']}" for a in brief["attention"]],
        f"Students close to an outcome Texas pays for: {radar['totals']['all']['students']}, worth "
        f"${radar['totals']['all']['value']:,} at the standard state rates if every one is reached. "
        f"{radar['totals']['needs_step']['students']} of them still have something in the way:",
        *[f"- {n} {STEPS[word]}" for word, n in steps.most_common()],
        "The same students by type of outcome:",
        *[f"- {g['label']}: {g['students']} students, ${g['value']:,}" for g in radar["groups"]],
        "Graduation, retention and employment rates: not available in Aura yet",
    ]
    return "\n".join(lines)


def staff_facts(session: Session) -> Tuple[str, str]:
    """The facts, and the name of their source. Matches what the dean's page shows: one source, never real and made-up figures together."""
    try:
        if holds_college_records():
            return _campus_facts(), "Your college's records (totals only)"
        summary = build_dean_summary(session)
        if summary["data_source"] == "live":
            return dean_facts(summary), "Student accounts in Aura (totals only)"
        return ("No student records are connected to Aura yet. The figures below are SAMPLE figures about a made-up "
                "college. If you use any of them, say in the same sentence that they are sample data.\n" + _campus_facts()), "Sample data, not your college's records"
    except Exception as e:
        print(f"Campus records could not be read: {e}")
        return "The college's records could not be read just now. Give no figures, and say so.", ""
