"""Agent run trace entity for auditability."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utcnow


class AgentRunTrace(Base):
    __tablename__ = "agent_run_traces"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ticket_id: Mapped[str] = mapped_column(
        ForeignKey("tickets.ticket_id"), nullable=False, index=True
    )
    run_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    retrieved_doc_ids: Mapped[list[Any]] = mapped_column(
        JSON, default=list, nullable=False
    )
    tool_calls: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    guardrail_results: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    model_provider: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    cost_estimate: Mapped[Any] = mapped_column(Numeric(10, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(back_populates="agent_runs")
