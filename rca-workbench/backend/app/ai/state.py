"""LangGraph state passed between the sequential investigation nodes."""

from typing import Any, Literal, TypedDict


class RCAState(TypedDict, total=False):
    raw_input: str | bytes
    input_kind: Literal["text", "email", "pdf"]
    filename: str | None
    doc_text: str
    email_meta: dict[str, str | None]
    facts: dict[str, Any]
    analysis: dict[str, Any]
    source_spans: dict[str, Any]
    verified_inventory: list[dict[str, Any]]
    grounded_gaps: list[dict[str, Any]]
    gaps: list[dict[str, Any]]
    capa: list[dict[str, Any]]
    conclusion_suggestion: dict[str, Any] | None
    warnings: list[dict[str, str]]
    violations: list[dict[str, str]]
    retry_count: int
    run_id: str
    node_outputs: dict[str, Any]
