"""Submit gate and QA evidence-precondition tests."""

import pytest
from fastapi import HTTPException

from app.api.governance import _has_located_primary_support, _require_role
from app.api.investigations import _reject_client_qa_decisions
from app.api.submit_gate import submit_blockers


def test_submit_gate_lists_missing_dispositions_capa_voi_and_conclusion() -> None:
    analysis = {
        "causes": [{"id": "cause-1", "investigator_disposition": None}],
        "evidence": [],
        "capa": [{"id": "capa-1", "type": "corrective", "owner": "", "due_date": "", "effectiveness": {}}],
        "rca_conclusion": {},
    }
    blockers = submit_blockers(analysis)
    paths = {blocker["path"] for blocker in blockers}
    assert "analysis.causes/cause-1/investigator_disposition" in paths
    assert "analysis.capa/capa-1/owner" in paths
    assert "analysis.capa/capa-1/due_date" in paths
    assert "analysis.capa/capa-1/effectiveness/metric" in paths
    assert "analysis.rca_conclusion/value" in paths


def test_complete_investigator_review_passes_submit_gate() -> None:
    analysis = {
        "causes": [{"id": "cause-1", "status": "hypothesis", "investigator_disposition": {"value": "pursue", "reason": None}}],
        "evidence": [],
        "capa": [{
            "id": "capa-1", "type": "corrective", "owner": "QA", "due_date": "2026-12-01",
            "effectiveness": {"metric": "On-time verification", "data_source": "QA log", "target": "100%", "window": "10 batches", "start_trigger": "VOI complete", "failure_action": "Reopen CAPA"},
        }],
        "rca_conclusion": {"value": "not_determined", "justification": "Primary record unavailable.", "interim_controls": "Hold affected batch pending review."},
    }
    assert submit_blockers(analysis) == []


def test_dismissed_disposition_requires_reason() -> None:
    blockers = submit_blockers({
        "causes": [{"id": "cause-2", "investigator_disposition": {"value": "dismissed", "reason": " "}}],
        "rca_conclusion": {"value": "confirmed", "justification": "Evidence is conclusive."},
    })
    assert any("reason when dismissing" in item["message"] for item in blockers)


def test_evidence_indicated_cause_requires_located_primary_support() -> None:
    analysis = {"evidence": [], "causes": [{"id": "cause-3", "status": "evidence_indicated", "investigator_disposition": "pursue"}]}
    assert not _has_located_primary_support(analysis, analysis["causes"][0])
    analysis["evidence"] = [{"id": "e-1", "nature": "primary_record", "quote_status": "verified"}]
    analysis["causes"][0]["evidence_links"] = [{"evidence_id": "e-1", "stance": "supports"}]
    assert _has_located_primary_support(analysis, analysis["causes"][0])


def test_actor_role_guard_rejects_cause_transition_from_investigator() -> None:
    with pytest.raises(HTTPException) as error:
        _require_role("Investigator", "QA Reviewer")
    assert error.value.status_code == 403


@pytest.mark.parametrize("cause", [
    {"id": "c1", "status": "confirmed"},
    {"id": "c1", "status": "ruled_out"},
    {"id": "c1", "status": "hypothesis", "review": {"by": "Forged QA"}},
])
def test_save_cannot_write_qa_only_cause_status_or_review(cause: dict[str, object]) -> None:
    with pytest.raises(HTTPException) as error:
        _reject_client_qa_decisions({"causes": [cause]})
    assert error.value.status_code == 403
