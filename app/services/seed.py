"""Seed default routing rules and sample analyzed complaints on first boot."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import AuditLog, Complaint, RoutingRule
from app.services.analyzer import analyze_conversation
from app.services.router import DEFAULT_ROUTING_RULES

SAMPLE_CONVERSATIONS: list[dict[str, str]] = [
    {
        "customer_name": "Priya Nair",
        "customer_email": "priya.nair@example.com",
        "channel": "Chat",
        "status": "Escalated",
        "text": (
            "Customer: Urgent!! Someone hacked into my account and changed my recovery email 10 minutes ago. "
            "I also see an unauthorized charge of $499.00 on my Visa card!\n"
            "Agent: I'm treating this as urgent. Can you confirm your account email?\n"
            "Customer: Yes, priya.nair@example.com. Please freeze my account immediately!"
        ),
    },
    {
        "customer_name": "Marcus Chen",
        "customer_email": "m.chen@acme-io.com",
        "channel": "Email",
        "status": "Open",
        "text": (
            "Hi support, I was charged twice for our monthly subscription on invoice INV-2026-4410. "
            "Both transactions of $149.99 settled on my corporate card this morning. This is blocking our expense reconciliation. "
            "Please refund the duplicate charge immediately and send an updated invoice."
        ),
    },
    {
        "customer_name": "Sofia Alvarez",
        "customer_email": "sofia.alvarez@example.com",
        "channel": "Chat",
        "status": "In Progress",
        "text": (
            "Customer: My API integration is failing with HTTP 504 errors and breaking our production workflow right now.\n"
            "Agent: Sorry to hear that — which error code are you seeing in logs?\n"
            "Customer: We see ERR_CONN and HTTP 504 since 08:30 AM. This is the second time I am reaching out today!"
        ),
    },
    {
        "customer_name": "Daniel Brooks",
        "customer_email": "dbrooks@example.com",
        "channel": "Phone",
        "status": "Open",
        "text": (
            "Hello, I returned my Wireless Headphones X2 under order ORD-78412 two weeks ago and tracking shows delivered to your warehouse, "
            "yet I still have not received my refund of $249.00. Please check where my refund is."
        ),
    },
    {
        "customer_name": "Aisha Patel",
        "customer_email": "aisha.patel@example.com",
        "channel": "Social media",
        "status": "Open",
        "text": (
            "My package for order ORD-90231 shows delivered on tracking since yesterday afternoon, "
            "but nothing arrived at my front porch! No parcel, no photo, nothing. I paid extra for express shipping."
        ),
    },
    {
        "customer_name": "Liam O'Connor",
        "customer_email": "liam.oc@example.com",
        "channel": "Email",
        "status": "Open",
        "text": (
            "Please cancel my annual subscription effective immediately before renewal tomorrow. "
            "The cancel button in account settings is greyed out and I want written confirmation so I'm not billed again."
        ),
    },
    {
        "customer_name": "Elena Rostova",
        "customer_email": "elena.r@example.com",
        "channel": "Chat",
        "status": "Resolved",
        "text": (
            "Quick question: Does the UltraBook 14 dock support dual 4K external monitors on macOS, "
            "and is the 2-year extended warranty valid if purchased through an authorized reseller?"
        ),
    },
    {
        "customer_name": "Karan Mehta",
        "customer_email": "karan.mehta@example.com",
        "channel": "Email",
        "status": "In Progress",
        "text": (
            "The SmartWatch Pro I received arrived with a shattered screen and the outer shipping box was crushed and soaked. "
            "Order #554812. I'm really disappointed — it was meant to be a birthday gift this weekend."
        ),
    },
    {
        "customer_name": "Hannah Kim",
        "customer_email": "hannah.kim@example.com",
        "channel": "Chat",
        "status": "Open",
        "text": (
            "My account is locked after password reset and I stopped receiving two-factor authentication SMS codes on my phone. "
            "I cannot log in to access my client projects. Please help me recover access today."
        ),
    },
    {
        "customer_name": "Tomás Rivera",
        "customer_email": "tomas.r@example.com",
        "channel": "Phone",
        "status": "Resolved",
        "text": (
            "My WorkStation Laptop battery drains from 100 percent to zero in under two hours, and the bottom gets really hot "
            "and smells slightly warm near the charging port. I stopped plugging it in out of safety concern."
        ),
    },
    {
        "customer_name": "Rachel Green",
        "customer_email": "rachel.g@example.com",
        "channel": "Email",
        "status": "Open",
        "text": (
            "Good morning, we are evaluating plans for our 25-person design team. "
            "Can you share volume discount pricing and confirm whether the Enterprise tier includes Okta SSO and SOC 2 compliance?"
        ),
    },
    {
        "customer_name": "Noah Williams",
        "customer_email": "noah.w@example.com",
        "channel": "Chat",
        "status": "Open",
        "text": (
            "I tried checking out with promo code SAVE20 and it said applied, yet my card was billed the full amount of ₹3,999 "
            "for transaction TXN-88201. Please send a corrected receipt and refund the difference."
        ),
    },
]


def seed_routing_rules(db: Session) -> None:
    existing = {r.category for r in db.query(RoutingRule).all()}
    added = False
    for rule_data in DEFAULT_ROUTING_RULES:
        if rule_data["category"] not in existing:
            db.add(RoutingRule(**rule_data))
            added = True
    if added:
        db.commit()


def create_complaint_record(
    db: Session,
    analysis: dict,
    ticket_ref: str,
    status: str = "Open",
    created_at: datetime | None = None,
    actor: str = "Auto-Triage Engine",
) -> Complaint:
    ts = created_at or datetime.now(timezone.utc)
    record = Complaint(
        ticket_ref=ticket_ref,
        customer_name=analysis["customer_name"],
        customer_email=analysis["customer_email"],
        channel=analysis["channel"],
        conversation_text=analysis["conversation_text"],
        turn_count=analysis["turn_count"],
        summary=analysis["summary"],
        category=analysis["category"],
        category_confidence=analysis["category_confidence"],
        all_scores_json=json.dumps(analysis["all_scores"]),
        urgency=analysis["urgency"],
        urgency_score=analysis["urgency_score"],
        urgency_reasons_json=json.dumps(analysis["urgency_reasons"]),
        sentiment=analysis["sentiment"],
        sentiment_score=analysis["sentiment_score"],
        detected_issues_json=json.dumps(analysis["detected_issues"]),
        entities_json=json.dumps(analysis["entities"]),
        assigned_team=analysis["assigned_team"],
        priority_queue=analysis["priority_queue"],
        sla_first_response_mins=analysis["sla_first_response_mins"],
        sla_resolution_hours=analysis["sla_resolution_hours"],
        routing_reason=analysis["routing_reason"],
        needs_human_review=analysis["needs_human_review"],
        escalated=analysis["escalated"],
        suggested_reply=analysis["suggested_reply"],
        recommended_actions_json=json.dumps(analysis["recommended_actions"]),
        status=status,
        created_at=ts,
        updated_at=ts,
    )
    db.add(record)
    db.flush()

    db.add(
        AuditLog(
            complaint_id=record.id,
            actor=actor,
            action="ANALYZED_AND_ROUTED",
            detail=(
                f"Classified as {record.category} ({record.category_confidence:.0%}), "
                f"urgency {record.urgency} ({record.urgency_score}/100) → {record.assigned_team}."
            ),
            created_at=ts,
        )
    )
    return record


def seed_sample_complaints(db: Session) -> None:
    if db.query(Complaint).count() > 0:
        return

    rng = random.Random(42)
    now = datetime.now(timezone.utc)
    for idx, sample in enumerate(SAMPLE_CONVERSATIONS, start=1):
        analysis = analyze_conversation(
            conversation_text=sample["text"],
            customer_name=sample["customer_name"],
            customer_email=sample["customer_email"],
            channel=sample["channel"],
            db=db,
        )
        hours_ago = (len(SAMPLE_CONVERSATIONS) - idx) * 5 + rng.randint(1, 3)
        created_at = now - timedelta(hours=hours_ago)
        ticket_ref = f"CMP-{1000 + idx}"
        create_complaint_record(
            db=db,
            analysis=analysis,
            ticket_ref=ticket_ref,
            status=sample["status"],
            created_at=created_at,
            actor="Seed Importer",
        )
    db.commit()
