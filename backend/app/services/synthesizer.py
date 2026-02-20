"""
TTS synthesis service — converts translated text to audio bytes.

Returns raw audio data (not played locally) so the WebSocket handler
can stream it back to the browser for playback.

Uses speak_text_async for non-blocking synthesis.
"""

from __future__ import annotations

import base64
import logging
import time

import azure.cognitiveservices.speech as speechsdk

from app.config.settings import Settings

logger = logging.getLogger(__name__)


class SynthesisResult:
    """Result of a TTS synthesis."""

    __slots__ = ("audio_data", "duration_ms", "synthesis_latency_ms", "success", "error")

    def __init__(
        self,
        audio_data: bytes = b"",
        duration_ms: float = 0.0,
        synthesis_latency_ms: float = 0.0,
        success: bool = True,
        error: str = "",
    ):
        self.audio_data = audio_data
        self.duration_ms = duration_ms
        self.synthesis_latency_ms = synthesis_latency_ms
        self.success = success
        self.error = error

    @property
    def audio_base64(self) -> str:
        """Base64-encoded audio for WebSocket transmission."""
        return base64.b64encode(self.audio_data).decode("ascii") if self.audio_data else ""


class Synthesizer:
    """
    Non-blocking TTS synthesizer.

    Writes audio to an in-memory stream (not the speaker) so the
    raw bytes can be sent to the browser over WebSocket.
    """

    def __init__(self, settings: Settings, auth_token: str, voice_name: str) -> None:
        self._settings = settings

        config = speechsdk.SpeechConfig(
            auth_token=auth_token,
            region=settings.speech_region,
        )
        config.speech_synthesis_voice_name = voice_name
        # Output format: 16kHz 16-bit mono PCM (matches browser AudioContext)
        config.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Raw16Khz16BitMonoPcm
        )

        # Write to memory, not to the default speaker
        self._synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=config,
            audio_config=None,  # No audio output — we collect bytes
        )

        self._voice_name = voice_name
        logger.info("Synthesizer initialised with voice: %s", voice_name)

    async def synthesize(self, text: str) -> SynthesisResult:
        """
        Synthesize text to PCM audio bytes.

        Uses speak_text_async (non-blocking). The result contains raw PCM
        data that the WebSocket handler base64-encodes and sends to the browser.
        """
        start = time.perf_counter()

        try:
            result = self._synthesizer.speak_text_async(text).get()
            elapsed_ms = (time.perf_counter() - start) * 1000

            if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
                audio_data = result.audio_data
                # Duration estimate: raw PCM 16kHz 16-bit mono = 32000 bytes/sec
                duration_ms = (len(audio_data) / 32000) * 1000

                logger.debug(
                    "Synthesised %d bytes (%.0fms audio) in %.0fms",
                    len(audio_data),
                    duration_ms,
                    elapsed_ms,
                )
                return SynthesisResult(
                    audio_data=audio_data,
                    duration_ms=round(duration_ms, 1),
                    synthesis_latency_ms=round(elapsed_ms, 1),
                    success=True,
                )

            elif result.reason == speechsdk.ResultReason.Canceled:
                details = result.cancellation_details
                error_msg = f"TTS canceled: {details.reason} — {details.error_details}"
                logger.warning(error_msg)
                return SynthesisResult(success=False, error=error_msg)

            else:
                return SynthesisResult(success=False, error=f"Unexpected TTS result: {result.reason}")

        except Exception as exc:
            logger.exception("TTS synthesis failed")
            return SynthesisResult(success=False, error=str(exc))
