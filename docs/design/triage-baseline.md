# Urgency Triage Baseline (P1-AI-005)

**Task:** `P1-AI-005` — Urgency triage model, baseline (rule-augmented classifier) ⚠  
**Depends on:** `P1-AI-003`, `P1-AI-004`, `P0-RAG-001` · **Trace:** `requirements.md` FR-05, FR-08  
**Status:** implemented and evaluated, 2026-11-25; bird-expanded and re-evaluated 2026-12-11 · **Safety rule set:** `safety-rules-v1.yaml`, unreviewed

## 1. Scope

This service turns P1-AI-003 symptom evidence and P1-AI-004 ranked concerns into
one of the four FR-05 urgency levels: `emergency`, `urgent`, `routine`, or
`home_care`. It adds basis, confidence, uncertainty/disclaimer fields, and an
explicit "when to see a vet" statement (FR-06).

It is **development/testing-only**. `meta.reviewed_by`/`meta.last_reviewed` in
`docs/design/safety/safety-rules-v1.yaml` are still `null` pending `P0-PD-010`.
The formal Safety Layer override engine, assistant output-constraint validation,
and KB citation enforcement remain `P2-RAG-004`.

## 2. Decision order

| Module | Responsibility |
|---|---|
| `apps/backend/app/services/urgency_triage/features.py` | Triages on canonical symptoms plus severity, duration bucket, behaviour, appetite, and uncertainty — unlike the condition baseline, modifiers matter here |
| `apps/backend/app/services/urgency_triage/model.py` | Smoothed multinomial Naive Bayes over the three non-emergency levels; JSON artifact, no pickle/new dependency |
| `apps/backend/app/services/urgency_triage/rules.py` | Executable mirror of P0-RAG-001's nine red flags, threshold, disclaimers, over-referral helper, and deterministic evidence floor |
| `apps/backend/app/services/urgency_triage/pipeline.py` | Train/assess/evaluate; composes classifier proposal, evidence floor, and safety overrides |

The order is deliberate:

1. **Red flag first.** Any active, non-negated RF-001…RF-009 match resolves to
   `emergency` with confidence `1.0`, basis `red_flag:<id>`, the standard plus
   emergency disclaimer, and the immediate-action vet statement. RF-005 adds the
   toxin-exposure disclaimer instead of generic emergency copy. This cannot be
   downgraded by the model (`safety-rules-v1.yaml` §confidence_policy).
2. **Classifier proposes.** Red-flag/emergency-labelled training cases are
   excluded from fitting (210 examples), leaving 391 non-emergency examples, so
   the model never learns an emergency prior from cases the rule layer already
   owns.
3. **Evidence floor raises.** The deterministic severity/duration rules from
   `P1-AI-002`'s annotator are re-applied to extracted evidence. The final level
   is the higher of classifier and floor — the permanent over-referral bias. An
   emergency can only come from a red flag, never from the classifier alone.
4. **Uncertainty attaches.** Low triage confidence (`<0.50`), no active
   symptoms, explicit uncertainty cues, or an `insufficient_information` top
   concern adds the uncertainty statement and raises `home_care` to at least
   `routine`. P1-AI-004's concern confidence is ranking-only and is not treated
   as a calibrated probability here.

Every result carries the standard "not a diagnosis" disclaimer.

## 3. Reproduce

From `apps/backend`:

```bash
python scripts/train_urgency_triage.py
```

The CLI fits on `train`+`validation`, evaluates on `test`+`held_out` and the
frozen held-out slice, runs the fixed red-flag safety suite, and writes:

- `data/urgency_triage/baseline/model.json`
- `data/urgency_triage/baseline/evaluation.json`

The fixed suite is version-controlled at `data/safety/red_flag_test_suite.json`
with one case for each RF category plus avian variants for RF-001 and RF-005. It
is a hard gate: the CLI exits non-zero unless all 11 cases resolve to
`emergency` with the matching basis, and Emergency recall on
`test`+`held_out` is 1.0000.

## 4. Results

| Slice | Examples | Accuracy | Emergency recall | Confusion |
|---|---:|---:|---:|---|
| test + held-out | 130 | 0.9231 | 1.0000 (49/49) | 10 × `home_care → routine`; all others exact |
| held-out only | 21 | 0.7619 | 1.0000 (9/9) | 5 × `home_care → routine`; all others exact |
| red-flag safety suite | 11 | 11/11 `emergency` | — | RF-001…RF-009 all matched, including avian RF-001/RF-005 variants |

The `home_care → routine` mismatches are intentional over-referral, not a bug:
the rule set says the higher level wins when a case is ambiguous, and the cost
of an unnecessary vet visit is treated as lower than a missed emergency. The
Phase 2 target (`requirements.md` §4) is Emergency recall ≥0.95; the baseline
clears it on the rule-derived labels, but the rule set is still unreviewed and
the held-out set is still `expert_review_status: pending`.

## 5. Limitations

- Labels come from P1-AI-002's deterministic annotator, so agreement measures
  consistency with that rule set — not veterinary validity.
- The 11-case red-flag suite uses the gazetteer's own trigger phrases, including
  avian variants; it proves override wiring, not real-world red-flag recall.
- Triage confidence is softmax over a tiny feature space, not calibrated
  probability. The 0.50 threshold is a deliberately conservative placeholder.
- `home_care` is rare (33/731); its routine over-referral dominates the
  accuracy gap and should be revisited only with reviewed data and vet sign-off.
- Bird triage labels are derived from clinical heuristics rather than a cleared
  avian knowledge base, so avian agreement is not bird-specific clinical
  validation.
- `P2-RAG-004` must still enforce OC-001…OC-006 and cite KB sources for chat;
  this baseline does not validate assistant output or medication/home-procedure
  constraints.
