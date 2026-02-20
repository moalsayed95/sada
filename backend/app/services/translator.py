"""
Real-time translation service using Azure Speech SDK.

Accepts raw PCM audio from the browser via PushAudioInputStream,
runs continuous recognition + translation, and emits events that
the WebSocket handler forwards to the client.

Audio format expected from the browser:
  - PCM 16-bit signed
  - 16 kHz sample rate
  - Mono (1 channel)
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Callable

import azure.cognitiveservices.speech as speechsdk

from app.config.settings import Settings
from app.services.voices import get_voice_for_language

logger = logging.getLogger(__name__)

# Audio format the browser must send
SAMPLE_RATE = 16000
BITS_PER_SAMPLE = 16
CHANNELS = 1


class TranslationSession:
    """
    A single translation session bound to one WebSocket connection.

    Lifecycle:
        1. __init__  → configure SDK
        2. start()   → begin continuous recognition
        3. push_audio(chunk) → feed PCM bytes from browser
        4. stop()    → tear down
    """

    def __init__(
        self,
        settings: Settings,
        auth_token: str,
        source_language: str,
        target_language: str,
        on_partial: Callable | None = None,
        on_final: Callable | None = None,
        on_error: Callable | None = None,
        on_session_stopped: Callable | None = None,
    ) -> None:
        self._settings = settings
        self._auth_token = auth_token
        self._source_language = source_language
        self._target_language = target_language

        # Callbacks (coroutines scheduled on the event loop)
        self._on_partial = on_partial
        self._on_final = on_final
        self._on_error = on_error
        self._on_session_stopped = on_session_stopped

        # SDK objects
        self._push_stream: speechsdk.audio.PushAudioInputStream | None = None
        self._recognizer: speechsdk.translation.TranslationRecognizer | None = None

        # State
        self._segment_counter = 0
        self._current_partial_start: float = 0.0
        self._session_start_time: float = 0.0
        self._loop: asyncio.AbstractEventLoop | None = None
        self._is_running = False

        # Latency tracking
        self.segments: list[dict] = []

        # Resolve voice
        self.voice = get_voice_for_language(target_language)

    # ── Public API ────────────────────────────────────────────

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Start continuous recognition. Call from the async context."""
        self._loop = loop
        self._session_start_time = time.perf_counter()

        # 1. Push audio stream (browser sends PCM → we push into SDK)
        audio_format = speechsdk.audio.AudioStreamFormat(
            samples_per_second=SAMPLE_RATE,
            bits_per_sample=BITS_PER_SAMPLE,
            channels=CHANNELS,
        )
        self._push_stream = speechsdk.audio.PushAudioInputStream(stream_format=audio_format)
        audio_config = speechsdk.audio.AudioConfig(stream=self._push_stream)

        # 2. Translation config
        config = speechsdk.translation.SpeechTranslationConfig(
            auth_token=self._auth_token,
            region=self._settings.speech_region,
        )
        config.speech_recognition_language = self._source_language
        config.add_target_language(self._target_language)

        if self.voice:
            config.voice_name = self.voice

        # 3. Create recognizer
        self._recognizer = speechsdk.translation.TranslationRecognizer(
            translation_config=config,
            audio_config=audio_config,
        )

        # 4. Wire events
        self._recognizer.recognizing.connect(self._handle_recognizing)
        self._recognizer.recognized.connect(self._handle_recognized)
        self._recognizer.canceled.connect(self._handle_canceled)
        self._recognizer.session_stopped.connect(self._handle_session_stopped)

        # 5. Go
        self._recognizer.start_continuous_recognition_async().get()
        self._is_running = True
        logger.info(
            "Translation session started: %s → %s (voice=%s)",
            self._source_language,
            self._target_language,
            self.voice,
        )

    def push_audio(self, pcm_bytes: bytes) -> None:
        """Push a chunk of PCM audio into the recognition pipeline."""
        if self._push_stream and self._is_running:
            self._push_stream.write(pcm_bytes)

    def stop(self) -> None:
        """Stop recognition and clean up resources."""
        self._is_running = False
        if self._push_stream:
            self._push_stream.close()
        if self._recognizer:
            try:
                self._recognizer.stop_continuous_recognition_async().get()
            except Exception:
                pass  # Best-effort cleanup
        logger.info("Translation session stopped (%d segments)", self._segment_counter)

    @property
    def is_running(self) -> bool:
        return self._is_running

    def get_summary(self) -> dict:
        """Return session summary for the client."""
        recognition_latencies = [s["latency_ms"] for s in self.segments]
        synthesis_latencies = [s.get("synthesis_latency_ms", 0) for s in self.segments if s.get("synthesis_latency_ms")]
        elapsed = time.perf_counter() - self._session_start_time if self._session_start_time else 0

        return {
            "total_segments": len(self.segments),
            "avg_recognition_latency_ms": (
                sum(recognition_latencies) / len(recognition_latencies)
                if recognition_latencies
                else 0
            ),
            "avg_synthesis_latency_ms": (
                sum(synthesis_latencies) / len(synthesis_latencies)
                if synthesis_latencies
                else 0
            ),
            "total_duration_seconds": round(elapsed, 1),
        }

    # ── SDK Event Handlers (run on SDK thread → schedule on asyncio loop) ─

    def _handle_recognizing(self, evt: speechsdk.translation.TranslationRecognitionEventArgs) -> None:
        """Partial / intermediate translation result."""
        if evt.result.reason != speechsdk.ResultReason.TranslatingSpeech:
            return

        now = time.perf_counter()
        if self._current_partial_start == 0.0:
            self._current_partial_start = now

        source_text = evt.result.text
        translated_text = evt.result.translations.get(self._target_language, "")

        if self._on_partial and self._loop:
            self._loop.call_soon_threadsafe(
                asyncio.ensure_future,
                self._on_partial(
                    self._segment_counter + 1,
                    source_text,
                    translated_text,
                ),
            )

    def _handle_recognized(self, evt: speechsdk.translation.TranslationRecognitionEventArgs) -> None:
        """Final translation result (sentence boundary detected)."""
        if evt.result.reason != speechsdk.ResultReason.TranslatedSpeech:
            return

        now = time.perf_counter()
        self._segment_counter += 1

        source_text = evt.result.text
        translated_text = evt.result.translations.get(self._target_language, "")

        partial_start = self._current_partial_start if self._current_partial_start > 0 else now
        latency_ms = (now - partial_start) * 1000

        segment_data = {
            "segment_id": self._segment_counter,
            "source_text": source_text,
            "translated_text": translated_text,
            "latency_ms": round(latency_ms, 1),
        }
        self.segments.append(segment_data)

        # Reset for next segment
        self._current_partial_start = 0.0

        if self._on_final and self._loop:
            self._loop.call_soon_threadsafe(
                asyncio.ensure_future,
                self._on_final(
                    self._segment_counter,
                    source_text,
                    translated_text,
                    round(latency_ms, 1),
                ),
            )

    def _handle_canceled(self, evt: speechsdk.translation.TranslationRecognitionCanceledEventArgs) -> None:
        """Recognition was canceled (error or end-of-stream)."""
        if evt.reason == speechsdk.CancellationReason.Error:
            msg = f"Speech SDK error: {evt.error_details}"
            logger.error(msg)
            if self._on_error and self._loop:
                self._loop.call_soon_threadsafe(
                    asyncio.ensure_future,
                    self._on_error(msg),
                )
        self._is_running = False

    def _handle_session_stopped(self, evt) -> None:
        """SDK session stopped."""
        self._is_running = False
        if self._on_session_stopped and self._loop:
            self._loop.call_soon_threadsafe(
                asyncio.ensure_future,
                self._on_session_stopped(),
            )
