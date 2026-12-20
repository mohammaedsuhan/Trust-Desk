"""Human approval entity for draft replies and tool actions."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utcnow


class Approval(Base):
    __tablename__ = "approvals"

    approval_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    draft_id: Mapped[str | None] = mapped_column(
        ForeignKey("draft_replies.draft_id"), nullable=True, index=True
    )
    tool_action_id: Mapped[str | None] = mapped_column(
        ForeignKey("tool_actions.action_id"), nullable=True, index=True
    )
    reviewer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    decision: Mapped[str] = mapped_column(String(50), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    draft: Mapped["DraftReply | None"] = relationship(
        back_populates="approvals", foreign_keys=[draft_id]
    )
    tool_action: Mapped["ToolAction | None"] = relationship(
        back_populates="approvals", foreign_keys=[tool_action_id]
    )
