from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.me import router as me_router
from app.api.v1.monitoring import router as monitoring_router
from app.api.v1.profiles import router as profiles_router
from app.api.v1.resumes import router as resumes_router
from app.core.audit import audit_logger
from app.core.config import get_settings
from app.core.middleware import CorrelationAndSecurityMiddleware
from app.export.mcp_client import MCPClientService, MCPExportError
from app.llm.base import LLMProvider
from app.llm.exceptions import LLMError
from app.llm.factory import create_llm_provider, get_llm_provider
from app.observability.dashboard import PrometheusMonitor
from app.observability.metrics import (
    metrics_payload,
    rag_knowledge_documents,
    rag_vector_chunks,
)
from app.observability.middleware import PrometheusMiddleware
from app.orchestration.executor import GenerationExecutor
from app.rag.factory import create_embedding_provider
from app.rag.loader import discover_documents
from app.rag.retrieval import RetrievalService
from app.rag.vector_store import ChromaVectorStore


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        provider = getattr(app.state, "llm_provider", None)
        owns_provider = provider is None
        if provider is None:
            provider = create_llm_provider(settings)
            app.state.llm_provider = provider
        executor = GenerationExecutor(provider, settings)
        app.state.monitoring_service = PrometheusMonitor(
            base_url=settings.prometheus_url
        )
        app.state.rag_available = False
        app.state.rag_document_count = 0
        app.state.rag_chunk_count = 0
        app.state.retrieval_service = None
        if settings.rag_enabled:
            try:
                embedding = create_embedding_provider(settings)
                store = ChromaVectorStore(
                    persist_directory=settings.chroma_persist_directory,
                    collection_name=settings.chroma_collection_name,
                    embedding_provider=embedding,
                )
                retrieval = RetrievalService(
                    store,
                    top_k=settings.rag_top_k,
                    relevance_threshold=settings.rag_relevance_threshold,
                    context_budget_tokens=settings.rag_context_budget,
                    embedding_model_id=embedding.model_id,
                    collection_fingerprint=store.collection.name,
                )
                app.state.retrieval_service = retrieval
                app.state.rag_available = True
                try:
                    knowledge_root = (
                        Path(__file__).resolve().parents[2] / "knowledge_base"
                    )
                    app.state.rag_document_count = len(
                        discover_documents(knowledge_root)
                    )
                except Exception:
                    app.state.rag_document_count = 0
                app.state.rag_chunk_count = store.count()
                rag_knowledge_documents.set(app.state.rag_document_count)
                rag_vector_chunks.set(app.state.rag_chunk_count)
            except Exception:
                app.state.rag_available = False
        executor.retrieval_service = app.state.retrieval_service
        app.state.generation_executor = executor
        await executor.recover_interrupted()
        yield
        await executor.shutdown()
        if owns_provider:
            await provider.close()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Enterprise AI Resume Generator Agent",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        debug=settings.debug,
        lifespan=lifespan,
    )
    application.add_middleware(CorrelationAndSecurityMiddleware)
    application.add_middleware(PrometheusMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            origin.strip()
            for origin in settings.cors_origins.split(",")
            if origin.strip()
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(me_router, prefix="/api/v1")
    application.include_router(admin_router, prefix="/api/v1")
    application.include_router(monitoring_router, prefix="/api/v1")
    application.include_router(profiles_router, prefix="/api/v1")
    application.include_router(jobs_router, prefix="/api/v1")
    application.include_router(resumes_router, prefix="/api/v1")

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        errors = [
            {
                "type": error["type"],
                "loc": error["loc"],
                "msg": error["msg"],
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request", "errors": errors},
        )

    @application.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        if exc.status_code in {401, 403}:
            audit_logger.info(
                "unauthorized_access",
                status="denied",
                status_code=exc.status_code,
                path=request.url.path,
                correlation_id=getattr(request.state, "correlation_id", None),
            )
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=headers,
        )

    @application.exception_handler(SQLAlchemyError)
    async def database_exception_handler(
        request: Request,
        _: SQLAlchemyError,
    ) -> JSONResponse:
        audit_logger.exception(
            "application_error",
            status="error",
            path=request.url.path,
            correlation_id=getattr(request.state, "correlation_id", None),
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred"},
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        _: Exception,
    ) -> JSONResponse:
        audit_logger.exception(
            "application_error",
            status="error",
            path=request.url.path,
            correlation_id=getattr(request.state, "correlation_id", None),
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred"},
        )

    @application.get("/", tags=["Application"])
    def root() -> dict[str, str]:
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "status": "running",
        }

    @application.get("/api/v1/health", tags=["Health"])
    def health() -> dict[str, str]:
        return {
            "status": "healthy",
            "application": settings.app_name,
        }

    @application.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(
            content=metrics_payload(),
            media_type="text/plain; version=0.0.4",
        )

    @application.get("/api/v1/health/llm", tags=["Health"])
    async def llm_health(
        provider: LLMProvider = Depends(get_llm_provider),
    ) -> dict[str, object]:
        try:
            provider_available = await provider.provider_available()
            model_available = (
                await provider.model_available() if provider_available else False
            )
        except LLMError:
            provider_available = False
            model_available = False

        ready = provider_available and model_available
        response_status = (
            status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        payload = {
            "configured_provider": getattr(
                provider,
                "provider_name",
                settings.llm_provider,
            ),
            "configured_model": getattr(provider, "model", settings.llm_model),
            "provider_available": provider_available,
            "model_available": model_available,
            "ready": ready,
        }
        if not ready:
            raise HTTPException(
                status_code=response_status,
                detail="Configured LLM is not ready",
            )
        return payload

    @application.get("/api/v1/health/rag", tags=["Health"])
    def rag_health() -> dict[str, object]:
        enabled = settings.rag_enabled
        available = bool(getattr(application.state, "rag_available", False))
        ready = enabled and available
        payload = {
            "rag_enabled": enabled,
            "embedding_provider_ready": available,
            "vector_store_ready": available,
            "collection_available": available,
            "document_count": getattr(application.state, "rag_document_count", 0),
            "chunk_count": getattr(application.state, "rag_chunk_count", 0),
            "ready": ready,
        }
        if enabled and not available:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAG is configured but unavailable",
            )
        return payload

    @application.get("/api/v1/health/mcp", tags=["Health"])
    async def mcp_health() -> dict[str, object]:
        if not settings.mcp_enabled:
            return {
                "mcp_enabled": False,
                "server_available": False,
                "tools_available": [],
                "ready": False,
            }
        client = MCPClientService(
            timeout_seconds=settings.mcp_timeout_seconds,
            max_output_bytes=settings.mcp_max_output_bytes,
        )
        try:
            tools = await client.discover_tools()
        except MCPExportError:
            tools = []
        expected = {
            "generate_resume_pdf",
            "generate_resume_docx",
        }
        available = expected.issubset(set(tools))
        payload = {
            "mcp_enabled": True,
            "server_available": bool(tools),
            "tools_available": sorted(set(tools).intersection(expected)),
            "ready": available,
        }
        if not available:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="MCP document tools are unavailable",
            )
        return payload

    return application


app = create_app()
