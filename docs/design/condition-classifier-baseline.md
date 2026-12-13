# Condition Classifier Baseline (P1-AI-004)

**Task:** `P1-AI-004` — Symptom-to-condition classifier, baseline model & training pipeline  
**Depends on:** `P1-AI-003` · **Trace:** `requirements.md` FR-05  
**Status:** implemented and evaluated, 2026-11-25; bird-expanded and re-evaluated 2026-12-11

## 1. Scope

This baseline consumes P1-AI-003 symptom evidence and emits **ranked,
potentially relevant health concerns with confidence** (FR-05). It does not
assign urgency — that is `P1-AI-005` — and it does not wire an API endpoint —
that is `P2-BE-001`.

## 2. Model

| Module | Responsibility |
|---|---|
| `apps/backend/app/services/condition_classifier/features.py` | Converts an `ExtractionResult` into canonical features: `species:<id>`, `sym:<symptom_id>`, `rf:<red_flag_id>`, or `no_active_symptoms` |
| `apps/backend/app/services/condition_classifier/model.py` | Multinomial Naive Bayes scorer, top-k ranking, softmax confidence, JSON-serializable artifact |
| `apps/backend/app/services/condition_classifier/pipeline.py` | Train/evaluate helpers, `classify()` convenience path, JSON load/save |

The model is a smoothed multinomial Naive Bayes classifier (`alpha=1.0`) over
all 40 condition concepts, including 14 avian conditions. Each labelled concern in a training example receives
that example's feature set. Prediction ranks all conditions by
`log P(condition) + Σ log P(feature | condition)` and converts the top scores to
relative confidences with a softmax.

Confidence is a **ranking signal, not a calibrated clinical probability**.
Modifiers, duration, and behaviour evidence are deliberately excluded here so
P1-AI-005 owns the triage decision from the same extraction result.

## 3. Training and evaluation protocol

Reproduce from `apps/backend`:

```bash
python scripts/train_condition_classifier.py
python scripts/train_condition_classifier.py --eval-splits held_out --out-dir ../../data/condition_classifier/baseline/heldout
```

- **Fit:** `train` + `validation` (601 examples).
- **Evaluate:** `test` + `held_out` (130 examples), plus the frozen 21-case
  held-out slice reported separately.
- **Artifacts:** `data/condition_classifier/baseline/model.json`,
  `data/condition_classifier/baseline/evaluation.json`, and the held-out-only
  run under `data/condition_classifier/baseline/heldout/`.
- **Vocabulary:** 62 binary features.

`top_k_accuracy` below means **any-of-top-3**: at least one of the three ranked
concerns appears in the example's `concern_tags`. Micro precision/recall/F1
treat all three predictions as a set, so their lower values reflect the
dataset's average of roughly 2–3 true concerns per example, not a second
definition of accuracy.

| Slice | Examples | Top-3 any-hit | Top-1 | Micro P | Micro R | Micro F1 |
|---|---:|---:|---:|---:|---:|---:|
| test + held-out | 130 | 0.9231 | 0.8077 | 0.7103 | 0.6873 | 0.6986 |
| held-out only | 21 | 0.6667 | 0.6190 | 0.3492 | 0.5000 | 0.4112 |

## 4. Honest gap against the Phase 2 target

`requirements.md` §4 sets **top-3 accuracy ≥ 0.80** for the finished model. The
combined synthetic slice clears that bar (0.9231), but the frozen held-out
slice does **not** (0.6667). Per the Phase 1 exit gate, a baseline only has to
produce something evaluable; iterating to the target is `P2-AI-001`, which must
treat the held-out number as the one to move — not the easier combined number.

The largest error mode is broad labels winning on multi-symptom held-out text:
`gastroenteritis`, `dental_disease`, and `insufficient_information` have very
high priors in batch 1 and displace specific concerns such as `conjunctivitis`,
`kennel_cough`, `gastric_dilatation_volvulus`, or avian concerns such as
`avian_seizure_disorder`. The bird expansion adds species-prefixed features but
does not by itself resolve the coarse-label/prior problem.

## 5. Limitations

- Batch 1 labels are rule-derived from symptom `concern_tags` and are often
  multi-label and coarse (e.g. every toxin surface maps to all six toxicity
  conditions). The model cannot learn distinctions the labels do not contain.
- Bird concern labels are seeded from clinical heuristics rather than a cleared
  avian knowledge base; their evaluation measures rule consistency, not
  bird-specific clinical validity.
- The frozen held-out set is still `expert_review_status: pending`; none of
  these numbers are veterinary-validated performance.
- Synthetic-only, template-limited owner text means confidence values should
  not be interpreted outside this dataset.
- Adding matched surface phrases as features was tried during development and
  made held-out performance worse (0.5625 any-of-top-3), so it was deliberately
  not kept.
