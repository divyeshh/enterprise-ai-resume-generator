from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import (
    CandidateProfile,
    JobDescription,
    Resume,
    ResumeGenerationStatus,
)


def create_resume_generation_record(
    db: Session,
    *,
    user_id: str,
    candidate_profile_id: str,
    job_description_id: str,
    title: str,
    template_id: str = "ats_professional",
) -> Resume:
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.id == candidate_profile_id,
            CandidateProfile.user_id == user_id,
        )
    )
    job = db.scalar(
        select(JobDescription).where(
            JobDescription.id == job_description_id,
            JobDescription.user_id == user_id,
            JobDescription.is_archived.is_(False),
        )
    )
    if profile is None or job is None:
        raise ValueError("Candidate profile or job description is inaccessible")

    resume = Resume(
        user_id=user_id,
        candidate_profile_id=profile.id,
        job_description_id=job.id,
        title=title,
        template_id=template_id,
        generation_status=ResumeGenerationStatus.PENDING,
        profile_snapshot=profile.profile_json,
        job_snapshot={
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "raw_description": job.raw_description,
            "employment_type": job.employment_type,
            "seniority_level": job.seniority_level,
            "source_url": job.source_url,
        },
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


def update_resume_status(
    db: Session,
    *,
    resume_id: str,
    status: ResumeGenerationStatus,
    resume_json: dict | None = None,
    ats_evaluation: dict | None = None,
    review_results: dict | None = None,
    failure_info: dict | None = None,
) -> Resume:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise LookupError("Resume not found")
    resume.generation_status = status
    if resume_json is not None:
        resume.resume_json = resume_json
    if ats_evaluation is not None:
        resume.ats_evaluation = ats_evaluation
    if review_results is not None:
        resume.review_results = review_results
    if failure_info is not None:
        resume.failure_info = failure_info
    db.commit()
    db.refresh(resume)
    return resume
