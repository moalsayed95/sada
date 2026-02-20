"""
Language listing endpoints.
"""

from fastapi import APIRouter

from app.models.schemas import LanguageInfo, LanguagesResponse
from app.services.voices import SUPPORTED_LANGUAGES, TARGET_LANGUAGE_CODES

router = APIRouter(tags=["languages"])


@router.get("/languages", response_model=LanguagesResponse)
async def list_languages() -> LanguagesResponse:
    """Return all supported source and target languages."""
    source = [
        LanguageInfo(code=code, name=name, recognition_code=code)
        for code, name in SUPPORTED_LANGUAGES.items()
    ]
    target = [
        LanguageInfo(code=code, name=name)
        for code, name in TARGET_LANGUAGE_CODES.items()
    ]
    return LanguagesResponse(source_languages=source, target_languages=target)
