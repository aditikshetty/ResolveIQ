"""Specific issue detection across customer support conversations with evidence snippets."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class IssueRule:
    issue_code: str
    label: str
    category: str
    severity_boost: int  # 0 to 30 urgency boost
    pattern: re.Pattern[str]
    summary_hint: str


ISSUE_RULES: list[IssueRule] = [
    # Security & Fraud
    IssueRule(
        "ACCOUNT_COMPROMISED",
        "Account Compromised / Hijacked",
        "Security & Fraud",
        30,
        re.compile(r"\b(hacked|hijacked|someone (?:else )?logged in|took over my account|changed my (?:email|password)|bypassed my password)\b", re.I),
        "Possible unauthorized account takeover",
    ),
    IssueRule(
        "UNAUTHORIZED_CHARGE",
        "Unauthorized Transaction / Fraud",
        "Security & Fraud",
        28,
        re.compile(r"\b(unauthorized (?:charge|transaction|purchase|order|wire)|never made|didn'?t authorize|fraudulent (?:charge|transaction|purchase|account)|stolen card|compromised card|card details.{0,20}compromised)\b", re.I),
        "Unrecognized or fraudulent charge reported",
    ),
    IssueRule(
        "PHISHING_IMPERSONATION",
        "Phishing / Impersonation Attempt",
        "Security & Fraud",
        22,
        re.compile(r"\b(phishing|scammer|impersonat(?:ing|or)|sketchy (?:text|email|link)|asking for my (?:otp|password)|fake (?:email|invoice|site))\b", re.I),
        "Customer reported phishing or impersonation attempt",
    ),
    IssueRule(
        "SUSPICIOUS_ACCESS",
        "Suspicious Login / Activity",
        "Security & Fraud",
        24,
        re.compile(r"\b(unrecognized login|different country|suspicious (?:ip|activity|api key)|unauthorized (?:user|admin)|data breach|identity theft|stolen laptop|freeze my account|lock out all active sessions|flood of password reset|mfa approval notifications)\b", re.I),
        "Suspicious security activity detected on account",
    ),
    # Billing & Payments
    IssueRule(
        "DUPLICATE_CHARGE",
        "Duplicate Charge",
        "Billing & Payments",
        18,
        re.compile(r"\b(charged twice|billed.{0,15}twice|double charge|duplicate (?:payment|charge|invoice)|charged.{0,25}same time|two identical invoices)\b", re.I),
        "Customer charged multiple times for the same item or cycle",
    ),
    IssueRule(
        "PAYMENT_FAILED",
        "Payment Failed / Declined",
        "Billing & Payments",
        14,
        re.compile(r"\b(payment.{0,15}(?:fail|declin|reject)|card (?:declined|rejected|expired)|transaction did not go through|stuck as pending)\b", re.I),
        "Payment failed or declined during checkout/renewal",
    ),
    IssueRule(
        "INVOICE_DISCREPANCY",
        "Invoice / Tax Document Issue",
        "Billing & Payments",
        6,
        re.compile(r"\b(invoice|vat number|gst|tax invoice|receipt|billing statement|billing email|billing discrepancy|overdue|past due|autopay|late payment fee|promo code|discount code|overcharged|service fee|price hike)\b", re.I),
        "Billing statement, discount, or invoice discrepancy",
    ),
    # Refund & Return
    IssueRule(
        "REFUND_DELAYED",
        "Delayed / Missing Refund",
        "Refund & Return",
        15,
        re.compile(r"\b(still.{0,20}(?:no|not received|waiting for).{0,15}(?:refund|money)|refund.{0,20}(?:pending|delayed|not arrived|nothing arrived|bounced)|where is my refund|no money in my account)\b", re.I),
        "Approved or returned order refund is delayed",
    ),
    IssueRule(
        "PARTIAL_OR_WRONG_REFUND",
        "Partial / Incorrect Refund",
        "Refund & Return",
        12,
        re.compile(r"\b(partial refund|only (?:received )?half|store credit|store vouchers|restocking fee|price-match refund|holding my entire refund)\b", re.I),
        "Customer received wrong refund amount or method",
    ),
    IssueRule(
        "RETURN_REQUEST",
        "Return / Exchange Request",
        "Refund & Return",
        8,
        re.compile(r"\b(full refund|issue a refund|money back|reimbursed|return (?:request|label|window|parcel|shipping label|it)|exchange for|send it back|return an unopened|pickup)\b", re.I),
        "Customer requested a product return or refund",
    ),
    IssueRule(
        "DEFECTIVE_RETURN_ITEM",
        "Damaged / Defective Item Received",
        "Refund & Return",
        14,
        re.compile(r"\b(arrived (?:completely )?(?:broken|damaged|unusable)|stopped working after|replacement unit.{0,20}defective|wrong size and color)\b", re.I),
        "Item arrived defective or not as ordered",
    ),
    # Cancellation & Account
    IssueRule(
        "SUBSCRIPTION_CANCELLATION",
        "Subscription Cancellation",
        "Cancellation & Account",
        10,
        re.compile(r"\b(cancel.{0,20}(?:subscription|plan|membership|contract|free trial)|terminate my.{0,15}membership|pause my subscription|downgrade.{0,20}plan|switch.{0,25}(?:basic|starter|free tier)|greyed out)\b", re.I),
        "Customer wants to cancel, pause, or downgrade plan",
    ),
    IssueRule(
        "ACCOUNT_LOCKED",
        "Account Locked / Login Failure",
        "Cancellation & Account",
        16,
        re.compile(r"\b(account (?:is )?(?:locked|suspended|deactivated|blocked)|cannot (?:log ?in|sign ?in)|login (?:is )?blocked|invalid credentials|reset(?:ting)? my password|reset (?:link|email)|two-factor|verification sms|sso login|recover access)\b", re.I),
        "Customer cannot access or log into their account",
    ),
    IssueRule(
        "ACCOUNT_DELETION",
        "Account Closure / Data Deletion",
        "Cancellation & Account",
        12,
        re.compile(r"\b(delete my account|close.{0,15}account|wipe my profile|remove my saved credit card|merge two duplicate|transfer ownership)\b", re.I),
        "Customer requested account deletion or ownership change",
    ),
    # Technical Issue
    IssueRule(
        "DATA_LOSS",
        "Data Loss / Sync Failure",
        "Technical Issue",
        26,
        re.compile(r"\b(files? vanished|data loss|lost.{0,20}(?:unsaved work|files?|data)|corrupted (?:characters|data|files?)|sync (?:failed|duplicating))\b", re.I),
        "Customer experienced data loss or sync corruption",
    ),
    IssueRule(
        "PRODUCTION_OUTAGE",
        "Service / API Outage or 5xx Error",
        "Technical Issue",
        22,
        re.compile(r"\b(http 50\d|500 error|504 error|err_5\d\d|err_conn|breaking our production|webhooks? stopped|server throws|internal error|timeout error)\b", re.I),
        "Critical backend/API or server error impacting workflow",
    ),
    IssueRule(
        "APP_CRASH",
        "App Crash / Freeze",
        "Technical Issue",
        16,
        re.compile(r"\b(crash(?:es|ed|ing)|(?<!freeze\s)(?:app|screen|browser|system|laptop|device|software|installer|setup).{0,15}freezes?|freezes? (?:halfway|immediately|on launch|my browser)|bricked|stuck at \d+%|won'?t open|out-of-memory|not turning on|will not turn on)\b", re.I),
        "Application or device crashes, freezes, or fails to start",
    ),
    IssueRule(
        "CONNECTIVITY_ISSUE",
        "Network / Bluetooth Connectivity",
        "Technical Issue",
        12,
        re.compile(r"\b(wi-?fi|bluetooth|won'?t pair|keep(?:s)? disconnecting|offline status|network problem|connection drop)\b", re.I),
        "Connectivity or pairing failure reported",
    ),
    IssueRule(
        "HARDWARE_DEFECT",
        "Hardware / Battery / Display Defect",
        "Technical Issue",
        15,
        re.compile(r"\b(battery drains?|overheats?|smells? (?:slightly )?(?:warm|burnt)|flickering|horizontal lines|static lines|went completely black|touch stopped|camera lens|autofocus|double keystrokes|audio cuts out|microphone|muffled|power led blinks red)\b", re.I),
        "Physical hardware, battery, display, or audio defect",
    ),
    # Delivery & Shipping
    IssueRule(
        "MISSING_PACKAGE",
        "Package Marked Delivered / Missing",
        "Delivery & Shipping",
        18,
        re.compile(r"\b((?:shows?|claims?) delivered.{0,45}(?:nothing|not|missing|no parcel)|arrived completely empty|never showed up|different apartment door|wrong street address)\b", re.I),
        "Package marked delivered but missing or misdelivered",
    ),
    IssueRule(
        "DELAYED_DELIVERY",
        "Delayed / Stuck Shipment",
        "Delivery & Shipping",
        14,
        re.compile(r"\b(stuck in transit|stuck in.{0,20}warehouse|days? late|past the arrival date|pushed back|customs clearance|has not shipped|awaiting pickup|tracking.{0,20}not activated|still processing)\b", re.I),
        "Shipment delayed or tracking stalled in transit",
    ),
    IssueRule(
        "TRANSIT_DAMAGE",
        "Damaged in Transit",
        "Delivery & Shipping",
        15,
        re.compile(r"\b(box (?:arrived|was) (?:crushed|soaked|torn)|smashed|shattered (?:screen|glass|in transit)|visibly dented|left.{0,15}in the rain)\b", re.I),
        "Order damaged due to shipping/handling",
    ),
    IssueRule(
        "WRONG_OR_MISSING_ITEM",
        "Wrong / Missing Items in Shipment",
        "Delivery & Shipping",
        12,
        re.compile(r"\b(missing from the box|only contained \w+ of|instead of my.{0,25}received|unrelated household item|shipped me a.{0,25}instead)\b", re.I),
        "Shipment contained wrong or missing items",
    ),
    IssueRule(
        "ADDRESS_CHANGE",
        "Address Change / Redelivery",
        "Delivery & Shipping",
        8,
        re.compile(r"\b(change the shipping address|reroute my package|reschedule delivery|arrange redelivery|delivery attempted|returned.{0,15}to sender)\b", re.I),
        "Delivery address update or redelivery needed",
    ),
    # Product Inquiry
    IssueRule(
        "COMPATIBILITY_SPECS",
        "Compatibility & Specifications",
        "Product Inquiry",
        0,
        re.compile(r"\b(compatible|work natively|charge a.{0,20}macbook|dual 4k|dimensions and weight|frequency bands|220v|universal power|hipaa|soc 2|sso with okta|upgrade the ram|water resistant|wattage)\b", re.I),
        "Pre-sales question on specs or compatibility",
    ),
    IssueRule(
        "WARRANTY_PRICING",
        "Warranty, Stock & Pricing Inquiry",
        "Product Inquiry",
        0,
        re.compile(r"\b(warranty|back in stock|restock|volume discount|educational discount|non-profit pricing|spare replacement|difference between|recommend|which plan would you suggest|setup guide|manual|wall-mount)\b", re.I),
        "Inquiry about warranty, availability, or pricing",
    ),
]


def _extract_snippet(text: str, match: re.Match[str], window: int = 38) -> str:
    start = max(0, match.start() - window)
    end = min(len(text), match.end() + window)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "…" + snippet
    if end < len(text):
        snippet = snippet + "…"
    return re.sub(r"\s+", " ", snippet)


def detect_issues(text: str) -> list[dict]:
    """Return list of detected concrete issues sorted by severity boost descending."""
    if not text:
        return []

    hits: list[dict] = []
    seen_codes: set[str] = set()

    for rule in ISSUE_RULES:
        match = rule.pattern.search(text)
        if match and rule.issue_code not in seen_codes:
            seen_codes.add(rule.issue_code)
            hits.append({
                "code": rule.issue_code,
                "label": rule.label,
                "category_hint": rule.category,
                "severity_boost": rule.severity_boost,
                "evidence": _extract_snippet(text, match),
                "summary_hint": rule.summary_hint,
            })

    hits.sort(key=lambda h: h["severity_boost"], reverse=True)
    return hits[:4]
