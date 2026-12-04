"""Populate the local replay cache from the three fictional sample documents."""

import os
import sys
from pathlib import Path

from app.ai.graph import run_investigation
from app.ai.llm import GroqStructuredLLM, LLMCallError, require_groq_key

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SAMPLES = (
    "incident_crystallizer_temp_excursion.pdf",
    "email_hplc_impurity_oos.eml",
    "incident_dryer_residual_solvent.txt",
)


def main() -> int:
    if os.getenv("DEMO_REPLAY", "0") == "1":
        print("Set DEMO_REPLAY=0 while populating the cache; replay mode is cache-only.", file=sys.stderr)
        return 2
    try:
        require_groq_key()
    except LLMCallError as exc:
        print(f"{exc}\nAfter configuring the local key, run `make demo-cache`.", file=sys.stderr)
        return 2

    service = GroqStructuredLLM(status_callback=lambda node, message: print(f"[{node}] {message}"))
    try:
        for sample in SAMPLES:
            path = PROJECT_ROOT / "backend" / "samples" / sample
            kind = {".pdf": "pdf", ".eml": "email"}.get(path.suffix.lower(), "text")
            print(f"Caching {sample}…")
            result = run_investigation(path.read_bytes(), input_kind=kind, filename=path.name, llm=service)
            analysis = result.get("analysis", {})
            print(f"Cached {len(analysis.get('evidence', []))} evidence items, {len(analysis.get('causes', []))} causes, and {len(analysis.get('capa', []))} CAPA proposals.")
    except Exception as exc:
        print(f"Cache generation failed ({type(exc).__name__}).", file=sys.stderr)
        return 1
    finally:
        service.close()
    print("Replay cache is ready under .cache/llm. It is local-only and gitignored.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
