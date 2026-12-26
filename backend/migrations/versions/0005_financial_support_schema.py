"""Add financial customer attributes, bank_accounts, loans, loan_repayments, and transaction linkage fields."""

from alembic import op
import sqlalchemy as sa


revision = "0005_financial_support_schema"
down_revision = "0004_product_scope_and_datasets"
branch_labels = None
depends_on = None


def _has_column(insp, table: str, col: str) -> bool:
    return any(c["name"] == col for c in insp.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "customers" in tables:
        for name, col_type in [
            ("phone", sa.String(length=40)),
            ("account_type", sa.String(length=60)),
            ("customer_segment", sa.String(length=60)),
            ("kyc_status", sa.String(length=40)),
            ("account_opened_at", sa.DateTime(timezone=True)),
        ]:
            if not _has_column(insp, "customers", name):
                op.add_column("customers", sa.Column(name, col_type, nullable=True))

    if "transactions" in tables:
        for name, col_type, default in [
            ("account_id", sa.String(length=50), None),
            ("direction", sa.String(length=20), "debit"),
            ("merchant_or_beneficiary", sa.String(length=200), None),
            ("related_reference", sa.String(length=100), None),
            ("data_source", sa.String(length=30), "real"),
        ]:
            if not _has_column(insp, "transactions", name):
                if default is not None:
                    op.add_column(
                        "transactions",
                        sa.Column(name, col_type, nullable=False, server_default=default),
                    )
                else:
                    op.add_column("transactions", sa.Column(name, col_type, nullable=True))

    if "bank_accounts" not in tables:
        op.create_table(
            "bank_accounts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("account_id", sa.String(length=50), nullable=False, unique=True),
            sa.Column("customer_id", sa.String(length=50), nullable=False),
            sa.Column("account_type", sa.String(length=60), nullable=False),
            sa.Column("status", sa.String(length=40), nullable=False, server_default="active"),
            sa.Column("account_number", sa.String(length=60), nullable=False, unique=True),
            sa.Column("currency", sa.String(length=10), nullable=False, server_default="INR"),
            sa.Column("opening_balance", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
            sa.Column("available_balance", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
            sa.Column("ledger_balance", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
            sa.Column("data_source", sa.String(length=30), nullable=False, server_default="synthetic"),
            sa.Column("opening_date", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_bank_accounts_customer_id", "bank_accounts", ["customer_id"])
        op.create_index("ix_bank_accounts_data_source", "bank_accounts", ["data_source"])

    if "loans" not in tables:
        op.create_table(
            "loans",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("loan_id", sa.String(length=50), nullable=False, unique=True),
            sa.Column("customer_id", sa.String(length=50), nullable=False),
            sa.Column("loan_type", sa.String(length=80), nullable=False),
            sa.Column("principal_amount", sa.Numeric(14, 2), nullable=False),
            sa.Column("interest_rate", sa.Float(), nullable=False),
            sa.Column("outstanding_amount", sa.Numeric(14, 2), nullable=False),
            sa.Column("emi_amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("tenure_months", sa.Integer(), nullable=False),
            sa.Column("next_due_date", sa.String(length=30), nullable=True),
            sa.Column("status", sa.String(length=40), nullable=False, server_default="active"),
            sa.Column("data_source", sa.String(length=30), nullable=False, server_default="synthetic"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_loans_customer_id", "loans", ["customer_id"])
        op.create_index("ix_loans_data_source", "loans", ["data_source"])

    if "loan_repayments" not in tables:
        op.create_table(
            "loan_repayments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("repayment_id", sa.String(length=50), nullable=False, unique=True),
            sa.Column("loan_id", sa.String(length=50), sa.ForeignKey("loans.loan_id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_id", sa.String(length=50), nullable=False),
            sa.Column("installment_number", sa.Integer(), nullable=False),
            sa.Column("due_date", sa.String(length=30), nullable=False),
            sa.Column("paid_date", sa.String(length=30), nullable=True),
            sa.Column("amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("status", sa.String(length=40), nullable=False, server_default="paid"),
            sa.Column("transaction_id", sa.String(length=50), nullable=True),
            sa.Column("data_source", sa.String(length=30), nullable=False, server_default="synthetic"),
        )
        op.create_index("ix_loan_repayments_loan_id", "loan_repayments", ["loan_id"])
        op.create_index("ix_loan_repayments_customer_id", "loan_repayments", ["customer_id"])


def downgrade() -> None:
    pass
