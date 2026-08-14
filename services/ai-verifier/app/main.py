import logging

from fastapi import FastAPI

from app.core.db import close_pool
from app.routers import health, verify

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="TrustLens AI Verifier", version="0.1.0")

app.include_router(health.router)
app.include_router(verify.router)


@app.on_event("shutdown")
async def shutdown():
    await close_pool()
