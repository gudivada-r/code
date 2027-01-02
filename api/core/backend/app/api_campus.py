"""Dean alerts and the Texas funding radar, read from the campus records."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.auth import get_current_user
from app.campus.alerts import alert_students, build_brief
from app.campus.radar import build_radar
from app.campus.store import campus_engine
from app.models import User


def dean_only(current_user: User = Depends(get_current_user)) -> User:
    if not (current_user.is_admin or current_user.is_dean or current_user.is_exec):
        raise HTTPException(status_code=403, detail="Executive access only")
    return current_user


router = APIRouter(prefix="/dean", tags=["Dean"], dependencies=[Depends(dean_only)])


def _read(build, *args):
    try:
        with campus_engine().connect() as conn:
            return build(conn, *args)
    except (SQLAlchemyError, ValueError) as e:
        print(f"Campus records could not be read: {e}")
        raise HTTPException(status_code=503, detail="The college records could not be read")


@router.get("/brief")
def get_brief():
    return _read(build_brief)


@router.get("/brief/{alert_id}/students")
def get_alert_students(alert_id: str):
    students = _read(alert_students, alert_id)
    if students is None:
        raise HTTPException(status_code=404, detail="This alert is no longer active")
    return students


@router.get("/funding-radar")
def get_funding_radar():
    return _read(build_radar)
