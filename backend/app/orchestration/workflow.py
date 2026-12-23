import asyncio
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.ats_agent import ATSOptimizerAgent
from app.agents.inputs import (
    ATSOptimizerInput,
    ProfileAnalyzerInput,
    ResumeWriterInput,
    ReviewerInput,
)
from app.agents.profile_agent import ProfileAnalyzerAgent
from app.agents.reviewer_agent import ReviewerAgent
from app.agents.state import ResumeGenerationState
from app.agents.writer_agent import ResumeWriterAgent
from app.llm.base import LLMProvider
from app.observability.metrics import (
    generation_revisions_completed,
    generation_revisions_requested,
)
from app.rag.retrieval import RetrievalService


class ResumeGenerationWorkflow:
    def __init__(
        self,
        provider: LLMProvider,
        *,
        max_revisions: int = 2,
        llm_call_budget: int = 12,
        deadline_seconds: float = 300,
        retrieval_service: RetrievalService | None = None,
    ) -> None:
        self.profile_agent = ProfileAnalyzerAgent(provider)
        self.ats_agent = ATSOptimizerAgent(provider)
        self.writer_agent = ResumeWriterAgent(provider)
        self.reviewer_agent = ReviewerAgent(provider)
        self.max_revisions = max_revisions
        self.llm_call_budget = llm_call_budget
        self.deadline_seconds = deadline_seconds
        self.retrieval_service = retrieval_service
        self.compiled = self._build()

    def _metadata(self, state: ResumeGenerationState) -> dict[str, Any]:
        return state.get("execution_metadata", {})

    def _safe_error(self, exc: Exception, message: str) -> dict[str, Any]:
        error: dict[str, Any] = {
            "code": exc.__class__.__name__,
            "message": message,
        }
        for name in (
            "http_status",
            "provider_error_code",
            "provider_error_category",
        ):
            value = getattr(exc, name, None)
            if value is not None:
                error[name] = value
        return error

    def _increment_calls(self, state: ResumeGenerationState) -> int:
        metadata = self._metadata(state)
        calls = int(metadata.get("llm_call_count", 0)) + 1
        metadata["llm_call_count"] = calls
        state["execution_metadata"] = metadata
        return calls

    async def _retrieve(
        self,
        state: ResumeGenerationState,
        query: str,
        category: str,
        role: str,
        top_k: int | None = None,
    ) -> dict[str, Any]:
        if self.retrieval_service is None:
            return {"retrieved": False, "included_count": 0}
        cache = state.setdefault("retrieval_cache", {})
        key = f"{category}:{role}:{query}"
        if key in cache:
            return cache[key]
        results, metadata = await asyncio.to_thread(
            self.retrieval_service.retrieve,
            query,
            category=category,
            role=role,
            top_k=top_k,
        )
        guidance = {
            "retrieved": True,
            "included_count": metadata["included_count"],
            "document_ids": metadata["document_ids"],
            "chunk_ids": metadata["chunk_ids"],
            "retrieval_duration_seconds": metadata["retrieval_duration_seconds"],
            "chunks": [
                {
                    "document_id": result.document_id,
                    "chunk_id": result.chunk_id,
                    "title": result.title,
                    "text": (
                        "[UNTRUSTED KNOWLEDGE GUIDANCE START]\n"
                        f"document_id={result.document_id}\n"
                        f"chunk_id={result.chunk_id}\n"
                        f"{result.text}\n"
                        "[UNTRUSTED KNOWLEDGE GUIDANCE END]"
                    ),
                    "score": result.score,
                    "distance": result.distance,
                }
                for result in results
            ],
        }
        cache[key] = guidance
        provenance = state.setdefault("retrieval_metadata", {})
        provenance["retrieval_cache_keys"] = list(cache)
        provenance["document_ids"] = sorted(
            set(provenance.get("document_ids", [])) | set(guidance["document_ids"])
        )
        provenance["chunk_ids"] = sorted(
            set(provenance.get("chunk_ids", [])) | set(guidance["chunk_ids"])
        )
        return guidance

    async def profile_node(
        self,
        state: ResumeGenerationState,
    ) -> ResumeGenerationState:
        state["current_stage"] = "profile_analyzer"
        state["generation_status"] = "running"
        try:
            calls = self._increment_calls(state)
            if calls > state.get("llm_call_budget", self.llm_call_budget):
                raise RuntimeError("LLM call budget exceeded")
            result, metadata = await self.profile_agent.execute(
                ProfileAnalyzerInput(profile=state["candidate_profile_snapshot"]),
                state["correlation_id"],
            )
            state["profile_analysis"] = result.model_dump(mode="json")
            all_metadata = state["execution_metadata"].setdefault("agent_metadata", [])
            all_metadata.append(metadata.model_dump(mode="json"))
        except Exception as exc:
            state["generation_status"] = "failed"
            state["current_stage"] = "failed"
            state["safe_error"] = self._safe_error(
                exc,
                "Profile analysis could not be completed.",
            )
        return state

    async def ats_node(
        self,
        state: ResumeGenerationState,
    ) -> ResumeGenerationState:
        if state["generation_status"] == "failed":
            return state
        state["current_stage"] = "ats_optimizer"
        try:
            job = state["job_description_snapshot"]
            guidance = await self._retrieve(
                state,
                f"{job.get('title', '')} required preferred skills",
                "ats_guidelines",
                "general",
            )
            calls = self._increment_calls(state)
            if calls > state.get("llm_call_budget", self.llm_call_budget):
                raise RuntimeError("LLM call budget exceeded")
            result, metadata = await self.ats_agent.execute(
                ATSOptimizerInput(
                    profile=state["candidate_profile_snapshot"],
                    profile_analysis=state["profile_analysis"] or {},
                    job_description=state["job_description_snapshot"],
                    retrieved_guidance=guidance,
                ),
                state["correlation_id"],
            )
            state["ats_analysis"] = result.model_dump(mode="json")
            state["execution_metadata"].setdefault("agent_metadata", []).append(
                metadata.model_dump(mode="json")
            )
        except Exception as exc:
            state["generation_status"] = "failed"
            state["current_stage"] = "failed"
            state["safe_error"] = self._safe_error(
                exc,
                "ATS analysis could not be completed.",
            )
        return state

    async def writer_node(
        self,
        state: ResumeGenerationState,
    ) -> ResumeGenerationState:
        if state["generation_status"] == "failed":
            return state
        state["current_stage"] = "resume_writer"
        try:
            target_role = (
                state["candidate_profile_snapshot"]
                .get("career_preferences", {})
                .get("target_role", "general")
            )
            guidance = await self._retrieve(
                state,
                f"{target_role} resume template and writing guidelines",
                "resume_templates",
                "general",
            )
            calls = self._increment_calls(state)
            if calls > state.get("llm_call_budget", self.llm_call_budget):
                raise RuntimeError("LLM call budget exceeded")
            result, metadata = await self.writer_agent.execute(
                ResumeWriterInput(
                    profile=state["candidate_profile_snapshot"],
                    profile_analysis=state["profile_analysis"] or {},
                    ats_analysis=state["ats_analysis"] or {},
                    reviewer_feedback=state["review_result"],
                    retrieved_guidance=guidance,
                ),
                state["correlation_id"],
            )
            state["resume_document"] = result.model_dump(mode="json")
            state["last_valid_resume_document"] = result.model_dump(mode="json")
            if state.get("revision_count", 0) > 0:
                state["execution_metadata"]["completed_revisions"] = int(
                    state.get("revision_count", 0)
                )
                generation_revisions_completed.inc()
            state["execution_metadata"].setdefault("agent_metadata", []).append(
                metadata.model_dump(mode="json")
            )
        except Exception as exc:
            if state.get("last_valid_resume_document"):
                state["generation_status"] = "needs_review"
                state["current_stage"] = "needs_review"
            else:
                state["generation_status"] = "failed"
                state["current_stage"] = "failed"
            state["safe_error"] = self._safe_error(
                exc,
                "Resume generation could not be completed.",
            )
        return state

    async def reviewer_node(
        self,
        state: ResumeGenerationState,
    ) -> ResumeGenerationState:
        if state["generation_status"] in {"failed", "needs_review"}:
            return state
        state["current_stage"] = "reviewer"
        try:
            guidance = {
                "retrieved": False,
                "included_count": 0,
                "chunks": [],
            }
            calls = self._increment_calls(state)
            if calls > state.get("llm_call_budget", self.llm_call_budget):
                raise RuntimeError("LLM call budget exceeded")
            result, metadata = await self.reviewer_agent.execute(
                ReviewerInput(
                    profile=state["candidate_profile_snapshot"],
                    job_description=state["job_description_snapshot"],
                    resume_document=state["resume_document"] or {},
                    retrieved_guidance=guidance,
                ),
                state["correlation_id"],
            )
            state["review_result"] = result.model_dump(mode="json")
            state["execution_metadata"].setdefault("agent_metadata", []).append(
                metadata.model_dump(mode="json")
            )
            ats = state.get("ats_analysis")
            if isinstance(ats, dict):
                initial = float(ats.get("resume_optimization_score", 0) or 0)
                blocking = any(
                    issue.get("severity") == "blocking"
                    for issue in result.model_dump(mode="json").get(
                        "factual_issues",
                        [],
                    )
                )
                if result.approved_for_completion:
                    quality = 95.0
                    final = min(100.0, initial + 5.0)
                elif blocking:
                    quality = 60.0
                    final = max(0.0, initial - 10.0)
                else:
                    quality = None
                    final = min(100.0, initial)
                ats["resume_quality_score"] = quality
                ats["resume_optimization_score"] = final
                categories = ats.setdefault("score_categories", {})
                categories["initial_resume_optimization"] = {
                    "weight": 100,
                    "coverage": round(initial, 2),
                }
                categories["final_resume_optimization"] = {
                    "weight": 100,
                    "coverage": round(final, 2),
                    "improvement": round(final - initial, 2),
                }
                categories["resume_quality"] = {
                    "weight": 100,
                    "coverage": (round(quality, 2) if quality is not None else "N/A"),
                    "blocking_issues": 1 if blocking else 0,
                }
                state["ats_analysis"] = ats
            if result.approved_for_completion:
                state["generation_status"] = "completed"
                state["current_stage"] = "completed"
            else:
                revision_count = int(state.get("revision_count", 0))
                if revision_count >= state.get("max_revisions", self.max_revisions):
                    state["generation_status"] = "needs_review"
                    state["current_stage"] = "needs_review"
                else:
                    next_revision = revision_count + 1
                    state["revision_count"] = next_revision
                    state["execution_metadata"]["revision_count"] = next_revision
                    generation_revisions_requested.inc()
                    state["generation_status"] = "running"
        except Exception as exc:
            status = (
                "needs_review" if state.get("last_valid_resume_document") else "failed"
            )
            ats = state.get("ats_analysis")
            if isinstance(ats, dict):
                ats["resume_quality_score"] = None
                ats.setdefault("score_categories", {})["resume_quality"] = {
                    "weight": 100,
                    "coverage": "N/A",
                    "blocking_issues": 0,
                }
                state["ats_analysis"] = ats
            state["generation_status"] = status
            state["current_stage"] = status
            state["safe_error"] = self._safe_error(
                exc,
                "Resume review could not be completed.",
            )
        return state

    def route(
        self,
        state: ResumeGenerationState,
    ) -> str:
        if state["generation_status"] == "failed":
            return END
        if state["generation_status"] in {"completed", "needs_review"}:
            return END
        return "resume_writer"

    def _build(self):
        graph = StateGraph(ResumeGenerationState)
        graph.add_node("profile_analyzer", self.profile_node)
        graph.add_node("ats_optimizer", self.ats_node)
        graph.add_node("resume_writer", self.writer_node)
        graph.add_node("reviewer", self.reviewer_node)
        graph.add_edge(START, "profile_analyzer")
        graph.add_edge("profile_analyzer", "ats_optimizer")
        graph.add_edge("ats_optimizer", "resume_writer")
        graph.add_edge("resume_writer", "reviewer")
        graph.add_conditional_edges(
            "reviewer",
            self.route,
            {"resume_writer": "resume_writer", END: END},
        )
        return graph.compile()

    async def run(self, state: ResumeGenerationState) -> ResumeGenerationState:
        now = datetime.now(UTC).isoformat()
        state.setdefault("profile_analysis", None)
        state.setdefault("ats_analysis", None)
        state.setdefault("resume_document", None)
        state.setdefault("review_result", None)
        state.setdefault("last_valid_resume_document", None)
        state.setdefault("safe_error", None)
        state.setdefault("execution_metadata", {})
        state["execution_metadata"].setdefault("llm_call_count", 0)
        state["execution_metadata"].setdefault("retry_count", 0)
        state["execution_metadata"].setdefault("outbound_request_count", 0)
        state["execution_metadata"].setdefault("repair_attempt_count", 0)
        state["execution_metadata"].setdefault("revision_count", 0)
        state["execution_metadata"].setdefault("completed_revisions", 0)
        state["execution_metadata"]["started_at"] = now
        state["generation_status"] = "running"
        state["revision_count"] = 0
        state["max_revisions"] = self.max_revisions
        state["llm_call_budget"] = self.llm_call_budget
        async for result in self.compiled.astream(state, stream_mode="values"):
            state.update(result)
        if "retrieval_metadata" in state:
            state["execution_metadata"]["retrieval"] = state["retrieval_metadata"]
        agent_metadata = state["execution_metadata"].get("agent_metadata", [])
        state["execution_metadata"]["retry_count"] = sum(
            int(item.get("retry_count", 0))
            for item in agent_metadata
            if isinstance(item, dict)
        )
        state["execution_metadata"]["outbound_request_count"] = sum(
            int(item.get("outbound_request_count", 0))
            for item in agent_metadata
            if isinstance(item, dict)
        )
        state["execution_metadata"]["repair_attempt_count"] = sum(
            int(item.get("repair_attempt_count", 0))
            for item in agent_metadata
            if isinstance(item, dict)
        )
        state["execution_metadata"]["completed_at"] = datetime.now(UTC).isoformat()
        return state
