from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import ForbiddenError, NotFoundError
from app.database.session import get_db
from app.models import Customer, Transaction, User
from app.schemas.customer import TransactionResponse

router = APIRouter(prefix="/api/transactions", tags=["Transactions"])


def _tx_to_response(tx: Transaction, cust: Customer) -> TransactionResponse:
    return TransactionResponse(
        transaction_id=tx.transaction_id,
        customer_id=cust.customer_id,
        customer_name=cust.name,
        amount=float(tx.amount),
        currency=tx.currency,
        transaction_type=tx.transaction_type,
        description=tx.description,
        payment_method=tx.payment_method,
        status=tx.status,
        reference_id=tx.reference_id,
        provider_reference=tx.provider_reference,
        is_sandbox=bool(tx.is_sandbox),
        refunded_amount=float(tx.refunded_amount or 0),
        created_at=tx.created_at.isoformat() if tx.created_at else None,
        updated_at=tx.updated_at.isoformat() if tx.updated_at else None,
    )


@router.get("", response_model=list[TransactionResponse])
def list_transactions(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    sandbox_only: bool | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TransactionResponse]:
    stmt = select(Transaction, Customer).join(
        Customer, Transaction.customer_db_id == Customer.id
    )
    if current_user.role == "customer":
        if not current_user.customer_id:
            return []
        stmt = stmt.where(Customer.customer_id == current_user.customer_id)
    if status_filter:
        stmt = stmt.where(Transaction.status == status_filter)
    if sandbox_only is not None:
        stmt = stmt.where(Transaction.is_sandbox.is_(sandbox_only))
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Transaction.transaction_id.ilike(pat),
                Transaction.reference_id.ilike(pat),
                Transaction.description.ilike(pat),
                Customer.customer_id.ilike(pat),
                Customer.name.ilike(pat),
            )
        )
    stmt = stmt.order_by(Transaction.created_at.desc(), Transaction.id.desc()).limit(limit)
    return [_tx_to_response(tx, cust) for tx, cust in db.execute(stmt).all()]


@router.get("/{transaction_id}", response_model=TransactionResponse)
def get_transaction(
    transaction_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TransactionResponse:
    row = db.execute(
        select(Transaction, Customer)
        .join(Customer, Transaction.customer_db_id == Customer.id)
        .where(Transaction.transaction_id == transaction_id)
    ).first()
    if row is None:
        raise NotFoundError(f"Transaction '{transaction_id}' not found.")
    tx, cust = row
    if current_user.role == "customer" and cust.customer_id != current_user.customer_id:
        raise ForbiddenError("You do not have access to this transaction.")
    return _tx_to_response(tx, cust)
