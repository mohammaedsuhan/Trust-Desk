"""Draft reply entity."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utcnow


class DraftReply(Base):
    __tablename__ = "draft_replies"

    draft_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ticket_id: Mapped[str] = mapped_column(
        ForeignKey("tickets.ticket_id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(50), default="generated", nullable=False, index=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list[Any]] = mapped_column(
        JSON, default=list, nullable=False
    )  # knowledge document IDs such as KB-REFUND-001
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(back_populates="draft_replies")
    approvals: Mapped[list["Approval"]] = relationship(
        back_populates="draft", foreign_keys="Approval.draft_id"
    )
    feedback: Mapped[list["Feedback"]] = relationship(back_populates="draft_reply")
