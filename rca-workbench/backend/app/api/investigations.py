"""Draft persistence endpoints for the P2 save and reload path."""

import copy
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Investigation
from app.api.audit import add_audit_events, calculate_changes

router = APIRouter(prefix="/api/investigations", tags=["investigations"])


class SaveDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analysis: dict[str, Any]
    scalar_provenance: dict[str, Any] = Field(default_factory=dict)
    run_id: UUID | None = None


def _rca_number(session: Any) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"RCA-{year}-"
    values = session.scalars(select(Investigation.rca_no).where(Investigation.rca_no.like(f"{prefix}%"))).all()
    sequence = max((int(value.removeprefix(prefix)) for value in values if value and value.removeprefix(prefix).isdigit()), default=0) + 1
    return f"{prefix}{sequence:04d}"


def _occurred_at(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _response(record: Investigation) -> dict[str, Any]:
    return {
        "id": str(record.id),
        "rca_no": record.rca_no,
        "status": record.status,
        "analysis": record.analysis,
        "scalar_provenance": record.scalar_provenance,
        "run_id": str(record.run_id) if record.run_id else None,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
    }


def _update_index_fields(record: Investigation, analysis: dict[str, Any]) -> None:
    source = analysis.get("source_deviation", {})
    record.deviation_ref = source.get("deviation_ref")
    record.product = source.get("product")
    record.batch_no = source.get("batch_no")
    record.equipment_id = source.get("equipment_id")
    record.deviation_type = analysis.get("deviation_type")
    record.occurred_at = _occurred_at(source.get("occurred_at"))


def _reject_client_qa_decisions(analysis: dict[str, Any]) -> None:
    for cause in analysis.get("causes", []):
        if cause.get("status") in {"confirmed", "ruled_out"} or cause.get("review") is not None:
            raise HTTPException(403, detail={
                "code": "qa_transition_required",
                "message": "Cause confirmation and review records can only be written through the QA transition endpoint.",
            })


@router.post("")
def create_investigation(
    payload: SaveDraft,
    x_actor_name: str = Header(default="Local investigator", alias="X-Actor-Name"),
    x_actor_role: str = Header(default="Investigator", alias="X-Actor-Role"),
) -> dict[str, Any]:
    _reject_client_qa_decisions(payload.analysis)
    session = SessionLocal()
    try:
        record = Investigation(
            rca_no=_rca_number(session),
            status="draft",
            analysis=payload.analysis,
            scalar_provenance=payload.scalar_provenance,
            run_id=payload.run_id,
            created_by=x_actor_name[:128],
        )
        _update_index_fields(record, payload.analysis)
        session.add(record)
        session.flush()
        changes = calculate_changes({}, payload.analysis, payload.scalar_provenance)
        add_audit_events(session, record.id, changes, actor_name=x_actor_name, actor_role=x_actor_role, reason="Initial draft saved")
        session.commit()
        session.refresh(record)
        return _response(record)
    finally:
        session.close()


@router.put("/{investigation_id}")
def update_investigation(
    investigation_id: UUID,
    payload: SaveDraft,
    x_actor_name: str = Header(default="Local investigator", alias="X-Actor-Name"),
    x_actor_role: str = Header(default="Investigator", alias="X-Actor-Role"),
) -> dict[str, Any]:
    _reject_client_qa_decisions(payload.analysis)
    session = SessionLocal()
    try:
        record = session.get(Investigation, investigation_id)
        if record is None:
            raise HTTPException(404, detail={"code": "investigation_not_found", "message": "This RCA investigation was not found."})
        if record.status != "draft":
            raise HTTPException(409, detail={"code": "draft_locked", "message": "Submitted investigations cannot be edited as drafts."})
        old_analysis = copy.deepcopy(record.analysis)
        record.analysis = payload.analysis
        record.scalar_provenance = payload.scalar_provenance
        if payload.run_id:
            record.run_id = payload.run_id
        _update_index_fields(record, payload.analysis)
        changes = calculate_changes(old_analysis, payload.analysis, payload.scalar_provenance)
        add_audit_events(session, record.id, changes, actor_name=x_actor_name, actor_role=x_actor_role, reason="Draft saved")
        session.commit()
        session.refresh(record)
        return _response(record)
    finally:
        session.close()


@router.get("")
def list_investigations() -> dict[str, list[dict[str, Any]]]:
    session = SessionLocal()
    try:
        records = session.scalars(select(Investigation).order_by(Investigation.updated_at.desc())).all()
        return {"items": [
            {"id": str(item.id), "rca_no": item.rca_no, "status": item.status,
             "product": item.product, "batch_no": item.batch_no, "equipment_id": item.equipment_id,
             "deviation_type": item.deviation_type, "updated_at": item.updated_at.isoformat() if item.updated_at else None}
            for item in records
        ]}
    finally:
        session.close()


@router.get("/{investigation_id}")
def get_investigation(investigation_id: UUID) -> dict[str, Any]:
    session = SessionLocal()
    try:
        record = session.get(Investigation, investigation_id)
        if record is None:
            raise HTTPException(404, detail={"code": "investigation_not_found", "message": "This RCA investigation was not found."})
        return _response(record)
    finally:
        session.close()
