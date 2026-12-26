from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def get_user_by_id(db: Session, user_id: str) -> User | None:
    return db.scalar(select(User).where(User.user_id == user_id))


def list_admin_users(db: Session) -> list[User]:
    stmt = (
        select(User)
        .where(User.role == "admin", User.is_active.is_(True))
        .order_by(User.full_name.asc(), User.email.asc())
    )
    return list(db.scalars(stmt).all())


def create_user(
    db: Session,
    *,
    user_id: str,
    email: str,
    full_name: str,
    password_hash: str,
    role: str = "customer",
    customer_id: str | None = None,
) -> User:
    user = User(
        user_id=user_id,
        email=email.strip().lower(),
        full_name=full_name.strip(),
        password_hash=password_hash,
        role=role,
        customer_id=customer_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user
