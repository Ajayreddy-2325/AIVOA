"""Small parsing and compatibility helpers for the Groq client."""

import json
from typing import Any

from pydantic import BaseModel

from app.ai.pacer import parse_duration


def retry_after(error: BaseException, attempt: int) -> float:
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", {})
    seconds = parse_duration(headers.get("retry-after")) if headers else None
    return seconds if seconds is not None else min(float(2**attempt), 8.0)


def is_schema_rejection(error: BaseException) -> bool:
    message = str(error).lower()
    if "json_validate_failed" in message or "generated json does not match the expected schema" in message:
        return True
    return "json_schema" in message and any(word in message for word in ("unsupported", "not supported", "invalid response_format"))


def schema_json(schema: type[BaseModel]) -> dict[str, Any]:
    return schema.model_json_schema()


def raw_content(result: dict[str, Any]) -> str:
    raw = result.get("raw")
    content = getattr(raw, "content", "")
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False, default=str)


def finish_reason(result: dict[str, Any]) -> str | None:
    raw = result.get("raw")
    metadata = getattr(raw, "response_metadata", {}) or {}
    return metadata.get("finish_reason")
