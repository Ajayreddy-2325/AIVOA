"""Audit diffs attribute changes to stable item ids, never array positions."""

from app.api.audit import calculate_changes


def test_ai_and_human_changes_are_audited_by_item_id() -> None:
    old = {"causes": [{"id": "c-1", "origin": "ai", "statement": "AI hypothesis", "ai_value": {"statement": "AI hypothesis"}}]}
    new = {"causes": [
        {"id": "c-2", "origin": "ai", "statement": "New AI hypothesis", "ai_value": {"statement": "New AI hypothesis"}},
        {"id": "c-1", "origin": "ai_edited", "statement": "Investigator edit", "ai_value": {"statement": "AI hypothesis"}},
    ]}
    changes = calculate_changes(old, new)
    by_path = {change.json_path: change for change in changes}
    edited = by_path["analysis.causes/c-1.statement"]
    added = by_path["analysis.causes/c-2.statement"]
    assert edited.item_id == "c-1"
    assert edited.actor_type == "human"
    assert edited.old_value == "AI hypothesis"
    assert edited.new_value == "Investigator edit"
    assert added.actor_type == "ai"
    assert all("[0]" not in change.json_path for change in changes)


def test_header_scalar_actor_type_uses_server_provenance() -> None:
    changes = calculate_changes(
        {"source_deviation": {"product": "Original"}},
        {"source_deviation": {"product": "Edited"}},
        {"source_deviation.product": {"origin": "ai_edited"}},
    )
    assert len(changes) == 1
    assert changes[0].json_path == "analysis.source_deviation.product"
    assert changes[0].actor_type == "human"
