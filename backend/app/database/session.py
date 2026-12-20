"""Synchronous SQLAlchemy engine, sessions, and a PostgreSQL connectivity check.

Importing this module does not open a connection. The engine is created on first use.
"""

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


class DatabaseConfigError(Exception):
    """DATABASE_URL is missing or is not a usable SQLAlchemy URL."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class DatabaseConnectionError(Exception):
    """PostgreSQL could not be reached or rejected the connection."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Create the shared engine from DATABASE_URL. Does not connect yet."""
    global _engine
    if _engine is None:
        database_url = get_settings().database_url.strip()
        if not database_url:
            raise DatabaseConfigError(
                "DATABASE_URL is not set. Copy .env.example to .env in the project root and set it."
            )
        try:
            _engine = create_engine(database_url, pool_pre_ping=True)
        except SQLAlchemyError as exc:
            raise DatabaseConfigError(
                "DATABASE_URL is not a valid SQLAlchemy PostgreSQL URL."
            ) from exc
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the shared session factory bound to the engine."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            expire_on_commit=False,
        )
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one database session per request.

    The session is closed after the request. If the request fails, the
    transaction is rolled back. This function does not create tables.
    """
    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_connection() -> None:
    """Run SELECT 1. Raise DatabaseConnectionError when PostgreSQL is unavailable.

    This does not create tables or read application data.
    """
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except DatabaseConfigError as exc:
        raise DatabaseConnectionError(exc.message) from exc
    except SQLAlchemyError as exc:
        raise DatabaseConnectionError(_safe_connection_message(exc)) from exc


def _safe_connection_message(exc: SQLAlchemyError) -> str:
    """Explain a connection failure without returning the database URL or password."""
    original = str(getattr(exc, "orig", exc)).lower()
    if "password authentication failed" in original or "authentication failed" in original:
        return "PostgreSQL rejected the username or password in DATABASE_URL."
    if "database" in original and "does not exist" in original:
        return "The database named in DATABASE_URL does not exist."
    if "could not translate host name" in original or "getaddrinfo failed" in original:
        return "The database host in DATABASE_URL could not be resolved."
    if "connection refused" in original or "timed out" in original or "timeout" in original:
        return (
            "PostgreSQL is not reachable. Confirm it is running and the host "
            "and port in DATABASE_URL are correct."
        )
    return (
        "Could not connect to PostgreSQL. Check DATABASE_URL and that the "
        "database server is running."
    )


def main() -> None:
    """Print the connectivity result. Exit with status 1 when the check fails."""
    try:
        check_database_connection()
    except DatabaseConnectionError as exc:
        print("database: error")
        print(exc.message)
        raise SystemExit(1)
    print("database: ok")
