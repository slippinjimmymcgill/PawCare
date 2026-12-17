"""PawCare — Symptom assessment API schemas.

Trace: FR-04, FR-05, FR-06, FR-10; SDS §4.2, §4.3, §5.2.

The request shape accepts free text, optional structured fields, or both. The
response shape deliberately carries the safety fields (urgency, uncertainty,
disclaimers, vet guidance, rule-set version) in one object so a client cannot
show a concern without them.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


DurationUnit = Literal["hours", "days", "weeks"]
Severity = Literal["mild", "moderate", "severe", "unknown"]
Appetite = Literal["no_appetite", "reduced_appetite"]
Behavior = Literal["lethargic", "weak", "restless", "panting", "hiding", "vocalizing"]
Urgency = Literal["home_care", "routine", "urgent", "emergency"]


class AssessmentDuration(BaseModel):
    value: int = Field(ge=0, le=365)
    unit: DurationUnit = "days"


class StructuredInputsPayload(BaseModel):
    duration: AssessmentDuration | None = None
    severity: Severity | None = None
    appetite: Appetite | None = None
    behavior: Behavior | None = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> StructuredInputsPayload:
        if not any((self.duration, self.severity, self.appetite, self.behavior)):
            raise ValueError(
                "structured inputs must include duration, severity, appetite, or behavior"
            )
        return self


class AssessmentCreate(BaseModel):
    pet_id: str = Field(min_length=1, max_length=36)
    text: str = Field(default="", max_length=4000)
    structured: StructuredInputsPayload | None = None

    @model_validator(mode="after")
    def text_or_structured_required(self) -> AssessmentCreate:
        if not self.text.strip() and self.structured is None:
            raise ValueError(
                "Provide a symptom description or at least one structured field "
                "(duration, severity, appetite, or behavior)."
            )
        return self


class ConcernRead(BaseModel):
    condition_id: str
    label: str
    body_system: str
    rank: int
    confidence: float = Field(ge=0.0, le=1.0)
    score: float | None = None
    supporting_symptoms: list[str] = Field(default_factory=list)


class AssessmentSource(BaseModel):
    n: int
    title: str
    author: str | None = None
    license: str
    citation: str
    url: str
    text: str
    score: float | None = None


class AssessmentRead(BaseModel):
    """One assessment result. ``saved=False`` means persistence failed but the
    safety-relevant guidance is still returned (SDS §4.3)."""

    id: str
    pet_id: str
    saved: bool
    created_at: datetime | None = None
    input_text: str
    urgency: Urgency
    basis: str
    model_urgency: str
    confidence: float = Field(ge=0.0, le=1.0)
    concerns: list[ConcernRead] = Field(default_factory=list)
    red_flag_ids: list[str] = Field(default_factory=list)
    uncertainty: bool
    uncertainty_statement: str | None = None
    disclaimers: list[str] = Field(default_factory=list)
    when_to_see_vet: str
    rule_set_version: str
    sources: list[AssessmentSource] = Field(default_factory=list)
    notice: str | None = None
    extracted_symptoms: list[dict[str, Any]] = Field(default_factory=list)
    structured_inputs: dict[str, Any] | None = None

    model_config = {"from_attributes": True}
