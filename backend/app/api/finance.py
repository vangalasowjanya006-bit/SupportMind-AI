"""Customer-scoped and admin financial overview endpoints (accounts, transactions, loans, repayments)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import ForbiddenError, NotFoundError
from app.database.session import get_db
from app.models import BankAccount, Customer, Loan, LoanRepayment, Transaction, User

router = APIRouter(prefix="/api/finance", tags=["Financial Data"])


def _build_customer_finance(db: Session, customer_id: str) -> dict:
    cust = db.scalar(select(Customer).where(Customer.customer_id == customer_id))
    if cust is None:
        raise NotFoundError(f"Customer '{customer_id}' not found.")

    accounts = list(
        db.scalars(
            select(BankAccount)
            .where(BankAccount.customer_id == customer_id)
            .order_by(BankAccount.account_id.asc())
        ).all()
    )
    txs = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.customer_db_id == cust.id)
            .order_by(Transaction.created_at.desc(), Transaction.id.desc())
            .limit(100)
        ).all()
    )
    loans = list(
        db.scalars(
            select(Loan)
            .where(Loan.customer_id == customer_id)
            .order_by(Loan.loan_id.asc())
        ).all()
    )
    repayments = list(
        db.scalars(
            select(LoanRepayment)
            .where(LoanRepayment.customer_id == customer_id)
            .order_by(LoanRepayment.due_date.desc())
        ).all()
    )

    return {
        "customer": {
            "customer_id": cust.customer_id,
            "name": cust.name,
            "email": cust.email,
            "phone": cust.phone,
            "account_type": cust.account_type,
            "customer_segment": cust.customer_segment,
            "kyc_status": cust.kyc_status,
            "status": cust.status,
            "plan": cust.plan,
            "data_source": cust.data_source,
            "account_opened_at": cust.account_opened_at.isoformat() if cust.account_opened_at else None,
            "created_at": cust.created_at.isoformat() if cust.created_at else None,
        },
        "accounts": [
            {
                "account_id": a.account_id,
                "account_type": a.account_type,
                "status": a.status,
                "account_number": a.account_number,
                "currency": a.currency,
                "opening_balance": float(a.opening_balance),
                "available_balance": float(a.available_balance),
                "ledger_balance": float(a.ledger_balance),
                "opening_date": a.opening_date.isoformat() if a.opening_date else None,
            }
            for a in accounts
        ],
        "transactions": [
            {
                "transaction_id": t.transaction_id,
                "account_id": t.account_id,
                "reference_id": t.reference_id,
                "related_reference": t.related_reference,
                "transaction_type": t.transaction_type,
                "direction": t.direction,
                "amount": float(t.amount),
                "currency": t.currency,
                "status": t.status,
                "payment_method": t.payment_method,
                "merchant_or_beneficiary": t.merchant_or_beneficiary,
                "description": t.description,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in txs
        ],
        "loans": [
            {
                "loan_id": l.loan_id,
                "loan_type": l.loan_type,
                "principal_amount": float(l.principal_amount),
                "interest_rate": l.interest_rate,
                "outstanding_amount": float(l.outstanding_amount),
                "emi_amount": float(l.emi_amount),
                "tenure_months": l.tenure_months,
                "next_due_date": l.next_due_date,
                "status": l.status,
            }
            for l in loans
        ],
        "repayments": [
            {
                "repayment_id": r.repayment_id,
                "loan_id": r.loan_id,
                "installment_number": r.installment_number,
                "due_date": r.due_date,
                "paid_date": r.paid_date,
                "amount": float(r.amount),
                "status": r.status,
                "transaction_id": r.transaction_id,
            }
            for r in repayments
        ],
    }


@router.get("/me")
def get_my_finance(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    if not current_user.customer_id:
        raise NotFoundError("No customer profile linked to this account.")
    return _build_customer_finance(db, current_user.customer_id)


@router.get("/customers/{customer_id}")
def get_customer_finance(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    if current_user.role != "admin" and current_user.customer_id != customer_id:
        raise ForbiddenError("You do not have permission to view this customer's financial records.")
    return _build_customer_finance(db, customer_id)
