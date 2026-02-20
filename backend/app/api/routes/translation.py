"""
WebSocket endpoint for real-time lecture translation.

Protocol:
─────────
1. Client connects to  /ws/translate
2. Client sends        { "type": "session.start", "source_language": "en-US", "target_language": "de", "enable_tts": true }
3. Server responds     { "type": "session.started", ... }
4. Client streams      { "type": "audio.chunk", "data": "<base64 PCM 16kHz/16bit/mono>" }
5. Server pushes back  partial / final / audio.synthesis messages
6. Client sends        { "type": "session.stop" }
7. Server responds     { "type": "session.stopped", "summary": {...} }
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends

from app.config.settings import Settings, get_settings
from app.api.deps import get_token_manager
from app.core.auth import TokenManager
from app.models.schemas import (
    AudioSynthesisMessage,
    ErrorMessage,
    SessionStartedMessage,
    SessionStoppedMessage,
    SessionSummary,
    TranslationFinalMessage,
    TranslationPartialMessage,
)
from app.services.translator import TranslationSession
from app.services.synthesizer import Synthesizer

logger = logging.getLogger(__name__)

router = APIRouter(tags=["translation"])


@router.websocket("/ws/translate")
async def translate_ws(
    websocket: WebSocket,
    settings: Settings = Depends(get_settings),
    token_mgr: TokenManager = Depends(get_token_manager),
) -> None:
    await websocket.accept()
    logger.info("WebSocket connected from %s", websocket.client)

    session: TranslationSession | None = None
    synthesizer: Synthesizer | None = None

    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type")

            # ── session.start ──────────────────────────────────
            if msg_type == "session.start":
                source_lang = msg.get("source_language", settings.default_source_language)
                target_lang = msg.get("target_language", settings.default_target_language)
                enable_tts = msg.get("enable_tts", True)

                token = token_mgr.get_speech_token()
                loop = asyncio.get_running_loop()

                # Build callbacks that send messages back over the WebSocket
                async def on_partial(seg_id: int, src: str, tgt: str) -> None:
                    try:
                        await websocket.send_text(
                            TranslationPartialMessage(
                                segment_id=seg_id,
                                source_text=src,
                                translated_text=tgt,
                            ).model_dump_json()
                        )
                    except Exception:
                        pass  # Connection may have closed

                async def on_final(seg_id: int, src: str, tgt: str, latency: float) -> None:
                    try:
                        await websocket.send_text(
                            TranslationFinalMessage(
                                segment_id=seg_id,
                                source_text=src,
                                translated_text=tgt,
                                latency_ms=latency,
                            ).model_dump_json()
                        )
                        # Synthesize TTS and send audio back
                        if enable_tts and synthesizer:
                            result = await synthesizer.synthesize(tgt)
                            if result.success and result.audio_data:
                                await websocket.send_text(
                                    AudioSynthesisMessage(
                                        segment_id=seg_id,
                                        data=result.audio_base64,
                                        duration_ms=result.duration_ms,
                                    ).model_dump_json()
                                )
                    except Exception:
                        pass

                async def on_error(error_msg: str) -> None:
                    try:
                        await websocket.send_text(
                            ErrorMessage(message=error_msg).model_dump_json()
                        )
                    except Exception:
                        pass

                async def on_session_stopped() -> None:
                    pass  # Handled by explicit session.stop

                # Create services
                session = TranslationSession(
                    settings=settings,
                    auth_token=token,
                    source_language=source_lang,
                    target_language=target_lang,
                    on_partial=on_partial,
                    on_final=on_final,
                    on_error=on_error,
                    on_session_stopped=on_session_stopped,
                )

                if enable_tts:
                    synthesizer = Synthesizer(
                        settings=settings,
                        auth_token=token,
                        voice_name=session.voice,
                    )

                session.start(loop)

                await websocket.send_text(
                    SessionStartedMessage(
                        source_language=source_lang,
                        target_language=target_lang,
                        voice=session.voice,
                    ).model_dump_json()
                )
                logger.info("Session started: %s → %s", source_lang, target_lang)

            # ── audio.chunk ────────────────────────────────────
            elif msg_type == "audio.chunk":
                if session and session.is_running:
                    pcm_bytes = base64.b64decode(msg["data"])
                    session.push_audio(pcm_bytes)

            # ── session.stop ───────────────────────────────────
            elif msg_type == "session.stop":
                if session:
                    session.stop()
                    summary = session.get_summary()
                    await websocket.send_text(
                        SessionStoppedMessage(
                            summary=SessionSummary(**summary),
                        ).model_dump_json()
                    )
                    logger.info("Session stopped: %s", summary)
                    session = None
                    synthesizer = None

            else:
                await websocket.send_text(
                    ErrorMessage(message=f"Unknown message type: {msg_type}").model_dump_json()
                )

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as exc:
        logger.exception("WebSocket error")
        try:
            await websocket.send_text(
                ErrorMessage(message=str(exc)).model_dump_json()
            )
        except Exception:
            pass
    finally:
        if session:
            session.stop()
