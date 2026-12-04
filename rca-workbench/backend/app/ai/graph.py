"""Compile and run the bounded LangGraph RCA workflow."""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from app.ai.llm import GroqStructuredLLM
from app.ai.nodes import make_nodes, route_after_validate
from app.ai.state import RCAState


def create_graph(
    llm: GroqStructuredLLM,
    *,
    status_callback: Callable[[str, str], None] | None = None,
) -> Any:
    if status_callback:
        llm.status_callback = status_callback
    nodes = make_nodes(llm)
    workflow = StateGraph(RCAState)
    for name, node in nodes.items():
        workflow.add_node(name, node)
    workflow.add_edge(START, "ingest")
    workflow.add_edge("ingest", "extract_facts")
    workflow.add_edge("extract_facts", "ground_and_gap")
    workflow.add_edge("ground_and_gap", "investigate")
    workflow.add_edge("investigate", "capa")
    workflow.add_edge("capa", "validate")
    workflow.add_conditional_edges(
        "validate",
        route_after_validate,
        {"investigate": "investigate", "capa": "capa", "end": END},
    )
    return workflow.compile()


def run_investigation(
    raw_input: str | bytes,
    *,
    input_kind: str = "text",
    filename: str | None = None,
    llm: GroqStructuredLLM | None = None,
    status_callback: Callable[[str, str], None] | None = None,
) -> RCAState:
    service = llm or GroqStructuredLLM(status_callback=status_callback)
    graph = create_graph(service, status_callback=status_callback)
    result = graph.invoke({
        "raw_input": raw_input,
        "input_kind": input_kind,
        "filename": filename,
        "run_id": str(uuid4()),
        "retry_count": 0,
        "warnings": [],
        "node_outputs": {},
    })
    return result
