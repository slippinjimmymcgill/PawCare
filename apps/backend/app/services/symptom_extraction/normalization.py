"""Offset-preserving text normalization for owner-written symptom descriptions.

Task: P1-AI-003. Trace: requirements.md FR-04,
docs/design/symptom-dataset-strategy.md §4.

The normalized string is used for gazetteer matching; the offset map keeps every
match traceable to the original text so extracted entities carry real offsets.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

_TRANSLATION = str.maketrans(
    {
        "\u2019": "'",
        "\u2018": "'",
        "\u02bc": "'",
        "`": "'",
        "\u2013": " ",
        "\u2014": " ",
        "\u00a0": " ",
    }
)


@dataclass(frozen=True)
class NormalizedText:
    text: str
    offsets: tuple[int, ...]

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        if not self.offsets or start >= end:
            return 0, 0
        return self.offsets[start], self.offsets[end - 1] + 1


def normalize_phrase(phrase: str) -> str:
    return normalize_text(phrase).text.strip()


def normalize_text(text: str) -> NormalizedText:
    cleaned = unicodedata.normalize("NFKC", text).translate(_TRANSLATION).lower()
    chars: list[str] = []
    offsets: list[int] = []
    pending_space: int | None = None
    for index, char in enumerate(cleaned):
        if char.isalnum() or char in "'!.?":
            if pending_space is not None:
                chars.append(" ")
                offsets.append(pending_space)
                pending_space = None
            chars.append(char)
            offsets.append(index)
        elif chars and pending_space is None:
            pending_space = index
    if pending_space is not None and chars and chars[-1] != " ":
        chars.append(" ")
        offsets.append(pending_space)
    return NormalizedText("".join(chars), tuple(offsets))
