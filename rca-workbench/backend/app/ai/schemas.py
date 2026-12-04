"""Small strict schemas used only for Groq structured responses."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

SixM = Literal["People", "Machine", "Method", "Material", "Measurement", "Environment"]
DeviationType = Literal[
    "temperature_excursion",
    "oos_result",
    "equipment_failure",
    "contamination",
    "process_parameter",
    "raw_material",
    "drying_residual_solvent",
    "documentation",
    "other",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ExtractedField(StrictModel):
    value: str | None
    source_span: str | None


class SourceDeviationFacts(StrictModel):
    deviation_ref: ExtractedField
    title: ExtractedField
    product: ExtractedField
    batch_no: ExtractedField
    stage: ExtractedField
    equipment_id: ExtractedField
    occurred_at: ExtractedField
    reported_by: ExtractedField
    description: ExtractedField
    immediate_actions: list[ExtractedField]


class EvidenceFact(StrictModel):
    summary: str
    kind: str
    nature: Literal["primary_record", "narrative"]
    quote: str
    page: int | None


class ChronologyFact(StrictModel):
    when: str | None
    event: str
    evidence_indexes: list[int]


class ClassificationFact(StrictModel):
    suggested: Literal["minor", "major", "critical"] | None
    rationale: str


class ImpactFacts(StrictModel):
    other_batches: str | None
    product_quality: str | None
    validation_state: str | None
    stability: str | None
    regulatory_filing: str | None
    market_status: str | None
    batch_disposition_status: str | None


class GapFact(StrictModel):
    text: str
    kind: Literal["missing_evidence", "missing_info", "open_question"]
    cause_indexes: list[int]


class ExtractFactsOutput(StrictModel):
    source_deviation: SourceDeviationFacts
    deviation_type: DeviationType
    lab_investigation_outcome: Literal["pending", "assignable_lab_cause", "no_lab_cause"] | None
    problem_statement: str | None
    chronology: list[ChronologyFact]
    evidence: list[EvidenceFact]
    classification: ClassificationFact
    impact: ImpactFacts
    gaps: list[GapFact]


class WhyStepProposal(StrictModel):
    question: str
    answer: str
    evidence_indexes: list[int]
    mapped_6m: SixM | None
    is_systemic_last: bool


class FishboneItemProposal(StrictModel):
    text: str
    evidence_indexes: list[int]


class FishboneProposal(StrictModel):
    People: list[FishboneItemProposal]
    Machine: list[FishboneItemProposal]
    Method: list[FishboneItemProposal]
    Material: list[FishboneItemProposal]
    Measurement: list[FishboneItemProposal]
    Environment: list[FishboneItemProposal]


class EvidenceLinkProposal(StrictModel):
    evidence_index: int
    stance: Literal["supports", "contradicts"]


class CauseProposal(StrictModel):
    statement: str
    category: Literal["root", "contributing"]
    mapped_6m: SixM
    human_factor_type: Literal["slip", "lapse", "mistake", "violation"] | None
    evidence_links: list[EvidenceLinkProposal]
    systemic_support_indexes: list[int]
    to_confirm: list[str]


class ConclusionSuggestion(StrictModel):
    value: Literal["confirmed", "most_probable", "not_determined"]
    justification: str
    interim_controls: str


class InvestigateOutput(StrictModel):
    why_steps: list[WhyStepProposal]
    fishbone: FishboneProposal
    causes: list[CauseProposal]
    gaps: list[GapFact]
    conclusion_suggestion: ConclusionSuggestion


class EffectivenessProposal(StrictModel):
    metric: str | None
    data_source: str | None
    target: str | None
    window: str | None
    start_trigger: str | None
    failure_action: str | None


class CapaProposal(StrictModel):
    type: Literal["correction", "corrective", "preventive"]
    description: str
    rationale: str
    cause_indexes: list[int]
    owner_role: str
    due_window: str
    effectiveness: EffectivenessProposal


class CapaOutput(StrictModel):
    items: list[CapaProposal]
