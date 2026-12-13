"""Feature construction for the P1-AI-005 urgency triage baseline.

Task: P1-AI-005.

Unlike the condition classifier, triage needs modifiers: severity, duration,
behaviour, appetite, and uncertainty are exactly the evidence the safety rule
set's over-referral policy cares about.
"""

from __future__ import annotations

from app.services.symptom_extraction.pipeline import ExtractionResult


def duration_bucket(value: int | None, unit: str) -> str | None:
    if value is None or unit == "unknown":
        return None
    if unit == "weeks" and value >= 1:
        return "persistent"
    if unit == "days" and value >= 3:
        return "persistent"
    return "short"


def build_triage_features(result: ExtractionResult) -> tuple[str, ...]:
    features: set[str] = {f"species:{result.species}"}
    active = result.active_symptoms
    for symptom in active:
        features.add(f"sym:{symptom.symptom_label}")
        features.add(f"sev:{symptom.severity}")
        if bucket := duration_bucket(symptom.duration_value, symptom.duration_unit):
            features.add(f"dur:{bucket}")
        if symptom.behavior_modifier:
            features.add(f"beh:{symptom.behavior_modifier}")
        if symptom.appetite_modifier:
            features.add(f"app:{symptom.appetite_modifier}")
        if symptom.uncertain:
            features.add("uncertain")
    if not active:
        features.add("no_active_symptoms")
    return tuple(sorted(features))
