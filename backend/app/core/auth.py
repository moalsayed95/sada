"""
Azure Identity authentication for Speech SDK.

API key auth is DISABLED on our resource. We authenticate via:
  1. AzureDeveloperCliCredential → AAD token
  2. Exchange AAD token for Speech service token via STS endpoint
  3. Use the Speech token with SpeechTranslationConfig / SpeechConfig

Tokens expire after ~10 minutes, so we cache and auto-refresh.
"""

import logging
import time

import requests
from azure.identity import AzureDeveloperCliCredential

from app.config.settings import Settings

logger = logging.getLogger(__name__)

# Speech tokens are valid for 10 minutes; refresh at 9 minutes.
_TOKEN_LIFETIME_SECONDS = 10 * 60
_TOKEN_REFRESH_MARGIN = 60


class TokenManager:
    """Manages Speech service token lifecycle (fetch, cache, refresh)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._speech_token: str | None = None
        self._token_acquired_at: float = 0.0
        self._credential: AzureDeveloperCliCredential | None = None

    # ── Public API ────────────────────────────────────────────

    def get_speech_token(self) -> str:
        """Return a valid Speech service token, refreshing if needed."""
        if self._is_token_valid():
            return self._speech_token  # type: ignore[return-value]

        logger.info("Acquiring new Speech service token via Azure Identity...")
        aad_token = self._get_aad_token()
        self._speech_token = self._exchange_for_speech_token(aad_token)
        self._token_acquired_at = time.monotonic()
        logger.info("Speech token acquired (length=%d)", len(self._speech_token))
        return self._speech_token

    # ── Internals ─────────────────────────────────────────────

    def _is_token_valid(self) -> bool:
        if self._speech_token is None:
            return False
        elapsed = time.monotonic() - self._token_acquired_at
        return elapsed < (_TOKEN_LIFETIME_SECONDS - _TOKEN_REFRESH_MARGIN)

    def _get_aad_token(self) -> str:
        """Get an AAD token scoped to Cognitive Services."""
        if self._credential is None:
            self._credential = AzureDeveloperCliCredential(
                tenant_id=self._settings.azure_tenant_id,
                process_timeout=60,
            )
        token = self._credential.get_token("https://cognitiveservices.azure.com/.default")
        return token.token

    def _exchange_for_speech_token(self, aad_token: str) -> str:
        """Exchange an AAD bearer token for a short-lived Speech service token."""
        resp = requests.post(
            self._settings.token_endpoint,
            headers={
                "Authorization": f"Bearer {aad_token}",
                "Content-Length": "0",
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.text
