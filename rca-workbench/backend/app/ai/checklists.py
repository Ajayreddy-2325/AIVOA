"""Rule-based primary-record checklists for common API investigation types."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class EvidenceRequirement:
    label: str
    patterns: tuple[str, ...]


CHECKLISTS: dict[str, tuple[EvidenceRequirement, ...]] = {
    "temperature_excursion": (
        EvidenceRequirement("DCS trend export", (r"\bDCS\b.{0,30}\btrend\b", r"\btrend\b.{0,30}\bDCS\b")),
        EvidenceRequirement("Sensor calibration certificate or record", (r"\bcalibration certificate\b", r"\bsensor calibration record\b", r"\bcalibration record\b")),
        EvidenceRequirement("Alarm or audit-trail log", (r"\balarm audit trail\b", r"\balarm log\b", r"\baudit[- ]trail log\b")),
        EvidenceRequirement("Alarm setpoint change record or change control", (r"\bsetpoint change record\b", r"\balarm change control\b", r"\bchange control record\b")),
        EvidenceRequirement("Chilled-water or utility trend", (r"\bchilled[- ]water.{0,30}\btrend\b", r"\butility trend\b")),
        EvidenceRequirement("Batch production record page", (r"\bbatch production record\b", r"\bBPR page\b")),
        EvidenceRequirement("In-process control results", (r"\bIPC results?\b", r"\bin[- ]process control results?\b")),
        EvidenceRequirement("Shift-handover record", (r"\bshift[- ]handover record\b", r"\bhandover log\b")),
        EvidenceRequirement("Operator training record", (r"\boperator training record\b", r"\btraining record\b")),
    ),
    "oos_result": (
        EvidenceRequirement("Raw chromatograms", (r"\braw chromatograms?\b", r"\bchromatogram files?\b")),
        EvidenceRequirement("CDS audit trail and reintegration history", (r"\bCDS audit trail\b", r"\breintegration history\b", r"\bintegration history\b")),
        EvidenceRequirement("System suitability results", (r"\bsystem suitability results?\b", r"\bsystem suitability test\b")),
        EvidenceRequirement("Blank or diluent injection", (r"\bblank injection\b", r"\bdiluent injection\b")),
        EvidenceRequirement("Solution stability data", (r"\bsolution stability\b",)),
        EvidenceRequirement("Column log, lot, and equilibration record", (r"\bcolumn log\b", r"\bcolumn lot\b", r"\bcolumn equilibration\b")),
        EvidenceRequirement("Standard or reagent preparation records", (r"\bstandard preparation record\b", r"\breagent preparation record\b", r"\bstandard prep record\b")),
        EvidenceRequirement("Analyst training record", (r"\banalyst training record\b",)),
        EvidenceRequirement("Instrument qualification or calibration", (r"\binstrument qualification\b", r"\binstrument calibration record\b")),
        EvidenceRequirement("Phase I laboratory investigation record", (r"\bphase I.{0,30}\blaboratory investigation record\b", r"\bphase 1.{0,30}\blab investigation record\b")),
        EvidenceRequirement("Retest plan per the OOS SOP", (r"\bretest plan\b", r"\bOOS SOP.{0,30}\bretest\b")),
    ),
    "drying_residual_solvent": (
        EvidenceRequirement("GC raw data and system suitability", (r"\bGC raw data\b", r"\bGC chromatogram\b")),
        EvidenceRequirement("Dryer cycle record for temperature, vacuum, and time", (r"\bdryer cycle record\b", r"\bdryer cycle.{0,30}\b(vacuum|temperature|time)\b")),
        EvidenceRequirement("Load record versus validated load", (r"\bdryer load record\b", r"\bload record.{0,30}\bvalidated load\b")),
        EvidenceRequirement("Vacuum-pump PM or leak records", (r"\bvacuum pump.{0,30}\b(PM|maintenance|leak record)\b", r"\bpump maintenance record\b")),
        EvidenceRequirement("LOD endpoint IPC compared with GC result", (r"\bLOD.{0,30}\bGC result\b", r"\bLOD endpoint IPC\b")),
        EvidenceRequirement("Previous-batch solvent trend", (r"\bprevious batch.{0,30}\btrend\b", r"\bsolvent trend\b")),
    ),
    "equipment_failure": (
        EvidenceRequirement("Maintenance or preventive-maintenance history", (r"\bmaintenance history\b", r"\bPM history\b", r"\bpreventive maintenance record\b")),
        EvidenceRequirement("Equipment calibration record", (r"\bequipment calibration record\b", r"\bcalibration certificate\b")),
        EvidenceRequirement("Part-change records", (r"\bpart[- ]change record\b", r"\breplacement part record\b")),
        EvidenceRequirement("Previous similar-event records", (r"\bsimilar event record\b", r"\bprevious similar event\b")),
    ),
}

_NEGATIVE_BEFORE = re.compile(r"\b(no|not|missing|absent|unavailable|without|neither|never)\b", re.IGNORECASE)
_NEGATIVE_AFTER = re.compile(r"\b(missing|absent|unavailable|not provided|not attached|not available|pending retrieval)\b", re.IGNORECASE)


def _is_negated(text: str, start: int, end: int) -> bool:
    left_boundary = max((text.rfind(mark, 0, start) for mark in (".", ";", "!", "?", "\n", "\f")), default=-1) + 1
    right_candidates = [text.find(mark, end) for mark in (".", ";", "!", "?", "\n", "\f")]
    right_candidates = [point for point in right_candidates if point >= 0]
    right_boundary = min(right_candidates) if right_candidates else len(text)
    before = text[left_boundary:start]
    after = text[end:right_boundary]
    return bool(_NEGATIVE_BEFORE.search(before) or _NEGATIVE_AFTER.search(after))


def _present_in_source(requirement: EvidenceRequirement, text: str) -> bool:
    for pattern in requirement.patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            if not _is_negated(text, match.start(), match.end()):
                return True
    return False


def missing_evidence(deviation_type: str, source_text: str) -> list[str]:
    """Return checklist items not affirmatively located in source text."""
    requirements = CHECKLISTS.get(deviation_type, ())
    return [item.label for item in requirements if not _present_in_source(item, source_text)]
