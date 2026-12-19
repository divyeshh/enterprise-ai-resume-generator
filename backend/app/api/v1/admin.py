from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit_logger
from app.core.auth import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import ApprovalRequest, UserResponse

router = APIRouter(prefix="/admin", tags=["Administration"])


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


@router.get("/users", response_model=list[UserResponse])
def list_users(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    users = db.scalars(select(User).order_by(User.created_at.desc())).all()
    return [user_response(user) for user in users]


@router.patch("/users/{user_id}/approval", response_model=UserResponse)
def set_approval(
    user_id: str,
    payload: ApprovalRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    user.is_approved = payload.is_approved
    db.commit()
    db.refresh(user)
    audit_logger.info(
        "administrator_approval_changed",
        administrator_id=admin.id,
        user_id=user.id,
        is_approved=user.is_approved,
        correlation_id=getattr(request.state, "correlation_id", None),
        status="success",
    )
    return user_response(user)
