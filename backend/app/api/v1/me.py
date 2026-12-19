from fastapi import APIRouter, Depends

from app.core.auth import get_current_user
from app.models.user import User
from app.schemas.auth import UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


def response_from_user(user: User) -> UserResponse:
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


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return response_from_user(current_user)


@router.get("/protected")
def protected(current_user: User = Depends(get_current_user)) -> dict[str, str]:
    return {"status": "authorized", "user_id": current_user.id}
