"""Investigator submit blockers derived from the saved RCA content."""

from typing import Any

EFFECTIVENESS_FIELDS = ("metric", "data_source", "target", "window", "start_trigger", "failure_action")


def _present(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _disposition(value: Any) -> tuple[str | None, str | None]:
    if isinstance(value, str):
        return value, None
    if isinstance(value, dict):
        return value.get("value"), value.get("reason")
    return None, None


def submit_blockers(analysis: dict[str, Any]) -> list[dict[str, str]]:
    blockers: list[dict[str, str]] = []

    def add(path: str, message: str, item_id: str | None = None) -> None:
        blocker = {"path": path, "message": message}
        if item_id:
            blocker["item_id"] = item_id
        blockers.append(blocker)

    for cause in analysis.get("causes", []):
        cause_id = str(cause.get("id", "")) or None
        disposition, reason = _disposition(cause.get("investigator_disposition"))
        path = f"analysis.causes/{cause_id or 'unknown'}/investigator_disposition"
        if disposition not in {"pursue", "dismissed"}:
            add(path, "Choose Pursue or Dismiss for this cause.", cause_id)
        elif disposition == "dismissed" and not _present(reason):
            add(path, "Add a reason when dismissing this cause.", cause_id)

        if cause.get("status") == "evidence_indicated":
            evidence_by_id = {str(item.get("id")): item for item in analysis.get("evidence", [])}
            supported = any(
                link.get("stance") == "supports"
                and (item := evidence_by_id.get(str(link.get("evidence_id")))) is not None
                and item.get("nature") == "primary_record"
                and item.get("quote_status") in {"verified", "fuzzy"}
                for link in cause.get("evidence_links", [])
            )
            if not supported:
                add(f"analysis.causes/{cause_id or 'unknown'}/evidence_links", "An evidence-indicated cause needs located primary-record support.", cause_id)

    for capa in analysis.get("capa", []):
        if capa.get("type") not in {"corrective", "preventive"}:
            continue
        capa_id = str(capa.get("id", "")) or None
        prefix = f"analysis.capa/{capa_id or 'unknown'}"
        if not _present(capa.get("owner")):
            add(f"{prefix}/owner", "Assign an owner role for this corrective or preventive action.", capa_id)
        if not _present(capa.get("due_date")):
            add(f"{prefix}/due_date", "Set a due date for this corrective or preventive action.", capa_id)
        effectiveness = capa.get("effectiveness") or {}
        for field in EFFECTIVENESS_FIELDS:
            if not _present(effectiveness.get(field)):
                add(f"{prefix}/effectiveness/{field}", f"Complete the effectiveness check field: {field.replace('_', ' ')}.", capa_id)

    conclusion = analysis.get("rca_conclusion") or {}
    if conclusion.get("value") not in {"confirmed", "most_probable", "not_determined"}:
        add("analysis.rca_conclusion/value", "Choose an RCA conclusion.")
    if not _present(conclusion.get("justification")):
        add("analysis.rca_conclusion/justification", "Explain the rationale for the RCA conclusion.")
    if conclusion.get("value") in {"most_probable", "not_determined"} and not _present(conclusion.get("interim_controls")):
        add("analysis.rca_conclusion/interim_controls", "Describe interim risk controls for this conclusion.")
    return blockers
