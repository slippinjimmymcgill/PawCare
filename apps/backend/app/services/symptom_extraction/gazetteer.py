"""Gazetteer for the P1-AI-003 symptom NER baseline.

Task: P1-AI-003. Trace: requirements.md FR-04.

Entries come from three auditable sources: the P1-AI-002 taxonomy's surface
forms, the P0-RAG-001 red-flag trigger terms, and a small manually reviewed
alias lexicon for common owner spelling/idiom variation. No external NER model
or new dependency is needed for the baseline.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.symptom_dataset.taxonomy import RED_FLAGS, SYMPTOM_CONCEPTS
from app.services.symptom_extraction.normalization import normalize_phrase


@dataclass(frozen=True)
class GazetteerEntry:
    phrase: str
    symptom_id: str
    species: tuple[str, ...]
    match_type: str
    source: str


_ALIASES: tuple[tuple[str, str], ...] = (
    ("vomit", "vomiting"),
    ("vomited", "vomiting"),
    ("vomitting", "vomiting"),
    ("threw up", "vomiting"),
    ("throw up", "vomiting"),
    ("puked", "vomiting"),
    ("puking", "vomiting"),
    ("diarrhoea", "diarrhea"),
    ("loose stools", "diarrhea"),
    ("trouble breathing", "difficulty_breathing"),
    ("cant breathe", "difficulty_breathing"),
    ("fit", "seizure"),
    ("fits", "seizure"),
    ("can't urinate", "straining_to_urinate"),
    ("not able to pee", "straining_to_urinate"),
    ("off food", "not_eating"),
    ("scratch a lot", "itching"),
)

_RED_FLAG_CONCEPT_BY_ID = {
    concept.red_flag_id: concept for concept in SYMPTOM_CONCEPTS if concept.red_flag_id
}


def _build_entries() -> tuple[GazetteerEntry, ...]:
    seen: set[tuple[str, str]] = set()
    entries: list[GazetteerEntry] = []

    def add(phrase: str, symptom_id: str, source: str, match_type: str = "exact") -> None:
        normalized = normalize_phrase(phrase)
        key = (normalized, symptom_id)
        if not normalized or key in seen:
            return
        seen.add(key)
        concept = next(concept for concept in SYMPTOM_CONCEPTS if concept.id == symptom_id)
        entries.append(GazetteerEntry(normalized, symptom_id, concept.species, match_type, source))

    for concept in SYMPTOM_CONCEPTS:
        for surface in concept.surface_forms:
            add(surface, concept.id, "taxonomy")

    for flag in RED_FLAGS:
        concept = _RED_FLAG_CONCEPT_BY_ID[flag.id]
        for trigger in flag.trigger_terms:
            add(trigger, concept.id, "safety_rules")

    for alias, symptom_id in _ALIASES:
        add(alias, symptom_id, "alias_lexicon", "alias")

    return tuple(sorted(entries, key=lambda entry: -len(entry.phrase.split())))


GAZETTEER: tuple[GazetteerEntry, ...] = _build_entries()


def gazetteer_for(species: str) -> tuple[GazetteerEntry, ...]:
    return tuple(entry for entry in GAZETTEER if species in entry.species)


def phrases_by_token_count(species: str) -> dict[int, tuple[GazetteerEntry, ...]]:
    grouped: dict[int, list[GazetteerEntry]] = {}
    for entry in gazetteer_for(species):
        grouped.setdefault(len(entry.phrase.split()), []).append(entry)
    return {count: tuple(entries) for count, entries in grouped.items()}
