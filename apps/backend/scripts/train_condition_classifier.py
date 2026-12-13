"""CLI: train and evaluate the P1-AI-004 condition classifier baseline.

Task: P1-AI-004.

Usage (from ``apps/backend``)::

    python scripts/train_condition_classifier.py
    python scripts/train_condition_classifier.py --alpha 0.5 --top-k 3

Writes a JSON model artifact plus an evaluation summary; no pickle, no external
ML runtime, and held-out examples are never used for fitting.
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

from app.services.condition_classifier.pipeline import (  # noqa: E402
    DEFAULT_EVAL_SPLITS,
    DEFAULT_TRAIN_SPLITS,
    evaluate_classifier,
    save_json,
    train_classifier,
)
from app.services.symptom_dataset.taxonomy import Example, Span  # noqa: E402

DEFAULT_DATA_DIR = REPO_ROOT / "data" / "symptom_dataset" / "batch1"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "condition_classifier" / "baseline"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train + evaluate the condition classifier baseline.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="batch-1 artifact directory")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="model/evaluation output dir")
    parser.add_argument("--alpha", type=float, default=1.0, help="Laplace smoothing (default: %(default)s)")
    parser.add_argument("--top-k", type=int, default=3, help="number of ranked concerns (default: %(default)s)")
    parser.add_argument(
        "--train-splits",
        default=",".join(DEFAULT_TRAIN_SPLITS),
        help="comma-separated dataset splits used for fitting",
    )
    parser.add_argument(
        "--eval-splits",
        default=",".join(DEFAULT_EVAL_SPLITS),
        help="comma-separated dataset splits used for evaluation",
    )
    return parser.parse_args(argv)


def _load_examples(data_dir: Path) -> list[Example]:
    examples: list[Example] = []
    for filename in ("examples.jsonl", "held_out.jsonl"):
        path = data_dir / filename
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            row["spans"] = [Span(**span) for span in row["spans"]]
            examples.append(Example(**row))
    return examples


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    train_splits = tuple(split.strip() for split in args.train_splits.split(",") if split.strip())
    eval_splits = tuple(split.strip() for split in args.eval_splits.split(",") if split.strip())
    examples = _load_examples(args.data_dir)
    model = train_classifier(examples, alpha=args.alpha, train_splits=train_splits)
    evaluation = evaluate_classifier(
        model,
        [example for example in examples if example.split in eval_splits],
        top_k=args.top_k,
    )
    payload = {
        "task": "P1-AI-004",
        "training": {
            "splits": list(train_splits),
            "examples": model.examples_seen,
            "alpha": model.alpha,
            "vocabulary_size": model.vocabulary_size,
        },
        "evaluation_splits": list(eval_splits),
        "metrics": evaluation,
    }
    save_json(model.to_dict(), args.out_dir / "model.json")
    save_json(payload, args.out_dir / "evaluation.json")
    print(f"model:         {args.out_dir / 'model.json'}")
    print(f"evaluation:    {args.out_dir / 'evaluation.json'}")
    print(f"trained on:    {model.examples_seen} examples, {model.vocabulary_size} features")
    print(f"top-{args.top_k} accuracy: {evaluation['top_k_accuracy']}")
    print(f"top-1 accuracy: {evaluation['top1_accuracy']}")
    print(f"micro F1:       {evaluation['micro_f1']}")
    return 0 if evaluation["top_k_accuracy"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
