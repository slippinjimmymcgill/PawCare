from __future__ import annotations

import pytest

from app.services.condition_classifier import (
    ConditionClassifier,
    build_features,
    classify,
    evaluate_classifier,
    load_model,
    save_json,
    train_classifier,
)
from app.services.symptom_dataset.pipeline import build_dataset
from app.services.symptom_dataset.taxonomy import CONDITION_BY_ID, Example
from app.services.symptom_extraction import StructuredInputs, extract_symptoms


@pytest.fixture(scope="module")
def dataset():
    return build_dataset()


@pytest.fixture(scope="module")
def model(dataset):
    return train_classifier(dataset)


def _example(example_id: str, text: str, species: str, tags: list[str], split: str) -> Example:
    return Example(
        example_id=example_id,
        text=text,
        species=species,
        spans=[],
        urgency="routine",
        urgency_basis="test",
        concern_tags=tags,
        red_flag_ids=[],
        split=split,
        owner_style="synthetic",
    )


def test_build_features_uses_canonical_symptom_evidence():
    result = extract_symptoms("My dog ate xylitol.", "dog")
    features = build_features(result)
    assert "species:dog" in features
    assert "sym:toxin_ingestion" in features
    assert "rf:RF-005" in features
    assert "no_active_symptoms" not in features


def test_build_features_marks_empty_active_symptom_set():
    result = extract_symptoms("", "cat", StructuredInputs(severity="mild"))
    assert "no_active_symptoms" in build_features(result)


def test_build_features_accepts_bird_species():
    result = extract_symptoms("My bird is fluffed up and has watery droppings.", "bird")
    features = build_features(result)
    assert "species:bird" in features
    assert "sym:fluffed_feathers" in features
    assert "sym:abnormal_droppings" in features


def test_training_rejects_invalid_configuration():
    examples = [_example("a", "vomiting", "dog", ["gastroenteritis"], "train")]
    with pytest.raises(ValueError, match="alpha"):
        train_classifier(examples, alpha=0)
    with pytest.raises(ValueError, match="no training examples"):
        train_classifier(examples, train_splits=("test",))


def test_prediction_is_ranked_and_uses_valid_condition_ids(model):
    predictions = classify(model, "My dog has been vomiting for 2 days.", "dog")
    assert len(predictions) == 3
    assert [prediction.rank for prediction in predictions] == [1, 2, 3]
    assert all(prediction.condition_id in CONDITION_BY_ID for prediction in predictions)
    assert all(0 <= prediction.confidence <= 1 for prediction in predictions)
    assert predictions[0].score >= predictions[1].score >= predictions[2].score
    assert predictions[0].supporting_symptoms == ("vomiting",)


def test_model_predicts_expected_concern_for_clear_training_pattern(model):
    predictions = classify(model, "My dog has been vomiting for 2 days.", "dog")
    assert predictions[0].condition_id == "gastroenteritis"


def test_low_information_text_surfaces_insufficient_information(model):
    predictions = classify(model, "My dog seems a bit off today.", "dog")
    assert predictions[0].condition_id == "insufficient_information"


def test_prediction_agrees_with_explicit_extract_result(model):
    text = "My cat ate a lily this morning."
    result = extract_symptoms(text, "cat")
    via_classify = classify(model, text, "cat")
    via_result = model.predict(result)
    assert [prediction.condition_id for prediction in via_classify] == [
        prediction.condition_id for prediction in via_result
    ]


def test_model_json_round_trip_preserves_predictions(tmp_path, model):
    path = tmp_path / "model.json"
    save_json(model.to_dict(), path)
    restored = load_model(path)
    assert isinstance(restored, ConditionClassifier)
    text = "My dog is scratching constantly and losing hair."
    assert [prediction.condition_id for prediction in restored.predict(extract_symptoms(text, "dog"))] == [
        prediction.condition_id for prediction in model.predict(extract_symptoms(text, "dog"))
    ]


def test_evaluation_reports_top_k_accuracy_and_micro_metrics(model, dataset):
    evaluation_set = [example for example in dataset if example.split in {"test", "held_out"}]
    metrics = evaluate_classifier(model, evaluation_set)
    assert metrics["examples_evaluated"] == len(evaluation_set)
    assert metrics["top_k_accuracy"] >= 0.80
    assert 0 <= metrics["micro_precision"] <= 1
    assert 0 <= metrics["micro_recall"] <= 1
    assert 0 <= metrics["mean_top1_confidence"] <= 1
