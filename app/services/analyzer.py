"""End-to-end complaint analysis orchestrator combining ML + NLP signals + routing."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import joblib
from sqlalchemy.orm import Session

from app.services.conversation_parser import parse_conversation
from app.services.entity_extractor import extract_entities
from app.services.issue_detector import detect_issues
from app.services.router import route_complaint
from app.services.urgency_engine import evaluate_urgency

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
MODEL_V2_PATH = ROOT_DIR / "ml" / "artifacts" / "category_model_v2.joblib"
MODEL_V1_PATH = ROOT_DIR / "ml" / "artifacts" / "category_model.joblib"
METRICS_PATH = ROOT_DIR / "ml" / "artifacts" / "model_metrics.json"

_model_cache: Any = None
_model_version: str = "unloaded"
_metrics_cache: dict[str, Any] = {}


def load_model() -> tuple[Any, str]:
    global _model_cache, _model_version, _metrics_cache
    if _model_cache is not None:
        return _model_cache, _model_version

    if MODEL_V2_PATH.exists():
        _model_cache = joblib.load(MODEL_V2_PATH)
        _model_version = "v2.0-tfidf-word-char-logreg"
    elif MODEL_V1_PATH.exists():
        _model_cache = joblib.load(MODEL_V1_PATH)
        _model_version = "v1.0-legacy-baseline"
    else:
        raise FileNotFoundError(
            f"No trained category model found at {MODEL_V2_PATH}. Run `python ml/build_dataset_and_train.py` first."
        )

    if METRICS_PATH.exists():
        _metrics_cache = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    return _model_cache, _model_version


def get_model_info() -> dict[str, Any]:
    model, version = load_model()
    return {
        "model_version": version,
        "loaded": model is not None,
        "classes": list(model.classes_),
        "metrics": _metrics_cache,
    }


def _fuse_category_scores(
    ml_scores: dict[str, float],
    detected_issues: list[dict],
) -> tuple[str, float, dict[str, float]]:
    """
    Blend calibrated ML class probabilities with high-precision issue signature signals.
    Ensures borderline phrasing (low ML confidence) snaps accurately to the true complaint
    domain when explicit issue evidence is present.
    """
    fused = dict(ml_scores)
    issue_weight_total: dict[str, float] = {}
    for issue in detected_issues:
        cat = issue["category_hint"]
        if cat in fused:
            issue_weight_total[cat] = issue_weight_total.get(cat, 0.0) + (
                0.28 if issue["severity_boost"] >= 14 else 0.22
            )

    if issue_weight_total:
        for cat, boost in issue_weight_total.items():
            fused[cat] = fused.get(cat, 0.0) + min(boost, 0.48)

        total = sum(fused.values()) or 1.0
        fused = {k: round(v / total, 4) for k, v in fused.items()}
    else:
        fused = {k: round(v, 4) for k, v in fused.items()}

    sorted_items = sorted(fused.items(), key=lambda kv: kv[1], reverse=True)
    best_cat, best_conf = sorted_items[0]
    return best_cat, best_conf, dict(sorted_items)


def _generate_summary(
    customer_text: str,
    category: str,
    urgency: str,
    detected_issues: list[dict],
    entities: dict[str, list[str]],
    is_repeat_contact: bool,
) -> str:
    clean_first = re.split(r"(?<=[.!?])\s+", customer_text.strip())[0]
    if len(clean_first) > 150:
        clean_first = clean_first[:147].rstrip() + "…"

    parts = [f"{urgency}-urgency {category} case."]
    if detected_issues:
        parts.append(detected_issues[0]["summary_hint"] + ".")
    else:
        parts.append(f'Customer states: "{clean_first}"')

    refs = []
    if entities.get("order_ids"):
        refs.append(f"Order {entities['order_ids'][0]}")
    if entities.get("invoice_ids"):
        refs.append(f"Ref {entities['invoice_ids'][0]}")
    if entities.get("amounts"):
        refs.append(entities["amounts"][0])
    if refs:
        parts.append("Key refs: " + ", ".join(refs) + ".")
    if is_repeat_contact:
        parts.append("Repeat follow-up detected.")

    return " ".join(parts)


def analyze_conversation(
    conversation_text: str,
    customer_name: str = "Anonymous Customer",
    customer_email: str | None = None,
    channel: str = "Chat",
    db: Session | None = None,
) -> dict[str, Any]:
    model, version = load_model()

    parsed = parse_conversation(conversation_text)
    analysis_text = parsed.customer_text or parsed.raw_text

    # Entity extraction runs on full transcript so IDs shared in any turn are captured
    entities = extract_entities(parsed.raw_text)
    detected_issues = detect_issues(analysis_text)

    # ML prediction on customer utterances (prevents boilerplate agent words from biasing class)
    probs = model.predict_proba([analysis_text])[0]
    ml_scores = {cls: float(p) for cls, p in zip(model.classes_, probs)}

    category, confidence, all_scores = _fuse_category_scores(ml_scores, detected_issues)

    urgency_result = evaluate_urgency(
        text=analysis_text,
        category=category,
        detected_issues=detected_issues,
        is_repeat_contact=parsed.is_repeat_contact,
        entities=entities,
    )

    routing = route_complaint(
        db=db,
        category=category,
        urgency=urgency_result["urgency"],
        confidence=confidence,
        customer_name=customer_name,
        entities=entities,
        is_repeat_contact=parsed.is_repeat_contact,
    )

    summary = _generate_summary(
        customer_text=analysis_text,
        category=category,
        urgency=urgency_result["urgency"],
        detected_issues=detected_issues,
        entities=entities,
        is_repeat_contact=parsed.is_repeat_contact,
    )

    return {
        "customer_name": (customer_name or "Anonymous Customer").strip(),
        "customer_email": customer_email or (entities["emails"][0] if entities.get("emails") else None),
        "channel": channel or "Chat",
        "conversation_text": parsed.raw_text,
        "turns": [
            {"role": t.role, "speaker_label": t.speaker_label, "text": t.text}
            for t in parsed.turns
        ],
        "turn_count": parsed.turn_count,
        "is_multi_turn": parsed.is_multi_turn,
        "is_repeat_contact": parsed.is_repeat_contact,
        "summary": summary,
        "category": category,
        "category_confidence": round(confidence, 4),
        "all_scores": all_scores,
        "urgency": urgency_result["urgency"],
        "urgency_score": urgency_result["urgency_score"],
        "urgency_reasons": urgency_result["urgency_reasons"],
        "sentiment": urgency_result["sentiment"],
        "sentiment_score": urgency_result["sentiment_score"],
        "detected_issues": detected_issues,
        "entities": entities,
        "assigned_team": routing["assigned_team"],
        "priority_queue": routing["priority_queue"],
        "sla_first_response_mins": routing["sla_first_response_mins"],
        "sla_resolution_hours": routing["sla_resolution_hours"],
        "escalated": routing["escalated"],
        "needs_human_review": routing["needs_human_review"],
        "routing_reason": routing["routing_reason"],
        "recommended_actions": routing["recommended_actions"],
        "suggested_reply": routing["suggested_reply"],
        "model_version": version,
    }
