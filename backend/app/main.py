from fastapi import FastAPI

from app.core.config import get_settings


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
