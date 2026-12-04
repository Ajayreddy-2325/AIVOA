"""Locate extracted quotes against the single normalized source string."""

import re
from dataclasses import dataclass

from rapidfuzz import fuzz

from app.ai.ingest import normalize_text

MIN_FUZZY_QUOTE_CHARS = 25
MIN_FUZZY_SCORE = 92.0
_NUMBER_UNIT = re.compile(
    r"(?<!\w)\d+(?:[.,]\d+)*(?:\s*(?:°\s*[CF]|%|ppm|ppb|mg|kg|g|mL|ml|L|h|min|s|mm|cm|µm|um))?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GroundedQuote:
    quote_status: str
    char_start: int | None
    char_end: int | None
    page: int | None
    matched_text: str | None
    score: float | None = None


def numeric_tokens(text: str) -> list[str]:
    return [re.sub(r"\s+", "", match.group(0)).casefold() for match in _NUMBER_UNIT.finditer(text)]


def _page_at(text: str, start: int) -> int | None:
    return text[:start].count("\f") + 1 if "\f" in text else None


def ground_quote(quote: str | None, source_text: str) -> GroundedQuote:
    """Use exact matching first, then a constrained fuzzy alignment."""
    if not quote or not quote.strip():
        return GroundedQuote("unverified", None, None, None, None)
    quote = normalize_text(quote).replace("\f", " ")
    exact_start = source_text.find(quote)
    if exact_start >= 0:
        exact_end = exact_start + len(quote)
        return GroundedQuote(
            "verified", exact_start, exact_end, _page_at(source_text, exact_start), source_text[exact_start:exact_end], 100.0
        )
    if len(quote) < MIN_FUZZY_QUOTE_CHARS:
        return GroundedQuote("unverified", None, None, None, None)

    alignment = fuzz.partial_ratio_alignment(quote, source_text)
    if alignment is None or alignment.score < MIN_FUZZY_SCORE:
        return GroundedQuote("unverified", None, None, None, None, None if alignment is None else alignment.score)
    start, end = alignment.dest_start, alignment.dest_end
    matched = source_text[start:end]
    expected_numbers = numeric_tokens(quote)
    matched_numbers = numeric_tokens(matched)
    if any(token not in matched_numbers for token in expected_numbers):
        return GroundedQuote("unverified", None, None, None, None, alignment.score)
    return GroundedQuote("fuzzy", start, end, _page_at(source_text, start), matched, alignment.score)
