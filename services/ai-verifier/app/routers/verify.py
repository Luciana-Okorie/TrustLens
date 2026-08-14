from fastapi import APIRouter, Header, HTTPException

from app.core.config import settings
from app.models.schemas import VerifyRequest, VerifyResponse
from app.services.pipeline import run_verification

router = APIRouter()


def _check_internal_token(x_internal_token: str | None) -> None:
    if x_internal_token != settings.internal_service_token:
        raise HTTPException(status_code=401, detail="Invalid internal service token")


@router.post("/verify", response_model=VerifyResponse)
async def verify(
    request: VerifyRequest,
    x_internal_token: str | None = Header(default=None),
) -> VerifyResponse:
    """
    Internal endpoint — only the Node worker should call this (guarded by a
    shared secret header, never exposed directly to the browser/internet).
    Runs the full extraction -> retrieval -> evaluation pipeline synchronously
    and persists everything with provenance. The Node layer is responsible
    for the async job wrapper (queue, status, SSE progress) around this call.
    """
    _check_internal_token(x_internal_token)

    if len(request.text) > settings.max_text_length:
        raise HTTPException(
            status_code=413,
            detail=f"Text exceeds max length of {settings.max_text_length} characters",
        )

    return await run_verification(request.verification_id, request.text)
