"""CLI: train and evaluate the P1-AI-005 urgency triage baseline.

Task: P1-AI-005.

Usage (from ``apps/backend``)::

    python scripts/train_urgency_triage.py

Runs the fixed red-flag safety suite as a hard gate before reporting success.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.symptom_dataset.taxonomy import Example, Span  # noqa: E402
from app.services.symptom_extraction import extract_symptoms  # noqa: E402
from app.services.urgency_triage.pipeline import (  # noqa: E402
    DEFAULT_EVAL_SPLITS,
    DEFAULT_TRAIN_SPLITS,
    assess_triage,
    evaluate_triage,
    save_json,
    train_urgency_triage,
)

DEFAULT_DATA_DIR = REPO_ROOT / "data" / "symptom_dataset" / "batch1"
DEFAULT_SUITE_PATH = REPO_ROOT / "data" / "safety" / "red_flag_test_suite.json"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "urgency_triage" / "baseline"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train + evaluate the urgency triage baseline.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--suite", type=Path, default=DEFAULT_SUITE_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--alpha", type=float, default=1.0)
    return parser.parse_args(argv)


def _load_examples(data_dir: Path) -> list[Example]:
    examples: list[Example] = []
    for filename in ("examples.jsonl", "held_out.jsonl"):
        for line in (data_dir / filename).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            row["spans"] = [Span(**span) for span in row["spans"]]
            examples.append(Example(**row))
    return examples


def _load_suite(path: Path) -> list[dict[str, str]]:
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    examples = _load_examples(args.data_dir)
    model = train_urgency_triage(examples, alpha=args.alpha, train_splits=DEFAULT_TRAIN_SPLITS)
    evaluation = evaluate_triage(
        model,
        [example for example in examples if example.split in DEFAULT_EVAL_SPLITS],
    )
    held_out = evaluate_triage(model, [example for example in examples if example.split == "held_out"])

    suite_results: list[dict[str, str]] = []
    for case in _load_suite(args.suite):
        result = assess_triage(model, extract_symptoms(case["text"], case["species"]))
        suite_results.append(
            {
                "id": case["id"],
                "urgency": result.urgency,
                "basis": result.basis,
                "expected_red_flag": case["id"],
                "passed": result.urgency == "emergency" and case["id"] in result.basis,
            }
        )
    suite_passed = sum(case["passed"] for case in suite_results)

    payload = {
        "task": "P1-AI-005",
        "training": {
            "splits": list(DEFAULT_TRAIN_SPLITS),
            "examples": model.examples_seen,
            "excluded_red_flag_and_emergency_cases": sum(
                bool(
                    example.split in DEFAULT_TRAIN_SPLITS
                    and (example.red_flag_ids or example.urgency == "emergency")
                )
                for example in examples
            ),
            "classes": model.class_counts,
            "features": model.vocabulary_size,
            "alpha": model.alpha,
        },
        "evaluation": {"splits": list(DEFAULT_EVAL_SPLITS), "metrics": evaluation},
        "held_out_only": held_out,
        "red_flag_suite": {"passed": suite_passed, "total": len(suite_results), "cases": suite_results},
    }
    save_json(model.to_dict(), args.out_dir / "model.json")
    save_json(payload, args.out_dir / "evaluation.json")

    print(f"model:         {args.out_dir / 'model.json'}")
    print(f"evaluation:    {args.out_dir / 'evaluation.json'}")
    print(f"trained on:    {model.examples_seen} non-red-flag examples")
    print(f"accuracy:      {evaluation['accuracy']}")
    print(f"emergency recall: {evaluation['emergency_recall']}")
    print(f"held-out:      {held_out['accuracy']} / emergency recall {held_out['emergency_recall']}")
    print(f"red-flag suite: {suite_passed}/{len(suite_results)}")
    return 0 if suite_passed == len(suite_results) and evaluation["emergency_recall"] == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
