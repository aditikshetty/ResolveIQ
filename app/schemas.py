"""Pydantic request and response schemas for the complaint resolution API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    conversation_text: str = Field(..., min_length=5, max_length=20000)
    customer_name: str = Field(default="Anonymous Customer", max_length=120)
    customer_email: str | None = Field(default=None, max_length=200)
    channel: str = Field(default="Chat", max_length=40)
    save: bool = Field(default=True, description="Persist analyzed complaint into the database.")


class BatchAnalyzeItem(BaseModel):
    conversation_text: str = Field(..., min_length=5, max_length=20000)
    customer_name: str = Field(default="Anonymous Customer", max_length=120)
    customer_email: str | None = Field(default=None, max_length=200)
    channel: str = Field(default="Chat", max_length=40)


class BatchAnalyzeRequest(BaseModel):
    items: list[BatchAnalyzeItem] = Field(..., min_length=1, max_length=50)
    save: bool = Field(default=True)


class ComplaintUpdateRequest(BaseModel):
    status: str | None = Field(default=None, max_length=30)
    assigned_team: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=80)
    urgency: str | None = Field(default=None, max_length=20)
    resolution_notes: str | None = Field(default=None, max_length=4000)
    needs_human_review: bool | None = None
    actor: str = Field(default="Support Lead", max_length=80)


class RoutingRuleUpdateRequest(BaseModel):
    team_name: str | None = Field(default=None, max_length=100)
    escalation_team: str | None = Field(default=None, max_length=100)
    sla_critical_mins: int | None = Field(default=None, ge=5, le=1440)
    sla_high_mins: int | None = Field(default=None, ge=5, le=2880)
    sla_medium_mins: int | None = Field(default=None, ge=15, le=4320)
    sla_low_mins: int | None = Field(default=None, ge=30, le=10080)
    auto_escalate_on_critical: bool | None = None
    active: bool | None = None


class AuditLogOut(BaseModel):
    id: int
    actor: str
    action: str
    detail: str
    created_at: datetime


class ComplaintOut(BaseModel):
    ticket_ref: str
    customer_name: str
    customer_email: str | None
    channel: str
    conversation_text: str
    turn_count: int
    summary: str
    category: str
    category_confidence: float
    all_scores: dict[str, float]
    urgency: str
    urgency_score: int
    urgency_reasons: list[str]
    sentiment: str
    sentiment_score: float
    detected_issues: list[dict[str, Any]]
    entities: dict[str, list[str]]
    assigned_team: str
    priority_queue: str
    sla_first_response_mins: int
    sla_resolution_hours: int
    routing_reason: str
    needs_human_review: bool
    escalated: bool
    suggested_reply: str
    recommended_actions: list[str]
    status: str
    resolution_notes: str
    created_at: datetime
    updated_at: datetime
    audit_logs: list[AuditLogOut] = []
