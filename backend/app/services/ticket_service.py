"""Database retrieval for tickets. No business logic beyond querying."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Ticket


def list_tickets(
    session: Session,
    *,
    skip: int = 0,
    limit: int = 50,
    category: str | None = None,
    priority: str | None = None,
    status: str | None = None,
) -> list[Ticket]:
    """Return tickets matching the optional filters, ordered by creation."""
    statement = (
        select(Ticket)
        .options(selectinload(Ticket.customer), selectinload(Ticket.order))
        .order_by(Ticket.created_at, Ticket.ticket_id)
        .offset(skip)
        .limit(limit)
    )
    if category is not None:
        statement = statement.where(Ticket.category == category)
    if priority is not None:
        statement = statement.where(Ticket.priority == priority)
    if status is not None:
        statement = statement.where(Ticket.status == status)
    return list(session.scalars(statement).all())


def get_ticket(session: Session, ticket_id: str) -> Ticket | None:
    """Return one ticket with customer and order loaded, or None."""
    statement = (
        select(Ticket)
        .options(selectinload(Ticket.customer), selectinload(Ticket.order))
        .where(Ticket.ticket_id == ticket_id)
    )
    return session.scalar(statement)
