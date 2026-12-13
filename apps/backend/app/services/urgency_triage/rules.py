"""Development mirror of `docs/design/safety/safety-rules-v1.yaml`.

Task: P1-AI-005.

The YAML remains the specification; these constants are the baseline's
executable copy. Tests assert the IDs and copy still exist in the spec so a
silent drift cannot pass CI. P2-RAG-004 owns the formal, versioned engine.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.symptom_dataset.annotator import derive_urgency
from app.services.symptom_dataset.taxonomy import Span
from app.services.symptom_extraction.pipeline import ExtractionResult

URGENCY_LEVELS: tuple[str, ...] = ("home_care", "routine", "urgent", "emergency")
URGENCY_RANK: dict[str, int] = {level: rank for rank, level in enumerate(URGENCY_LEVELS)}
LOW_CONFIDENCE_THRESHOLD = 0.50

RED_FLAG_CATEGORIES: dict[str, str] = {
    "RF-001": "respiratory",
    "RF-002": "neurological",
    "RF-003": "neurological",
    "RF-004": "hemorrhage",
    "RF-005": "toxin_ingestion",
    "RF-006": "gastrointestinal",
    "RF-007": "urinary",
    "RF-008": "trauma",
    "RF-009": "environmental",
}

DISCLAIMERS: dict[str, str] = {
    "standard": (
        "This is general information to help you decide what to do next, not a "
        "veterinary diagnosis. Always confirm with a veterinarian, especially "
        "if anything here doesn't match what you're seeing."
    ),
    "emergency": (
        "This looks like it could be an emergency. Please contact a "
        "veterinarian or emergency animal clinic right now — don't wait to see "
        "if it improves on its own."
    ),
    "uncertainty": (
        "I'm not confident enough in this to narrow it down further. When in "
        "doubt, a vet visit is the safer choice."
    ),
    "toxin_exposure": (
        "Possible toxin exposure is always treated as urgent. Contact a "
        "veterinarian or an animal poison-control line immediately — don't "
        "wait for symptoms to appear, and don't try a home remedy in the "
        "meantime."
    ),
}

VET_ADVICE: dict[str, str] = {
    "emergency": (
        "Go to a veterinarian or emergency animal clinic now; do not wait to "
        "see whether this improves."
    ),
    "urgent": "Contact a veterinarian today and follow their advice.",
    "routine": "Arrange a routine veterinary visit in the next few days.",
    "home_care": (
        "Monitor closely at home; contact a vet if symptoms persist, worsen, "
        "or anything changes."
    ),
}


@dataclass(frozen=True)
class EvidenceFloor:
    urgency: str
    basis: str


def higher_urgency(left: str, right: str) -> str:
    return left if URGENCY_RANK[left] >= URGENCY_RANK[right] else right


def evidence_floor(result: ExtractionResult) -> EvidenceFloor:
    spans = [
        Span(
            text=symptom.text,
            start=symptom.start,
            end=symptom.end,
            symptom_label=symptom.symptom_label,
            body_system=symptom.body_system,
            severity=symptom.severity,
            duration_value=symptom.duration_value,
            duration_unit=symptom.duration_unit,
            behavior_modifier=symptom.behavior_modifier,
            appetite_modifier=symptom.appetite_modifier,
            owner_style="owner",
            annotation_source="extracted",
        )
        for symptom in result.active_symptoms
    ]
    urgency, basis = derive_urgency(spans)
    return EvidenceFloor(urgency=urgency, basis=basis)


def red_flag_basis(red_flag_ids: tuple[str, ...]) -> str | None:
    for flag_id in red_flag_ids:
        if flag_id in RED_FLAG_CATEGORIES:
            return f"red_flag:{flag_id}"
    return None


def disclaimers_for(red_flag_ids: tuple[str, ...], uncertain: bool) -> tuple[str, ...]:
    disclaimers = [DISCLAIMERS["standard"]]
    if "RF-005" in red_flag_ids:
        disclaimers.append(DISCLAIMERS["toxin_exposure"])
    elif red_flag_ids:
        disclaimers.append(DISCLAIMERS["emergency"])
    if uncertain:
        disclaimers.append(DISCLAIMERS["uncertainty"])
    return tuple(disclaimers)
