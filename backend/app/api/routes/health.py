"""
Health check endpoint.
"""

from fastapi import APIRouter, Depends

import azure.cognitiveservices.speech as speechsdk

from app.config.settings import Settings, get_settings
from app.models.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    auth_mode = "azure_identity" if settings.speech_resource_id else "api_key"
    return HealthResponse(
        status="ok",
        region=settings.speech_region,
        auth_mode=auth_mode,
        sdk_version=speechsdk.__version__,
    )
