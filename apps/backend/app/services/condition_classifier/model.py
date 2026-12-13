"""Multinomial Naive Bayes condition ranking model.

Task: P1-AI-004. Trace: requirements.md FR-05.

A deliberately small, dependency-free baseline: each P1-AI-002 example
contributes its extracted symptom features to every labelled concern, and
prediction ranks all condition concepts by smoothed log-likelihood. Confidence
is a softmax over those scores, not a calibrated clinical probability.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from app.services.condition_classifier.features import build_features
from app.services.symptom_dataset.taxonomy import CONDITION_BY_ID
from app.services.symptom_extraction.pipeline import ExtractionResult


@dataclass(frozen=True)
class ConditionPrediction:
    condition_id: str
    label: str
    body_system: str
    rank: int
    confidence: float
    score: float
    supporting_symptoms: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "condition_id": self.condition_id,
            "label": self.label,
            "body_system": self.body_system,
            "rank": self.rank,
            "confidence": self.confidence,
            "score": self.score,
            "supporting_symptoms": list(self.supporting_symptoms),
        }


@dataclass
class ConditionClassifier:
    condition_ids: tuple[str, ...]
    class_counts: dict[str, int]
    feature_counts: dict[str, dict[str, int]]
    vocabulary_size: int
    examples_seen: int
    alpha: float

    def _scores(self, features: tuple[str, ...]) -> dict[str, float]:
        scores: dict[str, float] = {}
        condition_count = len(self.condition_ids)
        total_assignments = sum(self.class_counts.values())
        for condition_id in self.condition_ids:
            class_count = self.class_counts.get(condition_id, 0)
            score = math.log(
                (class_count + self.alpha)
                / (total_assignments + self.alpha * condition_count)
            )
            denominator = class_count + self.alpha * self.vocabulary_size
            counts = self.feature_counts.get(condition_id, {})
            for feature in features:
                score += math.log((counts.get(feature, 0) + self.alpha) / denominator)
            scores[condition_id] = score
        return scores

    def predict(self, result: ExtractionResult, top_k: int = 3) -> list[ConditionPrediction]:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        features = build_features(result)
        scores = self._scores(features)
        max_score = max(scores.values())
        exponentials = {
            condition_id: math.exp(score - max_score) for condition_id, score in scores.items()
        }
        total = sum(exponentials.values())
        ordered = sorted(
            self.condition_ids,
            key=lambda condition_id: (
                -scores[condition_id],
                -exponentials[condition_id],
                condition_id,
            ),
        )
        supporting = tuple(
            sorted({symptom.symptom_label for symptom in result.active_symptoms})
        )
        predictions: list[ConditionPrediction] = []
        for rank, condition_id in enumerate(ordered[:top_k], start=1):
            concept = CONDITION_BY_ID[condition_id]
            predictions.append(
                ConditionPrediction(
                    condition_id=condition_id,
                    label=concept.label,
                    body_system=concept.body_system,
                    rank=rank,
                    confidence=round(exponentials[condition_id] / total, 6),
                    score=round(scores[condition_id], 6),
                    supporting_symptoms=supporting,
                )
            )
        return predictions

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_type": "multinomial_naive_bayes",
            "condition_ids": list(self.condition_ids),
            "class_counts": dict(sorted(self.class_counts.items())),
            "feature_counts": {
                condition_id: dict(sorted(features.items()))
                for condition_id, features in sorted(self.feature_counts.items())
            },
            "vocabulary_size": self.vocabulary_size,
            "examples_seen": self.examples_seen,
            "alpha": self.alpha,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ConditionClassifier:
        if payload.get("model_type") != "multinomial_naive_bayes":
            raise ValueError("unsupported model_type in classifier artifact")
        condition_ids = tuple(payload["condition_ids"])
        if not condition_ids:
            raise ValueError("classifier artifact has no condition IDs")
        return cls(
            condition_ids=condition_ids,
            class_counts={key: int(value) for key, value in payload["class_counts"].items()},
            feature_counts={
                condition_id: {feature: int(count) for feature, count in features.items()}
                for condition_id, features in payload["feature_counts"].items()
            },
            vocabulary_size=int(payload["vocabulary_size"]),
            examples_seen=int(payload["examples_seen"]),
            alpha=float(payload["alpha"]),
        )
