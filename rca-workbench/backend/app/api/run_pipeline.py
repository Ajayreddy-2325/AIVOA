"""Run LangGraph once in the background and publish section patches."""

import asyncio
from typing import Any
from uuid import UUID

from app.ai.graph import create_graph
from app.ai.cache import CacheMissError
from app.ai.llm import GroqStructuredLLM, LLMCallError
from app.ai.ingest import InputError
from app.api.run_channels import RunChannel
from app.db import SessionLocal
from app.models import AiRun

NODE_ORDER = ("ingest", "extract_facts", "ground_and_gap", "investigate", "capa", "validate")


async def _publish_status(channel: RunChannel, loop: asyncio.AbstractEventLoop, node: str, message: str) -> None:
    await channel.publish("node_status", {"node": node, "message": message})


def _patches(node: str, values: dict[str, Any]) -> list[dict[str, Any]]:
    analysis = values.get("analysis", {})
    if node == "ground_and_gap":
        return [
            {
                "section": "overview",
                "mode": "replace",
                "data": {key: analysis.get(key) for key in (
                    "source_deviation", "deviation_type", "lab_investigation_outcome", "classification", "impact", "problem_statement"
                )},
                "source_spans": values.get("source_spans", {}),
            },
            {
                "section": "evidence",
                "mode": "replace",
                "data": {"evidence": analysis.get("evidence", []), "chronology": analysis.get("chronology", [])},
                "source_spans": {},
            },
            {
                "section": "causes",
                "mode": "replace",
                "data": {"gaps": values.get("gaps", [])},
                "source_spans": {},
            },
        ]
    if node == "investigate":
        return [
            {
                "section": "investigation",
                "mode": "replace",
                "data": {key: analysis.get(key) for key in ("why_chain", "fishbone", "rca_conclusion_suggestion")},
                "source_spans": {},
            },
            {
                "section": "causes",
                "mode": "replace",
                "data": {"causes": analysis.get("causes", []), "gaps": analysis.get("gaps", [])},
                "source_spans": {},
            },
        ]
    if node == "capa":
        return [{"section": "capa", "mode": "replace", "data": {"capa": analysis.get("capa", [])}, "source_spans": {}}]
    if node == "validate":
        return [
            {
                "section": "causes",
                "mode": "replace",
                "data": {"causes": analysis.get("causes", []), "gaps": analysis.get("gaps", [])},
                "source_spans": {},
            },
            {"section": "warnings", "mode": "replace", "data": {"warnings": values.get("warnings", [])}, "source_spans": {}},
        ]
    return []


async def _save_snapshot(run_id: str, state: dict[str, Any], channel: RunChannel, status: str) -> None:
    session = SessionLocal()
    try:
        run = session.get(AiRun, UUID(run_id))
        if run is None:
            return
        run.status = status
        run.source_text = state.get("doc_text", run.source_text or "")
        run.node_outputs = {
            "nodes": state.get("node_outputs", {}),
            "analysis": state.get("analysis", {}),
            "source_spans": state.get("source_spans", {}),
            "events": list(channel.events),
        }
        run.warnings = state.get("warnings", [])
        session.commit()
    finally:
        session.close()


async def execute_run(run_id: str, raw_input: str | bytes, input_kind: str, filename: str | None, channel: RunChannel) -> None:
    loop = asyncio.get_running_loop()
    status_callback = lambda node, message: asyncio.run_coroutine_threadsafe(
        _publish_status(channel, loop, node, message), loop
    )
    service = GroqStructuredLLM(status_callback=status_callback)
    state: dict[str, Any] = {
        "raw_input": raw_input,
        "input_kind": input_kind,
        "filename": filename,
        "run_id": run_id,
        "retry_count": 0,
        "warnings": [],
        "node_outputs": {},
    }
    try:
        session = SessionLocal()
        try:
            run = session.get(AiRun, UUID(run_id))
            if run is not None:
                run.status = "running"
                session.commit()
        finally:
            session.close()

        await channel.publish("run_started", {"run_id": run_id, "demo_replay": service.demo_replay})
        await channel.publish("node_start", {"node": NODE_ORDER[0]})
        graph = create_graph(service, status_callback=status_callback)
        async for update in graph.astream(state, stream_mode="updates"):
            if not isinstance(update, dict):
                continue
            for node, values in update.items():
                if not isinstance(values, dict):
                    continue
                state.update(values)
                for patch in _patches(node, values):
                    await channel.publish("patch", patch)
                for warning in values.get("warnings", []):
                    await channel.publish("warning", warning)
                await _save_snapshot(run_id, state, channel, "running")
                if node == "validate":
                    from app.ai.nodes import route_after_validate

                    next_node = route_after_validate(state)
                else:
                    index = NODE_ORDER.index(node) if node in NODE_ORDER else len(NODE_ORDER)
                    next_node = NODE_ORDER[index + 1] if index + 1 < len(NODE_ORDER) else None
                if next_node:
                    await channel.publish("node_start", {"node": next_node})

        await channel.publish("run_complete", {
            "run_id": run_id,
            "evidence_count": len(state.get("analysis", {}).get("evidence", [])),
            "cause_count": len(state.get("analysis", {}).get("causes", [])),
            "gap_count": len(state.get("analysis", {}).get("gaps", [])),
            "capa_count": len(state.get("analysis", {}).get("capa", [])),
        })
        await _save_snapshot(run_id, state, channel, "completed")
    except CacheMissError:
        await channel.publish("run_error", {"message": "Demo replay has no exact cached response for this input. Run `make demo-cache` with Groq access, or set DEMO_REPLAY=0 and configure GROQ_API_KEY."})
        await _save_snapshot(run_id, state, channel, "failed")
    except (InputError, LLMCallError) as exc:
        await channel.publish("run_error", {"message": str(exc)})
        await _save_snapshot(run_id, state, channel, "failed")
    except Exception as exc:
        await channel.publish("run_error", {"message": f"Analysis failed ({type(exc).__name__})."})
        await _save_snapshot(run_id, state, channel, "failed")
    finally:
        service.close()
        await channel.finish()
