from __future__ import annotations

import pytest

from app.services.symptom_dataset.pipeline import build_dataset
from app.services.symptom_extraction import (
    ExtractionResult,
    StructuredInputs,
    SymptomExtractionError,
    evaluate_extraction,
    extract_symptoms,
    normalize_text,
)
from app.services.symptom_extraction.pipeline import extract_matches


def test_normalization_preserves_original_offsets():
    text = "  My dog’s been VOMITING   for 2 days."
    normalized = normalize_text(text)
    assert normalized.text == "my dog's been vomiting for 2 days."
    start, end = normalized.original_span(14, 22)
    assert text[start:end].lower() == "vomiting"


def test_extracts_multiple_symptoms_with_modifiers_and_offsets():
    text = "My dog has been vomiting for 2 days and is very weak."
    result = extract_symptoms(text, "dog")
    vomiting = next(symptom for symptom in result.symptoms if symptom.symptom_label == "vomiting")
    assert (vomiting.duration_value, vomiting.duration_unit) == (2, "days")
    assert vomiting.severity == "severe"
    assert vomiting.body_system == "gastrointestinal"
    assert text[vomiting.start : vomiting.end] == "vomiting"
    assert any(symptom.symptom_label == "vomiting" for symptom in result.active_symptoms)


def test_longest_overlapping_surface_wins():
    result = extract_symptoms("My dog has bloody diarrhea today.", "dog")
    labels = {symptom.symptom_label for symptom in result.symptoms}
    assert "bloody_diarrhea" in labels
    assert "diarrhea" not in labels


def test_alias_and_fuzzy_matches_are_labelled_by_source():
    alias_result = extract_symptoms("My dog has been vomitting since yesterday.", "dog")
    vomiting = alias_result.symptoms[0]
    assert vomiting.symptom_label == "vomiting"
    assert vomiting.match_type == "alias"

    fuzzy_result = extract_symptoms("My dog is struggling to breathing.", "dog")
    breathing = fuzzy_result.symptoms[0]
    assert breathing.symptom_label == "difficulty_breathing"
    assert breathing.match_type == "fuzzy"
    assert 0 < breathing.confidence < 1


def test_negation_is_distinct_from_negated_symptom_phrases():
    negated = extract_symptoms("My dog is not vomiting.", "dog")
    assert negated.symptoms[0].negated is True
    assert negated.active_symptoms == []

    appetite = extract_symptoms("My dog is not eating.", "dog")
    assert appetite.symptoms[0].symptom_label == "not_eating"
    assert appetite.symptoms[0].negated is False
    assert appetite.symptoms[0].appetite_modifier == "no_appetite"


def test_uncertainty_and_red_flags_are_surfaced():
    uncertain = extract_symptoms("Maybe my dog has a seizure.", "dog")
    assert uncertain.symptoms[0].uncertain is True

    emergency = extract_symptoms("My cat ate a lily this morning.", "cat")
    assert emergency.red_flag_ids == ["RF-005"]
    assert emergency.symptoms[0].red_flag_id == "RF-005"


def test_bird_symptoms_and_red_flags_are_extracted():
    result = extract_symptoms(
        "My parrot has tail bobbing and open-mouth breathing.", "bird"
    )
    labels = {symptom.symptom_label for symptom in result.symptoms}
    assert {"tail_bobbing", "difficulty_breathing"} <= labels
    assert result.red_flag_ids == ["RF-001"]

    routine = extract_symptoms("My bird has watery droppings and feather loss.", "bird")
    routine_labels = {symptom.symptom_label for symptom in routine.symptoms}
    assert {"abnormal_droppings", "feather_loss"} <= routine_labels
    assert routine.red_flag_ids == []


def test_non_symptom_text_produces_no_entities():
    result = extract_symptoms("My dog is happy and friendly today.", "dog")
    assert result.symptoms == []
    assert result.red_flag_ids == []


def test_structured_only_submission_is_accepted_and_merged():
    structured = StructuredInputs(duration_value=3, duration_unit="days", severity="severe")
    result = extract_symptoms("", "dog", structured)
    assert result.symptoms == []
    assert result.structured == structured

    merged = extract_symptoms("My dog is vomiting.", "dog", structured)
    assert merged.symptoms[0].duration_value == 3
    assert merged.symptoms[0].severity == "severe"


def test_empty_submission_is_rejected_with_clear_message():
    with pytest.raises(SymptomExtractionError, match="symptom description or at least one structured"):
        extract_symptoms("   ", "dog", StructuredInputs())


def test_invalid_structured_values_are_rejected():
    with pytest.raises(SymptomExtractionError, match="unsupported severity"):
        extract_symptoms("vomiting", "dog", StructuredInputs(severity="critical"))


def test_evaluation_matches_p1_ai_002_annotations():
    examples = build_dataset(seed=7, red_flag_count=3, other_count=2)
    metrics = evaluate_extraction(examples)
    assert metrics["examples_evaluated"] == len(examples)
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["red_flag_recall"] == 1.0
    assert metrics["mismatches"] == []


def test_result_serialization_contains_evidence_fields():
    result = extract_symptoms("My dog ate xylitol.", "dog")
    payload = result.to_dict()
    assert isinstance(result, ExtractionResult)
    assert payload["red_flag_ids"] == ["RF-005"]
    assert "negated" in payload["symptoms"][0]
    assert "confidence" in payload["symptoms"][0]
    assert payload["structured"] is None


def test_extract_matches_uses_original_indices_from_normalized_text():
    normalized = normalize_text("My cat’s  GASping for air.")
    matches = extract_matches(normalized, "cat")
    assert matches
    start, end = normalized.original_span(matches[0].start, matches[0].end)
    assert "GASping" in "My cat’s  GASping for air."[start:end]
