import base64
import binascii
import logging
import math

import httpx

from app.services.providers.base import ProviderError, ProviderResult

logger = logging.getLogger(__name__)

CLOUDFLARE_RUN_URL = "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"

# Billing has a 1 MP minimum, so staying at or under 1 MP keeps every preset at
# the lowest price. The model accepts 256-1920 px per side.
_MAX_PIXELS = 1024 * 1024
_MIN_SIDE = 256
_MAX_SIDE = 1920
_STEP = 32

# https://developers.cloudflare.com/workers-ai/platform/errors/
_DAILY_LIMIT_CODE = 3036


def _cloudflare_size(width: int, height: int) -> tuple[int, int]:
    """Largest size of about the same shape within 1 MP and the model's limits."""
    scale = min(math.sqrt(_MAX_PIXELS / (width * height)), _MAX_SIDE / max(width, height))

    def fit(side: int) -> int:
        return max(_MIN_SIDE, int(side * scale) // _STEP * _STEP)

    return fit(width), fit(height)


def _error_codes(response: httpx.Response) -> set[int]:
    try:
        return {error["code"] for error in response.json()["errors"]}
    except (ValueError, KeyError, TypeError):
        return set()


async def cloudflare_generate(
    *,
    account_id: str,
    api_token: str,
    prompt: str,
    width: int,
    height: int,
    model: str,
) -> ProviderResult:
    out_width, out_height = _cloudflare_size(width, height)
    logger.info("cloudflare_generate: model=%s size=%dx%d", model, out_width, out_height)
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        response = await client.post(
            CLOUDFLARE_RUN_URL.format(account_id=account_id, model=model),
            headers={"Authorization": f"Bearer {api_token}"},
            # The model only takes multipart; (None, value) sends a plain field.
            files={
                "prompt": (None, prompt),
                "width": (None, str(out_width)),
                "height": (None, str(out_height)),
            },
        )

    request_id = response.headers.get("cf-ray")
    if response.status_code >= 400:
        logger.error(
            "cloudflare_generate http error: status=%s request_id=%s body=%s",
            response.status_code, request_id, response.text[:1000],
        )
        if _DAILY_LIMIT_CODE in _error_codes(response):
            raise ProviderError(
                "FREE_LIMIT_REACHED",
                "Today's free Cloudflare images are used up. They reset at 00:00 UTC.",
            )
        if response.status_code in (401, 403, 404):
            raise ProviderError(
                "CLOUDFLARE_REJECTED",
                "Cloudflare rejected the request. Check CLOUDFLARE_ACCOUNT_ID and "
                "CLOUDFLARE_API_TOKEN in the server settings.",
            )
    response.raise_for_status()

    try:
        image_bytes = base64.b64decode(response.json()["result"]["image"], validate=True)
    except (ValueError, KeyError, TypeError, binascii.Error) as e:
        raise ProviderError(
            "EMPTY_RESPONSE",
            "The provider returned no image. Please try again.",
        ) from e

    return ProviderResult(image_bytes=image_bytes, request_id=request_id)
