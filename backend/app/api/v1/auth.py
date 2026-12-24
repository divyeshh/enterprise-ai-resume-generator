from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import audit_logger
from app.core.config import get_settings
from app.core.middleware import rate_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.domain import AuditEvent
from app.models.user import User, UserRole
from app.observability.metrics import auth_events_total
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.resource_limits import (
    DEFAULT_ACCESS_POLICY,
    get_setting,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def record_login_audit(
    db: Session,
    *,
    actor_id: str | None,
    event_type: str,
    outcome: str,
    correlation_id: str | None,
    metadata: dict,
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor_id,
            target_id=actor_id,
            event_type=event_type,
            outcome=outcome,
            correlation_id=correlation_id,
            metadata_json=metadata,
        )
    )


@router.get("/registration-policy")
def registration_policy(db: Session = Depends(get_db)) -> dict:
    return get_setting(db, "access_policy", DEFAULT_ACCESS_POLICY)


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email_normalized,
        role=user.role.value,
        is_active=user.is_active,
        is_approved=user.is_approved,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserResponse,
)
def register(
    request: Request,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    settings = get_settings()
    access_policy = get_setting(db, "access_policy", DEFAULT_ACCESS_POLICY)
    if not access_policy["public_registration"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is currently disabled",
        )
    if access_policy["registration_mode"] == "invitation_only":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration currently requires an invitation",
        )
    client_ip = request.client.host if request.client else "unknown"
    key = (client_ip, "register")
    if not rate_limiter.is_allowed(key, settings.rate_limit_per_minute):
        audit_logger.info(
            "registration_rate_limited",
            correlation_id=getattr(request.state, "correlation_id", None),
            status="limited",
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests",
        )

    normalized_email = str(payload.email).strip().lower()
    existing = db.scalar(select(User).where(User.email_normalized == normalized_email))
    if existing:
        audit_logger.info(
            "registration_duplicate",
            correlation_id=getattr(request.state, "correlation_id", None),
            status="rejected",
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A registration with this email already exists",
        )

    user = User(
        full_name=payload.full_name,
        email_normalized=normalized_email,
        password_hash=hash_password(payload.password),
        role=UserRole.USER,
        is_active=True,
        is_approved=False,
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A registration with this email already exists",
        )

    audit_logger.info(
        "user_registered",
        user_id=user.id,
        correlation_id=getattr(request.state, "correlation_id", None),
        status="created",
    )
    record_login_audit(
        db,
        actor_id=user.id,
        event_type="user_registered",
        outcome="success",
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={"role": "user"},
    )
    db.commit()
    return user_response(user)


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    key = (client_ip, "login")
    if not rate_limiter.is_allowed(key, settings.rate_limit_per_minute):
        audit_logger.info(
            "login_failed",
            reason="rate_limited",
            correlation_id=getattr(request.state, "correlation_id", None),
            status="limited",
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests",
        )

    normalized_email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email_normalized == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        audit_logger.info(
            "login_failed",
            reason="invalid_credentials",
            correlation_id=getattr(request.state, "correlation_id", None),
            status="failed",
        )
        record_login_audit(
            db,
            actor_id=user.id if user else None,
            event_type="login",
            outcome="failure",
            correlation_id=getattr(request.state, "correlation_id", None),
            metadata={"reason": "invalid_credentials"},
        )
        db.commit()
        auth_events_total.labels("login", "failure").inc()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        audit_logger.info(
            "login_failed",
            reason="inactive",
            correlation_id=getattr(request.state, "correlation_id", None),
            status="failed",
        )
        auth_events_total.labels("login", "inactive").inc()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid email or password",
        )
    if not user.is_approved:
        audit_logger.info(
            "login_failed",
            reason="unapproved",
            correlation_id=getattr(request.state, "correlation_id", None),
            status="failed",
        )
        auth_events_total.labels("login", "unapproved").inc()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid email or password",
        )

    audit_logger.info(
        "login_succeeded",
        user_id=user.id,
        correlation_id=getattr(request.state, "correlation_id", None),
        status="success",
    )
    record_login_audit(
        db,
        actor_id=user.id,
        event_type="login",
        outcome="success",
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={"role": user.role.value},
    )
    db.commit()
    auth_events_total.labels("login", "success").inc()
    return TokenResponse(access_token=create_access_token(user.id, user.role.value))
