"""Build a narrow, stable-ID context for chat refinement proposals."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


RefineField = Literal[
    "question", "answer", "text", "description", "rationale",
    "effectiveness.metric", "effectiveness.data_source", "effectiveness.target",
    "effectiveness.window", "effectiveness.start_trigger", "effectiveness.failure_action",
]


class RefineModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class RefineChangeProposal(RefineModel):
    target_id: str
    field: RefineField
    new_value: str


class RefineOutput(RefineModel):
    changes: list[RefineChangeProposal]
    note: str


def refinement_slots(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    """Return only AI-owned text fields that the chat can safely propose edits for."""
    slots: list[dict[str, Any]] = []

    def add(item: dict[str, Any], label: str, fields: tuple[str, ...]) -> None:
        if not isinstance(item.get("id"), str) or item.get("origin") != "ai":
            return
        values = {field: _get_field(item, field) for field in fields}
        values = {field: value for field, value in values.items() if isinstance(value, str)}
        if values:
            slots.append({"target_id": item["id"], "label": label, "values": values})

    for index, step in enumerate((analysis.get("why_chain") or {}).get("steps", []), start=1):
        add(step, f"Why {index}", ("question", "answer"))

    for category, items in (analysis.get("fishbone") or {}).items():
        for index, item in enumerate(items, start=1):
            add(item, f"{category} factor {index}", ("text",))

    for index, item in enumerate(analysis.get("capa", []), start=1):
        add(item, f"CAPA {index}", (
            "description", "rationale", "effectiveness.metric", "effectiveness.data_source",
            "effectiveness.target", "effectiveness.window", "effectiveness.start_trigger",
            "effectiveness.failure_action",
        ))
    return slots


def _get_field(item: dict[str, Any], field: str) -> Any:
    value: Any = item
    for part in field.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def accepted_refinements(
    proposals: list[RefineChangeProposal], slots: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Attach the server-derived old value and label; discard unknown or no-op changes."""
    by_id = {slot["target_id"]: slot for slot in slots}
    accepted: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for proposal in proposals:
        slot = by_id.get(proposal.target_id)
        key = (proposal.target_id, proposal.field)
        if slot is None or key in seen or proposal.field not in slot["values"]:
            continue
        old_value = slot["values"][proposal.field]
        if proposal.new_value.strip() and proposal.new_value != old_value:
            accepted.append({
                "target_id": proposal.target_id,
                "label": slot["label"],
                "field": proposal.field,
                "old_value": old_value,
                "new_value": proposal.new_value.strip(),
            })
            seen.add(key)
    return accepted
