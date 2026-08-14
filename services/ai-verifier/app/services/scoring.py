"""
Verification score: a documented heuristic, not an LLM-reported confidence
number. See README.md "Confidence calibration" for the rationale.

score = 0.30*evidence_quality + 0.20*evidence_agreement
      + 0.25*source_authority + 0.15*claim_evidence_similarity
      + 0.10*recency_factor

These weights are a starting point. Tune them against evaluation/run_eval.py
results rather than adjusting by feel.
"""
from datetime import date

from app.core.source_ranking import authority_for
from app.models.schemas import EvidenceCandidate, Verdict

WEIGHTS = {
    "evidence_quality": 0.30,
    "evidence_agreement": 0.20,
    "source_authority": 0.25,
    "claim_evidence_similarity": 0.15,
    "recency_factor": 0.10,
}


def _recency_factor(published_at: str | None) -> float:
    if not published_at:
        return 0.5  # unknown date — neutral, not penalized to zero
    try:
        pub = date.fromisoformat(published_at)
    except ValueError:
        return 0.5
    age_days = max((date.today() - pub).days, 0)
    # linear decay over 5 years, floor at 0.2 so old-but-valid facts aren't crushed
    decayed = 1.0 - min(age_days / (365 * 5), 0.8)
    return max(decayed, 0.2)


def compute_verification_score(
    verdict: Verdict,
    cited_evidence: list[EvidenceCandidate],
    all_candidates: list[EvidenceCandidate],
) -> tuple[float, float]:
    """Returns (verification_score, confidence)."""
    if verdict == Verdict.INSUFFICIENT_EVIDENCE or not cited_evidence:
        return 0.0, 0.0

    evidence_quality = max((c.similarity_score for c in cited_evidence), default=0.0)

    agreeing = len(cited_evidence)
    total = max(len(all_candidates), 1)
    evidence_agreement = agreeing / total

    source_authority = sum(authority_for(c.source_type) for c in cited_evidence) / len(cited_evidence)

    claim_evidence_similarity = sum(c.similarity_score for c in cited_evidence) / len(cited_evidence)

    recency_factor = sum(_recency_factor(c.published_at) for c in cited_evidence) / len(cited_evidence)

    score = (
        WEIGHTS["evidence_quality"] * evidence_quality
        + WEIGHTS["evidence_agreement"] * evidence_agreement
        + WEIGHTS["source_authority"] * source_authority
        + WEIGHTS["claim_evidence_similarity"] * claim_evidence_similarity
        + WEIGHTS["recency_factor"] * recency_factor
    )
    score = round(min(max(score, 0.0), 1.0), 4)

    # Confidence tracks the score but is dampened for partial support, since
    # a partially-supported verdict is inherently less certain than a clean
    # supported/contradicted call.
    confidence = score if verdict != Verdict.PARTIALLY_SUPPORTED else round(score * 0.85, 4)
    return score, confidence
