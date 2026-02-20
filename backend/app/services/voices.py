"""
Voice mapping and discovery service.

Provides the voice name for each target language and can query
Azure for all available voices at runtime.
"""

from __future__ import annotations

import logging

import azure.cognitiveservices.speech as speechsdk

from app.config.settings import Settings

logger = logging.getLogger(__name__)

# ── Curated voice map (best voice per language) ──────────────
# German uses Dragon HD Seraphina (selected after voice comparison).
# Fallback: de-DE-SeraphinaMultilingualNeural
VOICE_MAP: dict[str, str] = {
    "de": "de-DE-Seraphina:DragonHDLatestNeural",
    "en": "en-US-AriaNeural",
    "es": "es-ES-ElviraNeural",
    "fr": "fr-FR-DeniseNeural",
    "it": "it-IT-ElsaNeural",
    "ja": "ja-JP-NanamiNeural",
    "ko": "ko-KR-SunHiNeural",
    "pt": "pt-BR-FranciscaNeural",
    "zh-Hans": "zh-CN-XiaoxiaoNeural",
    "ar": "ar-SA-ZariyahNeural",
    "ru": "ru-RU-SvetlanaNeural",
    "nl": "nl-NL-ColetteNeural",
    "pl": "pl-PL-AgnieszkaNeural",
    "hi": "hi-IN-SwaraNeural",
    "tr": "tr-TR-EmelNeural",
    "sv": "sv-SE-SofieNeural",
    "da": "da-DK-ChristelNeural",
    "nb": "nb-NO-PernilleNeural",
    "fi": "fi-FI-NooraNeural",
    "el": "el-GR-AthinaNeural",
    "he": "he-IL-HilaNeural",
    "th": "th-TH-PremwadeeNeural",
    "vi": "vi-VN-HoaiMyNeural",
    "id": "id-ID-GadisNeural",
    "ms": "ms-MY-YasminNeural",
    "cs": "cs-CZ-VlastaNeural",
    "hu": "hu-HU-NoemiNeural",
    "ro": "ro-RO-AlinaNeural",
    "uk": "uk-UA-PolinaNeural",
    "bg": "bg-BG-KalinaNeural",
}

# ── Supported languages (recognition code → display name) ─────
SUPPORTED_LANGUAGES: dict[str, str] = {
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "de-DE": "German",
    "fr-FR": "French",
    "es-ES": "Spanish",
    "it-IT": "Italian",
    "pt-BR": "Portuguese (Brazil)",
    "ja-JP": "Japanese",
    "ko-KR": "Korean",
    "zh-CN": "Chinese (Simplified)",
    "ar-SA": "Arabic",
    "ru-RU": "Russian",
    "nl-NL": "Dutch",
    "pl-PL": "Polish",
    "hi-IN": "Hindi",
    "tr-TR": "Turkish",
    "sv-SE": "Swedish",
    "da-DK": "Danish",
    "nb-NO": "Norwegian",
    "fi-FI": "Finnish",
    "el-GR": "Greek",
    "he-IL": "Hebrew",
    "th-TH": "Thai",
    "vi-VN": "Vietnamese",
    "id-ID": "Indonesian",
    "ms-MY": "Malay",
    "cs-CZ": "Czech",
    "hu-HU": "Hungarian",
    "ro-RO": "Romanian",
    "uk-UA": "Ukrainian",
    "bg-BG": "Bulgarian",
}

# Target language codes (used by the translation API)
TARGET_LANGUAGE_CODES: dict[str, str] = {
    "de": "German",
    "en": "English",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "pt": "Portuguese",
    "ja": "Japanese",
    "ko": "Korean",
    "zh-Hans": "Chinese (Simplified)",
    "ar": "Arabic",
    "ru": "Russian",
    "nl": "Dutch",
    "pl": "Polish",
    "hi": "Hindi",
    "tr": "Turkish",
    "sv": "Swedish",
    "da": "Danish",
    "nb": "Norwegian",
    "fi": "Finnish",
    "el": "Greek",
    "he": "Hebrew",
    "th": "Thai",
    "vi": "Vietnamese",
    "id": "Indonesian",
    "ms": "Malay",
    "cs": "Czech",
    "hu": "Hungarian",
    "ro": "Romanian",
    "uk": "Ukrainian",
    "bg": "Bulgarian",
}


def get_voice_for_language(target_language: str) -> str:
    """Get the recommended TTS voice for a target language code."""
    return VOICE_MAP.get(target_language, VOICE_MAP["en"])


def classify_voice_tier(voice_name: str) -> str:
    """Classify a voice name into its quality tier."""
    name_lower = voice_name.lower()
    if "dragonhd" in name_lower:
        return "HD Dragon"
    elif "multilingual" in name_lower:
        return "Multilingual"
    else:
        return "Standard Neural"


def list_voices_for_language(settings: Settings, auth_token: str, language: str) -> list[dict]:
    """
    Query Azure for all available TTS voices for a given language.

    Returns a list of dicts with name, locale, tier, gender.
    """
    config = speechsdk.SpeechConfig(auth_token=auth_token, region=settings.speech_region)
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=config, audio_config=None)

    result = synthesizer.get_voices_async(locale=language).get()

    if result.reason != speechsdk.ResultReason.VoicesListRetrieved:
        logger.warning("Failed to retrieve voices: %s", result.reason)
        return []

    voices = []
    for voice in result.voices:
        voices.append({
            "name": voice.short_name,
            "locale": voice.locale,
            "tier": classify_voice_tier(voice.short_name),
            "gender": "Female" if voice.gender == speechsdk.SynthesisVoiceGender.Female else "Male",
        })

    return voices
