"""
LiveT v2 — FastAPI Application

Real-time lecture translation for pharmaceutical use cases.
Powered by Azure Speech SDK with WebSocket streaming.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.api.deps import get_token_manager
from app.api.routes import health, languages, voices, translation


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    settings = get_settings()

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    logger = logging.getLogger("app")

    logger.info("Starting LiveT v2 API")
    logger.info("  Region:     %s", settings.speech_region)
    logger.info("  Auth:       %s", "Azure Identity" if settings.speech_resource_id else "API Key")
    logger.info("  CORS:       %s", settings.cors_origins)

    # Pre-warm the token so the first WebSocket connection is fast
    try:
        token_mgr = get_token_manager()
        token_mgr.get_speech_token()
        logger.info("  Token:      pre-warmed ✓")
    except Exception as exc:
        logger.warning("  Token:      pre-warm failed — %s", exc)

    yield

    logger.info("Shutting down LiveT v2 API")


def create_app() -> FastAPI:
    """Application factory."""
    settings = get_settings()

    app = FastAPI(
        title="LiveT v2 API",
        description="Real-time pharmaceutical lecture translation",
        version="2.0.0",
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routes ────────────────────────────────────────────────
    app.include_router(health.router)
    app.include_router(languages.router)
    app.include_router(voices.router)
    app.include_router(translation.router)

    return app


# Uvicorn entry point: `uvicorn app.main:app --reload`
app = create_app()
