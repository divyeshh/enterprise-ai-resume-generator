from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.me import router as me_router
from app.api.v1.profiles import router as profiles_router
from app.api.v1.resumes import router as resumes_router
from app.core.audit import audit_logger
from app.core.config import get_settings
from app.core.middleware import CorrelationAndSecurityMiddleware


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Enterprise AI Resume Generator Agent",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        debug=settings.debug,
    )
    application.add_middleware(CorrelationAndSecurityMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            origin.strip()
            for origin in settings.cors_origins.split(",")
            if origin.strip()
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(me_router, prefix="/api/v1")
    application.include_router(admin_router, prefix="/api/v1")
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

    return application


app = create_app()
