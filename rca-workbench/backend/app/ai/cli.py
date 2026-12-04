"""Run the LangGraph pipeline against one local source file."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.ai.cache import CacheMissError
from app.ai.graph import run_investigation
from app.ai.ingest import InputError
from app.ai.llm import GroqStructuredLLM, LLMCallError

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def resolve_sample(value: str) -> Path:
    candidate = Path(value).expanduser()
    options = [candidate, Path.cwd() / candidate, PROJECT_ROOT / candidate, PROJECT_ROOT / "backend" / candidate]
    for option in options:
        if option.is_file():
            return option.resolve()
    raise InputError(f"Input file not found: {value}")


def input_kind_for(path: Path) -> str:
    return {".pdf": "pdf", ".eml": "email"}.get(path.suffix.lower(), "text")


def _print_json(title: str, value: Any) -> None:
    print(f"\n--- {title} ---")
    print(json.dumps(value, indent=2, ensure_ascii=False, default=str))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run root-cause analysis on a synthetic or local source document.")
    parser.add_argument("source", help="Path to a .pdf, .eml, or text file")
    args = parser.parse_args(argv)
    llm = GroqStructuredLLM(status_callback=lambda node, message: print(f"[{node}] {message}"))
    if llm.demo_replay:
        print("DEMO_REPLAY=1: using exact local cache matches; no Groq calls will be made.")
    try:
        path = resolve_sample(args.source)
        result = run_investigation(path.read_bytes(), input_kind=input_kind_for(path), filename=path.name, llm=llm)
        for node_name, output in result.get("node_outputs", {}).items():
            _print_json(node_name, output)
        _print_json("warnings", result.get("warnings", []))
        return 0
    except (CacheMissError, InputError, LLMCallError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"ERROR: pipeline failed ({type(exc).__name__}).", file=sys.stderr)
        return 1
    finally:
        llm.close()


if __name__ == "__main__":
    raise SystemExit(main())
