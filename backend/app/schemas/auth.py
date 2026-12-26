from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=255)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=6, max_length=255)
    plan: str = Field(default="Standard Monthly", max_length=100)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    plan: str | None = Field(default=None, min_length=2, max_length=100)


class UserProfile(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: Literal["customer", "admin"]
    customer_id: str | None = None
    plan: str | None = None
    account_status: str | None = None
    is_active: bool = True
    created_at: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfile
