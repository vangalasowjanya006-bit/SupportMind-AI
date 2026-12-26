from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserProfile,
)
from app.services.auth_service import (
    authenticate_user,
    register_customer_user,
    update_own_profile,
    user_to_profile,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return authenticate_user(db, email=payload.email, password=payload.password)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return register_customer_user(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        plan=payload.plan,
    )


@router.get("/me", response_model=UserProfile)
def me(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserProfile:
    return user_to_profile(current_user, db)


@router.patch("/me", response_model=UserProfile)
def update_me(
    payload: UpdateProfileRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserProfile:
    return update_own_profile(
        db,
        user=current_user,
        full_name=payload.full_name,
        plan=payload.plan,
    )


@router.post("/logout")
def logout(_current_user: User = Depends(get_current_user)) -> dict:
    return {"message": "Signed out successfully."}
