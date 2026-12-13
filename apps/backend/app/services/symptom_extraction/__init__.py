"""PawCare — symptom NER and normalization baseline.

Task: P1-AI-003 (Sprint Block 5–6). Trace: requirements.md FR-04.

Consumes the P1-AI-002 taxonomy/lexicons and turns owner-written free text into
canonical symptom evidence with offsets, modifiers, uncertainty/negation flags,
and red-flag IDs. Condition classification and urgency triage are downstream
tasks (P1-AI-004/P1-AI-005) and deliberately not implemented here.
"""

from app.services.symptom_extraction.gazetteer import GAZETTEER, GazetteerEntry
from app.services.symptom_extraction.ner import EntityMatch, extract_matches
from app.services.symptom_extraction.normalization import NormalizedText, normalize_text
from app.services.symptom_extraction.pipeline import (
    ExtractedSymptom,
    ExtractionResult,
    StructuredInputs,
    SymptomExtractionError,
    evaluate_extraction,
    extract_symptoms,
)

__all__ = [
    "GAZETTEER",
    "EntityMatch",
    "ExtractedSymptom",
    "ExtractionResult",
    "GazetteerEntry",
    "NormalizedText",
    "StructuredInputs",
    "SymptomExtractionError",
    "evaluate_extraction",
    "extract_matches",
    "extract_symptoms",
    "normalize_text",
]
