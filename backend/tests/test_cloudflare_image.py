import asyncio
import base64
import io
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image

from app.config import settings
from app.core.auth import User
from app.models.generation import GenerateRequest
from app.routers import generations
from app.services.presets import MODEL_FOR_PROVIDER, PLATFORM_PRESETS
from app.services.providers import cloudflare_image
from app.services.providers.base import ProviderError, ProviderResult
from app.services.providers.cloudflare_image import _cloudflare_size, cloudflare_generate

MODEL = MODEL_FOR_PROVIDER["cloudflare"]


def _png(size=(64, 64)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "red").save(out, format="PNG")
    return out.getvalue()


def _call(monkeypatch, handler):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        cloudflare_image.httpx,
        "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    return asyncio.run(
        cloudflare_generate(
            account_id="acc", api_token="tok", prompt="ملابس أطفال",
            width=1080, height=1080, model=MODEL,
        )
    )


def test_sends_multipart_and_decodes_image(monkeypatch):
    seen = []

    def handler(request):
        seen.append(request)
        image = base64.b64encode(_png()).decode()
        return httpx.Response(
            200, json={"result": {"image": image}, "success": True}, headers={"cf-ray": "r1"}
        )

    result = _call(monkeypatch, handler)

    assert (result.image_bytes, result.request_id) == (_png(), "r1")
    request = seen[0]
    assert str(request.url) == (
        f"https://api.cloudflare.com/client/v4/accounts/acc/ai/run/{MODEL}"
    )
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    body = request.content.decode()
    for name, value in (("prompt", "ملابس أطفال"), ("width", "1024"), ("height", "1024")):
        assert f'name="{name}"\r\n\r\n{value}\r\n' in body
    assert "filename" not in body


@pytest.mark.parametrize(
    ("status", "body", "code"),
    [
        (429, {"errors": [{"code": 3036, "message": "limit"}]}, "FREE_LIMIT_REACHED"),
        (401, {"errors": [{"code": 10000, "message": "auth"}]}, "CLOUDFLARE_REJECTED"),
        (403, {"errors": []}, "CLOUDFLARE_REJECTED"),
        (404, {"errors": [{"code": 7003, "message": "route"}]}, "CLOUDFLARE_REJECTED"),
        (200, {"result": {}}, "EMPTY_RESPONSE"),
        (200, {"result": {"image": "not base64!"}}, "EMPTY_RESPONSE"),
        (200, {"result": None}, "EMPTY_RESPONSE"),
    ],
)
def test_known_failures(monkeypatch, status, body, code):
    with pytest.raises(ProviderError) as exc:
        _call(monkeypatch, lambda _: httpx.Response(status, json=body))
    assert exc.value.code == code


@pytest.mark.parametrize("status", [429, 500])
def test_other_http_errors_reach_the_shared_classifier(monkeypatch, status):
    with pytest.raises(httpx.HTTPStatusError):
        _call(monkeypatch, lambda _: httpx.Response(status, text="<html>busy</html>"))


@pytest.mark.parametrize("preset", PLATFORM_PRESETS)
def test_size_is_within_limits_and_keeps_shape(preset):
    width, height, _ = PLATFORM_PRESETS[preset]
    out_w, out_h = _cloudflare_size(width, height)
    assert 256 <= out_w <= 1920 and 256 <= out_h <= 1920
    assert out_w * out_h <= 1024 * 1024
    assert (out_w / out_h) == pytest.approx(width / height, rel=0.08)


@pytest.fixture
def route(monkeypatch):
    client = MagicMock()
    client.table.return_value.update.return_value.eq.return_value.execute.return_value.data = []
    single = client.table.return_value.select.return_value.eq.return_value.single
    single.return_value.execute.return_value.data = None
    provider = AsyncMock(return_value=ProviderResult(_png((1024, 1024)), "r1"))
    monkeypatch.setattr(generations, "get_service_client", lambda: client)
    monkeypatch.setattr(
        generations, "_get_brand_or_404", lambda *_: {"name": "B", "logo_path": None}
    )
    monkeypatch.setattr(generations, "_get_brand_kit_context", lambda *_: None)
    monkeypatch.setattr(generations, "cloudflare_generate", provider)
    monkeypatch.setattr(settings, "IMAGE_TEST_MODE", False)
    return MagicMock(client=client, provider=provider)


def _generate():
    body = GenerateRequest(
        prompt="ملابس أطفال", provider="cloudflare", platform_preset="facebook_post"
    )
    user = User(id="u", email="a@example.com")
    return asyncio.run(generations.generate_image(uuid4(), body, user))


def test_route_needs_no_brand_key(route, monkeypatch):
    monkeypatch.setattr(settings, "CLOUDFLARE_ACCOUNT_ID", "acc")
    monkeypatch.setattr(settings, "CLOUDFLARE_API_TOKEN", "tok")

    response = _generate()

    assert (response.status, response.provider, response.model) == (
        "succeeded", "cloudflare", MODEL,
    )
    assert route.provider.call_args.kwargs["account_id"] == "acc"
    assert route.provider.call_args.kwargs["api_token"] == "tok"
    assert "provider_keys" not in {c.args[0] for c in route.client.table.call_args_list}
    uploaded = route.client.storage.from_.return_value.upload.call_args.args[1]
    assert Image.open(io.BytesIO(uploaded)).size == (1200, 630)


@pytest.mark.parametrize(("account", "token"), [("", ""), ("acc", ""), ("", "tok")])
def test_not_configured(route, client, monkeypatch, account, token):
    monkeypatch.setattr(settings, "CLOUDFLARE_ACCOUNT_ID", account)
    monkeypatch.setattr(settings, "CLOUDFLARE_API_TOKEN", token)

    assert client.get("/health").json()["cloudflare_enabled"] is False
    with pytest.raises(HTTPException) as exc:
        _generate()
    assert exc.value.detail["error"]["code"] == "CLOUDFLARE_NOT_CONFIGURED"
    route.provider.assert_not_called()
    route.client.table.assert_not_called()
