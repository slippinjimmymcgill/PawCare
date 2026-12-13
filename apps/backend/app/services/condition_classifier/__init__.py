"""PawCare — symptom-to-condition classifier baseline.

Task: P1-AI-004 (Sprint Block 5–6). Trace: requirements.md FR-05.

Consumes P1-AI-003 symptom evidence and produces ranked, potentially relevant
conditions with confidence indicators. Urgency/triage remains P1-AI-005; this
package deliberately does not emit an emergency/urgent/routine decision.
"""

from app.services.condition_classifier.features import build_features
from app.services.condition_classifier.model import (
    ConditionClassifier,
    ConditionPrediction,
)
from app.services.condition_classifier.pipeline import (
    DEFAULT_EVAL_SPLITS,
    DEFAULT_TRAIN_SPLITS,
    classify,
    evaluate_classifier,
    load_json,
    load_model,
    save_json,
    train_classifier,
)

__all__ = [
    "DEFAULT_EVAL_SPLITS",
    "DEFAULT_TRAIN_SPLITS",
    "ConditionClassifier",
    "ConditionPrediction",
    "build_features",
    "classify",
    "evaluate_classifier",
    "load_json",
    "load_model",
    "save_json",
    "train_classifier",
]
