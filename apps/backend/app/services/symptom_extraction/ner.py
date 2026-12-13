"""Rule-based NER with conservative fuzzy fallback.

Task: P1-AI-003. Trace: requirements.md FR-04.

Exact and alias gazetteer hits are preferred. Fuzzy matching is limited to
multi-token phrases above a similarity threshold, so single common words are
never guessed into symptom labels.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.services.symptom_extraction.gazetteer import (
    GazetteerEntry,
    gazetteer_for,
    phrases_by_token_count,
)
from app.services.symptom_extraction.normalization import NormalizedText

_TOKEN_RE = re.compile(r"\S+")
_FUZZY_THRESHOLD = 0.84
_FUZZY_MIN_CHARS = 7


@dataclass(frozen=True)
class EntityMatch:
    start: int
    end: int
    symptom_id: str
    matched_phrase: str
    match_type: str
    confidence: float
    source: str


def _is_word_boundary(text: str, start: int, end: int) -> bool:
    before = text[start - 1] if start > 0 else " "
    after = text[end] if end < len(text) else " "
    return not (before.isalnum() or before == "'") and not (after.isalnum() or after == "'")


def _exact_matches(text: str, species: str) -> list[EntityMatch]:
    matches: list[EntityMatch] = []
    for entry in gazetteer_for(species):
        cursor = 0
        while True:
            index = text.find(entry.phrase, cursor)
            if index == -1:
                break
            end = index + len(entry.phrase)
            if _is_word_boundary(text, index, end):
                matches.append(
                    EntityMatch(
                        start=index,
                        end=end,
                        symptom_id=entry.symptom_id,
                        matched_phrase=entry.phrase,
                        match_type=entry.match_type,
                        confidence=1.0 if entry.match_type == "exact" else 0.95,
                        source=entry.source,
                    )
                )
            cursor = index + 1
    return matches


def _uncovered_ranges(text: str, matches: list[EntityMatch]) -> list[tuple[int, int]]:
    covered = sorted((match.start, match.end) for match in matches)
    ranges: list[tuple[int, int]] = []
    cursor = 0
    for start, end in covered:
        if start > cursor:
            ranges.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < len(text):
        ranges.append((cursor, len(text)))
    return ranges


def _fuzzy_matches(text: str, species: str, exact: list[EntityMatch]) -> list[EntityMatch]:
    grouped = phrases_by_token_count(species)
    matches: list[EntityMatch] = []
    for range_start, range_end in _uncovered_ranges(text, exact):
        tokens = [
            (token.group(), token.start(), token.end())
            for token in _TOKEN_RE.finditer(text, range_start, range_end)
        ]
        for size in range(2, min(5, len(tokens)) + 1):
            for index in range(len(tokens) - size + 1):
                window_tokens = tokens[index : index + size]
                window = " ".join(token[0] for token in window_tokens)
                if len(window.replace(" ", "")) < _FUZZY_MIN_CHARS:
                    continue
                best_entry: GazetteerEntry | None = None
                best_ratio = _FUZZY_THRESHOLD
                for entry in grouped.get(size, ()):
                    ratio = SequenceMatcher(None, entry.phrase, window, autojunk=False).ratio()
                    if ratio > best_ratio:
                        best_entry = entry
                        best_ratio = ratio
                if best_entry is not None:
                    matches.append(
                        EntityMatch(
                            start=window_tokens[0][1],
                            end=window_tokens[-1][2],
                            symptom_id=best_entry.symptom_id,
                            matched_phrase=window,
                            match_type="fuzzy",
                            confidence=round(best_ratio, 4),
                            source="fuzzy_fallback",
                        )
                    )
    return matches


def _select(matches: list[EntityMatch]) -> list[EntityMatch]:
    ordered = sorted(
        matches,
        key=lambda match: (
            match.start,
            -(match.end - match.start),
            -match.confidence,
            match.symptom_id,
        ),
    )
    chosen: list[EntityMatch] = []
    for match in ordered:
        if any(match.start < other.end and other.start < match.end for other in chosen):
            continue
        chosen.append(match)
    return sorted(chosen, key=lambda match: match.start)


def extract_matches(normalized: NormalizedText, species: str) -> list[EntityMatch]:
    exact = _exact_matches(normalized.text, species)
    return _select(exact + _fuzzy_matches(normalized.text, species, exact))
