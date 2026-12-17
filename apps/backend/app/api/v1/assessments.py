"""PawCare — Symptom assessment API (C-05).

Trace: FR-04, FR-05, FR-06, FR-10; SDS §4.3, §5.2.

The endpoint is authenticated and owner-scoped, returns one complete safety
result, and persists it to ``symptom_assessments`` (T-08). A database failure
never withholds the result: the response carries ``saved=False`` instead.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.pet import Pet
from app.models.symptom_assessment import SymptomAssessment, UrgencyLevel
from app.models.user import User
from app.schemas.symptom_assessment import AssessmentCreate, AssessmentRead
from app.services.assessment import run_assessment

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assessments", tags=["assessments"])


def _get_owned_pet_or_404(db: Session, current_user: User, pet_id: str) -> Pet:
    pet = db.scalar(
        select(Pet).where(
            Pet.id == pet_id,
            Pet.user_id == current_user.id,
            Pet.deleted_at.is_(None),
        )
    )
    if pet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pet not found")
    return pet


def _read_from_model(record: SymptomAssessment) -> AssessmentRead:
    return AssessmentRead(
        id=record.id,
        pet_id=record.pet_id,
        saved=True,
        created_at=record.created_at,
        input_text=record.input_text,
        urgency=record.urgency.value if isinstance(record.urgency, UrgencyLevel) else record.urgency,
        basis=record.basis,
        model_urgency=record.model_urgency,
        confidence=record.confidence,
        concerns=record.predicted_concerns or [],
        red_flag_ids=record.red_flag_ids or [],
        uncertainty=record.uncertainty,
        uncertainty_statement=record.uncertainty_statement,
        disclaimers=record.disclaimers or [],
        when_to_see_vet=record.when_to_see_vet,
        rule_set_version=record.rule_set_version,
        sources=[],
        notice=None,
        extracted_symptoms=record.extracted_symptoms or [],
        structured_inputs=record.structured_inputs,
    )


def _result_to_read(result: dict[str, Any], pet_id: str, saved: bool) -> AssessmentRead:
    forwarded = {
        key: value
        for key, value in result.items()
        if key not in {"created_at", "saved", "pet_id"}
    }
    return AssessmentRead(
        pet_id=pet_id,
        saved=saved,
        created_at=result.get("created_at"),
        **forwarded,
    )


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AssessmentRead)
def create_assessment(
    payload: AssessmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssessmentRead:
    """Run, safety-check and persist one symptom assessment for an owned pet."""
    pet = _get_owned_pet_or_404(db, current_user, payload.pet_id)
    result = run_assessment(payload, pet.species.value, db)

    # A fail-safe result is not a clinical finding and must not enter history.
    if result.get("notice"):
        return _result_to_read(result, pet.id, saved=False)

    created_at: datetime = result.get("created_at") or datetime.now(UTC)
    record = SymptomAssessment(
        id=result["id"],
        pet_id=pet.id,
        input_text=result["input_text"],
        structured_inputs=result["structured_inputs"],
        extracted_symptoms=result["extracted_symptoms"],
        predicted_concerns=result["concerns"],
        urgency=UrgencyLevel(result["urgency"]),
        confidence=result["confidence"],
        basis=result["basis"],
        model_urgency=result["model_urgency"],
        red_flag_ids=result["red_flag_ids"],
        uncertainty=result["uncertainty"],
        uncertainty_statement=result["uncertainty_statement"],
        when_to_see_vet=result["when_to_see_vet"],
        disclaimers=result["disclaimers"],
        rule_set_version=result["rule_set_version"],
        created_at=created_at,
    )

    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        logger.exception("Assessment computed but persistence failed; returning saved=false")
        result["created_at"] = created_at
        return _result_to_read(result, pet.id, saved=False)

    result["created_at"] = record.created_at
    return _result_to_read(result, pet.id, saved=True)


@router.get("/pets/{pet_id}", response_model=list[AssessmentRead])
def list_assessments_for_pet(
    pet_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AssessmentRead]:
    """Reverse-chronological assessment history for an owned, non-archived pet."""
    pet = _get_owned_pet_or_404(db, current_user, pet_id)
    records = db.scalars(
        select(SymptomAssessment)
        .where(SymptomAssessment.pet_id == pet.id)
        .order_by(SymptomAssessment.created_at.desc(), SymptomAssessment.id.desc())
    ).all()
    return [_read_from_model(record) for record in records]


@router.get("/ping")
def ping() -> dict[str, str]:
    """Router health probe; kept alongside the real endpoints."""
    return {"status": "ok", "router": "assessments"}


@router.get("/{assessment_id}", response_model=AssessmentRead)
def get_assessment(
    assessment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssessmentRead:
    """Retrieve one assessment by id, scoped to the owner of its pet."""
    record = db.scalar(
        select(SymptomAssessment)
        .join(Pet)
        .where(
            SymptomAssessment.id == assessment_id,
            Pet.user_id == current_user.id,
            Pet.deleted_at.is_(None),
        )
    )
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")
    return _read_from_model(record)
