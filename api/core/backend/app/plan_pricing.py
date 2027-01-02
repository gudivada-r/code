"""Hosting plan prices.

The cost figures behind the prices are entered by an admin and kept in the database.
This repository is public, so never put real cost or profit figures in it.
Public visitors get finished prices only.
"""
import json
import math
from datetime import datetime
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlmodel import Session, select

from app.auth import get_admin_user, get_session
from app.models import SystemConfig, User

router = APIRouter()

CONFIG_KEY = "PLAN_PRICING"
PLAN_IDS = ("self", "cloud", "managed")


class StrictModel(BaseModel):
    # A mistyped or infinite figure must be refused, not quietly priced as something else
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PlanCosts(StrictModel):
    """Yearly figures have one entry for each college size."""
    support_hours: List[float]
    database_cost: List[float]
    setup_hours: float = Field(ge=0)
    optional_setup_hours: float = Field(default=0, ge=0)


class PricingSettings(StrictModel):
    profit_pct: float = Field(ge=0, le=90)
    hourly_cost: float = Field(ge=0)
    ai_cost_per_student: float = Field(ge=0)
    app_hosting_cost: float = Field(ge=0)
    shared_cost: float = Field(default=0, ge=0)
    round_to: int = Field(default=500, ge=1)
    sizes: List[int] = Field(min_length=1, max_length=6)
    plans: Dict[str, PlanCosts]
    show_on_website: bool = False

    @model_validator(mode="after")
    def check_shape(self):
        if self.sizes[0] < 1 or any(b <= a for a, b in zip(self.sizes, self.sizes[1:])):
            raise ValueError("College sizes must go from smallest to largest.")
        if set(self.plans) != set(PLAN_IDS):
            raise ValueError(f"Costs are needed for exactly these plans: {', '.join(PLAN_IDS)}.")
        for name, plan in self.plans.items():
            for values in (plan.support_hours, plan.database_cost):
                if len(values) != len(self.sizes) or min(values) < 0:
                    raise ValueError(f"The '{name}' plan needs one figure, zero or more, for each college size.")
        return self


class QuoteRequest(StrictModel):
    plan: str
    students: int = Field(ge=1, le=500_000)
    profit_pct: float = Field(ge=0, le=90)
    include_optional_setup: bool = False


def _at_size(sizes: List[int], values: List[float], students: int) -> float:
    """Value for a student count: flat below the first size, straight lines between
    sizes, and the last line carried on above the largest size."""
    if students <= sizes[0] or len(sizes) == 1:
        return values[0]
    i = next((n for n, size in enumerate(sizes) if students <= size), len(sizes) - 1)
    share = (students - sizes[i - 1]) / (sizes[i] - sizes[i - 1])
    return max(0.0, values[i - 1] + share * (values[i] - values[i - 1]))


def _price(cost: float, profit_pct: float, round_to: int) -> int:
    """Profit is a share of the price, not an addition to the cost. Rounded up, so
    rounding never takes the profit below what was asked for."""
    raw = cost / (1 - profit_pct / 100)
    return math.ceil(round(raw / round_to, 6)) * round_to


def _profit_pct(price: float, cost: float) -> float:
    return round((price - cost) / price * 100, 1) if price else 0.0


def build_quote(s: PricingSettings, plan_id: str, students: int, profit_pct: float,
                include_optional_setup: bool = False) -> dict:
    plan = s.plans[plan_id]
    hours = _at_size(s.sizes, plan.support_hours, students)
    yearly_cost = (
        hours * s.hourly_cost
        + _at_size(s.sizes, plan.database_cost, students)
        + students * s.ai_cost_per_student
        + s.app_hosting_cost
        + s.shared_cost
    )
    setup_cost = plan.setup_hours * s.hourly_cost
    optional_cost = plan.optional_setup_hours * s.hourly_cost if include_optional_setup else 0
    yearly = _price(yearly_cost, profit_pct, s.round_to)
    setup = _price(setup_cost, profit_pct, s.round_to)
    optional = _price(optional_cost, profit_pct, s.round_to)
    first_year, first_year_cost = yearly + setup + optional, yearly_cost + setup_cost + optional_cost
    return {
        "yearly_price": yearly,
        "per_student": round(yearly / students, 2),
        "setup_price": setup,
        "optional_setup_price": optional,
        "first_year_price": first_year,
        "yearly_cost": round(yearly_cost),
        "yearly_profit_pct": _profit_pct(yearly, yearly_cost),
        "first_year_cost": round(first_year_cost),
        "first_year_profit": round(first_year - first_year_cost),
        "first_year_profit_pct": _profit_pct(first_year, first_year_cost),
    }


def website_prices(s: PricingSettings) -> dict:
    """Finished prices only: nothing here may reveal a cost or the profit setting."""
    plans = {}
    for plan_id in PLAN_IDS:
        quotes = [build_quote(s, plan_id, size, s.profit_pct, include_optional_setup=True) for size in s.sizes]
        plans[plan_id] = {
            "yearly": [q["yearly_price"] for q in quotes],
            "per_student": [q["per_student"] for q in quotes],
            "setup": quotes[0]["setup_price"],
            "optional_setup": quotes[0]["optional_setup_price"] or None,
        }
    return {"available": True, "sizes": s.sizes, "plans": plans}


def _row(session: Session) -> Optional[SystemConfig]:
    return session.exec(select(SystemConfig).where(SystemConfig.key_name == CONFIG_KEY)).first()


def load_settings(session: Session) -> Optional[PricingSettings]:
    row = _row(session)
    if not row:
        return None
    try:
        return PricingSettings(**json.loads(row.key_value))
    except (ValueError, TypeError, ValidationError):
        print("Saved plan pricing settings could not be read")  # no values: logs may be shared
        return None


@router.get("/plans/prices")
def get_website_prices(session: Session = Depends(get_session)):
    settings = load_settings(session)
    if not settings or not settings.show_on_website:
        return {"available": False}
    return website_prices(settings)


@router.get("/admin/plan-pricing")
def get_pricing_settings(admin: User = Depends(get_admin_user), session: Session = Depends(get_session)):
    settings = load_settings(session)
    return {"settings": settings, "website": website_prices(settings) if settings else None}


@router.put("/admin/plan-pricing")
def save_pricing_settings(settings: PricingSettings, admin: User = Depends(get_admin_user),
                          session: Session = Depends(get_session)):
    row = _row(session) or SystemConfig(key_name=CONFIG_KEY, key_value="")
    row.key_value = settings.model_dump_json()
    row.updated_at = datetime.utcnow()
    session.add(row)
    session.commit()
    return {"settings": settings, "website": website_prices(settings)}


@router.post("/admin/plan-pricing/quote")
def quote(req: QuoteRequest, admin: User = Depends(get_admin_user), session: Session = Depends(get_session)):
    """Price one college. Saves nothing, so website prices stay the same."""
    settings = load_settings(session)
    if not settings:
        raise HTTPException(status_code=409, detail="Add your costs first.")
    if req.plan not in PLAN_IDS:
        raise HTTPException(status_code=422, detail="Unknown plan.")
    return build_quote(settings, req.plan, req.students, req.profit_pct, req.include_optional_setup)
