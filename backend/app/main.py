"""FastAPI entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import settings


app = FastAPI(
    title="DDR Report Generator",
    description="Generate Detailed Diagnostic Reports from inspection + thermal PDFs",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/")
async def root():
    return {
        "service": "DDR Report Generator",
        "endpoints": ["/api/generate", "/api/jobs/{id}", "/api/jobs/{id}/stream"],
    }
