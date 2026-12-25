import asyncio
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.audit import audit_logger
from app.core.config import Settings
from app.db.session import SessionLocal
from app.llm.base import LLMProvider
from app.models.domain import AIReservation, Resume, ResumeGenerationStatus
from app.observability.metrics import (
    generation_active,
    generation_duration_seconds,
    generation_outcomes_total,
)
from app.orchestration.workflow import ResumeGenerationWorkflow
from app.rag.retrieval import RetrievalService


class GenerationExecutor:
    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings,
    ) -> None:
        self.provider = provider
        self.settings = settings
        self.retrieval_service: RetrievalService | None = None
        self.instance_id = str(uuid.uuid4())
        self._tasks: dict[str, asyncio.Task] = {}
        self._active_ids: set[str] = set()
        self._active_pairs: set[tuple[str, str]] = set()

    def outstanding_count(self) -> int:
        return len(self._active_ids)

    def is_active(self, resume_id: str) -> bool:
        return resume_id in self._active_ids

    def can_submit(self) -> bool:
        return len(self._active_ids) < self.settings.generation_max_outstanding_jobs

    def pair_is_active(
        self,
        candidate_profile_id: str,
        job_description_id: str,
    ) -> bool:
        return (
            candidate_profile_id,
            job_description_id,
        ) in self._active_pairs

    def reserve_pair(
        self,
        candidate_profile_id: str,
        job_description_id: str,
    ) -> None:
        pair = (candidate_profile_id, job_description_id)
        if pair in self._active_pairs:
            raise RuntimeError("An active generation already exists")
        self._active_pairs.add(pair)

    def release_pair(
        self,
        candidate_profile_id: str,
        job_description_id: str,
    ) -> None:
        self._active_pairs.discard((candidate_profile_id, job_description_id))

    async def shutdown(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        self._tasks.clear()
        self._active_ids.clear()
        self._active_pairs.clear()

    async def recover_interrupted(self) -> None:
        try:
            with SessionLocal() as db:
                interrupted = db.scalars(
                    select(Resume).where(
                        Resume.generation_status.in_(
                            [
                                ResumeGenerationStatus.PENDING,
                                ResumeGenerationStatus.RUNNING,
                            ]
                        )
                    )
                ).all()
                for resume in interrupted:
                    metadata = resume.execution_metadata or {}
                    owner = metadata.get("instance_id")
                    if (
                        resume.generation_status == ResumeGenerationStatus.RUNNING
                        and owner
                    ):
                        continue
                    resume.generation_status = ResumeGenerationStatus.FAILED
                    resume.failure_info = {
                        "code": "interrupted_generation",
                        "message": "Generation did not complete before shutdown.",
                    }
                    resume.current_stage = "failed"
                    resume.execution_metadata = {
                        "recovered": True,
                        "recovered_at": datetime.now(UTC).isoformat(),
                    }
                db.commit()
        except SQLAlchemyError:
            return

    def submit(
        self,
        resume_id: str,
        candidate_profile_id: str,
        job_description_id: str,
    ) -> asyncio.Task:
        if resume_id in self._active_ids:
            raise RuntimeError("Generation is already executing")
        if not self.can_submit():
            raise RuntimeError("Outstanding generation limit reached")
        self._active_ids.add(resume_id)
        task = asyncio.create_task(self._run(resume_id))
        self._tasks[resume_id] = task
        task.add_done_callback(
            lambda _: (
                self._active_ids.discard(resume_id),
                self._tasks.pop(resume_id, None),
                self.release_pair(
                    candidate_profile_id,
                    job_description_id,
                ),
            )
        )
        return task

    async def _run(self, resume_id: str) -> None:
        started = time.monotonic()
        generation_active.inc()
        correlation_id = str(uuid.uuid4())
        try:
            with SessionLocal() as db:
                resume = db.get(Resume, resume_id)
                if resume is None:
                    return
                resume.generation_status = ResumeGenerationStatus.RUNNING
                resume.current_stage = "profile_analyzer"
                resume.generation_started_at = datetime.now(UTC)
                existing_metadata = (
                    resume.execution_metadata
                    if isinstance(resume.execution_metadata, dict)
                    else {}
                )
                resume.execution_metadata = {
                    **existing_metadata,
                    "instance_id": self.instance_id,
                    "llm_call_count": 0,
                    "retry_count": 0,
                    "revision_count": 0,
                    "completed_revisions": 0,
                }
                db.commit()
                user_id = resume.user_id
                profile_snapshot = dict(resume.profile_snapshot)
                job_snapshot = dict(resume.job_snapshot)

            workflow = ResumeGenerationWorkflow(
                self.provider,
                max_revisions=self.settings.generation_max_revisions,
                llm_call_budget=self.settings.generation_llm_call_budget,
                deadline_seconds=self.settings.generation_deadline_seconds,
                retrieval_service=self.retrieval_service,
            )
            state = {
                "generation_id": resume_id,
                "user_id": user_id,
                "correlation_id": correlation_id,
                "candidate_profile_snapshot": profile_snapshot,
                "job_description_snapshot": job_snapshot,
                "profile_analysis": None,
                "ats_analysis": None,
                "resume_document": None,
                "review_result": None,
                "revision_count": 0,
                "current_stage": "profile_analyzer",
                "generation_status": "running",
                "safe_error": None,
                "execution_metadata": {
                    "llm_call_count": 0,
                    "retry_count": 0,
                    "revision_count": 0,
                },
            }
            try:
                result = await asyncio.wait_for(
                    workflow.run(state),
                    timeout=self.settings.generation_deadline_seconds,
                )
            except asyncio.TimeoutError:
                last_valid = state.get("last_valid_resume_document")
                status = "needs_review" if last_valid else "failed"
                result = {
                    "generation_status": status,
                    "safe_error": {
                        "code": "generation_deadline_exceeded",
                        "message": (
                            "Resume generation exceeded the configured deadline."
                        ),
                    },
                    "resume_document": last_valid,
                    "ats_analysis": state.get("ats_analysis"),
                    "review_result": state.get("review_result"),
                    "current_stage": status,
                    "execution_metadata": state["execution_metadata"],
                }

            with SessionLocal() as db:
                resume = db.get(Resume, resume_id)
                if resume is None:
                    return
                status = result["generation_status"]
                resume.generation_status = ResumeGenerationStatus(status)
                resume.current_stage = result.get("current_stage", status)
                resume.resume_json = result.get("resume_document")
                resume.ats_evaluation = result.get("ats_analysis")
                resume.review_results = result.get("review_result")
                existing_metadata = (
                    resume.execution_metadata
                    if isinstance(resume.execution_metadata, dict)
                    else {}
                )
                resume.execution_metadata = {
                    **existing_metadata,
                    **result.get("execution_metadata", {}),
                }
                resume.execution_metadata["duration_seconds"] = round(
                    time.monotonic() - started,
                    3,
                )
                resume.generation_completed_at = datetime.now(UTC)
                if result.get("safe_error"):
                    resume.failure_info = result["safe_error"]
                reservation_id = (resume.execution_metadata or {}).get(
                    "ai_reservation_id"
                )
                if reservation_id:
                    reservation = db.get(AIReservation, reservation_id)
                    if reservation is not None:
                        reservation.status = (
                            "completed"
                            if status in {"completed", "needs_review"}
                            else "failed"
                        )
                        from app.models.domain import AIUsageEvent

                        db.add(
                            AIUsageEvent(
                                user_id=resume.user_id,
                                operation_type="resume_generation",
                                status=(
                                    "completed"
                                    if status in {"completed", "needs_review"}
                                    else "failed"
                                ),
                                correlation_id=correlation_id,
                            )
                        )
                else:
                    fallback = db.scalar(
                        select(AIReservation)
                        .where(
                            AIReservation.user_id == resume.user_id,
                            AIReservation.operation_type == "resume_generation",
                            AIReservation.status == "active",
                        )
                        .order_by(AIReservation.created_at.desc())
                        .limit(1)
                    )
                    if fallback is not None:
                        fallback.status = (
                            "completed"
                            if status in {"completed", "needs_review"}
                            else "failed"
                        )
                        from app.models.domain import AIUsageEvent

                        db.add(
                            AIUsageEvent(
                                user_id=resume.user_id,
                                operation_type="resume_generation",
                                status=(
                                    "completed"
                                    if status in {"completed", "needs_review"}
                                    else "failed"
                                ),
                                correlation_id=correlation_id,
                            )
                        )
                db.commit()
            generation_outcomes_total.labels(status).inc()
            generation_duration_seconds.observe(time.monotonic() - started)
            audit_logger.info(
                "resume_generation_completed",
                generation_id=resume_id,
                correlation_id=correlation_id,
                status=result["generation_status"],
                duration_seconds=round(time.monotonic() - started, 3),
            )
            generation_active.dec()
        except asyncio.CancelledError:
            with SessionLocal() as db:
                resume = db.get(Resume, resume_id)
                if resume:
                    resume.generation_status = ResumeGenerationStatus.FAILED
                    resume.current_stage = "failed"
                    resume.failure_info = {
                        "code": "interrupted_generation",
                        "message": "Generation was interrupted.",
                    }
                    db.commit()
            generation_active.dec()
            generation_outcomes_total.labels("failed").inc()
            generation_duration_seconds.observe(time.monotonic() - started)
            raise
        except Exception as exc:
            audit_logger.exception(
                "resume_generation_failed",
                generation_id=resume_id,
                correlation_id=correlation_id,
                failure_category=exc.__class__.__name__,
            )
            with SessionLocal() as db:
                resume = db.get(Resume, resume_id)
                if resume:
                    resume.generation_status = ResumeGenerationStatus.FAILED
                    resume.current_stage = "failed"
                    resume.failure_info = {
                        "code": "generation_failed",
                        "message": "Resume generation failed safely.",
                    }
                    db.commit()
            generation_active.dec()
            generation_outcomes_total.labels("failed").inc()
            generation_duration_seconds.observe(time.monotonic() - started)
