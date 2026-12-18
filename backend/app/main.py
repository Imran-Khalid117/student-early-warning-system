from contextlib import asynccontextmanager
from io import BytesIO
import math
from pathlib import Path
import secrets
import re
import uuid
import shutil
import httpx

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response as FastAPIResponse, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.config import BUNDLE_ROOT, settings
from app.database import SessionLocal, get_db, init_db
from app.models import AuditLog, AssessmentSnapshot, EmailDeliveryLog, StakeholderReport, Student, User, UserSession, AcademicSession, Course, ClassSection, Enrollment, AttendanceSession, AttendanceRecord, AttendanceCorrection, StudentUserLink, TeacherSectionAssignment, CourseMaterial, Assignment, AssignmentSubmission, Quiz, QuizQuestion, QuizAttempt
from app.schemas import (
    BulkReportIdsRequest,
    AuthUserResponse,
    AuditLogResponse,
    ChangePasswordRequest,
    DashboardAnalyticsResponse,
    EmailDeliveryLogResponse,
    ImportResult,
    LoginRequest,
    PaginatedStudentsResponse,
    PaginatedAuditLogsResponse,
    ReportActionRequest,
    ReportGenerateRequest,
    ReportUpdateRequest,
    StakeholderReportResponse,
    StakeholderType,
    StudentCreate,
    StudentDetailResponse,
    StudentResponse,
    StudentUpdate,
    SessionResponse,
    AcademicSessionCreate, AcademicSessionResponse, CourseCreate, CourseResponse, SectionCreate, SectionResponse,
    EnrollmentCreate, EnrollmentResponse, AttendanceSessionCreate, AttendanceSaveRequest, AttendanceCorrectionRequest,
    AttendanceSessionResponse, AttendanceRecordResponse, AttendanceCorrectionResponse, AttendanceSummaryResponse,
    AccountProvisionRequest, AccountResponse, TeacherAssignmentRequest, MaterialCreate, MaterialResponse,
    AssignmentCreate, AssignmentResponse, SubmissionRequest, SubmissionResponse, GradeRequest, QuizCreate, QuizQuestionCreate, QuizAttemptRequest,
)
from app.services.auth_service import hash_password
from app.services.email_service import approve_report, reject_report, send_report_email
from app.services.auth_service import (
    authenticate,
    change_password,
    create_session,
    login_is_rate_limited,
    record_login_attempt,
    resolve_session,
    revoke_session,
    utcnow,
)
from app.services.audit_service import record_audit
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
    get_runtime_config,
)
from app.services.student_service import (
    compute_dashboard_analytics,
    create_student,
    query_students,
    update_student,
)
from app.services.attendance_service import create_attendance_session, save_records, finalize_session, correct_record, section_roster, session_summary, calculate_summary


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
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


PUBLIC_API_PATHS = {"/api/health", "/api/auth/login"}
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _client_ip(request: Request) -> str:
    # Intentionally ignore X-Forwarded-For unless a trusted-proxy design is added.
    return request.client.host if request.client else "unknown"


def _mutation_audit_spec(method: str, path: str) -> tuple[str, str | None, str | None] | None:
    if path.startswith("/api/auth/"):
        return None
    exact = {
        ("POST", "/api/students"): ("student.create", "student", None),
        ("DELETE", "/api/students"): ("student.clear_all", "student", None),
        ("POST", "/api/students/import"): ("student.import", "student", None),
        ("POST", "/api/students/load-sample"): ("student.sample_load", "student", None),
        ("POST", "/api/reports/generate-flagged"): ("report.generate_bulk", "report", None),
        ("POST", "/api/reports/bulk-approve"): ("report.approve_bulk", "report", None),
        ("POST", "/api/reports/bulk-send"): ("report.send_bulk", "report", None),
        ("POST", "/api/academic-sessions"): ("academic_session.create", "academic_session", None),
        ("POST", "/api/courses"): ("course.create", "course", None),
        ("POST", "/api/sections"): ("section.create", "section", None),
        ("POST", "/api/enrollments"): ("enrollment.create", "enrollment", None),
        ("POST", "/api/attendance/sessions"): ("attendance.session_create", "attendance_session", None),
    }
    if (method, path) in exact:
        return exact[(method, path)]
    patterns = [
        (r"^/api/attendance/sessions/(\d+)/records$", {"PUT": "attendance.save"}, "attendance_session"),
        (r"^/api/attendance/sessions/(\d+)/finalize$", {"POST": "attendance.finalize"}, "attendance_session"),
        (r"^/api/attendance/records/(\d+)/correct$", {"POST": "attendance.correct"}, "attendance_record"),
        (r"^/api/students/(\d+)$", {"PUT": "student.update", "DELETE": "student.delete"}, "student"),
        (r"^/api/students/(\d+)/generate-reports$", {"POST": "report.generate"}, "student"),
        (r"^/api/reports/(\d+)$", {"PUT": "report.update"}, "report"),
        (r"^/api/reports/(\d+)/(approve|reject|send)$", {"POST": "report.workflow"}, "report"),
    ]
    for pattern, actions, target_type in patterns:
        match = re.match(pattern, path)
        if match and method in actions:
            action = actions[method]
            if "approve" in path:
                action = "report.approve"
            elif "reject" in path:
                action = "report.reject"
            elif path.endswith("/send"):
                action = "report.send"
            return action, target_type, match.group(1)
    return None


@app.middleware("http")
async def enforce_admin_session(request: Request, call_next):
    path = request.url.path
    if not path.startswith("/api/") or path in PUBLIC_API_PATHS:
        return await call_next(request)

    with SessionLocal() as db:
        session = resolve_session(db, request.cookies.get(settings.session_cookie_name))
        lms_path = path.startswith(("/api/lms/", "/api/teacher/", "/api/student/", "/api/attendance/", "/api/sections/"))
        if not session or (session.user.role != "admin" and not lms_path):
            response = JSONResponse(status_code=401, content={"detail": "Authentication required"})
            response.delete_cookie(settings.session_cookie_name, path="/")
            return response
        if request.method in UNSAFE_METHODS:
            csrf_header = request.headers.get("X-CSRF-Token", "")
            if not csrf_header or not secrets.compare_digest(csrf_header, session.csrf_token):
                return JSONResponse(status_code=403, content={"detail": "Invalid CSRF token"})
        request.state.auth_session_id = session.id
        request.state.user_id = session.user.id
        request.state.username = session.user.username

    return await call_next(request)


@app.middleware("http")
async def audit_administrative_mutations(request: Request, call_next):
    spec = _mutation_audit_spec(request.method, request.url.path)
    try:
        response = await call_next(request)
    except Exception:
        if spec:
            action, target_type, target_id = spec
            with SessionLocal() as audit_db:
                record_audit(
                    audit_db,
                    action=action,
                    success=False,
                    actor_user_id=getattr(request.state, "user_id", None),
                    actor_username=getattr(request.state, "username", None),
                    target_type=target_type,
                    target_id=target_id,
                    client_ip=_client_ip(request),
                    metadata={"method": request.method, "status_code": 500},
                )
        raise
    if spec:
        action, target_type, target_id = spec
        try:
            with SessionLocal() as audit_db:
                record_audit(
                    audit_db,
                    action=action,
                    success=200 <= response.status_code < 400,
                    actor_user_id=getattr(request.state, "user_id", None),
                    actor_username=getattr(request.state, "username", None),
                    target_type=target_type,
                    target_id=target_id,
                    client_ip=_client_ip(request),
                    metadata={"method": request.method, "status_code": response.status_code},
                )
        except Exception:
            return JSONResponse(status_code=500, content={"detail": "Administrative audit recording failed"})
    return response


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


def _auth_response(session: UserSession) -> AuthUserResponse:
    return AuthUserResponse(
        id=session.user.id,
        username=session.user.username,
        role=session.user.role,
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


def _attendance_response(item: AttendanceSession):
    counts = session_summary(item)
    return AttendanceSessionResponse(
        id=item.id, section_id=item.section_id, meeting_date=item.meeting_date,
        sequence=item.sequence, status=item.status,
        records=[AttendanceRecordResponse(id=r.id, enrollment_id=r.enrollment_id, student_id=r.enrollment.student.id, student_name=r.enrollment.student.full_name, student_identifier=r.enrollment.student.student_id, status=r.status, remarks=r.remarks) for r in item.records],
        present_count=counts["PRESENT"], absent_count=counts["ABSENT"], late_count=counts["LATE"], excused_count=counts["EXCUSED"],
    )


def _role(request: Request, db: Session, *roles: str) -> User:
    user = db.get(User, request.state.user_id)
    if not user or user.role not in roles:
        raise HTTPException(403, "Insufficient permissions")
    return user


def _teacher_section(db: Session, user: User, section_id: int) -> bool:
    return user.role == "admin" or db.query(TeacherSectionAssignment).filter_by(teacher_user_id=user.id, section_id=section_id).first() is not None


@app.post("/api/admin/accounts", response_model=AccountResponse, status_code=201)
def provision_account(payload: AccountProvisionRequest, request: Request, db: Session = Depends(get_db)):
    _role(request, db, "admin")
    if payload.role == "student" and not payload.student_id:
        raise HTTPException(400, "student_id is required for student accounts")
    if payload.student_id and not db.get(Student, payload.student_id): raise HTTPException(404, "Student not found")
    if db.query(User).filter_by(username=payload.username.strip().lower()).first(): raise HTTPException(409, "Username already exists")
    user = User(username=payload.username.strip().lower(), password_hash=hash_password(payload.password), role=payload.role)
    db.add(user); db.flush()
    if payload.role == "student":
        if db.query(StudentUserLink).filter_by(student_id=payload.student_id).first(): raise HTTPException(409, "Student already linked")
        db.add(StudentUserLink(user_id=user.id, student_id=payload.student_id, verified_by=request.state.user_id))
    db.commit(); db.refresh(user); return user


@app.get("/api/admin/accounts", response_model=list[AccountResponse])
def list_accounts(request: Request, db: Session = Depends(get_db)):
    _role(request, db, "admin")
    return db.query(User).order_by(User.role, User.username).all()


@app.post("/api/admin/teacher-assignments", status_code=201)
def assign_teacher(payload: TeacherAssignmentRequest, request: Request, db: Session = Depends(get_db)):
    _role(request, db, "admin")
    teacher = db.get(User, payload.teacher_user_id)
    if not teacher or teacher.role != "teacher": raise HTTPException(400, "A teacher account is required")
    if not db.get(ClassSection, payload.section_id): raise HTTPException(404, "Section not found")
    if db.query(TeacherSectionAssignment).filter_by(teacher_user_id=teacher.id, section_id=payload.section_id).first(): raise HTTPException(409, "Already assigned")
    item = TeacherSectionAssignment(teacher_user_id=teacher.id, section_id=payload.section_id, assigned_by=request.state.user_id); db.add(item); db.commit(); db.refresh(item); return {"id": item.id, "teacher_user_id": item.teacher_user_id, "section_id": item.section_id}


@app.get("/api/admin/teacher-assignments")
def list_teacher_assignments(request: Request, db: Session = Depends(get_db)):
    _role(request, db, "admin")
    return [{"id":x.id,"teacher_user_id":x.teacher_user_id,"teacher_username":x.teacher.username,"section_id":x.section_id,"section_name":x.section.name} for x in db.query(TeacherSectionAssignment).all()]


@app.get("/api/lms/sections")
def lms_sections(request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher", "student")
    if user.role == "teacher":
        ids = [x.section_id for x in db.query(TeacherSectionAssignment).filter_by(teacher_user_id=user.id).all()]
        return db.query(ClassSection).filter(ClassSection.id.in_(ids)).all() if ids else []
    if user.role == "student":
        link = db.query(StudentUserLink).filter_by(user_id=user.id).first()
        return db.query(ClassSection).join(Enrollment).filter(Enrollment.student_id == link.student_id, Enrollment.status == "ACTIVE").all() if link else []
    return db.query(ClassSection).all()


@app.post("/api/lms/materials", response_model=MaterialResponse, status_code=201)
def create_material(payload: MaterialCreate, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher")
    if not _teacher_section(db, user, payload.section_id): raise HTTPException(403, "Section is not assigned to this teacher")
    item = CourseMaterial(**payload.model_dump(), created_by=user.id); db.add(item); db.commit(); db.refresh(item); return item


@app.post("/api/lms/materials/upload", response_model=MaterialResponse, status_code=201)
def upload_material(section_id:int, title:str, description:str = "", is_published:bool = False, request:Request = None, file:UploadFile = File(...), db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher")
    if not _teacher_section(db,user,section_id): raise HTTPException(403,"Section is not assigned")
    allowed={".pdf",".doc",".docx",".ppt",".pptx",".txt"}; suffix=Path(file.filename or "").suffix.lower()
    if suffix not in allowed: raise HTTPException(400,"Unsupported file type")
    root=Path(settings.database_url.replace("sqlite:///","")).parent / "lms_storage"; root.mkdir(parents=True,exist_ok=True); stored=root/(uuid.uuid4().hex+suffix)
    size=0
    with stored.open("wb") as out:
        while chunk:=file.file.read(1024*1024):
            size+=len(chunk)
            if size>10*1024*1024: stored.unlink(missing_ok=True); raise HTTPException(413,"File exceeds 10 MB limit")
            out.write(chunk)
    item=CourseMaterial(section_id=section_id,title=title,description=description,is_published=is_published,created_by=user.id,storage_path=str(stored),original_filename=Path(file.filename or "file").name)
    try: db.add(item); db.commit(); db.refresh(item)
    except Exception: db.rollback(); stored.unlink(missing_ok=True); raise
    return item


@app.get("/api/lms/materials", response_model=list[MaterialResponse])
def list_materials(section_id: int, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher", "student")
    if user.role == "student":
        link = db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not link or not db.query(Enrollment).filter_by(student_id=link.student_id, section_id=section_id, status="ACTIVE").first(): raise HTTPException(403, "Not enrolled")
        return db.query(CourseMaterial).filter_by(section_id=section_id, is_published=True).order_by(CourseMaterial.sort_order).all()
    if user.role == "teacher" and not _teacher_section(db, user, section_id): raise HTTPException(403, "Section is not assigned")
    return db.query(CourseMaterial).filter_by(section_id=section_id).order_by(CourseMaterial.sort_order).all()


@app.get("/api/lms/materials/{material_id}/download")
def download_material(material_id:int, request:Request, db:Session=Depends(get_db)):
    item=db.get(CourseMaterial,material_id)
    if not item or not item.storage_path: raise HTTPException(404,"Attachment not found")
    user=_role(request,db,"admin","teacher","student")
    if user.role=="teacher" and not _teacher_section(db,user,item.section_id): raise HTTPException(403,"Section is not assigned")
    if user.role=="student":
        link=db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not item.is_published or not link or not db.query(Enrollment).filter_by(student_id=link.student_id,section_id=item.section_id,status="ACTIVE").first(): raise HTTPException(403,"Material unavailable")
    path=Path(item.storage_path).resolve()
    if not path.is_file(): raise HTTPException(404,"Attachment not found")
    return FileResponse(path, filename=item.original_filename or "download")


@app.post("/api/lms/assignments", response_model=AssignmentResponse, status_code=201)
def create_assignment(payload: AssignmentCreate, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher")
    if not _teacher_section(db, user, payload.section_id): raise HTTPException(403, "Section is not assigned")
    item = Assignment(**payload.model_dump(), created_by=user.id); db.add(item); db.commit(); db.refresh(item); return item


@app.post("/api/lms/assignments/{assignment_id}/attachment")
def upload_assignment_attachment(assignment_id:int, request:Request, file:UploadFile=File(...), db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher"); item=db.get(Assignment,assignment_id)
    if not item or not _teacher_section(db,user,item.section_id): raise HTTPException(403,"Assignment unavailable")
    suffix=Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf",".doc",".docx",".ppt",".pptx",".txt"}: raise HTTPException(400,"Unsupported file type")
    root=Path(settings.database_url.replace("sqlite:///","")).parent/"lms_storage"; root.mkdir(parents=True,exist_ok=True); path=root/(uuid.uuid4().hex+suffix); size=0
    with path.open("wb") as out:
        while chunk:=file.file.read(1024*1024):
            size+=len(chunk)
            if size>10*1024*1024: path.unlink(missing_ok=True); raise HTTPException(413,"File exceeds 10 MB limit")
            out.write(chunk)
    old=item.attachment_path; item.attachment_path=str(path); item.attachment_filename=Path(file.filename or "attachment").name
    try: db.commit()
    except Exception: db.rollback(); path.unlink(missing_ok=True); raise
    if old and Path(old).exists(): Path(old).unlink(missing_ok=True)
    return {"assignment_id":item.id,"filename":item.attachment_filename}


@app.get("/api/lms/assignments", response_model=list[AssignmentResponse])
def list_assignments(section_id: int, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher", "student")
    if user.role == "student":
        link=db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not link or not db.query(Enrollment).filter_by(student_id=link.student_id, section_id=section_id, status="ACTIVE").first(): raise HTTPException(403, "Not enrolled")
        return db.query(Assignment).filter_by(section_id=section_id, is_published=True).all()
    if user.role == "teacher" and not _teacher_section(db,user,section_id): raise HTTPException(403,"Section is not assigned")
    return db.query(Assignment).filter_by(section_id=section_id).all()


@app.get("/api/lms/assignments/{assignment_id}/submissions", response_model=list[SubmissionResponse])
def list_submissions(assignment_id:int, request:Request, db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher"); assignment=db.get(Assignment,assignment_id)
    if not assignment or not _teacher_section(db,user,assignment.section_id): raise HTTPException(403,"Assignment unavailable")
    return [SubmissionResponse(id=s.id,assignment_id=s.assignment_id,student_id=s.student_id,student_name=s.student.full_name,student_identifier=s.student.student_id,text_body=s.text_body,submitted_at=s.submitted_at,marks=s.marks,feedback=s.feedback,is_published=s.is_published,original_filename=s.original_filename) for s in db.query(AssignmentSubmission).filter_by(assignment_id=assignment_id).order_by(AssignmentSubmission.submitted_at.desc())]


@app.post("/api/lms/assignments/{assignment_id}/submit")
def submit_assignment(assignment_id: int, payload: SubmissionRequest, request: Request, db: Session = Depends(get_db)):
    user=_role(request,db,"student"); link=db.query(StudentUserLink).filter_by(user_id=user.id).first(); assignment=db.get(Assignment,assignment_id)
    if not link or not assignment or not db.query(Enrollment).filter_by(student_id=link.student_id,section_id=assignment.section_id,status="ACTIVE").first() or not assignment.is_published: raise HTTPException(403,"Assignment unavailable")
    item=db.query(AssignmentSubmission).filter_by(assignment_id=assignment_id,student_id=link.student_id).first()
    if item: item.text_body=payload.text_body; item.submitted_at=utcnow()
    else: item=AssignmentSubmission(assignment_id=assignment_id,student_id=link.student_id,text_body=payload.text_body); db.add(item)
    db.commit(); db.refresh(item); return {"id":item.id,"submitted_at":item.submitted_at}


@app.post("/api/lms/assignments/{assignment_id}/submit-file")
def submit_assignment_file(assignment_id:int, request:Request, file:UploadFile=File(...), db:Session=Depends(get_db)):
    user=_role(request,db,"student"); link=db.query(StudentUserLink).filter_by(user_id=user.id).first(); assignment=db.get(Assignment,assignment_id)
    if not link or not assignment or not assignment.is_published or not db.query(Enrollment).filter_by(student_id=link.student_id,section_id=assignment.section_id,status="ACTIVE").first(): raise HTTPException(403,"Assignment unavailable")
    suffix=Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf",".doc",".docx",".ppt",".pptx",".txt"}: raise HTTPException(400,"Unsupported file type")
    root=Path(settings.database_url.replace("sqlite:///","")).parent/"lms_storage"; root.mkdir(parents=True,exist_ok=True); path=root/(uuid.uuid4().hex+suffix); size=0
    with path.open("wb") as out:
        while chunk:=file.file.read(1024*1024):
            size+=len(chunk)
            if size>10*1024*1024: path.unlink(missing_ok=True); raise HTTPException(413,"File exceeds 10 MB limit")
            out.write(chunk)
    item=db.query(AssignmentSubmission).filter_by(assignment_id=assignment_id,student_id=link.student_id).first()
    if not item: item=AssignmentSubmission(assignment_id=assignment_id,student_id=link.student_id); db.add(item)
    old=item.storage_path; item.storage_path=str(path); item.original_filename=Path(file.filename or "submission").name; item.submitted_at=utcnow()
    try: db.commit()
    except Exception: db.rollback(); path.unlink(missing_ok=True); raise
    if old and Path(old).exists(): Path(old).unlink(missing_ok=True)
    return {"id":item.id,"filename":item.original_filename}


@app.get("/api/lms/assignments/{assignment_id}/attachment")
def download_assignment_attachment(assignment_id:int, request:Request, db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher","student"); item=db.get(Assignment,assignment_id)
    if not item or not item.attachment_path: raise HTTPException(404,"Attachment not found")
    if user.role=="teacher" and not _teacher_section(db,user,item.section_id): raise HTTPException(403,"Section is not assigned")
    if user.role=="student":
        link=db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not link or not item.is_published or not db.query(Enrollment).filter_by(student_id=link.student_id,section_id=item.section_id,status="ACTIVE").first(): raise HTTPException(403,"Attachment unavailable")
    path=Path(item.attachment_path).resolve()
    if not path.is_file(): raise HTTPException(404,"Attachment not found")
    return FileResponse(path,filename=item.attachment_filename or "attachment")


@app.get("/api/lms/submissions/{submission_id}/attachment")
def download_submission_attachment(submission_id:int, request:Request, db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher","student"); item=db.get(AssignmentSubmission,submission_id)
    if not item or not item.storage_path: raise HTTPException(404,"Attachment not found")
    assignment=db.get(Assignment,item.assignment_id)
    if user.role=="teacher" and not _teacher_section(db,user,assignment.section_id): raise HTTPException(403,"Section is not assigned")
    if user.role=="student":
        link=db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not link or link.student_id!=item.student_id: raise HTTPException(403,"Attachment unavailable")
    path=Path(item.storage_path).resolve()
    if not path.is_file(): raise HTTPException(404,"Attachment not found")
    return FileResponse(path,filename=item.original_filename or "submission")


@app.post("/api/lms/submissions/{submission_id}/grade")
def grade_submission(submission_id:int,payload:GradeRequest,request:Request,db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher"); item=db.get(AssignmentSubmission,submission_id)
    if not item: raise HTTPException(404,"Submission not found")
    assignment=db.get(Assignment,item.assignment_id)
    if not _teacher_section(db,user,assignment.section_id): raise HTTPException(403,"Section is not assigned")
    if payload.marks>assignment.max_marks: raise HTTPException(400,"Marks exceed maximum")
    item.marks=payload.marks; item.feedback=payload.feedback; item.is_published=payload.publish; item.graded_by=user.id; item.graded_at=utcnow(); db.commit(); return {"id":item.id,"marks":item.marks,"published":item.is_published}


@app.post("/api/lms/quizzes", status_code=201)
def create_quiz(payload: QuizCreate, request: Request, db: Session = Depends(get_db)):
    user=_role(request,db,"admin","teacher")
    if not _teacher_section(db,user,payload.section_id): raise HTTPException(403,"Section is not assigned")
    item=Quiz(**payload.model_dump(),created_by=user.id); db.add(item); db.commit(); db.refresh(item); return {"id":item.id,"title":item.title,"section_id":item.section_id,"max_marks":item.max_marks,"is_published":item.is_published}

@app.post("/api/lms/quizzes/{quiz_id}/publish")
def publish_quiz(quiz_id: int, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher")
    quiz = db.get(Quiz, quiz_id)
    if not quiz or not _teacher_section(db, user, quiz.section_id): raise HTTPException(403, "Quiz unavailable")
    if not db.query(QuizQuestion).filter_by(quiz_id=quiz_id).count(): raise HTTPException(400, "Add at least one question before publishing")
    quiz.is_published = True; db.commit()
    return {"id": quiz.id, "published": True}


@app.post("/api/lms/quizzes/{quiz_id}/questions")
def add_quiz_question(quiz_id:int,payload:QuizQuestionCreate,request:Request,db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher"); quiz=db.get(Quiz,quiz_id)
    if not quiz or not _teacher_section(db,user,quiz.section_id): raise HTTPException(403,"Quiz unavailable")
    if payload.correct_option >= len(payload.options): raise HTTPException(400,"Invalid correct option")
    if any(not option.strip() for option in payload.options): raise HTTPException(400,"Options cannot be blank")
    q=QuizQuestion(quiz_id=quiz_id,**payload.model_dump(),sort_order=db.query(QuizQuestion).filter_by(quiz_id=quiz_id).count()); db.add(q); db.commit(); db.refresh(q); return {"id":q.id,"prompt":q.prompt,"options":q.options}


@app.get("/api/lms/quizzes")
def list_quizzes(section_id:int,request:Request,db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher","student")
    if user.role=="student":
        link=db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not link or not db.query(Enrollment).filter_by(student_id=link.student_id,section_id=section_id,status="ACTIVE").first(): raise HTTPException(403,"Not enrolled")
        now = utcnow()
        available = db.query(Quiz).filter_by(section_id=section_id,is_published=True).all()
        available = [q for q in available if (not q.available_from or now >= q.available_from) and (not q.available_until or now <= q.available_until)]
        return [{"id":q.id,"title":q.title,"instructions":q.instructions,"max_marks":q.max_marks,"max_attempts":q.max_attempts,"available_from":q.available_from,"available_until":q.available_until,"is_published":q.is_published,"questions":[{"id":x.id,"prompt":x.prompt,"options":x.options,"marks":x.marks} for x in db.query(QuizQuestion).filter_by(quiz_id=q.id).order_by(QuizQuestion.sort_order)]} for q in available]
    if user.role=="teacher" and not _teacher_section(db,user,section_id): raise HTTPException(403,"Section is not assigned")
    return db.query(Quiz).filter_by(section_id=section_id).all()


@app.post("/api/lms/quizzes/{quiz_id}/attempt")
def attempt_quiz(quiz_id:int,payload:QuizAttemptRequest,request:Request,db:Session=Depends(get_db)):
    user=_role(request,db,"student"); link=db.query(StudentUserLink).filter_by(user_id=user.id).first(); quiz=db.get(Quiz,quiz_id)
    if not link or not quiz or not quiz.is_published or not db.query(Enrollment).filter_by(student_id=link.student_id,section_id=quiz.section_id,status="ACTIVE").first(): raise HTTPException(403,"Quiz unavailable")
    now = utcnow()
    if quiz.available_from and now < quiz.available_from: raise HTTPException(403,"Quiz is not available yet")
    if quiz.available_until and now > quiz.available_until: raise HTTPException(403,"Quiz is no longer available")
    if db.query(QuizAttempt).filter_by(quiz_id=quiz_id,student_id=link.student_id).count() >= quiz.max_attempts: raise HTTPException(409,"Attempt limit reached")
    questions=db.query(QuizQuestion).filter_by(quiz_id=quiz_id).all()
    question_map = {str(q.id): q for q in questions}
    if any(key not in question_map or value < 0 or value >= len(question_map[key].options) for key, value in payload.answers.items()): raise HTTPException(400,"Invalid answer")
    score=sum(q.marks for q in questions if payload.answers.get(str(q.id))==q.correct_option)
    item=QuizAttempt(quiz_id=quiz_id,student_id=link.student_id,answers=payload.answers,score=score,is_published=False); db.add(item); db.commit(); return {"id":item.id,"score":score,"max_marks":quiz.max_marks}

@app.get("/api/lms/quizzes/{quiz_id}/attempts")
def list_quiz_attempts(quiz_id:int,request:Request,db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher"); quiz=db.get(Quiz,quiz_id)
    if not quiz or not _teacher_section(db,user,quiz.section_id): raise HTTPException(403,"Quiz unavailable")
    return [{"id":a.id,"student_id":a.student_id,"student_name":a.student.full_name,"student_identifier":a.student.student_id,"score":a.score,"max_marks":quiz.max_marks,"submitted_at":a.submitted_at,"is_published":a.is_published} for a in db.query(QuizAttempt).filter_by(quiz_id=quiz_id).order_by(QuizAttempt.submitted_at.desc())]


@app.post("/api/lms/quizzes/{quiz_id}/publish-result/{student_id}")
def publish_quiz_result(quiz_id:int, student_id:int, request:Request, db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher"); quiz=db.get(Quiz,quiz_id)
    if not quiz or not _teacher_section(db,user,quiz.section_id): raise HTTPException(403,"Quiz unavailable")
    attempt=db.query(QuizAttempt).filter_by(quiz_id=quiz_id,student_id=student_id).order_by(QuizAttempt.submitted_at.desc()).first()
    if not attempt: raise HTTPException(404,"Attempt not found")
    attempt.is_published=True; db.commit(); return {"id":attempt.id,"published":True,"score":attempt.score}


@app.get("/api/lms/gradebook")
def gradebook(section_id:int, request:Request, db:Session=Depends(get_db)):
    user=_role(request,db,"admin","teacher","student")
    student_id=None
    if user.role=="teacher" and not _teacher_section(db,user,section_id): raise HTTPException(403,"Section is not assigned")
    if user.role=="student":
        link=db.query(StudentUserLink).filter_by(user_id=user.id).first(); student_id=link.student_id if link else None
        if not student_id or not db.query(Enrollment).filter_by(student_id=student_id,section_id=section_id,status="ACTIVE").first(): raise HTTPException(403,"Not enrolled")
    enrollments=db.query(Enrollment).filter_by(section_id=section_id,status="ACTIVE").all()
    if student_id: enrollments=[e for e in enrollments if e.student_id==student_id]
    assignments=db.query(Assignment).filter_by(section_id=section_id).all(); quizzes=db.query(Quiz).filter_by(section_id=section_id).all()
    rows=[]
    for e in enrollments:
        items=[]
        for a in assignments:
            s=db.query(AssignmentSubmission).filter_by(assignment_id=a.id,student_id=e.student_id).first()
            if s and (user.role!="student" or s.is_published): items.append({"type":"assignment","id":a.id,"title":a.title,"marks":s.marks,"max_marks":a.max_marks,"published":bool(s.is_published),"feedback":s.feedback})
        for q in quizzes:
            at=db.query(QuizAttempt).filter_by(quiz_id=q.id,student_id=e.student_id,is_published=True).order_by(QuizAttempt.submitted_at.desc()).first()
            if at or user.role!="student": items.append({"type":"quiz","id":q.id,"title":q.title,"marks":at.score if at else None,"max_marks":q.max_marks,"published":bool(at and at.is_published),"feedback":None})
        rows.append({"student_id":e.student_id,"student_name":e.student.full_name,"student_identifier":e.student.student_id,"items":items})
    return rows


@app.post("/api/academic-sessions", response_model=AcademicSessionResponse, status_code=201)
def create_academic_session(payload: AcademicSessionCreate, db: Session = Depends(get_db)):
    item = AcademicSession(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return item


@app.get("/api/academic-sessions", response_model=list[AcademicSessionResponse])
def list_academic_sessions(db: Session = Depends(get_db)):
    return db.query(AcademicSession).order_by(AcademicSession.start_date.desc()).all()


@app.post("/api/courses", response_model=CourseResponse, status_code=201)
def create_course(payload: CourseCreate, db: Session = Depends(get_db)):
    if db.query(Course).filter(Course.code == payload.code.strip().upper()).first(): raise HTTPException(409, "Course code already exists")
    values = payload.model_dump(); values["code"] = payload.code.strip().upper()
    item = Course(**values); db.add(item); db.commit(); db.refresh(item); return item


@app.get("/api/courses", response_model=list[CourseResponse])
def list_courses(db: Session = Depends(get_db)):
    return db.query(Course).order_by(Course.code).all()


@app.post("/api/sections", response_model=SectionResponse, status_code=201)
def create_section(payload: SectionCreate, db: Session = Depends(get_db)):
    if not db.get(AcademicSession, payload.academic_session_id) or not db.get(Course, payload.course_id): raise HTTPException(404, "Academic session or course not found")
    item = ClassSection(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item)
    return SectionResponse(**payload.model_dump(), id=item.id, course_code=item.course.code, course_title=item.course.title, session_name=item.academic_session.name)


@app.get("/api/sections", response_model=list[SectionResponse])
def list_sections(db: Session = Depends(get_db)):
    return [SectionResponse(academic_session_id=x.academic_session_id, course_id=x.course_id, name=x.name, instructor_name=x.instructor_name, schedule_metadata=x.schedule_metadata, is_active=x.is_active, id=x.id, course_code=x.course.code, course_title=x.course.title, session_name=x.academic_session.name) for x in db.query(ClassSection).order_by(ClassSection.id.desc()).all()]


@app.post("/api/enrollments", response_model=EnrollmentResponse, status_code=201)
def enroll_student(payload: EnrollmentCreate, db: Session = Depends(get_db)):
    student, section = db.get(Student, payload.student_id), db.get(ClassSection, payload.section_id)
    if not student or not section: raise HTTPException(404, "Student or section not found")
    if payload.effective_start < section.academic_session.start_date or payload.effective_start > section.academic_session.end_date: raise HTTPException(400, "Enrollment date is outside academic session")
    if db.query(Enrollment).filter_by(student_id=payload.student_id, section_id=payload.section_id, status="ACTIVE").first(): raise HTTPException(409, "Student is already actively enrolled")
    item = Enrollment(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item)
    return EnrollmentResponse(id=item.id, student_id=item.student_id, student_name=student.full_name, student_identifier=student.student_id, section_id=item.section_id, status=item.status, effective_start=item.effective_start, effective_end=item.effective_end)


@app.get("/api/sections/{section_id}/enrollments", response_model=list[EnrollmentResponse])
def list_enrollments(section_id: int, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher", "student")
    if user.role == "teacher" and not _teacher_section(db, user, section_id): raise HTTPException(403, "Section is not assigned")
    if user.role == "student":
        link = db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not link: raise HTTPException(403, "Student profile is not linked")
        query = db.query(Enrollment).filter_by(section_id=section_id, student_id=link.student_id)
    else: query = db.query(Enrollment).filter_by(section_id=section_id)
    return [EnrollmentResponse(id=e.id, student_id=e.student_id, student_name=e.student.full_name, student_identifier=e.student.student_id, section_id=e.section_id, status=e.status, effective_start=e.effective_start, effective_end=e.effective_end) for e in query.all()]


@app.post("/api/attendance/sessions", response_model=AttendanceSessionResponse, status_code=201)
def create_attendance(payload: AttendanceSessionCreate, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher")
    if not _teacher_section(db, user, payload.section_id): raise HTTPException(403, "Section is not assigned")
    try: return _attendance_response(create_attendance_session(db, payload, request.state.user_id))
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc


@app.get("/api/attendance/sessions", response_model=list[AttendanceSessionResponse])
def list_attendance_sessions(section_id: int | None = None, request: Request = None, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher", "student") if request else None
    if user and user.role == "student": raise HTTPException(403, "Students must use their attendance history")
    if user and user.role == "teacher" and section_id and not _teacher_section(db, user, section_id): raise HTTPException(403, "Section is not assigned")
    q = db.query(AttendanceSession).order_by(AttendanceSession.meeting_date.desc())
    if section_id: q = q.filter(AttendanceSession.section_id == section_id)
    return [_attendance_response(x) for x in q.all()]


@app.get("/api/attendance/sessions/{session_id}", response_model=AttendanceSessionResponse)
def get_attendance_session(session_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(AttendanceSession, session_id)
    if not item: raise HTTPException(404, "Attendance session not found")
    user = _role(request, db, "admin", "teacher", "student")
    if user.role == "student": raise HTTPException(403, "Students must use their attendance history")
    if user.role == "teacher" and not _teacher_section(db, user, item.section_id): raise HTTPException(403, "Section is not assigned")
    return _attendance_response(item)


@app.put("/api/attendance/sessions/{session_id}/records", response_model=AttendanceSessionResponse)
def save_attendance_records(session_id: int, payload: AttendanceSaveRequest, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher")
    attendance = db.get(AttendanceSession, session_id)
    if not attendance or not _teacher_section(db, user, attendance.section_id): raise HTTPException(403, "Section is not assigned")
    try: return _attendance_response(save_records(db, session_id, payload.records))
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc


@app.post("/api/attendance/sessions/{session_id}/finalize", response_model=AttendanceSessionResponse)
def finalize_attendance(session_id: int, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher")
    attendance = db.get(AttendanceSession, session_id)
    if not attendance or not _teacher_section(db, user, attendance.section_id): raise HTTPException(403, "Section is not assigned")
    try: return _attendance_response(finalize_session(db, session_id))
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc


@app.post("/api/attendance/records/{record_id}/correct", response_model=AttendanceCorrectionResponse)
def correct_attendance(record_id: int, payload: AttendanceCorrectionRequest, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher")
    record = db.get(AttendanceRecord, record_id)
    if not record or not _teacher_section(db, user, record.attendance_session.section_id): raise HTTPException(403, "Section is not assigned")
    try: return correct_record(db, record_id, payload.new_status, payload.reason, request.state.user_id)
    except ValueError as exc: raise HTTPException(400, str(exc)) from exc


@app.get("/api/attendance/records/{record_id}/corrections", response_model=list[AttendanceCorrectionResponse])
def attendance_corrections(record_id: int, db: Session = Depends(get_db)):
    return db.query(AttendanceCorrection).filter_by(attendance_record_id=record_id).order_by(AttendanceCorrection.corrected_at.desc()).all()


@app.get("/api/attendance/summaries", response_model=list[AttendanceSummaryResponse])
def attendance_summaries(section_id: int, request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "admin", "teacher", "student")
    if user.role == "teacher" and not _teacher_section(db, user, section_id): raise HTTPException(403, "Section is not assigned")
    enrollments = db.query(Enrollment).filter_by(section_id=section_id).all()
    if user.role == "student":
        link = db.query(StudentUserLink).filter_by(user_id=user.id).first()
        if not link: raise HTTPException(403, "Student profile is not linked")
        enrollments = [e for e in enrollments if e.student_id == link.student_id]
    result = []
    for e in enrollments:
        p, l, a, x, pct = calculate_summary(db, e)
        result.append(AttendanceSummaryResponse(student_id=e.student_id, student_name=e.student.full_name, student_identifier=e.student.student_id, section_id=section_id, finalized_present=p, finalized_late=l, finalized_absent=a, finalized_excused=x, attendance_percentage=pct))
    return result


@app.get("/api/attendance/my-history")
def my_attendance_history(request: Request, db: Session = Depends(get_db)):
    user = _role(request, db, "student")
    link = db.query(StudentUserLink).filter_by(user_id=user.id).first()
    if not link: raise HTTPException(403, "Student profile is not linked")
    rows = db.query(AttendanceRecord).join(AttendanceSession).join(ClassSection).filter(AttendanceSession.status == "FINALIZED").all()
    # AttendanceRecord is keyed by enrollment; resolve ownership through the enrollment relation.
    rows = [r for r in rows if r.enrollment.student_id == link.student_id]
    return [{"record_id": r.id, "meeting_date": r.attendance_session.meeting_date, "section_id": r.attendance_session.section_id, "section_name": r.attendance_session.section.name, "course_code": r.attendance_session.section.course.code, "sequence": r.attendance_session.sequence, "status": r.status, "remarks": r.remarks} for r in rows]


@app.post("/api/auth/login", response_model=AuthUserResponse)
def login(payload: LoginRequest, request: Request, response: FastAPIResponse, db: Session = Depends(get_db)):
    client_ip = _client_ip(request)
    if login_is_rate_limited(db, payload.username, client_ip):
        record_audit(
            db,
            action="auth.login",
            success=False,
            target_type="user",
            client_ip=client_ip,
            metadata={"reason": "rate_limited"},
        )
        raise HTTPException(status_code=429, detail="Too many login attempts; try again later")
    user = authenticate(db, payload.username, payload.password)
    if not user or user.role not in {"admin", "teacher", "student"}:
        record_login_attempt(db, payload.username, client_ip, False)
        record_audit(
            db,
            action="auth.login",
            success=False,
            target_type="user",
            client_ip=client_ip,
            metadata={"reason": "invalid_credentials"},
        )
        raise HTTPException(status_code=401, detail="Invalid username or password")
    record_login_attempt(db, payload.username, client_ip, True)
    token, session = create_session(db, user)
    record_audit(
        db,
        action="auth.login",
        success=True,
        actor=user,
        target_type="session",
        target_id=session.id,
        client_ip=client_ip,
    )
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_hours * 60 * 60,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return _auth_response(session)


@app.get("/api/auth/me", response_model=AuthUserResponse)
def current_user(request: Request, db: Session = Depends(get_db)):
    session = db.query(UserSession).filter(UserSession.id == request.state.auth_session_id).first()
    if not session:
        raise HTTPException(status_code=401, detail="Authentication required")
    return _auth_response(session)


@app.post("/api/auth/logout")
def logout(request: Request, response: FastAPIResponse, db: Session = Depends(get_db)):
    session = db.query(UserSession).filter(UserSession.id == request.state.auth_session_id).first()
    if session:
        user = session.user
        revoke_session(db, session)
        record_audit(
            db,
            action="auth.logout",
            success=True,
            actor=user,
            target_type="session",
            target_id=session.id,
            client_ip=_client_ip(request),
        )
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return {"message": "Logged out"}


@app.post("/api/auth/change-password")
def change_own_password(
    payload: ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == request.state.user_id).first()
    try:
        revoked = change_password(
            db,
            user,
            payload.current_password,
            payload.new_password,
            payload.confirm_password,
            request.state.auth_session_id,
        )
    except ValueError as exc:
        record_audit(
            db,
            action="auth.password_change",
            success=False,
            actor=user,
            target_type="user",
            target_id=user.id,
            client_ip=_client_ip(request),
            metadata={"reason": "validation_failed"},
        )
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    record_audit(
        db,
        action="auth.password_change",
        success=True,
        actor=user,
        target_type="user",
        target_id=user.id,
        client_ip=_client_ip(request),
        metadata={"revoked_sessions": revoked},
    )
    return {"message": "Password changed successfully", "revoked_sessions": revoked}


@app.get("/api/auth/sessions", response_model=list[SessionResponse])
def list_active_sessions(request: Request, db: Session = Depends(get_db)):
    now = utcnow()
    sessions = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == request.state.user_id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        .order_by(UserSession.created_at.desc())
        .all()
    )
    return [
        SessionResponse(
            id=session.id,
            created_at=session.created_at,
            expires_at=session.expires_at,
            last_seen_at=session.last_seen_at,
            current=session.id == request.state.auth_session_id,
        )
        for session in sessions
    ]


@app.delete("/api/auth/sessions/{session_id}")
def revoke_other_session(session_id: int, request: Request, db: Session = Depends(get_db)):
    if session_id == request.state.auth_session_id:
        raise HTTPException(status_code=400, detail="Use logout to revoke the current session")
    session = db.query(UserSession).filter(
        UserSession.id == session_id,
        UserSession.user_id == request.state.user_id,
        UserSession.revoked_at.is_(None),
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Active session not found")
    session.revoked_at = utcnow()
    db.commit()
    actor = db.query(User).filter(User.id == request.state.user_id).first()
    record_audit(
        db,
        action="auth.session_revoke",
        success=True,
        actor=actor,
        target_type="session",
        target_id=session_id,
        client_ip=_client_ip(request),
    )
    return {"message": "Session revoked"}


@app.post("/api/auth/sessions/revoke-others")
def revoke_all_other_sessions(request: Request, db: Session = Depends(get_db)):
    count = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == request.state.user_id,
            UserSession.id != request.state.auth_session_id,
            UserSession.revoked_at.is_(None),
        )
        .update({UserSession.revoked_at: utcnow()}, synchronize_session=False)
    )
    db.commit()
    actor = db.query(User).filter(User.id == request.state.user_id).first()
    record_audit(
        db,
        action="auth.sessions_revoke_others",
        success=True,
        actor=actor,
        target_type="session",
        client_ip=_client_ip(request),
        metadata={"revoked_count": count},
    )
    return {"revoked_count": count}


@app.get("/api/health")
async def health_check():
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
    try:
        # Bulk deletes bypass SQLAlchemy relationship cascades, so delete every
        # dependent table explicitly in FK order inside one transaction.
        db.query(EmailDeliveryLog).delete(synchronize_session=False)
        db.query(StakeholderReport).delete(synchronize_session=False)
        db.query(AssessmentSnapshot).delete(synchronize_session=False)
        db.query(Student).delete(synchronize_session=False)
        db.commit()
    except Exception:
        db.rollback()
        raise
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


@app.get("/api/audit-logs", response_model=PaginatedAuditLogsResponse)
def list_audit_logs(
    action: str | None = None,
    success: bool | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if success is not None:
        query = query.filter(AuditLog.success == success)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (AuditLog.actor_username.ilike(term))
            | (AuditLog.action.ilike(term))
            | (AuditLog.target_type.ilike(term))
            | (AuditLog.target_id.ilike(term))
        )
    total = query.count()
    total_pages = max(1, math.ceil(total / page_size))
    events = (
        query.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedAuditLogsResponse(
        items=[
            AuditLogResponse(
                id=event.id,
                timestamp=event.timestamp,
                actor_user_id=event.actor_user_id,
                actor_username=event.actor_username,
                action=event.action,
                target_type=event.target_type,
                target_id=event.target_id,
                success=event.success,
                client_ip=event.client_ip,
                metadata=event.metadata_json,
            )
            for event in events
        ],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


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
