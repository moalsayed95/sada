"""
Post-Processing Term Dictionary Test
=====================================

Validates the glossary-based post-processing pipeline:
  1. Unit tests — apply the YAML glossary to known bad translations
     and assert the corrections match expectations.
  2. Live test  — run Azure Translation on a WAV / mic, then apply
     the glossary on the translated text and show before/after.

Prerequisites
-------------
- ``pip install pyyaml`` (no Azure SDK needed for unit tests)
- For the live test: same prereqs as test_phrase_list.py

Usage
-----
    # Unit tests only (no Azure credentials required)
    python test_post_processing.py

    # Live test (requires azd auth login + WAV file)
    python test_post_processing.py --live --wav ../samples/pharma_lecture.wav
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import threading
from pathlib import Path
from textwrap import dedent

# Allow imports from the backend package (needed for --live mode)
_BACKEND_DIR = str(Path(__file__).resolve().parent.parent / "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from glossary import Glossary  # noqa: E402

GLOSSARY_PATH = Path(__file__).parent / "pharma_glossary.yaml"

# ══════════════════════════════════════════════════════════════
#                       UNIT TESTS
# ══════════════════════════════════════════════════════════════

# Each tuple: (input_text, expected_output_text_substring, description)
UNIT_CASES: list[tuple[str, str, str]] = [
    # Compound-word splitting fix
    (
        "Die Neben Wirkung von Paracetamol ist gering.",
        "Die Nebenwirkung von Paracetamol ist gering.",
        "Compound-word fix: 'Neben Wirkung' → 'Nebenwirkung'",
    ),
    # Compound-word: Blutspiegel
    (
        "Der Blut Spiegel des Patienten wurde gemessen.",
        "Der Blutspiegel des Patienten wurde gemessen.",
        "Compound-word fix: 'Blut Spiegel' → 'Blutspiegel'",
    ),
    # Compound-word: Plasmaspiegel
    (
        "Der Plasma Spiegel steigt nach 2 Stunden.",
        "Der Plasmaspiegel steigt nach 2 Stunden.",
        "Compound-word fix: 'Plasma Spiegel' → 'Plasmaspiegel'",
    ),
    # Brand name: Aspirin®
    (
        "Der Patient nimmt aspirin ein.",
        "Der Patient nimmt Aspirin® ein.",
        "Brand name correction: 'aspirin' → 'Aspirin®'",
    ),
    # Wirksamkeitsstudie
    (
        "Die Wirksamkeit Studie zeigt positive Ergebnisse.",
        "Die Wirksamkeitsstudie zeigt positive Ergebnisse.",
        "Compound-word fix: 'Wirksamkeit Studie' → 'Wirksamkeitsstudie'",
    ),
    # Clinical terms — capitalisation
    (
        "Die pharmakokinetik von Ibuprofen ist gut untersucht.",
        "Die Pharmakokinetik von Ibuprofen ist gut untersucht.",
        "Term capitalisation: 'pharmakokinetik' → 'Pharmakokinetik'",
    ),
    # Cytochrom P450 English form → German
    (
        "Das Enzym cytochrome p450 ist relevant.",
        "Das Enzym Cytochrom P450 ist relevant.",
        "English→German term: 'cytochrome p450' → 'Cytochrom P450'",
    ),
    # Multiple terms in one sentence
    (
        "Die bioverfügbarkeit und die halbwertszeit bestimmen die dosierung.",
        "Die Bioverfügbarkeit und die Halbwertszeit bestimmen die Dosierung.",
        "Multiple terms corrected in one pass",
    ),
    # No false positives — text without glossary terms should be unchanged
    (
        "Das Wetter in München ist heute schön.",
        "Das Wetter in München ist heute schön.",
        "No-op: text without pharma terms is unchanged",
    ),
    # Gegenanzeige
    (
        "Es gibt eine Gegen Anzeige für dieses Medikament.",
        "Es gibt eine Gegenanzeige für dieses Medikament.",
        "Compound-word fix: 'Gegen Anzeige' → 'Gegenanzeige'",
    ),
]


def run_unit_tests(glossary: Glossary) -> tuple[int, int]:
    """Run unit test cases. Returns (passed, total)."""
    print("=" * 65)
    print("  POST-PROCESSING UNIT TESTS")
    print("=" * 65)
    print(f"  Glossary : {glossary}")
    print(f"  Cases    : {len(UNIT_CASES)}")
    print()

    passed = 0
    for i, (input_text, expected, desc) in enumerate(UNIT_CASES, 1):
        result = glossary.apply(input_text)
        ok = expected in result  # substring check for flexibility
        status = "✅ PASS" if ok else "❌ FAIL"
        passed += int(ok)

        print(f"  {status}  #{i}: {desc}")
        if not ok:
            print(f"         Input    : {input_text}")
            print(f"         Expected : {expected}")
            print(f"         Got      : {result}")
        else:
            # Show the transformation for visibility
            if input_text != result:
                print(f"         '{input_text}'")
                print(f"       → '{result}'")

    print()
    print("─" * 65)
    print(f"  Results: {passed}/{len(UNIT_CASES)} passed")
    print("─" * 65)
    return passed, len(UNIT_CASES)


# ══════════════════════════════════════════════════════════════
#                       LIVE TEST
# ══════════════════════════════════════════════════════════════

def run_live_test(glossary: Glossary, wav_path: str | None) -> None:
    """
    Run Azure Translation + apply glossary post-processing.
    Shows before / after for each translated segment.
    """
    import azure.cognitiveservices.speech as speechsdk
    from app.config.settings import get_settings
    from app.core.auth import TokenManager

    settings = get_settings()
    source_lang = settings.default_source_language
    target_lang = settings.default_target_language

    print()
    print("=" * 65)
    print("  LIVE POST-PROCESSING TEST")
    print("=" * 65)
    print(f"  Source language : {source_lang}")
    print(f"  Target language : {target_lang}")
    print(f"  Audio source    : {wav_path or 'microphone (30 s)'}")
    print()

    # Auth
    print("  Authenticating ...")
    tm = TokenManager(settings)
    token = tm.get_speech_token()
    print(f"  Token acquired ({len(token)} chars)")
    print()

    # Config
    cfg = speechsdk.translation.SpeechTranslationConfig(
        auth_token=token,
        region=settings.speech_region,
    )
    cfg.speech_recognition_language = source_lang
    cfg.add_target_language(target_lang)

    # Also add phrase list for best results
    if wav_path:
        audio_cfg = speechsdk.audio.AudioConfig(filename=os.path.abspath(wav_path))
    else:
        audio_cfg = speechsdk.audio.AudioConfig(use_default_microphone=True)
        print("  🎤  Speak for up to 30 seconds, then stay silent to end.\n")

    recognizer = speechsdk.translation.TranslationRecognizer(
        translation_config=cfg,
        audio_config=audio_cfg,
    )

    # Add phrase list from glossary
    phrase_list = glossary.get_phrase_list()
    if phrase_list:
        grammar = speechsdk.PhraseListGrammar.from_recognizer(recognizer)
        for phrase in phrase_list:
            grammar.addPhrase(phrase)
        print(f"  Loaded {len(phrase_list)} phrase-list entries")

    # Collect segments
    segments: list[dict] = []
    done_event = threading.Event()

    def on_recognized(evt):
        if evt.result.reason == speechsdk.ResultReason.TranslatedSpeech:
            raw_translation = evt.result.translations.get(target_lang, "")
            corrected = glossary.apply(raw_translation)
            segments.append({
                "source": evt.result.text,
                "raw_translation": raw_translation,
                "corrected": corrected,
                "changed": raw_translation != corrected,
            })

    def on_canceled(evt):
        if evt.reason == speechsdk.CancellationReason.Error:
            print(f"  ❌ Error: {evt.error_details}")
        done_event.set()

    def on_stopped(evt):
        done_event.set()

    recognizer.recognized.connect(on_recognized)
    recognizer.canceled.connect(on_canceled)
    recognizer.session_stopped.connect(on_stopped)

    recognizer.start_continuous_recognition()
    done_event.wait(timeout=120)
    recognizer.stop_continuous_recognition()

    # Display results
    print()
    print("─" * 65)
    print("  RESULTS (before → after glossary)")
    print("─" * 65)

    corrections = 0
    for i, seg in enumerate(segments, 1):
        flag = "🔧" if seg["changed"] else "  "
        print(f"\n  {flag} Segment {i}")
        print(f"     STT    : {seg['source']}")
        print(f"     Raw MT : {seg['raw_translation']}")
        if seg["changed"]:
            print(f"     Fixed  : {seg['corrected']}")
            corrections += 1
        else:
            print(f"     (no corrections needed)")

    print()
    print("─" * 65)
    print(f"  Total segments: {len(segments)}")
    print(f"  Corrections   : {corrections}")
    print("─" * 65)


# ══════════════════════════════════════════════════════════════
#                          MAIN
# ══════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(description="Post-processing term dictionary test")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run a live Azure Translation test (requires credentials)",
    )
    parser.add_argument(
        "--wav",
        type=str,
        default=None,
        help="WAV file for live test (implies --live)",
    )
    args = parser.parse_args()

    glossary = Glossary(GLOSSARY_PATH, target_language="de")

    # Always run unit tests
    passed, total = run_unit_tests(glossary)

    # Optionally run live test
    if args.live or args.wav:
        run_live_test(glossary, wav_path=args.wav)
    else:
        print()
        print("  💡 Tip: add --live or --wav <file> to run the Azure live test.")
        print()

    # Exit code
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
