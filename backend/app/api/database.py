"""Database connectivity endpoint. Separate from the process liveness check."""

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.database.session import DatabaseConnectionError, check_database_connection

router = APIRouter(tags=["database"])


class DatabaseHealthResponse(BaseModel):
    status: str
    detail: str | None = None


@router.get(
    "/database/health",
    response_model=DatabaseHealthResponse,
    response_model_exclude_none=True,
)
def database_health(response: Response) -> DatabaseHealthResponse:
    """Run SELECT 1 against PostgreSQL. Does not create tables."""
    try:
        check_database_connection()
    except DatabaseConnectionError as exc:
        response.status_code = 503
        return DatabaseHealthResponse(status="error", detail=exc.message)
    return DatabaseHealthResponse(status="ok")
