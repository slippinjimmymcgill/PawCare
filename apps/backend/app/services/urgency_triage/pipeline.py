"""Training, assessment, and evaluation for the P1-AI-005 triage baseline.

Task: P1-AI-005.

The classifier proposes a level; deterministic evidence rules raise the floor;
red-flag rules overwrite both. Nothing here is a substitute for the formal
Safety Layer in P2-RAG-004.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from app.services.condition_classifier.model import ConditionPrediction
from app.services.symptom_dataset.taxonomy import Example
from app.services.symptom_extraction.pipeline import ExtractionResult, extract_symptoms
from app.services.urgency_triage.features import build_triage_features
from app.services.urgency_triage.model import (
    UrgencyClassifier,
    load_json,
    load_model,
    save_json,
    train_urgency_classifier,
)
from app.services.urgency_triage.rules import (
    LOW_CONFIDENCE_THRESHOLD,
    URGENCY_RANK,
    VET_ADVICE,
    disclaimers_for,
    evidence_floor,
    higher_urgency,
    red_flag_basis,
)

DEFAULT_TRAIN_SPLITS: tuple[str, ...] = ("train", "validation")
DEFAULT_EVAL_SPLITS: tuple[str, ...] = ("test", "held_out")


@dataclass(frozen=True)
class TriageResult:
    urgency: str
    confidence: float
    basis: str
    model_urgency: str
    red_flag_ids: tuple[str, ...]
    uncertainty: bool
    uncertainty_statement: str | None
    disclaimers: tuple[str, ...]
    when_to_see_vet: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def train_urgency_triage(
    examples: Iterable[Example],
    *,
    alpha: float = 1.0,
    train_splits: Sequence[str] = DEFAULT_TRAIN_SPLITS,
) -> UrgencyClassifier:
    labelled: list[tuple[tuple[str, ...], str]] = []
    for example in examples:
        if example.split not in train_splits:
            continue
        if example.red_flag_ids or example.urgency == "emergency":
            continue
        result = extract_symptoms(example.text, example.species)
        labelled.append((build_triage_features(result), example.urgency))
    return train_urgency_classifier(labelled, alpha=alpha)


def assess_triage(
    model: UrgencyClassifier,
    result: ExtractionResult,
    concerns: Sequence[ConditionPrediction] | None = None,
) -> TriageResult:
    prediction = model.predict(build_triage_features(result))
    floor = evidence_floor(result)
    flags = tuple(result.red_flag_ids)
    override = red_flag_basis(flags)

    if override:
        return TriageResult(
            urgency="emergency",
            confidence=1.0,
            basis=override,
            model_urgency=prediction.urgency,
            red_flag_ids=flags,
            uncertainty=False,
            uncertainty_statement=None,
            disclaimers=disclaimers_for(flags, uncertain=False),
            when_to_see_vet=VET_ADVICE["emergency"],
        )

    urgency = higher_urgency(prediction.urgency, floor.urgency)
    if urgency == "emergency":
        urgency = "urgent"
    basis = (
        f"classifier:{prediction.urgency}"
        if URGENCY_RANK[prediction.urgency] >= URGENCY_RANK[floor.urgency]
        else f"rule:{floor.basis}"
    )

    insufficient = bool(concerns) and concerns[0].condition_id == "insufficient_information"
    uncertain = (
        prediction.confidence < LOW_CONFIDENCE_THRESHOLD
        or not result.active_symptoms
        or insufficient
        or any(symptom.uncertain for symptom in result.active_symptoms)
    )
    if uncertain:
        urgency = higher_urgency(urgency, "routine")
        basis += ";low_confidence"

    return TriageResult(
        urgency=urgency,
        confidence=prediction.confidence,
        basis=basis,
        model_urgency=prediction.urgency,
        red_flag_ids=flags,
        uncertainty=uncertain,
        uncertainty_statement=(
            "I'm not confident enough to narrow this down; a vet visit is the safer choice."
            if uncertain
            else None
        ),
        disclaimers=disclaimers_for(flags, uncertain=uncertain),
        when_to_see_vet=VET_ADVICE[urgency],
    )


def evaluate_triage(model: UrgencyClassifier, examples: Iterable[Example]) -> dict[str, Any]:
    examples = list(examples)
    confusion: Counter[tuple[str, str]] = Counter()
    emergency_expected = emergency_found = correct = 0
    for example in examples:
        result = extract_symptoms(example.text, example.species)
        predicted = assess_triage(model, result).urgency
        confusion[(example.urgency, predicted)] += 1
        correct += predicted == example.urgency
        if example.urgency == "emergency":
            emergency_expected += 1
            emergency_found += predicted == "emergency"
    return {
        "examples_evaluated": len(examples),
        "accuracy": round(correct / len(examples), 4) if examples else 0.0,
        "emergency_recall": (
            round(emergency_found / emergency_expected, 4) if emergency_expected else 1.0
        ),
        "emergency_expected": emergency_expected,
        "confusion": {f"{expected}->{actual}": count for (expected, actual), count in sorted(confusion.items())},
    }


__all__ = [
    "DEFAULT_EVAL_SPLITS",
    "DEFAULT_TRAIN_SPLITS",
    "TriageResult",
    "assess_triage",
    "evaluate_triage",
    "load_json",
    "load_model",
    "save_json",
    "train_urgency_triage",
]
