from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Customer, Transaction


def get_customer_by_id(db: Session, customer_id: str) -> Customer | None:
    return db.scalar(select(Customer).where(Customer.customer_id == customer_id))


def get_customer_by_email(db: Session, email: str) -> Customer | None:
    return db.scalar(select(Customer).where(Customer.email == email.strip().lower()))


def list_customers(
    db: Session,
    *,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Customer]:
    stmt = select(Customer)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Customer.customer_id.ilike(pattern),
                Customer.name.ilike(pattern),
                Customer.email.ilike(pattern),
            )
        )
    stmt = stmt.order_by(Customer.created_at.desc(), Customer.id.desc()).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def count_customers(db: Session) -> int:
    return int(db.scalar(select(func.count(Customer.id))) or 0)


def create_customer(
    db: Session,
    *,
    customer_id: str,
    name: str,
    email: str | None,
    plan: str = "Standard Monthly",
    status: str = "active",
) -> Customer:
    customer = Customer(
        customer_id=customer_id,
        name=name.strip(),
        email=email.strip().lower() if email else None,
        plan=plan,
        status=status,
    )
    db.add(customer)
    db.flush()
    return customer


def get_transactions_by_customer_id(
    db: Session, customer_id: str
) -> list[Transaction]:
    stmt = (
        select(Transaction)
        .join(Customer, Transaction.customer_db_id == Customer.id)
        .where(Customer.customer_id == customer_id)
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
    )
    return list(db.scalars(stmt).all())
