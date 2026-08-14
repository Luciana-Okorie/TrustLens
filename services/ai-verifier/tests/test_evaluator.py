import pytest

from app.models.schemas import EvaluationOutput, EvidenceCandidate, Verdict
from app.services import evaluator


def _candidate(evidence_id="e1") -> EvidenceCandidate:
    return EvidenceCandidate(
        evidence_id=evidence_id,
        evidence_document_id="d1",
        source_id="s1",
        source_name="CERN",
        source_type="primary",
        text_snippet="The first web browser was developed at CERN.",
        similarity_score=0.9,
    )


@pytest.mark.asyncio
async def test_no_candidates_short_circuits_without_calling_llm(monkeypatch):
    async def fail_if_called(*args, **kwargs):
        raise AssertionError("LLM should not be called with zero candidates")

    monkeypatch.setattr(evaluator, "call_structured", fail_if_called)

    verdict, score, confidence, reasoning, cited = await evaluator.evaluate_claim("some claim", [])
    assert verdict == Verdict.INSUFFICIENT_EVIDENCE
    assert score == 0.0
    assert cited == []


@pytest.mark.asyncio
async def test_hallucinated_citation_is_rejected_and_falls_back(monkeypatch):
    candidates = [_candidate("e1")]

    async def fake_call_structured(system_prompt, user_prompt, response_model):
        return EvaluationOutput(
            verdict=Verdict.SUPPORTED,
            reasoning="Looks supported.",
            cited_evidence_ids=["e_does_not_exist"],  # hallucinated id
        )

    monkeypatch.setattr(evaluator, "call_structured", fake_call_structured)

    verdict, score, confidence, reasoning, cited = await evaluator.evaluate_claim(
        "The first web browser was made at CERN.", candidates
    )
    # citation wasn't in the candidate set -> can't trust "supported"
    assert verdict == Verdict.INSUFFICIENT_EVIDENCE
    assert cited == []


@pytest.mark.asyncio
async def test_valid_citation_is_accepted(monkeypatch):
    candidates = [_candidate("e1")]

    async def fake_call_structured(system_prompt, user_prompt, response_model):
        return EvaluationOutput(
            verdict=Verdict.SUPPORTED,
            reasoning="Matches CERN evidence.",
            cited_evidence_ids=["e1"],
        )

    monkeypatch.setattr(evaluator, "call_structured", fake_call_structured)

    verdict, score, confidence, reasoning, cited = await evaluator.evaluate_claim(
        "The first web browser was made at CERN.", candidates
    )
    assert verdict == Verdict.SUPPORTED
    assert len(cited) == 1
    assert score > 0
