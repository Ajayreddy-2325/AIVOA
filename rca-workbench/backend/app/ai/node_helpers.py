"""Helpers for keeping secondary LLM context compact and source-grounded."""

import json
from typing import Any

from app.ai.pacer import estimate_tokens

MAX_SECONDARY_INPUT_TOKENS = 3_800


def append_output(state: dict[str, Any], node: str, value: dict[str, Any]) -> dict[str, Any]:
    outputs = dict(state.get("node_outputs", {}))
    outputs[node] = value
    return outputs


def uniq_warnings(warnings: list[dict[str, str]]) -> list[dict[str, str]]:
    result = []
    seen = set()
    for warning in warnings:
        key = (warning.get("code"), warning.get("ref"), warning.get("message"))
        if key not in seen:
            result.append(warning)
            seen.add(key)
    return result


def inventory_payload(
    system_prompt: str,
    analysis: dict[str, Any],
    inventory: list[dict[str, Any]],
    gaps: list[dict[str, Any]],
    causes: list[dict[str, Any]] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    facts = {
        "source_deviation": analysis.get("source_deviation", {}),
        "deviation_type": analysis.get("deviation_type"),
        "lab_investigation_outcome": analysis.get("lab_investigation_outcome"),
        "classification": analysis.get("classification", {}),
        "impact": analysis.get("impact", {}),
        "problem_statement": analysis.get("problem_statement"),
    }
    facts["source_deviation"] = {
        key: (value[:450] if isinstance(value, str) else value)
        for key, value in facts["source_deviation"].items()
    }
    if isinstance(facts.get("problem_statement"), str):
        facts["problem_statement"] = facts["problem_statement"][:450]
    compact_gaps = [{"text": gap.get("text", "")[:180], "kind": gap.get("kind")} for gap in gaps[:18]]
    compact_causes = [
        {
            "index": index,
            "id": cause.get("id"),
            "statement": cause.get("statement", "")[:300],
            "category": cause.get("category"),
            "mapped_6m": cause.get("mapped_6m"),
        }
        for index, cause in enumerate(causes or [])
    ]
    included: list[dict[str, Any]] = []
    for source in inventory:
        item = {
            "index": len(included),
            "id": source["id"],
            "summary": str(source.get("summary", ""))[:130],
            "nature": source.get("nature"),
            "quote": str(source.get("quote", ""))[:230],
            "page": source.get("page"),
        }
        included.append(item)
        payload = {"facts": facts, "verified_evidence_inventory": included, "gaps": compact_gaps, "causes": compact_causes}
        if estimate_tokens(system_prompt + json.dumps(payload, ensure_ascii=False)) > MAX_SECONDARY_INPUT_TOKENS:
            included.pop()
            break
    payload = {"facts": facts, "verified_evidence_inventory": included, "gaps": compact_gaps, "causes": compact_causes}
    return json.dumps(payload, ensure_ascii=False), included
