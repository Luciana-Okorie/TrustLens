import logging

from app.core.config import settings
from app.core.prompt_templates import EVALUATION_SYSTEM_PROMPT, EVALUATION_USER_TEMPLATE
from app.models.schemas import EvaluationOutput, EvidenceCandidate, Verdict
from app.services.llm_client import LLMCallFailed, call_structured
from app.services.scoring import compute_verification_score

logger = logging.getLogger("trustlens.evaluator")


def _format_evidence_block(candidates: list[EvidenceCandidate]) -> str:
    lines = []
    for c in candidates:
        lines.append(
            f'- evidence_id: {c.evidence_id}\n'
            f'  source: {c.source_name} ({c.source_type})\n'
            f'  snippet: "{c.text_snippet}"'
        )
    return "\n".join(lines)


async def evaluate_claim(
    claim_text: str, candidates: list[EvidenceCandidate]
) -> tuple[Verdict, float, float, str, list[EvidenceCandidate]]:
    if not candidates:
        return Verdict.INSUFFICIENT_EVIDENCE, 0.0, 0.0, "No evidence cleared the retrieval similarity threshold.", []

    valid_ids = {c.evidence_id for c in candidates}
    user_prompt = EVALUATION_USER_TEMPLATE.format(
        claim_text=claim_text, evidence_block=_format_evidence_block(candidates)
    )

    try:
        result: EvaluationOutput = await call_structured(
            EVALUATION_SYSTEM_PROMPT, user_prompt, EvaluationOutput
        )
    except LLMCallFailed as e:
        logger.error("Evaluation failed: %s", e)
        return Verdict.EVALUATION_FAILED, 0.0, 0.0, f"LLM evaluation failed: {e}", []

    accepted_ids = [eid for eid in result.cited_evidence_ids if eid in valid_ids]
    rejected_ids = [eid for eid in result.cited_evidence_ids if eid not in valid_ids]
    if rejected_ids:
        logger.warning(
            "llm.hallucination_rejected: model cited unknown evidence_ids %s (valid: %s)",
            rejected_ids,
            valid_ids,
        )

    cited_evidence = [c for c in candidates if c.evidence_id in accepted_ids]

    verdict = result.verdict
    if verdict in (Verdict.SUPPORTED, Verdict.CONTRADICTED, Verdict.PARTIALLY_SUPPORTED) and not cited_evidence:
        verdict = Verdict.INSUFFICIENT_EVIDENCE

    score, confidence = compute_verification_score(verdict, cited_evidence, candidates)
    return verdict, score, confidence, result.reasoning, cited_evidence