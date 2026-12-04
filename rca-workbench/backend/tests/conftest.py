"""Reusable synthetic data and an LLM stub; tests never call Groq."""

from typing import Any

import pytest

from app.ai.schemas import CapaOutput, ExtractFactsOutput, InvestigateOutput

SOURCE = (
    "Batch Production Record, Page 4. Deviation reference: DEV-1. Product: Zorvantine HCl. Batch: ZV-1. Equipment: R-301. "
    "On 7 November 2026, the TT-301 indication reached 31 °C during the aging hold. "
    "The batch was placed on hold."
)


def extracted_facts(*, evidence_quote: str | None = None, evidence_nature: str = "primary_record") -> dict[str, Any]:
    quote = evidence_quote or "TT-301 indication reached 31 °C during the aging hold."

    def field(value: str | None, span: str | None) -> dict[str, Any]:
        return {"value": value, "source_span": span}

    return {
        "source_deviation": {
            "deviation_ref": field("DEV-1", "Deviation reference: DEV-1"),
            "title": field("Temperature excursion", "TT-301 indication reached 31 °C during the aging hold."),
            "product": field("Zorvantine HCl", "Product: Zorvantine HCl."),
            "batch_no": field("ZV-1", "Batch: ZV-1."),
            "stage": field("aging hold", "during the aging hold."),
            "equipment_id": field("R-301", "Equipment: R-301."),
            "occurred_at": field("7 November 2026", "On 7 November 2026"),
            "reported_by": field(None, None),
            "description": field("TT-301 indication reached 31 °C during the aging hold.", "TT-301 indication reached 31 °C during the aging hold."),
            "immediate_actions": [field("The batch was placed on hold.", "The batch was placed on hold.")],
        },
        "deviation_type": "temperature_excursion",
        "lab_investigation_outcome": None,
        "problem_statement": "Temperature indication exceeded the hold range.",
        "chronology": [{"when": "7 November 2026", "event": "TT-301 indication reached 31 °C.", "evidence_indexes": [0]}],
        "evidence": [{"summary": "Alarm acknowledgement in batch record", "kind": "batch production record", "nature": evidence_nature, "quote": quote, "page": None}],
        "classification": {"suggested": "major", "rationale": "Potential batch quality impact needs assessment."},
        "impact": {"other_batches": None, "product_quality": None, "validation_state": None, "stability": None, "regulatory_filing": None, "market_status": None, "batch_disposition_status": "batch on hold"},
        "gaps": [],
    }


def investigation_proposal(*, evidence_indexes: list[int] | None = None) -> dict[str, Any]:
    return {
        "why_steps": [
            {"question": "Why did the event occur?", "answer": "The temperature indication exceeded the hold range.", "evidence_indexes": [], "mapped_6m": "Measurement", "is_systemic_last": False},
            {"question": "Why did the indication rise?", "answer": "The cooling response may have been inadequate.", "evidence_indexes": [], "mapped_6m": "Machine", "is_systemic_last": False},
            {"question": "Why was it not controlled?", "answer": "The alarm response control may not have been effective.", "evidence_indexes": [], "mapped_6m": "Method", "is_systemic_last": False},
            {"question": "Why was the control ineffective?", "answer": "The hold procedure may lack a verification step.", "evidence_indexes": [], "mapped_6m": "Method", "is_systemic_last": False},
            {"question": "Why did the process allow this?", "answer": "The procedure did not define an independent alarm-response verification.", "evidence_indexes": [], "mapped_6m": "Method", "is_systemic_last": True},
        ],
        "fishbone": {name: [] for name in ("People", "Machine", "Method", "Material", "Measurement", "Environment")},
        "causes": [{
            "statement": "The hold procedure may lack an independent alarm-response verification step.",
            "category": "root",
            "mapped_6m": "Method",
            "human_factor_type": None,
            "evidence_links": [{"evidence_index": index, "stance": "supports"} for index in (evidence_indexes or [])],
            "systemic_support_indexes": [],
            "to_confirm": ["Review the effective hold procedure and alarm-response record."],
        }],
        "gaps": [],
        "conclusion_suggestion": {"value": "most_probable", "justification": "The system-control hypothesis requires primary-record verification.", "interim_controls": "Keep the affected batch on QA hold."},
    }


def capa_proposal(*, corrections_only: bool = False) -> dict[str, Any]:
    def action(action_type: str) -> dict[str, Any]:
        effectiveness = {
            "metric": None,
            "data_source": None,
            "target": None,
            "window": None,
            "start_trigger": None,
            "failure_action": None,
        }
        if action_type != "correction":
            effectiveness = {
                "metric": "On-time alarm response percentage",
                "data_source": "Alarm and batch record review",
                "target": "100% of applicable events acknowledged within five minutes",
                "window": "Next 10 batches or six months, whichever is later",
                "start_trigger": "VOI complete",
                "failure_action": "Reopen CAPA",
            }
        return {
            "type": action_type,
            "description": f"Synthetic {action_type} action for review.",
            "rationale": "Addresses the systemic control and checks it across relevant operations.",
            "cause_indexes": [0],
            "owner_role": "QA Systems",
            "due_window": "Within 30 days of approval",
            "effectiveness": effectiveness,
        }

    items = [action("correction")]
    if not corrections_only:
        items.extend((action("corrective"), action("preventive")))
    return {"items": items}


class StubLLM:
    def __init__(self, *, unverified_evidence: bool = False, first_capa_corrections_only: bool = False) -> None:
        self.unverified_evidence = unverified_evidence
        self.first_capa_corrections_only = first_capa_corrections_only
        self.capa_calls = 0
        self.calls: list[tuple[str, str, str]] = []
        self.status_callback = None

    def complete(self, schema: type, *, prompt_name: str, system_prompt: str, user_prompt: str, node: str):
        self.calls.append((prompt_name, system_prompt, user_prompt))
        if schema is ExtractFactsOutput:
            quote = "The calibration certificate proves this cause." if self.unverified_evidence else None
            return schema.model_validate(extracted_facts(evidence_quote=quote))
        if schema is InvestigateOutput:
            return schema.model_validate(investigation_proposal(evidence_indexes=[0]))
        if schema is CapaOutput:
            self.capa_calls += 1
            only_corrections = self.first_capa_corrections_only and self.capa_calls == 1
            return schema.model_validate(capa_proposal(corrections_only=only_corrections))
        raise AssertionError(f"Unexpected schema: {schema.__name__}")


@pytest.fixture
def stub_llm() -> StubLLM:
    return StubLLM()
