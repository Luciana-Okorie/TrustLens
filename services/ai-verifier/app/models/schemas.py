from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class ClaimCategory(str, Enum):
    FACTUAL = "FACTUAL"
    NUMERICAL = "NUMERICAL"
    TEMPORAL = "TEMPORAL"
    CAUSAL = "CAUSAL"
    OPINION = "OPINION"
    UNVERIFIABLE = "UNVERIFIABLE"


class Verdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    PARTIALLY_SUPPORTED = "partially_supported"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    EVALUATION_FAILED = "evaluation_failed"


class ExtractedClaim(BaseModel):
    text: str
    category: ClaimCategory


class ExtractionResult(BaseModel):
    claims: list[ExtractedClaim] = Field(default_factory=list)


class EvidenceCandidate(BaseModel):
    evidence_id: str
    evidence_document_id: str
    title: Optional[str] = None
    source_id: str
    source_name: str
    source_type: str
    url: Optional[str] = None
    text_snippet: str
    published_at: Optional[str] = None
    similarity_score: float


class EvaluationOutput(BaseModel):
    verdict: Verdict
    reasoning: str
    cited_evidence_ids: list[str] = Field(default_factory=list)


class ClaimVerification(BaseModel):
    claim_id: str
    claim_index: int
    text: str
    category: ClaimCategory
    verdict: Verdict
    confidence: float
    verification_score: float
    reasoning: str
    evidence: list[EvidenceCandidate]


class VerifyRequest(BaseModel):
    text: str = Field(..., min_length=1)
    verification_id: str


class VerifyResponse(BaseModel):
    verification_id: str
    overall_reliability: float
    claims: list[ClaimVerification]
