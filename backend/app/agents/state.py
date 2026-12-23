from typing import Any, Literal, TypedDict


class GenerationExecutionMetadata(TypedDict, total=False):
    llm_call_count: int
    retry_count: int
    revision_count: int
    started_at: str
    completed_at: str
    agent_metadata: list[dict[str, Any]]


class ResumeGenerationState(TypedDict, total=False):
    generation_id: str
    user_id: str
    correlation_id: str
    candidate_profile_snapshot: dict[str, Any]
    job_description_snapshot: dict[str, Any]
    profile_analysis: dict[str, Any] | None
    ats_analysis: dict[str, Any] | None
    resume_document: dict[str, Any] | None
    last_valid_resume_document: dict[str, Any] | None
    review_result: dict[str, Any] | None
    revision_count: int
    current_stage: str
    generation_status: Literal[
        "pending",
        "running",
        "completed",
        "failed",
        "needs_review",
    ]
    safe_error: dict[str, str] | None
    execution_metadata: GenerationExecutionMetadata
    llm_call_budget: int
    retrieval_metadata: dict[str, Any] | None
    retrieval_cache: dict[str, Any]
    max_revisions: int
