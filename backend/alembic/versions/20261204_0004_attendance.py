"""Add normalized academic and session attendance management.

Revision ID: 20261204_0004
Revises: 20261204_0003
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "20261204_0004"
down_revision: Union[str, None] = "20261204_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    expected = {"academic_sessions", "courses", "class_sections", "enrollments", "attendance_sessions", "attendance_records", "attendance_corrections"}
    existing = expected & set(inspect(op.get_bind()).get_table_names())
    if existing == expected:
        return
    if existing:
        raise RuntimeError(f"Partial attendance schema detected: {sorted(existing)}")
    op.create_table("academic_sessions", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("name", sa.String(160), nullable=False), sa.Column("academic_year", sa.String(40), nullable=False), sa.Column("term", sa.String(80), nullable=False), sa.Column("start_date", sa.Date(), nullable=False), sa.Column("end_date", sa.Date(), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_academic_sessions_id", "academic_sessions", ["id"])
    op.create_table("courses", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("code", sa.String(40), nullable=False), sa.Column("title", sa.String(160), nullable=False), sa.Column("department", sa.String(120), nullable=False), sa.Column("contact_hours", sa.Float()), sa.Column("is_active", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_courses_id", "courses", ["id"]); op.create_index("ix_courses_code", "courses", ["code"], unique=True)
    op.create_table("class_sections", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("academic_session_id", sa.Integer(), sa.ForeignKey("academic_sessions.id", ondelete="CASCADE"), nullable=False), sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False), sa.Column("name", sa.String(80), nullable=False), sa.Column("instructor_name", sa.String(160)), sa.Column("schedule_metadata", sa.JSON(), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False))
    op.create_index("ix_class_sections_id", "class_sections", ["id"]); op.create_index("ix_class_sections_academic_session_id", "class_sections", ["academic_session_id"]); op.create_index("ix_class_sections_course_id", "class_sections", ["course_id"])
    op.create_table("enrollments", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False), sa.Column("section_id", sa.Integer(), sa.ForeignKey("class_sections.id", ondelete="CASCADE"), nullable=False), sa.Column("status", sa.String(20), nullable=False), sa.Column("effective_start", sa.Date(), nullable=False), sa.Column("effective_end", sa.Date()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_enrollments_id", "enrollments", ["id"]); op.create_index("ix_enrollments_student_id", "enrollments", ["student_id"]); op.create_index("ix_enrollments_section_id", "enrollments", ["section_id"])
    op.create_table("attendance_sessions", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("section_id", sa.Integer(), sa.ForeignKey("class_sections.id", ondelete="CASCADE"), nullable=False), sa.Column("meeting_date", sa.Date(), nullable=False), sa.Column("sequence", sa.Integer(), nullable=False), sa.Column("start_time", sa.String(10)), sa.Column("end_time", sa.String(10)), sa.Column("status", sa.String(20), nullable=False), sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.Column("finalized_at", sa.DateTime(timezone=True)))
    op.create_index("ix_attendance_sessions_id", "attendance_sessions", ["id"]); op.create_index("ix_attendance_sessions_section_id", "attendance_sessions", ["section_id"]); op.create_index("ix_attendance_sessions_meeting_date", "attendance_sessions", ["meeting_date"]); op.create_index("ix_attendance_sessions_status", "attendance_sessions", ["status"])
    op.create_table("attendance_records", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("attendance_session_id", sa.Integer(), sa.ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False), sa.Column("enrollment_id", sa.Integer(), sa.ForeignKey("enrollments.id", ondelete="CASCADE"), nullable=False), sa.Column("status", sa.String(20), nullable=False), sa.Column("remarks", sa.String(500)), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_attendance_records_id", "attendance_records", ["id"]); op.create_index("ix_attendance_records_attendance_session_id", "attendance_records", ["attendance_session_id"]); op.create_index("ix_attendance_records_enrollment_id", "attendance_records", ["enrollment_id"])
    op.create_table("attendance_corrections", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("attendance_record_id", sa.Integer(), sa.ForeignKey("attendance_records.id", ondelete="CASCADE"), nullable=False), sa.Column("previous_status", sa.String(20), nullable=False), sa.Column("new_status", sa.String(20), nullable=False), sa.Column("reason", sa.String(500), nullable=False), sa.Column("corrected_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False), sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_attendance_corrections_id", "attendance_corrections", ["id"]); op.create_index("ix_attendance_corrections_attendance_record_id", "attendance_corrections", ["attendance_record_id"])

def downgrade() -> None:
    for table in ["attendance_corrections", "attendance_records", "attendance_sessions", "enrollments", "class_sections", "courses", "academic_sessions"]:
        op.drop_table(table)
