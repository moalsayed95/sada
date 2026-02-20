"""
Phrase-List A/B Test
====================

Sends the *same* WAV file through Azure TranslationRecognizer twice:
  A) Without PhraseListGrammar  (baseline)
  B) With PhraseListGrammar loaded from pharma_glossary.yaml

Prints a side-by-side comparison of recognition + translation output
so you can judge whether phrase hints improve pharma-term accuracy.

Prerequisites
-------------
- ``azd auth login`` (AzureDeveloperCliCredential must be active)
- A WAV file (16 kHz, 16-bit PCM mono) with pharmaceutical speech.
  You can record one with Audacity or use an online TTS demo.
- Python packages: azure-cognitiveservices-speech, azure-identity,
  pyyaml, requests, pydantic-settings, python-dotenv

Usage
-----
    cd testing_special_terms
    python test_phrase_list.py --wav ../samples/pharma_lecture.wav

If you omit --wav, the script uses the built-in microphone for 30 s.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import threading
from pathlib import Path

# Allow imports from the backend package
_BACKEND_DIR = str(Path(__file__).resolve().parent.parent / "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import azure.cognitiveservices.speech as speechsdk  # noqa: E402

from app.config.settings import get_settings          # noqa: E402
from app.core.auth import TokenManager                 # noqa: E402
from glossary import Glossary                          # noqa: E402

# ── Helpers ───────────────────────────────────────────────────

GLOSSARY_PATH = Path(__file__).parent / "pharma_glossary.yaml"


def _build_config(
    token: str,
    region: str,
    source_lang: str,
    target_lang: str,
) -> speechsdk.translation.SpeechTranslationConfig:
    """Build a SpeechTranslationConfig using a Speech token."""
    cfg = speechsdk.translation.SpeechTranslationConfig(
        auth_token=token,
        region=region,
    )
    cfg.speech_recognition_language = source_lang
    cfg.add_target_language(target_lang)
    return cfg


def _audio_config_from_wav(wav_path: str) -> speechsdk.audio.AudioConfig:
    """Create an AudioConfig from a WAV file."""
    return speechsdk.audio.AudioConfig(filename=wav_path)


def _audio_config_from_mic() -> speechsdk.audio.AudioConfig:
    """Create an AudioConfig from the default microphone."""
    return speechsdk.audio.AudioConfig(use_default_microphone=True)


def _run_recognition(
    config: speechsdk.translation.SpeechTranslationConfig,
    audio_config: speechsdk.audio.AudioConfig,
    target_lang: str,
    phrase_list: list[str] | None = None,
    label: str = "",
) -> list[dict]:
    """
    Run continuous recognition to completion and return all final segments.

    Each segment is a dict with keys:
        source_text, translated_text, latency_ms
    """
    recognizer = speechsdk.translation.TranslationRecognizer(
        translation_config=config,
        audio_config=audio_config,
    )

    # Optionally add phrase list
    if phrase_list:
        grammar = speechsdk.PhraseListGrammar.from_recognizer(recognizer)
        for phrase in phrase_list:
            grammar.addPhrase(phrase)
        print(f"  [{label}] Loaded {len(phrase_list)} phrase-list entries")

    segments: list[dict] = []
    done_event = threading.Event()

    def on_recognized(evt):
        if evt.result.reason == speechsdk.ResultReason.TranslatedSpeech:
            segments.append({
                "source_text": evt.result.text,
                "translated_text": evt.result.translations.get(target_lang, ""),
            })

    def on_canceled(evt):
        if evt.reason == speechsdk.CancellationReason.Error:
            print(f"  [{label}] ❌ Error: {evt.error_details}")
        done_event.set()

    def on_session_stopped(evt):
        done_event.set()

    recognizer.recognized.connect(on_recognized)
    recognizer.canceled.connect(on_canceled)
    recognizer.session_stopped.connect(on_session_stopped)

    t0 = time.perf_counter()
    recognizer.start_continuous_recognition()
    done_event.wait(timeout=120)
    recognizer.stop_continuous_recognition()
    elapsed = time.perf_counter() - t0

    print(f"  [{label}] Done — {len(segments)} segments in {elapsed:.1f}s")
    return segments


# ── Main ──────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Phrase-list A/B test")
    parser.add_argument(
        "--wav",
        type=str,
        default=None,
        help="Path to a 16 kHz PCM WAV file. Omit to use mic (30 s).",
    )
    parser.add_argument(
        "--source-lang",
        type=str,
        default=None,
        help="Source language (default: from .env / en-US)",
    )
    parser.add_argument(
        "--target-lang",
        type=str,
        default=None,
        help="Target language code (default: from .env / de)",
    )
    args = parser.parse_args()

    # ── Settings & auth ───────────────────────────────────────
    settings = get_settings()
    source_lang = args.source_lang or settings.default_source_language
    target_lang = args.target_lang or settings.default_target_language

    print("=" * 65)
    print("  PHRASE-LIST A/B TEST")
    print("=" * 65)
    print(f"  Source language : {source_lang}")
    print(f"  Target language : {target_lang}")
    print(f"  Region          : {settings.speech_region}")
    print(f"  Audio source    : {args.wav or 'microphone (30 s)'}")
    print()

    # Authenticate
    print("  Authenticating via AzureDeveloperCliCredential ...")
    tm = TokenManager(settings)
    token = tm.get_speech_token()
    print(f"  Token acquired ({len(token)} chars)")
    print()

    # Load glossary phrase list
    glossary = Glossary(GLOSSARY_PATH, target_language=target_lang)
    phrase_list = glossary.get_phrase_list()
    print(f"  Glossary: {glossary}")
    print()

    # ── Audio config ──────────────────────────────────────────
    if args.wav:
        wav_path = os.path.abspath(args.wav)
        if not os.path.isfile(wav_path):
            print(f"  ❌ WAV file not found: {wav_path}")
            sys.exit(1)
        make_audio = lambda: _audio_config_from_wav(wav_path)  # noqa: E731
    else:
        make_audio = _audio_config_from_mic  # noqa: E731
        print("  🎤  Speak for up to 30 seconds, then stay silent to end.\n")

    # ── Run A (baseline — no phrase list) ─────────────────────
    print("─" * 65)
    print("  RUN A — Baseline (no phrase list)")
    print("─" * 65)
    cfg_a = _build_config(token, settings.speech_region, source_lang, target_lang)
    segments_a = _run_recognition(cfg_a, make_audio(), target_lang, label="A")

    # ── Run B (with phrase list) ──────────────────────────────
    print()
    print("─" * 65)
    print("  RUN B — With PhraseListGrammar")
    print("─" * 65)
    # Get a fresh token in case the first run took a while
    token = tm.get_speech_token()
    cfg_b = _build_config(token, settings.speech_region, source_lang, target_lang)
    segments_b = _run_recognition(cfg_b, make_audio(), target_lang, phrase_list=phrase_list, label="B")

    # ── Comparison ────────────────────────────────────────────
    print()
    print("=" * 65)
    print("  COMPARISON")
    print("=" * 65)

    max_segs = max(len(segments_a), len(segments_b))
    if max_segs == 0:
        print("  ⚠️  No segments captured in either run.")
        return

    for i in range(max_segs):
        seg_a = segments_a[i] if i < len(segments_a) else None
        seg_b = segments_b[i] if i < len(segments_b) else None

        print(f"\n  ── Segment {i + 1} ──")

        src_a = seg_a["source_text"] if seg_a else "(no segment)"
        src_b = seg_b["source_text"] if seg_b else "(no segment)"
        tr_a = seg_a["translated_text"] if seg_a else "(no segment)"
        tr_b = seg_b["translated_text"] if seg_b else "(no segment)"

        changed_src = "✅ CHANGED" if src_a != src_b else ""
        changed_tr = "✅ CHANGED" if tr_a != tr_b else ""

        print(f"  [A] STT : {src_a}")
        print(f"  [B] STT : {src_b}  {changed_src}")
        print(f"  [A] MT  : {tr_a}")
        print(f"  [B] MT  : {tr_b}  {changed_tr}")

    # Summary counts
    both = min(len(segments_a), len(segments_b))
    stt_diffs = sum(
        1
        for i in range(both)
        if segments_a[i]["source_text"] != segments_b[i]["source_text"]
    )
    mt_diffs = sum(
        1
        for i in range(both)
        if segments_a[i]["translated_text"] != segments_b[i]["translated_text"]
    )
    print()
    print("─" * 65)
    print(f"  Segments:  A={len(segments_a)}  B={len(segments_b)}")
    print(f"  STT diffs: {stt_diffs}/{both}")
    print(f"  MT  diffs: {mt_diffs}/{both}")
    print("─" * 65)


if __name__ == "__main__":
    main()
