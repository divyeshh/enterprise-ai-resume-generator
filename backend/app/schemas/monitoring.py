from datetime import datetime
from typing import Literal

from pydantic import BaseModel

MonitoringRange = Literal["5m", "1h", "6h", "24h"]


class MetricPoint(BaseModel):
    timestamp: float
    value: float


class MonitoringAlert(BaseModel):
    name: str
    severity: Literal["critical", "warning", "info", "unknown"]
    state: Literal["firing", "pending"]
    active_at: datetime | None = None


class PrometheusSnapshot(BaseModel):
    status: Literal["available", "partial", "unavailable"]
    range: MonitoringRange
    observed_at: datetime
    metrics: dict[str, float | None]
    series: dict[str, list[MetricPoint]]
    alerts: list[MonitoringAlert]
    alerts_available: bool
    unavailable_queries: list[str]


class MonitoringServices(BaseModel):
    database_ready: bool
    provider: str
    model: str
    rag_enabled: bool
    rag_ready: bool
    rag_documents: int
    rag_chunks: int


class MonitoringResponse(BaseModel):
    services: MonitoringServices
    prometheus: PrometheusSnapshot
