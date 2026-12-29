"""Complaint analysis, triage queue CRUD, batch processing, and CSV export routes."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, Complaint
from app.schemas import AnalyzeRequest, BatchAnalyzeRequest, ComplaintUpdateRequest
from app.services.analyzer import analyze_conversation
from app.services.seed import create_complaint_record

router = APIRouter(prefix="/api", tags=["complaints"])

VALID_STATUSES = {"Open", "In Progress", "Escalated", "Resolved", "Closed"}
VALID_URGENCIES = {"Critical", "High", "Medium", "Low"}


def _next_ticket_ref(db: Session) -> str:
    max_id = db.query(func.max(Complaint.id)).scalar() or 0
    return f"CMP-{1001 + max_id}"


def serialize_complaint(c: Complaint, include_logs: bool = False) -> dict:
    payload = {
        "ticket_ref": c.ticket_ref,
        "customer_name": c.customer_name,
        "customer_email": c.customer_email,
        "channel": c.channel,
        "conversation_text": c.conversation_text,
        "turn_count": c.turn_count,
        "summary": c.summary,
        "category": c.category,
        "category_confidence": c.category_confidence,
        "all_scores": json.loads(c.all_scores_json or "{}"),
        "urgency": c.urgency,
        "urgency_score": c.urgency_score,
        "urgency_reasons": json.loads(c.urgency_reasons_json or "[]"),
        "sentiment": c.sentiment,
        "sentiment_score": c.sentiment_score,
        "detected_issues": json.loads(c.detected_issues_json or "[]"),
        "entities": json.loads(c.entities_json or "{}"),
        "assigned_team": c.assigned_team,
        "priority_queue": c.priority_queue,
        "sla_first_response_mins": c.sla_first_response_mins,
        "sla_resolution_hours": c.sla_resolution_hours,
        "routing_reason": c.routing_reason,
        "needs_human_review": c.needs_human_review,
        "escalated": c.escalated,
        "suggested_reply": c.suggested_reply,
        "recommended_actions": json.loads(c.recommended_actions_json or "[]"),
        "status": c.status,
        "resolution_notes": c.resolution_notes or "",
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }
    if include_logs:
        payload["audit_logs"] = [
            {
                "id": log.id,
                "actor": log.actor,
                "action": log.action,
                "detail": log.detail,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in c.audit_logs
        ]
    return payload


@router.post("/analyze")
def analyze_single_complaint(req: AnalyzeRequest, db: Session = Depends(get_db)) -> dict:
    analysis = analyze_conversation(
        conversation_text=req.conversation_text,
        customer_name=req.customer_name,
        customer_email=req.customer_email,
        channel=req.channel,
        db=db,
    )

    if req.save:
        ticket_ref = _next_ticket_ref(db)
        initial_status = "Escalated" if analysis["escalated"] else "Open"
        record = create_complaint_record(
            db=db,
            analysis=analysis,
            ticket_ref=ticket_ref,
            status=initial_status,
        )
        db.commit()
        db.refresh(record)
        analysis["ticket_ref"] = record.ticket_ref
        analysis["status"] = record.status
        analysis["saved"] = True
        analysis["created_at"] = record.created_at.isoformat() if record.created_at else None
    else:
        analysis["ticket_ref"] = None
        analysis["status"] = "Preview"
        analysis["saved"] = False
        analysis["created_at"] = datetime.now(timezone.utc).isoformat()

    return analysis


@router.post("/analyze/batch")
def analyze_batch_complaints(req: BatchAnalyzeRequest, db: Session = Depends(get_db)) -> dict:
    results = []
    for item in req.items:
        analysis = analyze_conversation(
            conversation_text=item.conversation_text,
            customer_name=item.customer_name,
            customer_email=item.customer_email,
            channel=item.channel,
            db=db,
        )
        if req.save:
            ticket_ref = _next_ticket_ref(db)
            initial_status = "Escalated" if analysis["escalated"] else "Open"
            record = create_complaint_record(
                db=db,
                analysis=analysis,
                ticket_ref=ticket_ref,
                status=initial_status,
                actor="Batch Triage Engine",
            )
            db.flush()
            analysis["ticket_ref"] = record.ticket_ref
            analysis["status"] = record.status
            analysis["saved"] = True
        else:
            analysis["ticket_ref"] = None
            analysis["status"] = "Preview"
            analysis["saved"] = False
        results.append(analysis)

    if req.save:
        db.commit()

    return {"count": len(results), "saved": req.save, "results": results}


def _apply_filters(
    query,
    category: str | None,
    urgency: str | None,
    team: str | None,
    status: str | None,
    needs_review: bool | None,
    q: str | None,
):
    if category:
        query = query.filter(Complaint.category == category)
    if urgency:
        query = query.filter(Complaint.urgency == urgency)
    if team:
        query = query.filter(Complaint.assigned_team == team)
    if status:
        query = query.filter(Complaint.status == status)
    if needs_review is not None:
        query = query.filter(Complaint.needs_human_review.is_(needs_review))
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Complaint.ticket_ref.ilike(like),
                Complaint.customer_name.ilike(like),
                Complaint.customer_email.ilike(like),
                Complaint.conversation_text.ilike(like),
                Complaint.summary.ilike(like),
                Complaint.assigned_team.ilike(like),
            )
        )
    return query


@router.get("/complaints")
def list_complaints(
    category: str | None = Query(default=None),
    urgency: str | None = Query(default=None),
    team: str | None = Query(default=None),
    status: str | None = Query(default=None),
    needs_review: bool | None = Query(default=None),
    q: str | None = Query(default=None),
    sort: str = Query(default="newest", pattern="^(newest|urgency|oldest)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    query = _apply_filters(db.query(Complaint), category, urgency, team, status, needs_review, q)
    total = query.count()

    if sort == "urgency":
        query = query.order_by(Complaint.urgency_score.desc(), Complaint.created_at.desc())
    elif sort == "oldest":
        query = query.order_by(Complaint.created_at.asc())
    else:
        query = query.order_by(Complaint.created_at.desc())

    rows = query.offset(offset).limit(limit).all()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [serialize_complaint(r) for r in rows],
    }


@router.get("/complaints/export/csv")
def export_complaints_csv(
    category: str | None = Query(default=None),
    urgency: str | None = Query(default=None),
    team: str | None = Query(default=None),
    status: str | None = Query(default=None),
    needs_review: bool | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    query = _apply_filters(db.query(Complaint), category, urgency, team, status, needs_review, q)
    rows = query.order_by(Complaint.created_at.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Ticket Ref",
        "Customer Name",
        "Customer Email",
        "Channel",
        "Category",
        "Confidence",
        "Urgency",
        "Urgency Score",
        "Sentiment",
        "Detected Issues",
        "Assigned Team",
        "Priority Queue",
        "SLA First Response (mins)",
        "Status",
        "Needs Review",
        "Summary",
        "Created At",
    ])
    for r in rows:
        issues = [i.get("label", "") for i in json.loads(r.detected_issues_json or "[]")]
        writer.writerow([
            r.ticket_ref,
            r.customer_name,
            r.customer_email or "",
            r.channel,
            r.category,
            f"{r.category_confidence:.2%}",
            r.urgency,
            r.urgency_score,
            r.sentiment,
            "; ".join(issues),
            r.assigned_team,
            r.priority_queue,
            r.sla_first_response_mins,
            r.status,
            "Yes" if r.needs_human_review else "No",
            r.summary,
            r.created_at.isoformat() if r.created_at else "",
        ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="complaints_export.csv"'},
    )


@router.get("/complaints/{ticket_ref}")
def get_complaint(ticket_ref: str, db: Session = Depends(get_db)) -> dict:
    record = db.query(Complaint).filter(Complaint.ticket_ref == ticket_ref).first()
    if not record:
        raise HTTPException(status_code=404, detail=f"Complaint '{ticket_ref}' not found")
    return serialize_complaint(record, include_logs=True)


@router.patch("/complaints/{ticket_ref}")
def update_complaint(ticket_ref: str, req: ComplaintUpdateRequest, db: Session = Depends(get_db)) -> dict:
    record = db.query(Complaint).filter(Complaint.ticket_ref == ticket_ref).first()
    if not record:
        raise HTTPException(status_code=404, detail=f"Complaint '{ticket_ref}' not found")

    changes: list[str] = []
    if req.status is not None:
        if req.status not in VALID_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {sorted(VALID_STATUSES)}")
        if req.status != record.status:
            changes.append(f"Status: {record.status} → {req.status}")
            record.status = req.status
            if req.status == "Escalated":
                record.escalated = True

    if req.assigned_team is not None and req.assigned_team.strip() and req.assigned_team != record.assigned_team:
        changes.append(f"Team: {record.assigned_team} → {req.assigned_team}")
        record.assigned_team = req.assigned_team.strip()

    if req.category is not None and req.category.strip() and req.category != record.category:
        changes.append(f"Category overridden: {record.category} → {req.category}")
        record.category = req.category.strip()
        record.needs_human_review = False

    if req.urgency is not None:
        if req.urgency not in VALID_URGENCIES:
            raise HTTPException(status_code=400, detail=f"Invalid urgency. Allowed: {sorted(VALID_URGENCIES)}")
        if req.urgency != record.urgency:
            changes.append(f"Urgency overridden: {record.urgency} → {req.urgency}")
            record.urgency = req.urgency
            record.priority_queue = {
                "Critical": "P1 - Critical",
                "High": "P2 - High",
                "Medium": "P3 - Medium",
                "Low": "P4 - Low",
            }[req.urgency]

    if req.needs_human_review is not None and req.needs_human_review != record.needs_human_review:
        changes.append(f"Needs review: {record.needs_human_review} → {req.needs_human_review}")
        record.needs_human_review = req.needs_human_review

    if req.resolution_notes is not None and req.resolution_notes != record.resolution_notes:
        record.resolution_notes = req.resolution_notes
        changes.append("Resolution notes updated")

    if changes:
        record.updated_at = datetime.now(timezone.utc)
        db.add(
            AuditLog(
                complaint_id=record.id,
                actor=req.actor or "Support Lead",
                action="MANUAL_UPDATE",
                detail="; ".join(changes),
            )
        )
        db.commit()
        db.refresh(record)

    return serialize_complaint(record, include_logs=True)


@router.delete("/complaints/{ticket_ref}")
def delete_complaint(ticket_ref: str, db: Session = Depends(get_db)) -> dict:
    record = db.query(Complaint).filter(Complaint.ticket_ref == ticket_ref).first()
    if not record:
        raise HTTPException(status_code=404, detail=f"Complaint '{ticket_ref}' not found")
    db.delete(record)
    db.commit()
    return {"deleted": True, "ticket_ref": ticket_ref}
