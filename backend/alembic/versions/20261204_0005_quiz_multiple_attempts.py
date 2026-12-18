"""Allow students to use configured quiz attempt limits."""
from alembic import op
from sqlalchemy import inspect

revision = "20261204_0005"
down_revision = "e4d33641816a"
branch_labels = None
depends_on = None

def upgrade() -> None:
    constraints = inspect(op.get_bind()).get_unique_constraints("quiz_attempts")
    if any(item.get("name") == "uq_quiz_student" for item in constraints):
        with op.batch_alter_table("quiz_attempts", schema=None) as batch_op:
            batch_op.drop_constraint("uq_quiz_student", type_="unique")

def downgrade() -> None:
    with op.batch_alter_table("quiz_attempts", schema=None) as batch_op:
        batch_op.create_unique_constraint("uq_quiz_student", ["quiz_id", "student_id"])
