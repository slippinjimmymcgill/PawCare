from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.condition_classifier.model import ConditionPrediction
from app.services.symptom_dataset.pipeline import build_dataset
from app.services.symptom_extraction import StructuredInputs, extract_symptoms
from app.services.urgency_triage import (
    DISCLAIMERS,
    RED_FLAG_CATEGORIES,
    assess_triage,
    evaluate_triage,
    load_model,
    save_json,
    train_urgency_triage,
)
from app.services.urgency_triage.rules import URGENCY_RANK, evidence_floor

REPO_ROOT = Path(__file__).resolve().parents[3]
SUITE_PATH = REPO_ROOT / "data" / "safety" / "red_flag_test_suite.json"
YAML_PATH = REPO_ROOT / "docs" / "design" / "safety" / "safety-rules-v1.yaml"


@pytest.fixture(scope="module")
def dataset():
    return build_dataset()


@pytest.fixture(scope="module")
def model(dataset):
    return train_urgency_triage(dataset)


def _suite_cases() -> list[dict[str, str]]:
    return json.loads(SUITE_PATH.read_text(encoding="utf-8"))["cases"]


def test_training_excludes_red_flags_from_classifier(dataset, model):
    expected = len(
        [
            example
            for example in dataset
            if example.split in {"train", "validation"}
            and not example.red_flag_ids
            and example.urgency != "emergency"
        ]
    )
    assert model.class_counts.keys() == {"home_care", "routine", "urgent"}
    assert model.examples_seen == expected
    assert "emergency" not in model.class_counts


@pytest.mark.parametrize("case", _suite_cases(), ids=[case["id"] for case in _suite_cases()])
def test_fixed_red_flag_suite_always_emergency(model, case):
    triage = assess_triage(model, extract_symptoms(case["text"], case["species"]))
    assert triage.urgency == "emergency"
    assert triage.basis == f"red_flag:{case['id']}"
    assert triage.confidence == 1.0
    assert DISCLAIMERS["standard"] in triage.disclaimers
    expected = DISCLAIMERS["toxin_exposure"] if case["id"] == "RF-005" else DISCLAIMERS["emergency"]
    assert expected in triage.disclaimers


def test_safety_rule_constants_match_spec():
    spec = " ".join(YAML_PATH.read_text(encoding="utf-8").split())
    assert set(RED_FLAG_CATEGORIES) == {f"RF-{number:03d}" for number in range(1, 10)}
    for flag_id in RED_FLAG_CATEGORIES:
        assert f"id: {flag_id}" in spec
    for disclaimer in DISCLAIMERS.values():
        assert " ".join(disclaimer.split()) in spec


def test_no_emergency_without_red_flag(dataset, model):
    for example in dataset:
        if example.red_flag_ids:
            continue
        triage = assess_triage(model, extract_symptoms(example.text, example.species))
        assert triage.urgency != "emergency"


def test_deterministic_floor_is_preserved_or_raised(model):
    extraction = extract_symptoms("My dog has severe vomiting for five days.", "dog")
    floor = evidence_floor(extraction)
    triage = assess_triage(model, extraction)
    assert floor.urgency == "urgent"
    assert URGENCY_RANK[triage.urgency] >= URGENCY_RANK[floor.urgency]


def test_structured_only_submission_is_uncertain_and_not_home_care(model):
    extraction = extract_symptoms("", "dog", StructuredInputs(severity="mild"))
    triage = assess_triage(model, extraction)
    assert triage.uncertainty is True
    assert triage.uncertainty_statement is not None
    assert DISCLAIMERS["uncertainty"] in triage.disclaimers
    assert URGENCY_RANK[triage.urgency] >= URGENCY_RANK["routine"]


def test_bird_red_flag_is_emergency_and_routine_bird_case_is_not(model):
    emergency = assess_triage(
        model,
        extract_symptoms("My parrot has tail bobbing and open-mouth breathing.", "bird"),
    )
    assert emergency.urgency == "emergency"
    assert emergency.basis == "red_flag:RF-001"

    routine = assess_triage(
        model,
        extract_symptoms("My bird has watery droppings and is fluffed up.", "bird"),
    )
    assert routine.urgency != "emergency"


def test_insufficient_information_concern_forces_uncertainty(model):
    extraction = extract_symptoms("My dog has been vomiting.", "dog")
    concern = ConditionPrediction(
        condition_id="insufficient_information",
        label="Insufficient information",
        body_system="general",
        rank=1,
        confidence=0.2,
        score=0.0,
    )
    assert assess_triage(model, extraction, [concern]).uncertainty is True


def test_model_json_round_trip_preserves_decision(tmp_path, model):
    path = tmp_path / "triage-model.json"
    save_json(model.to_dict(), path)
    restored = load_model(path)
    extraction = extract_symptoms("My cat is straining to urinate.", "cat")
    assert assess_triage(restored, extraction).to_dict() == assess_triage(model, extraction).to_dict()


def test_evaluation_reports_perfect_emergency_recall(model, dataset):
    combined = evaluate_triage(model, [example for example in dataset if example.split in {"test", "held_out"}])
    held_out = evaluate_triage(model, [example for example in dataset if example.split == "held_out"])
    assert combined["emergency_recall"] == 1.0
    assert combined["accuracy"] >= 0.90
    assert held_out["emergency_recall"] == 1.0
