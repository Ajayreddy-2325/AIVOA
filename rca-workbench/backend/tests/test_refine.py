from app.ai.refine import RefineChangeProposal, accepted_refinements, refinement_slots


def test_chat_context_excludes_human_and_previously_edited_items() -> None:
    analysis = {
        "why_chain": {"steps": [
            {"id": "ai_why", "origin": "ai", "question": "Why?", "answer": "System control."},
            {"id": "h_why", "origin": "human", "question": "My question", "answer": "My answer"},
            {"id": "edited_why", "origin": "ai_edited", "question": "Edited question", "answer": "AI answer"},
        ]},
        "fishbone": {"People": [{"id": "ai_factor", "origin": "ai", "text": "Factor"}]},
        "capa": [{"id": "ai_capa", "origin": "ai", "description": "Action", "rationale": "Reason", "effectiveness": {"metric": "Lead metric"}}],
    }

    slots = refinement_slots(analysis)

    assert {slot["target_id"] for slot in slots} == {"ai_why", "ai_factor", "ai_capa"}
    assert next(slot for slot in slots if slot["target_id"] == "ai_capa")["values"]["effectiveness.metric"] == "Lead metric"


def test_chat_proposal_is_bound_to_known_id_field_and_old_value() -> None:
    slots = refinement_slots({"capa": [{"id": "ai_capa", "origin": "ai", "description": "Old action", "rationale": "Keep this"}]})
    proposals = [
        RefineChangeProposal(target_id="ai_capa", field="description", new_value="New action"),
        RefineChangeProposal(target_id="ai_capa", field="rationale", new_value="Keep this"),
        RefineChangeProposal(target_id="unknown", field="description", new_value="Unsafe target"),
    ]

    assert accepted_refinements(proposals, slots) == [{
        "target_id": "ai_capa", "label": "CAPA 1", "field": "description",
        "old_value": "Old action", "new_value": "New action",
    }]
