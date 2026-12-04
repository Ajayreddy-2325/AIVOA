"""Strict Groq structured calls, bounded repair, pacing, and disk caching."""

import math
import json
import os
import re
import time
from collections.abc import Callable
from typing import Any, TypeVar

import httpx
from groq import RateLimitError
from pydantic import BaseModel
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt

from app.ai.cache import CacheMissError, LLMCache
from app.ai.pacer import TokenPacer, estimate_tokens
from app.ai.llm_helpers import finish_reason, is_schema_rejection, raw_content, retry_after, schema_json
from app.ai.prompts import load_prompt
from app.config import GROQ_MODEL, GROQ_MODEL_DEV

SchemaT = TypeVar("SchemaT", bound=BaseModel)
PROMPT_VERSION = {"extract": "extract.v1", "investigate": "investigate.v1", "capa": "capa.v1", "repair": "repair.v1", "refine": "refine.v1"}


class LLMCallError(RuntimeError):
    """A Groq call failed without exposing request credentials in its message."""


class _StrictSchemaRejected(RuntimeError):
    """Groq rejected the strict JSON Schema response mode."""


def _safe_provider_error(exc: Exception) -> str:
    """Return a short provider diagnostic without exposing credentials or request data."""
    response = getattr(exc, "response", None)
    status = getattr(exc, "status_code", None)
    message = ""
    code = ""
    if response is not None:
        try:
            payload = response.json()
            error = payload.get("error", {}) if isinstance(payload, dict) else {}
            if isinstance(error, dict):
                message = str(error.get("message") or "")
                code = str(error.get("code") or "")
            elif isinstance(error, str):
                message = error
        except Exception:
            # Do not echo arbitrary response text; it could contain request data.
            pass

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if api_key:
        message = message.replace(api_key, "[redacted]")
    message = re.sub(r"\bgsk_[A-Za-z0-9_-]+\b", "[redacted]", message)
    message = re.sub(r"(?i)(bearer\s+)[^\s,;]+", r"\1[redacted]", message)
    message = " ".join(message.split())[:300]

    parts = [f"HTTP {status}" if status is not None else "provider error"]
    if code:
        parts.append(f"code {code[:80]}")
    if message:
        parts.append(message)
    return ": ".join(parts)


def has_groq_key() -> bool:
    return bool(os.getenv("GROQ_API_KEY", "").strip())


def require_groq_key() -> None:
    if not has_groq_key() and os.getenv("DEMO_REPLAY", "0") != "1":
        raise LLMCallError("GROQ_API_KEY is not set. Add it to .env, then run `make check-models` before the CLI or eval.")


class GroqStructuredLLM:
    def __init__(
        self,
        *,
        model: str | None = None,
        cache: LLMCache | None = None,
        pacer: TokenPacer | None = None,
        demo_replay: bool | None = None,
        cache_enabled: bool | None = None,
        status_callback: Callable[[str, str], None] | None = None,
    ) -> None:
        use_dev = os.getenv("GROQ_USE_DEV_MODEL", "0") == "1"
        self.model = model or (GROQ_MODEL_DEV if use_dev else GROQ_MODEL)
        self.cache = cache or LLMCache()
        self.pacer = pacer or TokenPacer(int(os.getenv("GROQ_TPM", "8000")))
        self.demo_replay = os.getenv("DEMO_REPLAY", "0") == "1" if demo_replay is None else demo_replay
        self.cache_enabled = os.getenv("AI_CACHE_ENABLED", "1") != "0" if cache_enabled is None else cache_enabled
        self.status_callback = status_callback
        self.max_tokens = int(os.getenv("GROQ_MAX_OUTPUT_TOKENS", "4096"))
        self.temperature = 0.2
        self.reasoning_effort = "low"
        self.call_metrics: list[dict[str, Any]] = []
        self._http_client: httpx.Client | None = None
        self._chat: Any = None

    def _notify(self, node: str, message: str) -> None:
        if self.status_callback:
            self.status_callback(node, message)

    def _get_chat(self) -> Any:
        if self._chat is None:
            require_groq_key()
            self._http_client = httpx.Client(event_hooks={"response": [self.pacer.record_headers]})
            from langchain_groq import ChatGroq

            self._chat = ChatGroq(
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                reasoning_effort=self.reasoning_effort,
                max_retries=0,
                http_client=self._http_client,
            )
        return self._chat

    def _cache_key(self, schema: type[BaseModel], prompt_version: str, rendered_prompt: str, method: str) -> str:
        return self.cache.make_key(
            model=self.model,
            prompt_version=prompt_version,
            schema=schema_json(schema),
            temperature=self.temperature,
            reasoning_effort=self.reasoning_effort,
            method=method,
            rendered_prompt=rendered_prompt,
        )

    @staticmethod
    def _json_mode_messages(schema: type[BaseModel], messages: list[tuple[str, str]]) -> list[tuple[str, str]]:
        schema_text = json.dumps(schema_json(schema), ensure_ascii=False, separators=(",", ":"))
        instructions = (
            "JSON-mode fallback: return exactly one valid JSON object matching this JSON Schema. "
            "Include every required property. Use null only for nullable values and [] for empty arrays. "
            "Do not omit keys, add extra keys, or include Markdown.\nJSON Schema:\n" + schema_text
        )
        result = list(messages)
        if result and result[0][0] == "system":
            role, content = result[0]
            result[0] = (role, f"{content}\n\n{instructions}")
        else:
            result.insert(0, ("system", instructions))
        return result

    def _cached(self, key: str, schema: type[SchemaT]) -> SchemaT | None:
        value = self.cache.get(key)
        if value is None:
            return None
        return schema.model_validate(value)

    def _request(self, schema: type[BaseModel], messages: list[tuple[str, str]], node: str, method: str) -> dict[str, Any]:
        rendered = "\n".join(f"<{role}>\n{content}" for role, content in messages)
        callback = lambda message: self._notify(node, message)
        estimate = estimate_tokens(rendered)

        def invoke() -> dict[str, Any]:
            self.pacer.acquire(estimate, self.max_tokens, status=callback)
            start = time.perf_counter()
            try:
                structured = self._get_chat().with_structured_output(
                    schema,
                    method=method,
                    strict=True if method == "json_schema" else None,
                    include_raw=True,
                )
                result = structured.invoke(messages)
            except LLMCallError:
                raise
            except RateLimitError:
                raise
            except Exception as exc:
                if method == "json_schema" and is_schema_rejection(exc):
                    raise _StrictSchemaRejected() from exc
                detail = _safe_provider_error(exc)
                raise LLMCallError(f"Groq {node} call failed ({type(exc).__name__}; {detail}).") from exc
            elapsed = int((time.perf_counter() - start) * 1000)
            raw = result.get("raw") if isinstance(result, dict) else None
            usage = getattr(raw, "usage_metadata", None) or {}
            self.call_metrics.append({
                "node": node,
                "tokens_in": usage.get("input_tokens"),
                "tokens_out": usage.get("output_tokens"),
                "latency_ms": elapsed,
                "model": self.model,
            })
            if not isinstance(result, dict):
                raise LLMCallError(f"Groq {node} response did not include structured output.")
            return result

        def wait_for_limit(retry_state: Any) -> float:
            error = retry_state.outcome.exception() if retry_state.outcome else None
            return retry_after(error, retry_state.attempt_number) if error else 1.0

        def before_retry(retry_state: Any) -> None:
            delay = retry_state.next_action.sleep if retry_state.next_action else 1.0
            callback(f"Rate-limited, retrying in {math.ceil(delay)} s.")

        try:
            return Retrying(
                retry=retry_if_exception_type(RateLimitError),
                wait=wait_for_limit,
                stop=stop_after_attempt(3),
                before_sleep=before_retry,
                reraise=True,
            )(invoke)
        except _StrictSchemaRejected:
            raise
        except RateLimitError as exc:
            raise LLMCallError(f"Groq rate limit persisted after three attempts in {node}.") from exc

    def _call_with_fallback(
        self,
        schema: type[SchemaT],
        messages: list[tuple[str, str]],
        node: str,
        *,
        allow_fallback: bool = True,
    ) -> tuple[dict[str, Any], str]:
        try:
            return self._request(schema, messages, node, "json_schema"), "json_schema"
        except _StrictSchemaRejected:
            if not allow_fallback:
                raise LLMCallError(f"Groq rejected the strict schema during {node} repair.")
            fallback_messages = self._json_mode_messages(schema, messages)
            return self._request(schema, fallback_messages, node, "json_mode"), "json_mode"

    @staticmethod
    def _parse(schema: type[SchemaT], result: dict[str, Any]) -> tuple[SchemaT | None, str | None]:
        error = result.get("parsing_error")
        parsed = result.get("parsed")
        if error is None and parsed is not None:
            try:
                return schema.model_validate(parsed), None
            except Exception as exc:
                error = exc
        return None, str(error or "structured response was empty")

    def complete(
        self,
        schema: type[SchemaT],
        *,
        prompt_name: str,
        system_prompt: str,
        user_prompt: str,
        node: str,
    ) -> SchemaT:
        prompt_version = PROMPT_VERSION[prompt_name]
        messages = [("system", system_prompt), ("human", user_prompt)]
        rendered = "\n".join(f"<{role}>\n{content}" for role, content in messages)
        json_mode_messages = self._json_mode_messages(schema, messages)
        json_mode_rendered = "\n".join(f"<{role}>\n{content}" for role, content in json_mode_messages)
        strict_key = self._cache_key(schema, prompt_version, rendered, "json_schema")
        json_mode_key = self._cache_key(schema, prompt_version, json_mode_rendered, "json_mode")
        if self.demo_replay:
            cached = self._cached(strict_key, schema) or self._cached(json_mode_key, schema)
            if cached is None:
                raise CacheMissError("DEMO_REPLAY cache miss for this model, schema, prompt version, and input.")
            time.sleep(0.5)
            return cached
        if self.cache_enabled:
            cached = self._cached(strict_key, schema) or self._cached(json_mode_key, schema)
            if cached is not None:
                return cached

        result, method = self._call_with_fallback(schema, messages, node)
        value, parse_error = self._parse(schema, result)
        truncated = finish_reason(result) == "length"
        if parse_error or truncated:
            raw_text = raw_content(result)[:6_000]
            error_text = parse_error or "finish_reason was length"
            repair_system = load_prompt("repair.v1")
            repair_user = (
                f"Requested schema: {schema.__name__}\nValidation issue: {error_text[:1_000]}\n"
                f"Prior response (untrusted):\n<prior_response>{raw_text}</prior_response>"
            )
            repaired, _ = self._call_with_fallback(
                schema,
                [("system", repair_system), ("human", repair_user)],
                "repair",
            )
            value, repair_error = self._parse(schema, repaired)
            if repair_error or value is None or finish_reason(repaired) == "length":
                raise LLMCallError("The structured response remained invalid after one repair call.")
        if value is None:
            raise LLMCallError("Groq returned no parsed structured response.")
        if self.cache_enabled:
            key = strict_key if method == "json_schema" else json_mode_key
            self.cache.put(key, value.model_dump(mode="json"))
        return value

    def close(self) -> None:
        if self._http_client:
            self._http_client.close()
            self._http_client = None
