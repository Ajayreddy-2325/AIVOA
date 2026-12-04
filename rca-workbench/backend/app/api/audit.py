"""Server-generated, item-ID-based audit diffs for RCA changes."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.models import AuditEvent

_MISSING = object()
_PROVENANCE_KEYS = {"origin", "ai_value"}


@dataclass(frozen=True)
class AuditChange:
    json_path: str
    item_id: str | None
    old_value: Any
    new_value: Any
    actor_type: str


def calculate_changes(
    old: Any,
    new: Any,
    scalar_provenance: dict[str, Any] | None = None,
) -> list[AuditChange]:
    changes: list[AuditChange] = []
    provenance = scalar_provenance or {}

    def walk(before: Any, after: Any, path: str, item_id: str | None = None, origin: str | None = None) -> None:
        if isinstance(before, dict) or isinstance(after, dict):
            old_map = before if isinstance(before, dict) else {}
            new_map = after if isinstance(after, dict) else {}
            item = new_map if "id" in new_map else old_map if "id" in old_map else {}
            current_id = str(item["id"]) if item.get("id") is not None else item_id
            current_origin = new_map.get("origin", old_map.get("origin", origin))
            for key in sorted(set(old_map) | set(new_map)):
                if key in _PROVENANCE_KEYS or key == "id":
                    continue
                child_path = f"{path}.{key}" if path else key
                walk(old_map.get(key, _MISSING), new_map.get(key, _MISSING), child_path, current_id, current_origin)
            return

        if isinstance(before, list) or isinstance(after, list):
            old_list = before if isinstance(before, list) else []
            new_list = after if isinstance(after, list) else []
            rows = old_list + new_list
            itemized = bool(rows) and all(isinstance(item, dict) and isinstance(item.get("id"), str) for item in rows)
            if itemized:
                old_by_id = {item["id"]: item for item in old_list}
                new_by_id = {item["id"]: item for item in new_list}
                for key in sorted(set(old_by_id) | set(new_by_id)):
                    item_path = f"{path}/{key}"
                    walk(old_by_id.get(key, _MISSING), new_by_id.get(key, _MISSING), item_path, key, origin)
                return

        if before is _MISSING and after is _MISSING:
            return
        normalized_before = None if before is _MISSING else before
        normalized_after = None if after is _MISSING else after
        if normalized_before == normalized_after:
            return

        scalar_path = path.removeprefix("analysis.")
        scalar_origin = (provenance.get(scalar_path) or {}).get("origin")
        source = origin or scalar_origin
        changes.append(AuditChange(
            json_path=path,
            item_id=item_id,
            old_value=normalized_before,
            new_value=normalized_after,
            actor_type="ai" if source == "ai" else "human",
        ))

    walk(old, new, "analysis")
    return changes


def add_audit_events(
    session: Any,
    investigation_id: UUID,
    changes: list[AuditChange],
    *,
    actor_name: str,
    actor_role: str,
    reason: str,
) -> None:
    for change in changes:
        session.add(AuditEvent(
            investigation_id=investigation_id,
            json_path=change.json_path[:512],
            item_id=change.item_id,
            old_value=change.old_value,
            new_value=change.new_value,
            actor_name=actor_name[:128],
            actor_role=actor_role[:32],
            actor_type=change.actor_type,
            reason=reason,
        ))
