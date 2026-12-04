"""Run creation, SSE delivery, sample loading, and source viewing endpoints."""

import asyncio
import hashlib
import os
from pathlib import Path
from uuid import UUID, uuid4
from email import policy
from email.message import Message
from email.parser import BytesParser
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from app.api.run_channels import RunChannel, format_sse, get_channel, register_channel, restored_channel
from app.api.run_pipeline import execute_run
from app.config import GROQ_MODEL, GROQ_MODEL_DEV, PROJECT_ROOT
from app.db import SessionLocal
from app.models import AiRun

router = APIRouter(prefix="/api", tags=["AI runs"])
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
SAMPLE_NAMES = {
    "incident_crystallizer_temp_excursion.pdf",
    "email_hplc_impurity_oos.eml",
    "incident_dryer_residual_solvent.txt",
}


async def _read_input(request: Request) -> tuple[str | bytes, str, str | None]:
    content_type = request.headers.get("content-type", "")
    body_bytes = await request.body()
    if len(body_bytes) > MAX_UPLOAD_BYTES + 65_536:
        raise HTTPException(413, detail={"code": "file_too_large", "message": "Source files must be 20 MB or smaller."})
    if "application/json" in content_type:
        try:
            body = json.loads(body_bytes)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise HTTPException(400, detail={"code": "invalid_json", "message": "Request body must be valid JSON."}) from exc
        text = body.get("text") if isinstance(body, dict) else None
        kind = body.get("kind", "text") if isinstance(body, dict) else "text"
        if not isinstance(text, str) or not text.strip():
            raise HTTPException(422, detail={"code": "empty_input", "message": "Paste source text before analyzing."})
        if kind not in {"text", "email"}:
            raise HTTPException(422, detail={"code": "invalid_input_kind", "message": "Text input kind must be text or email."})
        return text, kind, None

    if "multipart/form-data" not in content_type:
        raise HTTPException(415, detail={"code": "unsupported_input", "message": "Use multipart file upload or a JSON text body."})
    envelope = b"MIME-Version: 1.0\r\nContent-Type: " + content_type.encode("ascii", "ignore") + b"\r\n\r\n" + body_bytes
    message = BytesParser(policy=policy.default).parsebytes(envelope)
    form: dict[str, tuple[str | None, bytes | str]] = {}
    if message.is_multipart():
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if not name:
                continue
            filename = part.get_filename()
            if filename:
                payload = part.get_payload(decode=True)
                if payload is None:
                    nested = part.get_payload()
                    if isinstance(nested, list):
                        payload = b"".join(item.as_bytes(policy=policy.SMTP) for item in nested)
                    elif isinstance(nested, Message):
                        payload = nested.as_bytes(policy=policy.SMTP)
                    elif isinstance(nested, str):
                        payload = nested.encode("utf-8")
                form[name] = (Path(filename).name, payload or b"")
            else:
                form[name] = (None, part.get_content())
    upload = form.get("file")
    if upload and upload[0]:
        filename = upload[0]
        suffix = Path(filename).suffix.lower()
        kinds = {".pdf": "pdf", ".eml": "email", ".txt": "text"}
        if suffix not in kinds:
            raise HTTPException(415, detail={"code": "unsupported_file", "message": "Upload a PDF, .eml, or .txt file."})
        raw = upload[1].encode("utf-8") if isinstance(upload[1], str) else upload[1]
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, detail={"code": "file_too_large", "message": "Source files must be 20 MB or smaller."})
        return raw, kinds[suffix], filename

    text = form.get("text", (None, ""))[1]
    kind = form.get("kind", (None, "text"))[1]
    if not isinstance(text, str) or not text.strip() or kind not in {"text", "email"}:
        raise HTTPException(422, detail={"code": "empty_input", "message": "Paste source text before analyzing."})
    return text, kind, None


@router.post("/runs", status_code=202)
async def create_run(request: Request) -> dict[str, str]:
    raw_input, input_kind, filename = await _read_input(request)
    raw_bytes = raw_input if isinstance(raw_input, bytes) else raw_input.encode("utf-8")
    run_id = uuid4()
    service_model = GROQ_MODEL_DEV if os.getenv("GROQ_USE_DEV_MODEL", "0") == "1" else GROQ_MODEL
    session = SessionLocal()
    try:
        session.add(AiRun(
            id=run_id,
            input_kind=input_kind,
            filename=filename,
            input_hash=hashlib.sha256(raw_bytes).hexdigest(),
            model=service_model,
            status="queued",
        ))
        session.commit()
    finally:
        session.close()

    key = str(run_id)
    channel = RunChannel(run_id=key)
    register_channel(channel)
    asyncio.create_task(execute_run(key, raw_input, input_kind, filename, channel))
    return {"run_id": key}


@router.get("/runs/{run_id}/events")
async def run_events(run_id: UUID, request: Request) -> StreamingResponse:
    key = str(run_id)
    channel = get_channel(key)
    if channel is None:
        session = SessionLocal()
        try:
            run = session.get(AiRun, run_id)
            if run is None:
                raise HTTPException(404, detail={"code": "run_not_found", "message": "This analysis run was not found."})
            stored = (run.node_outputs or {}).get("events", [])
            if stored and run.status in {"completed", "failed"}:
                channel = restored_channel(key, stored)
                register_channel(channel)
        finally:
            session.close()
    if channel is None:
        raise HTTPException(409, detail={"code": "run_not_ready", "message": "The analysis event stream is not ready yet."})
    try:
        after_id = int(request.headers.get("last-event-id", request.query_params.get("last_event_id", "0")))
    except ValueError:
        after_id = 0

    async def events():
        async for event in channel.stream(after_id):
            if await request.is_disconnected():
                break
            yield format_sse(event)

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    })


@router.get("/runs/{run_id}/document")
def run_document(run_id: UUID) -> dict[str, str | None]:
    session = SessionLocal()
    try:
        run = session.get(AiRun, run_id)
        if run is None:
            raise HTTPException(404, detail={"code": "run_not_found", "message": "This analysis run was not found."})
        return {"text": run.source_text, "filename": run.filename}
    finally:
        session.close()


@router.get("/samples")
def list_samples() -> dict[str, list[str]]:
    return {"samples": sorted(SAMPLE_NAMES)}


@router.get("/samples/{filename}")
def get_sample(filename: str) -> Response:
    if filename not in SAMPLE_NAMES:
        raise HTTPException(404, detail={"code": "sample_not_found", "message": "This sample was not found."})
    path = PROJECT_ROOT / "backend" / "samples" / filename
    if not path.is_file():
        raise HTTPException(404, detail={"code": "sample_not_found", "message": "This sample file is unavailable."})
    media_type = {".pdf": "application/pdf", ".eml": "message/rfc822", ".txt": "text/plain"}[path.suffix]
    return Response(path.read_bytes(), media_type=media_type, headers={"Content-Disposition": f'inline; filename="{filename}"'})
