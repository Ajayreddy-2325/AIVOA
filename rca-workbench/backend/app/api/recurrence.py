"""Read-only lookup for recent investigations with a similar equipment or product event."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import or_, select

from app.db import SessionLocal
from app.models import Investigation

router = APIRouter(prefix="/api/recurrence", tags=["recurrence"])


@router.get("")
def find_recurrences(
    equipment_id: str | None = Query(default=None, max_length=128),
    product: str | None = Query(default=None, max_length=256),
    deviation_type: str | None = Query(default=None, max_length=64),
    exclude_id: UUID | None = None,
) -> dict[str, list[dict[str, object]]]:
    if not equipment_id and not (product and deviation_type):
        raise HTTPException(422, detail={"code": "recurrence_criteria_required", "message": "Provide an equipment ID or both product and event type."})
    criteria = []
    if equipment_id:
        criteria.append(Investigation.equipment_id == equipment_id)
    if product and deviation_type:
        criteria.append((Investigation.product == product) & (Investigation.deviation_type == deviation_type))

    cutoff = datetime.now(timezone.utc) - timedelta(days=365)
    query = select(Investigation).where(
        Investigation.status == "submitted",
        Investigation.created_at >= cutoff,
        or_(*criteria),
    ).order_by(Investigation.created_at.desc()).limit(5)
    if exclude_id:
        query = query.where(Investigation.id != exclude_id)

    items: list[dict[str, object]] = []
    session = SessionLocal()
    try:
        records = session.scalars(query).all()
        now = datetime.now(timezone.utc)
        for record in records:
            actions = (record.analysis or {}).get("capa", [])
            prior_action = next((item for item in actions if item.get("type") in {"corrective", "preventive"}), None)
            if prior_action is None and actions:
                prior_action = actions[0]
            created_at = record.created_at
            if created_at and created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            months_ago = max(0, round((now - created_at).days / 30)) if created_at else 0
            matched_on = "same equipment" if equipment_id and record.equipment_id == equipment_id else "same product and event type"
            items.append({
                "id": str(record.id),
                "rca_no": record.rca_no or "RCA pending",
                "product": record.product,
                "batch_no": record.batch_no,
                "equipment_id": record.equipment_id,
                "months_ago": months_ago,
                "matched_on": matched_on,
                "capa_summary": str((prior_action or {}).get("description") or "No prior CAPA proposal recorded."),
            })
    finally:
        session.close()
    return {"items": items}
