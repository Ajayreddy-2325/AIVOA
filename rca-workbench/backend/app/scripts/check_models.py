"""Check configured Groq model IDs with one-token completions."""

import os
import sys

import httpx

from app.config import GROQ_MODEL, GROQ_MODEL_DEV

API_URL = os.getenv("GROQ_API_BASE", "https://api.groq.com/openai/v1") + "/chat/completions"


def check_model(client: httpx.Client, model: str, api_key: str) -> bool:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "max_tokens": 1,
        "temperature": 0,
    }
    try:
        response = client.post(
            API_URL,
            json=payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )
        if response.is_error:
            try:
                error = response.json().get("error", {})
                detail = error.get("message", "") if isinstance(error, dict) else ""
            except ValueError:
                detail = response.text
            detail = detail.replace(api_key, "[redacted]").strip()[:300]
            suffix = f" — {detail}" if detail else ""
            print(f"FAIL {model}: Groq returned HTTP {response.status_code}{suffix}")
            return False
        print(f"OK  {model}: one-token completion accepted")
        return True
    except httpx.RequestError as exc:
        print(f"FAIL {model}: request failed ({exc})")
    return False


def main() -> int:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        print("GROQ_API_KEY is not set; model checks were not run.")
        print("Set it locally in .env, then run: make check-models")
        return 2

    models = list(dict.fromkeys((GROQ_MODEL, GROQ_MODEL_DEV)))
    with httpx.Client(timeout=30) as client:
        results = [check_model(client, model, api_key) for model in models]
    if not all(results):
        return 1
    print("All configured Groq models responded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
