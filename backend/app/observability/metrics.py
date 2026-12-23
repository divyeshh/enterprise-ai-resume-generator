from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    GCCollector,
    Histogram,
    PlatformCollector,
    ProcessCollector,
    generate_latest,
)

registry = CollectorRegistry()
ProcessCollector(registry=registry)
PlatformCollector(registry=registry)
GCCollector(registry=registry)

http_requests_total = Counter(
    "resumeforge_http_requests_total",
    "HTTP requests by method, route template and status class",
    ("method", "route", "status_class"),
    registry=registry,
)
http_request_duration_seconds = Histogram(
    "resumeforge_http_request_duration_seconds",
    "HTTP request duration",
    ("method", "route"),
    registry=registry,
)
http_active_requests = Gauge(
    "resumeforge_http_active_requests",
    "Active HTTP requests",
    registry=registry,
)
http_error_requests_total = Counter(
    "resumeforge_http_error_requests_total",
    "HTTP 4xx and 5xx requests",
    ("method", "route", "status_class"),
    registry=registry,
)

generation_requests_total = Counter(
    "resumeforge_generation_requests_total",
    "Accepted resume generation requests",
    registry=registry,
)
generation_active = Gauge(
    "resumeforge_generation_active",
    "Active generation executions",
    registry=registry,
)
generation_outcomes_total = Counter(
    "resumeforge_generation_outcomes_total",
    "Terminal resume generation outcomes",
    ("outcome",),
    registry=registry,
)
generation_duration_seconds = Histogram(
    "resumeforge_generation_duration_seconds",
    "Resume generation duration",
    registry=registry,
)
generation_revisions_requested = Counter(
    "resumeforge_generation_revisions_requested_total",
    "Requested resume revisions",
    registry=registry,
)
generation_revisions_completed = Counter(
    "resumeforge_generation_revisions_completed_total",
    "Completed resume revisions",
    registry=registry,
)

agent_invocations_total = Counter(
    "resumeforge_agent_invocations_total",
    "Agent invocations",
    ("agent", "outcome"),
    registry=registry,
)
agent_duration_seconds = Histogram(
    "resumeforge_agent_duration_seconds",
    "Agent execution duration",
    ("agent",),
    registry=registry,
)

llm_requests_total = Counter(
    "resumeforge_llm_requests_total",
    "LLM provider requests",
    ("provider", "mode", "outcome"),
    registry=registry,
)
llm_request_duration_seconds = Histogram(
    "resumeforge_llm_request_duration_seconds",
    "LLM provider request duration",
    ("provider", "mode"),
    registry=registry,
)
llm_input_tokens = Counter(
    "resumeforge_llm_input_tokens_total",
    "Provider-reported input tokens",
    ("provider",),
    registry=registry,
)
llm_output_tokens = Counter(
    "resumeforge_llm_output_tokens_total",
    "Provider-reported output tokens",
    ("provider",),
    registry=registry,
)
llm_retries_total = Counter(
    "resumeforge_llm_retries_total",
    "Provider retry attempts",
    ("provider", "failure_category"),
    registry=registry,
)
llm_rate_limit_events = Counter(
    "resumeforge_llm_rate_limit_events_total",
    "Provider rate-limit responses",
    ("provider",),
    registry=registry,
)
llm_failures_total = Counter(
    "resumeforge_llm_failures_total",
    "LLM provider failures",
    ("provider", "mode", "failure_category"),
    registry=registry,
)
llm_outbound_requests_total = Counter(
    "resumeforge_llm_outbound_requests_total",
    "Actual outbound LLM HTTP requests",
    ("provider", "mode", "outcome"),
    registry=registry,
)
llm_repair_attempts_total = Counter(
    "resumeforge_llm_repair_attempts_total",
    "Structured-output repair attempts",
    ("provider", "failure_category"),
    registry=registry,
)

rag_retrievals_total = Counter(
    "resumeforge_rag_retrievals_total",
    "RAG retrieval requests",
    ("outcome",),
    registry=registry,
)
rag_retrieval_duration_seconds = Histogram(
    "resumeforge_rag_retrieval_duration_seconds",
    "RAG retrieval duration",
    registry=registry,
)
rag_chunks_retrieved = Gauge(
    "resumeforge_rag_chunks_retrieved",
    "Most recent retrieved chunk count",
    registry=registry,
)
rag_chunks_included = Gauge(
    "resumeforge_rag_chunks_included",
    "Most recent included chunk count",
    registry=registry,
)
rag_knowledge_documents = Gauge(
    "resumeforge_rag_knowledge_documents",
    "Curated knowledge document count",
    registry=registry,
)
rag_vector_chunks = Gauge(
    "resumeforge_rag_vector_chunks",
    "Vector-store chunk count",
    registry=registry,
)

mcp_exports_total = Counter(
    "resumeforge_mcp_exports_total",
    "MCP document exports",
    ("format", "outcome"),
    registry=registry,
)
mcp_export_duration_seconds = Histogram(
    "resumeforge_mcp_export_duration_seconds",
    "MCP document export duration",
    ("format",),
    registry=registry,
)
mcp_export_bytes = Histogram(
    "resumeforge_mcp_export_bytes",
    "MCP generated document byte count",
    ("format",),
    registry=registry,
)

auth_events_total = Counter(
    "resumeforge_auth_events_total",
    "Authentication and authorization outcomes",
    ("event", "outcome"),
    registry=registry,
)


def metrics_payload() -> bytes:
    return generate_latest(registry)
