from app.models.schemas import EvidenceCandidate, Verdict
from app.services.scoring import compute_verification_score


def _candidate(similarity=0.8, source_type="academic", published_at=None) -> EvidenceCandidate:
    return EvidenceCandidate(
        evidence_id="e1",
        evidence_document_id="d1",
        source_id="s1",
        source_name="Test Source",
        source_type=source_type,
        text_snippet="snippet",
        similarity_score=similarity,
        published_at=published_at,
    )


def test_insufficient_evidence_scores_zero():
    score, confidence = compute_verification_score(Verdict.INSUFFICIENT_EVIDENCE, [], [])
    assert score == 0.0
    assert confidence == 0.0


def test_no_cited_evidence_scores_zero_even_with_candidates():
    candidates = [_candidate()]
    score, confidence = compute_verification_score(Verdict.SUPPORTED, [], candidates)
    assert score == 0.0


def test_high_quality_academic_evidence_scores_higher_than_general_website():
    academic = [_candidate(similarity=0.9, source_type="academic")]
    general = [_candidate(similarity=0.9, source_type="general_website")]

    academic_score, _ = compute_verification_score(Verdict.SUPPORTED, academic, academic)
    general_score, _ = compute_verification_score(Verdict.SUPPORTED, general, general)

    assert academic_score > general_score


def test_partially_supported_confidence_dampened_relative_to_score():
    candidates = [_candidate(similarity=0.9, source_type="primary")]
    score, confidence = compute_verification_score(Verdict.PARTIALLY_SUPPORTED, candidates, candidates)
    assert confidence < score
