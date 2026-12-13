"""Feature construction for the P1-AI-004 condition classifier baseline.

Task: P1-AI-004. Trace: requirements.md FR-05.

Features are deliberately limited to canonical symptom evidence from P1-AI-003
plus species. Modifier/duration evidence is reserved for the P1-AI-005 triage
baseline so the two models consume distinct, auditable slices of the same
extraction result.
"""

from __future__ import annotations

from app.services.symptom_extraction.pipeline import ExtractionResult


def build_features(result: ExtractionResult) -> tuple[str, ...]:
    features = {f"species:{result.species}"}
    active = result.active_symptoms
    for symptom in active:
        features.add(f"sym:{symptom.symptom_label}")
        if symptom.red_flag_id:
            features.add(f"rf:{symptom.red_flag_id}")
    if not active:
        features.add("no_active_symptoms")
    return tuple(sorted(features))
