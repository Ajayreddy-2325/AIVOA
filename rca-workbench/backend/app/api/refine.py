"""Stateless chat refinement endpoint: it proposes diffs and never saves them."""

import json
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.ai.cache import CacheMissError
from app.ai.llm import GroqStructuredLLM, LLMCallError
from app.ai.prompts import load_prompt
from app.ai.refine import RefineOutput, accepted_refinements, refinement_slots
from app.db import SessionLocal
from app.models import AiRun

router = APIRouter(prefix="/api/runs", tags=["AI refinement"])


class RefineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: str = Field(min_length=4, max_length=1000)
    analysis: dict


@router.post("/{run_id}/refine")
def refine_analysis(run_id: UUID, payload: RefineRequest) -> dict:
    session = SessionLocal()
    try:
        run = session.get(AiRun, run_id)
        if run is None:
            raise HTTPException(404, detail={"code": "run_not_found", "message": "This analysis run was not found."})
        if run.status != "completed":
            raise HTTPException(409, detail={"code": "run_not_complete", "message": "Wait for the analysis run to finish before asking for a refinement."})
    finally:
        session.close()

    slots = refinement_slots(payload.analysis)
    if not slots:
        raise HTTPException(422, detail={"code": "no_refinable_fields", "message": "There are no untouched AI suggestions available to refine."})

    context = {
        "request": payload.request.strip(),
        "problem_statement": payload.analysis.get("problem_statement"),
        "evidence": [
            {key: item.get(key) for key in ("id", "summary", "nature", "quote", "quote_status")}
            for item in payload.analysis.get("evidence", [])
        ],
        "causes": [
            {key: item.get(key) for key in ("statement", "category", "mapped_6m", "status")}
            for item in payload.analysis.get("causes", [])
        ],
        "editable_ai_fields": slots,
    }
    service = GroqStructuredLLM()
    try:
        proposal = service.complete(
            RefineOutput,
            prompt_name="refine",
            system_prompt=load_prompt("refine.v1"),
            user_prompt="Create a proposed field-level diff from this JSON context:\n" + json.dumps(context, ensure_ascii=False),
            node="refine",
        )
    except LLMCallError as exc:
        raise HTTPException(502, detail={"code": "refinement_failed", "message": str(exc)}) from exc
    except CacheMissError as exc:
        raise HTTPException(409, detail={"code": "demo_cache_miss", "message": "No exact cached response exists for this refinement. Switch off DEMO_REPLAY or use a live Groq key; no changes were applied."}) from exc
    finally:
        service.close()

    changes = accepted_refinements(proposal.changes, slots)
    return {"changes": changes, "note": proposal.note}
