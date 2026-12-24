import asyncio

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit_logger
from app.core.auth import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.llm.schemas import StructuredRequest
from app.models.domain import CandidateProfile, Resume
from app.models.user import User, UserRole
from app.schemas.candidate import (
    CandidateProfileCreate,
    CandidateProfileData,
    CandidateProfileUpdate,
)
from app.schemas.domain import CandidateProfileResponse
from app.services.resource_limits import (
    complete_ai_reservation,
    reserve_ai_operation,
)
from app.services.resume_import import (
    ResumeImportError,
    extract_resume_text,
    import_resume_document,
)

router = APIRouter(prefix="/profiles", tags=["Candidate Profiles"])


def require_regular_user(user: User) -> None:
    if user.role != UserRole.USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator accounts cannot manage candidate profiles",
        )


@router.get("/master", response_model=CandidateProfileResponse)
def get_master_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateProfileResponse:
    require_regular_user(current_user)
    from app.models.user import UserRole

    if current_user.role != UserRole.USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators cannot create candidate profiles",
        )
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_master.is_(True),
            CandidateProfile.is_archived.is_(False),
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Master profile not found",
        )
    return response_from_profile(profile)


@router.post("/import")
async def import_profile_document(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    from app.models.user import UserRole

    if current_user.role != UserRole.USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator accounts cannot create candidate profiles",
        )
    data = bytearray()
    try:
        while True:
            chunk = await file.read(64 * 1024)
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > get_settings().max_resume_upload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Resume exceeds the 5 MB upload limit",
                )
    finally:
        await file.close()
    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(import_resume_document, bytes(data), file.filename),
            timeout=30,
        )
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail="Resume processing timed out",
        ) from exc
    except ResumeImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    profile = result["profile"]
    insufficient = (
        not profile.get("employment")
        or not profile.get("projects")
        or not profile.get("education")
        or not profile.get("certifications")
    )
    provider = getattr(request.app.state, "llm_provider", None)
    if insufficient and provider is not None:
        try:
            provider_available = await provider.provider_available()
        except Exception:
            provider_available = False
        if provider_available:
            reservation, limit_error = reserve_ai_operation(
                db,
                user_id=current_user.id,
                operation_type="resume_import",
                correlation_id=getattr(request.state, "correlation_id", None),
            )
            if reservation is None:
                result["warnings"].append(
                    limit_error or "AI-assisted resume extraction is unavailable."
                )
                result["external_processing_used"] = False
                return result
            try:
                text, _ = await asyncio.wait_for(
                    asyncio.to_thread(extract_resume_text, bytes(data), file.filename),
                    timeout=30,
                )
                response = await provider.generate_structured(
                    StructuredRequest(
                        system_prompt=(
                            "Extract a candidate profile from resume text. "
                            "Use only explicit source facts. Never invent employers, "
                            "roles, dates, skills, projects, education or "
                            "certifications."
                        ),
                        user_prompt=text[:100_000],
                        output_model=CandidateProfileData,
                        max_output_tokens=3072,
                        correlation_id=getattr(request.state, "correlation_id", None),
                    )
                )
                extracted = response.value.model_dump(mode="json")
                for key in (
                    "employment",
                    "projects",
                    "education",
                    "certifications",
                    "technical_skills",
                    "professional_summary",
                ):
                    if not profile.get(key) and extracted.get(key):
                        profile[key] = extracted[key]
                if not profile["contact"].get("full_name") and extracted["contact"].get(
                    "full_name"
                ):
                    profile["contact"]["full_name"] = extracted["contact"]["full_name"]
                if not profile["contact"].get("email") and extracted["contact"].get(
                    "email"
                ):
                    profile["contact"]["email"] = extracted["contact"]["email"]
                extracted_preferences = extracted.get("career_preferences") or {}
                current_preferences = profile.get("career_preferences") or {}
                if not current_preferences.get("target_role"):
                    current_preferences["target_role"] = (
                        extracted_preferences.get("target_role")
                        or result.get("target_role")
                        or "Target Role"
                    )
                profile["career_preferences"] = current_preferences
                result["warnings"].append(
                    "AI-assisted extraction was used. Review every field before saving."
                )
                result["external_processing_used"] = True
                complete_ai_reservation(db, reservation=reservation, status="completed")
            except Exception as exc:
                audit_logger.warning(
                    "resume_import_ai_extraction_failed",
                    error_type=exc.__class__.__name__,
                    correlation_id=getattr(request.state, "correlation_id", None),
                    status="fallback",
                )
                complete_ai_reservation(db, reservation=reservation, status="failed")
                result["warnings"].append(
                    "AI-assisted extraction failed; deterministic parsing was "
                    "preserved."
                )
                result["external_processing_used"] = False
    else:
        result["external_processing_used"] = False
    return result


def response_from_profile(profile: CandidateProfile) -> CandidateProfileResponse:
    return CandidateProfileResponse(
        id=profile.id,
        title=profile.title,
        profile=CandidateProfileData.model_validate(profile.profile_json),
        is_master=profile.is_master,
        is_archived=profile.is_archived,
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
    require_regular_user(current_user)
    existing = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_master.is_(True),
            CandidateProfile.is_archived.is_(False),
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A master profile already exists. Update My Profile instead.",
        )
    profile = CandidateProfile(
        user_id=current_user.id,
        title=payload.title,
        profile_json=payload.profile.model_dump(mode="json"),
        is_master=True,
        is_archived=False,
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
    require_regular_user(current_user)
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
    require_regular_user(current_user)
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
    require_regular_user(current_user)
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
    if not profile.is_master or profile.is_archived:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only the master profile can be updated",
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
                detail=exc.errors(include_url=False),
            ) from exc
    db.commit()
    db.refresh(profile)
    return response_from_profile(profile)


@router.post("/{profile_id}/make-master", response_model=CandidateProfileResponse)
def make_profile_master(
    profile_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateProfileResponse:
    require_regular_user(current_user)
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.id == profile_id,
            CandidateProfile.user_id == current_user.id,
        )
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    profiles = db.scalars(
        select(CandidateProfile).where(CandidateProfile.user_id == current_user.id)
    ).all()
    for item in profiles:
        item.is_master = item.id == profile_id
        item.is_archived = item.id != profile_id
    db.commit()
    db.refresh(profile)
    return response_from_profile(profile)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(
    profile_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    require_regular_user(current_user)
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
    if profile.is_master:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The master profile cannot be deleted",
        )
    referenced = db.scalar(
        select(func.count())
        .select_from(Resume)
        .where(Resume.candidate_profile_id == profile_id)
    )
    if referenced:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Profile is referenced by an existing resume",
        )
    db.delete(profile)
    db.commit()
