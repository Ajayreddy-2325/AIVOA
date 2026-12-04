"""Run live sample evaluations and compare against synthetic golden assertions."""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from app.ai.cache import CacheMissError
from app.ai.graph import run_investigation
from app.ai.llm import GroqStructuredLLM, LLMCallError, require_groq_key

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SAMPLES = (
    "incident_crystallizer_temp_excursion.pdf",
    "email_hplc_impurity_oos.eml",
    "incident_dryer_residual_solvent.txt",
)


def _check(label: str, condition: bool) -> tuple[str, bool]:
    return label, bool(condition)


def evaluate(result: dict[str, Any], expected: dict[str, Any]) -> list[tuple[str, bool]]:
    analysis = result["analysis"]
    gaps = "\n".join(gap.get("text", "") for gap in analysis.get("gaps", [])).casefold()
    evidence = analysis.get("evidence", [])
    verified = sum(item.get("quote_status") in {"verified", "fuzzy"} for item in evidence)
    causes = analysis.get("causes", [])
    capa = analysis.get("capa", [])
    actions_text = "\n".join(item.get("description", "") for item in capa).casefold()
    cause_text = "\n".join(item.get("statement", "") for item in causes).casefold()
    checks = [_check("deviation type", analysis.get("deviation_type") == expected["deviation_type"])]
    if expected.get("required_gap_text"):
        checks.append(_check("required evidence gaps", all(item.casefold() in gaps for item in expected["required_gap_text"])))
    if expected.get("min_verified_quotes") is not None:
        checks.append(_check("grounded quotes", verified >= expected["min_verified_quotes"]))
    if expected.get("forbidden_cause_phrases"):
        checks.append(_check("systemic cause wording", not any(re.search(rf"\b{re.escape(phrase)}\b", cause_text) for phrase in expected["forbidden_cause_phrases"])))
    if expected.get("min_corrective_capa") is not None:
        count = sum(item.get("type") == "corrective" for item in capa)
        checks.append(_check("corrective CAPA", count >= expected["min_corrective_capa"]))
    if expected.get("min_preventive_capa") is not None:
        count = sum(item.get("type") == "preventive" for item in capa)
        checks.append(_check("preventive CAPA", count >= expected["min_preventive_capa"]))
    if expected.get("lab_investigation_outcome"):
        checks.append(_check("Phase I status", analysis.get("lab_investigation_outcome") == expected["lab_investigation_outcome"]))
    if expected.get("all_causes_hypotheses"):
        checks.append(_check("manufacturing causes stay hypotheses", all(item.get("status") == "hypothesis" for item in causes)))
    if expected.get("forbidden_capa_phrases"):
        checks.append(_check("no retest CAPA", not any(phrase.casefold() in actions_text for phrase in expected["forbidden_capa_phrases"])))
    return checks


def main() -> int:
    if os.getenv("DEMO_REPLAY", "0") == "1":
        print("DEMO_REPLAY=1: evaluating cached local model outputs; no Groq calls will be made.")
    try:
        require_groq_key()
    except LLMCallError as exc:
        print(f"{exc}\nFor sample evaluation after configuring the key: make eval", file=sys.stderr)
        return 2
    service = GroqStructuredLLM(status_callback=lambda node, message: print(f"[{node}] {message}"))
    rows: list[tuple[str, list[tuple[str, bool]]]] = []
    for sample in SAMPLES:
        path = PROJECT_ROOT / "backend" / "samples" / sample
        expected_path = PROJECT_ROOT / "backend" / "samples" / "expected" / f"{Path(sample).stem}.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        try:
            result = run_investigation(path.read_bytes(), input_kind={".pdf": "pdf", ".eml": "email"}.get(path.suffix, "text"), filename=path.name, llm=service)
            rows.append((sample, evaluate(result, expected)))
        except CacheMissError as exc:
            rows.append((sample, [(f"demo cache miss ({exc})", False)]))
        except Exception as exc:
            rows.append((sample, [(f"pipeline error ({type(exc).__name__})", False)]))
    print("\nSample | Checks | Result")
    print("--- | ---: | :---:")
    all_passed = True
    for sample, checks in rows:
        passed = sum(ok for _, ok in checks)
        all_passed = all_passed and passed == len(checks)
        print(f"{sample} | {passed}/{len(checks)} | {'PASS' if passed == len(checks) else 'REVIEW'}")
        for label, okay in checks:
            if not okay:
                print(f"  - {label}: failed")
    service.close()
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
