from collections import defaultdict
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from app.models import AssessmentSnapshot, StakeholderReport, Student
from app.schemas import (
    DashboardAnalyticsResponse,
    StudentCreate,
    StudentUpdate,
)
from app.services.risk_engine import build_xai_explanation, compute_raw_percentages


def _apply_risk_fields(
    student_id: str,
    full_name: str,
    total_classes_held: int,
    classes_attended: int,
    total_marks: float,
    obtained_marks: float,
) -> dict:
    metrics = compute_raw_percentages(
        total_classes_held=total_classes_held,
        classes_attended=classes_attended,
        total_marks=total_marks,
        obtained_marks=obtained_marks,
    )
    xai = build_xai_explanation(
        student_id=student_id,
        full_name=full_name,
        attendance_pct=metrics.attendance_percentage,
        marks_pct=metrics.marks_percentage,
        classes_attended=classes_attended,
        total_classes_held=total_classes_held,
        obtained_marks=obtained_marks,
        total_marks=total_marks,
    )
    return {
        "attendance_percentage": metrics.attendance_percentage,
        "marks_percentage": metrics.marks_percentage,
        "risk_category": xai.risk_category,
        "risk_score": xai.supplementary_risk_score,
        "risk_explanation": xai.summary_explanation,
        "violated_criteria": xai.violated_criteria,
    }


def create_student(db: Session, payload: StudentCreate) -> Student:
    existing = db.query(Student).filter(Student.student_id == payload.student_id).first()
    if existing:
        raise ValueError(f"Student ID '{payload.student_id}' already exists")

    risk_data = _apply_risk_fields(
        student_id=payload.student_id,
        full_name=payload.full_name,
        total_classes_held=payload.total_classes_held,
        classes_attended=payload.classes_attended,
        total_marks=payload.total_marks,
        obtained_marks=payload.obtained_marks,
    )
    student = Student(**payload.model_dump(), **risk_data)
    db.add(student)
    db.flush()

    db.add(
        AssessmentSnapshot(
            student_pk=student.id,
            snapshot_date=student.last_assessment_date,
            attendance_percentage=student.attendance_percentage,
            marks_percentage=student.marks_percentage,
            risk_category=student.risk_category,
            risk_score=student.risk_score,
        )
    )
    db.commit()
    db.refresh(student)
    return student


def upsert_student(db: Session, payload: StudentCreate) -> tuple[Student, str]:
    """Create or update a student record by student_id. Returns (student, 'created'|'updated')."""
    existing = db.query(Student).filter(Student.student_id == payload.student_id).first()
    risk_data = _apply_risk_fields(
        student_id=payload.student_id,
        full_name=payload.full_name,
        total_classes_held=payload.total_classes_held,
        classes_attended=payload.classes_attended,
        total_marks=payload.total_marks,
        obtained_marks=payload.obtained_marks,
    )
    if existing:
        for field, value in payload.model_dump().items():
            setattr(existing, field, value)
        for field, value in risk_data.items():
            setattr(existing, field, value)
        db.add(
            AssessmentSnapshot(
                student_pk=existing.id,
                snapshot_date=existing.last_assessment_date,
                attendance_percentage=existing.attendance_percentage,
                marks_percentage=existing.marks_percentage,
                risk_category=existing.risk_category,
                risk_score=existing.risk_score,
            )
        )
        db.commit()
        db.refresh(existing)
        return existing, "updated"

    student = Student(**payload.model_dump(), **risk_data)
    db.add(student)
    db.flush()
    db.add(
        AssessmentSnapshot(
            student_pk=student.id,
            snapshot_date=student.last_assessment_date,
            attendance_percentage=student.attendance_percentage,
            marks_percentage=student.marks_percentage,
            risk_category=student.risk_category,
            risk_score=student.risk_score,
        )
    )
    db.commit()
    db.refresh(student)
    return student, "created"


def update_student(db: Session, student: Student, payload: StudentUpdate) -> Student:
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(student, field, value)

    risk_data = _apply_risk_fields(
        student_id=student.student_id,
        full_name=student.full_name,
        total_classes_held=student.total_classes_held,
        classes_attended=student.classes_attended,
        total_marks=student.total_marks,
        obtained_marks=student.obtained_marks,
    )
    for field, value in risk_data.items():
        setattr(student, field, value)

    db.add(
        AssessmentSnapshot(
            student_pk=student.id,
            snapshot_date=student.last_assessment_date,
            attendance_percentage=student.attendance_percentage,
            marks_percentage=student.marks_percentage,
            risk_category=student.risk_category,
            risk_score=student.risk_score,
        )
    )
    db.commit()
    db.refresh(student)
    return student


def query_students(
    db: Session,
    search: str | None = None,
    program_class: str | None = None,
    risk_category: str | None = None,
    attendance_filter: str | None = None,  # all | below_75 | ge_75
    marks_filter: str | None = None,  # all | below_50 | ge_50
    sort_by: str = "risk_score",
    sort_dir: str = "desc",
):
    query = db.query(Student)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Student.student_id.ilike(term),
                Student.full_name.ilike(term),
                Student.course.ilike(term),
                Student.program_class.ilike(term),
                Student.department.ilike(term),
                Student.instructor_name.ilike(term),
            )
        )

    if program_class and program_class != "ALL":
        query = query.filter(Student.program_class == program_class)

    if risk_category and risk_category != "ALL":
        query = query.filter(Student.risk_category == risk_category)

    if attendance_filter == "below_75":
        query = query.filter(Student.attendance_percentage < 75.0)
    elif attendance_filter == "ge_75":
        query = query.filter(Student.attendance_percentage >= 75.0)

    if marks_filter == "below_50":
        query = query.filter(Student.marks_percentage < 50.0)
    elif marks_filter == "ge_50":
        query = query.filter(Student.marks_percentage >= 50.0)

    allowed_sort = {
        "student_id": Student.student_id,
        "full_name": Student.full_name,
        "program_class": Student.program_class,
        "attendance_percentage": Student.attendance_percentage,
        "marks_percentage": Student.marks_percentage,
        "risk_category": Student.risk_category,
        "risk_score": Student.risk_score,
        "last_assessment_date": Student.last_assessment_date,
    }
    sort_col = allowed_sort.get(sort_by, Student.risk_score)
    order_fn = asc if sort_dir.lower() == "asc" else desc
    return query.order_by(order_fn(sort_col), asc(Student.student_id))


def compute_dashboard_analytics(db: Session) -> DashboardAnalyticsResponse:
    students = db.query(Student).all()
    total_students = len(students)
    low_risk = sum(1 for s in students if s.risk_category == "Low Risk")
    high_risk = sum(1 for s in students if s.risk_category == "High Risk")
    critical_risk = sum(1 for s in students if s.risk_category == "Critical Risk")
    att_below_75 = sum(1 for s in students if s.attendance_percentage < 75.0)
    marks_below_50 = sum(1 for s in students if s.marks_percentage < 50.0)

    total_alerts = db.query(func.count(StakeholderReport.id)).scalar() or 0
    pending_emails = (
        db.query(func.count(StakeholderReport.id))
        .filter(StakeholderReport.status.in_(["DRAFT", "APPROVED"]))
        .scalar()
        or 0
    )
    sent_emails = (
        db.query(func.count(StakeholderReport.id))
        .filter(StakeholderReport.status == "SENT")
        .scalar()
        or 0
    )

    avg_att = round(sum(s.attendance_percentage for s in students) / total_students, 1) if total_students else 0.0
    avg_marks = round(sum(s.marks_percentage for s in students) / total_students, 1) if total_students else 0.0

    kpis = {
        "total_students": total_students,
        "low_risk_students": low_risk,
        "high_risk_students": high_risk,
        "critical_risk_students": critical_risk,
        "attendance_below_75": att_below_75,
        "marks_below_50": marks_below_50,
        "total_alerts_generated": total_alerts,
        "emails_pending": pending_emails,
        "emails_sent": sent_emails,
        "avg_attendance": avg_att,
        "avg_marks": avg_marks,
    }

    risk_distribution = [
        {"name": "Critical Risk", "value": critical_risk, "color": "#ef4444"},
        {"name": "High Risk", "value": high_risk, "color": "#f59e0b"},
        {"name": "Low Risk", "value": low_risk, "color": "#10b981"},
    ]

    att_buckets = [
        ("<50%", 0, 50),
        ("50-64%", 50, 65),
        ("65-74.9%", 65, 75),
        ("75-84.9%", 75, 85),
        ("85-100%", 85, 100.01),
    ]
    attendance_distribution = [
        {
            "bucket": label,
            "count": sum(1 for s in students if lo <= s.attendance_percentage < hi),
            "below_threshold": hi <= 75,
        }
        for label, lo, hi in att_buckets
    ]

    marks_buckets = [
        ("<35%", 0, 35),
        ("35-49.9%", 35, 50),
        ("50-64.9%", 50, 65),
        ("65-79.9%", 65, 80),
        ("80-100%", 80, 100.01),
    ]
    marks_distribution = [
        {
            "bucket": label,
            "count": sum(1 for s in students if lo <= s.marks_percentage < hi),
            "below_threshold": hi <= 50,
        }
        for label, lo, hi in marks_buckets
    ]

    class_map: dict[str, dict] = {}
    for s in students:
        key = f"{s.program_class} ({s.semester})"
        if key not in class_map:
            class_map[key] = {
                "group": key,
                "program_class": s.program_class,
                "semester": s.semester,
                "Critical Risk": 0,
                "High Risk": 0,
                "Low Risk": 0,
                "total": 0,
            }
        class_map[key][s.risk_category] += 1
        class_map[key]["total"] += 1
    risk_by_class = sorted(class_map.values(), key=lambda x: x["group"])

    scatterplot_data = [
        {
            "id": s.id,
            "student_id": s.student_id,
            "full_name": s.full_name,
            "program_class": s.program_class,
            "attendance": round(s.attendance_percentage, 1),
            "marks": round(s.marks_percentage, 1),
            "risk_category": s.risk_category,
            "risk_score": s.risk_score,
        }
        for s in students
    ]

    # Historical trend aggregated by snapshot_date (latest snapshot per student per date)
    snapshots = db.query(AssessmentSnapshot).order_by(AssessmentSnapshot.snapshot_date.asc()).all()
    date_student_latest: dict[str, dict[int, AssessmentSnapshot]] = defaultdict(dict)
    for snap in snapshots:
        date_student_latest[snap.snapshot_date][snap.student_pk] = snap

    risk_trend = []
    for snap_date in sorted(date_student_latest.keys()):
        day_snaps = list(date_student_latest[snap_date].values())
        risk_trend.append(
            {
                "date": snap_date,
                "Critical Risk": sum(1 for d in day_snaps if d.risk_category == "Critical Risk"),
                "High Risk": sum(1 for d in day_snaps if d.risk_category == "High Risk"),
                "Low Risk": sum(1 for d in day_snaps if d.risk_category == "Low Risk"),
                "Flagged": sum(1 for d in day_snaps if d.risk_category != "Low Risk"),
                "total": len(day_snaps),
            }
        )

    classes = sorted({s.program_class for s in students})
    departments = sorted({s.department for s in students})

    return DashboardAnalyticsResponse(
        kpis=kpis,
        risk_distribution=risk_distribution,
        attendance_distribution=attendance_distribution,
        marks_distribution=marks_distribution,
        risk_by_class=risk_by_class,
        scatterplot_data=scatterplot_data,
        risk_trend=risk_trend,
        classes=classes,
        departments=departments,
    )
