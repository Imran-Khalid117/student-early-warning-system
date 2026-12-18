"""Baseline the existing Student Early Warning System schema.

Revision ID: 20261204_0001
Revises: None
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261204_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(64), nullable=False),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("student_email", sa.String(180), nullable=False),
        sa.Column("parent_name", sa.String(160), nullable=False),
        sa.Column("parent_email", sa.String(180), nullable=False),
        sa.Column("phone_number", sa.String(40), nullable=True),
        sa.Column("department", sa.String(120), nullable=False),
        sa.Column("program_class", sa.String(120), nullable=False),
        sa.Column("semester", sa.String(64), nullable=False),
        sa.Column("course", sa.String(160), nullable=False),
        sa.Column("instructor_name", sa.String(160), nullable=False),
        sa.Column("instructor_email", sa.String(180), nullable=False),
        sa.Column("hod_name", sa.String(160), nullable=False),
        sa.Column("hod_email", sa.String(180), nullable=False),
        sa.Column("total_classes_held", sa.Integer(), nullable=False),
        sa.Column("classes_attended", sa.Integer(), nullable=False),
        sa.Column("attendance_percentage", sa.Float(), nullable=False),
        sa.Column("total_marks", sa.Float(), nullable=False),
        sa.Column("obtained_marks", sa.Float(), nullable=False),
        sa.Column("marks_percentage", sa.Float(), nullable=False),
        sa.Column("risk_category", sa.String(32), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("risk_explanation", sa.Text(), nullable=False),
        sa.Column("violated_criteria", sa.JSON(), nullable=False),
        sa.Column("last_assessment_date", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_students_id", "students", ["id"])
    op.create_index("ix_students_program_class", "students", ["program_class"])
    op.create_index("ix_students_risk_category", "students", ["risk_category"])
    op.create_index("ix_students_student_id", "students", ["student_id"], unique=True)

    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("is_secret", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )

    op.create_table(
        "assessment_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("student_pk", sa.Integer(), nullable=False),
        sa.Column("snapshot_date", sa.String(32), nullable=False),
        sa.Column("attendance_percentage", sa.Float(), nullable=False),
        sa.Column("marks_percentage", sa.Float(), nullable=False),
        sa.Column("risk_category", sa.String(32), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_pk"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assessment_snapshots_id", "assessment_snapshots", ["id"])
    op.create_index("ix_assessment_snapshots_snapshot_date", "assessment_snapshots", ["snapshot_date"])
    op.create_index("ix_assessment_snapshots_student_pk", "assessment_snapshots", ["student_pk"])

    op.create_table(
        "stakeholder_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("student_pk", sa.Integer(), nullable=False),
        sa.Column("stakeholder_type", sa.String(32), nullable=False),
        sa.Column("recipient_name", sa.String(160), nullable=False),
        sa.Column("recipient_email", sa.String(180), nullable=False),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("provider_used", sa.String(64), nullable=False),
        sa.Column("model_used", sa.String(120), nullable=False),
        sa.Column("risk_category_at_generation", sa.String(32), nullable=False),
        sa.Column("fact_snapshot", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("approved_by", sa.String(120), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_pk"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stakeholder_reports_id", "stakeholder_reports", ["id"])
    op.create_index("ix_stakeholder_reports_status", "stakeholder_reports", ["status"])
    op.create_index("ix_stakeholder_reports_student_pk", "stakeholder_reports", ["student_pk"])
    op.create_index("ix_stakeholder_reports_stakeholder_type", "stakeholder_reports", ["stakeholder_type"])

    op.create_table(
        "email_delivery_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("report_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(64), nullable=False),
        sa.Column("stakeholder_type", sa.String(32), nullable=False),
        sa.Column("recipient_email", sa.String(180), nullable=False),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("delivery_mode", sa.String(32), nullable=False),
        sa.Column("delivery_status", sa.String(32), nullable=False),
        sa.Column("message_id", sa.String(160), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["report_id"], ["stakeholder_reports.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_delivery_logs_id", "email_delivery_logs", ["id"])
    op.create_index("ix_email_delivery_logs_report_id", "email_delivery_logs", ["report_id"])


def downgrade() -> None:
    op.drop_index("ix_email_delivery_logs_report_id", table_name="email_delivery_logs")
    op.drop_index("ix_email_delivery_logs_id", table_name="email_delivery_logs")
    op.drop_table("email_delivery_logs")
    op.drop_index("ix_stakeholder_reports_stakeholder_type", table_name="stakeholder_reports")
    op.drop_index("ix_stakeholder_reports_student_pk", table_name="stakeholder_reports")
    op.drop_index("ix_stakeholder_reports_status", table_name="stakeholder_reports")
    op.drop_index("ix_stakeholder_reports_id", table_name="stakeholder_reports")
    op.drop_table("stakeholder_reports")
    op.drop_index("ix_assessment_snapshots_student_pk", table_name="assessment_snapshots")
    op.drop_index("ix_assessment_snapshots_snapshot_date", table_name="assessment_snapshots")
    op.drop_index("ix_assessment_snapshots_id", table_name="assessment_snapshots")
    op.drop_table("assessment_snapshots")
    op.drop_table("system_settings")
    op.drop_index("ix_students_student_id", table_name="students")
    op.drop_index("ix_students_risk_category", table_name="students")
    op.drop_index("ix_students_program_class", table_name="students")
    op.drop_index("ix_students_id", table_name="students")
    op.drop_table("students")
