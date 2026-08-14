import logging

from app.core.db import get_pool
from app.models.schemas import ClaimVerification, VerifyResponse
from app.services.claim_extraction import extract_claims
from app.services.evaluator import evaluate_claim
from app.services.retrieval import retrieve_candidates

logger = logging.getLogger("trustlens.pipeline")


async def run_verification(verification_id: str, text: str) -> VerifyResponse:
    pool = await get_pool()

    claims, injection_flags = await extract_claims(text)
    if injection_flags:
        logger.info("verification %s flagged for prompt-injection patterns", verification_id)

    claim_results: list[ClaimVerification] = []

    async with pool.acquire() as conn:
        for idx, extracted in enumerate(claims):
            claim_row = await conn.fetchrow(
                """
                INSERT INTO claims (verification_id, claim_index, text, category)
                VALUES ($1, $2, $3, $4)
                RETURNING id
                """,
                verification_id,
                idx,
                extracted.text,
                extracted.category.value,
            )
            claim_id = str(claim_row["id"])

            candidates = await retrieve_candidates(extracted.text)

            verdict, score, confidence, reasoning, cited = await evaluate_claim(
                extracted.text, candidates
            )

            # persist evidence (all retrieved candidates, ranked)
            evidence_id_map: dict[str, str] = {}
            for rank, c in enumerate(candidates):
                ev_row = await conn.fetchrow(
                    """
                    INSERT INTO evidence (claim_id, evidence_document_id, similarity_score, rank)
                    VALUES ($1, $2, $3, $4)
                    RETURNING id
                    """,
                    claim_id,
                    c.evidence_document_id,
                    c.similarity_score,
                    rank,
                )
                evidence_id_map[c.evidence_id] = str(ev_row["id"])

            cited_row_ids = [evidence_id_map[c.evidence_id] for c in cited if c.evidence_id in evidence_id_map]

            await conn.execute(
                """
                INSERT INTO evaluations
                    (claim_id, verdict, confidence, verification_score, reasoning, cited_evidence_ids)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                claim_id,
                verdict.value,
                confidence,
                score,
                reasoning,
                cited_row_ids,
            )

            claim_results.append(
                ClaimVerification(
                    claim_id=claim_id,
                    claim_index=idx,
                    text=extracted.text,
                    category=extracted.category,
                    verdict=verdict,
                    confidence=confidence,
                    verification_score=score,
                    reasoning=reasoning,
                    evidence=candidates,
                )
            )

        overall = _overall_reliability(claim_results)

        await conn.execute(
            """
            UPDATE verifications
            SET status = 'completed', overall_reliability = $2, completed_at = now()
            WHERE id = $1
            """,
            verification_id,
            overall,
        )

    return VerifyResponse(
        verification_id=verification_id,
        overall_reliability=overall,
        claims=claim_results,
    )


def _overall_reliability(claims: list[ClaimVerification]) -> float:
    scorable = [c for c in claims if c.verdict.value not in ("insufficient_evidence", "evaluation_failed")]
    if not scorable:
        return 0.0
    supported_weight = sum(
        c.verification_score if c.verdict.value in ("supported",) else
        c.verification_score * 0.5 if c.verdict.value == "partially_supported" else
        0.0
        for c in scorable
    )
    return round((supported_weight / len(claims)) * 100, 2) if claims else 0.0
