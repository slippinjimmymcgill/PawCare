"""PawCare — retrieval-only assistant API schemas.

Trace: FR-07.2, FR-07.4, FR-07.6; SDS §4.4, §5.5.

MVS-4 is deliberately stateless. ``session_id`` is accepted in the URL because
the specified contract uses a session-shaped path, but the server stores no
session or message rows: each request returns cited passages from the knowledge
base plus the standard disclaimer. This is also the tested fallback when an LLM
provider is unavailable (SRS §9.2).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

SimulatedFailure = Literal["timeout", "rate_limit", "server_error"]


class AssistantMessageCreate(BaseModel):
    pet_id: str = Field(min_length=1, max_length=36)
    question: str = Field(min_length=1, max_length=2000)
    simulated_failure: SimulatedFailure | None = None

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be blank")
        return value.strip()


class AssistantSourceRead(BaseModel):
    n: int
    title: str
    author: str | None = None
    license: str
    citation: str
    url: str
    text: str
    species_applicability: list[str] = Field(default_factory=list)
    score: float | None = None


class AssistantMessageRead(BaseModel):
    message_id: str
    pet_id: str
    session_id: str
    mode: Literal["retrieval_only"]
    answer: str
    sources: list[AssistantSourceRead] = Field(default_factory=list)
    disclaimers: list[str] = Field(default_factory=list)
    notice: str | None = None
    elapsed_ms: int = 0
