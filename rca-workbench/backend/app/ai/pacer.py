"""Conservative token pacing using Groq response headers when available."""

import math
import re
import threading
import time
from collections.abc import Callable


_DURATION = re.compile(r"(?:(\d+(?:\.\d+)?)\s*(ms|s|m))", re.IGNORECASE)


def parse_duration(value: str | None) -> float | None:
    if not value:
        return None
    matches = list(_DURATION.finditer(value.strip()))
    if matches:
        scales = {"ms": 0.001, "s": 1.0, "m": 60.0}
        return sum(float(match.group(1)) * scales[match.group(2).lower()] for match in matches)
    try:
        return float(value)
    except ValueError:
        return None


def estimate_tokens(prompt: str) -> int:
    """A deliberately conservative character-based estimate; no extra tokenizer required."""
    return math.ceil(len(prompt) / 3.5)


class TokenPacer:
    def __init__(self, tokens_per_minute: int = 8_000) -> None:
        self.limit = tokens_per_minute
        self.remaining: int | None = None
        self.reset_at: float | None = None
        self.local_remaining = tokens_per_minute
        self.window_started = time.monotonic()
        self.lock = threading.Lock()

    def record_headers(self, headers: object) -> None:
        try:
            remaining = headers.get("x-ratelimit-remaining-tokens")  # type: ignore[attr-defined]
            reset = headers.get("x-ratelimit-reset-tokens")  # type: ignore[attr-defined]
        except AttributeError:
            return
        with self.lock:
            if remaining is not None:
                try:
                    self.remaining = int(remaining)
                except (TypeError, ValueError):
                    pass
            reset_seconds = parse_duration(reset)
            if reset_seconds is not None:
                self.reset_at = time.monotonic() + max(0.0, reset_seconds)

    def _reset_delay(self, now: float) -> float:
        if self.reset_at is not None:
            return max(0.0, self.reset_at - now)
        return max(0.0, 60.0 - (now - self.window_started))

    def _sleep(self, seconds: float, status: Callable[[str], None] | None) -> None:
        if seconds <= 0:
            return
        if status:
            status(f"waiting for rate limit ({max(1, math.ceil(seconds))} s)")
        time.sleep(seconds)

    def acquire(
        self,
        prompt_tokens: int,
        max_tokens: int,
        *,
        status: Callable[[str], None] | None = None,
    ) -> None:
        estimate = prompt_tokens + max_tokens
        if estimate > self.limit:
            raise ValueError(
                f"Estimated request size {estimate} exceeds the configured {self.limit} token/minute budget."
            )
        with self.lock:
            now = time.monotonic()
            if now - self.window_started >= 60:
                self.window_started = now
                self.local_remaining = self.limit
                self.remaining = None
                self.reset_at = None
            available = min(self.local_remaining, self.remaining) if self.remaining is not None else self.local_remaining
            if estimate > available:
                delay = self._reset_delay(now)
                self._sleep(delay, status)
                self.window_started = time.monotonic()
                self.local_remaining = self.limit
                self.remaining = None
                self.reset_at = None
            self.local_remaining -= estimate

    def wait_for_retry(self, seconds: float, *, status: Callable[[str], None] | None = None) -> None:
        with self.lock:
            self._sleep(seconds, status)

