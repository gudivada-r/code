"""Plan prices: the sums are right and costs never reach the public. Throwaway SQLite, no network.
All figures here are made up for the test.

Run: pytest tests/test_plan_pricing.py
"""
import copy
import os
import sys
import tempfile
from pathlib import Path

import pytest

_db = Path(tempfile.mkdtemp()) / "pricing.db"
os.environ.update(
    SECRET_KEY="local-test-only-secret-key-32-bytes!",
    DATABASE_URL=f"sqlite:///{_db}",
    SUPABASE_URL="",
    SUPABASE_KEY="",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api" / "core"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel, delete  # noqa: E402

import index  # noqa: E402
from app.auth import create_access_token, engine  # noqa: E402
from app.models import SystemConfig, User  # noqa: E402

assert engine.url.get_backend_name() == "sqlite", "refusing to run against a real database"

client = TestClient(index.app)

PLAN = {"support_hours": [10, 20], "database_cost": [0, 0], "setup_hours": 5}
SETTINGS = {
    "profit_pct": 50, "hourly_cost": 10, "ai_cost_per_student": 1, "app_hosting_cost": 100,
    "round_to": 100, "sizes": [1000, 2000], "show_on_website": True,
    "plans": {"self": {**PLAN, "optional_setup_hours": 10}, "cloud": PLAN,
              "managed": {**PLAN, "database_cost": [300, 500]}},
}


@pytest.fixture(autouse=True)
def fresh():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.exec(delete(User))
        s.exec(delete(SystemConfig))
        for role in ("dean", "admin"):
            s.add(User(email=f"{role}@example.edu", password_hash="x", full_name=role, **{f"is_{role}": True}))
        s.commit()


def call(method, path, role="admin", **kw):
    token = create_access_token({"sub": f"{role}@example.edu"})
    return client.request(method, path, headers={"Authorization": f"Bearer {token}"}, **kw)


def save(**changes):
    return call("PUT", "/api/admin/plan-pricing", json={**copy.deepcopy(SETTINGS), **changes})


def quote(**changes):
    body = {"plan": "self", "students": 1000, "profit_pct": 50, **changes}
    return call("POST", "/api/admin/plan-pricing/quote", json=body)


def test_no_prices_until_an_admin_publishes():
    assert client.get("/api/plans/prices").json() == {"available": False}
    assert save(show_on_website=False).status_code == 200
    assert client.get("/api/plans/prices").json() == {"available": False}


def test_public_gets_prices_and_nothing_else():
    save()
    # self at 1,000 students: 10h x 10 + 1,000 + 100 = 1,200 cost; half the price is profit, so 2,400
    assert client.get("/api/plans/prices").json() == {
        "available": True, "sizes": [1000, 2000],
        "plans": {
            "self": {"yearly": [2400, 4600], "per_student": [2.4, 2.3], "setup": 100, "optional_setup": 200},
            "cloud": {"yearly": [2400, 4600], "per_student": [2.4, 2.3], "setup": 100, "optional_setup": None},
            "managed": {"yearly": [3000, 5600], "per_student": [3.0, 2.8], "setup": 100, "optional_setup": None},
        },
    }


def test_lower_profit_in_a_quote_leaves_website_prices_alone():
    save()
    before = client.get("/api/plans/prices").json()
    q = quote(profit_pct=25, include_optional_setup=True).json()
    assert (q["yearly_price"], q["yearly_cost"], q["yearly_profit_pct"]) == (1600, 1200, 25.0)
    assert q["first_year_price"] == 1600 + q["setup_price"] + q["optional_setup_price"]
    assert client.get("/api/plans/prices").json() == before


@pytest.mark.parametrize("students,cost", [(500, 700), (1500, 1750), (3000, 3400)])
def test_sizes_between_and_outside_the_bands(students, cost):
    save()
    assert quote(students=students).json()["yearly_cost"] == cost


@pytest.mark.parametrize("pct", [0, 17, 40, 90])
def test_rounding_never_cuts_the_profit(pct):
    save()
    assert quote(profit_pct=pct, students=1234).json()["yearly_profit_pct"] >= pct


@pytest.mark.parametrize("method,path,body", [
    ("GET", "/api/admin/plan-pricing", None),
    ("PUT", "/api/admin/plan-pricing", SETTINGS),
    ("POST", "/api/admin/plan-pricing/quote", {"plan": "self", "students": 1, "profit_pct": 1}),
])
def test_only_admins_reach_costs(method, path, body):
    assert client.request(method, path, json=body).status_code == 401
    assert call(method, path, role="dean", json=body).status_code == 403


@pytest.mark.parametrize("bad", [
    {"profit_pct": 100}, {"hourly_cost": -1}, {"sizes": [2000, 1000]}, {"sizes": [1000]},
    {"plans": {"self": PLAN}}, {"unknown": 1},
])
def test_bad_settings_are_refused(bad):
    assert save(**bad).status_code == 422
    assert call("GET", "/api/admin/plan-pricing").json()["settings"] is None


def test_quote_needs_costs_and_a_known_plan():
    assert quote().status_code == 409
    save()
    assert quote(plan="gold").status_code == 422
