from contextlib import asynccontextmanager
from io import BytesIO
import math
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.config import BUNDLE_ROOT, settings
from app.database import get_db, init_db
from app.models import EmailDeliveryLog, StakeholderReport, Student
from app.schemas import (
    BulkReportIdsRequest,
    DashboardAnalyticsResponse,
    EmailDeliveryLogResponse,
    ImportResult,
    PaginatedStudentsResponse,
    ReportActionRequest,
    ReportGenerateRequest,
    ReportUpdateRequest,
    StakeholderReportResponse,
    StakeholderType,
    StudentCreate,
    StudentDetailResponse,
    StudentResponse,
    StudentUpdate,
    SystemSettingsResponse,
    SystemSettingsUpdate,
)
from app.services.email_service import approve_report, reject_report, send_report_email
from app.services.genai_service import (
    generate_stakeholder_communication,
    resolve_provider,
)
from app.services.import_export import (
    export_students_csv,
    export_students_excel,
    import_students_from_file,
)
from app.services.risk_engine import build_xai_explanation
from app.services.sample_data import (
    get_sample_csv_bytes,
    get_sample_excel_bytes,
    load_sample_dataset,
)
from app.services.settings_service import (
    get_public_settings,
    get_runtime_config,
    update_runtime_settings,
)
from app.services.student_service import (
    compute_dashboard_analytics,
    create_student,
    query_students,
    update_student,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="An Explainable Generative AI Framework for Automated Early Academy Risk Detection and Multi-Stakeholder Communication",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize_report(report: StakeholderReport, student: Student | None = None) -> StakeholderReportResponse:
    st = student or report.student
    return StakeholderReportResponse(
        id=report.id,
        student_pk=report.student_pk,
        student_id=st.student_id if st else None,
        student_name=st.full_name if st else None,
        risk_category=st.risk_category if st else report.risk_category_at_generation,
        stakeholder_type=report.stakeholder_type,
        recipient_name=report.recipient_name,
        recipient_email=report.recipient_email,
        subject=report.subject,
        body=report.body,
        provider_used=report.provider_used,
        model_used=report.model_used,
        risk_category_at_generation=report.risk_category_at_generation,
        fact_snapshot=report.fact_snapshot or {},
        status=report.status,
        approved_by=report.approved_by,
        approved_at=report.approved_at,
        sent_at=report.sent_at,
        error_message=report.error_message,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


def _recipient_for_stakeholder(student: Student, stakeholder_type: StakeholderType) -> tuple[str, str]:
    if stakeholder_type == "instructor":
        return student.instructor_name, student.instructor_email
    if stakeholder_type == "hod":
        return student.hod_name, student.hod_email
    return student.parent_name, student.parent_email


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "developer": settings.developer,
    }


@app.get("/api/dashboard", response_model=DashboardAnalyticsResponse)
def get_dashboard_analytics(db: Session = Depends(get_db)):
    return compute_dashboard_analytics(db)


@app.get("/api/students", response_model=PaginatedStudentsResponse)
def list_students(
    search: str | None = None,
    program_class: str | None = None,
    risk_category: str | None = None,
    attendance_filter: str | None = None,
    marks_filter: str | None = None,
    sort_by: str = "risk_score",
    sort_dir: str = "desc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = query_students(
        db=db,
        search=search,
        program_class=program_class,
        risk_category=risk_category,
        attendance_filter=attendance_filter,
        marks_filter=marks_filter,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    total = q.count()
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    items = q.offset(offset).limit(page_size).all()
    return PaginatedStudentsResponse(
        items=[StudentResponse.model_validate(s) for s in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/api/students/export/csv")
def export_filtered_csv(
    search: str | None = None,
    program_class: str | None = None,
    risk_category: str | None = None,
    attendance_filter: str | None = None,
    marks_filter: str | None = None,
    sort_by: str = "risk_score",
    sort_dir: str = "desc",
    db: Session = Depends(get_db),
):
    students = query_students(
        db=db,
        search=search,
        program_class=program_class,
        risk_category=risk_category,
        attendance_filter=attendance_filter,
        marks_filter=marks_filter,
        sort_by=sort_by,
        sort_dir=sort_dir,
    ).all()
    payload = export_students_csv(students)
    return Response(
        content=payload,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=student_risk_report.csv"},
    )


@app.get("/api/students/export/xlsx")
def export_filtered_xlsx(
    search: str | None = None,
    program_class: str | None = None,
    risk_category: str | None = None,
    attendance_filter: str | None = None,
    marks_filter: str | None = None,
    sort_by: str = "risk_score",
    sort_dir: str = "desc",
    db: Session = Depends(get_db),
):
    students = query_students(
        db=db,
        search=search,
        program_class=program_class,
        risk_category=risk_category,
        attendance_filter=attendance_filter,
        marks_filter=marks_filter,
        sort_by=sort_by,
        sort_dir=sort_dir,
    ).all()
    payload = export_students_excel(students)
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=student_risk_report.xlsx"},
    )


@app.get("/api/students/sample-csv")
def download_sample_csv():
    return Response(
        content=get_sample_csv_bytes(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sample_students_36.csv"},
    )


@app.get("/api/students/sample-xlsx")
def download_sample_xlsx():
    return Response(
        content=get_sample_excel_bytes(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=sample_students_36.xlsx"},
    )


@app.post("/api/students/load-sample")
def load_sample_endpoint(db: Session = Depends(get_db)):
    summary = load_sample_dataset(db)
    return {"message": "Sample dataset loaded successfully", **summary}


@app.post("/api/students/import", response_model=ImportResult)
async def import_students_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        return import_students_from_file(db, file.filename or "upload.csv", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse uploaded file: {exc}") from exc


@app.post("/api/students", response_model=StudentDetailResponse, status_code=201)
def create_student_endpoint(payload: StudentCreate, db: Session = Depends(get_db)):
    try:
        student = create_student(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return get_student_detail(student.id, db)


@app.get("/api/students/{student_pk}", response_model=StudentDetailResponse)
def get_student_detail(student_pk: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_pk).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    xai = build_xai_explanation(
        student_id=student.student_id,
        full_name=student.full_name,
        attendance_pct=student.attendance_percentage,
        marks_pct=student.marks_percentage,
        classes_attended=student.classes_attended,
        total_classes_held=student.total_classes_held,
        obtained_marks=student.obtained_marks,
        total_marks=student.total_marks,
    )
    reports = (
        db.query(StakeholderReport)
        .filter(StakeholderReport.student_pk == student.id)
        .order_by(StakeholderReport.created_at.desc())
        .all()
    )
    base = StudentResponse.model_validate(student)
    return StudentDetailResponse(
        **base.model_dump(),
        xai=xai,
        reports=[_serialize_report(r, student) for r in reports],
    )


@app.put("/api/students/{student_pk}", response_model=StudentDetailResponse)
def update_student_endpoint(
    student_pk: int,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_pk).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    try:
        update_student(db, student, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return get_student_detail(student_pk, db)


@app.delete("/api/students/{student_pk}")
def delete_student_endpoint(student_pk: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_pk).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    db.delete(student)
    db.commit()
    return {"message": f"Deleted student {student.student_id}"}


@app.delete("/api/students")
def clear_all_students(db: Session = Depends(get_db)):
    db.query(EmailDeliveryLog).delete()
    db.query(StakeholderReport).delete()
    db.query(Student).delete()
    db.commit()
    return {"message": "All student records and alerts cleared"}


def _generate_reports_for_student(
    db: Session,
    student: Student,
    stakeholder_types: list[StakeholderType],
    regenerate: bool,
) -> list[StakeholderReport]:
    cfg = get_runtime_config(db)
    xai = build_xai_explanation(
        student_id=student.student_id,
        full_name=student.full_name,
        attendance_pct=student.attendance_percentage,
        marks_pct=student.marks_percentage,
        classes_attended=student.classes_attended,
        total_classes_held=student.total_classes_held,
        obtained_marks=student.obtained_marks,
        total_marks=student.total_marks,
    )

    generated: list[StakeholderReport] = []
    for st_type in stakeholder_types:
        existing_draft = (
            db.query(StakeholderReport)
            .filter(
                StakeholderReport.student_pk == student.id,
                StakeholderReport.stakeholder_type == st_type,
                StakeholderReport.status.in_(["DRAFT", "APPROVED"]),
            )
            .first()
        )
        if existing_draft and not regenerate:
            generated.append(existing_draft)
            continue

        comm, facts = generate_stakeholder_communication(
            student=student,
            xai=xai,
            stakeholder_type=st_type,
            cfg=cfg,
        )
        recipient_name, recipient_email = _recipient_for_stakeholder(student, st_type)

        if existing_draft and regenerate:
            existing_draft.recipient_name = recipient_name
            existing_draft.recipient_email = recipient_email
            existing_draft.subject = comm.subject
            existing_draft.body = comm.body
            existing_draft.provider_used = comm.provider_used
            existing_draft.model_used = comm.model_used
            existing_draft.risk_category_at_generation = xai.risk_category
            existing_draft.fact_snapshot = facts
            existing_draft.status = "DRAFT"
            existing_draft.approved_by = None
            existing_draft.approved_at = None
            existing_draft.error_message = comm.fallback_reason
            db.commit()
            db.refresh(existing_draft)
            generated.append(existing_draft)
        else:
            report = StakeholderReport(
                student_pk=student.id,
                stakeholder_type=st_type,
                recipient_name=recipient_name,
                recipient_email=recipient_email,
                subject=comm.subject,
                body=comm.body,
                provider_used=comm.provider_used,
                model_used=comm.model_used,
                risk_category_at_generation=xai.risk_category,
                fact_snapshot=facts,
                status="DRAFT",
                error_message=comm.fallback_reason,
            )
            db.add(report)
            db.commit()
            db.refresh(report)
            generated.append(report)

    return generated


@app.post("/api/students/{student_pk}/generate-reports", response_model=list[StakeholderReportResponse])
def generate_student_reports(
    student_pk: int,
    payload: ReportGenerateRequest | None = None,
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_pk).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    req = payload or ReportGenerateRequest()
    reports = _generate_reports_for_student(
        db=db,
        student=student,
        stakeholder_types=req.stakeholder_types,
        regenerate=req.regenerate,
    )
    return [_serialize_report(r, student) for r in reports]


@app.post("/api/reports/generate-flagged")
def generate_flagged_reports(
    regenerate: bool = False,
    db: Session = Depends(get_db),
):
    flagged = (
        db.query(Student)
        .filter(Student.risk_category.in_(["Critical Risk", "High Risk"]))
        .all()
    )
    total_reports = 0
    for student in flagged:
        created = _generate_reports_for_student(
            db=db,
            student=student,
            stakeholder_types=["instructor", "hod", "parent"],
            regenerate=regenerate,
        )
        total_reports += len(created)
    return {
        "flagged_students": len(flagged),
        "reports_ready": total_reports,
    }


@app.get("/api/reports", response_model=list[StakeholderReportResponse])
def list_reports(
    status: str | None = None,
    stakeholder_type: str | None = None,
    risk_category: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(StakeholderReport).join(Student)
    if status and status != "ALL":
        q = q.filter(StakeholderReport.status == status)
    if stakeholder_type and stakeholder_type != "ALL":
        q = q.filter(StakeholderReport.stakeholder_type == stakeholder_type)
    if risk_category and risk_category != "ALL":
        q = q.filter(Student.risk_category == risk_category)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            (Student.full_name.ilike(term))
            | (Student.student_id.ilike(term))
            | (StakeholderReport.recipient_email.ilike(term))
            | (StakeholderReport.subject.ilike(term))
        )
    reports = q.order_by(StakeholderReport.updated_at.desc()).all()
    return [_serialize_report(r) for r in reports]


@app.put("/api/reports/{report_id}", response_model=StakeholderReportResponse)
def edit_report(
    report_id: int,
    payload: ReportUpdateRequest,
    db: Session = Depends(get_db),
):
    report = db.query(StakeholderReport).filter(StakeholderReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.status == "SENT":
        raise HTTPException(status_code=400, detail="Sent reports cannot be modified")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(report, field, val)
    db.commit()
    db.refresh(report)
    return _serialize_report(report)


@app.post("/api/reports/{report_id}/approve", response_model=StakeholderReportResponse)
def approve_report_endpoint(
    report_id: int,
    payload: ReportActionRequest | None = None,
    db: Session = Depends(get_db),
):
    report = db.query(StakeholderReport).filter(StakeholderReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    req = payload or ReportActionRequest()
    updated = approve_report(db, report, approved_by=req.approved_by)
    return _serialize_report(updated)


@app.post("/api/reports/{report_id}/reject", response_model=StakeholderReportResponse)
def reject_report_endpoint(
    report_id: int,
    payload: ReportActionRequest | None = None,
    db: Session = Depends(get_db),
):
    report = db.query(StakeholderReport).filter(StakeholderReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    req = payload or ReportActionRequest()
    try:
        updated = reject_report(db, report, approved_by=req.approved_by)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _serialize_report(updated)


@app.post("/api/reports/{report_id}/send")
def send_report_endpoint(
    report_id: int,
    auto_approve: bool = False,
    db: Session = Depends(get_db),
):
    report = db.query(StakeholderReport).filter(StakeholderReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    cfg = get_runtime_config(db)
    try:
        log = send_report_email(db, report, cfg, auto_approve_if_draft=auto_approve)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "report": _serialize_report(report),
        "delivery_log": EmailDeliveryLogResponse.model_validate(log),
    }


@app.post("/api/reports/bulk-approve")
def bulk_approve_reports(payload: BulkReportIdsRequest, db: Session = Depends(get_db)):
    reports = db.query(StakeholderReport).filter(StakeholderReport.id.in_(payload.report_ids)).all()
    count = 0
    for r in reports:
        if r.status != "SENT":
            approve_report(db, r, approved_by=payload.approved_by)
            count += 1
    return {"approved_count": count}


@app.post("/api/reports/bulk-send")
def bulk_send_reports(
    payload: BulkReportIdsRequest,
    auto_approve: bool = True,
    db: Session = Depends(get_db),
):
    reports = db.query(StakeholderReport).filter(StakeholderReport.id.in_(payload.report_ids)).all()
    cfg = get_runtime_config(db)
    sent = 0
    failed = 0
    for r in reports:
        if r.status == "SENT" or r.status == "REJECTED":
            continue
        try:
            log = send_report_email(
                db,
                r,
                cfg,
                auto_approve_if_draft=auto_approve,
                approved_by=payload.approved_by,
            )
            if log.delivery_status == "SENT":
                sent += 1
            else:
                failed += 1
        except ValueError:
            failed += 1
    return {"sent_count": sent, "failed_count": failed}


@app.get("/api/email-logs", response_model=list[EmailDeliveryLogResponse])
def list_email_logs(db: Session = Depends(get_db)):
    logs = db.query(EmailDeliveryLog).order_by(EmailDeliveryLog.sent_at.desc()).limit(250).all()
    return [EmailDeliveryLogResponse.model_validate(l) for l in logs]


@app.get("/api/settings", response_model=SystemSettingsResponse)
def get_settings_endpoint(db: Session = Depends(get_db)):
    return get_public_settings(db)


@app.put("/api/settings", response_model=SystemSettingsResponse)
def update_settings_endpoint(payload: SystemSettingsUpdate, db: Session = Depends(get_db)):
    return update_runtime_settings(db, payload)


@app.post("/api/settings/test-llm")
def test_llm_connection(db: Session = Depends(get_db)):
    cfg = get_runtime_config(db)
    provider = resolve_provider(cfg)
    sample_facts = {
        "student_id": "TEST-001",
        "full_name": "Ahmed Khan",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures",
        "last_assessment_date": "2026-11-24",
        "instructor_name": "Dr. Sanaullah Malik",
        "hod_name": "Prof. Farhan Qureshi",
        "parent_name": "Tariq Khan",
        "classes_attended": 29,
        "total_classes_held": 50,
        "attendance_percentage": 58.0,
        "required_attendance_percentage": 75.0,
        "attendance_deficit_percentage_points": 17.0,
        "obtained_marks": 42,
        "total_marks": 100,
        "marks_percentage": 42.0,
        "required_marks_percentage": 50.0,
        "marks_deficit_percentage_points": 8.0,
        "risk_category": "Critical Risk",
        "supplementary_risk_score_out_of_100": 51.6,
        "violated_criteria": ["Attendance Below 75%", "Academic Marks Below 50%"],
        "deterministic_reasons": [
            "Attendance is 58.0%, which is 17.0 percentage points below the required 75% threshold.",
            "Academic performance is 42.0%, which is 8.0 percentage points below the minimum target of 50%.",
        ],
        "urgency_level": "Immediate Escalation",
        "suggested_supportive_interventions": ["Schedule an academic check-in."],
    }
    try:
        comm = provider.generate_email("instructor", sample_facts)
        return {
            "ok": True,
            "configured_provider": cfg.llm_provider,
            "active_provider": comm.provider_used,
            "model_used": comm.model_used,
            "fallback_reason": comm.fallback_reason,
            "sample_subject": comm.subject,
        }
    except Exception as exc:
        return {
            "ok": False,
            "configured_provider": cfg.llm_provider,
            "active_provider": "template_fallback",
            "error": str(exc),
        }


# Serve built frontend static files (works in both source mode and PyInstaller EXE)
FRONTEND_DIST = BUNDLE_ROOT / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        target = FRONTEND_DIST / full_path
        if target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
