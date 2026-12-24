import asyncio
import json
import math
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.audit import audit_logger
from app.schemas.monitoring import (
    MetricPoint,
    MonitoringAlert,
    MonitoringRange,
    PrometheusSnapshot,
)

PROMETHEUS_URL = "http://127.0.0.1:9090"
RANGE_SECONDS: dict[MonitoringRange, int] = {
    "5m": 300,
    "1h": 3600,
    "6h": 21600,
    "24h": 86400,
}
CACHE_SECONDS = 15
MAX_RESPONSE_BYTES = 1_048_576
ALERT_NAMES = {
    "ResumeForgeApplicationUnavailable",
    "ResumeForgeHighHTTP5xxRate",
    "ResumeForgeGenerationFailures",
    "ResumeForgeMCPExportFailures",
    "ResumeForgeLLMTimeouts",
}

METRIC_QUERIES = {
    "backend_up": 'min(up{job="resumeforge_backend"})',
    "http_requests": "sum(resumeforge_http_requests_total)",
    "http_error_rate": (
        "100 * sum(rate(resumeforge_http_error_requests_total[5m])) / "
        "sum(rate(resumeforge_http_requests_total[5m]))"
    ),
    "http_latency": (
        "sum(resumeforge_http_request_duration_seconds_sum) / "
        "sum(resumeforge_http_request_duration_seconds_count)"
    ),
    "process_cpu_cores": (
        'sum(rate(process_cpu_seconds_total{job="resumeforge_backend"}[5m]))'
    ),
    "process_memory_bytes": (
        'sum(process_resident_memory_bytes{job="resumeforge_backend"})'
    ),
    "generation_requests": "sum(resumeforge_generation_requests_total)",
    "generation_completed": (
        'sum(resumeforge_generation_outcomes_total{outcome="completed"})'
    ),
    "generation_failed": (
        'sum(resumeforge_generation_outcomes_total{outcome="failed"})'
    ),
    "generation_needs_review": (
        'sum(resumeforge_generation_outcomes_total{outcome="needs_review"})'
    ),
    "generation_active": "sum(resumeforge_generation_active)",
    "generation_success_rate": (
        '100 * sum(resumeforge_generation_outcomes_total{outcome="completed"}) / '
        "sum(resumeforge_generation_outcomes_total)"
    ),
    "generation_duration": (
        "sum(resumeforge_generation_duration_seconds_sum) / "
        "sum(resumeforge_generation_duration_seconds_count)"
    ),
    "revisions_requested": "sum(resumeforge_generation_revisions_requested_total)",
    "revisions_completed": "sum(resumeforge_generation_revisions_completed_total)",
    "llm_requests": "sum(resumeforge_llm_requests_total)",
    "llm_input_tokens": "sum(resumeforge_llm_input_tokens_total)",
    "llm_output_tokens": "sum(resumeforge_llm_output_tokens_total)",
    "llm_total_tokens": (
        "sum(resumeforge_llm_input_tokens_total) + "
        "sum(resumeforge_llm_output_tokens_total)"
    ),
    "llm_latency": (
        "sum(resumeforge_llm_request_duration_seconds_sum) / "
        "sum(resumeforge_llm_request_duration_seconds_count)"
    ),
    "llm_retries": "sum(resumeforge_llm_retries_total)",
    "llm_rate_limits": "sum(resumeforge_llm_rate_limit_events_total)",
    "llm_failures": 'sum(resumeforge_llm_requests_total{outcome="failure"})',
    "rag_requests": "sum(resumeforge_rag_retrievals_total)",
    "rag_failures": 'sum(resumeforge_rag_retrievals_total{outcome="failure"})',
    "rag_latency": (
        "sum(resumeforge_rag_retrieval_duration_seconds_sum) / "
        "sum(resumeforge_rag_retrieval_duration_seconds_count)"
    ),
    "mcp_pdf_exports": (
        'sum(resumeforge_mcp_exports_total{format="pdf",outcome="success"})'
    ),
    "mcp_docx_exports": (
        'sum(resumeforge_mcp_exports_total{format="docx",outcome="success"})'
    ),
    "mcp_failures": 'sum(resumeforge_mcp_exports_total{outcome="failure"})',
    "mcp_latency": (
        "sum(resumeforge_mcp_export_duration_seconds_sum) / "
        "sum(resumeforge_mcp_export_duration_seconds_count)"
    ),
    "login_success": (
        'sum(resumeforge_auth_events_total{event="login",outcome="success"})'
    ),
    "login_failure": (
        'sum(resumeforge_auth_events_total{event="login",outcome=~"failure|inactive|unapproved"})'
    ),
    "authorization_denied": (
        'sum(resumeforge_auth_events_total{event="authorization",outcome="denied"})'
    ),
    "http_server_errors": (
        'sum(resumeforge_http_error_requests_total{status_class="5xx"})'
    ),
}

for _agent in ("profile_analyzer", "ats_optimizer", "resume_writer", "reviewer"):
    METRIC_QUERIES[f"agent_{_agent}_duration"] = (
        f'sum(resumeforge_agent_duration_seconds_sum{{agent="{_agent}"}}) / '
        f'sum(resumeforge_agent_duration_seconds_count{{agent="{_agent}"}})'
    )

SERIES_QUERIES = {
    "http_rate": "sum(rate(resumeforge_http_requests_total[5m]))",
    "generation_rate": "sum(rate(resumeforge_generation_requests_total[5m]))",
    **{
        f"agent_{agent}_duration": (
            f'sum(rate(resumeforge_agent_duration_seconds_sum{{agent="{agent}"}}[5m]))'
            " / "
            f'sum(rate(resumeforge_agent_duration_seconds_count{{agent="{agent}"}}[5m]))'
        )
        for agent in ("profile_analyzer", "ats_optimizer", "resume_writer", "reviewer")
    },
}


class PrometheusError(Exception):
    pass


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _instant_value(data: dict[str, Any]) -> float | None:
    result = data.get("result")
    if data.get("resultType") != "vector" or not isinstance(result, list):
        raise PrometheusError("Unexpected instant query result")
    if not result:
        return None
    if len(result) != 1 or not isinstance(result[0], dict):
        raise PrometheusError("Unexpected instant query series")
    value = result[0].get("value")
    if not isinstance(value, list) or len(value) != 2:
        raise PrometheusError("Unexpected instant query value")
    return _number(value[1])


def _series_values(data: dict[str, Any]) -> list[MetricPoint]:
    result = data.get("result")
    if data.get("resultType") != "matrix" or not isinstance(result, list):
        raise PrometheusError("Unexpected range query result")
    if not result:
        return []
    if len(result) != 1 or not isinstance(result[0], dict):
        raise PrometheusError("Unexpected range query series")
    values = result[0].get("values")
    if not isinstance(values, list) or len(values) > 100:
        raise PrometheusError("Unexpected range query values")
    points = []
    for pair in values:
        if not isinstance(pair, list) or len(pair) != 2:
            raise PrometheusError("Unexpected range query value")
        timestamp, value = _number(pair[0]), _number(pair[1])
        if timestamp is not None and value is not None:
            points.append(MetricPoint(timestamp=timestamp, value=value))
    return points


def _alerts(data: dict[str, Any]) -> list[MonitoringAlert]:
    alerts = data.get("alerts")
    if not isinstance(alerts, list) or len(alerts) > 500:
        raise PrometheusError("Unexpected alerts result")
    result = []
    for item in alerts:
        if not isinstance(item, dict) or not isinstance(item.get("labels"), dict):
            raise PrometheusError("Unexpected alert")
        labels = item["labels"]
        name, state = labels.get("alertname"), item.get("state")
        if name not in ALERT_NAMES or state not in {"pending", "firing"}:
            continue
        severity = labels.get("severity")
        if severity not in {"critical", "warning", "info"}:
            severity = "unknown"
        active_at = item.get("activeAt")
        try:
            timestamp = (
                datetime.fromisoformat(active_at.replace("Z", "+00:00"))
                if isinstance(active_at, str)
                else None
            )
        except ValueError:
            timestamp = None
        result.append(
            MonitoringAlert(
                name=name,
                state=state,
                severity=severity,
                active_at=timestamp,
            )
        )
    return result[:50]


class PrometheusMonitor:
    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
        base_url: str = PROMETHEUS_URL,
    ) -> None:
        self._transport = transport
        self._base_url = base_url
        self._cache: dict[MonitoringRange, tuple[float, PrometheusSnapshot]] = {}
        self._lock = asyncio.Lock()

    async def _get(
        self,
        client: httpx.AsyncClient,
        semaphore: asyncio.Semaphore,
        path: str,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        async with semaphore:
            async with client.stream("GET", path, params=params) as response:
                response.raise_for_status()
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_RESPONSE_BYTES:
                        raise PrometheusError("Response exceeds size limit")
        try:
            payload = json.loads(content)
        except (ValueError, UnicodeDecodeError) as exc:
            raise PrometheusError("Invalid Prometheus response") from exc
        if not isinstance(payload, dict) or payload.get("status") != "success":
            raise PrometheusError("Prometheus reported an error")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise PrometheusError("Invalid Prometheus data")
        return data

    async def snapshot(self, selected_range: MonitoringRange) -> PrometheusSnapshot:
        async with self._lock:
            cached = self._cache.get(selected_range)
            if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
                return cached[1]
            snapshot = await self._collect(selected_range)
            self._cache[selected_range] = (time.monotonic(), snapshot)
            return snapshot

    async def _collect(self, selected_range: MonitoringRange) -> PrometheusSnapshot:
        now = time.time()
        duration = RANGE_SECONDS[selected_range]
        semaphore = asyncio.Semaphore(8)
        async with httpx.AsyncClient(
            base_url=self._base_url,
            transport=self._transport,
            timeout=httpx.Timeout(2.0),
            trust_env=False,
            follow_redirects=False,
        ) as client:
            requests = [
                self._get(client, semaphore, "/api/v1/query", {"query": expression})
                for expression in METRIC_QUERIES.values()
            ]
            requests += [
                self._get(
                    client,
                    semaphore,
                    "/api/v1/query_range",
                    {
                        "query": expression,
                        "start": str(now - duration),
                        "end": str(now),
                        "step": str(max(15, duration // 60)),
                    },
                )
                for expression in SERIES_QUERIES.values()
            ]
            requests.append(self._get(client, semaphore, "/api/v1/alerts"))
            try:
                responses = await asyncio.wait_for(
                    asyncio.gather(*requests, return_exceptions=True),
                    timeout=8.0,
                )
            except TimeoutError:
                audit_logger.warning("prometheus_timeout", status="unavailable")
                return PrometheusSnapshot(
                    status="unavailable",
                    range=selected_range,
                    observed_at=datetime.now(UTC),
                    metrics={name: None for name in METRIC_QUERIES},
                    series={name: [] for name in SERIES_QUERIES},
                    alerts=[],
                    alerts_available=False,
                    unavailable_queries=[*METRIC_QUERIES, *SERIES_QUERIES, "alerts"],
                )

        unavailable: list[str] = []
        metrics: dict[str, float | None] = {}
        series: dict[str, list[MetricPoint]] = {}
        successes = 0
        names = [*METRIC_QUERIES, *SERIES_QUERIES, "alerts"]
        metric_count = len(METRIC_QUERIES)
        for index, (name, response) in enumerate(zip(names, responses, strict=True)):
            try:
                if isinstance(response, BaseException):
                    raise PrometheusError("Prometheus request failed") from response
                if index < metric_count:
                    metrics[name] = _instant_value(response)
                elif name != "alerts":
                    series[name] = _series_values(response)
                else:
                    alerts = _alerts(response)
                successes += 1
            except PrometheusError:
                unavailable.append(name)
                if index < metric_count:
                    metrics[name] = None
                elif name != "alerts":
                    series[name] = []
                else:
                    alerts = []

        if unavailable:
            audit_logger.warning(
                "prometheus_queries_failed",
                status="unavailable",
                failed_count=len(unavailable),
            )
        if not unavailable:
            status = "available"
        elif successes:
            status = "partial"
        else:
            status = "unavailable"
        return PrometheusSnapshot(
            status=status,
            range=selected_range,
            observed_at=datetime.now(UTC),
            metrics=metrics,
            series=series,
            alerts=alerts,
            alerts_available="alerts" not in unavailable,
            unavailable_queries=unavailable,
        )
