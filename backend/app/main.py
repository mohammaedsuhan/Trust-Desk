"""FastAPI entry point.

Run from the repository root:

    .venv\\Scripts\\python -m uvicorn app.main:app --app-dir backend --reload
"""

from fastapi import FastAPI

from app.api.database import router as database_router
from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.tickets import router as tickets_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Build the application so tests can construct a fresh instance later."""
    settings = get_settings()
    application = FastAPI(title=settings.app_name, version="0.1.0")
    application.include_router(health_router)
    application.include_router(database_router)
    application.include_router(documents_router)
    application.include_router(tickets_router)
    return application


app = create_app()
