"""Local disk cache for structured model results."""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT


class CacheMissError(RuntimeError):
    """Replay mode was requested but the exact prompt has no cached response."""


class LLMCache:
    def __init__(self, directory: str | Path | None = None) -> None:
        self.directory = Path(directory or PROJECT_ROOT / ".cache" / "llm")

    @staticmethod
    def make_key(
        *,
        model: str,
        prompt_version: str,
        schema: dict[str, Any],
        temperature: float,
        reasoning_effort: str,
        method: str,
        rendered_prompt: str,
    ) -> str:
        schema_json = json.dumps(schema, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        schema_hash = hashlib.sha256(schema_json.encode("utf-8")).hexdigest()
        parts = (model, prompt_version, schema_hash, str(temperature), reasoning_effort, method, rendered_prompt)
        return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()

    def get(self, key: str) -> dict[str, Any] | None:
        path = self.directory / f"{key}.json"
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError):
            return None
        return value if isinstance(value, dict) else None

    def require(self, key: str) -> dict[str, Any]:
        value = self.get(key)
        if value is None:
            raise CacheMissError("DEMO_REPLAY cache miss for this model, schema, prompt version, and input.")
        return value

    def put(self, key: str, value: dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=".llm-", suffix=".tmp", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as output:
                json.dump(value, output, ensure_ascii=False, sort_keys=True)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temp_name, self.directory / f"{key}.json")
        finally:
            Path(temp_name).unlink(missing_ok=True)
