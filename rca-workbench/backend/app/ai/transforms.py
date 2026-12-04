"""Turn model proposals into grounded, ID-bearing analysis data."""

import copy
import base64
import hashlib
import re
import secrets
import string
from typing import Any

from app.ai.checklists import missing_evidence
from app.ai.grounding import GroundedQuote, ground_quote

_PRIMARY_DOCUMENT_HEADER = re.compile(
    r"^\s*(batch production record|BPR\s*(?:page|#|:)|DCS trend export|sensor calibration certificate|calibration certificate|"
    r"chromatogram report|CDS audit trail|equipment alarm log|training record|maintenance work order|"
    r"phase\s*(I|1)\s+laboratory investigation record)\b",
    re.IGNORECASE,
)


def is_primary_record_document(source_text: str) -> bool:
    """Recognize only a source that itself begins as a primary record."""
    return bool(_PRIMARY_DOCUMENT_HEADER.search(source_text))


def new_ai_id(seed: str | None = None) -> str:
    if seed is not None:
        digest = hashlib.sha256(seed.encode("utf-8")).digest()[:9]
        token = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return f"ai_{token}"
    alphabet = "_-" + string.digits + string.ascii_letters
    return "ai_" + "".join(secrets.choice(alphabet) for _ in range(12))


def mark_ai_item(item: dict[str, Any]) -> dict[str, Any]:
    original = copy.deepcopy(item)
    return {**original, "origin": "ai", "ai_value": original}


def _gap(text: str, kind: str, source: str, seed: str | None = None) -> dict[str, Any]:
    return mark_ai_item({"id": new_ai_id(seed), "text": text, "kind": kind, "related_cause_ids": [], "source": source, "obtained": False})


def _source_field(value: str | None, quote: str | None, doc_text: str) -> tuple[str | None, dict[str, Any]]:
    if quote and len(quote.split()) > 30:
        grounded = GroundedQuote("unverified", None, None, None, None)
    else:
        grounded = ground_quote(quote, doc_text)
    accepted = value if value and grounded.quote_status in {"verified", "fuzzy"} else None
    provenance = {
        "origin": "ai",
        "ai_value": accepted,
        "source_span": grounded.matched_text if grounded.matched_text else quote,
        "quote_status": grounded.quote_status,
        "char_start": grounded.char_start,
        "char_end": grounded.char_end,
        "page": grounded.page,
    }
    return accepted, provenance


def build_grounded_analysis(
    facts: dict[str, Any],
    doc_text: str,
    initial_warnings: list[dict[str, str]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, str]]]:
    warnings = list(initial_warnings or [])
    source_key = hashlib.sha256(doc_text.encode("utf-8")).hexdigest()
    source_spans: dict[str, Any] = {}
    source_deviation: dict[str, Any] = {}
    gaps: list[dict[str, Any]] = []

    for field_name, field in facts["source_deviation"].items():
        path = f"source_deviation.{field_name}"
        if field_name == "immediate_actions":
            accepted_actions = []
            for index, action in enumerate(field):
                value, provenance = _source_field(action.get("value"), action.get("source_span"), doc_text)
                source_spans[f"{path}.{index}"] = provenance
                if value:
                    accepted_actions.append(value)
            source_deviation[field_name] = accepted_actions
            continue
        value, provenance = _source_field(field.get("value"), field.get("source_span"), doc_text)
        source_spans[path] = provenance
        source_deviation[field_name] = value
        if field.get("value") and value is None:
            warnings.append({"code": "UNVERIFIED_SOURCE_SPAN", "message": f"Could not ground the extracted {field_name} field.", "ref": path})

    evidence: list[dict[str, Any]] = []
    verified_inventory: list[dict[str, Any]] = []
    evidence_ids_by_index: dict[int, str] = {}
    for index, item in enumerate(facts.get("evidence", [])):
        grounded: GroundedQuote = ground_quote(item.get("quote"), doc_text)
        evidence_id = new_ai_id(f"{source_key}:evidence:{index}")
        evidence_ids_by_index[index] = evidence_id
        quote = grounded.matched_text if grounded.matched_text is not None else item.get("quote", "")
        nature = item.get("nature", "narrative")
        if nature == "primary_record" and not is_primary_record_document(doc_text):
            nature = "narrative"
            warnings.append({
                "code": "NATURE_DOWNGRADED",
                "message": "The source is a narrative report; a cited primary record still needs to be provided directly.",
                "ref": evidence_id,
            })
        record = {
            "id": evidence_id,
            "summary": item.get("summary", ""),
            "kind": item.get("kind", "source quote"),
            "nature": nature,
            "quote": quote,
            "page": grounded.page,
            "char_start": grounded.char_start,
            "char_end": grounded.char_end,
            "quote_status": grounded.quote_status,
            "source": "ai",
        }
        record = mark_ai_item(record)
        evidence.append(record)
        if grounded.quote_status in {"verified", "fuzzy"}:
            verified_inventory.append(record)
        else:
            warnings.append({"code": "QUOTE_UNVERIFIED", "message": "AI could not locate this quote in the source.", "ref": evidence_id})

    chronology = []
    for index, event in enumerate(facts.get("chronology", [])):
        chronology.append(mark_ai_item({
            "id": new_ai_id(f"{source_key}:chronology:{index}"),
            "when": event.get("when"),
            "event": event.get("event", ""),
            "evidence_ids": [evidence_ids_by_index[index] for index in event.get("evidence_indexes", []) if index in evidence_ids_by_index],
        }))

    deviation_type = facts["deviation_type"]
    lab_outcome = facts.get("lab_investigation_outcome")
    if deviation_type == "oos_result":
        phase_one_record = any(
            item.get("nature") == "primary_record"
            and item.get("quote_status") in {"verified", "fuzzy"}
            and re.search(r"phase\s*(I|1).{0,40}(laboratory|lab) investigation record", item.get("kind", ""), re.IGNORECASE)
            for item in evidence
        )
        if not phase_one_record and lab_outcome != "pending":
            warnings.append({"code": "OOS_PHASE_I_PENDING", "message": "No located primary Phase I record establishes a laboratory outcome; manufacturing investigation remains pending.", "ref": "lab_investigation_outcome"})
            lab_outcome = "pending"
        elif lab_outcome is None:
            lab_outcome = "pending"
    if deviation_type != "oos_result":
        lab_outcome = None

    required_fields = ("deviation_ref", "product", "batch_no", "equipment_id", "occurred_at", "description")
    for field_name in required_fields:
        if not source_deviation.get(field_name):
            gaps.append(_gap(f"Confirm the {field_name.replace('_', ' ')} from the source record.", "missing_info", "rule", f"{source_key}:missing:{field_name}"))
    for index, item in enumerate(facts.get("gaps", [])):
        if item.get("text") and not any(gap["text"].casefold() == item["text"].casefold() for gap in gaps):
            gaps.append(_gap(item["text"], item.get("kind", "open_question"), "ai", f"{source_key}:gap:{index}"))
    for index, missing in enumerate(missing_evidence(deviation_type, doc_text)):
        text = f"Obtain and verify: {missing}."
        if not any(gap["text"].casefold() == text.casefold() for gap in gaps):
            gaps.append(_gap(text, "missing_evidence", "rule", f"{source_key}:checklist:{index}"))

    analysis = {
        "source_deviation": source_deviation,
        "deviation_type": deviation_type,
        "lab_investigation_outcome": lab_outcome,
        "classification": {**facts.get("classification", {}), "final": None},
        "impact": facts.get("impact", {}),
        "problem_statement": facts.get("problem_statement"),
        "evidence": evidence,
        "chronology": chronology,
        "why_chain": {"cause_id": None, "steps": []},
        "fishbone": {name: [] for name in ("People", "Machine", "Method", "Material", "Measurement", "Environment")},
        "causes": [],
        "rca_conclusion": {"value": None, "justification": "", "interim_controls": ""},
        "gaps": gaps,
        "capa": [],
        "warnings": warnings,
    }
    return analysis, source_spans, verified_inventory, gaps, warnings


def map_evidence_indexes(indexes: list[int], inventory: list[dict[str, Any]]) -> list[str]:
    return [inventory[index]["id"] for index in indexes if 0 <= index < len(inventory)]


def _meaningful_words(value: str) -> set[str]:
    stop = {"obtain", "verify", "record", "records", "evidence", "review", "confirm", "the", "and", "or", "from", "for", "that", "would", "this", "cause"}
    return {word for word in re.findall(r"[a-z0-9]+", value.casefold()) if len(word) > 2 and word not in stop}


def link_gaps_to_causes(gaps: list[dict[str, Any]], causes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Link evidence gaps to causes when the requested record names overlap."""
    linked = []
    for gap in gaps:
        gap_words = _meaningful_words(gap.get("text", ""))
        cause_ids = set(gap.get("related_cause_ids", []))
        for cause in causes:
            for requirement in cause.get("to_confirm", []):
                words = _meaningful_words(requirement)
                overlap = gap_words & words
                if len(overlap) >= 2 or (len(words) == 1 and words <= gap_words):
                    cause_ids.add(cause["id"])
                    break
        linked.append({**gap, "related_cause_ids": sorted(cause_ids)})
    return linked

