"""PawCare — SymptomAssessment ORM model (T-08).

Trace: FR-05.5, DR-06, DR-07, SDS §5.1, §9.1 WP 5.
Assessments are immutable once saved; only owner-triggered deletion (FR-11.2)
or cascading pet deletion removes rows.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.pet import Pet


class UrgencyLevel(str, Enum):
    HOME_CARE = "home_care"
    ROUTINE = "routine"
    URGENT = "urgent"
    EMERGENCY = "emergency"


class SymptomAssessment(Base):
    __tablename__ = "symptom_assessments"
    __table_args__ = (
        Index("ix_symptom_assessments_pet_created", "pet_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    pet_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("pets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    input_text: Mapped[str] = mapped_column(Text, nullable=False)
    structured_inputs: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    extracted_symptoms: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    predicted_concerns: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    urgency: Mapped[UrgencyLevel] = mapped_column(
        SAEnum(UrgencyLevel, values_callable=lambda enum_cls: [item.value for item in enum_cls]),
        nullable=False,
        index=True,
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    basis: Mapped[str] = mapped_column(String(120), nullable=False)
    model_urgency: Mapped[str] = mapped_column(String(20), nullable=False)
    red_flag_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    uncertainty: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    uncertainty_statement: Mapped[str | None] = mapped_column(Text, nullable=True)
    when_to_see_vet: Mapped[str] = mapped_column(Text, nullable=False)
    disclaimers: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    rule_set_version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    pet: Mapped[Pet] = relationship(back_populates="assessments")
