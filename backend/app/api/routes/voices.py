"""
Voice listing endpoint.
"""

from fastapi import APIRouter, Depends, Query

from app.config.settings import Settings, get_settings
from app.api.deps import get_token_manager
from app.core.auth import TokenManager
from app.models.schemas import VoiceInfo, VoicesResponse
from app.services.voices import (
    get_voice_for_language,
    list_voices_for_language,
)

router = APIRouter(tags=["voices"])


@router.get("/voices", response_model=VoicesResponse)
async def list_voices(
    language: str = Query(default="de-DE", description="BCP-47 locale, e.g. de-DE"),
    settings: Settings = Depends(get_settings),
    token_mgr: TokenManager = Depends(get_token_manager),
) -> VoicesResponse:
    """List all available TTS voices for a language."""
    token = token_mgr.get_speech_token()
    raw_voices = list_voices_for_language(settings, token, language)

    voices = [
        VoiceInfo(
            name=v["name"],
            locale=v["locale"],
            tier=v["tier"],
            gender=v["gender"],
        )
        for v in raw_voices
    ]

    # Extract the short target code (e.g. "de-DE" → "de")
    short_code = language.split("-")[0]
    recommended = get_voice_for_language(short_code)

    return VoicesResponse(
        language=language,
        voices=voices,
        recommended=recommended,
    )
