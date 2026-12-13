"""Pydantic request and response schemas for authentication."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StudentSignupRequest(BaseModel):
    """Public signup schema strictly for student accounts (forbids extra role fields)."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    university_identifier: Optional[str] = Field(default=None, min_length=2, max_length=64)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    """Login via email or university_identifier (roll number) and password."""

    model_config = ConfigDict(extra="forbid")

    identifier: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class AuthenticatedUserOut(BaseModel):
    """Safe public representation of an authenticated user (never includes password_hash)."""

    id: str
    email: str
    full_name: str
    university_identifier: Optional[str] = None
    role: str
    is_active: bool
    department_id: Optional[int] = None


class AuthSignupResponse(BaseModel):
    """Uniform signup response that does not disclose duplicate identifiers."""

    message: str


class AuthTokenResponse(BaseModel):
    """JWT token response returned on login."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: AuthenticatedUserOut
