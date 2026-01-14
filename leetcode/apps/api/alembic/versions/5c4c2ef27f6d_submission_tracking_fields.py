"""add submission tracking fields"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "5c4c2ef27f6d"
down_revision = "9c8f4a6f5f3a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("submissions", sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column("submissions", sa.Column("last_error", sa.Text(), nullable=True))
    op.add_column("submissions", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("submissions", sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f("ix_submissions_status"), "submissions", ["status"], unique=False)
    op.create_index(op.f("ix_submissions_started_at"), "submissions", ["started_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_submissions_started_at"), table_name="submissions")
    op.drop_index(op.f("ix_submissions_status"), table_name="submissions")
    op.drop_column("submissions", "finished_at")
    op.drop_column("submissions", "started_at")
    op.drop_column("submissions", "last_error")
    op.drop_column("submissions", "attempt_count")
