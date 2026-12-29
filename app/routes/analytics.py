"""Analytics overview, routing rule management, model info, and sample presets routes."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Complaint, RoutingRule
from app.schemas import RoutingRuleUpdateRequest
from app.services.analyzer import get_model_info

router = APIRouter(prefix="/api", tags=["analytics"])

SAMPLE_PRESETS: list[dict[str, str]] = [
    {
        "id": "fraud",
        "label": "Account Hacked & Fraud",
        "channel": "Chat",
        "customer_name": "Ananya Sharma",
        "text": (
            "Customer: HELP! Someone hacked into my account from another country and changed my email and password!\n"
            "Agent: I'm escalating this right away. Do you see any unauthorized charges?\n"
            "Customer: Yes, a fraudulent charge of $620.00 just hit my Visa card! Please freeze my account immediately!"
        ),
    },
    {
        "id": "billing",
        "label": "Duplicate Charge",
        "channel": "Email",
        "customer_name": "David Park",
        "text": (
            "Hello billing team, my credit card statement shows I was billed twice for my monthly subscription on invoice INV-2026-9914. "
            "Two charges of $89.50 went through this morning. This is the second time this happened and I need an immediate refund and corrected receipt."
        ),
    },
    {
        "id": "tech",
        "label": "API Outage / Data Loss",
        "channel": "Chat",
        "customer_name": "Maya Lin",
        "text": (
            "Our production integration has been throwing HTTP 500 internal server error and ERR_CONN timeouts since 9 AM. "
            "Worse, two project files vanished after the cloud sync failed! This is completely blocking our team's work."
        ),
    },
    {
        "id": "refund",
        "label": "Delayed Refund",
        "channel": "Email",
        "customer_name": "Lucas Meyer",
        "text": (
            "I returned my defective SmartWatch Pro under order ORD-63902 two weeks ago and carrier tracking shows delivered to your warehouse. "
            "Yet I still have not received my refund of $249.00. Please confirm when the money will reflect in my bank account."
        ),
    },
    {
        "id": "delivery",
        "label": "Missing Package",
        "channel": "Phone",
        "customer_name": "Sara Khan",
        "text": (
            "Tracking claims order ORD-48291 was delivered at my doorstep yesterday at 4 PM, "
            "but there is no parcel anywhere around my house and no delivery photo was attached. I paid extra for express next-day delivery."
        ),
    },
    {
        "id": "cancel",
        "label": "Cancel & Locked Account",
        "channel": "Chat",
        "customer_name": "Ben Carter",
        "text": (
            "Please cancel my subscription before it renews on Friday. I tried canceling online myself but my account is locked "
            "and the password reset email link expires immediately when I click it."
        ),
    },
    {
        "id": "inquiry",
        "label": "Product Specs Inquiry",
        "channel": "Email",
        "customer_name": "Neha Kapoor",
        "text": (
            "Hi team, quick question: Is the UltraBook 14 compatible with dual 4K monitors over USB-C, "
            "and do you offer educational or volume discounts if our university buys 20 units?"
        ),
    },
]


@router.get("/health")
def health_check() -> dict:
    info = get_model_info()
    return {"status": "ok", "model_loaded": info["loaded"], "model_version": info["model_version"]}


@router.get("/model/info")
def model_info() -> dict:
    info = get_model_info()
    info["sample_presets"] = SAMPLE_PRESETS
    return info


@router.get("/analytics/overview")
def analytics_overview(db: Session = Depends(get_db)) -> dict:
    rows = db.query(Complaint).all()
    total = len(rows)

    category_counts = Counter(r.category for r in rows)
    urgency_counts = Counter(r.urgency for r in rows)
    team_counts = Counter(r.assigned_team for r in rows)
    status_counts = Counter(r.status for r in rows)
    channel_counts = Counter(r.channel for r in rows)
    sentiment_counts = Counter(r.sentiment for r in rows)

    open_count = sum(1 for r in rows if r.status in {"Open", "In Progress", "Escalated"})
    escalated_count = sum(1 for r in rows if r.escalated)
    critical_count = sum(1 for r in rows if r.urgency == "Critical")
    needs_review_count = sum(1 for r in rows if r.needs_human_review)
    avg_confidence = round(sum(r.category_confidence for r in rows) / total, 4) if total else 0.0
    avg_urgency_score = round(sum(r.urgency_score for r in rows) / total, 1) if total else 0.0

    # Team workload matrix (total, open, critical)
    teams_set = sorted(team_counts.keys())
    team_workload = []
    for t in teams_set:
        t_rows = [r for r in rows if r.assigned_team == t]
        team_workload.append({
            "team": t,
            "total": len(t_rows),
            "open": sum(1 for r in t_rows if r.status in {"Open", "In Progress", "Escalated"}),
            "critical": sum(1 for r in t_rows if r.urgency == "Critical"),
            "avg_sla_mins": round(sum(r.sla_first_response_mins for r in t_rows) / len(t_rows)) if t_rows else 0,
        })
    team_workload.sort(key=lambda x: (x["critical"], x["open"], x["total"]), reverse=True)

    return {
        "kpis": {
            "total_complaints": total,
            "active_complaints": open_count,
            "critical_count": critical_count,
            "escalated_count": escalated_count,
            "needs_review_count": needs_review_count,
            "resolved_count": status_counts.get("Resolved", 0) + status_counts.get("Closed", 0),
            "avg_confidence": avg_confidence,
            "avg_urgency_score": avg_urgency_score,
        },
        "by_category": dict(category_counts.most_common()),
        "by_urgency": {u: urgency_counts.get(u, 0) for u in ["Critical", "High", "Medium", "Low"]},
        "by_team": dict(team_counts.most_common()),
        "by_status": dict(status_counts.most_common()),
        "by_channel": dict(channel_counts.most_common()),
        "by_sentiment": dict(sentiment_counts.most_common()),
        "team_workload": team_workload,
        "model": get_model_info(),
    }


def _serialize_rule(r: RoutingRule) -> dict:
    return {
        "id": r.id,
        "category": r.category,
        "team_name": r.team_name,
        "escalation_team": r.escalation_team,
        "description": r.description,
        "sla_critical_mins": r.sla_critical_mins,
        "sla_high_mins": r.sla_high_mins,
        "sla_medium_mins": r.sla_medium_mins,
        "sla_low_mins": r.sla_low_mins,
        "sla_critical_res_hours": r.sla_critical_res_hours,
        "sla_high_res_hours": r.sla_high_res_hours,
        "sla_medium_res_hours": r.sla_medium_res_hours,
        "sla_low_res_hours": r.sla_low_res_hours,
        "auto_escalate_on_critical": r.auto_escalate_on_critical,
        "active": r.active,
    }


@router.get("/routing-rules")
def list_routing_rules(db: Session = Depends(get_db)) -> dict:
    rules = db.query(RoutingRule).order_by(RoutingRule.category.asc()).all()
    return {"items": [_serialize_rule(r) for r in rules]}


@router.patch("/routing-rules/{rule_id}")
def update_routing_rule(rule_id: int, req: RoutingRuleUpdateRequest, db: Session = Depends(get_db)) -> dict:
    rule = db.query(RoutingRule).filter(RoutingRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail=f"Routing rule {rule_id} not found")

    for field, value in req.model_dump(exclude_none=True).items():
        setattr(rule, field, value)

    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)
