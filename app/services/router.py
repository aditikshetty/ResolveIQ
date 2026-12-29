"""Team routing rules, SLA assignment, escalation logic, and drafted responses."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import RoutingRule

DEFAULT_ROUTING_RULES: list[dict] = [
    {
        "category": "Security & Fraud",
        "team_name": "Security & Trust Operations",
        "escalation_team": "Incident Response Desk",
        "description": "Account takeovers, unauthorized charges, phishing, compromised credentials, and fraud.",
        "sla_critical_mins": 10,
        "sla_high_mins": 30,
        "sla_medium_mins": 120,
        "sla_low_mins": 240,
        "sla_critical_res_hours": 2,
        "sla_high_res_hours": 6,
        "sla_medium_res_hours": 12,
        "sla_low_res_hours": 24,
        "auto_escalate_on_critical": True,
    },
    {
        "category": "Billing & Payments",
        "team_name": "Billing & Payments Team",
        "escalation_team": "Senior Billing Escalations",
        "description": "Duplicate charges, failed payments, tax invoices, promo codes, and autopay issues.",
        "sla_critical_mins": 15,
        "sla_high_mins": 60,
        "sla_medium_mins": 240,
        "sla_low_mins": 720,
        "sla_critical_res_hours": 4,
        "sla_high_res_hours": 12,
        "sla_medium_res_hours": 24,
        "sla_low_res_hours": 48,
        "auto_escalate_on_critical": True,
    },
    {
        "category": "Refund & Return",
        "team_name": "Refunds & Returns Team",
        "escalation_team": "Resolution Lead Desk",
        "description": "Return labels, delayed refunds, partial credits, damaged item returns, and exchanges.",
        "sla_critical_mins": 30,
        "sla_high_mins": 90,
        "sla_medium_mins": 240,
        "sla_low_mins": 720,
        "sla_critical_res_hours": 6,
        "sla_high_res_hours": 24,
        "sla_medium_res_hours": 48,
        "sla_low_res_hours": 72,
        "auto_escalate_on_critical": True,
    },
    {
        "category": "Cancellation & Account",
        "team_name": "Account & Retention Team",
        "escalation_team": "Account Recovery Specialists",
        "description": "Plan cancellations, account deletion, locked accounts, MFA resets, and downgrades.",
        "sla_critical_mins": 20,
        "sla_high_mins": 60,
        "sla_medium_mins": 240,
        "sla_low_mins": 720,
        "sla_critical_res_hours": 4,
        "sla_high_res_hours": 12,
        "sla_medium_res_hours": 24,
        "sla_low_res_hours": 48,
        "auto_escalate_on_critical": True,
    },
    {
        "category": "Technical Issue",
        "team_name": "Technical Support Tier 2",
        "escalation_team": "Engineering Escalation",
        "description": "App crashes, hardware defects, outages, API errors, connectivity, and data loss.",
        "sla_critical_mins": 15,
        "sla_high_mins": 45,
        "sla_medium_mins": 180,
        "sla_low_mins": 720,
        "sla_critical_res_hours": 4,
        "sla_high_res_hours": 12,
        "sla_medium_res_hours": 24,
        "sla_low_res_hours": 72,
        "auto_escalate_on_critical": True,
    },
    {
        "category": "Delivery & Shipping",
        "team_name": "Logistics & Fulfillment Team",
        "escalation_team": "Carrier Claims Desk",
        "description": "Missing packages, stalled tracking, transit damage, wrong items, and address updates.",
        "sla_critical_mins": 30,
        "sla_high_mins": 90,
        "sla_medium_mins": 240,
        "sla_low_mins": 720,
        "sla_critical_res_hours": 6,
        "sla_high_res_hours": 24,
        "sla_medium_res_hours": 48,
        "sla_low_res_hours": 72,
        "auto_escalate_on_critical": True,
    },
    {
        "category": "Product Inquiry",
        "team_name": "Product Specialists",
        "escalation_team": "Solutions Engineering",
        "description": "Pre-sales questions, compatibility, specs, warranty coverage, and recommendations.",
        "sla_critical_mins": 60,
        "sla_high_mins": 180,
        "sla_medium_mins": 480,
        "sla_low_mins": 1440,
        "sla_critical_res_hours": 12,
        "sla_high_res_hours": 24,
        "sla_medium_res_hours": 48,
        "sla_low_res_hours": 72,
        "auto_escalate_on_critical": False,
    },
]

PRIORITY_QUEUE_MAP = {
    "Critical": "P1 - Critical",
    "High": "P2 - High",
    "Medium": "P3 - Medium",
    "Low": "P4 - Low",
}

RECOMMENDED_ACTIONS: dict[str, list[str]] = {
    "Security & Fraud": [
        "Temporarily lock account sessions and revoke active API tokens.",
        "Verify customer identity via secondary out-of-band check.",
        "Review recent login IPs, device logs, and payment authorizations.",
        "File internal fraud/security incident record and notify Trust Ops lead.",
    ],
    "Billing & Payments": [
        "Inspect payment gateway logs and invoice ledger for duplicate/failed entries.",
        "Verify card billing status, promo code eligibility, and renewal dates.",
        "Issue credit adjustment or corrected tax invoice as applicable.",
        "Confirm updated receipt with customer and prevent repeat billing.",
    ],
    "Refund & Return": [
        "Confirm order delivery date, return eligibility, and warehouse receipt status.",
        "Issue prepaid return label or expedite pending refund payout.",
        "Verify refund routes back to original payment method (unless store credit requested).",
        "Share refund reference number and bank posting timeline (3–5 business days).",
    ],
    "Cancellation & Account": [
        "Verify account ownership and check active subscriptions or pending renewals.",
        "Execute requested cancellation, downgrade, pause, or access recovery cleanly.",
        "Send written confirmation email showing effective date and billing cutoff.",
        "Offer relevant retention option only if appropriate and non-intrusive.",
    ],
    "Technical Issue": [
        "Capture device OS, app version, error codes, and exact reproduction steps.",
        "Check live status page / backend logs for correlated outages or regressions.",
        "Provide immediate workaround or escalate diagnostic bundle to Engineering.",
        "Schedule proactive follow-up once fix or hardware replacement ships.",
    ],
    "Delivery & Shipping": [
        "Check carrier scan history, proof-of-delivery photo, and hub exceptions.",
        "Open carrier trace/claim if parcel is missing, stalled >48h, or damaged.",
        "Offer expedited replacement shipment or refund per customer preference.",
        "Confirm correct shipping address before dispatching replacement.",
    ],
    "Product Inquiry": [
        "Answer exact specification, compatibility, or warranty question accurately.",
        "Attach relevant datasheet, setup guide, or comparison summary.",
        "Flag enterprise/volume pricing opportunities to Sales if >10 seats/units.",
        "Invite follow-up questions to assist purchase decision.",
    ],
}

REPLY_TEMPLATES: dict[str, str] = {
    "Security & Fraud": (
        "Hi {name}, thank you for alerting us immediately. We take account security very seriously "
        "and have escalated your case to our {team} team with {priority} priority. "
        "As an immediate precaution, we recommend changing passwords on any linked email account "
        "while our specialist reviews your recent activity{ref_note}. Expect an update within {sla}."
    ),
    "Billing & Payments": (
        "Hi {name}, I'm sorry for the billing trouble you experienced. I've routed your conversation "
        "to our {team} team ({priority}) to review your statement{ref_note}. "
        "We'll confirm the exact charge details and resolve any discrepancy promptly — "
        "you'll hear back from us within {sla}."
    ),
    "Refund & Return": (
        "Hi {name}, thank you for reaching out and I apologize for the inconvenience with your order. "
        "Our {team} team ({priority}) is reviewing {ref_note} so we can complete your return or "
        "confirm your refund status right away. We'll follow up with confirmation within {sla}."
    ),
    "Cancellation & Account": (
        "Hi {name}, thanks for contacting us. I've forwarded your account request to our {team} team "
        "({priority}) to handle {ref_note} quickly and ensure you receive written confirmation. "
        "You can expect a response within {sla}."
    ),
    "Technical Issue": (
        "Hi {name}, I'm sorry you're running into this technical issue. I've routed all details "
        "and error indicators directly to our {team} team ({priority}) to investigate {ref_note}. "
        "A technical specialist will reach out with troubleshooting steps or a fix within {sla}."
    ),
    "Delivery & Shipping": (
        "Hi {name}, I'm really sorry for the delay or issue with your delivery. I've assigned this "
        "to our {team} team ({priority}) to trace your shipment{ref_note} with the carrier and "
        "arrange the fastest resolution. Expect our next update within {sla}."
    ),
    "Product Inquiry": (
        "Hi {name}, thanks for your interest! I've shared your question with our {team} team "
        "so you get accurate product details and recommendations. You'll receive a full answer within {sla}."
    ),
}


def _format_sla(mins: int) -> str:
    if mins < 60:
        return f"{mins} minutes"
    hours = mins / 60
    if hours.is_integer():
        h = int(hours)
        return f"{h} hour" if h == 1 else f"{h} hours"
    return f"{hours:.1f} hours"


def route_complaint(
    db: Session | None,
    category: str,
    urgency: str,
    confidence: float,
    customer_name: str = "there",
    entities: dict[str, list[str]] | None = None,
    is_repeat_contact: bool = False,
) -> dict:
    entities = entities or {}
    rule_obj: RoutingRule | None = None
    if db is not None:
        rule_obj = db.query(RoutingRule).filter(RoutingRule.category == category, RoutingRule.active.is_(True)).first()

    if rule_obj is not None:
        team_name = rule_obj.team_name
        escalation_team = rule_obj.escalation_team
        auto_escalate = rule_obj.auto_escalate_on_critical
        sla_mins = {
            "Critical": rule_obj.sla_critical_mins,
            "High": rule_obj.sla_high_mins,
            "Medium": rule_obj.sla_medium_mins,
            "Low": rule_obj.sla_low_mins,
        }[urgency]
        res_hours = {
            "Critical": rule_obj.sla_critical_res_hours,
            "High": rule_obj.sla_high_res_hours,
            "Medium": rule_obj.sla_medium_res_hours,
            "Low": rule_obj.sla_low_res_hours,
        }[urgency]
    else:
        fallback = next((r for r in DEFAULT_ROUTING_RULES if r["category"] == category), DEFAULT_ROUTING_RULES[4])
        team_name = fallback["team_name"]
        escalation_team = fallback["escalation_team"]
        auto_escalate = fallback["auto_escalate_on_critical"]
        sla_mins = fallback[f"sla_{urgency.lower()}_mins"]
        res_hours = fallback[f"sla_{urgency.lower()}_res_hours"]

    escalated = False
    reasons: list[str] = [f"Matched category '{category}' to {team_name}"]

    if urgency == "Critical" and auto_escalate:
        team_name = escalation_team
        escalated = True
        reasons.append(f"Auto-escalated to {escalation_team} due to Critical urgency")
    elif is_repeat_contact and urgency in {"High", "Critical"}:
        team_name = escalation_team
        escalated = True
        reasons.append(f"Escalated to {escalation_team} due to repeat contact on high-priority issue")

    needs_human_review = confidence < 0.45 or (urgency == "Critical" and confidence < 0.60)
    if needs_human_review:
        reasons.append(f"Flagged for human verification (category confidence {confidence:.0%})")

    priority_queue = PRIORITY_QUEUE_MAP.get(urgency, "P3 - Medium")
    actions = list(RECOMMENDED_ACTIONS.get(category, RECOMMENDED_ACTIONS["Technical Issue"]))
    if needs_human_review:
        actions.insert(0, "Verify auto-detected category before finalizing ticket ownership.")
    if is_repeat_contact:
        actions.append("Check previous ticket history to avoid asking customer to repeat details.")

    # Personalize draft reply
    first_name = (customer_name or "there").strip().split()[0]
    if first_name.lower() in {"anonymous", "customer"}:
        first_name = "there"

    ref_parts = []
    if entities.get("order_ids"):
        ref_parts.append(f"order {entities['order_ids'][0]}")
    if entities.get("invoice_ids"):
        ref_parts.append(f"reference {entities['invoice_ids'][0]}")
    if entities.get("amounts"):
        ref_parts.append(f"amount {entities['amounts'][0]}")
    ref_note = f" ({', '.join(ref_parts)})" if ref_parts else ""

    template = REPLY_TEMPLATES.get(category, REPLY_TEMPLATES["Technical Issue"])
    suggested_reply = template.format(
        name=first_name,
        team=team_name,
        priority=priority_queue,
        ref_note=ref_note,
        sla=_format_sla(sla_mins),
    )

    return {
        "assigned_team": team_name,
        "priority_queue": priority_queue,
        "sla_first_response_mins": sla_mins,
        "sla_resolution_hours": res_hours,
        "escalated": escalated,
        "needs_human_review": needs_human_review,
        "routing_reason": "; ".join(reasons),
        "recommended_actions": actions,
        "suggested_reply": suggested_reply,
    }
