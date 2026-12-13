# Symptom Extraction Baseline (P1-AI-003)

**Task:** `P1-AI-003` — NLP symptom-extraction pipeline (NER + normalization), baseline  
**Depends on:** `P1-AI-002` · **Trace:** `requirements.md` FR-04  
**Status:** implemented and evaluated, 2026-11-25; bird-expanded and re-evaluated 2026-12-11

## 1. Scope

This baseline turns an owner-written symptom description into canonical symptom
evidence. It does **not** classify conditions or assign urgency — those remain
`P1-AI-004` and `P1-AI-005`. No endpoint is wired here; `P2-BE-001` owns the
Assessment Service.

## 2. Implementation

| Module | Responsibility |
|---|---|
| `apps/backend/app/services/symptom_extraction/normalization.py` | Unicode/case/apostrophe/whitespace normalization with an offset map back to the original text |
| `apps/backend/app/services/symptom_extraction/gazetteer.py` | Auditable phrase inventory: P1-AI-002 taxonomy surface forms, P0-RAG-001 red-flag trigger terms, and a small reviewed alias lexicon |
| `apps/backend/app/services/symptom_extraction/ner.py` | Longest-match NER over normalized text, with a conservative multi-token fuzzy fallback (`difflib`, threshold 0.84, ≥7 characters) |
| `apps/backend/app/services/symptom_extraction/pipeline.py` | Submission validation, modifier attachment, negation/uncertainty/red-flag flags, structured-input merge, and evaluation |

The public entry point is `extract_symptoms(text, species, structured) ->
ExtractionResult`. Each extracted entity carries:

- original offsets and the matched surface text;
- canonical taxonomy `symptom_label`, label, and body system;
- severity, duration, behavior, and appetite modifiers from the P1-AI-002
  annotation guideline;
- `match_type` (`exact`, `alias`, `fuzzy`), confidence, `negated`, `uncertain`,
  and `red_flag_id`.

Negation is tracked as evidence rather than silently dropping the span, so a
downstream Safety Layer can apply its own policy. Phrases that are themselves
negation-shaped symptom labels (`not eating`, `won't eat`, `no urine`) are
explicitly excluded from negation detection.

FR-04's submission rule is enforced in the pipeline: whitespace-only free text
with no structured fields raises `SymptomExtractionError` with an actionable
message. Structured-only submissions are accepted without inventing spans;
explicit structured values override inferred modifiers.

## 3. Evaluation

Reproduce from `apps/backend`:

```bash
python scripts/evaluate_symptom_extraction.py
python scripts/evaluate_symptom_extraction.py --split held_out
```

The evaluator reads the committed P1-AI-002 batch artifacts, not a regenerated
dataset, and compares extracted active symptom-label sets against the annotated
spans.

| Slice | Examples | Precision | Recall | F1 | Red-flag recall |
|---|---:|---:|---:|---:|---:|
| All (synthetic + held-out, dog/cat/bird) | 731 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Held-out (frozen, 21 cases) | 21 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

The gate also requires zero entities on non-symptom text (`"My dog is happy and
friendly today."`), covered by `tests/test_symptom_extraction.py`. Full suite:
141 tests pass; lint clean under `ruff check --select E4,E7,E9,F` on the
touched files.

## 4. Limitations

- The 1.0 metrics measure agreement with the P1-AI-002 **rule annotator**, not
  clinical correctness. The held-out set is still `expert_review_status:
  pending`; these numbers must not be presented as validated veterinary
  performance.
- Bird surface forms and avian red-flag variants are covered by the same
  gazetteer, but bird seed relationships are clinical heuristics rather than
  KB-grounded; extraction agreement does not imply avian clinical validity.
- Training/evaluation text is synthetic and template-limited, so English idiom
  coverage is narrower than real owner submissions.
- No trained statistical NER model is used. The alias lexicon and fuzzy pass are
  deterministic and offline-friendly; unknown paraphrases will be missed until
  added to the lexicon or a learned model is introduced later.
- Single-token misspellings are handled by reviewed aliases only; the fuzzy
  fallback deliberately requires multi-token phrases to avoid guessing common
  words into symptom labels.
