"""Add data_source labels, issue_type, rich AI insights columns, and public_complaints table."""

from alembic import op
import sqlalchemy as sa


revision = "0004_product_scope_and_datasets"
down_revision = "0003_complete_product_schema"
branch_labels = None
depends_on = None


def _has_column(inspector, table_name: str, col_name: str) -> bool:
    return any(c["name"] == col_name for c in inspector.get_columns(table_name))


def _has_index(inspector, table_name: str, index_name: str) -> bool:
    return any(ix["name"] == index_name for ix in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    # 1. data_source column across core operational tables (default 'real' for existing rows)
    for tbl in (
        "customers",
        "conversations",
        "support_cases",
        "messages",
        "approvals",
        "ai_recommendations",
        "notifications",
    ):
        if tbl in tables and not _has_column(insp, tbl, "data_source"):
            op.add_column(
                tbl,
                sa.Column("data_source", sa.String(length=30), nullable=False, server_default="real"),
            )
            idx_name = f"ix_{tbl}_data_source"
            if not _has_index(insp, tbl, idx_name):
                op.create_index(idx_name, tbl, ["data_source"])

    # 2. issue_type on support_cases
    if "support_cases" in tables and not _has_column(insp, "support_cases", "issue_type"):
        op.add_column(
            "support_cases",
            sa.Column("issue_type", sa.String(length=100), nullable=True),
        )

    # 3. Rich AI Insights columns on ai_recommendations
    if "ai_recommendations" in tables:
        rec_cols = [
            ("complaint_summary", sa.Text(), True, None),
            ("predicted_category", sa.String(length=100), True, None),
            ("priority_classification", sa.String(length=30), True, None),
            ("root_cause_analysis", sa.Text(), True, None),
            ("risk_indicators_json", sa.Text(), False, "[]"),
            ("uncertainty_note", sa.Text(), True, None),
        ]
        for col_name, col_type, nullable, default in rec_cols:
            if not _has_column(insp, "ai_recommendations", col_name):
                kwargs = {"nullable": nullable}
                if default is not None:
                    kwargs["server_default"] = default
                op.add_column("ai_recommendations", sa.Column(col_name, col_type, **kwargs))

    # 4. Separate public historical complaints table
    if "public_complaints" not in tables:
        op.create_table(
            "public_complaints",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("source_record_id", sa.String(length=120), nullable=False),
            sa.Column("dataset_name", sa.String(length=180), nullable=False),
            sa.Column("publisher", sa.String(length=180), nullable=False),
            sa.Column("source_url", sa.String(length=500), nullable=False),
            sa.Column("license", sa.String(length=120), nullable=False),
            sa.Column("product_category", sa.String(length=180), nullable=False),
            sa.Column("sub_issue", sa.String(length=255), nullable=True),
            sa.Column("complaint_text", sa.Text(), nullable=False),
            sa.Column("company_response", sa.String(length=255), nullable=True),
            sa.Column("submitted_date", sa.String(length=40), nullable=True),
            sa.Column(
                "data_source",
                sa.String(length=30),
                nullable=False,
                server_default="public_dataset",
            ),
            sa.Column(
                "downloaded_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
        )
        op.create_index(
            "ix_public_complaints_source_record_id",
            "public_complaints",
            ["source_record_id"],
            unique=True,
        )
        op.create_index("ix_public_complaints_dataset_name", "public_complaints", ["dataset_name"])
        op.create_index(
            "ix_public_complaints_product_category", "public_complaints", ["product_category"]
        )
        op.create_index("ix_public_complaints_submitted_date", "public_complaints", ["submitted_date"])
        op.create_index("ix_public_complaints_data_source", "public_complaints", ["data_source"])


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "public_complaints" in tables:
        op.drop_table("public_complaints")
    # Preserve existing columns on downgrade to avoid destructive data loss.
