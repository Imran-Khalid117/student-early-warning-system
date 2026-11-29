from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    student_email: Mapped[str] = mapped_column(String(180), nullable=False)

    parent_name: Mapped[str] = mapped_column(String(160), nullable=False)
    parent_email: Mapped[str] = mapped_column(String(180), nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(40), nullable=True)

    department: Mapped[str] = mapped_column(String(120), nullable=False)
    program_class: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    semester: Mapped[str] = mapped_column(String(64), nullable=False)
    course: Mapped[str] = mapped_column(String(160), nullable=False)

    instructor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    instructor_email: Mapped[str] = mapped_column(String(180), nullable=False)
    hod_name: Mapped[str] = mapped_column(String(160), nullable=False)
    hod_email: Mapped[str] = mapped_column(String(180), nullable=False)

    total_classes_held: Mapped[int] = mapped_column(Integer, nullable=False)
    classes_attended: Mapped[int] = mapped_column(Integer, nullable=False)
    attendance_percentage: Mapped[float] = mapped_column(Float, nullable=False)

    total_marks: Mapped[float] = mapped_column(Float, nullable=False)
    obtained_marks: Mapped[float] = mapped_column(Float, nullable=False)
    marks_percentage: Mapped[float] = mapped_column(Float, nullable=False)

    risk_category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    violated_criteria: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    last_assessment_date: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    reports: Mapped[list["StakeholderReport"]] = relationship(
        "StakeholderReport", back_populates="student", cascade="all, delete-orphan"
    )
    snapshots: Mapped[list["AssessmentSnapshot"]] = relationship(
        "AssessmentSnapshot", back_populates="student", cascade="all, delete-orphan"
    )


class AssessmentSnapshot(Base):
    """Historical assessment snapshot for weekly/monthly risk trend analytics."""
    __tablename__ = "assessment_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_pk: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    snapshot_date: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    attendance_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    marks_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    student: Mapped["Student"] = relationship("Student", back_populates="snapshots")


class StakeholderReport(Base):
    """Generated communication drafts for Instructor, HOD, and Parent/Guardian."""
    __tablename__ = "stakeholder_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_pk: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    stakeholder_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # instructor | hod | parent
    recipient_name: Mapped[str] = mapped_column(String(160), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(180), nullable=False)

    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    provider_used: Mapped[str] = mapped_column(String(64), nullable=False)
    model_used: Mapped[str] = mapped_column(String(120), nullable=False)
    risk_category_at_generation: Mapped[str] = mapped_column(String(32), nullable=False)
    fact_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    # Workflow: DRAFT -> APPROVED -> SENT (or FAILED / REJECTED)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT", index=True)
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    student: Mapped["Student"] = relationship("Student", back_populates="reports")
    delivery_logs: Mapped[list["EmailDeliveryLog"]] = relationship(
        "EmailDeliveryLog", back_populates="report", cascade="all, delete-orphan"
    )


class EmailDeliveryLog(Base):
    """Audit log of all simulated or live SMTP email dispatches."""
    __tablename__ = "email_delivery_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("stakeholder_reports.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[str] = mapped_column(String(64), nullable=False)
    stakeholder_type: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(180), nullable=False)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    delivery_mode: Mapped[str] = mapped_column(String(32), nullable=False)  # smtp | simulated_outbox
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False)  # SENT | FAILED
    message_id: Mapped[str] = mapped_column(String(160), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    report: Mapped["StakeholderReport"] = relationship("StakeholderReport", back_populates="delivery_logs")


class SystemSetting(Base):
    """Runtime-configurable LLM & SMTP settings persisted in SQLite."""
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
