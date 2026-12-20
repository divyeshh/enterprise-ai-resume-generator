from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.db.session import get_db
from app.models.domain import CandidateProfile, Resume
from app.models.user import User
from app.schemas.candidate import (
    CandidateProfileCreate,
    CandidateProfileData,
    CandidateProfileUpdate,
)
from app.schemas.domain import CandidateProfileResponse

router = APIRouter(prefix="/profiles", tags=["Candidate Profiles"])


def response_from_profile(profile: CandidateProfile) -> CandidateProfileResponse:
    return CandidateProfileResponse(
        id=profile.id,
        title=profile.title,
        profile=CandidateProfileData.model_validate(profile.profile_json),
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.post(
    "",
    response_model=CandidateProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_profile(
    payload: CandidateProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateProfileResponse:
    profile = CandidateProfile(
        user_id=current_user.id,
        title=payload.title,
        profile_json=payload.profile.model_dump(mode="json"),
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return response_from_profile(profile)


@router.get("", response_model=list[CandidateProfileResponse])
def list_profiles(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CandidateProfileResponse]:
    profiles = db.scalars(
        select(CandidateProfile)
        .where(CandidateProfile.user_id == current_user.id)
        .order_by(CandidateProfile.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return [response_from_profile(profile) for profile in profiles]


@router.get("/{profile_id}", response_model=CandidateProfileResponse)
def get_profile(
    profile_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateProfileResponse:
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.id == profile_id,
            CandidateProfile.user_id == current_user.id,
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )
    return response_from_profile(profile)


@router.patch("/{profile_id}", response_model=CandidateProfileResponse)
def update_profile(
    profile_id: str,
    payload: CandidateProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateProfileResponse:
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.id == profile_id,
            CandidateProfile.user_id == current_user.id,
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )

    if payload.title is not None:
        profile.title = payload.title
    if payload.profile is not None:
        merged_profile = {**profile.profile_json, **payload.profile}
        try:
            profile.profile_json = CandidateProfileData.model_validate(
                merged_profile
            ).model_dump(mode="json")
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid profile data",
            ) from exc
    db.commit()
    db.refresh(profile)
    return response_from_profile(profile)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(
    profile_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.id == profile_id,
            CandidateProfile.user_id == current_user.id,
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )
    referenced = db.scalar(
        select(func.count()).select_from(Resume).where(
            Resume.candidate_profile_id == profile_id
        )
    )
    if referenced:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Profile is referenced by an existing resume",
        )
    db.delete(profile)
    db.commit()
