"""Pydantic schemas for ticket API responses."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TicketCustomer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: str
    name: str
    tier: str | None = None
    country: str | None = None
    verified: bool


class TicketOrder(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: str
    status: str
    total: float | None = None
    currency: str | None = None
    tracking_number: str | None = None


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ticket_id: str
    customer_id: str
    order_id: str | None = None
    channel: str | None = None
    subject: str
    body: str
    status: str
    category: str | None = None
    priority: str | None = None
    sentiment: str | None = None
    should_escalate: bool | None = None
    created_at: datetime
    updated_at: datetime
    customer: TicketCustomer | None = None
    order: TicketOrder | None = None
