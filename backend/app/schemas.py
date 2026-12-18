from datetime import date, datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


RiskCategory = Literal["Critical Risk", "High Risk", "Low Risk"]
StakeholderType = Literal["instructor", "hod", "parent"]
ReportStatus = Literal["DRAFT", "APPROVED", "SENT", "FAILED", "REJECTED"]


class StudentBase(BaseModel):
    student_id: str = Field(..., min_length=2, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=160)
    student_email: EmailStr
    parent_name: str = Field(..., min_length=2, max_length=160)
    parent_email: EmailStr
    phone_number: str | None = Field(default=None, max_length=40)

    department: str = Field(..., min_length=2, max_length=120)
    program_class: str = Field(..., min_length=2, max_length=120)
    semester: str = Field(..., min_length=1, max_length=64)
    course: str = Field(..., min_length=2, max_length=160)

    instructor_name: str = Field(..., min_length=2, max_length=160)
    instructor_email: EmailStr
    hod_name: str = Field(..., min_length=2, max_length=160)
    hod_email: EmailStr

    total_classes_held: int = Field(..., gt=0, description="Must be greater than 0 to avoid division by zero")
    classes_attended: int = Field(..., ge=0)
    total_marks: float = Field(..., gt=0, description="Must be greater than 0 to avoid division by zero")
    obtained_marks: float = Field(..., ge=0)
    last_assessment_date: str = Field(..., min_length=4, max_length=32)

    @model_validator(mode="after")
    def validate_counts(self) -> "StudentBase":
        if self.classes_attended > self.total_classes_held:
            raise ValueError("classes_attended cannot exceed total_classes_held")
        if self.obtained_marks > self.total_marks:
            raise ValueError("obtained_marks cannot exceed total_marks")
        return self


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    student_email: EmailStr | None = None
    parent_name: str | None = Field(default=None, min_length=2, max_length=160)
    parent_email: EmailStr | None = None
    phone_number: str | None = Field(default=None, max_length=40)

    department: str | None = Field(default=None, min_length=2, max_length=120)
    program_class: str | None = Field(default=None, min_length=2, max_length=120)
    semester: str | None = Field(default=None, min_length=1, max_length=64)
    course: str | None = Field(default=None, min_length=2, max_length=160)

    instructor_name: str | None = Field(default=None, min_length=2, max_length=160)
    instructor_email: EmailStr | None = None
    hod_name: str | None = Field(default=None, min_length=2, max_length=160)
    hod_email: EmailStr | None = None

    total_classes_held: int | None = Field(default=None, gt=0)
    classes_attended: int | None = Field(default=None, ge=0)
    total_marks: float | None = Field(default=None, gt=0)
    obtained_marks: float | None = Field(default=None, ge=0)
    last_assessment_date: str | None = Field(default=None, min_length=4, max_length=32)


class FeatureContribution(BaseModel):
    feature: str
    actual_value: float
    threshold_value: float
    deficit: float
    margin: float
    violated: bool
    violation_points: float
    deficit_points: float
    total_points: float
    share_percentage: float
    description: str


class RuleEvaluation(BaseModel):
    rule_id: str
    condition: str
    triggered: bool
    detail: str


class XAIExplanation(BaseModel):
    student_id: str
    full_name: str
    method: str
    formula_description: str
    risk_category: RiskCategory
    supplementary_risk_score: float
    proximity_warning: bool
    proximity_note: str | None

    actual_attendance: float
    required_attendance: float
    attendance_deficit: float
    attendance_margin: float

    actual_marks: float
    required_marks: float
    marks_deficit: float
    marks_margin: float

    violated_criteria: list[str]
    human_reasons: list[str]
    summary_explanation: str
    rule_trace: list[RuleEvaluation]
    feature_contributions: list[FeatureContribution]
    suggested_interventions: list[str]
    urgency_level: str


class StudentResponse(BaseModel):
    id: int
    student_id: str
    full_name: str
    student_email: str
    parent_name: str
    parent_email: str
    phone_number: str | None

    department: str
    program_class: str
    semester: str
    course: str

    instructor_name: str
    instructor_email: str
    hod_name: str
    hod_email: str

    total_classes_held: int
    classes_attended: int
    attendance_percentage: float
    total_marks: float
    obtained_marks: float
    marks_percentage: float

    risk_category: str
    risk_score: float
    risk_explanation: str
    violated_criteria: list[str]
    last_assessment_date: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class StudentDetailResponse(StudentResponse):
    xai: XAIExplanation
    reports: list["StakeholderReportResponse"] = []


class PaginatedStudentsResponse(BaseModel):
    items: list[StudentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ImportRowError(BaseModel):
    row_number: int
    student_id: str | None = None
    error: str


class ImportResult(BaseModel):
    total_rows: int
    created_count: int
    updated_count: int
    failed_count: int
    errors: list[ImportRowError]


class StakeholderReportResponse(BaseModel):
    id: int
    student_pk: int
    student_id: str | None = None
    student_name: str | None = None
    risk_category: str | None = None
    stakeholder_type: str
    recipient_name: str
    recipient_email: str
    subject: str
    body: str
    provider_used: str
    model_used: str
    risk_category_at_generation: str
    fact_snapshot: dict[str, Any]
    status: str
    approved_by: str | None
    approved_at: datetime | None
    sent_at: datetime | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportGenerateRequest(BaseModel):
    stakeholder_types: list[StakeholderType] = ["instructor", "hod", "parent"]
    regenerate: bool = False


class ReportUpdateRequest(BaseModel):
    subject: str | None = Field(default=None, min_length=3, max_length=300)
    body: str | None = Field(default=None, min_length=10)
    recipient_email: EmailStr | None = None
    recipient_name: str | None = None


class ReportActionRequest(BaseModel):
    approved_by: str = "Academic Coordinator"


class BulkReportIdsRequest(BaseModel):
    report_ids: list[int]
    approved_by: str = "Academic Coordinator"


class EmailDeliveryLogResponse(BaseModel):
    id: int
    report_id: int
    student_id: str
    stakeholder_type: str
    recipient_email: str
    subject: str
    delivery_mode: str
    delivery_status: str
    message_id: str
    detail: str
    sent_at: datetime

    model_config = {"from_attributes": True}


class DashboardAnalyticsResponse(BaseModel):
    kpis: dict[str, int | float]
    risk_distribution: list[dict[str, Any]]
    attendance_distribution: list[dict[str, Any]]
    marks_distribution: list[dict[str, Any]]
    risk_by_class: list[dict[str, Any]]
    scatterplot_data: list[dict[str, Any]]
    risk_trend: list[dict[str, Any]]
    classes: list[str]
    departments: list[str]


class SystemSettingsResponse(BaseModel):
    llm_provider: str
    gemini_model: str
    gemini_api_key_set: bool
    openai_base_url: str
    openai_model: str
    openai_api_key_set: bool
    ollama_base_url: str
    ollama_model: str
    bedrock_region: str
    bedrock_model: str

    smtp_enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password_set: bool
    smtp_use_tls: bool
    smtp_from_email: str
    smtp_from_name: str


class SystemSettingsUpdate(BaseModel):
    llm_provider: Literal["template", "gemini", "openai", "ollama", "bedrock"] | None = None
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_model: str | None = None
    ollama_base_url: str | None = None
    ollama_model: str | None = None
    bedrock_region: str | None = None
    bedrock_model: str | None = None

    smtp_enabled: bool | None = None
    smtp_host: str | None = None
    smtp_port: int | None = None
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str | None = None


class SmtpTestRequest(BaseModel):
    recipient_email: EmailStr


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=1, max_length=1024)


class AuthUserResponse(BaseModel):
    id: int
    username: str
    role: str
    csrf_token: str
    expires_at: datetime


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=1024)
    new_password: str = Field(..., min_length=12, max_length=1024)
    confirm_password: str = Field(..., min_length=12, max_length=1024)


class SessionResponse(BaseModel):
    id: int
    created_at: datetime
    expires_at: datetime
    last_seen_at: datetime
    current: bool


class AuditLogResponse(BaseModel):
    id: int
    timestamp: datetime
    actor_user_id: int | None
    actor_username: str | None
    action: str
    target_type: str | None
    target_id: str | None
    success: bool
    client_ip: str | None
    metadata: dict[str, Any]


class AccountProvisionRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=12, max_length=1024)
    role: Literal["teacher", "student"]
    student_id: int | None = None


class AccountResponse(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool


class TeacherAssignmentRequest(BaseModel):
    teacher_user_id: int
    section_id: int


class MaterialCreate(BaseModel):
    section_id: int
    title: str = Field(..., min_length=1, max_length=240)
    description: str = ""
    resource_url: str | None = None
    is_published: bool = False
    sort_order: int = 0


class MaterialResponse(MaterialCreate):
    id: int
    created_by: int
    original_filename: str | None = None
    model_config = ConfigDict(from_attributes=True)


class AssignmentCreate(BaseModel):
    section_id: int
    title: str = Field(..., min_length=1, max_length=240)
    instructions: str = ""
    max_marks: float = Field(..., gt=0)
    due_at: datetime
    is_published: bool = False


class AssignmentResponse(AssignmentCreate):
    id: int
    created_by: int
    model_config = ConfigDict(from_attributes=True)


class SubmissionRequest(BaseModel):
    text_body: str = ""


class GradeRequest(BaseModel):
    marks: float = Field(..., ge=0)
    feedback: str = ""
    publish: bool = False


class SubmissionResponse(BaseModel):
    id: int
    assignment_id: int
    student_id: int
    student_name: str
    student_identifier: str
    text_body: str
    submitted_at: datetime
    marks: float | None = None
    feedback: str | None = None
    is_published: bool
    original_filename: str | None = None
    model_config = ConfigDict(from_attributes=True)


class QuizCreate(BaseModel):
    section_id: int
    title: str = Field(..., min_length=1, max_length=240)
    instructions: str = ""
    max_marks: float = Field(..., gt=0)
    available_from: datetime | None = None
    available_until: datetime | None = None
    max_attempts: int = Field(1, ge=1, le=10)
    is_published: bool = False


class QuizQuestionCreate(BaseModel):
    prompt: str = Field(..., min_length=1)
    options: list[str] = Field(..., min_length=2, max_length=6)
    correct_option: int = Field(..., ge=0)
    marks: float = Field(1, gt=0)


class QuizAttemptRequest(BaseModel):
    answers: dict[str, int]


class PaginatedAuditLogsResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


AttendanceStatus = Literal["PRESENT", "ABSENT", "LATE", "EXCUSED"]


class AcademicSessionCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    academic_year: str = Field(..., min_length=4, max_length=40)
    term: str = Field(..., min_length=1, max_length=80)
    start_date: date
    end_date: date
    is_active: bool = True

    @model_validator(mode="after")
    def valid_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")
        return self


class AcademicSessionResponse(AcademicSessionCreate):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class CourseCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    title: str = Field(..., min_length=2, max_length=160)
    department: str = Field(..., min_length=2, max_length=120)
    contact_hours: float | None = Field(default=None, ge=0)
    is_active: bool = True


class CourseResponse(CourseCreate):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class SectionCreate(BaseModel):
    academic_session_id: int = Field(..., gt=0)
    course_id: int = Field(..., gt=0)
    name: str = Field(..., min_length=1, max_length=80)
    instructor_name: str | None = Field(default=None, max_length=160)
    schedule_metadata: dict[str, Any] = {}
    is_active: bool = True


class SectionResponse(SectionCreate):
    id: int
    course_code: str
    course_title: str
    session_name: str


class EnrollmentCreate(BaseModel):
    student_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    effective_start: date
    effective_end: date | None = None

    @model_validator(mode="after")
    def valid_dates(self):
        if self.effective_end and self.effective_end < self.effective_start:
            raise ValueError("effective_end cannot be before effective_start")
        return self


class EnrollmentResponse(BaseModel):
    id: int
    student_id: int
    student_name: str
    student_identifier: str
    section_id: int
    status: str
    effective_start: date
    effective_end: date | None


class AttendanceSessionCreate(BaseModel):
    section_id: int = Field(..., gt=0)
    meeting_date: date
    sequence: int = Field(default=1, ge=1)
    start_time: str | None = Field(default=None, max_length=10)
    end_time: str | None = Field(default=None, max_length=10)


class AttendanceRecordInput(BaseModel):
    enrollment_id: int = Field(..., gt=0)
    status: AttendanceStatus
    remarks: str | None = Field(default=None, max_length=500)


class AttendanceSaveRequest(BaseModel):
    records: list[AttendanceRecordInput] = Field(..., min_length=1)


class AttendanceCorrectionRequest(BaseModel):
    new_status: AttendanceStatus
    reason: str = Field(..., min_length=3, max_length=500)


class AttendanceRecordResponse(BaseModel):
    id: int
    enrollment_id: int
    student_id: int
    student_name: str
    student_identifier: str
    status: AttendanceStatus
    remarks: str | None


class AttendanceSessionResponse(BaseModel):
    id: int
    section_id: int
    meeting_date: date
    sequence: int
    status: str
    records: list[AttendanceRecordResponse]
    present_count: int
    absent_count: int
    late_count: int
    excused_count: int


class AttendanceCorrectionResponse(BaseModel):
    id: int
    attendance_record_id: int
    previous_status: str
    new_status: str
    reason: str
    corrected_by: int
    corrected_at: datetime


class AttendanceSummaryResponse(BaseModel):
    student_id: int
    student_name: str
    student_identifier: str
    section_id: int | None
    finalized_present: int
    finalized_late: int
    finalized_absent: int
    finalized_excused: int
    attendance_percentage: float


StudentDetailResponse.model_rebuild()
