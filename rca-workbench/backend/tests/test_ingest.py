from io import BytesIO

import pytest
from reportlab.pdfgen import canvas

from app.ai.ingest import InputError, ingest_content, ingest_file, normalize_text


def test_normalization_handles_ligatures_hyphenation_quotes_and_units():
    normalized = normalize_text("ﬁlling hy-\nphen 31ºC — “quoted” soft\u00adhyphen")
    assert normalized == 'filling hyphen 31°C - "quoted" softhyphen'


def test_headerless_email_body_and_html_are_supported():
    result = ingest_content("<p>Impurity was 0.14 %.</p><script>ignore()</script>", "email")
    assert result.doc_text == "Impurity was 0.14 %."
    assert result.email_meta == {"subject": None, "from": None, "date": None}


def test_headerless_email_does_not_drop_a_colon_line_from_the_body():
    result = ingest_content("Impurity: 0.14 %\nNo chromatograms attached.", "email")
    assert result.doc_text == "Impurity: 0.14 % No chromatograms attached."


def test_eml_headers_are_separated_from_normalized_body():
    raw = b"Subject: Synthetic OOS\r\nFrom: qa@example.test\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nResult was 0.14 %."
    result = ingest_content(raw, "email")
    assert result.email_meta["subject"] == "Synthetic OOS"
    assert result.doc_text == "Result was 0.14 %."


def test_sample_pdf_extracts_text_and_preserves_page_number():
    result = ingest_file("backend/samples/incident_crystallizer_temp_excursion.pdf")
    assert result.input_kind == "pdf"
    assert "31 °C" in result.doc_text
    assert "Batch: ZV-2611-07" in result.doc_text


def test_image_only_pdf_has_clear_error():
    buffer = BytesIO()
    page = canvas.Canvas(buffer)
    page.showPage()
    page.save()
    with pytest.raises(InputError, match="Scanned PDFs are not supported"):
        ingest_content(buffer.getvalue(), "pdf")


def test_source_is_capped_with_a_visible_warning():
    result = ingest_content("A" * 12_000, "text")
    assert len(result.doc_text) == 11_000
    assert result.warnings[0]["code"] == "DOCUMENT_TRUNCATED"
