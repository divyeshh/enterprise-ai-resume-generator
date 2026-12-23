import re

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.schemas import ATSAnalysis, ReviewResult, ValidatedATSAnalysis
from app.core.auth import get_current_user
from app.db.session import get_db
from app.export.mcp_client import MCPClientService, MCPExportError
from app.models.domain import (
    CandidateProfile,
    JobDescription,
    Resume,
    ResumeGenerationStatus,
)
from app.models.user import User
from app.observability.metrics import generation_requests_total
from app.orchestration.executor import GenerationExecutor
from app.schemas.domain import ResumeResponse
from app.schemas.generation import ResumeGenerationRequest
from app.schemas.resume import ResumeDocument
from app.services.ats_consistency import validate_ats_analysis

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
        generation_requests_total.inc()
        executor.submit(resume.id, profile.id, job.id)
    except Exception:
        executor.release_pair(profile.id, job.id)
        raise
    return {
        "generation_id": resume.id,
        "status": resume.generation_status.value,
    }


def response_from_resume(resume: Resume) -> ResumeResponse:
    status_value = resume.generation_status.value
    current_stage = resume.current_stage
    if resume.generation_status == ResumeGenerationStatus.COMPLETED:
        try:
            review = ReviewResult.model_validate(resume.review_results)
        except ValidationError:
            review = None
        if review is None or not review.approved_for_completion:
            status_value = ResumeGenerationStatus.NEEDS_REVIEW.value
            current_stage = status_value
    ats_evaluation = resume.ats_evaluation
    if (
        ats_evaluation
        and isinstance(ats_evaluation, dict)
        and ats_evaluation.get("assessment_version") == "evidence-v2"
    ):
        try:
            ats_evaluation = ValidatedATSAnalysis.model_validate(
                ats_evaluation
            ).model_dump(mode="json")
        except ValidationError:
            ats_evaluation = {
                "assessment_version": "evidence-v2",
                "validation_error": (
                    "This assessment could not be validated for display."
                ),
            }
    elif ats_evaluation and (
        not isinstance(ats_evaluation, dict)
        or ats_evaluation.get("assessment_version") != "consistency-v1"
    ):
        try:
            analysis = ATSAnalysis.model_validate(ats_evaluation)
            if (
                not isinstance(resume.profile_snapshot, dict)
                or not resume.profile_snapshot
            ):
                raise ValueError("Candidate snapshot is unavailable")
            ats_evaluation = validate_ats_analysis(
                analysis, resume.profile_snapshot, historical=True
            ).model_dump(mode="json")
        except (ValidationError, ValueError):
            ats_evaluation = {
                "historical_derived": True,
                "validation_error": (
                    "This historical ATS assessment cannot be validated "
                    "against its candidate snapshot."
                ),
            }
    return ResumeResponse(
        id=resume.id,
        candidate_profile_id=resume.candidate_profile_id,
        job_description_id=resume.job_description_id,
        title=resume.title,
        generation_status=status_value,
        resume_json=resume.resume_json,
        ats_evaluation=ats_evaluation,
        review_results=resume.review_results,
        failure_info=resume.failure_info,
        current_stage=current_stage,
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


async def export_resume(
    resume_id: str,
    export_format: str,
    template_id: str,
    acknowledge_review: bool,
    request: Request,
    db: Session,
    current_user: User,
) -> Response:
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
    if export_format not in {"pdf", "docx"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported export format",
        )
    if template_id != "ats_professional":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported template identifier",
        )
    if resume.generation_status in {
        ResumeGenerationStatus.PENDING,
        ResumeGenerationStatus.RUNNING,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resume generation is not complete",
        )
    if resume.generation_status not in {
        ResumeGenerationStatus.COMPLETED,
        ResumeGenerationStatus.NEEDS_REVIEW,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resume is not exportable",
        )
    try:
        review = ReviewResult.model_validate(resume.review_results)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A valid resume review is required before export",
        ) from exc
    if any(issue.severity == "blocking" for issue in review.factual_issues):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resolve blocking factual issues before export",
        )
    if (
        resume.generation_status == ResumeGenerationStatus.NEEDS_REVIEW
        or not review.approved_for_completion
    ) and not acknowledge_review:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Review acknowledgment is required",
        )
    if not resume.resume_json:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No validated resume content is available",
        )
    try:
        ResumeDocument.model_validate(resume.resume_json)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resume content is not validated",
        ) from exc

    tool_name = (
        "generate_resume_pdf" if export_format == "pdf" else "generate_resume_docx"
    )
    client = MCPClientService()
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    try:
        artifact = await client.export_document(
            tool_name=tool_name,
            resume=resume.resume_json,
            template_id=template_id,
            correlation_id=correlation_id,
        )
    except MCPExportError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Document export service is unavailable",
        ) from exc

    safe_title = (
        re.sub(
            r"[^A-Za-z0-9._-]+",
            "-",
            resume.title.strip(),
        ).strip("-.")
        or "resume"
    )
    filename = f"{safe_title}.{export_format}"
    content_type = artifact["content_type"]
    return Response(
        content=artifact["bytes"],
        media_type=content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
        },
    )


@router.get("/{resume_id}/export/pdf")
async def export_pdf(
    resume_id: str,
    request: Request,
    template_id: str = "ats_professional",
    acknowledge_review: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    return await export_resume(
        resume_id,
        "pdf",
        template_id,
        acknowledge_review,
        request,
        db,
        current_user,
    )


@router.get("/{resume_id}/export/docx")
async def export_docx(
    resume_id: str,
    request: Request,
    template_id: str = "ats_professional",
    acknowledge_review: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    return await export_resume(
        resume_id,
        "docx",
        template_id,
        acknowledge_review,
        request,
        db,
        current_user,
    )
