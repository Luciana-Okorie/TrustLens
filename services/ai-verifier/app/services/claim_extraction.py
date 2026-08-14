import logging
import re

from app.core.config import settings
from app.models.schemas import ClaimCategory, ExtractedClaim
from app.services.prompt_injection import detect_injection_attempt

logger = logging.getLogger("trustlens.extraction")


def _classify_claim(text: str) -> ClaimCategory:
    lower = text.lower()

    if any(word in lower for word in [
        "cause", "causes", "caused", "because", "leads to",
        "results in", "responsible for"
    ]):
        return ClaimCategory.CAUSAL

    if re.search(r"\b(19|20)\d{2}\b", text) or any(
        word in lower
        for word in ["before", "after", "since", "in 19", "in 20", "year"]
    ):
        return ClaimCategory.TEMPORAL

    if re.search(r"\b\d+(?:\.\d+)?\b", text):
        return ClaimCategory.NUMERICAL

    if any(word in lower for word in [
        "i think", "i believe", "in my opinion",
        "best", "worst", "beautiful", "amazing"
    ]):
        return ClaimCategory.OPINION

    return ClaimCategory.FACTUAL


def _split_into_claims(text: str) -> list[str]:
    """
    Simple deterministic claim extraction.

    Splits normal prose into sentences and also handles common
    conjunctions that join independent factual claims.
    """

    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return []

    sentences = re.split(r"(?<=[.!?])\s+", text)

    claims: list[str] = []

    for sentence in sentences:
        sentence = sentence.strip(" .!?")

        if not sentence:
            continue

        # Split common "and" constructions when they contain
        # separate factual statements.
        parts = re.split(
            r"\s+(?=(?:Earth|The|A|An|Vaccines|Humans|People|Scientists|"
            r"Google|Microsoft|Apple|NASA|WHO|CERN)\b)",
            sentence,
        )

        for part in parts:
            part = part.strip(" .!?")

            if len(part) >= 10:
                claims.append(part)

    return claims


async def extract_claims(text: str) -> tuple[list[ExtractedClaim], list[str]]:
    """
    Local claim extraction fallback.

    No external LLM/API is required.
    """

    injection_flags = detect_injection_attempt(text)

    if injection_flags:
        logger.warning(
            "Possible prompt-injection patterns detected: %s",
            injection_flags,
        )

    raw_claims = _split_into_claims(text)

    claims = [
        ExtractedClaim(
            text=claim,
            category=_classify_claim(claim),
        )
        for claim in raw_claims[: settings.max_claims_per_request]
    ]

    logger.info(
        "Local claim extraction produced %s claims",
        len(claims),
    )

    return claims, injection_flags