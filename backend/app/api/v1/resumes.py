import json
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.schemas import (
    ATSAnalysis,
    FactualIssue,
    ReviewResult,
    ValidatedATSAnalysis,
)
from app.core.auth import get_current_user
from app.db.session import get_db
from app.export.mcp_client import MCPClientService, MCPExportError
from app.llm.schemas import StructuredRequest
from app.models.domain import (
    AuditEvent,
    CandidateProfile,
    ImprovementProposal,
    JobDescription,
    Resume,
    ResumeGenerationStatus,
    ResumeVersion,
)
from app.models.user import User
from app.observability.metrics import generation_requests_total
from app.orchestration.executor import GenerationExecutor
from app.schemas.domain import ResumeResponse, ResumeVersionResponse
from app.schemas.generation import ResumeGenerationRequest
from app.schemas.resume import (
    ImprovementProposalRequest,
    ImprovementProposalResponse,
    ResumeDocument,
    TargetedImprovementOutput,
)
from app.services.ats_consistency import (
    build_deterministic_ats,
    validate_ats_analysis,
)
from app.services.resource_limits import (
    complete_ai_reservation,
    reserve_ai_operation,
)

router = APIRouter(prefix="/resumes", tags=["Resumes"])


def reassess_resume_ats(resume: Resume) -> None:
    if not isinstance(resume.profile_snapshot, dict):
        return
    job = resume.job_snapshot if isinstance(resume.job_snapshot, dict) else {}
    raw = build_deterministic_ats(resume.profile_snapshot, job)
    resume.ats_evaluation = raw.model_dump(mode="json")


def record_resume_audit(
    db: Session,
    *,
    actor_id: str,
    resume_id: str,
    event_type: str,
    outcome: str,
    correlation_id: str | None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor_id,
            target_id=resume_id,
            event_type=event_type,
            outcome=outcome,
            correlation_id=correlation_id,
            metadata_json=metadata or {},
        )
    )


@router.post("/generate", status_code=status.HTTP_202_ACCEPTED)
async def generate_resume(
    payload: ResumeGenerationRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    if payload.template_id not in {
        "ats_professional",
        "classic_professional",
        "modern_technical",
        "compact_professional",
        "executive_professional",
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported resume template",
        )
    profile = None
    if payload.candidate_profile_id:
        profile = db.scalar(
            select(CandidateProfile).where(
                CandidateProfile.id == payload.candidate_profile_id,
                CandidateProfile.user_id == current_user.id,
                CandidateProfile.is_master.is_(True),
            )
        )
    else:
        profile = db.scalar(
            select(CandidateProfile).where(
                CandidateProfile.user_id == current_user.id,
                CandidateProfile.is_master.is_(True),
                CandidateProfile.is_archived.is_(False),
            )
        )
    job = None
    if payload.job_description_id:
        job = db.scalar(
            select(JobDescription).where(
                JobDescription.id == payload.job_description_id,
                JobDescription.user_id == current_user.id,
                JobDescription.is_archived.is_(False),
            )
        )
    elif payload.job_title and payload.raw_job_description:
        job = JobDescription(
            user_id=current_user.id,
            title=payload.job_title,
            company=payload.company,
            location=payload.location,
            raw_description=payload.raw_job_description,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
    if profile is None or job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile or job description not found",
        )
    reservation, limit_error = reserve_ai_operation(
        db,
        user_id=current_user.id,
        operation_type="resume_generation",
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    if reservation is None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=limit_error or "AI operation limit reached",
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
            template_id=payload.template_id,
        )
        resume.execution_metadata = {
            "llm_call_count": 0,
            "retry_count": 0,
            "revision_count": 0,
            "completed_revisions": 0,
            "ai_reservation_id": reservation.id,
        }
        db.commit()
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
        template_id=resume.template_id or "ats_professional",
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


@router.post("/{resume_id}/save-copy", response_model=ResumeResponse)
def save_resume_copy(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    source = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    if source is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    copy = Resume(
        user_id=current_user.id,
        candidate_profile_id=source.candidate_profile_id,
        job_description_id=source.job_description_id,
        title=f"{source.title} (Copy)",
        template_id=source.template_id,
        generation_status=source.generation_status,
        current_stage=source.current_stage,
        resume_json=source.resume_json,
        ats_evaluation=source.ats_evaluation,
        review_results=source.review_results,
        profile_snapshot=source.profile_snapshot,
        job_snapshot=source.job_snapshot,
    )
    db.add(copy)
    db.commit()
    db.refresh(copy)
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=copy.id,
        event_type="resume_copy_saved",
        outcome="success",
        correlation_id=None,
        metadata={"source_resume_id": source.id},
    )
    db.commit()
    return response_from_resume(copy)


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    resume = db.scalar(
        select(Resume)
        .where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .with_for_update()
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
    return response_from_resume(resume)


@router.post(
    "/{resume_id}/improvement-proposals", response_model=ImprovementProposalResponse
)
async def create_improvement_proposal(
    resume_id: str,
    payload: ImprovementProposalRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ImprovementProposalResponse:
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    if not resume.resume_json:
        raise HTTPException(status_code=409, detail="No resume draft is available")
    reservation, limit_error = reserve_ai_operation(
        db,
        user_id=current_user.id,
        operation_type="resume_improvement",
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    if reservation is None:
        raise HTTPException(status_code=429, detail=limit_error)
    document = ResumeDocument.model_validate(resume.resume_json)
    ai_output = None
    provider = getattr(request.app.state.llm_provider, "provider_name", "groq")
    model = getattr(request.app.state.llm_provider, "model", "openai/gpt-oss-20b")
    if payload.sections and provider == "groq":
        compact = {
            "sections": payload.sections,
            "resume": document.model_dump(mode="json"),
            "job": resume.job_snapshot,
        }
        try:
            response = await request.app.state.llm_provider.generate_structured(
                StructuredRequest(
                    system_prompt=(
                        "Improve only evidence-supported resume presentation. "
                        "Never invent facts, metrics, employers, degrees or skills."
                    ),
                    user_prompt=json.dumps(compact, ensure_ascii=False),
                    output_model=TargetedImprovementOutput,
                    correlation_id=getattr(request.state, "correlation_id", None),
                    max_output_tokens=1024,
                )
            )
            ai_output = response.value
            model = response.model
        except Exception:
            ai_output = None

    improvements = []
    if "professional_summary" in payload.sections and document.professional_summary:
        proposed = (
            ai_output.professional_summary
            if ai_output and ai_output.professional_summary
            else document.professional_summary
        )
        improvements.append(
            {
                "section": "professional_summary",
                "proposed_content": {"professional_summary": proposed},
                "rationale": "Preserve verified facts and improve role relevance.",
                "evidence_references": [],
            }
        )
    if "technical_skills" in payload.sections:
        source_skills = {
            str(skill).strip().casefold()
            for category in document.technical_skills
            for skill in category.skills
        }
        prioritized = [
            str(skill).strip()
            for skill in (ai_output.technical_skills if ai_output else [])
            if str(skill).strip().casefold() in source_skills
        ]
        priority_lookup = {skill.casefold() for skill in prioritized}
        technical_skills = [
            category.model_dump(mode="json") for category in document.technical_skills
        ]
        for category in technical_skills:
            category["skills"] = sorted(
                category.get("skills", []),
                key=lambda skill: str(skill).casefold() not in priority_lookup,
            )
        improvements.append(
            {
                "section": "technical_skills",
                "proposed_content": {"technical_skills": technical_skills},
                "rationale": "Reorder supported skills for role relevance.",
                "evidence_references": [],
            }
        )
    if "experience" in payload.sections:
        source_bullets = {
            str(item).strip().casefold()
            for entry in document.employment
            for item in [*entry.responsibilities, *entry.achievements]
        }
        improved_bullets = [
            str(item).strip()
            for item in (ai_output.experience_bullets if ai_output else [])
            if str(item).strip().casefold() in source_bullets
        ]
        employment = [entry.model_dump(mode="json") for entry in document.employment]
        if improved_bullets and employment:
            first = employment[0]
            first["achievements"] = improved_bullets[:10]
        improvements.append(
            {
                "section": "experience",
                "proposed_content": {"employment": employment},
                "rationale": "Prioritize only verified employment achievements.",
                "evidence_references": [],
            }
        )
    if "projects" in payload.sections:
        source_project_text = {
            str(item).strip().casefold()
            for entry in document.projects
            for item in [entry.description, *entry.responsibilities, *entry.results]
        }
        improved_projects = [
            str(item).strip()
            for item in (ai_output.project_descriptions if ai_output else [])
            if str(item).strip().casefold() in source_project_text
        ]
        projects = [entry.model_dump(mode="json") for entry in document.projects]
        if improved_projects and projects:
            projects[0]["description"] = improved_projects[0]
        improvements.append(
            {
                "section": "projects",
                "proposed_content": {"projects": projects},
                "rationale": "Keep project descriptions evidence-grounded.",
                "evidence_references": [],
            }
        )
    if "overall_relevance" in payload.sections:
        improvements.append(
            {
                "section": "overall_relevance",
                "proposed_content": {},
                "rationale": "No unsupported claim will be added.",
                "evidence_references": [],
            }
        )

    proposal_id = str(uuid.uuid4())
    try:
        db.add(
            ImprovementProposal(
                id=proposal_id,
                resume_id=resume.id,
                user_id=current_user.id,
                source_resume_json=resume.resume_json,
                proposals_json=improvements,
                status="pending",
            )
        )
        db.commit()
        complete_ai_reservation(
            db,
            reservation=reservation,
            status="completed",
        )
    except Exception:
        complete_ai_reservation(
            db,
            reservation=reservation,
            status="failed",
        )
        raise
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=resume.id,
        event_type="resume_improvement_proposed",
        outcome="success",
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={"proposal_id": proposal_id},
    )
    db.commit()
    return ImprovementProposalResponse(
        proposal_id=proposal_id,
        improvements=improvements,
        provider=provider,
        model=model,
    )


@router.post(
    "/{resume_id}/improvement-proposals/{proposal_id}/apply",
    response_model=ResumeResponse,
)
def apply_improvement_proposal(
    resume_id: str,
    proposal_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    resume = db.scalar(
        select(Resume)
        .where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .with_for_update()
    )
    proposal = db.scalar(
        select(ImprovementProposal)
        .where(
            ImprovementProposal.id == proposal_id,
            ImprovementProposal.resume_id == resume_id,
            ImprovementProposal.user_id == current_user.id,
        )
        .with_for_update()
    )
    if resume is None or proposal is None:
        record_resume_audit(
            db,
            actor_id=current_user.id,
            resume_id=resume_id,
            event_type="resume_improvement_apply_rejected",
            outcome="failure",
            correlation_id=None,
            metadata={"proposal_id": proposal_id, "reason": "not_found"},
        )
        db.commit()
        raise HTTPException(status_code=404, detail="Resume or proposal not found")
    if proposal.status != "pending":
        record_resume_audit(
            db,
            actor_id=current_user.id,
            resume_id=resume_id,
            event_type="resume_improvement_apply_rejected",
            outcome="failure",
            correlation_id=None,
            metadata={"proposal_id": proposal_id, "reason": "not_pending"},
        )
        db.commit()
        raise HTTPException(status_code=409, detail="Proposal is no longer pending")
    if resume.resume_json != proposal.source_resume_json:
        record_resume_audit(
            db,
            actor_id=current_user.id,
            resume_id=resume_id,
            event_type="resume_improvement_apply_rejected",
            outcome="failure",
            correlation_id=None,
            metadata={"proposal_id": proposal_id, "reason": "stale_resume"},
        )
        db.commit()
        raise HTTPException(
            status_code=409,
            detail="Resume changed after the proposal was created",
        )
    updated = dict(resume.resume_json or {})
    for improvement in proposal.proposals_json:
        section = improvement.get("section")
        content = improvement.get("proposed_content", {})
        if section == "professional_summary":
            updated["professional_summary"] = content.get(
                "professional_summary",
                updated.get("professional_summary"),
            )
        elif section == "technical_skills":
            updated["technical_skills"] = content.get(
                "technical_skills",
                updated.get("technical_skills"),
            )
        elif section == "experience":
            updated["employment"] = content.get(
                "employment",
                updated.get("employment"),
            )
        elif section == "projects":
            updated["projects"] = content.get(
                "projects",
                updated.get("projects"),
            )
    proposal.status = "applied"
    db.add(
        ResumeVersion(
            resume_id=resume.id,
            user_id=current_user.id,
            change_type="ai_improved",
            resume_json=updated,
            ats_evaluation=resume.ats_evaluation,
            review_results=resume.review_results,
            template_id=resume.template_id,
        )
    )
    resume.resume_json = updated
    resume.generation_status = ResumeGenerationStatus.NEEDS_REVIEW
    resume.current_stage = "needs_review"
    prior_limitations = (
        resume.review_results.get("remaining_limitations", [])
        if isinstance(resume.review_results, dict)
        else []
    )
    requires_restore_revalidation = any(
        "revalidate this restored resume" in str(limit).casefold()
        for limit in prior_limitations
    )
    remaining_limitations = (
        [
            "Revalidate this restored resume against the current master profile.",
        ]
        if requires_restore_revalidation
        else [
            "Review AI-proposed changes before reapproval.",
        ]
    )
    resume.review_results = {
        "approved": False,
        "quality_assessment": "needs_revision",
        "factual_issues": [],
        "formatting_issues": [],
        "revision_instructions": [
            "Review AI-proposed changes before reapproval.",
        ],
        "evidence_references": [],
        "remaining_limitations": remaining_limitations,
    }
    db.commit()
    reassess_resume_ats(resume)
    validate_edited_resume(resume_id, db, current_user)
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=resume.id,
        event_type="resume_improvement_applied",
        outcome="success",
        correlation_id=None,
        metadata={"proposal_id": proposal.id},
    )
    db.commit()
    db.refresh(resume)
    return response_from_resume(resume)


@router.post("/{resume_id}/validate", response_model=ResumeResponse)
def validate_edited_resume(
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
        raise HTTPException(status_code=404, detail="Resume not found")
    if not resume.resume_json or not resume.profile_snapshot:
        raise HTTPException(
            status_code=409,
            detail="Resume or candidate evidence unavailable",
        )
    profile = db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_master.is_(True),
            CandidateProfile.is_archived.is_(False),
        )
    )
    if profile is None:
        profile = resume.profile_snapshot
        if not isinstance(profile, dict) or not profile:
            raise HTTPException(
                status_code=409,
                detail="Current master profile unavailable",
            )
    else:
        profile = profile.profile_json
    document = ResumeDocument.model_validate(resume.resume_json)
    issues: list[FactualIssue] = []
    profile_contact = profile.get("contact", {})
    resume_contact = document.contact
    profile_links = {
        (
            str(link.get("label", "")).strip().casefold(),
            str(link.get("url", "")).strip().rstrip("/").casefold(),
        )
        for link in profile_contact.get("links", [])
    }
    resume_links = {
        (
            str(link.label).strip().casefold(),
            str(link.url).strip().rstrip("/").casefold(),
        )
        for link in resume_contact.links
    }
    if (
        str(profile_contact.get("email", "")).strip().casefold()
        != str(resume_contact.email).strip().casefold()
        or str(profile_contact.get("full_name", "")).strip().casefold()
        != str(resume_contact.full_name).strip().casefold()
        or str(profile_contact.get("phone", "") or "").strip()
        != str(resume_contact.phone or "").strip()
        or str(profile_contact.get("location", "") or "").strip()
        != str(resume_contact.location or "").strip()
        or not resume_links.issubset(profile_links)
    ):
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_contact_information",
                message="Contact information differs from the master profile.",
            )
        )
    technical_skills = profile.get("technical_skills", {})
    if isinstance(technical_skills, dict):
        skill_groups = technical_skills.values()
    elif isinstance(technical_skills, list):
        skill_groups = (
            category.get("skills", [])
            if isinstance(category, dict)
            else []
            for category in technical_skills
        )
    else:
        skill_groups = []
    profile_skills = {
        str(skill).strip().casefold()
        for skills in skill_groups
        for skill in (skills if isinstance(skills, list) else [])
    }
    resume_skills = {
        str(skill).strip().casefold()
        for category in document.technical_skills
        for skill in category.skills
    }
    unsupported = sorted(resume_skills - profile_skills)
    if unsupported:
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_technical_skill",
                message="Unsupported skills: " + ", ".join(unsupported[:20]),
            )
        )
    profile_summary = profile.get("professional_summary")
    if profile_summary is not None and document.professional_summary != profile_summary:
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_professional_summary",
                message=(
                    "The resume professional summary differs "
                    "from the master profile."
                ),
            )
        )
    source_certs = {
        (
            str(cert.get("name", "")).strip().casefold(),
            str(cert.get("issuer", "")).strip().casefold(),
        )
        for cert in profile.get("certifications", [])
    }
    resume_certs = {
        (
            str(cert.name).strip().casefold(),
            str(cert.issuer).strip().casefold(),
        )
        for cert in document.certifications
    }
    if not resume_certs.issubset(source_certs):
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_certification",
                message="A certification is absent from master profile evidence.",
            )
        )
    for education in document.education:
        source_education = next(
            (
                item
                for item in profile.get("education", [])
                if str(item.get("institution", "")).strip().casefold()
                == str(education.institution).strip().casefold()
            ),
            None,
        )
        if source_education:
            if (
                str(education.degree or "") != str(source_education.get("degree") or "")
                or str(education.field_of_study or "")
                != str(source_education.get("field_of_study") or "")
                or str(education.start_date or "")
                != str(source_education.get("start_date") or "")
                or str(education.end_date or "")
                != str(source_education.get("end_date") or "")
            ):
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_education_details",
                        message=(
                            "Education degree, field, or dates differ "
                            "from the master profile."
                        ),
                    )
                )
    for cert in document.certifications:
        source_cert = next(
            (
                item
                for item in profile.get("certifications", [])
                if str(item.get("name", "")).strip().casefold()
                == str(cert.name).strip().casefold()
                and str(item.get("issuer", "")).strip().casefold()
                == str(cert.issuer).strip().casefold()
            ),
            None,
        )
        if source_cert:
            if (
                str(cert.issue_date or "") != str(source_cert.get("issue_date") or "")
                or str(cert.expiration_date or "")
                != str(source_cert.get("expiration_date") or "")
                or str(cert.credential_id or "")
                != str(source_cert.get("credential_id") or "")
                or str(cert.url or "") != str(source_cert.get("url") or "")
            ):
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_certification_details",
                        message=(
                            "Certification dates or credential details differ "
                            "from master-profile evidence."
                        ),
                    )
                )
    source_employment = {
        (
            str(entry.get("employer", "")).strip().casefold(),
            str(entry.get("job_title", "")).strip().casefold(),
            str(entry.get("start_date", "")),
            str(entry.get("end_date", "") or ""),
        )
        for entry in profile.get("employment", [])
    }
    resume_employment = {
        (
            str(entry.employer).strip().casefold(),
            str(entry.job_title).strip().casefold(),
            str(entry.start_date),
            str(entry.end_date or ""),
        )
        for entry in document.employment
    }
    if resume_employment - source_employment:
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_employment",
                message=(
                    "The resume contains employment facts absent "
                    "from the master profile."
                ),
            )
        )
    source_projects = {
        str(entry.get("name", "")).strip().casefold()
        for entry in profile.get("projects", [])
    }
    resume_projects = {
        str(entry.name).strip().casefold() for entry in document.projects
    }
    if not resume_projects.issubset(source_projects):
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_project",
                message="The resume contains a project absent from the master profile.",
            )
        )
    source_education = {
        (
            str(entry.get("institution", "")).strip().casefold(),
            str(entry.get("degree", "")).strip().casefold(),
        )
        for entry in profile.get("education", [])
    }
    resume_education = {
        (
            str(entry.institution).strip().casefold(),
            str(entry.degree or "").strip().casefold(),
        )
        for entry in document.education
    }
    if not resume_education.issubset(source_education):
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_education",
                message="The resume contains education absent from the master profile.",
            )
        )
    for project in document.projects:
        source_project = next(
            (
                item
                for item in profile.get("projects", [])
                if str(item.get("name", "")).strip().casefold()
                == str(project.name).strip().casefold()
            ),
            None,
        )
        if source_project:
            source_project_text = {
                str(item).strip().casefold()
                for item in (
                    [source_project.get("description", "")]
                    + source_project.get("responsibilities", [])
                    + source_project.get("results", [])
                    + source_project.get("technologies", [])
                )
                if item
            }
            resume_project_text = {
                str(project.description).strip().casefold(),
                *[str(item).strip().casefold() for item in project.responsibilities],
                *[str(item).strip().casefold() for item in project.results],
                *[str(item).strip().casefold() for item in project.technologies],
            }
            if not resume_project_text.issubset(source_project_text):
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_project_claim",
                        message=(
                            "The resume contains project claims absent "
                            "from the master profile."
                        ),
                    )
                )
    source_achievements = {
        str(item.get("description", "")).strip().casefold()
        for item in profile.get("achievements", [])
    }
    resume_achievements = {
        str(item).strip().casefold() for item in document.achievements
    }
    if not resume_achievements.issubset(source_achievements):
        issues.append(
            FactualIssue(
                severity="blocking",
                code="unsupported_achievement",
                message=(
                    "The resume contains achievements absent from the master profile."
                ),
            )
        )
    for entry in document.employment:
        source_entry = next(
            (
                item
                for item in profile.get("employment", [])
                if (
                    str(item.get("employer", "")).strip().casefold()
                    == str(entry.employer).strip().casefold()
                    and str(item.get("job_title", "")).strip().casefold()
                    == str(entry.job_title).strip().casefold()
                )
            ),
            None,
        )
        if source_entry:
            source_responsibilities = {
                str(item).strip().casefold()
                for item in source_entry.get("responsibilities", [])
            }
            source_achievements = {
                str(item).strip().casefold()
                for item in source_entry.get("achievements", [])
            }
            unsupported_bullets = (
                set(str(item).strip().casefold() for item in entry.responsibilities)
                - source_responsibilities
            ) | (
                set(str(item).strip().casefold() for item in entry.achievements)
                - source_achievements
            )
            if unsupported_bullets:
                issues.append(
                    FactualIssue(
                        severity="blocking",
                        code="unsupported_employment_bullet",
                        message="The resume contains unsupported employment bullets.",
                    )
                )
    review = ReviewResult(
        approved=not issues,
        quality_assessment="good" if not issues else "needs_revision",
        factual_issues=issues,
        formatting_issues=[],
        revision_instructions=[issue.message for issue in issues] if issues else [],
        evidence_references=[],
        remaining_limitations=[],
    )
    resume.review_results = review.model_dump(mode="json")
    resume.profile_snapshot = profile
    resume.generation_status = (
        ResumeGenerationStatus.COMPLETED
        if review.approved_for_completion
        else ResumeGenerationStatus.NEEDS_REVIEW
    )
    resume.current_stage = (
        "completed"
        if resume.generation_status == ResumeGenerationStatus.COMPLETED
        else "needs_review"
    )
    db.commit()
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=resume.id,
        event_type="resume_validated",
        outcome="success",
        correlation_id=None,
        metadata={
            "approved": review.approved,
            "quality_assessment": review.quality_assessment,
        },
    )
    db.commit()
    db.refresh(resume)
    return response_from_resume(resume)


@router.patch("/{resume_id}/content", response_model=ResumeResponse)
def edit_resume_content(
    resume_id: str,
    payload: ResumeDocument,
    template_id: str = "ats_professional",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    if template_id not in {
        "ats_professional",
        "classic_professional",
        "modern_technical",
        "compact_professional",
        "executive_professional",
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported resume template",
        )
    resume = db.scalar(
        select(Resume)
        .where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .with_for_update()
    )
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    if resume.generation_status in {
        ResumeGenerationStatus.PENDING,
        ResumeGenerationStatus.RUNNING,
    }:
        raise HTTPException(
            status_code=409,
            detail="Resume generation is not complete",
        )
    version = ResumeVersion(
        resume_id=resume.id,
        user_id=current_user.id,
        change_type="manually_edited",
        resume_json=payload.model_dump(mode="json"),
        ats_evaluation=resume.ats_evaluation,
        review_results=resume.review_results,
        template_id=template_id,
    )
    db.add(version)
    resume.resume_json = payload.model_dump(mode="json")
    resume.template_id = template_id
    resume.generation_status = ResumeGenerationStatus.NEEDS_REVIEW
    resume.current_stage = "needs_review"
    prior_limitations = (
        resume.review_results.get("remaining_limitations", [])
        if isinstance(resume.review_results, dict)
        else []
    )
    requires_restore_revalidation = any(
        "revalidate this restored resume" in str(limit).casefold()
        for limit in prior_limitations
    )
    remaining_limitations = [
        "New manual claims may not yet be verified against the master profile."
    ]
    if requires_restore_revalidation:
        remaining_limitations.append(
            "Revalidate this restored resume against the current master profile."
        )
    resume.review_results = {
        "approved": False,
        "quality_assessment": "needs_revision",
        "factual_issues": [],
        "formatting_issues": [],
        "revision_instructions": [
            "Manually edited content requires factual re-review."
        ],
        "evidence_references": [],
        "remaining_limitations": remaining_limitations,
    }
    db.commit()
    reassess_resume_ats(resume)
    validate_edited_resume(resume_id, db, current_user)
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=resume.id,
        event_type="resume_manual_edit",
        outcome="success",
        correlation_id=None,
        metadata={"template_id": template_id},
    )
    db.commit()
    db.refresh(resume)
    return response_from_resume(resume)


@router.get("/{resume_id}/versions", response_model=list[ResumeVersionResponse])
def list_resume_versions(
    resume_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ResumeVersionResponse]:
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    versions = db.scalars(
        select(ResumeVersion)
        .where(
            ResumeVersion.resume_id == resume_id,
            ResumeVersion.user_id == current_user.id,
        )
        .order_by(ResumeVersion.created_at.desc())
    ).all()
    return [ResumeVersionResponse.model_validate(v) for v in versions]


@router.post(
    "/{resume_id}/versions/{version_id}/restore", response_model=ResumeResponse
)
def restore_resume_version(
    resume_id: str,
    version_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    version = db.scalar(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.resume_id == resume_id,
            ResumeVersion.user_id == current_user.id,
        )
    )
    if resume is None or version is None:
        raise HTTPException(status_code=404, detail="Resume or version not found")
    db.add(
        ResumeVersion(
            resume_id=resume.id,
            user_id=current_user.id,
            change_type="restored",
            resume_json=resume.resume_json or version.resume_json,
            ats_evaluation=resume.ats_evaluation,
            review_results=resume.review_results,
            template_id=resume.template_id,
        )
    )
    resume.resume_json = version.resume_json
    resume.template_id = version.template_id
    resume.ats_evaluation = version.ats_evaluation
    resume.review_results = {
        "approved": False,
        "quality_assessment": "needs_revision",
        "factual_issues": [],
        "formatting_issues": [],
        "revision_instructions": [
            "Revalidate this restored resume against the current master profile.",
        ],
        "evidence_references": [],
        "remaining_limitations": [
            "Revalidate this restored resume against the current master profile.",
        ],
    }
    resume.generation_status = ResumeGenerationStatus.NEEDS_REVIEW
    db.commit()
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=resume.id,
        event_type="resume_version_restored",
        outcome="success",
        correlation_id=None,
        metadata={"version_id": version.id},
    )
    db.commit()
    db.refresh(resume)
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
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=resume_id,
        event_type="resume_deleted",
        outcome="success",
        correlation_id=None,
        metadata={},
    )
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
    if template_id not in {
        "ats_professional",
        "classic_professional",
        "modern_technical",
        "compact_professional",
        "executive_professional",
    }:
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
    if any(
        "revalidate" in str(limit).casefold() for limit in review.remaining_limitations
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Restore revalidation is required before export",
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
    record_resume_audit(
        db,
        actor_id=current_user.id,
        resume_id=resume.id,
        event_type="resume_exported",
        outcome="success",
        correlation_id=correlation_id,
        metadata={"format": export_format, "template_id": template_id},
    )
    db.commit()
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
