"""PawCare — Assessment orchestrator (C-05).

Trace: FR-04, FR-05, FR-06, FR-08; SDS §4.2, §4.3, §5.3.

Runs the two baseline model artefacts and the deterministic triage rules in a
single, fail-safe call. The models are loaded once and cached. Knowledge-base
sources are best-effort: a retrieval failure never withholds safety guidance.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.symptom_assessment import AssessmentCreate
from app.services.condition_classifier.model import ConditionClassifier, ConditionPrediction
from app.services.condition_classifier.pipeline import load_model as load_condition_model
from app.services.knowledge_base.embeddings import build_embedding_provider
from app.services.knowledge_base.indexer import semantic_search
from app.services.symptom_extraction.pipeline import StructuredInputs, extract_symptoms
from app.services.urgency_triage.model import UrgencyClassifier
from app.services.urgency_triage.pipeline import assess_triage, load_model as load_triage_model
from app.services.urgency_triage.rules import DISCLAIMERS

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parents[1]
CONDITION_MODEL_PATH = REPO_ROOT / "data" / "condition_classifier" / "baseline" / "model.json"
TRIAGE_MODEL_PATH = REPO_ROOT / "data" / "urgency_triage" / "baseline" / "model.json"

# Safety Rule Set v1 (docs/design/safety/safety-rules-v1.yaml, meta.version = 1).
# Stored with every assessment so a later rule change can be audited (DR-07).
RULE_SET_VERSION = "1.0"
TOP_CONCERNS = 3
KB_SOURCE_LIMIT = 3


class AssessmentArtifactError(RuntimeError):
    """Raised when a required offline model artefact is missing or invalid."""


@dataclass(frozen=True)
class AssessmentModels:
    condition: ConditionClassifier
    triage: UrgencyClassifier


@lru_cache(maxsize=1)
def load_assessment_models() -> AssessmentModels:
    """Load and cache the two artefacts. Fail fast with an actionable message."""
    for path in (CONDITION_MODEL_PATH, TRIAGE_MODEL_PATH):
        if not path.is_file():
            raise AssessmentArtifactError(
                f"Assessment model artefact is missing: {path}. "
                "Run the P1-AI training scripts before starting the API."
            )
    try:
        return AssessmentModels(
            condition=load_condition_model(CONDITION_MODEL_PATH),
            triage=load_triage_model(TRIAGE_MODEL_PATH),
        )
    except Exception as exc:  # pragma: no cover - depends on corrupted files
        raise AssessmentArtifactError(f"Unable to load assessment artefacts: {exc}") from exc


def warm_up() -> None:
    """Eagerly validate artefacts at application start (SDS WP1)."""
    load_assessment_models()


def _structured_from_payload(payload: AssessmentCreate) -> StructuredInputs | None:
    if payload.structured is None:
        return None
    duration = payload.structured.duration
    return StructuredInputs(
        duration_value=duration.value if duration else None,
        duration_unit=duration.unit if duration else "unknown",
        severity=payload.structured.severity,
        appetite=payload.structured.appetite,
        behavior=payload.structured.behavior,
    )


def _concerns_to_dict(predictions: Sequence[ConditionPrediction]) -> list[dict[str, Any]]:
    return [
        {
            "condition_id": prediction.condition_id,
            "label": prediction.label,
            "body_system": prediction.body_system,
            "rank": prediction.rank,
            "confidence": prediction.confidence,
            "score": prediction.score,
            "supporting_symptoms": list(prediction.supporting_symptoms),
        }
        for prediction in predictions
    ]


def _kb_sources(
    db: Session | None,
    query: str,
    concerns: Sequence[dict[str, Any]],
    species: str,
) -> list[dict[str, Any]]:
    """Best-effort citation snapshot for the result screen.

    This is intentionally outside the safety path: retrieval is an enhancement,
    not a precondition for showing urgency and veterinary guidance.
    """
    if db is None:
        return []
    concern_text = " ".join(str(concern.get("label", "")) for concern in concerns)
    query_text = " ".join(part for part in (query, concern_text) if part).strip()
    if not query_text:
        return []
    try:
        hits = semantic_search(
            db,
            query_text,
            build_embedding_provider(get_settings()),
            top_k=KB_SOURCE_LIMIT,
            species=species,
        )
    except Exception:
        logger.warning("KB source lookup failed for an assessment; continuing without sources")
        return []

    sources: list[dict[str, Any]] = []
    for n, hit in enumerate(hits, start=1):
        chunk = hit.chunk
        sources.append(
            {
                "n": n,
                "title": chunk.source_title,
                "author": chunk.author,
                "license": chunk.license,
                "citation": chunk.citation_text,
                "url": chunk.source_url,
                "text": chunk.chunk_text[:600],
                "score": round(hit.score, 6),
            }
        )
    return sources


def safe_assessment(text: str) -> dict[str, Any]:
    """Fail-safe result when a model or rule raises (never a partial result)."""
    return {
        "id": str(uuid4()),
        "saved": False,
        "input_text": text,
        "urgency": "urgent",
        "basis": "safe_fallback",
        "model_urgency": "urgent",
        "confidence": 0.0,
        "concerns": [
            {
                "condition_id": "insufficient_information",
                "label": "Insufficient information",
                "body_system": "unknown",
                "rank": 1,
                "confidence": 0.0,
                "score": None,
                "supporting_symptoms": [],
            }
        ],
        "red_flag_ids": [],
        "uncertainty": True,
        "uncertainty_statement": (
            "The assessment service could not analyse this description reliably."
        ),
        "disclaimers": [DISCLAIMERS["standard"], DISCLAIMERS["uncertainty"]],
        "when_to_see_vet": (
            "Contact a veterinarian today and follow their advice; do not rely on "
            "this result to manage the symptoms at home."
        ),
        "rule_set_version": RULE_SET_VERSION,
        "sources": [],
        "notice": (
            "The assessment service could not complete its analysis. This is a "
            "conservative safety result, not a finding about your pet."
        ),
        "extracted_symptoms": [],
        "structured_inputs": None,
    }


def run_assessment(payload: AssessmentCreate, species: str, db: Session | None = None) -> dict[str, Any]:
    """Compose one complete assessment result from the existing services."""
    try:
        models = load_assessment_models()
        extraction = extract_symptoms(payload.text, species, _structured_from_payload(payload))
        concerns = models.condition.predict(extraction, top_k=TOP_CONCERNS)
        triage = assess_triage(models.triage, extraction, concerns)
        concern_dicts = _concerns_to_dict(concerns)
        sources = _kb_sources(db, payload.text, concern_dicts, species)
    except Exception:
        logger.exception("Assessment pipeline failed; returning the fail-safe result")
        return safe_assessment(payload.text)

    return {
        "id": str(uuid4()),
        "saved": False,
        "input_text": payload.text,
        "urgency": triage.urgency,
        "basis": triage.basis,
        "model_urgency": triage.model_urgency,
        "confidence": triage.confidence,
        "concerns": concern_dicts,
        "red_flag_ids": list(triage.red_flag_ids),
        "uncertainty": triage.uncertainty,
        "uncertainty_statement": triage.uncertainty_statement,
        "disclaimers": list(triage.disclaimers),
        "when_to_see_vet": triage.when_to_see_vet,
        "rule_set_version": RULE_SET_VERSION,
        "sources": sources,
        "notice": None,
        "extracted_symptoms": list(extraction.to_dict()["symptoms"]),
        "structured_inputs": (
            payload.structured.model_dump(exclude_none=True)
            if payload.structured is not None
            else None
        ),
        "created_at": datetime.now(UTC),
    }
