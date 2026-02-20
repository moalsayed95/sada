"""
Pydantic models for WebSocket messages and REST API responses.

WebSocket Protocol (browser ↔ backend):
─────────────────────────────────────────
Browser → Backend:
  { "type": "session.start",  "source_language": "en-US", "target_language": "de" }
  { "type": "audio.chunk",    "data": "<base64 PCM>" }
  { "type": "session.stop" }

Backend → Browser:
  { "type": "session.started" }
  { "type": "translation.partial",  "segment_id": 1, "source_text": "...", "translated_text": "...", "timestamp": ... }
  { "type": "translation.final",    "segment_id": 1, "source_text": "...", "translated_text": "...", "latency_ms": ..., "timestamp": ... }
  { "type": "audio.synthesis",       "segment_id": 1, "data": "<base64 PCM>", "duration_ms": ... }
  { "type": "session.stopped",       "summary": { ... } }
  { "type": "error",                 "message": "..." }
"""

from __future__ import annotations

import time
from enum import Enum

from pydantic import BaseModel, Field


# ── Enums ─────────────────────────────────────────────────────


class ClientMessageType(str, Enum):
    SESSION_START = "session.start"
    AUDIO_CHUNK = "audio.chunk"
    SESSION_STOP = "session.stop"


class ServerMessageType(str, Enum):
    SESSION_STARTED = "session.started"
    TRANSLATION_PARTIAL = "translation.partial"
    TRANSLATION_FINAL = "translation.final"
    AUDIO_SYNTHESIS = "audio.synthesis"
    SESSION_STOPPED = "session.stopped"
    ERROR = "error"


# ── Client → Server ──────────────────────────────────────────


class SessionStartMessage(BaseModel):
    type: ClientMessageType = ClientMessageType.SESSION_START
    source_language: str = "en-US"
    target_language: str = "de"
    enable_tts: bool = True


class AudioChunkMessage(BaseModel):
    type: ClientMessageType = ClientMessageType.AUDIO_CHUNK
    data: str  # base64-encoded PCM audio


class SessionStopMessage(BaseModel):
    type: ClientMessageType = ClientMessageType.SESSION_STOP


# ── Server → Client ──────────────────────────────────────────


class SessionStartedMessage(BaseModel):
    type: ServerMessageType = ServerMessageType.SESSION_STARTED
    source_language: str
    target_language: str
    voice: str


class TranslationPartialMessage(BaseModel):
    type: ServerMessageType = ServerMessageType.TRANSLATION_PARTIAL
    segment_id: int
    source_text: str
    translated_text: str
    timestamp: float = Field(default_factory=time.time)


class TranslationFinalMessage(BaseModel):
    type: ServerMessageType = ServerMessageType.TRANSLATION_FINAL
    segment_id: int
    source_text: str
    translated_text: str
    latency_ms: float
    timestamp: float = Field(default_factory=time.time)


class AudioSynthesisMessage(BaseModel):
    type: ServerMessageType = ServerMessageType.AUDIO_SYNTHESIS
    segment_id: int
    data: str  # base64-encoded audio
    duration_ms: float


class SessionSummary(BaseModel):
    total_segments: int
    avg_recognition_latency_ms: float
    avg_synthesis_latency_ms: float
    total_duration_seconds: float


class SessionStoppedMessage(BaseModel):
    type: ServerMessageType = ServerMessageType.SESSION_STOPPED
    summary: SessionSummary


class ErrorMessage(BaseModel):
    type: ServerMessageType = ServerMessageType.ERROR
    message: str


# ── REST API ──────────────────────────────────────────────────


class HealthResponse(BaseModel):
    status: str = "ok"
    region: str
    auth_mode: str
    sdk_version: str


class LanguageInfo(BaseModel):
    code: str
    name: str
    recognition_code: str | None = None


class LanguagesResponse(BaseModel):
    source_languages: list[LanguageInfo]
    target_languages: list[LanguageInfo]


class VoiceInfo(BaseModel):
    name: str
    locale: str
    tier: str  # "Standard Neural", "Multilingual", "HD Dragon"
    gender: str


class VoicesResponse(BaseModel):
    language: str
    voices: list[VoiceInfo]
    recommended: str  # The voice we recommend for this language
