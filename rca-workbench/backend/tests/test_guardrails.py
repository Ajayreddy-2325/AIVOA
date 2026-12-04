from app.ai.guardrails import assess_cause, validate_guardrails


def effectiveness(**overrides):
    values = {
        "metric": "Alarm response time",
        "data_source": "Alarm log",
        "target": "100% within five minutes",
        "window": "Next 10 batches",
        "start_trigger": "VOI complete",
        "failure_action": "Reopen CAPA",
    }
    values.update(overrides)
    return values


def base_analysis():
    evidence = {"id": "E1", "nature": "primary_record", "quote_status": "verified"}
    root = {
        "id": "C1", "statement": "A procedure lacks a verification step.", "category": "root", "mapped_6m": "Method",
        "human_factor_type": None, "systemic_links": [], "status": "hypothesis",
        "evidence_links": [{"evidence_id": "E1", "stance": "supports"}],
    }
    return {
        "evidence": [evidence],
        "causes": [root],
        "why_chain": {"steps": [
            {"mapped_6m": "Measurement", "is_systemic_last": False},
            {"mapped_6m": "Machine", "is_systemic_last": False},
            {"mapped_6m": "Method", "is_systemic_last": False},
            {"mapped_6m": "Method", "is_systemic_last": False},
            {"mapped_6m": "Method", "is_systemic_last": True},
        ]},
    }


def action(kind="corrective", **kwargs):
    return {"id": "A1", "type": kind, "cause_ids": ["C1"], "effectiveness": effectiveness(), **kwargs}


def codes(analysis=None, capa=None):
    return {item["code"] for item in validate_guardrails(analysis or base_analysis(), capa if capa is not None else [action()])}


def test_g1_warns_on_terminal_human_error_and_passes_system_link():
    analysis = base_analysis()
    analysis["causes"] = [{"id": "C1", "statement": "operator error", "category": "root", "mapped_6m": "People", "human_factor_type": None, "systemic_links": [], "status": "hypothesis", "evidence_links": []}]
    assert "G1" in codes(analysis)

    people = {"id": "C1", "statement": "A lapse occurred during the check.", "category": "root", "mapped_6m": "People", "human_factor_type": "lapse", "systemic_links": ["C2"], "status": "hypothesis", "evidence_links": []}
    system = {"id": "C2", "statement": "The procedure has no independent check.", "category": "contributing", "mapped_6m": "Method", "human_factor_type": None, "systemic_links": [], "status": "hypothesis", "evidence_links": []}
    analysis["causes"] = [people, system]
    assert "G1" not in codes(analysis)


def test_g1_uses_whole_phrases_not_generic_people_causes():
    analysis = base_analysis()
    analysis["causes"][0]["statement"] = "SOP lacks a verification step."
    assert "G1" not in codes(analysis)


def test_g2_requires_each_action_to_reference_a_cause():
    assert "G2" in codes(capa=[action(cause_ids=[])])
    assert "G2" not in codes(capa=[action(cause_ids=["C1"])])


def test_g3_rejects_correction_only_plans():
    assert "G3" in codes(capa=[action("correction", effectiveness={})])
    assert "G3" not in codes(capa=[action("correction", effectiveness={}), action("corrective")])


def test_g4_requires_structured_effectiveness_for_corrective_and_preventive():
    assert "G4" in codes(capa=[action("preventive", effectiveness={"metric": "time"})])
    assert "G4" not in codes(capa=[action("corrective", effectiveness=effectiveness())])


def test_g5_rejects_missing_refs_and_narrative_only_evidence_indication():
    analysis = base_analysis()
    analysis["causes"][0]["evidence_links"] = [{"evidence_id": "missing", "stance": "supports"}]
    assert "G5" in codes(analysis)

    narrative = {"id": "N1", "nature": "narrative", "quote_status": "verified"}
    cause = {"id": "C1", "statement": "A cause", "category": "root", "mapped_6m": "Method", "status": "evidence_indicated", "evidence_links": [{"evidence_id": "N1", "stance": "supports"}]}
    assert "G5" in codes({"evidence": [narrative], "causes": [cause], "why_chain": base_analysis()["why_chain"]})
    assert assess_cause(cause, {"N1": narrative})["status"] == "hypothesis"


def test_g5_accepts_located_primary_record_support():
    assert "G5" not in codes()
    cause = base_analysis()["causes"][0]
    assessed = assess_cause(cause, {"E1": base_analysis()["evidence"][0]})
    assert assessed["status"] == "evidence_indicated"
    assert assessed["confidence"]["level"] == "medium"


def test_confidence_is_computed_from_primary_record_count_and_contradictions():
    evidence = {
        "E1": {"id": "E1", "nature": "primary_record", "quote_status": "verified"},
        "E2": {"id": "E2", "nature": "primary_record", "quote_status": "fuzzy"},
        "E3": {"id": "E3", "nature": "primary_record", "quote_status": "verified"},
    }
    cause = {"evidence_links": [{"evidence_id": "E1", "stance": "supports"}, {"evidence_id": "E2", "stance": "supports"}]}
    assert assess_cause(cause, evidence)["confidence"]["level"] == "high"
    cause["evidence_links"].append({"evidence_id": "E3", "stance": "contradicts"})
    assert assess_cause(cause, evidence)["confidence"]["level"] == "medium"


def test_g6_needs_root_and_systemic_last_why():
    analysis = base_analysis()
    assert "G6" not in codes(analysis)
    analysis["why_chain"]["steps"][-1]["mapped_6m"] = "People"
    assert "G6" in codes(analysis)
    analysis["why_chain"]["steps"][-1]["mapped_6m"] = "Method"
    analysis["causes"] = [{**analysis["causes"][0], "category": "contributing"}]
    assert "G6" in codes(analysis)
