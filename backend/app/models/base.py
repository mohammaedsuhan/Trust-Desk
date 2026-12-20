"""Shared declarative base and UTC timestamp helpers for ORM models."""

from datetime import datetime, timezone

from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    """Return the current UTC time. Used as a column default."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Single declarative base shared by every TrustDesk model."""
