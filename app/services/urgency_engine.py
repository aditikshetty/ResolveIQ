"""Explainable urgency scoring and sentiment analysis engine."""

from __future__ import annotations

import re

URGENCY_SIGNALS: list[tuple[re.Pattern[str], int, str]] = [
    (
        re.compile(r"\b(hacked|hijacked|data breach|identity theft|unauthorized wire|compromised card|stolen laptop|fraudulent)\b", re.I),
        38,
        "Critical security or fraud indicator detected",
    ),
    (
        re.compile(r"\b(overheats?|gets? (?:really |very )?hot|smells? (?:slightly )?(?:warm|burnt)|safety concern|smoke|spark|electric shock|fire)\b", re.I),
        34,
        "Potential hardware safety hazard mentioned",
    ),
    (
        re.compile(r"\b(production (?:down|outage|workflow)|breaking our production|all (?:my )?(?:saved )?(?:files?|data) vanished|data loss|cannot work|blocking (?:my|our) work|business.{0,15}stopped)\b", re.I),
        28,
        "Severe business or data-loss impact",
    ),
    (
        re.compile(r"\b(urgent(?:ly)?|emergency|immediately|right away|asap|right now|critical|time[- ]sensitive)\b", re.I),
        20,
        "Explicit urgency or immediacy requested",
    ),
    (
        re.compile(r"\b(charged twice|billed.{0,15}twice|double charge|unauthorized charge|money.{0,15}deducted|overcharged)\b", re.I),
        18,
        "Direct financial billing impact",
    ),
    (
        re.compile(r"\b(legal action|lawyer|chargeback|consumer (?:court|forum)|bbb|report(?:ing)? to (?:my bank|police|regulator)|dispute with my bank)\b", re.I),
        22,
        "Escalation threat (chargeback / legal / regulator)",
    ),
    (
        re.compile(r"\b(supervisor|manager|escalat(?:e|ed|ing)|unacceptable|worst service|furious|outraged)\b", re.I),
        14,
        "Customer explicitly requesting escalation",
    ),
    (
        re.compile(r"\b(deadline|closing tomorrow|renews? (?:today|tomorrow|on friday)|flight|wedding|birthday|days? late|weeks? (?:ago|past|late)|over (?:two|three|2|3) weeks)\b", re.I),
        12,
        "Time-sensitive deadline or extended delay",
    ),
    (
        re.compile(r"\b(locked out|suspended|cannot (?:log ?in|sign ?in|access)|bricked|not turning on)\b", re.I),
        16,
        "Complete loss of account or product access",
    ),
]

NEGATIVE_WORDS = re.compile(
    r"\b(frustrat\w*|angry|terrible|horrible|awful|broken|defective|smashed|crushed|shattered|"
    r"worst|useless|disappoint\w*|unacceptable|furious|scam\w*|stolen|hacked|failed|failing|"
    r"declined|rejected|missing|vanished|lost|overheat\w*|unusable|ridiculous|pathetic|stuck|"
    r"overdue|damaged|never arrived|nothing arrived|still waiting|no response|crash\w*|freeze\w*)\b",
    re.I,
)

POSITIVE_WORDS = re.compile(
    r"\b(thank(?:s| you)|appreciate|great|happy|helpful|wonderful|love|awesome|please help|"
    r"looking forward|good morning|quick question|excited)\b",
    re.I,
)


def analyze_sentiment(text: str) -> tuple[str, float]:
    neg_count = len(NEGATIVE_WORDS.findall(text))
    pos_count = len(POSITIVE_WORDS.findall(text))
    exclamations = text.count("!")

    raw = (pos_count * 0.25) - (neg_count * 0.30) - (min(exclamations, 4) * 0.08)
    score = max(-1.0, min(1.0, round(raw, 2)))

    if score <= -0.55:
        label = "Angry"
    elif score <= -0.18:
        label = "Negative"
    elif score >= 0.25:
        label = "Positive"
    else:
        label = "Neutral"
    return label, score


def evaluate_urgency(
    text: str,
    category: str,
    detected_issues: list[dict],
    is_repeat_contact: bool,
    entities: dict[str, list[str]],
) -> dict:
    # Base score by category
    category_base = {
        "Security & Fraud": 56,
        "Technical Issue": 34,
        "Billing & Payments": 32,
        "Delivery & Shipping": 28,
        "Refund & Return": 26,
        "Cancellation & Account": 24,
        "Product Inquiry": 10,
    }.get(category, 25)

    score = category_base
    reasons: list[str] = [f"Base priority for {category} ({category_base} pts)"]

    for pattern, boost, reason in URGENCY_SIGNALS:
        if pattern.search(text):
            score += boost
            reasons.append(f"{reason} (+{boost} pts)")

    # Include top detected issue severity boost (capped to avoid double-counting)
    if detected_issues:
        top_boost = min(20, max(h["severity_boost"] for h in detected_issues) // 2)
        if top_boost > 0:
            score += top_boost
            reasons.append(f"Issue severity factor: {detected_issues[0]['label']} (+{top_boost} pts)")

    if is_repeat_contact:
        score += 12
        reasons.append("Repeat contact / unresolved follow-up (+12 pts)")

    sentiment, sentiment_score = analyze_sentiment(text)
    if sentiment == "Angry":
        score += 12
        reasons.append("High customer frustration / angry tone (+12 pts)")
    elif sentiment == "Negative":
        score += 5
        reasons.append("Negative customer sentiment (+5 pts)")

    # Uppercase shouting check (ignore short acronyms)
    words = [w for w in re.findall(r"\b[A-Z]{4,}\b", text) if w not in {"HTTP", "SMTP", "WIFI", "HTML", "JSON", "VISA", "AMEX", "GDPR", "HIPAA", "OKTA", "BIOS", "HDMI", "NVME", "USDT"}]
    if len(words) >= 2:
        score += 6
        reasons.append("Emphasis via uppercase text (+6 pts)")

    if text.count("!") >= 2:
        score += 4
        reasons.append("Multiple exclamation marks (+4 pts)")

    # High-value monetary amount mention
    if entities.get("amounts"):
        nums = []
        for amt in entities["amounts"]:
            cleaned = re.sub(r"[^\d.]", "", amt)
            try:
                nums.append(float(cleaned))
            except ValueError:
                pass
        if any(n >= 250 for n in nums):
            score += 8
            reasons.append("High-value monetary amount referenced (+8 pts)")

    # Keep routine product inquiries capped unless genuine urgency appears
    if category == "Product Inquiry" and score > 45 and not any(
        "urgency" in r.lower() or "security" in r.lower() for r in reasons
    ):
        score = min(score, 44)

    score = max(5, min(100, int(score)))

    if score >= 78:
        urgency = "Critical"
    elif score >= 56:
        urgency = "High"
    elif score >= 32:
        urgency = "Medium"
    else:
        urgency = "Low"

    return {
        "urgency": urgency,
        "urgency_score": score,
        "urgency_reasons": reasons[:6],
        "sentiment": sentiment,
        "sentiment_score": sentiment_score,
    }
