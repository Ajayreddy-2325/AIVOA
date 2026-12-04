"""Read PDF, email, and text inputs and normalize them once for grounding."""

import io
import re
import unicodedata
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

from pypdf import PdfReader

MAX_DOCUMENT_CHARS = 11_000


class InputError(ValueError):
    """A source document cannot be used for text-based analysis."""


@dataclass
class IngestedDocument:
    input_kind: str
    filename: str | None
    doc_text: str
    email_meta: dict[str, str | None]
    warnings: list[dict[str, str]]


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "head"}:
            self.hidden_depth += 1
        elif tag.lower() in {"p", "div", "br", "li", "tr"} and not self.hidden_depth:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "head"} and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag.lower() in {"p", "div", "br", "li", "tr"} and not self.hidden_depth:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.hidden_depth:
            self.parts.append(data)


def strip_html(value: str) -> str:
    parser = _VisibleText()
    parser.feed(value)
    parser.close()
    return " ".join(parser.parts)


def normalize_text(value: str) -> str:
    """Normalize typography and whitespace while preserving PDF page breaks."""
    value = value.replace("º", "°").replace("\u00ad", "")
    value = unicodedata.normalize("NFKC", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)", "", value)
    for char in "‐‑‒–—―−":
        value = value.replace(char, "-")
    value = value.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "\u00a0": " ", "º": "°"}))
    value = re.sub(r"</?\s*document\s*>", " ", value, flags=re.IGNORECASE)
    pages = [re.sub(r"\s+", " ", page).strip() for page in value.split("\f")]
    return "\f".join(pages).strip(" \f")


def _read_email(raw: str | bytes) -> tuple[str, dict[str, str | None]]:
    content = raw.encode("utf-8") if isinstance(raw, str) else raw
    message = BytesParser(policy=policy.default).parsebytes(content)
    known_headers = {"subject", "from", "to", "date", "mime-version", "content-type"}
    has_email_headers = any(name.lower() in known_headers for name in message.keys())
    metadata = {
        "subject": str(message.get("subject")) if message.get("subject") else None,
        "from": str(message.get("from")) if message.get("from") else None,
        "date": str(message.get("date")) if message.get("date") else None,
    }
    if not has_email_headers:
        body_text = content.decode("utf-8", errors="replace")
        if re.search(r"<(html|body|p|div|br|table)\b", body_text, re.IGNORECASE):
            body_text = strip_html(body_text)
        return body_text, metadata
    body = message.get_body(preferencelist=("plain", "html"))
    if body is None:
        body_text = content.decode("utf-8", errors="replace")
    else:
        try:
            body_text = body.get_content()
        except (LookupError, UnicodeDecodeError):
            body_text = content.decode("utf-8", errors="replace")
        if body.get_content_type() == "text/html" or re.search(r"<(html|body|p|div|br|table)\b", body_text, re.IGNORECASE):
            body_text = strip_html(body_text)
    return body_text, metadata


def _read_pdf(raw: str | bytes) -> str:
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception as exc:
        raise InputError("Could not read this PDF. Check that it is a valid PDF file.") from exc
    text = "\f".join(pages)
    if len(re.sub(r"\s", "", text)) < 20:
        raise InputError("Scanned PDFs are not supported. Provide a text-based PDF or paste the report text.")
    return text


def ingest_content(
    raw: str | bytes,
    input_kind: str,
    filename: str | None = None,
) -> IngestedDocument:
    kind = input_kind.lower()
    email_meta: dict[str, str | None] = {"subject": None, "from": None, "date": None}
    if kind == "pdf":
        text = _read_pdf(raw)
    elif kind in {"email", "eml"}:
        kind = "email"
        text, email_meta = _read_email(raw)
    elif kind in {"text", "txt", "paste"}:
        kind = "text"
        text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    else:
        raise InputError("Input kind must be PDF, email, or text.")

    normalized = normalize_text(text)
    if not normalized.replace("\f", "").strip():
        raise InputError("Could not find an incident in this input.")
    warnings: list[dict[str, str]] = []
    if len(normalized) > MAX_DOCUMENT_CHARS:
        normalized = normalized[:MAX_DOCUMENT_CHARS].rstrip()
        warnings.append({"code": "DOCUMENT_TRUNCATED", "message": f"Source text was capped at {MAX_DOCUMENT_CHARS:,} characters."})
    return IngestedDocument(kind, filename, normalized, email_meta, warnings)


def ingest_file(path: str | Path) -> IngestedDocument:
    source = Path(path)
    suffix = source.suffix.lower()
    kind = {".pdf": "pdf", ".eml": "email"}.get(suffix, "text")
    return ingest_content(source.read_bytes(), kind, source.name)
