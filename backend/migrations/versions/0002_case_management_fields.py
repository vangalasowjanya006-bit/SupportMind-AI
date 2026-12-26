"""Add case assignment, resolution note, and resolved_at timestamp.

Revision ID: 0002_case_management_fields
Revises: 0001_initial_schema
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0002_case_management_fields"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _column_names(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {col["name"] for col in inspector.get_columns(table_name)}


def upgrade() -> None:
    cols = _column_names("support_cases")
    if "assigned_to_user_id" not in cols:
        op.add_column(
            "support_cases",
            sa.Column(
                "assigned_to_user_id",
                sa.String(50),
                sa.ForeignKey("users.user_id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        op.create_index(
            "ix_support_cases_assigned_to_user_id",
            "support_cases",
            ["assigned_to_user_id"],
        )
    if "resolution_note" not in cols:
        op.add_column(
            "support_cases",
            sa.Column("resolution_note", sa.Text(), nullable=True),
        )
    if "resolved_at" not in cols:
        op.add_column(
            "support_cases",
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    cols = _column_names("support_cases")
    if "resolved_at" in cols:
        op.drop_column("support_cases", "resolved_at")
    if "resolution_note" in cols:
        op.drop_column("support_cases", "resolution_note")
    if "assigned_to_user_id" in cols:
        op.drop_index("ix_support_cases_assigned_to_user_id", table_name="support_cases")
        op.drop_column("support_cases", "assigned_to_user_id")
