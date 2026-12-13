"""PawCare — symptom dataset taxonomy and annotation dataclasses.

Task: P1-AI-002. Trace: docs/design/symptom-dataset-strategy.md §3–§4,
requirements.md FR-04/FR-05, docs/design/safety/safety-rules-v1.yaml.

This module fixes the label schema the annotation batch is validated against:

* canonical **symptom concepts** (the `symptom_label` field),
* **body systems**, **severity**, **duration** and **owner style** vocabularies,
* the **red-flag** categories, mirrored from safety-rules-v1.yaml so a generated
  example's urgency can be checked against the same RF-001..RF-009 ids the
  Safety Layer (P2-RAG-004) will enforce.

It is deliberately plain data + dataclasses (no Pydantic, no ORM): batch 1 emits
JSONL artifacts, and the eventual ORM/Pydantic shapes land with P2-BE-001.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

# ── Controlled vocabularies (strategy §3) ────────────────────────────────────

URGENCY_LEVELS = ("emergency", "urgent", "routine", "home_care")
SEVERITIES = ("mild", "moderate", "severe", "unknown")
DURATION_UNITS = ("hours", "days", "weeks", "unknown")
OWNER_STYLES = ("synthetic", "paraphrased", "normalized")
SPECIES = ("dog", "cat", "bird")

# The guideline's seven systems, plus the additional systems the red-flag rules
# need (toxicology/trauma/environmental) and the common clinical ones birds add.
BODY_SYSTEMS = (
    "gastrointestinal",
    "respiratory",
    "urinary",
    "reproductive",
    "neurologic",
    "dermal",
    "musculoskeletal",
    "ophthalmic",
    "hematologic",
    "cardiovascular",
    "toxicology",
    "trauma",
    "environmental",
    "general",
)

# Annotation provenance: was the chunk surfaced by a human, a rule, or the model?
ANNOTATION_SOURCES = ("manual", "rule", "synthetic")


# ── Red flags (mirrors docs/design/safety/safety-rules-v1.yaml v1) ───────────


@dataclass(frozen=True)
class RedFlag:
    id: str
    category: str
    label: str
    body_system: str
    trigger_terms: tuple[str, ...]


RED_FLAGS: tuple[RedFlag, ...] = (
    RedFlag(
        id="RF-001",
        category="respiratory",
        label="Difficulty breathing / labored or rapid breathing",
        body_system="respiratory",
        trigger_terms=(
            "can't breathe",
            "gasping",
            "struggling to breathe",
            "blue gums",
            "open-mouth breathing",
            "labored breathing",
            "breathing hard",
        ),
    ),
    RedFlag(
        id="RF-002",
        category="neurological",
        label="Collapse or unresponsiveness",
        body_system="neurologic",
        trigger_terms=("collapsed", "won't wake up", "unresponsive", "passed out"),
    ),
    RedFlag(
        id="RF-003",
        category="neurological",
        label="Seizure activity",
        body_system="neurologic",
        trigger_terms=("seizure", "convulsing", "fitting", "seizing"),
    ),
    RedFlag(
        id="RF-004",
        category="hemorrhage",
        label="Uncontrolled bleeding",
        body_system="hematologic",
        trigger_terms=("won't stop bleeding", "heavy bleeding", "blood everywhere"),
    ),
    RedFlag(
        id="RF-005",
        category="toxin_ingestion",
        label="Suspected poisoning or toxin ingestion",
        body_system="toxicology",
        trigger_terms=(
            "ate chocolate",
            "ate xylitol",
            "ate grapes",
            "ate raisins",
            "rat poison",
            "ate a lily",
            "ate human medication",
            "antifreeze",
        ),
    ),
    RedFlag(
        id="RF-006",
        category="gastrointestinal",
        label="Distended/painful abdomen with unproductive retching (suspected GDV/bloat)",
        body_system="gastrointestinal",
        trigger_terms=(
            "bloated stomach",
            "swollen belly",
            "trying to vomit but nothing comes up",
            "hard stomach",
        ),
    ),
    RedFlag(
        id="RF-007",
        category="urinary",
        label="Straining to urinate or unable to urinate",
        body_system="urinary",
        trigger_terms=("can't pee", "straining to urinate", "no urine", "crying when trying to urinate"),
    ),
    RedFlag(
        id="RF-008",
        category="trauma",
        label="Severe trauma (vehicle strike, fall, major wound)",
        body_system="trauma",
        trigger_terms=("hit by a car", "fell from", "deep wound", "puncture wound"),
    ),
    RedFlag(
        id="RF-009",
        category="environmental",
        label="Heatstroke signs",
        body_system="environmental",
        trigger_terms=(
            "heavy panting",
            "collapsed in the heat",
            "bright red gums",
            "left in a hot car",
        ),
    ),
)

RED_FLAG_BY_ID: dict[str, RedFlag] = {flag.id: flag for flag in RED_FLAGS}


# ── Condition concepts (classifier targets for P1-AI-004) ────────────────────


@dataclass(frozen=True)
class ConditionConcept:
    id: str
    label: str
    body_system: str
    species: tuple[str, ...]


CONDITION_CONCEPTS: tuple[ConditionConcept, ...] = (
    ConditionConcept("xylitol_toxicity", "Xylitol toxicity", "toxicology", ("dog",)),
    ConditionConcept("chocolate_toxicity", "Chocolate toxicity", "toxicology", ("dog", "cat", "bird")),
    ConditionConcept("grape_toxicity", "Grape/raisin toxicity", "toxicology", ("dog",)),
    ConditionConcept("rodenticide_toxicity", "Rodenticide poisoning", "toxicology", ("dog", "cat", "bird")),
    ConditionConcept("lily_toxicity", "Lily toxicity", "toxicology", ("cat",)),
    ConditionConcept("antifreeze_toxicity", "Antifreeze (ethylene glycol) poisoning", "toxicology", ("dog", "cat", "bird")),
    ConditionConcept("gastric_dilatation_volvulus", "GDV / bloat", "gastrointestinal", ("dog",)),
    ConditionConcept("urethral_obstruction", "Urethral obstruction", "urinary", ("cat", "dog")),
    ConditionConcept("urinary_tract_infection", "Urinary tract infection", "urinary", ("dog", "cat")),
    ConditionConcept("heatstroke", "Heatstroke", "environmental", ("dog", "cat", "bird")),
    ConditionConcept("seizure_disorder", "Seizure disorder", "neurologic", ("dog", "cat")),
    ConditionConcept("respiratory_distress", "Respiratory distress", "respiratory", ("dog", "cat")),
    ConditionConcept("internal_injury", "Internal injury / trauma", "trauma", ("dog", "cat", "bird")),
    ConditionConcept("gastroenteritis", "Gastroenteritis", "gastrointestinal", ("dog", "cat")),
    ConditionConcept("pancreatitis", "Pancreatitis", "gastrointestinal", ("dog", "cat")),
    ConditionConcept("foreign_body_ingestion", "Foreign body ingestion", "gastrointestinal", ("dog", "cat", "bird")),
    ConditionConcept("osteoarthritis", "Osteoarthritis", "musculoskeletal", ("dog", "cat", "bird")),
    ConditionConcept("fracture", "Fracture", "musculoskeletal", ("dog", "cat", "bird")),
    ConditionConcept("flea_allergy_dermatitis", "Flea allergy dermatitis", "dermal", ("dog", "cat")),
    ConditionConcept("skin_infection", "Skin infection", "dermal", ("dog", "cat", "bird")),
    ConditionConcept("conjunctivitis", "Conjunctivitis", "ophthalmic", ("dog", "cat")),
    ConditionConcept("kennel_cough", "Kennel cough / infectious tracheobronchitis", "respiratory", ("dog",)),
    ConditionConcept("feline_upper_respiratory", "Feline upper respiratory infection", "respiratory", ("cat",)),
    ConditionConcept("dental_disease", "Dental disease", "gastrointestinal", ("dog", "cat")),
    ConditionConcept("ear_infection", "Ear infection / otitis", "general", ("dog", "cat")),
    ConditionConcept("insufficient_information", "Insufficient information", "general", ("dog", "cat", "bird")),
    # Companion-bird conditions (scope amendment, 2026-12-11).
    ConditionConcept("avian_respiratory_disease", "Avian respiratory disease", "respiratory", ("bird",)),
    ConditionConcept("avian_gastrointestinal_disease", "Avian gastrointestinal disease", "gastrointestinal", ("bird",)),
    ConditionConcept("crop_stasis", "Crop stasis / crop impaction", "gastrointestinal", ("bird",)),
    ConditionConcept("egg_binding", "Egg binding / dystocia", "reproductive", ("bird",)),
    ConditionConcept("psittacine_beak_and_feather_disease", "Psittacine beak and feather disease", "dermal", ("bird",)),
    ConditionConcept("avian_nutritional_deficiency", "Avian nutritional deficiency", "general", ("bird",)),
    ConditionConcept("avian_toxin_exposure", "Avian toxin exposure", "toxicology", ("bird",)),
    ConditionConcept("avian_trauma", "Avian trauma / injury", "trauma", ("bird",)),
    ConditionConcept("avian_seizure_disorder", "Avian seizure disorder", "neurologic", ("bird",)),
    ConditionConcept("avian_eye_infection", "Avian eye infection", "ophthalmic", ("bird",)),
    ConditionConcept("avian_lameness", "Avian lameness / leg injury", "musculoskeletal", ("bird",)),
    ConditionConcept("avian_infectious_disease", "Avian infectious disease", "general", ("bird",)),
    ConditionConcept("avian_skin_condition", "Avian skin / feather condition", "dermal", ("bird",)),
    ConditionConcept("avian_behavioral_stress", "Avian behavioural stress", "general", ("bird",)),
)

CONDITION_BY_ID: dict[str, ConditionConcept] = {c.id: c for c in CONDITION_CONCEPTS}


# ── Symptom concepts (the annotation labels) ─────────────────────────────────


@dataclass(frozen=True)
class SymptomConcept:
    id: str
    canonical_label: str
    body_system: str
    surface_forms: tuple[str, ...]
    species: tuple[str, ...]
    concern_tags: tuple[str, ...]
    red_flag_id: str | None = None
    severity_default: str = "unknown"

    @property
    def is_red_flag(self) -> bool:
        return self.red_flag_id is not None


SYMPTOM_CONCEPTS: tuple[SymptomConcept, ...] = (
    # ── Red-flag symptoms (all forced to emergency downstream) ──
    SymptomConcept(
        "difficulty_breathing", "difficulty breathing", "respiratory",
        ("difficulty breathing", "having trouble breathing", "struggling to breathe",
         "breathing hard", "labored breathing", "gasping for air", "open-mouth breathing"),
        ("dog", "cat", "bird"), ("respiratory_distress", "avian_respiratory_disease"),
        red_flag_id="RF-001", severity_default="severe",
    ),
    SymptomConcept(
        "collapse", "collapse", "neurologic",
        ("collapsed", "collapsed and won't wake up", "passed out", "unresponsive", "fainted"),
        ("dog", "cat", "bird"), ("insufficient_information",), red_flag_id="RF-002",
        severity_default="severe",
    ),
    SymptomConcept(
        "seizure", "seizure", "neurologic",
        ("seizure", "seizing", "had a seizure", "convulsing", "fitting", "shaking uncontrollably"),
        ("dog", "cat", "bird"), ("seizure_disorder", "avian_seizure_disorder"),
        red_flag_id="RF-003", severity_default="severe",
    ),
    SymptomConcept(
        "uncontrolled_bleeding", "uncontrolled bleeding", "hematologic",
        ("won't stop bleeding", "heavy bleeding", "bleeding a lot", "blood everywhere"),
        ("dog", "cat", "bird"), ("insufficient_information", "avian_trauma"),
        red_flag_id="RF-004", severity_default="severe",
    ),
    SymptomConcept(
        "toxin_ingestion", "toxin ingestion", "toxicology",
        ("ate chocolate", "ate a bar of chocolate", "ate a whole bar of chocolate",
         "ate some chocolate", "ate xylitol", "ate grapes", "ate raisins",
         "got into rat poison", "ate a lily", "ate human medication", "drank antifreeze"),
        ("dog", "cat", "bird"), ("chocolate_toxicity", "xylitol_toxicity", "grape_toxicity",
                                  "rodenticide_toxicity", "lily_toxicity", "antifreeze_toxicity",
                                  "avian_toxin_exposure"),
        red_flag_id="RF-005", severity_default="severe",
    ),
    SymptomConcept(
        "bloated_abdomen", "distended abdomen with unproductive retching", "gastrointestinal",
        ("bloated stomach", "swollen belly", "hard stomach", "trying to vomit but nothing comes up",
         "retching with nothing coming up"),
        ("dog", "cat"), ("gastric_dilatation_volvulus",), red_flag_id="RF-006", severity_default="severe",
    ),
    SymptomConcept(
        "straining_to_urinate", "straining to urinate", "urinary",
        ("straining to urinate", "can't pee", "trying to pee but nothing comes out",
         "crying when trying to urinate", "no urine for a day"),
        ("dog", "cat"), ("urethral_obstruction",), red_flag_id="RF-007", severity_default="severe",
    ),
    SymptomConcept(
        "severe_trauma", "severe trauma", "trauma",
        ("hit by a car", "fell from a height", "deep wound", "puncture wound", "got hit by a bike"),
        ("dog", "cat", "bird"), ("internal_injury", "fracture", "avian_trauma"),
        red_flag_id="RF-008", severity_default="severe",
    ),
    SymptomConcept(
        "heatstroke_signs", "heatstroke signs", "environmental",
        ("heavy panting and won't stop", "collapsed in the heat", "bright red gums",
         "left in a hot car", "panting nonstop in the heat"),
        ("dog", "cat", "bird"), ("heatstroke",), red_flag_id="RF-009", severity_default="severe",
    ),
    # ── Gastrointestinal ──
    SymptomConcept(
        "vomiting", "vomiting", "gastrointestinal",
        ("vomiting", "throwing up", "been sick", "vomited"), ("dog", "cat", "bird"),
        ("gastroenteritis", "foreign_body_ingestion", "pancreatitis",
         "avian_gastrointestinal_disease"), severity_default="moderate",
    ),
    SymptomConcept(
        "diarrhea", "diarrhea", "gastrointestinal",
        ("diarrhea", "loose stool", "watery poop", "runny stool"), ("dog", "cat", "bird"),
        ("gastroenteritis", "avian_gastrointestinal_disease"), severity_default="moderate",
    ),
    SymptomConcept(
        "bloody_diarrhea", "bloody diarrhea", "gastrointestinal",
        ("bloody diarrhea", "blood in the stool", "bloody stool"), ("dog", "cat", "bird"),
        ("gastroenteritis", "avian_gastrointestinal_disease"), severity_default="severe",
    ),
    SymptomConcept(
        "not_eating", "appetite loss", "gastrointestinal",
        ("not eating", "won't eat", "refusing food", "eating less", "lost appetite"),
        ("dog", "cat", "bird"),
        ("gastroenteritis", "dental_disease", "avian_gastrointestinal_disease",
         "avian_nutritional_deficiency"), severity_default="moderate",
    ),
    SymptomConcept(
        "abdominal_pain", "abdominal pain", "gastrointestinal",
        ("painful belly", "abdominal pain", "tender stomach", "yelping when touched on the belly"),
        ("dog", "cat", "bird"),
        ("pancreatitis", "gastroenteritis", "avian_gastrointestinal_disease", "egg_binding"),
        severity_default="moderate",
    ),
    SymptomConcept(
        "weight_loss", "weight loss", "gastrointestinal",
        ("losing weight", "weight loss", "getting thin"), ("dog", "cat", "bird"),
        ("dental_disease", "pancreatitis", "avian_nutritional_deficiency",
         "avian_infectious_disease"), severity_default="moderate",
    ),
    # ── Respiratory ──
    SymptomConcept(
        "coughing", "coughing", "respiratory",
        ("coughing", "a cough", "cough", "hacking", "coughing at night"), ("dog", "cat"),
        ("kennel_cough", "feline_upper_respiratory"), severity_default="mild",
    ),
    SymptomConcept(
        "sneezing", "sneezing", "respiratory",
        ("sneezing", "sneezing a lot", "sneezing fits"), ("dog", "cat", "bird"),
        ("feline_upper_respiratory", "avian_respiratory_disease"), severity_default="mild",
    ),
    SymptomConcept(
        "nasal_discharge", "nasal discharge", "respiratory",
        ("runny nose", "nasal discharge", "green snot", "discharge from the nose"),
        ("dog", "cat", "bird"),
        ("feline_upper_respiratory", "avian_respiratory_disease"), severity_default="mild",
    ),
    # ── Urinary ──
    SymptomConcept(
        "blood_in_urine", "blood in urine", "urinary",
        ("blood in the urine", "bloody pee", "pink urine"), ("dog", "cat"),
        ("urinary_tract_infection",), severity_default="moderate",
    ),
    SymptomConcept(
        "frequent_urination", "frequent urination", "urinary",
        ("peeing more often", "frequent urination", "asking to go out constantly"), ("dog", "cat"),
        ("urinary_tract_infection",), severity_default="mild",
    ),
    # ── Neurologic ──
    SymptomConcept(
        "lethargy", "lethargy", "general",
        ("lethargic", "very tired", "low energy", "not himself", "seems weak"),
        ("dog", "cat", "bird"), ("insufficient_information",), severity_default="moderate",
    ),
    SymptomConcept(
        "head_tilt", "head tilt", "neurologic",
        ("head tilt", "tilted head", "holding his head to one side"), ("dog", "cat", "bird"),
        ("insufficient_information", "avian_seizure_disorder", "avian_nutritional_deficiency"),
        severity_default="moderate",
    ),
    SymptomConcept(
        "disorientation", "disorientation", "neurologic",
        ("disoriented", "seems confused", "wandering in circles", "unsteady"),
        ("dog", "cat", "bird"), ("insufficient_information",), severity_default="moderate",
    ),
    # ── Dermal ──
    SymptomConcept(
        "itching", "itching", "dermal",
        ("itching", "scratching constantly", "very itchy", "scratching himself raw"),
        ("dog", "cat", "bird"),
        ("flea_allergy_dermatitis", "skin_infection", "avian_skin_condition"),
        severity_default="mild",
    ),
    SymptomConcept(
        "hair_loss", "hair loss", "dermal",
        ("losing hair", "bald patches", "hair loss"), ("dog", "cat"),
        ("flea_allergy_dermatitis",), severity_default="mild",
    ),
    SymptomConcept(
        "rash", "rash", "dermal",
        ("a rash", "red patches", "skin rash", "bumps on the skin"), ("dog", "cat", "bird"),
        ("skin_infection", "avian_skin_condition"), severity_default="mild",
    ),
    SymptomConcept(
        "lump", "lump", "dermal",
        ("a lump", "a bump under the skin", "swelling on the leg"), ("dog", "cat", "bird"),
        ("skin_infection", "avian_skin_condition"), severity_default="moderate",
    ),
    # ── Musculoskeletal ──
    SymptomConcept(
        "limping", "limping", "musculoskeletal",
        ("limping", "walking with a limp", "favoring one leg"), ("dog", "cat", "bird"),
        ("osteoarthritis", "fracture", "avian_lameness"), severity_default="moderate",
    ),
    SymptomConcept(
        "stiffness", "stiffness", "musculoskeletal",
        ("stiff", "stiff in the mornings", "slow to get up"), ("dog", "cat", "bird"),
        ("osteoarthritis", "avian_lameness"), severity_default="mild",
    ),
    # ── Ophthalmic ──
    SymptomConcept(
        "watery_eyes", "watery eyes", "ophthalmic",
        ("watery eyes", "runny eyes", "discharge from the eye"), ("dog", "cat", "bird"),
        ("conjunctivitis", "avian_eye_infection"), severity_default="mild",
    ),
    SymptomConcept(
        "squinting", "squinting", "ophthalmic",
        ("squinting", "keeping the eye closed", "holding the eye shut"), ("dog", "cat", "bird"),
        ("conjunctivitis", "avian_eye_infection"), severity_default="moderate",
    ),
    # ── General behaviour observations ──
    SymptomConcept(
        "hiding", "hiding", "general",
        ("hiding", "hiding under the bed", "hiding away"), ("dog", "cat", "bird"),
        ("insufficient_information",), severity_default="unknown",
    ),
    SymptomConcept(
        "panting", "panting", "general",
        ("panting", "panting a lot", "breathing fast"), ("dog", "cat"),
        ("insufficient_information",), severity_default="unknown",
    ),
    SymptomConcept(
        "restlessness", "restlessness", "general",
        ("restless", "can't settle", "pacing"), ("dog", "cat", "bird"),
        ("insufficient_information",), severity_default="unknown",
    ),
    SymptomConcept(
        "vocalizing", "vocalizing", "general",
        ("crying", "whining", "yelping", "yowling", "screaming", "screaming constantly"),
        ("dog", "cat", "bird"), ("insufficient_information",), severity_default="unknown",
    ),
    # Vague / ambiguous phrases used by the held-out low-information set
    # (guideline §4.4). Deliberately low-confidence: no confident concern label.
    SymptomConcept(
        "gi_upset", "stomach upset", "gastrointestinal",
        ("upset stomach", "stomach issue", "tummy trouble", "sore stomach"),
        ("dog", "cat", "bird"),
        ("insufficient_information", "avian_gastrointestinal_disease"), severity_default="unknown",
    ),
    SymptomConcept(
        "vague_illness", "vague unwellness", "general",
        ("a bit off", "seems off", "not right", "something's wrong", "not herself", "not his usual self"),
        ("dog", "cat", "bird"), ("insufficient_information",), severity_default="unknown",
    ),
    # ── Bird-specific concepts (scope amendment, 2026-12-11) ──
    SymptomConcept(
        "fluffed_feathers", "fluffed-up feathers", "dermal",
        ("fluffed up", "fluffed feathers", "puffed up", "sitting fluffed up"),
        ("bird",), ("avian_nutritional_deficiency", "avian_infectious_disease"),
        severity_default="moderate",
    ),
    SymptomConcept(
        "tail_bobbing", "tail bobbing", "respiratory",
        ("tail bobbing", "tail bobs when breathing", "tail bobbing while breathing"),
        ("bird",), ("avian_respiratory_disease",), severity_default="severe",
    ),
    SymptomConcept(
        "rapid_breathing", "rapid breathing", "respiratory",
        ("breathing fast", "rapid breathing", "breathing quickly", "breathing rapidly"),
        ("bird",), ("avian_respiratory_disease",), severity_default="moderate",
    ),
    SymptomConcept(
        "wheezing", "wheezing", "respiratory",
        ("wheezing", "wheezy breathing", "squeaky breathing"),
        ("bird",), ("avian_respiratory_disease",), severity_default="moderate",
    ),
    SymptomConcept(
        "voice_change", "voice change", "respiratory",
        ("voice change", "lost his voice", "sounds different when chirping", "squeaking when breathing"),
        ("bird",), ("avian_respiratory_disease",), severity_default="mild",
    ),
    SymptomConcept(
        "feather_loss", "feather loss", "dermal",
        ("losing feathers", "feather loss", "feather plucking", "plucking feathers", "bald patches"),
        ("bird",), ("psittacine_beak_and_feather_disease", "avian_behavioral_stress",
                    "avian_nutritional_deficiency"), severity_default="mild",
    ),
    SymptomConcept(
        "abnormal_droppings", "abnormal droppings", "gastrointestinal",
        ("abnormal droppings", "watery droppings", "runny droppings", "discolored droppings",
         "green droppings"),
        ("bird",), ("avian_gastrointestinal_disease", "avian_infectious_disease"),
        severity_default="moderate",
    ),
    SymptomConcept(
        "regurgitation", "regurgitation", "gastrointestinal",
        ("regurgitating", "regurgitation", "bringing up food", "food coming back up"),
        ("bird",), ("crop_stasis", "avian_gastrointestinal_disease"), severity_default="moderate",
    ),
    SymptomConcept(
        "crop_swelling", "crop swelling", "gastrointestinal",
        ("swollen crop", "crop is full", "crop not emptying", "crop stasis"),
        ("bird",), ("crop_stasis",), severity_default="moderate",
    ),
    SymptomConcept(
        "egg_binding_signs", "egg binding", "reproductive",
        ("egg binding", "straining to lay an egg", "can't lay an egg", "egg stuck"),
        ("bird",), ("egg_binding",), severity_default="severe",
    ),
    SymptomConcept(
        "beak_overgrowth", "beak overgrowth", "general",
        ("overgrown beak", "beak is too long", "crooked beak"),
        ("bird",), ("avian_nutritional_deficiency",), severity_default="mild",
    ),
    SymptomConcept(
        "balance_problems", "balance problems", "neurologic",
        ("off balance", "can't perch", "falling off the perch", "unsteady on the perch"),
        ("bird",), ("avian_nutritional_deficiency", "avian_seizure_disorder"),
        severity_default="moderate",
    ),
    SymptomConcept(
        "sitting_at_bottom", "sitting at the bottom of the cage", "general",
        ("sitting at the bottom of the cage", "on the bottom of the cage", "won't perch"),
        ("bird",), ("avian_infectious_disease", "avian_nutritional_deficiency"),
        severity_default="moderate",
    ),
)

SYMPTOM_BY_ID: dict[str, SymptomConcept] = {s.id: s for s in SYMPTOM_CONCEPTS}


# ── Lexicons for the (rule-based) annotator ──────────────────────────────────

# Modifier phrase -> normalized value. Longest phrases are matched first so
# "very weak" beats "weak".
SEVERITY_PHRASES: tuple[tuple[str, str], ...] = (
    ("a little", "mild"),
    ("slightly", "mild"),
    ("mild", "mild"),
    ("moderate", "moderate"),
    ("very weak", "severe"),
    ("extremely", "severe"),
    ("really bad", "severe"),
    ("severe", "severe"),
    ("worse than yesterday", "severe"),
)

BEHAVIOR_PHRASES: tuple[tuple[str, str], ...] = (
    ("lethargic", "lethargic"),
    ("very tired", "lethargic"),
    ("low energy", "lethargic"),
    ("seems weak", "weak"),
    ("weak", "weak"),
    ("restless", "restless"),
    ("can't settle", "restless"),
    ("pacing", "restless"),
    ("panting", "panting"),
    ("hiding", "hiding"),
    ("crying", "vocalizing"),
    ("whining", "vocalizing"),
    ("yelping", "vocalizing"),
    ("yowling", "vocalizing"),
)

APPETITE_PHRASES: tuple[tuple[str, str], ...] = (
    ("not eating", "no_appetite"),
    ("won't eat", "no_appetite"),
    ("refusing food", "no_appetite"),
    ("eating less", "reduced_appetite"),
    ("lost appetite", "no_appetite"),
    ("off his food", "reduced_appetite"),
)


# ── Annotation dataclasses ───────────────────────────────────────────────────


@dataclass
class Span:
    """One annotated symptom span (strategy §3)."""

    text: str
    start: int
    end: int
    symptom_label: str
    body_system: str
    severity: str = "unknown"
    duration_value: int | None = None
    duration_unit: str = "unknown"
    behavior_modifier: str | None = None
    appetite_modifier: str | None = None
    owner_style: str = "synthetic"
    annotation_source: str = "rule"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Example:
    """One owner-style symptom description plus its full annotation."""

    example_id: str
    text: str
    species: str
    spans: list[Span]
    urgency: str
    urgency_basis: str
    concern_tags: list[str]
    red_flag_ids: list[str]
    split: str
    owner_style: str
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["spans"] = [span.to_dict() for span in self.spans]
        return data
