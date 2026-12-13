"""Training, evaluation, and artifact helpers for P1-AI-004.

Task: P1-AI-004. Trace: requirements.md FR-05.

The final model is fit on the training/validation slices and evaluated on the
test plus frozen held-out slices. Held-out examples are never used for fitting.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from app.services.condition_classifier.features import build_features
from app.services.condition_classifier.model import (
    ConditionClassifier,
    ConditionPrediction,
)
from app.services.symptom_dataset.taxonomy import CONDITION_BY_ID, Example
from app.services.symptom_extraction.pipeline import extract_symptoms

DEFAULT_TRAIN_SPLITS = ("train", "validation")
DEFAULT_EVAL_SPLITS = ("test", "held_out")


def train_classifier(
    examples: Iterable[Example],
    *,
    alpha: float = 1.0,
    train_splits: tuple[str, ...] = DEFAULT_TRAIN_SPLITS,
) -> ConditionClassifier:
    """Fit the baseline model on examples from ``train_splits``."""
    if alpha <= 0:
        raise ValueError("alpha must be greater than zero")
    training = [example for example in examples if example.split in train_splits]
    if not training:
        raise ValueError(f"no training examples in splits {train_splits}")

    vocabulary: set[str] = set()
    class_counts: dict[str, int] = {condition_id: 0 for condition_id in CONDITION_BY_ID}
    feature_counts: dict[str, dict[str, int]] = {
        condition_id: {} for condition_id in CONDITION_BY_ID
    }
    for example in training:
        features = build_features(extract_symptoms(example.text, example.species))
        vocabulary.update(features)
        for condition_id in example.concern_tags:
            if condition_id not in class_counts:
                raise ValueError(f"unknown concern tag {condition_id!r} in {example.example_id}")
            class_counts[condition_id] += 1
            for feature in features:
                counts = feature_counts[condition_id]
                counts[feature] = counts.get(feature, 0) + 1

    return ConditionClassifier(
        condition_ids=tuple(CONDITION_BY_ID),
        class_counts=class_counts,
        feature_counts=feature_counts,
        vocabulary_size=len(vocabulary),
        examples_seen=len(training),
        alpha=alpha,
    )


def classify(
    model: ConditionClassifier,
    text: str,
    species: str = "dog",
    *,
    top_k: int = 3,
) -> list[ConditionPrediction]:
    """Convenience path from a free-text submission to ranked concerns."""
    return model.predict(extract_symptoms(text, species), top_k=top_k)


def evaluate_classifier(
    model: ConditionClassifier,
    examples: Iterable[Example],
    *,
    top_k: int = 3,
) -> dict[str, Any]:
    """Measure top-k ranking accuracy and micro precision/recall/F1."""
    examples = list(examples)
    any_hit = top1_hit = exact_match = 0
    true_positive = false_positive = false_negative = 0
    confidence_total = 0.0
    mismatches: list[dict[str, Any]] = []
    for example in examples:
        predictions = classify(model, example.text, example.species, top_k=top_k)
        predicted = {prediction.condition_id for prediction in predictions}
        expected = set(example.concern_tags)
        any_hit += bool(predicted & expected)
        top1_hit += bool(predictions and predictions[0].condition_id in expected)
        exact_match += predicted == expected
        true_positive += len(predicted & expected)
        false_positive += len(predicted - expected)
        false_negative += len(expected - predicted)
        if predictions:
            confidence_total += predictions[0].confidence
        if not (predicted & expected) and len(mismatches) < 10:
            mismatches.append(
                {
                    "example_id": example.example_id,
                    "expected": sorted(expected),
                    "predicted": sorted(predicted),
                }
            )

    count = len(examples)
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "examples_evaluated": count,
        "top_k": top_k,
        "top_k_accuracy": round(any_hit / count, 4) if count else 0.0,
        "top1_accuracy": round(top1_hit / count, 4) if count else 0.0,
        "exact_set_match": round(exact_match / count, 4) if count else 0.0,
        "micro_precision": round(precision, 4),
        "micro_recall": round(recall, 4),
        "micro_f1": round(f1, 4),
        "mean_top1_confidence": round(confidence_total / count, 6) if count else 0.0,
        "mismatches": mismatches,
    }


def save_json(payload: dict[str, Any], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_model(path: str | Path) -> ConditionClassifier:
    return ConditionClassifier.from_dict(load_json(path))
