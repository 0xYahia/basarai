import hashlib
import io

from PIL import Image, ImageDraw, ImageFont

from app.services.providers.base import ProviderResult

PLACEHOLDER_MODEL = "test-placeholder"


def placeholder_generate(*, prompt: str, width: int, height: int) -> ProviderResult:
    """Draw a labelled stand-in image locally: no API key, network call or cost.

    The background colour comes from the prompt, so different prompts are easy
    to tell apart. The prompt is not drawn: the bundled font has no Arabic.
    """
    digest = hashlib.sha256(prompt.encode()).digest()
    background = tuple(40 + channel % 120 for channel in digest[:3])
    image = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(image)

    unit = min(width, height)
    inset = unit // 20
    draw.rectangle(
        (inset, inset, width - inset, height - inset),
        outline="white",
        width=max(2, unit // 200),
    )
    center = (width // 2, height // 2)
    draw.text(
        (center[0], center[1] - unit // 14), "TEST IMAGE",
        fill="white", anchor="mm", font=ImageFont.load_default(size=unit // 8),
    )
    draw.text(
        (center[0], center[1] + unit // 12), f"{width} x {height} - not made by AI",
        fill="white", anchor="mm", font=ImageFont.load_default(size=unit // 20),
    )

    out = io.BytesIO()
    image.save(out, format="PNG")
    return ProviderResult(image_bytes=out.getvalue(), request_id=None)
