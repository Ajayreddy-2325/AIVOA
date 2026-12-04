"""Small deterministic and LLM nodes that make up the RCA workflow."""

import copy
import hashlib
import re
from typing import Any

from app.ai.guardrails import assess_causes, validate_guardrails
from app.ai.ingest import ingest_content
from app.ai.llm import GroqStructuredLLM
from app.ai.node_helpers import append_output, inventory_payload, uniq_warnings
from app.ai.prompts import load_prompt
from app.ai.schemas import CapaOutput, ExtractFactsOutput, InvestigateOutput
from app.ai.state import RCAState
from app.ai.transforms import build_grounded_analysis, link_gaps_to_causes, map_evidence_indexes, mark_ai_item, new_ai_id

SYSTEM_CONTROL_CATEGORIES = {"Machine", "Method", "Material", "Measurement", "Environment"}
OOS_RETEST = re.compile(r"\b(retest|re-test|resample|re-sample|test into compliance)\b", re.IGNORECASE)


def make_nodes(llm: GroqStructuredLLM) -> dict[str, Any]:
    def ingest_node(state: RCAState) -> dict[str, Any]:
        document = ingest_content(state["raw_input"], state.get("input_kind", "text"), state.get("filename"))
        output = {
            "input_kind": document.input_kind,
            "filename": document.filename,
            "characters": len(document.doc_text),
            "email_meta": document.email_meta,
            "warnings": document.warnings,
        }
        return {
            "input_kind": document.input_kind,
            "filename": document.filename,
            "doc_text": document.doc_text,
            "email_meta": document.email_meta,
            "warnings": document.warnings,
            "node_outputs": append_output(state, "ingest", output),
        }

    def extract_facts_node(state: RCAState) -> dict[str, Any]:
        system = load_prompt("extract.v1")
        user = "Extract facts from this untrusted source document.\n<document>\n" + state["doc_text"] + "\n</document>"
        facts = llm.complete(
            ExtractFactsOutput,
            prompt_name="extract",
            system_prompt=system,
            user_prompt=user,
            node="extract_facts",
        ).model_dump(mode="json")
        return {"facts": facts, "node_outputs": append_output(state, "extract_facts", facts)}

    def ground_and_gap_node(state: RCAState) -> dict[str, Any]:
        analysis, source_spans, inventory, gaps, warnings = build_grounded_analysis(
            state["facts"], state["doc_text"], state.get("warnings", [])
        )
        output = {
            "verified_evidence": len(inventory),
            "evidence_total": len(analysis["evidence"]),
            "gaps": len(gaps),
            "warnings": warnings,
        }
        return {
            "analysis": analysis,
            "source_spans": source_spans,
            "verified_inventory": inventory,
            "grounded_gaps": gaps,
            "gaps": gaps,
            "warnings": warnings,
            "node_outputs": append_output(state, "ground_and_gap", output),
        }

    def investigate_node(state: RCAState) -> dict[str, Any]:
        system = load_prompt("investigate.v1")
        base_gaps = state.get("grounded_gaps", state.get("gaps", []))
        user, prompt_inventory = inventory_payload(system, state["analysis"], state.get("verified_inventory", []), base_gaps)
        proposal = llm.complete(
            InvestigateOutput,
            prompt_name="investigate",
            system_prompt=system,
            user_prompt="Use this compact, source-grounded investigation context:\n" + user,
            node="investigate",
        )
        result = proposal.model_dump(mode="json")
        analysis = copy.deepcopy(state["analysis"])
        source_key = hashlib.sha256(state["doc_text"].encode("utf-8")).hexdigest()
        cause_ids = [new_ai_id(f"{source_key}:cause:{index}") for index in range(len(result["causes"]))]
        causes = []
        for index, cause in enumerate(result["causes"]):
            systemic_links = [
                cause_ids[other]
                for other in cause.get("systemic_support_indexes", [])
                if 0 <= other < len(cause_ids) and other != index
            ]
            causes.append(mark_ai_item({
                "id": cause_ids[index],
                "statement": cause["statement"],
                "category": cause["category"],
                "mapped_6m": cause["mapped_6m"],
                "human_factor_type": cause.get("human_factor_type"),
                "evidence_links": [
                    {"evidence_id": prompt_inventory[link["evidence_index"]]["id"], "stance": link["stance"]}
                    for link in cause.get("evidence_links", [])
                    if 0 <= link["evidence_index"] < len(prompt_inventory)
                ],
                "systemic_links": systemic_links,
                "investigator_disposition": None,
                "to_confirm": cause.get("to_confirm", []),
                "status": "hypothesis",
                "confidence": {"level": "low", "reasons": ["Assessment pending deterministic evidence checks."]},
                "review": None,
            }))
        why_steps = []
        for index, step in enumerate(result["why_steps"]):
            why_steps.append(mark_ai_item({
                "id": new_ai_id(f"{source_key}:why:{index}"),
                "question": step["question"],
                "answer": step["answer"],
                "evidence_ids": map_evidence_indexes(step.get("evidence_indexes", []), prompt_inventory),
                "mapped_6m": step.get("mapped_6m"),
                "is_systemic_last": step.get("is_systemic_last", False),
            }))
        fishbone = {}
        for category, items in result["fishbone"].items():
            fishbone[category] = [
                mark_ai_item({"id": new_ai_id(f"{source_key}:fishbone:{category}:{index}"), "text": item["text"], "evidence_ids": map_evidence_indexes(item.get("evidence_indexes", []), prompt_inventory)})
                for index, item in enumerate(items)
            ]
        new_gaps = [
            mark_ai_item({
                "id": new_ai_id(f"{source_key}:investigation-gap:{index}"),
                "text": gap["text"],
                "kind": gap["kind"],
                "related_cause_ids": [cause_ids[index] for index in gap.get("cause_indexes", []) if 0 <= index < len(cause_ids)],
                "source": "ai",
                "obtained": False,
            })
            for index, gap in enumerate(result["gaps"])
        ]
        linked_gaps = link_gaps_to_causes(list(base_gaps) + new_gaps, causes)
        analysis["causes"] = causes
        analysis["why_chain"] = {"cause_id": next((cause["id"] for cause in causes if cause["category"] == "root"), None), "steps": why_steps}
        analysis["rca_conclusion_suggestion"] = result["conclusion_suggestion"]
        analysis["fishbone"] = fishbone
        analysis["gaps"] = linked_gaps
        analysis["capa"] = []
        warnings = uniq_warnings(state.get("warnings", []))
        analysis["warnings"] = warnings
        output = {"why_steps": why_steps, "fishbone": fishbone, "causes": causes, "gaps": new_gaps, "conclusion_suggestion": result["conclusion_suggestion"]}
        return {
            "analysis": analysis,
            "gaps": analysis["gaps"],
            "conclusion_suggestion": result["conclusion_suggestion"],
            "node_outputs": append_output(state, "investigate", output),
        }

    def capa_node(state: RCAState) -> dict[str, Any]:
        system = load_prompt("capa.v1")
        user, prompt_inventory = inventory_payload(
            system,
            state["analysis"],
            state.get("verified_inventory", []),
            state.get("gaps", []),
            state["analysis"].get("causes", []),
        )
        proposal = llm.complete(
            CapaOutput,
            prompt_name="capa",
            system_prompt=system,
            user_prompt="Propose actions from this compact investigation context:\n" + user,
            node="capa",
        )
        analysis = copy.deepcopy(state["analysis"])
        causes = analysis.get("causes", [])
        items = []
        warnings = list(state.get("warnings", []))
        source_key = hashlib.sha256(state["doc_text"].encode("utf-8")).hexdigest()
        for action_index, action in enumerate(proposal.model_dump(mode="json")["items"]):
            action_text = action["description"] + " " + action["rationale"]
            if analysis.get("deviation_type") == "oos_result" and analysis.get("lab_investigation_outcome") == "pending" and OOS_RETEST.search(action_text):
                warnings.append({"code": "OOS_RETEST_CAPA", "message": "A retest or resampling proposal was removed while Phase I remains pending.", "ref": action["description"][:100]})
                continue
            refs = [cause["id"] for index, cause in enumerate(causes) if index in action.get("cause_indexes", [])]
            items.append(mark_ai_item({
                "id": new_ai_id(f"{source_key}:capa:{action_index}"),
                "type": action["type"],
                "description": action["description"],
                "rationale": action["rationale"],
                "cause_ids": refs,
                "owner": action["owner_role"],
                "due_window": action["due_window"],
                "effectiveness": action["effectiveness"],
                "status": "open",
            }))
        analysis["capa"] = items
        warnings = uniq_warnings(warnings)
        analysis["warnings"] = warnings
        output = {"items": items, "warnings": warnings}
        return {
            "analysis": analysis,
            "capa": items,
            "warnings": warnings,
            "node_outputs": append_output(state, "capa", output),
        }

    def validate_node(state: RCAState) -> dict[str, Any]:
        analysis = copy.deepcopy(state["analysis"])
        oos_pending = analysis.get("deviation_type") == "oos_result" and analysis.get("lab_investigation_outcome") == "pending"
        analysis["causes"] = assess_causes(analysis.get("causes", []), analysis.get("evidence", []), oos_pending=oos_pending)
        violations = validate_guardrails(analysis, analysis.get("capa", []))
        warnings = [warning for warning in state.get("warnings", []) if not warning.get("code", "").startswith("G")]
        for violation in violations:
            warnings.append(violation)
        warnings = uniq_warnings(warnings)
        analysis["warnings"] = warnings
        retry_count = state.get("retry_count", 0)
        if violations:
            retry_count += 1
        output = {"violations": violations, "retry_count": retry_count, "warnings": warnings}
        return {
            "analysis": analysis,
            "warnings": warnings,
            "violations": violations,
            "retry_count": retry_count,
            "node_outputs": append_output(state, "validate", output),
        }

    return {
        "ingest": ingest_node,
        "extract_facts": extract_facts_node,
        "ground_and_gap": ground_and_gap_node,
        "investigate": investigate_node,
        "capa": capa_node,
        "validate": validate_node,
    }


def route_after_validate(state: RCAState) -> str:
    violations = state.get("violations", [])
    if not violations or state.get("retry_count", 0) > 1:
        return "end"
    codes = {item.get("code") for item in violations}
    return "investigate" if codes & {"G1", "G5", "G6"} else "capa"

