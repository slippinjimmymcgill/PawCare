"""Small multinomial Naive Bayes urgency classifier for P1-AI-005.

Task: P1-AI-005.

Red-flag cases are handled by deterministic rules before this model is
consulted, so fitting excludes them. That keeps the emergency class from
polluting non-emergency priors and makes red-flag precedence auditable.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.services.urgency_triage.rules import URGENCY_LEVELS

_MODEL_TYPE = "multinomial_naive_bayes_urgency"
_MODEL_VERSION = 1


@dataclass(frozen=True)
class UrgencyPrediction:
    urgency: str
    confidence: float
    scores: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"urgency": self.urgency, "confidence": round(self.confidence, 6), "scores": self.scores}


@dataclass
class UrgencyClassifier:
    class_counts: dict[str, int]
    feature_counts: dict[str, dict[str, int]]
    vocabulary_size: int
    alpha: float
    examples_seen: int
    model_type: str = _MODEL_TYPE
    model_version: int = _MODEL_VERSION

    @property
    def classes(self) -> tuple[str, ...]:
        return tuple(level for level in URGENCY_LEVELS if level in self.class_counts)

    def predict(self, features: Iterable[str]) -> UrgencyPrediction:
        if not self.class_counts:
            raise ValueError("model has no trained classes")
        if not self.classes:
            raise ValueError("model has no recognised urgency levels")
        tokens = tuple(features)
        log_scores: dict[str, float] = {}
        total_assignments = sum(self.class_counts.values())
        denominator = total_assignments + len(self.classes) * self.alpha
        for urgency in self.classes:
            score = math.log((self.class_counts[urgency] + self.alpha) / denominator)
            feature_denominator = self.class_counts[urgency] + self.alpha * self.vocabulary_size
            counts = self.feature_counts.get(urgency, {})
            score += sum(math.log((counts.get(feature, 0) + self.alpha) / feature_denominator) for feature in tokens)
            log_scores[urgency] = score
        maximum = max(log_scores.values())
        exponentials = {urgency: math.exp(score - maximum) for urgency, score in log_scores.items()}
        total = sum(exponentials.values())
        scores = {urgency: value / total for urgency, value in exponentials.items()}
        best = max(scores, key=scores.get)
        return UrgencyPrediction(urgency=best, confidence=scores[best], scores=scores)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_type": self.model_type,
            "model_version": self.model_version,
            "class_counts": dict(self.class_counts),
            "feature_counts": {urgency: dict(counts) for urgency, counts in self.feature_counts.items()},
            "vocabulary_size": self.vocabulary_size,
            "alpha": self.alpha,
            "examples_seen": self.examples_seen,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> UrgencyClassifier:
        if data.get("model_type") != _MODEL_TYPE:
            raise ValueError(f"unsupported model_type: {data.get('model_type')!r}")
        if data.get("model_version") != _MODEL_VERSION:
            raise ValueError(f"unsupported model_version: {data.get('model_version')!r}")
        if not isinstance(data.get("class_counts"), dict) or not data["class_counts"]:
            raise ValueError("class_counts must be a non-empty dict")
        if any(level not in URGENCY_LEVELS for level in data["class_counts"]):
            raise ValueError("class_counts contains an unsupported urgency level")
        alpha = float(data.get("alpha", 0.0))
        if alpha <= 0:
            raise ValueError("alpha must be greater than zero")
        return cls(
            class_counts={level: int(count) for level, count in data["class_counts"].items()},
            feature_counts={
                level: {feature: int(count) for feature, count in counts.items()}
                for level, counts in data.get("feature_counts", {}).items()
            },
            vocabulary_size=int(data.get("vocabulary_size", 0)),
            alpha=alpha,
            examples_seen=int(data.get("examples_seen", 0)),
        )


def train_urgency_classifier(
    labelled_features: Iterable[tuple[tuple[str, ...], str]],
    *,
    alpha: float = 1.0,
) -> UrgencyClassifier:
    if alpha <= 0:
        raise ValueError("alpha must be greater than zero")
    vocabulary: set[str] = set()
    feature_counts: dict[str, Counter[str]] = defaultdict(Counter)
    class_counts: Counter[str] = Counter()
    examples = 0
    for features, urgency in labelled_features:
        if urgency not in URGENCY_LEVELS:
            raise ValueError(f"unsupported urgency: {urgency!r}")
        features = tuple(features)
        vocabulary.update(features)
        class_counts[urgency] += 1
        feature_counts[urgency].update(features)
        examples += 1
    if examples == 0:
        raise ValueError("no training examples after red-flag cases were excluded")
    return UrgencyClassifier(
        class_counts=dict(class_counts),
        feature_counts={urgency: dict(counts) for urgency, counts in feature_counts.items()},
        vocabulary_size=len(vocabulary),
        alpha=alpha,
        examples_seen=examples,
    )


def save_json(payload: dict[str, Any], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_model(path: str | Path) -> UrgencyClassifier:
    return UrgencyClassifier.from_dict(load_json(path))
