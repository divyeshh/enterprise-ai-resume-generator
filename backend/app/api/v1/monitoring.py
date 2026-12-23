from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.audit import audit_logger
from app.core.auth import require_admin
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.monitoring import (
    MonitoringRange,
    MonitoringResponse,
    MonitoringServices,
)

router = APIRouter(prefix="/admin/monitoring", tags=["Monitoring"])


@router.get("", response_model=MonitoringResponse)
async def monitoring_dashboard(
    request: Request,
    selected_range: MonitoringRange = Query(default="1h", alias="range"),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MonitoringResponse:
    try:
        await run_in_threadpool(db.execute, text("SELECT 1"))
        database_ready = True
    except SQLAlchemyError:
        database_ready = False
        audit_logger.warning(
            "monitoring_database_unavailable",
            status="unavailable",
            correlation_id=getattr(request.state, "correlation_id", None),
        )
    settings = get_settings()
    provider = request.app.state.llm_provider
    services = MonitoringServices(
        database_ready=database_ready,
        provider=getattr(provider, "provider_name", settings.llm_provider),
        model=getattr(provider, "model", settings.llm_model),
        rag_enabled=settings.rag_enabled,
        rag_ready=bool(getattr(request.app.state, "rag_available", False)),
        rag_documents=getattr(request.app.state, "rag_document_count", 0),
        rag_chunks=getattr(request.app.state, "rag_chunk_count", 0),
    )
    snapshot = await request.app.state.monitoring_service.snapshot(selected_range)
    return MonitoringResponse(services=services, prometheus=snapshot)
