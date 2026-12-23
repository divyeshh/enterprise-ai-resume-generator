from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AdminOverview(BaseModel):
    total_users: int
    approved_users: int
    pending_users: int
    inactive_users: int
    total_resumes: int
    completed_generations: int
    failed_generations: int
    needs_review_generations: int
    active_generations: int


class AdminGenerationActivity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    status: str
    provider: str | None = None
    model: str | None = None
    duration_seconds: float | None = None
    llm_call_count: int = 0
    outbound_request_count: int = 0
    retry_count: int = 0
    repair_attempt_count: int = 0
    revision_count: int = 0
    completed_revisions: int = 0
    failure_category: str | None = None
    current_stage: str | None = None
    created_at: datetime
    generation_completed_at: datetime | None = None


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_id: str | None = None
    target_id: str | None = None
    event_type: str
    outcome: str
    correlation_id: str | None = None
    metadata_json: dict
    created_at: datetime
