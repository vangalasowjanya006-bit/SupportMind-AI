"""Add refund_requests, ai_recommendations, notifications, payment_webhook_events, and transaction/case fields.

Revision ID: 0003_complete_product_schema
Revises: 0002_case_management_fields
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0003_complete_product_schema"
down_revision: str | None = "0002_case_management_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_names() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _column_names(table_name: str) -> set[str]:
    return {col["name"] for col in sa.inspect(op.get_bind()).get_columns(table_name)}


def upgrade() -> None:
    tables = _table_names()

    # Expand transactions safely
    tx_cols = _column_names("transactions")
    if "provider_reference" not in tx_cols:
        op.add_column("transactions", sa.Column("provider_reference", sa.String(150), nullable=True))
    if "is_sandbox" not in tx_cols:
        op.add_column("transactions", sa.Column("is_sandbox", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "refunded_amount" not in tx_cols:
        op.add_column("transactions", sa.Column("refunded_amount", sa.Numeric(12, 2), nullable=False, server_default="0"))
    if "updated_at" not in tx_cols:
        op.add_column("transactions", sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))

    # Expand support_cases safely
    case_cols = _column_names("support_cases")
    if "transaction_id" not in case_cols:
        op.add_column(
            "support_cases",
            sa.Column(
                "transaction_id",
                sa.String(50),
                sa.ForeignKey("transactions.transaction_id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        op.create_index("ix_support_cases_transaction_id", "support_cases", ["transaction_id"])
    if "admin_decision" not in case_cols:
        op.add_column("support_cases", sa.Column("admin_decision", sa.String(50), nullable=True))

    # New table: refund_requests
    if "refund_requests" not in tables:
        op.create_table(
            "refund_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("refund_request_id", sa.String(50), nullable=False, unique=True),
            sa.Column("case_id", sa.String(50), sa.ForeignKey("support_cases.case_id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_id", sa.String(50), nullable=False),
            sa.Column("transaction_id", sa.String(50), sa.ForeignKey("transactions.transaction_id", ondelete="SET NULL"), nullable=True),
            sa.Column("amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("eligibility_status", sa.String(50), nullable=False, server_default="needs_review"),
            sa.Column("status", sa.String(40), nullable=False, server_default="pending"),
            sa.Column("execution_mode", sa.String(30), nullable=False, server_default="simulated"),
            sa.Column("requested_by", sa.String(255), nullable=False),
            sa.Column("reviewed_by", sa.String(255), nullable=True),
            sa.Column("review_notes", sa.Text(), nullable=True),
            sa.Column("provider_refund_id", sa.String(150), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_refund_requests_case_id", "refund_requests", ["case_id"])
        op.create_index("ix_refund_requests_customer_id", "refund_requests", ["customer_id"])
        op.create_index("ix_refund_requests_status", "refund_requests", ["status"])

    # New table: ai_recommendations
    if "ai_recommendations" not in tables:
        op.create_table(
            "ai_recommendations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("recommendation_id", sa.String(50), nullable=False, unique=True),
            sa.Column("case_id", sa.String(50), sa.ForeignKey("support_cases.case_id", ondelete="CASCADE"), nullable=False),
            sa.Column("refund_request_id", sa.String(50), sa.ForeignKey("refund_requests.refund_request_id", ondelete="SET NULL"), nullable=True),
            sa.Column("recommendation_type", sa.String(60), nullable=False),
            sa.Column("recommended_action", sa.String(80), nullable=False),
            sa.Column("confidence", sa.Float(), nullable=True),
            sa.Column("reasoning", sa.Text(), nullable=False),
            sa.Column("verified_facts_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("customer_claims_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("missing_information_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("policy_sources_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("suggested_reply", sa.Text(), nullable=True),
            sa.Column("model_used", sa.String(120), nullable=True),
            sa.Column("status", sa.String(40), nullable=False, server_default="pending_review"),
            sa.Column("reviewed_by", sa.String(255), nullable=True),
            sa.Column("review_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_ai_recommendations_case_id", "ai_recommendations", ["case_id"])
        op.create_index("ix_ai_recommendations_status", "ai_recommendations", ["status"])

    # New table: notifications
    if "notifications" not in tables:
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("notification_id", sa.String(50), nullable=False, unique=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_id", sa.String(50), nullable=True),
            sa.Column("case_id", sa.String(50), nullable=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("notification_type", sa.String(50), nullable=False, server_default="info"),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
        op.create_index("ix_notifications_is_read", "notifications", ["is_read"])

    # New table: payment_webhook_events
    if "payment_webhook_events" not in tables:
        op.create_table(
            "payment_webhook_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("provider", sa.String(50), nullable=False),
            sa.Column("event_id", sa.String(150), nullable=False, unique=True),
            sa.Column("event_type", sa.String(100), nullable=False),
            sa.Column("signature_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("processed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_payment_webhook_events_provider", "payment_webhook_events", ["provider"])


def downgrade() -> None:
    tables = _table_names()
    for tbl in ["payment_webhook_events", "notifications", "ai_recommendations", "refund_requests"]:
        if tbl in tables:
            op.drop_table(tbl)
    case_cols = _column_names("support_cases")
    if "admin_decision" in case_cols:
        op.drop_column("support_cases", "admin_decision")
    if "transaction_id" in case_cols:
        op.drop_index("ix_support_cases_transaction_id", table_name="support_cases")
        op.drop_column("support_cases", "transaction_id")
    tx_cols = _column_names("transactions")
    for col in ["updated_at", "refunded_amount", "is_sandbox", "provider_reference"]:
        if col in tx_cols:
            op.drop_column("transactions", col)
