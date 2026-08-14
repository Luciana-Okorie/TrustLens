import re

from app.core.config import settings
from app.core.db import get_pool
from app.models.schemas import EvidenceCandidate
from app.core.source_ranking import authority_for


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    stop_words = {
        "the", "a", "an", "is", "are", "was", "were",
        "by", "in", "on", "of", "to", "and", "for",
        "with", "has", "have", "this", "that", "it",
        "as", "at", "from", "be", "been"
    }

    return {
        word
        for word in words
        if len(word) >= 3 and word not in stop_words
    }


def _similarity(claim: str, evidence: str) -> float:
    claim_tokens = _tokens(claim)
    evidence_tokens = _tokens(evidence)

    if not claim_tokens or not evidence_tokens:
        return 0.0

    overlap = claim_tokens & evidence_tokens

    return len(overlap) / len(claim_tokens)


async def retrieve_candidates(
    claim_text: str,
) -> list[EvidenceCandidate]:

    pool = await get_pool()

    rows = await pool.fetch(
        """
        SELECT
            ed.id AS evidence_document_id,
            ed.title,
            ed.text_snippet,
            ed.published_at,
            s.id AS source_id,
            s.name AS source_name,
            s.source_type,
            s.url
        FROM evidence_documents ed
        JOIN sources s ON s.id = ed.source_id
        """
    )

    candidates: list[EvidenceCandidate] = []

    for row in rows:
        similarity = _similarity(
            claim_text,
            row["text_snippet"],
        )

        if similarity <= 0:
            continue

        candidates.append(
            EvidenceCandidate(
                evidence_id=str(row["evidence_document_id"]),
                evidence_document_id=str(row["evidence_document_id"]),
                title=row["title"],
                source_id=str(row["source_id"]),
                source_name=row["source_name"],
                source_type=row["source_type"],
                url=row["url"],
                text_snippet=row["text_snippet"],
                published_at=(
                    str(row["published_at"])
                    if row["published_at"]
                    else None
                ),
                similarity_score=similarity,
            )
        )

    candidates.sort(
        key=lambda c: (
            c.similarity_score,
            authority_for(c.source_type),
        ),
        reverse=True,
    )

    return candidates[: settings.retrieval_top_k]