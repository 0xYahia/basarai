import asyncio
import io
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from PIL import Image

from app.config import Settings, settings
from app.core.auth import User
from app.models.generation import GenerateRequest
from app.routers import generations
from app.services.presets import PLATFORM_PRESETS
from app.services.providers.placeholder_image import (
    PLACEHOLDER_MODEL,
    placeholder_generate,
)

USER = User(id="u", email="a@example.com")


@pytest.fixture
def pipeline(monkeypatch):
    """Generate route with the database and both providers replaced."""
    client = MagicMock()
    client.table.return_value.update.return_value.eq.return_value.execute.return_value.data = []
    single = client.table.return_value.select.return_value.eq.return_value.single
    single.return_value.execute.return_value.data = None
    mocks = MagicMock(client=client, openai=AsyncMock())
    monkeypatch.setattr(generations, "get_service_client", lambda: client)
    monkeypatch.setattr(
        generations, "_get_brand_or_404", lambda *_: {"name": "B", "logo_path": None}
    )
    monkeypatch.setattr(generations, "_get_brand_kit_context", lambda *_: None)
    monkeypatch.setattr(generations, "read_secret", mocks.read_secret)
    monkeypatch.setattr(generations, "openai_generate", mocks.openai)
    monkeypatch.setattr(generations, "gemini_generate", mocks.gemini)
    return mocks


def _generate(provider):
    body = GenerateRequest(
        prompt="ملابس أطفال", provider=provider, platform_preset="facebook_post"
    )
    return asyncio.run(generations.generate_image(uuid4(), body, USER))


def test_off_by_default():
    assert Settings.model_fields["IMAGE_TEST_MODE"].default is False


@pytest.mark.parametrize("provider", ["openai", "gemini"])
def test_on_needs_no_key_and_calls_no_provider(pipeline, monkeypatch, provider):
    monkeypatch.setattr(settings, "IMAGE_TEST_MODE", True)

    response = _generate(provider)

    assert response.status == "succeeded"
    assert response.model == PLACEHOLDER_MODEL
    pipeline.read_secret.assert_not_called()
    pipeline.openai.assert_not_called()
    pipeline.gemini.assert_not_called()
    tables = {call.args[0] for call in pipeline.client.table.call_args_list}
    assert "provider_keys" not in tables
    uploaded = pipeline.client.storage.from_.return_value.upload.call_args.args[1]
    assert Image.open(io.BytesIO(uploaded)).size == (1200, 630)


def test_off_still_requires_a_key(pipeline, monkeypatch):
    monkeypatch.setattr(settings, "IMAGE_TEST_MODE", False)
    monkeypatch.setattr(
        generations,
        "_get_active_key_or_400",
        MagicMock(side_effect=HTTPException(400, "NO_ACTIVE_KEY")),
    )
    with pytest.raises(HTTPException) as exc:
        _generate("openai")
    assert exc.value.status_code == 400


@pytest.mark.parametrize("preset", PLATFORM_PRESETS)
def test_placeholder_matches_every_preset_size(preset):
    width, height, _ = PLATFORM_PRESETS[preset]
    result = placeholder_generate(prompt="hello", width=width, height=height)
    image = Image.open(io.BytesIO(result.image_bytes))
    assert (image.format, image.size) == ("PNG", (width, height))


@pytest.mark.parametrize("enabled", [True, False])
def test_health_reports_mode(client, monkeypatch, enabled):
    monkeypatch.setattr(settings, "IMAGE_TEST_MODE", enabled)
    assert client.get("/health").json()["image_test_mode"] is enabled
