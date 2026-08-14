import logging
import re

from app.models.schemas import EvidenceCandidate, Verdict
from app.services.scoring import compute_verification_score

logger = logging.getLogger("trustlens.evaluator")


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    stop_words = {
        "the", "a", "an", "is", "are", "was", "were",
        "be", "been", "being", "by", "in", "on", "of",
        "to", "and", "or", "for", "with", "that", "this",
        "it", "as", "at", "from", "has", "have", "had",
    }

    return {
        word
        for word in words
        if len(word) >= 3 and word not in stop_words
    }


def _overlap(claim: str, evidence: str) -> float:
    claim_tokens = _tokens(claim)
    evidence_tokens = _tokens(evidence)

    if not claim_tokens:
        return 0.0

    return len(claim_tokens & evidence_tokens) / len(claim_tokens)


def _contains_negation(text: str) -> bool:
    text = text.lower()

    return bool(
        re.search(
            r"\b(not|no|never|false|incorrect|wrong|didn't|doesn't|isn't|"
            r"wasn't|weren't|cannot|can't)\b",
            text,
        )
    )


async def evaluate_claim(
    claim_text: str,
    candidates: list[EvidenceCandidate],
) -> tuple[
    Verdict,
    float,
    float,
    str,
    list[EvidenceCandidate],
]:
    """
    Local evidence-based evaluator.

    No Anthropic/OpenAI API call is made here.

    This is intended for the Day 5 development/demo workflow.
    """

    if not candidates:
        return (
            Verdict.INSUFFICIENT_EVIDENCE,
            0.0,
            0.0,
            "No evidence was retrieved for this claim.",
            [],
        )

    scored = []

    for candidate in candidates:
        similarity = _overlap(
            claim_text,
            candidate.text_snippet,
        )

        scored.append((similarity, candidate))

    scored.sort(
        key=lambda item: item[0],
        reverse=True,
    )

    best_score, best_candidate = scored[0]

    if best_score >= 0.80:
        verdict = Verdict.SUPPORTED
        reasoning = (
            "The retrieved evidence has strong textual overlap "
            "with the claim."
        )
        cited_evidence = [best_candidate]

    elif best_score >= 0.45:
        verdict = Verdict.PARTIALLY_SUPPORTED
        reasoning = (
            "The retrieved evidence overlaps with part of the "
            "claim, but the available evidence is not strong enough "
            "for full support."
        )
        cited_evidence = [best_candidate]

    else:
        verdict = Verdict.INSUFFICIENT_EVIDENCE
        reasoning = (
            "The retrieved evidence does not contain enough "
            "information to verify the claim reliably."
        )
        cited_evidence = []

    # Conservative contradiction detection.
    if (
        best_score >= 0.60
        and _contains_negation(best_candidate.text_snippet)
        and not _contains_negation(claim_text)
    ):
        verdict = Verdict.CONTRADICTED
        reasoning = (
            "The strongest retrieved evidence contains an explicit "
            "negation that conflicts with the claim."
        )
        cited_evidence = [best_candidate]

    score, confidence = compute_verification_score(
        verdict,
        cited_evidence,
        candidates,
    )

    return (
        verdict,
        score,
        confidence,
        reasoning,
        cited_evidence,
    )