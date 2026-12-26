"""Loading images named by the user and building chat message content from them."""

import base64
import os
from dataclasses import dataclass
from typing import List, Optional, Union

MAX_IMAGE_MB = 20
MAX_IMAGE_BYTES = MAX_IMAGE_MB * 1024 * 1024
SUPPORTED_FORMATS = "PNG, JPEG, WebP, GIF"


class ImageError(Exception):
    """The image source given by the user cannot be used."""


@dataclass(frozen=True)
class Image:
    source: str  # what the user named, for display
    url: str  # what is sent: an http(s) URL or a base64 data: URL


def parse_source(text: str) -> str:
    """Turn the text after `/image` into a source. The whole text is the source, so
    paths with spaces work; one pair of matching surrounding quotes is removed."""
    source = text.strip()
    if len(source) >= 2 and source[0] == source[-1] and source[0] in "\"'":
        source = source[1:-1]
    return source


def load_image(source: str) -> Image:
    """Load a local file as a data: URL; pass http(s) URLs through without fetching them."""
    if source.lower().startswith(("http://", "https://")):
        return Image(source, source)

    path = os.path.expanduser(source)
    if os.path.isdir(path):
        raise ImageError(f"'{path}' is a directory, not an image file")
    if not os.path.isfile(path):
        raise ImageError(f"image file '{path}' does not exist")
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_IMAGE_BYTES + 1)
    except OSError as exc:
        raise ImageError(f"cannot read image file '{path}': {exc.strerror or exc}")

    if len(data) > MAX_IMAGE_BYTES:
        raise ImageError(f"'{path}' is larger than the {MAX_IMAGE_MB} MB limit")
    mime_type = _detect_mime_type(data)
    if mime_type is None:
        raise ImageError(
            f"'{path}' is not a supported image. Supported formats: {SUPPORTED_FORMATS}"
        )
    encoded = base64.b64encode(data).decode("ascii")
    return Image(path, f"data:{mime_type};base64,{encoded}")


def build_user_content(text: str, images: List[Image]) -> Union[str, List[dict]]:
    """Plain string without images, otherwise a text part followed by image_url parts."""
    if not images:
        return text
    parts: List[dict] = [{"type": "text", "text": text}]
    parts.extend({"type": "image_url", "image_url": {"url": image.url}} for image in images)
    return parts


def _detect_mime_type(data: bytes) -> Optional[str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None
