from fastapi import APIRouter, Depends, HTTPException, Response, status, Request, File, Form, UploadFile, BackgroundTasks
from sqlmodel import Session, select, func, or_
from typing import List, Optional
from datetime import datetime, timedelta
import os
import json

from app.auth import get_session, get_read_session, get_current_user
from app.cache import cache
from app.models import User, TutoringCourse, TutoringSection, TutoringEnrollment, TutoringAppointment, TutoringPicture
from app.tutor_brief import (
    MAX_PICTURE_BYTES, ensure_picture_table, has_picture, picture_path, picture_type, read_brief, write_brief
)

router = APIRouter()

# --- Mock LMS Logic ---
def send_appointment_email(student_email: str, course_name: str, time: str):
    """Mock Email Sender"""
    # In production, use SendGrid/SES
    print(f"DTO [Email Service]: Sending confirmation to {student_email} for {course_name} at {time}")
    return True

@router.post("/tutoring/sync-roster")
async def sync_class_roster(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    Simulates an LTI Roster Sync with the LMS (Canvas/Blackboard).
    In a real app, this would use the LTI 1.3 Token to fetch actual enrollments.
    Here, we mock it by auto-enrolling the student in a demo set of courses.
    """
    print(f"DEBUG: Syncing roster for {current_user.email}")
    
    # 1. Mock Data from "LMS"
    mock_lms_courses = [
        {"code": "CS101", "name": "Intro to Computer Science", "term": "Spring 2026", "role": "student"},
        {"code": "MATH201", "name": "Calculus II", "term": "Spring 2026", "role": "student"},
        {"code": "ENG102", "name": "Academic Writing", "term": "Spring 2026", "role": "student"}
    ]
    
    synced_count = 0
    
    for lms_course in mock_lms_courses:
        # A. Upsert Course
        course = session.exec(select(TutoringCourse).where(TutoringCourse.code == lms_course["code"])).first()
        if not course:
            course = TutoringCourse(
                code=lms_course["code"], 
                name=lms_course["name"], 
                department=lms_course["name"].split(' ')[0] # Rough logic
            )
            session.add(course)
            session.commit()
            session.refresh(course)
            
        # B. Upsert Section
        section = session.exec(select(TutoringSection).where(
            TutoringSection.course_id == course.id,
            TutoringSection.term == lms_course["term"]
        )).first()
        
        if not section:
            # Assign first available faculty
            faculty = session.exec(select(User).where(User.is_faculty == True)).first()
            instructor_id = faculty.id if faculty else 1 
            
            section = TutoringSection(
                course_id=course.id, 
                term=lms_course["term"],
                instructor_id=instructor_id
            )
            session.add(section)
            session.commit()
            session.refresh(section)
            
        # C. Upsert Enrollment
        enrollment = session.exec(select(TutoringEnrollment).where(
            TutoringEnrollment.user_id == current_user.id,
            TutoringEnrollment.section_id == section.id
        )).first()
        
        if not enrollment:
            enrollment = TutoringEnrollment(
                user_id=current_user.id,
                section_id=section.id,
                role=lms_course["role"]
            )
            session.add(enrollment)
            synced_count += 1
            
    session.commit()
    
    # Invalidate Cache so the user sees new courses immediately
    cache.delete(f"roster:{current_user.id}")
    
    return {"message": "Roster synced successfully", "new_enrollments": synced_count}

@router.get("/tutoring/my-courses")
async def get_my_tutoring_courses(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """Returns the list of courses the student is ACTUALLY enrolled in (Roster Truth)."""
    # 1. Check Cache
    cache_key = f"roster:{current_user.id}"
    cached_courses = cache.get(cache_key)
    if cached_courses:
        return cached_courses

    # 2. Query DB (Miss)
    statement = (
        select(TutoringEnrollment, TutoringSection, TutoringCourse)
        .join(TutoringSection, TutoringEnrollment.section_id == TutoringSection.id)
        .join(TutoringCourse, TutoringSection.course_id == TutoringCourse.id)
        .where(TutoringEnrollment.user_id == current_user.id)
    )
    results = session.exec(statement).all()
    
    courses = []
    for enroll, section, course in results:
        courses.append({
            "enrollment_id": enroll.id,
            "course_name": course.name,
            "course_code": course.code,
            "section_id": section.id,
            "term": section.term,
            "role": enroll.role
        })
    
    # 3. Set Cache (Ex: 1 hour)
    cache.set(cache_key, courses, expire_seconds=3600)
        
    return courses

# --- Phase 3 Logic Agents ---

def get_best_available_tutor(session: Session, section_id: int, start_time: datetime) -> int:
    """
    Reviewer: Implements the 'Round Robin' Load Balancing Logic (Phase 3).
    Strategy:
    1. Find all users enrolled as 'ta' in this section.
    2. If none, fallback to 'instructor_id'.
    3. If TAs exist, find the one with the fewest active appointments.
    """
    # 1. Find TAs
    ta_enrollments = session.exec(
        select(TutoringEnrollment)
        .where(TutoringEnrollment.section_id == section_id)
        .where(TutoringEnrollment.role == "ta")
    ).all()
    
    ta_ids = [e.user_id for e in ta_enrollments]
    
    if not ta_ids:
        # Fallback to instructor
        section = session.get(TutoringSection, section_id)
        return section.instructor_id
    
    # 2. Load Balance (Round Robin)
    # Count appointments for each TA
    # This is a naive implementation; production would check time conflicts too.
    best_ta = None
    min_load = float('inf')
    
    for ta_id in ta_ids:
        count = session.exec(
            select(func.count(TutoringAppointment.id))
            .where(TutoringAppointment.tutor_id == ta_id)
            .where(TutoringAppointment.status == "scheduled")
        ).one()
        
        if count < min_load:
            min_load = count
            best_ta = ta_id
            
    return best_ta if best_ta else ta_ids[0]

@router.post("/tutoring/book-appointment")
async def book_tutoring_slot(
    background_tasks: BackgroundTasks,
    section_id: int = Form(...),
    start_time: str = Form(...), # ISO Format
    triage_note: str = Form(..., max_length=4000),
    triage_image: Optional[UploadFile] = File(None),
    use_ai: bool = Form(False), # True only after the student agreed to send the note and picture to Google
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    Booking flow:
    1. Verify enrollment and check the picture
    2. Assign the least busy tutor
    3. Save the appointment and the picture
    4. Write the tutor's brief, if the student agreed
    """
    # 1. Verify Enrollment
    enrollment = session.exec(select(TutoringEnrollment).where(
        TutoringEnrollment.user_id == current_user.id,
        TutoringEnrollment.section_id == section_id
    )).first()
    
    if not enrollment:
        raise HTTPException(status_code=403, detail="You are not enrolled in this course section. Roster Truth enforcement.")

    try:
        start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Please choose a valid date and time.")
    end_dt = start_dt + timedelta(minutes=30)

    picture = None
    if triage_image:
        data = await triage_image.read(MAX_PICTURE_BYTES + 1)
        if len(data) > MAX_PICTURE_BYTES:
            raise HTTPException(status_code=413, detail="That picture is too large. Please use one under 4 MB.")
        content_type = picture_type(data)
        if not content_type:
            raise HTTPException(status_code=415, detail="Please attach a PNG, JPEG or WebP picture.")
        picture = (content_type, data)
        try:
            ensure_picture_table(session)
        except Exception as e:
            print(f"Picture table unavailable: {type(e).__name__}")
            raise HTTPException(status_code=503, detail="Pictures can't be saved just now. Remove the picture and book again.")

    # 2. Round Robin Assignment
    # Fallback to current user just to save the record if DB is empty of Faculty
    best_tutor_id = get_best_available_tutor(session, section_id, start_dt) or current_user.id
    section = session.get(TutoringSection, section_id)
    course = session.get(TutoringCourse, section.course_id)
    course_label = f"{course.code} {course.name}"

    # 3. Save first, so a slow or failed AI answer never costs the student the booking
    appointment = TutoringAppointment(
        student_id=current_user.id,
        tutor_id=best_tutor_id,
        section_id=section_id,
        start_time=start_dt,
        end_time=end_dt,
        status="scheduled",
        triage_note=triage_note
    )
    session.add(appointment)
    session.flush()
    if picture:
        session.add(TutoringPicture(appointment_id=appointment.id, content_type=picture[0], data=picture[1]))
        appointment.triage_image_url = picture_path(appointment.id)
    session.commit()
    appointment_id = appointment.id

    background_tasks.add_task(send_appointment_email, current_user.email, course.name, start_time)

    # 4. Brief for the tutor
    brief = None
    if use_ai:
        brief = await write_brief(session, course_label, triage_note, picture)
        if brief:
            saved = session.get(TutoringAppointment, appointment_id)
            saved.ai_summary = brief
            session.add(saved)
            session.commit()

    return {
        "appointment_id": appointment_id,
        "status": "scheduled",
        "assigned_tutor_id": best_tutor_id,
        "brief": read_brief(brief),
        "brief_status": "ready" if brief else ("unavailable" if use_ai else "off"),
        "picture_saved": picture is not None,
        "message": "Appointment booked successfully."
    }

@router.get("/tutoring/my-sessions")
async def get_my_sessions(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """Sessions the user booked, and sessions where they are the tutor or the instructor."""
    rows = session.exec(
        select(TutoringAppointment, TutoringCourse)
        .join(TutoringSection, TutoringAppointment.section_id == TutoringSection.id)
        .join(TutoringCourse, TutoringSection.course_id == TutoringCourse.id)
        .where(or_(
            TutoringAppointment.student_id == current_user.id,
            TutoringAppointment.tutor_id == current_user.id,
            TutoringSection.instructor_id == current_user.id,
        ))
        .order_by(TutoringAppointment.start_time.desc())
        .limit(100)
    ).all()

    booked, tutoring = [], []
    for a, course in rows:
        mine = a.student_id == current_user.id
        other = session.get(User, a.tutor_id if mine else a.student_id)
        (booked if mine else tutoring).append({
            "id": a.id,
            "course_code": course.code,
            "course_name": course.name,
            "start_time": a.start_time.isoformat(),
            "status": a.status,
            "with": (other.full_name or other.email) if other and other.id != current_user.id else None,
            "note": a.triage_note,
            "brief": read_brief(a.ai_summary),
            "has_picture": has_picture(a),
        })
    return {"booked": booked, "tutoring": tutoring}

@router.get("/tutoring/appointments/{appointment_id}/picture")
async def get_appointment_picture(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """Only the student, the tutor, the section's instructor or an admin can open the picture."""
    missing = HTTPException(status_code=404, detail="Picture not found")
    appointment = session.get(TutoringAppointment, appointment_id)
    if not appointment or not has_picture(appointment):
        raise missing
    section = session.get(TutoringSection, appointment.section_id)
    allowed = {appointment.student_id, appointment.tutor_id, section.instructor_id if section else None}
    if current_user.id not in allowed and not current_user.is_admin:
        raise missing
    picture = session.get(TutoringPicture, appointment_id)
    if not picture:
        raise missing
    return Response(picture.data, media_type=picture.content_type, headers={
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })

@router.get("/tutoring/analytics/dashboard")
async def get_dean_analytics(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_read_session)
):
    """
    Phase 3: Dean's Analytics Dashboard
    Returns aggregated demand data.
    """
    # 1. Demand by Course
    appointments = session.exec(select(TutoringAppointment)).all()
    
    course_demand = {}
    for app in appointments:
        section = session.get(TutoringSection, app.section_id)
        if section:
            course = session.get(TutoringCourse, section.course_id)
            if course:
                name = course.name
                course_demand[name] = course_demand.get(name, 0) + 1
            
    # 2. Recent Issues (AI Summaries)
    recent_issues = []
    for a in appointments:
        brief = read_brief(a.ai_summary)
        if not brief: continue
        section = session.get(TutoringSection, a.section_id)
        if section:
            course = session.get(TutoringCourse, section.course_id)
            if course:
                recent_issues.append({"course": course.code, "issue": ": ".join(t for t in (brief["topic"], brief["stuck_on"]) if t)})
    
    return {
        "total_sessions": len(appointments),
        "demand_by_course": course_demand,
        "recent_intelligence": recent_issues[-5:] # Latest 5
    }
