from app.ai.checklists import missing_evidence


def test_temperature_checklist_marks_negated_records_missing():
    source = "No calibration certificate, DCS trend export, alarm audit trail, or operator training record is attached."
    missing = missing_evidence("temperature_excursion", source)
    assert "Sensor calibration certificate or record" in missing
    assert "DCS trend export" in missing
    assert "Alarm or audit-trail log" in missing
    assert "Operator training record" in missing


def test_positive_record_mention_is_not_hidden_by_prior_sentence_negation():
    source = "No unrelated report was attached. Batch production record page 4 shows the alarm acknowledgement."
    missing = missing_evidence("temperature_excursion", source)
    assert "Batch production record page" not in missing


def test_oos_checklist_has_phase_one_primary_records():
    missing = missing_evidence("oos_result", "The Phase I investigation is pending; no records were attached.")
    assert "Raw chromatograms" in missing
    assert "CDS audit trail and reintegration history" in missing
    assert "Phase I laboratory investigation record" in missing
