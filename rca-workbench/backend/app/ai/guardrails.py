"""Deterministic RCA checks and code-computed cause status/confidence."""

import re
from typing import Any

HUMAN_ERROR_PHRASE = re.compile(r"\b(operator\s+error|human\s+error|failed\s+to\s+follow)\b", re.IGNORECASE)
SYSTEM_CONTROL_CATEGORIES = {"Machine", "Method", "Material", "Measurement", "Environment"}
EFFECTIVENESS_FIELDS = ("metric", "data_source", "target", "window", "start_trigger", "failure_action")


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def assess_cause(cause: dict[str, Any], evidence_by_id: dict[str, dict[str, Any]], *, oos_pending: bool = False) -> dict[str, Any]:
    """Ignore model confidence/status claims and compute both from evidence."""
    links = [link for link in cause.get("evidence_links", []) if link.get("evidence_id") in evidence_by_id]
    support = [
        evidence_by_id[link["evidence_id"]]
        for link in links
        if link.get("stance") == "supports"
        and evidence_by_id[link["evidence_id"]].get("nature") == "primary_record"
        and evidence_by_id[link["evidence_id"]].get("quote_status") in {"verified", "fuzzy"}
    ]
    contradicts = [link for link in links if link.get("stance") == "contradicts"]
    if len(support) >= 2 and not contradicts:
        level = "high"
        reasons = [f"{len(support)} located primary-record items support this cause."]
    elif support:
        level = "medium"
        reasons = [f"{len(support)} located primary-record item(s) support this cause."]
        if contradicts:
            reasons.append(f"{len(contradicts)} linked item(s) contradict it.")
    else:
        level = "low"
        reasons = ["No located primary-record item supports this cause."]
    if not support and links:
        reasons.append("Narrative statements and unlocated quotes do not establish evidence indication.")
    status = "evidence_indicated" if support else "hypothesis"
    if oos_pending:
        status = "hypothesis"
        reasons.append("Manufacturing causes remain hypotheses while Phase I laboratory investigation is pending.")
    return {
        **cause,
        "evidence_links": links,
        "status": status,
        "confidence": {"level": level, "reasons": reasons},
        "review": None,
    }


def assess_causes(
    causes: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    *,
    oos_pending: bool = False,
) -> list[dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in evidence if item.get("id")}
    return [assess_cause(cause, evidence_by_id, oos_pending=oos_pending) for cause in causes]


def validate_guardrails(analysis: dict[str, Any], capa: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Return G1-G6 findings. G1 is a warning; the graph may retry once."""
    violations: list[dict[str, str]] = []
    causes = analysis.get("causes", [])
    cause_ids = {cause.get("id") for cause in causes if cause.get("id")}
    evidence_by_id = {item.get("id"): item for item in analysis.get("evidence", [])}

    systemic_contributors = {
        cause.get("id")
        for cause in causes
        if cause.get("category") == "contributing"
        and cause.get("mapped_6m") in SYSTEM_CONTROL_CATEGORIES
    }
    for cause in causes:
        statement = str(cause.get("statement", ""))
        is_people = cause.get("mapped_6m") == "People" or bool(HUMAN_ERROR_PHRASE.search(statement))
        linked_system = set(cause.get("systemic_links", [])) & systemic_contributors
        if is_people and (not cause.get("human_factor_type") or not linked_system):
            violations.append({
                "code": "G1",
                "ref": str(cause.get("id", "")),
                "message": "A people-related factor needs a human-factor type and a linked systemic contributing cause. Ask why the system allowed it.",
            })

        for link in cause.get("evidence_links", []):
            if link.get("evidence_id") not in evidence_by_id:
                violations.append({"code": "G5", "ref": str(cause.get("id", "")), "message": "Cause references an evidence item that does not exist."})
        if cause.get("status") == "evidence_indicated":
            has_primary_support = any(
                link.get("stance") == "supports"
                and evidence_by_id.get(link.get("evidence_id"), {}).get("nature") == "primary_record"
                and evidence_by_id.get(link.get("evidence_id"), {}).get("quote_status") in {"verified", "fuzzy"}
                for link in cause.get("evidence_links", [])
            )
            if not has_primary_support:
                violations.append({"code": "G5", "ref": str(cause.get("id", "")), "message": "Evidence-indicated status needs located primary-record support."})

    for action in capa:
        refs = action.get("cause_ids", [])
        if not refs or any(cause_id not in cause_ids for cause_id in refs):
            violations.append({"code": "G2", "ref": str(action.get("id", "")), "message": "Every CAPA proposal must reference an existing cause."})
    if not any(action.get("type") in {"corrective", "preventive"} for action in capa):
        violations.append({"code": "G3", "ref": "capa", "message": "A plan containing only corrections does not address the cause."})
    for action in capa:
        if action.get("type") in {"corrective", "preventive"}:
            effectiveness = action.get("effectiveness") or {}
            missing = [field for field in EFFECTIVENESS_FIELDS if not _nonempty(effectiveness.get(field))]
            if missing:
                violations.append({
                    "code": "G4",
                    "ref": str(action.get("id", "")),
                    "message": "Corrective and preventive actions need a complete effectiveness check: " + ", ".join(missing) + ".",
                })

    why_steps = (analysis.get("why_chain") or {}).get("steps", [])
    systemic_last = len(why_steps) == 5 and why_steps[-1].get("is_systemic_last") is True and why_steps[-1].get("mapped_6m") in SYSTEM_CONTROL_CATEGORIES
    if not any(cause.get("category") == "root" for cause in causes) or not systemic_last:
        violations.append({
            "code": "G6",
            "ref": "why_chain",
            "message": "Provide a root cause and end the why chain at a systemic control or non-People 6M category.",
        })
    return violations
