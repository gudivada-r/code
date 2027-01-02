"""The first tables of Aura's campus data model.

They have their own metadata, so nothing that creates the app's tables can create these in the
main database. Race and ethnicity are left out on purpose: alerts must never use them.
"""
from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer, MetaData, Numeric, String, Table,
    UniqueConstraint,
)

SCHEMA = "ednex_core"
metadata = MetaData(schema=SCHEMA)


def _ref(target: str, **kw) -> Column:
    table = target.split(".")[0]
    return Column(f"{table}_id", Integer, ForeignKey(f"{SCHEMA}.{target}"), **{"nullable": False, **kw})


def _id() -> Column:
    return Column("id", Integer, primary_key=True, autoincrement=False)


# One row says what the whole database holds, so made-up and real records can't share one.
load_run = Table(
    "load_run", metadata,
    Column("id", Integer, CheckConstraint("id = 1"), primary_key=True, autoincrement=False),
    Column("kind", String(10), CheckConstraint("kind IN ('sample', 'college')"), nullable=False),
    Column("institution_name", String(200), nullable=False),
    Column("as_of", Date, nullable=False),
    Column("loaded_at", DateTime, nullable=False),
)
academic_period = Table(
    "academic_period", metadata, _id(),
    Column("name", String(60), nullable=False),
    Column("starts_on", Date, nullable=False),
    Column("ends_on", Date, nullable=False),
    Column("withdraw_by", Date),
    Column("registration_closes", Date),
)
study_plan = Table(
    "study_plan", metadata, _id(),
    Column("name", String(120), nullable=False),
    Column("credential", String(20), nullable=False),  # a key of texas_funding.RATES
    Column("hours_required", Integer, nullable=False),
    Column("high_demand", Boolean, nullable=False),
    Column("credential_of_value", Boolean, nullable=False),
)
person = Table(
    "person", metadata, _id(),
    Column("display_name", String(200), nullable=False),
    Column("birth_date", Date),
)
learner_record = Table(
    "learner_record", metadata, _id(),
    _ref("person.id", unique=True),
    Column("campus_id", String(40), nullable=False, unique=True),
    Column("gpa", Numeric(4, 3)),  # empty means not recorded
    Column("hours_earned", Integer, nullable=False),
    Column("high_school_student", Boolean, nullable=False),
    Column("dual_credit_hours", Integer, nullable=False),
    Column("college_ready", Boolean),
    Column("plans_transfer", Boolean, nullable=False),
    Column("transferred_on", Date),
)
degree_progress = Table(
    "degree_progress", metadata,
    _ref("learner_record.id", primary_key=True),
    _ref("study_plan.id", primary_key=True),
    Column("hours_applied", Integer, nullable=False),
    Column("hours_in_progress", Integer, nullable=False),
)
course = Table(
    "course", metadata, _id(),
    Column("code", String(20), nullable=False, unique=True),
    Column("title", String(200), nullable=False),
)
class_section = Table(
    "class_section", metadata, _id(),
    _ref("course.id"),
    _ref("academic_period.id", index=True),
)
class_enrollment = Table(
    "class_enrollment", metadata, _id(),
    _ref("learner_record.id", index=True),
    _ref("class_section.id", index=True),
    Column("status", String(10), CheckConstraint("status IN ('enrolled', 'completed', 'withdrawn')"), nullable=False),
    Column("status_date", Date, nullable=False),
    Column("hours", Integer, nullable=False),
    UniqueConstraint("learner_record_id", "class_section_id"),
)
attendance = Table(
    "attendance", metadata,
    _ref("class_enrollment.id", primary_key=True),
    Column("met_on", Date, primary_key=True),
    Column("present", Boolean, nullable=False),
    Index("ix_attendance_met_on", "met_on"),
)
hold = Table(
    "hold", metadata, _id(),
    _ref("learner_record.id", index=True),
    Column("type", String(40), nullable=False),
    Column("amount", Numeric(10, 2)),
    Column("blocks_registration", Boolean, nullable=False),
    Column("placed_on", Date, nullable=False),
    Column("released_on", Date),
)
aid_award = Table(
    "aid_award", metadata, _id(),
    _ref("learner_record.id", index=True),
    Column("fund", String(40), nullable=False),
    Column("aid_year", Integer, nullable=False),
)
credential_earned = Table(
    "credential_earned", metadata, _id(),
    _ref("learner_record.id", index=True),
    _ref("study_plan.id"),
    Column("conferred_on", Date, nullable=False),
)
