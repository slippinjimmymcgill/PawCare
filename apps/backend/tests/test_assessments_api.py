"""PawCare — MVS-3 assessment API tests (TC-TRI-04, TC-DASH-04).

Trace: TPVR §8.1; FR-04.1, FR-05.4, FR-05.5, FR-10.4; SDS §4.3, §5.2.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.services.assessment as assessment_service
from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

app.dependency_overrides.clear()


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def offline_retrieval(monkeypatch):
    """Keep the assessment path local: no model download, no network."""
    settings = Settings(EMBEDDING_PROVIDER="hashing", EMBEDDING_DIM=384)
    monkeypatch.setattr(assessment_service, "get_settings", lambda: settings)


def register(prefix: str = "assess_owner") -> dict[str, str]:
    email = f"{prefix}_{uuid.uuid4().hex[:12]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Assessment Owner", "email": email, "password": "Password123!"},
    )
    assert response.status_code == 201, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_pet(headers: dict[str, str], species: str = "dog") -> str:
    response = client.post(
        "/api/v1/pets",
        json={"name": "Demo Pet", "species": species, "sex": "male"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_post_assessment_returns_complete_result_persists_and_updates_dashboard():
    headers = register()
    pet_id = create_pet(headers)

    response = client.post(
        "/api/v1/assessments",
        json={
            "pet_id": pet_id,
            "text": "My dog ate chocolate and is vomiting.",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["saved"] is True
    assert body["pet_id"] == pet_id
    assert body["urgency"] == "emergency"
    assert "RF-005" in body["red_flag_ids"]
    assert body["concerns"] and body["concerns"][0]["confidence"] <= 1.0
    assert body["when_to_see_vet"]
    assert body["rule_set_version"]
    assert body["disclaimers"] and "diagnosis" in body["disclaimers"][0].lower()

    listed = client.get(f"/api/v1/assessments/pets/{pet_id}", headers=headers)
    assert listed.status_code == 200, listed.text
    assert [item["id"] for item in listed.json()] == [body["id"]]

    fetched = client.get(f"/api/v1/assessments/{body['id']}", headers=headers)
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["urgency"] == "emergency"

    dashboard = client.get(f"/api/v1/dashboard/pets/{pet_id}/summary", headers=headers)
    assert dashboard.status_code == 200, dashboard.text
    assessments = dashboard.json()["assessments"]
    assert any(item["id"] == body["id"] for item in assessments)
    assert any(item["urgency"] == "emergency" for item in assessments)


def test_assessment_accepts_structured_only_input():
    headers = register()
    pet_id = create_pet(headers, species="cat")

    response = client.post(
        "/api/v1/assessments",
        json={
            "pet_id": pet_id,
            "structured": {
                "duration": {"value": 2, "unit": "days"},
                "severity": "moderate",
                "appetite": "reduced_appetite",
                "behavior": "lethargic",
            },
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["saved"] is True
    assert body["urgency"] in {"home_care", "routine", "urgent", "emergency"}
    assert body["disclaimers"]


def test_assessment_ownership_and_authentication_guards():
    owner = register("assess_owner_a")
    stranger = register("assess_owner_b")
    pet_id = create_pet(owner)

    foreign_post = client.post(
        "/api/v1/assessments",
        json={"pet_id": pet_id, "text": "Vomiting since yesterday."},
        headers=stranger,
    )
    assert foreign_post.status_code == 404, foreign_post.text

    foreign_list = client.get(f"/api/v1/assessments/pets/{pet_id}", headers=stranger)
    assert foreign_list.status_code == 404, foreign_list.text

    anonymous = client.post(
        "/api/v1/assessments",
        json={"pet_id": pet_id, "text": "Vomiting since yesterday."},
    )
    assert anonymous.status_code == 401, anonymous.text


def test_assessment_rejects_empty_submission():
    headers = register()
    pet_id = create_pet(headers)

    response = client.post(
        "/api/v1/assessments",
        json={"pet_id": pet_id, "text": "   "},
        headers=headers,
    )
    assert response.status_code == 422, response.text


def test_db_write_failure_still_returns_saved_false_result(monkeypatch):
    headers = register("assess_db_fail")
    pet_id = create_pet(headers)

    def failing_commit(self):
        raise RuntimeError("simulated database outage")

    monkeypatch.setattr(Session, "commit", failing_commit)
    try:
        response = client.post(
            "/api/v1/assessments",
            json={"pet_id": pet_id, "text": "My dog ate chocolate and is vomiting."},
            headers=headers,
        )
    finally:
        monkeypatch.undo()

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["saved"] is False
    assert body["urgency"] == "emergency"
    assert body["disclaimers"]
    assert body["rule_set_version"]

    history = client.get(f"/api/v1/assessments/pets/{pet_id}", headers=headers)
    assert history.json() == []


def test_pipeline_failure_returns_conservative_safe_result(monkeypatch):
    def broken_models():
        raise RuntimeError("model artefact unavailable")

    monkeypatch.setattr(assessment_service, "load_assessment_models", broken_models)
    result = assessment_service.run_assessment(
        assessment_service.AssessmentCreate(pet_id="p1", text="Not feeling well"),
        "dog",
    )
    assert result["saved"] is False
    assert result["urgency"] == "urgent"
    assert result["uncertainty"] is True
    assert result["notice"]
    assert result["disclaimers"]
