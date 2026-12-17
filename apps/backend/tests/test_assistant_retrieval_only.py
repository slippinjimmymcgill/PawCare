"""PawCare — MVS-4 retrieval-only assistant tests (TC-RAG-01).

Trace: TPVR §8.1; FR-07.2, FR-07.4, FR-07.6; SDS §4.4, §5.5.
"""

from __future__ import annotations

import time
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.services.assistant as assistant_service
from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.knowledge_base.embeddings import HashingEmbeddingProvider
from app.services.knowledge_base.indexer import index_batch
from app.services.knowledge_base.pipeline import DEFAULT_OUT_DIR

HASHING_384 = HashingEmbeddingProvider(384)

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
    settings = Settings(EMBEDDING_PROVIDER="hashing", EMBEDDING_DIM=384)
    monkeypatch.setattr(assistant_service, "get_settings", lambda: settings)


def register(prefix: str = "chat_owner") -> dict[str, str]:
    email = f"{prefix}_{uuid.uuid4().hex[:12]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Chat Owner", "email": email, "password": "Password123!"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_pet(headers: dict[str, str], species: str = "dog") -> str:
    response = client.post(
        "/api/v1/pets",
        json={"name": "Chat Pet", "species": species, "sex": "male"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def seed_kb() -> None:
    db = TestingSessionLocal()
    try:
        index_batch(db, DEFAULT_OUT_DIR, HASHING_384)
    finally:
        db.close()


def ask(headers: dict[str, str], pet_id: str, question: str, **extra):
    return client.post(
        "/api/v1/assistant/sessions/demo-session/messages",
        json={"pet_id": pet_id, "question": question, **extra},
        headers=headers,
    )


def test_retrieval_only_answer_has_cited_passages_and_disclaimer():
    seed_kb()
    headers = register()
    pet_id = create_pet(headers)

    started = time.perf_counter()
    response = ask(headers, pet_id, "What should I know about chocolate poisoning in dogs?")
    elapsed = time.perf_counter() - started

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "retrieval_only"
    assert body["sources"], "expected at least one cited KB passage"
    assert body["disclaimers"]
    assert "diagnosis" in body["disclaimers"][0].lower()
    assert body["notice"]
    assert body["elapsed_ms"] < 10_000
    assert elapsed < 10.0

    for n, source in enumerate(body["sources"], start=1):
        assert source["n"] == n
        assert source["title"]
        assert source["license"]
        assert source["citation"]
        assert source["text"]
        assert "dog" in source["species_applicability"]


def test_species_filtered_citations():
    seed_kb()
    headers = register()
    cat_id = create_pet(headers, species="cat")

    response = ask(headers, cat_id, "cat difficulty breathing and lethargy")
    assert response.status_code == 200, response.text
    sources = response.json()["sources"]
    assert sources
    assert all("cat" in source["species_applicability"] for source in sources)


@pytest.mark.parametrize("failure", ["timeout", "rate_limit", "server_error"])
def test_simulated_provider_failure_degrades_within_ten_seconds(failure):
    seed_kb()
    headers = register(f"chat_{failure}")
    pet_id = create_pet(headers)

    started = time.perf_counter()
    response = ask(
        headers,
        pet_id,
        "My dog is vomiting, what should I do?",
        simulated_failure=failure,
    )
    elapsed = time.perf_counter() - started

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "retrieval_only"
    assert body["sources"]
    assert body["disclaimers"]
    assert "no generated summary" in body["notice"].lower()
    assert body["elapsed_ms"] < 10_000
    assert elapsed < 10.0


def test_assistant_ownership_and_authentication_guards():
    owner = register("chat_owner_a")
    stranger = register("chat_owner_b")
    pet_id = create_pet(owner)

    foreign = ask(stranger, pet_id, "Is this emergency?")
    assert foreign.status_code == 404, foreign.text

    anonymous = client.post(
        "/api/v1/assistant/sessions/demo-session/messages",
        json={"pet_id": pet_id, "question": "Is this emergency?"},
    )
    assert anonymous.status_code == 401, anonymous.text


def test_assistant_rejects_empty_question():
    headers = register()
    pet_id = create_pet(headers)

    response = ask(headers, pet_id, "   ")
    assert response.status_code == 422, response.text
