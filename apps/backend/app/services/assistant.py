"""PawCare — retrieval-only assistant service (C-10, MVS-4).

Trace: FR-07.2, FR-07.4, FR-07.6, NFR-AVL-01; SDS §4.4, §5.5, §9.1 WP 8.

No LLM is called. The service returns the retrieved KB passages themselves,
with title/author/licence/citation taken from the chunk records, and always
includes the standard disclaimer. A simulated timeout, 429 or 5xx therefore
degrades to the same useful answer instead of an error. The deterministic
hashing provider is used for the MVS path so retrieval stays local and fast;
a production RAG service can inject a different provider.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.chat import AssistantMessageCreate
from app.services.knowledge_base.embeddings import EmbeddingProvider, HashingEmbeddingProvider
from app.services.knowledge_base.indexer import load_batch_artifacts, semantic_search
from app.services.knowledge_base.pipeline import DEFAULT_OUT_DIR
from app.services.urgency_triage.rules import DISCLAIMERS

logger = logging.getLogger(__name__)

MODE = "retrieval_only"
TOP_K = 5
MAX_PASSAGE_CHARS = 700
_TOKEN_RE = re.compile(r"[a-z0-9]+")

FAILURE_NOTICES: dict[str, str] = {
    "timeout": "The language provider timed out. No generated summary is included; the retrieved passages are shown instead.",
    "rate_limit": "The language provider is rate-limited. No generated summary is included; the retrieved passages are shown instead.",
    "server_error": "The language provider returned a server error. No generated summary is included; the retrieved passages are shown instead.",
}


def _provider() -> EmbeddingProvider:
    """Offline retrieval provider for the MVS fallback (never calls a network)."""
    return HashingEmbeddingProvider(get_settings().EMBEDDING_DIM)


def _source(
    n: int,
    title: str,
    author: str | None,
    license_: str,
    citation: str,
    url: str,
    text: str,
    species: list[str],
    score: float | None,
) -> dict[str, Any]:
    return {
        "n": n,
        "title": title,
        "author": author,
        "license": license_,
        "citation": citation,
        "url": url,
        "text": text[:MAX_PASSAGE_CHARS],
        "species_applicability": species,
        "score": score,
    }


def _source_from_chunk(n: int, chunk: Any, score: float | None) -> dict[str, Any]:
    return _source(
        n=n,
        title=chunk.source_title,
        author=chunk.author,
        license_=chunk.license,
        citation=chunk.citation_text,
        url=chunk.source_url,
        text=chunk.chunk_text,
        species=list(chunk.species_applicability or []),
        score=round(score, 6) if score is not None else None,
    )


def _lexical_sources(question: str, species: str, top_k: int) -> list[dict[str, Any]]:
    """Ensure a demo still shows cited passages before the DB is seeded.

    Reads the same licence-gated batch artefacts the indexer uses. This is a
    transparent lexical fallback, not a clinical answer: ranks by term overlap
    and keeps every citation field from the source chunk.
    """
    _, chunks = load_batch_artifacts(DEFAULT_OUT_DIR)
    tokens = {token for token in _TOKEN_RE.findall(question.lower()) if len(token) > 2}
    if not tokens:
        return []

    scored: list[tuple[float, int, dict]] = []
    for chunk in chunks:
        if species not in chunk.get("species_applicability", []):
            continue
        haystack = " ".join(
            str(chunk.get(field) or "")
            for field in ("chunk_text", "section_heading", "symptom_tags", "condition_tags")
        ).lower()
        overlap = sum(1 for token in tokens if token in haystack)
        if overlap:
            scored.append((overlap / len(tokens), int(chunk.get("chunk_index", 0)), chunk))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [
        _source(
            n=n,
            title=row.get("source_title", "Knowledge base passage"),
            author=row.get("author"),
            license_=row.get("license", "Unknown"),
            citation=row.get("citation_text", "Heritage Veterinary Partners, 2024"),
            url=row.get("source_url", ""),
            text=str(row.get("chunk_text", "")),
            species=list(row.get("species_applicability", [])),
            score=round(score, 6),
        )
        for n, (score, _, row) in enumerate(scored[:top_k], start=1)
    ]


def answer_question(
    db: Session,
    payload: AssistantMessageCreate,
    species: str,
    session_id: str,
    *,
    provider: EmbeddingProvider | None = None,
) -> dict[str, Any]:
    """Return a cited retrieval-only answer in well under 10 seconds."""
    started = time.perf_counter()
    question = payload.question.strip()
    sources: list[dict[str, Any]] = []
    retrieval_notice: str | None = None

    try:
        hits = semantic_search(
            db,
            question,
            provider or _provider(),
            top_k=TOP_K,
            species=species,
        )
        sources = [_source_from_chunk(n, hit.chunk, hit.score) for n, hit in enumerate(hits, start=1)]
    except Exception:
        logger.exception("Knowledge retrieval failed; returning the safe retrieval-only fallback")
        retrieval_notice = "Knowledge retrieval is temporarily unavailable, so no passages could be shown."

    if not sources:
        try:
            sources = _lexical_sources(question, species, TOP_K)
        except Exception:
            logger.exception("KB artefact fallback failed; returning no passages")

    if payload.simulated_failure:
        notice = FAILURE_NOTICES[payload.simulated_failure]
    elif retrieval_notice:
        notice = retrieval_notice
    elif sources:
        notice = "Retrieval-only mode: these passages come from the knowledge base; no generated summary was added."
    else:
        notice = "No matching knowledge-base passage was found. Ask a veterinarian before acting on this question."

    if sources:
        answer = (
            "Here are the knowledge-base passages that matched your question. "
            "Read them with the disclaimer below and confirm next steps with a veterinarian."
        )
    else:
        answer = (
            "I could not find a matching passage in the knowledge base. "
            "Please confirm next steps with a veterinarian."
        )

    disclaimers = [
        DISCLAIMERS["standard"],
        "These are educational source passages, not a diagnosis, prescription, dosage, or a substitute for veterinary care.",
    ]

    return {
        "message_id": str(uuid4()),
        "pet_id": payload.pet_id,
        "session_id": session_id,
        "mode": MODE,
        "answer": answer,
        "sources": sources,
        "disclaimers": disclaimers,
        "notice": notice,
        "elapsed_ms": int(round((time.perf_counter() - started) * 1000)),
    }
