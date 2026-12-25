from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.db.session import get_db
from app.models.domain import JobDescription, Resume
from app.models.user import User
from app.schemas.domain import JobDescriptionResponse
from app.schemas.jobs import JobDescriptionCreate, JobDescriptionUpdate

router = APIRouter(prefix="/jobs", tags=["Job Descriptions"])


def response_from_job(job: JobDescription) -> JobDescriptionResponse:
    return JobDescriptionResponse(
        id=job.id,
        title=job.title,
        company=job.company,
        location=job.location,
        raw_description=job.raw_description,
        employment_type=job.employment_type,
        seniority_level=job.seniority_level,
        source_url=job.source_url,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.post(
    "",
    response_model=JobDescriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job(
    payload: JobDescriptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobDescriptionResponse:
    job = JobDescription(
        user_id=current_user.id,
        title=payload.title,
        company=payload.company,
        location=payload.location,
        raw_description=payload.raw_description,
        employment_type=payload.employment_type,
        seniority_level=payload.seniority_level,
        source_url=str(payload.source_url) if payload.source_url else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return response_from_job(job)


@router.get("", response_model=list[JobDescriptionResponse])
def list_jobs(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[JobDescriptionResponse]:
    jobs = db.scalars(
        select(JobDescription)
        .where(
            JobDescription.user_id == current_user.id,
            JobDescription.is_archived.is_(False),
        )
        .order_by(JobDescription.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return [response_from_job(job) for job in jobs]


@router.get("/{job_id}", response_model=JobDescriptionResponse)
def get_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobDescriptionResponse:
    job = db.scalar(
        select(JobDescription).where(
            JobDescription.id == job_id,
            JobDescription.user_id == current_user.id,
            JobDescription.is_archived.is_(False),
        )
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return response_from_job(job)


@router.patch("/{job_id}", response_model=JobDescriptionResponse)
def update_job(
    job_id: str,
    payload: JobDescriptionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobDescriptionResponse:
    job = db.scalar(
        select(JobDescription).where(
            JobDescription.id == job_id,
            JobDescription.user_id == current_user.id,
            JobDescription.is_archived.is_(False),
        )
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    for field, value in payload.model_dump(exclude_unset=True, mode="json").items():
        setattr(job, field if field != "source_url" else "source_url", value)
    db.commit()
    db.refresh(job)
    return response_from_job(job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    job = db.scalar(
        select(JobDescription).where(
            JobDescription.id == job_id,
            JobDescription.user_id == current_user.id,
            JobDescription.is_archived.is_(False),
        )
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    referenced = db.scalar(
        select(func.count()).select_from(Resume).where(
            Resume.job_description_id == job_id
        )
    )
    if referenced:
        job.is_archived = True
    else:
        db.delete(job)
    db.commit()
