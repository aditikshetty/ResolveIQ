"""SQLAlchemy ORM models for complaints, routing rules, and audit logs."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_ref: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), default="Anonymous Customer")
    customer_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    channel: Mapped[str] = mapped_column(String(40), default="Chat", index=True)

    conversation_text: Mapped[str] = mapped_column(Text, nullable=False)
    turn_count: Mapped[int] = mapped_column(Integer, default=1)
    summary: Mapped[str] = mapped_column(Text, default="")

    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    category_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    all_scores_json: Mapped[str] = mapped_column(Text, default="{}")

    urgency: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    urgency_score: Mapped[int] = mapped_column(Integer, nullable=False)
    urgency_reasons_json: Mapped[str] = mapped_column(Text, default="[]")

    sentiment: Mapped[str] = mapped_column(String(30), default="Neutral")
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)

    detected_issues_json: Mapped[str] = mapped_column(Text, default="[]")
    entities_json: Mapped[str] = mapped_column(Text, default="{}")

    assigned_team: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    priority_queue: Mapped[str] = mapped_column(String(30), default="P3 - Medium")
    sla_first_response_mins: Mapped[int] = mapped_column(Integer, default=240)
    sla_resolution_hours: Mapped[int] = mapped_column(Integer, default=24)
    routing_reason: Mapped[str] = mapped_column(Text, default="")

    needs_human_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    suggested_reply: Mapped[str] = mapped_column(Text, default="")
    recommended_actions_json: Mapped[str] = mapped_column(Text, default="[]")

    status: Mapped[str] = mapped_column(String(30), default="Open", index=True)
    resolution_notes: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    audit_logs: Mapped[list[AuditLog]] = relationship(
        "AuditLog",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="AuditLog.created_at.desc()",
    )


class RoutingRule(Base):
    __tablename__ = "routing_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    category: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    escalation_team: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    sla_critical_mins: Mapped[int] = mapped_column(Integer, default=15)
    sla_high_mins: Mapped[int] = mapped_column(Integer, default=60)
    sla_medium_mins: Mapped[int] = mapped_column(Integer, default=240)
    sla_low_mins: Mapped[int] = mapped_column(Integer, default=720)
    sla_critical_res_hours: Mapped[int] = mapped_column(Integer, default=4)
    sla_high_res_hours: Mapped[int] = mapped_column(Integer, default=12)
    sla_medium_res_hours: Mapped[int] = mapped_column(Integer, default=24)
    sla_low_res_hours: Mapped[int] = mapped_column(Integer, default=72)
    auto_escalate_on_critical: Mapped[bool] = mapped_column(Boolean, default=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    complaint_id: Mapped[int] = mapped_column(Integer, ForeignKey("complaints.id"), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(80), default="System")
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    complaint: Mapped[Complaint] = relationship("Complaint", back_populates="audit_logs")
