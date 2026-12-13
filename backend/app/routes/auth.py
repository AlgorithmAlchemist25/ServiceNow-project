"""Authentication endpoints: verified student login, privileged login, and sessions."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.config import ACCESS_TOKEN_EXPIRE_MINUTES
from app.core.rate_limit import AUTH_LOGIN_RATE_LIMIT, AUTH_SIGNUP_RATE_LIMIT, limiter
from app.core.security import TokenValidationError, create_access_token, decode_access_token, verify_password
from app.database import get_db
from app.dependencies.auth import get_current_active_user
from app.models import RevokedToken, StaffProfile, User
from app.schemas.auth import (
    AuthenticatedUserOut,
    AuthTokenResponse,
    AuthSignupResponse,
    LoginRequest,
    StudentSignupRequest,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
_bearer_scheme = HTTPBearer(auto_error=False)


def _serialize_user(user: User, db: Session) -> AuthenticatedUserOut:
    dept_id = None
    dept_name = None
    if user.role == "STAFF":
        row = (
            db.query(StaffProfile)
            .filter(StaffProfile.user_id == user.id)
            .first()
        )
        if row is not None:
            dept_id = row.department_id
    return AuthenticatedUserOut(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        university_identifier=user.university_identifier,
        role=user.role,
        is_active=user.is_active,
        department_id=dept_id,
    )


@router.post(
    "/signup",
    response_model=AuthSignupResponse,
    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
)
@limiter.limit(AUTH_SIGNUP_RATE_LIMIT)
def student_signup(
    request: Request,
    response: Response,
    payload: StudentSignupRequest,
):
    """Fail closed until a real university identity verification path is configured."""
    return AuthSignupResponse(
        message=(
            "Student registration is temporarily unavailable. "
            "Please contact your university support office."
        )
    )


@router.post("/login", response_model=AuthTokenResponse)
@limiter.limit(AUTH_LOGIN_RATE_LIMIT)
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate by email or university identifier with a generic failure response."""
    ident = payload.identifier.strip()
    user = None
    if ident:
        user = db.query(User).filter(or_(
            func.lower(User.email) == ident.lower(),
            func.lower(User.university_identifier) == ident.lower(),
        )).first()

    password_valid = verify_password(payload.password, user.password_hash if user else None)
    if (
        user is None
        or not password_valid
        or not user.is_active
        or (user.role == "STUDENT" and not user.is_identity_verified)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user_id=user.id, role=user.role)
    return AuthTokenResponse(
        access_token=token,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_serialize_user(user, db),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Response:
    """Revoke the current access token until its signed expiration time."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication credentials were not provided.")
    try:
        payload = decode_access_token(credentials.credentials)
    except TokenValidationError as exc:
        raise HTTPException(status_code=401, detail="Invalid access token.") from exc

    token_id = payload.get("jti")
    if not isinstance(token_id, str):
        raise HTTPException(status_code=401, detail="Invalid access token.")
    expiration = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
    db.add(RevokedToken(jti=token_id, user_id=current_user.id, expires_at=expiration))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=AuthenticatedUserOut)
@router.get("/profile", response_model=AuthenticatedUserOut)
def get_me(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Return the active, database-backed user profile."""
    return _serialize_user(current_user, db)
