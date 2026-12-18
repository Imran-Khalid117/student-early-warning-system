"""Add persistent login throttling and administrative audit logs.

Revision ID: 20261204_0003
Revises: 20261204_0002
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "20261204_0003"
down_revision: Union[str, None] = "20261204_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # A running legacy create_all() process can discover the new models before
    # Alembic runs. Adopt the complete pair if both empty tables already exist;
    # refuse ambiguous partial states. Alembic's post-upgrade schema check still
    # verifies every column and index against metadata.
    existing = set(inspect(op.get_bind()).get_table_names())
    phase3_tables = {"login_attempts", "audit_logs"}
    present = phase3_tables & existing
    if present == phase3_tables:
        return
    if present:
        raise RuntimeError(f"Partial Phase 3 schema detected: {sorted(present)}")

    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username_hash", sa.String(64), nullable=False),
        sa.Column("client_ip", sa.String(64), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    for name, columns in [
        ("ix_login_attempts_id", ["id"]),
        ("ix_login_attempts_username_hash", ["username_hash"]),
        ("ix_login_attempts_client_ip", ["client_ip"]),
        ("ix_login_attempts_success", ["success"]),
        ("ix_login_attempts_attempted_at", ["attempted_at"]),
    ]:
        op.create_index(name, "login_attempts", columns)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("actor_username", sa.String(120), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(80), nullable=True),
        sa.Column("target_id", sa.String(120), nullable=True),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("client_ip", sa.String(64), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for name, columns in [
        ("ix_audit_logs_id", ["id"]),
        ("ix_audit_logs_timestamp", ["timestamp"]),
        ("ix_audit_logs_actor_user_id", ["actor_user_id"]),
        ("ix_audit_logs_actor_username", ["actor_username"]),
        ("ix_audit_logs_action", ["action"]),
        ("ix_audit_logs_target_type", ["target_type"]),
        ("ix_audit_logs_success", ["success"]),
    ]:
        op.create_index(name, "audit_logs", columns)


def downgrade() -> None:
    for name in [
        "ix_audit_logs_success", "ix_audit_logs_target_type", "ix_audit_logs_action",
        "ix_audit_logs_actor_username", "ix_audit_logs_actor_user_id",
        "ix_audit_logs_timestamp", "ix_audit_logs_id",
    ]:
        op.drop_index(name, table_name="audit_logs")
    op.drop_table("audit_logs")
    for name in [
        "ix_login_attempts_attempted_at", "ix_login_attempts_success",
        "ix_login_attempts_client_ip", "ix_login_attempts_username_hash",
        "ix_login_attempts_id",
    ]:
        op.drop_index(name, table_name="login_attempts")
    op.drop_table("login_attempts")
