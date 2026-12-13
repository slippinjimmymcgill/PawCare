"""CLI: evaluate the P1-AI-003 symptom extractor on P1-AI-002 artifacts.

Task: P1-AI-003.

Usage (from ``apps/backend``)::

    python scripts/evaluate_symptom_extraction.py
    python scripts/evaluate_symptom_extraction.py --split held_out

Exits non-zero if span precision/recall or red-flag recall drops below 1.0.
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
from app.services.symptom_extraction.pipeline import evaluate_extraction  # noqa: E402

DEFAULT_DATA_DIR = REPO_ROOT / "data" / "symptom_dataset" / "batch1"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate P1-AI-003 symptom extraction.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="batch-1 artifact directory")
    parser.add_argument(
        "--split",
        choices=("all", "train", "validation", "test", "held_out"),
        default="all",
        help="dataset slice to evaluate (default: all)",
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
    examples = _load_examples(args.data_dir)
    if args.split != "all":
        examples = [example for example in examples if example.split == args.split]
    metrics = evaluate_extraction(examples)
    print(f"split:         {args.split}")
    print(f"examples:      {metrics['examples_evaluated']}")
    print(f"precision:     {metrics['precision']}")
    print(f"recall:        {metrics['recall']}")
    print(f"f1:            {metrics['f1']}")
    print(f"red flags:     {metrics['red_flag_recall']}")
    if metrics["mismatches"]:
        print(f"mismatches:    {metrics['mismatches']}")
    passed = (
        metrics["precision"] == 1.0
        and metrics["recall"] == 1.0
        and metrics["red_flag_recall"] == 1.0
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
