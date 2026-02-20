"""
Generate a test WAV file with pharmaceutical speech using Azure TTS.

This creates a 16 kHz, 16-bit PCM mono WAV file that can be fed into
test_phrase_list.py and test_post_processing.py for reproducible testing.

Usage:
    cd testing_special_terms
    python generate_test_wav.py
"""

from __future__ import annotations

import os
import sys
import wave
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent / "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import azure.cognitiveservices.speech as speechsdk  # noqa: E402
from app.config.settings import get_settings          # noqa: E402
from app.core.auth import TokenManager                 # noqa: E402

# ── The pharmaceutical text to synthesise ─────────────────────
PHARMA_TEXT = """
The pharmacokinetics of Paracetamol show rapid absorption 
with a bioavailability of approximately 80 percent.
The half-life is around 2 hours, and hepatic metabolism 
occurs primarily through cytochrome P450 enzymes, 
specifically CYP2D6 and CYP3A4.
Plasma concentration reaches its peak, or Cmax, 
within 30 to 60 minutes.
The area under the curve, also known as AUC, 
is used to assess total drug exposure.
Adverse events include contraindications with other drugs 
and potential drug interactions with Metformin and Omeprazole.
Ibuprofen and Diclofenac are common alternatives 
with different pharmacodynamic profiles.
Renal clearance accounts for about 5 percent of elimination.
The therapeutic index must be considered when adjusting dosage.
"""

OUTPUT_PATH = Path(__file__).parent / "test_pharma_speech.wav"


def main() -> None:
    settings = get_settings()

    print("=" * 60)
    print("  GENERATE TEST WAV — Pharmaceutical Speech")
    print("=" * 60)
    print(f"  Region : {settings.speech_region}")
    print(f"  Output : {OUTPUT_PATH}")
    print()

    # Auth
    print("  Authenticating ...")
    tm = TokenManager(settings)
    token = tm.get_speech_token()
    print(f"  Token acquired ({len(token)} chars)")

    # TTS config — use a high-quality English voice
    speech_config = speechsdk.SpeechConfig(
        auth_token=token,
        region=settings.speech_region,
    )
    speech_config.speech_synthesis_voice_name = "en-US-AvaMultilingualNeural"

    # Output: raw PCM 16 kHz 16-bit mono (we'll wrap in WAV header ourselves)
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Raw16Khz16BitMonoPcm
    )

    # Synthesise to memory
    synthesizer = speechsdk.SpeechSynthesizer(
        speech_config=speech_config,
        audio_config=None,  # no speaker output
    )

    print("  Synthesising ...")
    result = synthesizer.speak_text_async(PHARMA_TEXT.strip()).get()

    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        pcm_data = result.audio_data
        duration_s = len(pcm_data) / (16000 * 2)  # 16kHz, 16-bit = 2 bytes/sample
        print(f"  TTS done — {len(pcm_data)} bytes, ~{duration_s:.1f}s")

        # Write WAV file
        with wave.open(str(OUTPUT_PATH), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)       # 16-bit = 2 bytes
            wf.setframerate(16000)
            wf.writeframes(pcm_data)

        print(f"  ✅ Saved: {OUTPUT_PATH}")
        print(f"     Size : {os.path.getsize(OUTPUT_PATH):,} bytes")
        print(f"     Duration : ~{duration_s:.1f} seconds")
    else:
        print(f"  ❌ TTS failed: {result.reason}")
        if result.cancellation_details:
            print(f"     {result.cancellation_details.error_details}")
        sys.exit(1)

    print()
    print("  Next steps:")
    print("    python test_phrase_list.py --wav test_pharma_speech.wav")
    print("    python test_post_processing.py --live --wav test_pharma_speech.wav")


if __name__ == "__main__":
    main()
