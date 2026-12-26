from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.exceptions import ForbiddenError, NotFoundError
from app.database.session import get_db
from app.models import User
from app.repositories.customer_repo import (
    get_customer_by_id,
    get_transactions_by_customer_id,
    list_customers,
)
from app.repositories.support_repo import count_cases_for_customer
from app.schemas.customer import (
    CustomerProfileDetailResponse,
    CustomerResponse,
    TransactionResponse,
)

router = APIRouter(prefix="/api/customers", tags=["Customers"])


def _ensure_customer_access(user: User, customer_id: str) -> None:
    if user.role != "admin" and user.customer_id != customer_id:
        raise ForbiddenError("You do not have permission to view this customer record.")


@router.get("", response_model=list[CustomerResponse])
def get_all_customers(
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[CustomerResponse]:
    customers = list_customers(db, search=search, limit=limit, offset=offset)
    return [
        CustomerResponse(
            customer_id=c.customer_id,
            name=c.name,
            email=c.email,
            plan=c.plan,
            status=c.status,
            data_source=getattr(c, "data_source", "real"),
            created_at=c.created_at.isoformat() if c.created_at else None,
        )
        for c in customers
    ]


@router.get("/{customer_id}", response_model=CustomerProfileDetailResponse)
def get_customer_profile(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CustomerProfileDetailResponse:
    _ensure_customer_access(current_user, customer_id)
    customer = get_customer_by_id(db, customer_id)
    if customer is None:
        raise NotFoundError(f"Customer '{customer_id}' not found.")

    transactions = get_transactions_by_customer_id(db, customer_id)
    tx_responses = [
        TransactionResponse(
            transaction_id=tx.transaction_id,
            customer_id=customer.customer_id,
            amount=float(tx.amount),
            currency=tx.currency,
            transaction_type=tx.transaction_type,
            description=tx.description,
            payment_method=tx.payment_method,
            status=tx.status,
            reference_id=tx.reference_id,
            created_at=tx.created_at.isoformat() if tx.created_at else None,
        )
        for tx in transactions
    ]
    total_completed = round(
        sum(float(tx.amount) for tx in transactions if tx.status == "completed"), 2
    )
    return CustomerProfileDetailResponse(
        customer_id=customer.customer_id,
        name=customer.name,
        email=customer.email,
        plan=customer.plan,
        status=customer.status,
        data_source=getattr(customer, "data_source", "real"),
        created_at=customer.created_at.isoformat() if customer.created_at else None,
        transaction_count=len(tx_responses),
        total_completed_spend=total_completed,
        case_count=count_cases_for_customer(db, customer.customer_id),
        transactions=tx_responses,
    )


@router.get("/{customer_id}/transactions", response_model=list[TransactionResponse])
def get_customer_transactions(
    customer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TransactionResponse]:
    _ensure_customer_access(current_user, customer_id)
    customer = get_customer_by_id(db, customer_id)
    if customer is None:
        raise NotFoundError(f"Customer '{customer_id}' not found.")

    transactions = get_transactions_by_customer_id(db, customer_id)
    return [
        TransactionResponse(
            transaction_id=tx.transaction_id,
            customer_id=customer.customer_id,
            amount=float(tx.amount),
            currency=tx.currency,
            transaction_type=tx.transaction_type,
            description=tx.description,
            payment_method=tx.payment_method,
            status=tx.status,
            reference_id=tx.reference_id,
            created_at=tx.created_at.isoformat() if tx.created_at else None,
        )
        for tx in transactions
    ]
