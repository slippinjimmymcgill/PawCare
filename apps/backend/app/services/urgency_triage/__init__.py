"""PawCare — rule-augmented urgency triage baseline.

Task: P1-AI-005 (Sprint Block 5–6). Trace: FR-05, FR-08.

The classifier proposes a triage level, deterministic evidence rules raise the
floor, and P0-RAG-001 red flags always win. P2-RAG-004 owns the formal Safety
Layer engine that will enforce output constraints for user-facing responses.
"""

from app.services.urgency_triage.features import build_triage_features, duration_bucket
from app.services.urgency_triage.model import (
    UrgencyClassifier,
    UrgencyPrediction,
    load_json,
    load_model,
    save_json,
    train_urgency_classifier,
)
from app.services.urgency_triage.pipeline import (
    DEFAULT_EVAL_SPLITS,
    DEFAULT_TRAIN_SPLITS,
    TriageResult,
    assess_triage,
    evaluate_triage,
    train_urgency_triage,
)
from app.services.urgency_triage.rules import (
    DISCLAIMERS,
    LOW_CONFIDENCE_THRESHOLD,
    RED_FLAG_CATEGORIES,
    URGENCY_LEVELS,
)

__all__ = [
    "DEFAULT_EVAL_SPLITS",
    "DEFAULT_TRAIN_SPLITS",
    "DISCLAIMERS",
    "LOW_CONFIDENCE_THRESHOLD",
    "RED_FLAG_CATEGORIES",
    "URGENCY_LEVELS",
    "TriageResult",
    "UrgencyClassifier",
    "UrgencyPrediction",
    "assess_triage",
    "build_triage_features",
    "duration_bucket",
    "evaluate_triage",
    "load_json",
    "load_model",
    "save_json",
    "train_urgency_classifier",
    "train_urgency_triage",
]
