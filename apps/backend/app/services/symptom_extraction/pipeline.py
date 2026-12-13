"""End-to-end symptom extraction pipeline for free-text submissions.

Task: P1-AI-003. Trace: requirements.md FR-04.

Normalizes owner text, runs the gazetteer/fuzzy NER pass, attaches the same
modifiers the P1-AI-002 annotation guideline defines, and exposes an optional
structured-input contract. Triage/condition prediction stay downstream in
P1-AI-004/P1-AI-005; this module only produces symptom evidence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

from app.services.symptom_dataset.annotator import parse_duration
from app.services.symptom_dataset.taxonomy import (
    APPETITE_PHRASES,
    BEHAVIOR_PHRASES,
    DURATION_UNITS,
    SEVERITIES,
    SEVERITY_PHRASES,
    SPECIES,
    SYMPTOM_BY_ID,
    Example,
)
from app.services.symptom_extraction.gazetteer import GAZETTEER
from app.services.symptom_extraction.ner import extract_matches
from app.services.symptom_extraction.normalization import normalize_text

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_TOKEN_RE = re.compile(r"\S+")
_NEGATION_CUES = {
    "no",
    "not",
    "never",
    "without",
    "isn't",
    "wasn't",
    "aren't",
    "weren't",
    "doesn't",
    "didn't",
    "don't",
    "hasn't",
    "haven't",
    "hadn't",
    "can't",
    "cannot",
    "couldn't",
    "won't",
    "wouldn't",
}
_UNCERTAINTY_CUES = {
    "maybe",
    "perhaps",
    "possibly",
    "probably",
    "might",
    "seems",
    "seem",
    "unsure",
    "guess",
    "think",
}
_NEGATED_SYMPTOM_PHRASES = {
    entry.phrase for entry in GAZETTEER if entry.phrase.split()[0] in {"no", "not", "won't"}
}
_APPETITE_VALUES = {value for _, value in APPETITE_PHRASES}
_BEHAVIOR_VALUES = {value for _, value in BEHAVIOR_PHRASES}


class SymptomExtractionError(ValueError):
    """Raised for an invalid submission to the extraction pipeline."""


@dataclass
class StructuredInputs:
    duration_value: int | None = None
    duration_unit: str = "unknown"
    severity: str | None = None
    appetite: str | None = None
    behavior: str | None = None

    def is_empty(self) -> bool:
        return not any(
            (
                self.duration_value is not None,
                self.duration_unit != "unknown",
                self.severity is not None,
                self.appetite is not None,
                self.behavior is not None,
            )
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExtractedSymptom:
    text: str
    normalized_text: str
    start: int
    end: int
    symptom_label: str
    canonical_label: str
    body_system: str
    severity: str
    duration_value: int | None
    duration_unit: str
    behavior_modifier: str | None
    appetite_modifier: str | None
    red_flag_id: str | None
    match_type: str
    confidence: float
    negated: bool
    uncertain: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExtractionResult:
    original_text: str
    normalized_text: str
    species: str
    symptoms: list[ExtractedSymptom]
    red_flag_ids: list[str] = field(default_factory=list)
    structured: StructuredInputs | None = None

    @property
    def active_symptoms(self) -> list[ExtractedSymptom]:
        return [symptom for symptom in self.symptoms if not symptom.negated]

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_text": self.original_text,
            "normalized_text": self.normalized_text,
            "species": self.species,
            "symptoms": [symptom.to_dict() for symptom in self.symptoms],
            "red_flag_ids": self.red_flag_ids,
            "structured": self.structured.to_dict() if self.structured else None,
        }


def _validate_structured(structured: StructuredInputs) -> None:
    if structured.duration_value is not None and structured.duration_value < 0:
        raise SymptomExtractionError("duration_value must be zero or greater")
    if structured.duration_unit not in DURATION_UNITS:
        raise SymptomExtractionError(f"unsupported duration_unit: {structured.duration_unit!r}")
    if structured.severity is not None and structured.severity not in SEVERITIES:
        raise SymptomExtractionError(f"unsupported severity: {structured.severity!r}")
    if structured.appetite is not None and structured.appetite not in _APPETITE_VALUES:
        raise SymptomExtractionError(f"unsupported appetite value: {structured.appetite!r}")
    if structured.behavior is not None and structured.behavior not in _BEHAVIOR_VALUES:
        raise SymptomExtractionError(f"unsupported behavior value: {structured.behavior!r}")


def _sentence_bounds(text: str, start: int, end: int) -> tuple[str, int]:
    offset = 0
    for sentence in _SENTENCE_SPLIT_RE.split(text):
        sentence_start = offset
        sentence_end = offset + len(sentence)
        if sentence_start <= start and end <= sentence_end:
            return sentence, sentence_start
        offset = sentence_end + 1
    return text, 0


def _find_phrase(sentence: str, phrases: tuple[tuple[str, str], ...]) -> str | None:
    lowered = sentence.lower()
    for phrase, value in sorted(phrases, key=lambda item: -len(item[0])):
        if re.search(rf"\b{re.escape(phrase)}\b", lowered):
            return value
    return None


def _tokens(sentence: str) -> list[tuple[str, int, int]]:
    return [
        (token.group().strip("!.?"), token.start(), token.end())
        for token in _TOKEN_RE.finditer(sentence)
    ]


def _is_negated(sentence: str, sentence_start: int, match_start: int, matched_phrase: str) -> bool:
    if matched_phrase in _NEGATED_SYMPTOM_PHRASES:
        return False
    prefix = [
        value
        for value, _, token_end in _tokens(sentence)
        if token_end <= match_start - sentence_start
    ]
    return any(value.lower() in _NEGATION_CUES for value in prefix[-3:])


def _is_uncertain(sentence: str) -> bool:
    return any(value.lower() in _UNCERTAINTY_CUES for value, _, _ in _tokens(sentence))


def _apply_structured(symptom: ExtractedSymptom, structured: StructuredInputs | None) -> None:
    if structured is None:
        return
    if structured.duration_value is not None or structured.duration_unit != "unknown":
        symptom.duration_value = structured.duration_value
        symptom.duration_unit = structured.duration_unit
    if structured.severity is not None:
        symptom.severity = structured.severity
    if structured.behavior is not None:
        symptom.behavior_modifier = structured.behavior
    if structured.appetite is not None:
        symptom.appetite_modifier = structured.appetite


def extract_symptoms(
    text: str = "",
    species: str = "dog",
    structured: StructuredInputs | None = None,
) -> ExtractionResult:
    """Extract symptom evidence from a free-text submission.

    An entirely empty submission is rejected per FR-04; structured-only
    submissions are accepted and returned without invented symptom spans.
    """
    if species not in SPECIES:
        raise SymptomExtractionError(f"unsupported species: {species!r}")
    if structured is not None:
        _validate_structured(structured)
    normalized = normalize_text(text or "")
    if not normalized.text.strip() and (structured is None or structured.is_empty()):
        raise SymptomExtractionError(
            "Provide a symptom description or at least one structured field "
            "(duration, severity, appetite, or behavior)."
        )

    symptoms: list[ExtractedSymptom] = []
    for match in extract_matches(normalized, species):
        start, end = normalized.original_span(match.start, match.end)
        concept = SYMPTOM_BY_ID[match.symptom_id]
        sentence, sentence_start = _sentence_bounds(normalized.text, match.start, match.end)
        severity = _find_phrase(sentence, SEVERITY_PHRASES) or concept.severity_default
        duration_value, duration_unit = parse_duration(sentence)
        negated = _is_negated(sentence, sentence_start, match.start, match.matched_phrase)
        symptom = ExtractedSymptom(
            text=(text or "")[start:end],
            normalized_text=match.matched_phrase,
            start=start,
            end=end,
            symptom_label=concept.id,
            canonical_label=concept.canonical_label,
            body_system=concept.body_system,
            severity=severity,
            duration_value=duration_value,
            duration_unit=duration_unit,
            behavior_modifier=_find_phrase(sentence, BEHAVIOR_PHRASES),
            appetite_modifier=_find_phrase(sentence, APPETITE_PHRASES),
            red_flag_id=concept.red_flag_id,
            match_type=match.match_type,
            confidence=match.confidence * (0.5 if negated else 1.0),
            negated=negated,
            uncertain=_is_uncertain(sentence),
        )
        _apply_structured(symptom, structured)
        symptoms.append(symptom)

    red_flag_ids: list[str] = []
    for symptom in symptoms:
        if symptom.red_flag_id and not symptom.negated and symptom.red_flag_id not in red_flag_ids:
            red_flag_ids.append(symptom.red_flag_id)

    return ExtractionResult(
        original_text=text or "",
        normalized_text=normalized.text,
        species=species,
        symptoms=symptoms,
        red_flag_ids=red_flag_ids,
        structured=structured,
    )


def evaluate_extraction(examples: Iterable[Example]) -> dict[str, Any]:
    """Measure span-label precision/recall and red-flag recall on P1-AI-002 data."""
    examples = list(examples)
    true_positive = false_positive = false_negative = 0
    red_flag_expected = red_flag_found = 0
    mismatches: list[dict[str, Any]] = []
    for example in examples:
        result = extract_symptoms(example.text, example.species)
        expected = {span.symptom_label for span in example.spans}
        predicted = {symptom.symptom_label for symptom in result.active_symptoms}
        true_positive += len(expected & predicted)
        false_positive += len(predicted - expected)
        false_negative += len(expected - predicted)
        red_flag_expected += len(example.red_flag_ids)
        red_flag_found += len(set(example.red_flag_ids) & set(result.red_flag_ids))
        if expected != predicted and len(mismatches) < 10:
            mismatches.append(
                {
                    "example_id": example.example_id,
                    "missing": sorted(expected - predicted),
                    "extra": sorted(predicted - expected),
                }
            )
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "examples_evaluated": len(examples),
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "red_flag_recall": round(
            red_flag_found / red_flag_expected if red_flag_expected else 1.0, 4
        ),
        "mismatches": mismatches,
    }
