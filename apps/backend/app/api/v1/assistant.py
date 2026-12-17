"""PawCare — retrieval-only assistant API (C-10, MVS-4).

Trace: FR-07.2, FR-07.4, FR-07.6; SDS §4.4, §5.5.

The ``sessions/{id}/messages`` path matches the specified TC-RAG-01 contract.
The handler is stateless: ``session_id`` is echoed back for UI grouping, but no
session or message rows are stored in MVS-4.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.pet import Pet
from app.models.user import User
from app.schemas.chat import AssistantMessageCreate, AssistantMessageRead
from app.services.assistant import answer_question

router = APIRouter(prefix="/assistant", tags=["assistant"])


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


@router.post("/sessions/{session_id}/messages", response_model=AssistantMessageRead)
def post_message(
    session_id: str = Path(min_length=1, max_length=80),
    payload: AssistantMessageCreate = ...,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssistantMessageRead:
    """Return cited KB passages and a disclaimer, even if an LLM would fail."""
    pet = _get_owned_pet_or_404(db, current_user, payload.pet_id)
    return AssistantMessageRead(**answer_question(db, payload, pet.species.value, session_id))


@router.get("/ping")
def ping() -> dict[str, str]:
    """Router health probe; kept alongside the real endpoint."""
    return {"status": "ok", "router": "assistant"}
