"""QA-only cause transitions, Investigator submission, and audit history."""

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.audit import AuditChange, add_audit_events
from app.api.investigations import _response
from app.api.submit_gate import submit_blockers
from app.db import SessionLocal
from app.models import AuditEvent, Investigation

router = APIRouter(prefix="/api/investigations", tags=["governance"])


class CauseTransition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to: Literal["confirmed", "ruled_out"]
    justification: str = Field(min_length=1, max_length=2000)


def _require_role(actual: str, expected: str) -> None:
    if actual != expected:
        raise HTTPException(403, detail={"code": "role_required", "message": f"This action requires the {expected} role."})


def _find_cause(analysis: dict[str, Any], cause_id: str) -> dict[str, Any] | None:
    return next((item for item in analysis.get("causes", []) if item.get("id") == cause_id), None)


def _has_located_primary_support(analysis: dict[str, Any], cause: dict[str, Any]) -> bool:
    evidence = {str(item.get("id")): item for item in analysis.get("evidence", [])}
    return any(
        link.get("stance") == "supports"
        and (item := evidence.get(str(link.get("evidence_id")))) is not None
        and item.get("nature") == "primary_record"
        and item.get("quote_status") in {"verified", "fuzzy"}
        for link in cause.get("evidence_links", [])
    )


@router.post("/{investigation_id}/submit")
def submit_for_qa(
    investigation_id: UUID,
    x_actor_name: str = Header(default="Local investigator", alias="X-Actor-Name"),
    x_actor_role: str = Header(default="Investigator", alias="X-Actor-Role"),
) -> dict[str, Any]:
    _require_role(x_actor_role, "Investigator")
    session = SessionLocal()
    try:
        record = session.get(Investigation, investigation_id)
        if record is None:
            raise HTTPException(404, detail={"code": "investigation_not_found", "message": "This RCA investigation was not found."})
        if record.status != "draft":
            raise HTTPException(409, detail={"code": "already_submitted", "message": "This investigation is already submitted for QA review."})
        blockers = submit_blockers(record.analysis or {})
        if blockers:
            raise HTTPException(422, detail={
                "code": "submit_blocked",
                "message": f"Resolve {len(blockers)} submission blocker(s) before submitting.",
                "blockers": blockers,
            })
        record.status = "submitted"
        add_audit_events(session, record.id, [AuditChange(
            json_path="status", item_id=None, old_value="draft", new_value="submitted", actor_type="human",
        )], actor_name=x_actor_name, actor_role=x_actor_role, reason="Submitted for QA review")
        session.commit()
        session.refresh(record)
        return _response(record)
    finally:
        session.close()


@router.post("/{investigation_id}/causes/{cause_id}/transition")
def transition_cause(
    investigation_id: UUID,
    cause_id: str,
    payload: CauseTransition,
    x_actor_name: str = Header(default="Local investigator", alias="X-Actor-Name"),
    x_actor_role: str = Header(default="Investigator", alias="X-Actor-Role"),
) -> dict[str, Any]:
    _require_role(x_actor_role, "QA Reviewer")
    if not payload.justification.strip():
        raise HTTPException(422, detail={"code": "justification_required", "message": "Provide a QA justification for the cause transition."})
    session = SessionLocal()
    try:
        record = session.get(Investigation, investigation_id)
        if record is None:
            raise HTTPException(404, detail={"code": "investigation_not_found", "message": "This RCA investigation was not found."})
        if record.status != "submitted":
            raise HTTPException(409, detail={"code": "not_submitted", "message": "Submit the investigation before QA disposition."})
        analysis = dict(record.analysis or {})
        causes = [dict(item) for item in analysis.get("causes", [])]
        cause = next((item for item in causes if item.get("id") == cause_id), None)
        if cause is None:
            raise HTTPException(404, detail={"code": "cause_not_found", "message": "This cause was not found."})
        if cause.get("status") in {"confirmed", "ruled_out"}:
            raise HTTPException(409, detail={"code": "cause_already_reviewed", "message": "This cause already has a QA disposition."})
        if payload.to == "confirmed" and not _has_located_primary_support(analysis, cause):
            raise HTTPException(422, detail={
                "code": "primary_evidence_required",
                "message": "A cause can be confirmed only with located primary-record evidence linked as supporting.",
            })
        old_status = cause.get("status")
        review_time = datetime.now(timezone.utc).isoformat()
        cause["status"] = payload.to
        cause["review"] = {
            "by": x_actor_name[:128],
            "role": x_actor_role,
            "ts": review_time,
            "justification": payload.justification.strip(),
        }
        analysis["causes"] = causes
        record.analysis = analysis
        add_audit_events(session, record.id, [AuditChange(
            json_path=f"analysis.causes/{cause_id}/status",
            item_id=cause_id,
            old_value=old_status,
            new_value=payload.to,
            actor_type="human",
        )], actor_name=x_actor_name, actor_role=x_actor_role, reason=payload.justification.strip())
        add_audit_events(session, record.id, [AuditChange(
            json_path=f"analysis.causes/{cause_id}/review",
            item_id=cause_id,
            old_value=None,
            new_value=cause["review"],
            actor_type="human",
        )], actor_name=x_actor_name, actor_role=x_actor_role, reason=payload.justification.strip())
        session.commit()
        session.refresh(record)
        return _response(record)
    finally:
        session.close()


@router.get("/{investigation_id}/audit")
def get_audit(investigation_id: UUID) -> dict[str, list[dict[str, Any]]]:
    session = SessionLocal()
    try:
        if session.get(Investigation, investigation_id) is None:
            raise HTTPException(404, detail={"code": "investigation_not_found", "message": "This RCA investigation was not found."})
        events = session.scalars(
            select(AuditEvent).where(AuditEvent.investigation_id == investigation_id)
            .order_by(AuditEvent.ts.asc(), AuditEvent.id.asc())
        ).all()
        return {"items": [{
            "id": str(item.id),
            "json_path": item.json_path,
            "item_id": item.item_id,
            "old_value": item.old_value,
            "new_value": item.new_value,
            "actor_name": item.actor_name,
            "actor_role": item.actor_role,
            "actor_type": item.actor_type,
            "reason": item.reason,
            "ts": item.ts.isoformat() if item.ts else None,
        } for item in events]}
    finally:
        session.close()
