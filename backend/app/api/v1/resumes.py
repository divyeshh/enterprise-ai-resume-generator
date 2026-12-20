from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.db.session import get_db
from app.models.domain import (
    CandidateProfile,
    JobDescription,
    Resume,
    ResumeGenerationStatus,
)
from app.models.user import User
from app.orchestration.executor import GenerationExecutor
from app.schemas.domain import ResumeResponse
from app.schemas.generation import ResumeGenerationRequest

router = APIRouter(prefix="/resumes", tags=["Resumes"])


@router.post("/generate", status_code=status.HTTP_202_ACCEPTED)
async def generate_resume(
    payload: ResumeGenerationRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.id == payload.candidate_profile_id,
            CandidateProfile.user_id == current_user.id,
        )
    )
    job = db.scalar(
        select(JobDescription).where(
            JobDescription.id == payload.job_description_id,
            JobDescription.user_id == current_user.id,
        )
    )
    if profile is None or job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile or job description not found",
        )
    existing = db.scalar(
        select(Resume).where(
            Resume.user_id == current_user.id,
            Resume.candidate_profile_id == profile.id,
            Resume.job_description_id == job.id,
            Resume.generation_status.in_(
                [ResumeGenerationStatus.PENDING, ResumeGenerationStatus.RUNNING]
            ),
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active generation already exists",
        )
    from app.services.resume_persistence import create_resume_generation_record

    executor: GenerationExecutor = request.app.state.generation_executor
    if not executor.can_submit():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Generation queue is full",
        )
    try:
        executor.reserve_pair(profile.id, job.id)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active generation already exists",
        ) from exc
    try:
        resume = create_resume_generation_record(
            db,
            user_id=current_user.id,
            candidate_profile_id=profile.id,
            job_description_id=job.id,
            title=payload.resume_title or f"{job.title} Resume",
        )
        executor.submit(resume.id, profile.id, job.id)
    except Exception:
        executor.release_pair(profile.id, job.id)
        raise
    return {
        "generation_id": resume.id,
        "status": resume.generation_status.value,
    }


def response_from_resume(resume: Resume) -> ResumeResponse:
    return ResumeResponse(
        id=resume.id,
        candidate_profile_id=resume.candidate_profile_id,
        job_description_id=resume.job_description_id,
        title=resume.title,
        generation_status=resume.generation_status.value,
        resume_json=resume.resume_json,
        ats_evaluation=resume.ats_evaluation,
        review_results=resume.review_results,
        failure_info=resume.failure_info,
        current_stage=resume.current_stage,
        execution_metadata=resume.execution_metadata,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
    )


@router.get("", response_model=list[ResumeResponse])
def list_resumes(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ResumeResponse]:
    resumes = db.scalars(
        select(Resume)
        .where(Resume.user_id == current_user.id)
        .order_by(Resume.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return [response_from_resume(resume) for resume in resumes]


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
    return response_from_resume(resume)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
    if resume.generation_status in {
        ResumeGenerationStatus.PENDING,
        ResumeGenerationStatus.RUNNING,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Active resume generation cannot be deleted",
        )
    db.delete(resume)
    db.commit()
