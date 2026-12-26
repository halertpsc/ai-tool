import base64
import os

import pytest

import vllm_cli.images as images
from vllm_cli.images import Image, ImageError, build_user_content, load_image, parse_source

PNG = b"\x89PNG\r\n\x1a\n" + b"rest"


@pytest.mark.parametrize("text, expected", [
    ("cat.png", "cat.png"),
    ("  cat.png ", "cat.png"),
    (r"C:\My Pictures\cat.png", r"C:\My Pictures\cat.png"),
    (r'"C:\My Pictures\cat.png"', r"C:\My Pictures\cat.png"),
    ("'my cat.png'", "my cat.png"),
    ("\"cat.png'", "\"cat.png'"),
    ("\"'cat.png'\"", "'cat.png'"),
    ('"', '"'),
])
def test_parse_source(text, expected):
    assert parse_source(text) == expected


@pytest.mark.parametrize("data, mime_type", [
    (PNG, "image/png"),
    (b"\xff\xd8\xff\xe0rest", "image/jpeg"),
    (b"GIF87arest", "image/gif"),
    (b"GIF89arest", "image/gif"),
    (b"RIFF\x00\x00\x00\x00WEBPrest", "image/webp"),
])
def test_format_comes_from_contents_not_extension(tmp_path, data, mime_type):
    path = tmp_path / "wrong extension.txt"
    path.write_bytes(data)
    image = load_image(str(path))
    assert image.source == str(path)
    assert image.url == f"data:{mime_type};base64,{base64.b64encode(data).decode()}"


@pytest.mark.parametrize("data", [b"", b"plain text", b"RIFF\x00\x00\x00\x00WAVE"])
def test_unsupported_contents_rejected(tmp_path, data):
    path = tmp_path / "fake.png"
    path.write_bytes(data)
    with pytest.raises(ImageError, match="PNG, JPEG, WebP, GIF"):
        load_image(str(path))


def test_missing_file_and_directory_rejected(tmp_path):
    with pytest.raises(ImageError, match="missing.png.*does not exist"):
        load_image(str(tmp_path / "missing.png"))
    with pytest.raises(ImageError, match="is a directory"):
        load_image(str(tmp_path))


def test_size_limit(tmp_path, monkeypatch):
    assert images.MAX_IMAGE_BYTES == 20 * 1024 * 1024
    monkeypatch.setattr(images, "MAX_IMAGE_BYTES", len(PNG))
    path = tmp_path / "a.png"
    path.write_bytes(PNG)
    load_image(str(path))
    path.write_bytes(PNG + b"x")
    with pytest.raises(ImageError, match="20 MB"):
        load_image(str(path))


def test_home_directory_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    (tmp_path / "a.png").write_bytes(PNG)
    assert load_image("~/a.png").source == os.path.expanduser("~/a.png")


@pytest.mark.parametrize("url", ["http://x/a.png", "https://x/~a b.jpg?q=1", "HTTPS://X/a"])
def test_url_passed_through(url):
    assert load_image(url) == Image(url, url)


def test_build_user_content():
    assert build_user_content("hi", []) == "hi"
    assert build_user_content("hi", [Image("a", "http://a"), Image("b", "http://b")]) == [
        {"type": "text", "text": "hi"},
        {"type": "image_url", "image_url": {"url": "http://a"}},
        {"type": "image_url", "image_url": {"url": "http://b"}},
    ]
