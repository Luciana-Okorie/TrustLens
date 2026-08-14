"""
Local deterministic embeddings for the Day 5 development workflow.

This avoids external API calls so TrustLens can run without
OpenAI/Anthropic credits.
"""

import hashlib

from app.core.config import settings


async def embed(text: str) -> list[float]:
    """
    Generate a deterministic local vector.

    This is suitable for local development/testing only.
    It is not a semantic embedding model.
    """
    return _hash_embedding(text)


def _hash_embedding(text: str) -> list[float]:
    dim = settings.embedding_dim

    out: list[float] = []
    seed = text.lower().strip().encode("utf-8")
    counter = 0

    while len(out) < dim:
        digest = hashlib.sha256(
            seed + counter.to_bytes(4, "big")
        ).digest()

        out.extend(
            (byte / 127.5) - 1.0
            for byte in digest
        )

        counter += 1

    return out[:dim]