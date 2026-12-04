from unittest.mock import patch

import pytest

from app.ai.cache import CacheMissError, LLMCache
from app.ai.llm import GroqStructuredLLM, LLMCallError
from app.ai.pacer import TokenPacer, estimate_tokens, parse_duration
from app.ai.schemas import ExtractFactsOutput
from conftest import extracted_facts


def test_cache_key_changes_with_prompt_version_and_rendered_text(tmp_path):
    cache = LLMCache(tmp_path)
    base = {
        "model": "openai/gpt-oss-120b",
        "prompt_version": "extract.v1",
        "schema": ExtractFactsOutput.model_json_schema(),
        "temperature": 0.2,
        "reasoning_effort": "low",
        "method": "json_schema",
        "rendered_prompt": "synthetic source A",
    }
    first = cache.make_key(**base)
    assert first != cache.make_key(**{**base, "prompt_version": "extract.v2"})
    assert first != cache.make_key(**{**base, "rendered_prompt": "synthetic source B"})
    cache.put(first, {"example": "synthetic"})
    assert cache.get(first) == {"example": "synthetic"}
    with pytest.raises(CacheMissError):
        cache.require("missing")


def test_token_estimate_and_reset_header_parsing():
    assert estimate_tokens("x" * 35) == 10
    assert parse_duration("1m 2.5s") == 62.5
    assert parse_duration("250ms") == 0.25


def test_pacer_rejects_a_request_larger_than_the_configured_budget():
    with pytest.raises(ValueError, match="exceeds the configured"):
        TokenPacer(tokens_per_minute=100).acquire(95, 10)


def test_live_call_without_a_key_fails_with_the_setup_command(monkeypatch, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = GroqStructuredLLM(cache=LLMCache(tmp_path), cache_enabled=False, demo_replay=False)
    with pytest.raises(LLMCallError, match="make check-models"):
        client.complete(
            ExtractFactsOutput,
            prompt_name="extract",
            system_prompt="synthetic system",
            user_prompt="<document>synthetic source</document>",
            node="extract_facts",
        )


def test_demo_replay_uses_an_exact_cache_entry_without_groq(tmp_path):
    cache = LLMCache(tmp_path)
    client = GroqStructuredLLM(model="demo-model", cache=cache, demo_replay=True)
    system_prompt = "synthetic system"
    user_prompt = "<document>synthetic source</document>"
    rendered = f"<system>\n{system_prompt}\n<human>\n{user_prompt}"
    key = client._cache_key(ExtractFactsOutput, "extract.v1", rendered, "json_schema")
    cache.put(key, extracted_facts())

    with patch.object(client, "_get_chat", side_effect=AssertionError("replay must not call Groq")):
        result = client.complete(
            ExtractFactsOutput,
            prompt_name="extract",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            node="extract_facts",
        )

    assert result.deviation_type == "temperature_excursion"
