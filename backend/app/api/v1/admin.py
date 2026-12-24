from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit_logger
from app.core.auth import require_admin
from app.core.config import get_settings
from app.db.session import get_db
from app.models.domain import AuditEvent, Resume, ResumeGenerationStatus
from app.models.user import User, UserRole
from app.schemas.admin import (
    AdminGenerationActivity,
    AdminOverview,
    AuditEventResponse,
)
from app.schemas.auth import ActivationRequest, ApprovalRequest, UserResponse
from app.services.resource_limits import (
    DEFAULT_ACCESS_POLICY,
    DEFAULT_AI_LIMITS,
    get_setting,
    set_setting,
)

router = APIRouter(prefix="/admin", tags=["Administration"])


def record_audit(
    db: Session,
    *,
    actor_id: str | None,
    target_id: str | None,
    event_type: str,
    outcome: str,
    correlation_id: str | None,
    metadata: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor_id,
            target_id=target_id,
            event_type=event_type,
            outcome=outcome,
            correlation_id=correlation_id,
            metadata_json=metadata or {},
        )
    )


@router.get("/settings")
def get_administrative_settings(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    return {
        "access_policy": get_setting(
            db,
            "access_policy",
            DEFAULT_ACCESS_POLICY,
        ),
        "ai_limits": get_setting(
            db,
            "ai_limits",
            DEFAULT_AI_LIMITS,
        ),
    }


@router.put("/settings")
def update_administrative_settings(
    payload: dict,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    access_policy = payload.get("access_policy")
    ai_limits = payload.get("ai_limits")
    if access_policy is not None:
        mode = access_policy.get("registration_mode")
        if mode not in {"manual_approval", "automatic_approval", "invitation_only"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported registration mode",
            )
        if mode == "automatic_approval":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Automatic approval requires an unavailable "
                    "email verification provider"
                ),
            )
        access_policy = set_setting(
            db,
            "access_policy",
            dict(access_policy),
        )
    else:
        access_policy = get_setting(
            db,
            "access_policy",
            DEFAULT_ACCESS_POLICY,
        )
    if ai_limits is not None:
        daily = int(ai_limits.get("daily_operations", 5))
        per_user = int(ai_limits.get("per_user_concurrent", 1))
        app_concurrent = int(ai_limits.get("application_concurrent", 3))
        if not 1 <= daily <= 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Daily AI operation limit must be between 1 and 100",
            )
        if not 1 <= per_user <= 10 or not 1 <= app_concurrent <= 50:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Concurrent AI limits are outside the supported range",
            )
        ai_limits = set_setting(
            db,
            "ai_limits",
            {
                "daily_operations": daily,
                "per_user_concurrent": per_user,
                "application_concurrent": app_concurrent,
            },
        )
    else:
        ai_limits = get_setting(db, "ai_limits", DEFAULT_AI_LIMITS)
    record_audit(
        db,
        actor_id=admin.id,
        target_id=None,
        event_type="administrative_settings_changed",
        outcome="success",
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={"access_policy": access_policy, "ai_limits": ai_limits},
    )
    db.commit()
    return {"access_policy": access_policy, "ai_limits": ai_limits}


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
    record_audit(
        db,
        actor_id=admin.id,
        target_id=user.id,
        event_type="account_approval_changed",
        outcome="success",
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={"is_approved": user.is_approved},
    )
    db.commit()
    audit_logger.info(
        "administrator_approval_changed",
        administrator_id=admin.id,
        user_id=user.id,
        is_approved=user.is_approved,
        correlation_id=getattr(request.state, "correlation_id", None),
        status="success",
    )
    return user_response(user)


@router.patch("/users/{user_id}/activation", response_model=UserResponse)
def set_activation(
    user_id: str,
    payload: ActivationRequest,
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
    if user.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An administrator cannot deactivate their own account",
        )
    if not payload.is_active:
        active_admin_count = (
            db.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == UserRole.ADMIN,
                    User.is_active.is_(True),
                )
            )
            or 0
        )
        if user.role.value == "admin" and active_admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The final active administrator cannot be deactivated",
            )
    user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    record_audit(
        db,
        actor_id=admin.id,
        target_id=user.id,
        event_type="account_activation_changed",
        outcome="success",
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={"is_active": user.is_active},
    )
    db.commit()
    return user_response(user)


@router.post("/rag/reingest")
def reingest_knowledge(
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    if not settings.rag_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="RAG is disabled",
        )
    from pathlib import Path

    from app.rag.factory import create_embedding_provider
    from app.rag.ingestion import ingest_knowledge
    from app.rag.vector_store import ChromaVectorStore

    provider = create_embedding_provider(settings)
    store = ChromaVectorStore(
        persist_directory=settings.chroma_persist_directory,
        collection_name=settings.chroma_collection_name,
        embedding_provider=provider,
    )
    root = Path(__file__).resolve().parents[4] / "knowledge_base"
    summary = ingest_knowledge(root, store)
    record_audit(
        db,
        actor_id=admin.id,
        target_id=None,
        event_type="rag_reingested",
        outcome="success",
        correlation_id=getattr(request.state, "correlation_id", None),
        metadata={
            "document_count": summary["document_count"],
            "chunk_count": summary["chunk_count"],
        },
    )
    db.commit()
    store.close()
    return dict(summary)


@router.get("/overview", response_model=AdminOverview)
def admin_overview(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminOverview:
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    approved_users = (
        db.scalar(
            select(func.count()).select_from(User).where(User.is_approved.is_(True))
        )
        or 0
    )
    inactive_users = (
        db.scalar(
            select(func.count()).select_from(User).where(User.is_active.is_(False))
        )
        or 0
    )
    total_resumes = db.scalar(select(func.count()).select_from(Resume)) or 0
    completed = (
        db.scalar(
            select(func.count())
            .select_from(Resume)
            .where(Resume.generation_status == ResumeGenerationStatus.COMPLETED)
        )
        or 0
    )
    failed = (
        db.scalar(
            select(func.count())
            .select_from(Resume)
            .where(Resume.generation_status == ResumeGenerationStatus.FAILED)
        )
        or 0
    )
    needs_review = (
        db.scalar(
            select(func.count())
            .select_from(Resume)
            .where(Resume.generation_status == ResumeGenerationStatus.NEEDS_REVIEW)
        )
        or 0
    )
    active = (
        db.scalar(
            select(func.count())
            .select_from(Resume)
            .where(
                Resume.generation_status.in_(
                    [ResumeGenerationStatus.PENDING, ResumeGenerationStatus.RUNNING]
                )
            )
        )
        or 0
    )
    return AdminOverview(
        total_users=total_users,
        approved_users=approved_users,
        pending_users=total_users - approved_users,
        inactive_users=inactive_users,
        total_resumes=total_resumes,
        completed_generations=completed,
        failed_generations=failed,
        needs_review_generations=needs_review,
        active_generations=active,
    )


@router.get("/generation-activity", response_model=list[AdminGenerationActivity])
def generation_activity(
    status_filter: str | None = Query(default=None, alias="status"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AdminGenerationActivity]:
    query = (
        select(Resume).order_by(Resume.created_at.desc()).offset(offset).limit(limit)
    )
    if status_filter:
        try:
            allowed = ResumeGenerationStatus(status_filter)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported generation status",
            ) from exc
        query = query.where(Resume.generation_status == allowed)
    resumes = db.scalars(query).all()
    activity: list[AdminGenerationActivity] = []
    for resume in resumes:
        metadata = resume.execution_metadata or {}
        agent_metadata = metadata.get("agent_metadata", [])
        providers = sorted(
            {
                str(item.get("provider"))
                for item in agent_metadata
                if isinstance(item, dict) and item.get("provider")
            }
        )
        models = sorted(
            {
                str(item.get("model"))
                for item in agent_metadata
                if isinstance(item, dict) and item.get("model")
            }
        )
        duration = None
        if resume.generation_started_at and resume.generation_completed_at:
            duration = round(
                (
                    resume.generation_completed_at - resume.generation_started_at
                ).total_seconds(),
                3,
            )
        failure_category = None
        if isinstance(resume.failure_info, dict):
            failure_category = resume.failure_info.get("code")
        activity.append(
            AdminGenerationActivity(
                id=resume.id,
                title=resume.title,
                status=resume.generation_status.value,
                provider=", ".join(providers) if providers else None,
                model=", ".join(models) if models else None,
                duration_seconds=duration,
                llm_call_count=int(metadata.get("llm_call_count", 0)),
                outbound_request_count=int(metadata.get("outbound_request_count", 0)),
                retry_count=int(metadata.get("retry_count", 0)),
                repair_attempt_count=int(metadata.get("repair_attempt_count", 0)),
                revision_count=int(metadata.get("revision_count", 0)),
                completed_revisions=int(metadata.get("completed_revisions", 0)),
                failure_category=failure_category,
                current_stage=resume.current_stage,
                created_at=resume.created_at,
                generation_completed_at=resume.generation_completed_at,
            )
        )
    return activity


@router.get("/audit-events", response_model=list[AuditEventResponse])
def audit_events(
    event_type: str | None = None,
    outcome: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    query = (
        select(AuditEvent)
        .order_by(AuditEvent.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    if event_type:
        query = query.where(AuditEvent.event_type == event_type)
    if outcome:
        query = query.where(AuditEvent.outcome == outcome)
    return [
        AuditEventResponse.model_validate(event) for event in db.scalars(query).all()
    ]
