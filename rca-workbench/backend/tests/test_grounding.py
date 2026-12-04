from app.ai.grounding import ground_quote
from app.ai.ingest import normalize_text
from app.ai.transforms import build_grounded_analysis
from conftest import extracted_facts


def test_exact_quote_has_round_trip_offsets():
    source = normalize_text("The reading was 31ºC during the hold.")
    quote = "The reading was 31°C during the hold."
    result = ground_quote(quote, source)
    assert result.quote_status == "verified"
    assert source[result.char_start : result.char_end] == result.matched_text
    assert result.matched_text == source


def test_fuzzy_quote_with_no_numbers_can_be_located():
    source = "Alarm acknowledgement occurred after the permitted response period was exceeded by the shift."
    quote = "Alarm acknowledgement occurred after the permitted response period was exceeded during the shift."
    result = ground_quote(quote, source)
    assert result.quote_status == "fuzzy"
    assert result.score is not None and result.score >= 92


def test_fuzzy_match_rejects_a_different_numeric_result():
    source = "The reported impurity was 0.15 % and the batch remained under investigation."
    quote = "The reported impurity was 0.18 % and the batch remained under investigation."
    result = ground_quote(quote, source)
    assert result.quote_status == "unverified"
    assert result.char_start is None


def test_short_nonexact_quote_is_not_fuzzily_accepted():
    result = ground_quote("31°C", "The batch reading was 32°C during the hold.")
    assert result.quote_status == "unverified"


def test_narrative_report_cannot_promote_a_quote_to_primary_record():
    facts = extracted_facts()
    source = "Incident investigation summary. " + facts["evidence"][0]["quote"]
    analysis, _, _, _, warnings = build_grounded_analysis(facts, source)
    assert analysis["evidence"][0]["quote_status"] == "verified"
    assert analysis["evidence"][0]["nature"] == "narrative"
    assert any(warning["code"] == "NATURE_DOWNGRADED" for warning in warnings)


def test_source_field_spans_over_30_words_are_rejected():
    facts = extracted_facts()
    facts["source_deviation"]["product"]["source_span"] = "word " * 31
    analysis, source_spans, _, _, _ = build_grounded_analysis(facts, "word " * 31)
    assert analysis["source_deviation"]["product"] is None
    assert source_spans["source_deviation.product"]["quote_status"] == "unverified"


def test_oos_stays_pending_without_a_located_phase_one_record():
    facts = extracted_facts()
    facts["deviation_type"] = "oos_result"
    facts["lab_investigation_outcome"] = "no_lab_cause"
    narrative = "OOS investigation summary. " + facts["evidence"][0]["quote"]
    analysis, _, _, _, warnings = build_grounded_analysis(facts, narrative)
    assert analysis["lab_investigation_outcome"] == "pending"
    assert any(warning["code"] == "OOS_PHASE_I_PENDING" for warning in warnings)
