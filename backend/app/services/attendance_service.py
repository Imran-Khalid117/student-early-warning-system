from datetime import date, datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import (
    AcademicSession, AttendanceCorrection, AttendanceRecord, AttendanceSession,
    ClassSection, Course, Enrollment, Student,
)

VALID = {"PRESENT", "ABSENT", "LATE", "EXCUSED"}


def _now():
    return datetime.now(timezone.utc)


def section_roster(db: Session, section_id: int, meeting_date: date):
    return db.query(Enrollment).filter(
        Enrollment.section_id == section_id,
        Enrollment.status == "ACTIVE",
        Enrollment.effective_start <= meeting_date,
        (Enrollment.effective_end.is_(None) | (Enrollment.effective_end >= meeting_date)),
    ).all()


def session_summary(session: AttendanceSession):
    counts = {status: 0 for status in VALID}
    for record in session.records:
        counts[record.status] = counts.get(record.status, 0) + 1
    return counts


def calculate_summary(db: Session, enrollment: Enrollment):
    records = db.query(AttendanceRecord).join(AttendanceSession).filter(
        AttendanceRecord.enrollment_id == enrollment.id,
        AttendanceSession.status == "FINALIZED",
    ).all()
    present = sum(r.status == "PRESENT" for r in records)
    late = sum(r.status == "LATE" for r in records)
    absent = sum(r.status == "ABSENT" for r in records)
    denominator = present + late + absent
    return present, late, absent, sum(r.status == "EXCUSED" for r in records), round((present + late) / denominator * 100, 2) if denominator else 0.0


def create_attendance_session(db, payload, user_id):
    section = db.get(ClassSection, payload.section_id)
    if not section:
        raise ValueError("Class section not found")
    if not (section.academic_session.start_date <= payload.meeting_date <= section.academic_session.end_date):
        raise ValueError("Meeting date is outside the academic session")
    existing = db.query(AttendanceSession).filter_by(section_id=payload.section_id, meeting_date=payload.meeting_date, sequence=payload.sequence).first()
    if existing:
        raise ValueError("An attendance session with this date and sequence already exists")
    session = AttendanceSession(**payload.model_dump(), created_by=user_id)
    db.add(session); db.commit(); db.refresh(session)
    return session


def save_records(db, session_id, records):
    attendance = db.get(AttendanceSession, session_id)
    if not attendance: raise ValueError("Attendance session not found")
    if attendance.status != "DRAFT": raise ValueError("Finalized attendance cannot be edited; use correction")
    roster = {e.id: e for e in section_roster(db, attendance.section_id, attendance.meeting_date)}
    for item in records:
        if item.enrollment_id not in roster: raise ValueError("Enrollment is not eligible for this session")
        record = db.query(AttendanceRecord).filter_by(attendance_session_id=session_id, enrollment_id=item.enrollment_id).first()
        if record:
            record.status = item.status; record.remarks = item.remarks
        else:
            db.add(AttendanceRecord(attendance_session_id=session_id, **item.model_dump()))
    db.commit(); db.refresh(attendance); return attendance


def finalize_session(db, session_id):
    attendance = db.get(AttendanceSession, session_id)
    if not attendance: raise ValueError("Attendance session not found")
    if attendance.status != "DRAFT": raise ValueError("Attendance session is already finalized")
    roster = section_roster(db, attendance.section_id, attendance.meeting_date)
    recorded = {r.enrollment_id for r in attendance.records}
    missing = [e.id for e in roster if e.id not in recorded]
    if missing: raise ValueError(f"All eligible students must be marked before finalization; missing {len(missing)}")
    attendance.status = "FINALIZED"; attendance.finalized_at = _now(); db.commit(); db.refresh(attendance); return attendance


def correct_record(db, record_id, new_status, reason, user_id):
    record = db.get(AttendanceRecord, record_id)
    if not record: raise ValueError("Attendance record not found")
    if record.attendance_session.status != "FINALIZED": raise ValueError("Only finalized attendance can be corrected")
    if new_status == record.status: raise ValueError("New status must differ from previous status")
    correction = AttendanceCorrection(attendance_record_id=record.id, previous_status=record.status, new_status=new_status, reason=reason, corrected_by=user_id)
    record.status = new_status; db.add(correction); db.commit(); db.refresh(correction); return correction
