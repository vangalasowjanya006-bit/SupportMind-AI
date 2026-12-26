from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.customer_repo import (
    create_customer,
    get_customer_by_email,
    get_customer_by_id,
)
from app.repositories.support_repo import add_audit_event
from app.repositories.user_repo import create_user, get_user_by_email
from app.schemas.auth import TokenResponse, UserProfile


def user_to_profile(user, db: Session | None = None) -> UserProfile:
    plan = None
    account_status = None
    if db is not None and user.customer_id:
        cust = get_customer_by_id(db, user.customer_id)
        if cust:
            plan = cust.plan
            account_status = cust.status
    return UserProfile(
        user_id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        customer_id=user.customer_id,
        plan=plan,
        account_status=account_status,
        is_active=user.is_active,
        created_at=user.created_at.isoformat() if user.created_at else None,
    )


def authenticate_user(db: Session, *, email: str, password: str) -> TokenResponse:
    user = get_user_by_email(db, email)
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password.")

    token, expires_in = create_access_token(
        subject=user.user_id,
        role=user.role,
        customer_id=user.customer_id,
        extra={"email": user.email},
    )
    add_audit_event(
        db,
        case_id=None,
        actor=user.email,
        actor_role=user.role,
        event_type="user_login",
        details={"user_id": user.user_id},
    )
    db.commit()
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=user_to_profile(user, db),
    )


def register_customer_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    plan: str = "Standard Monthly",
) -> TokenResponse:
    normalized_email = email.strip().lower()
    if get_user_by_email(db, normalized_email) is not None:
        raise ConflictError("An account with that email already exists.")

    existing_customer = get_customer_by_email(db, normalized_email)
    if existing_customer is not None:
        customer_id = existing_customer.customer_id
    else:
        customer_id = f"C{uuid4().hex[:6].upper()}"
        create_customer(
            db,
            customer_id=customer_id,
            name=full_name,
            email=normalized_email,
            plan=plan,
            status="active",
        )

    user_id = f"USR-{uuid4().hex[:10].upper()}"
    user = create_user(
        db,
        user_id=user_id,
        email=normalized_email,
        full_name=full_name,
        password_hash=hash_password(password),
        role="customer",
        customer_id=customer_id,
    )
    add_audit_event(
        db,
        case_id=None,
        actor=user.email,
        actor_role=user.role,
        event_type="user_registered",
        details={"user_id": user_id, "customer_id": customer_id},
    )
    db.commit()

    token, expires_in = create_access_token(
        subject=user.user_id,
        role=user.role,
        customer_id=user.customer_id,
        extra={"email": user.email},
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=user_to_profile(user, db),
    )


def update_own_profile(
    db: Session,
    *,
    user,
    full_name: str | None = None,
    plan: str | None = None,
) -> UserProfile:
    if full_name is not None:
        user.full_name = full_name.strip()
    if user.customer_id:
        cust = get_customer_by_id(db, user.customer_id)
        if cust:
            if full_name is not None:
                cust.name = full_name.strip()
            if plan is not None and user.role == "customer":
                cust.plan = plan.strip()
    add_audit_event(
        db,
        case_id=None,
        actor=user.email,
        actor_role=user.role,
        event_type="profile_updated",
        details={"user_id": user.user_id},
    )
    db.commit()
    return user_to_profile(user, db)
