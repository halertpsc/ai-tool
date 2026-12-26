from unittest.mock import patch

import httpx
import pytest

from vllm_cli.client import ApiError, VllmClient


def test_headers_include_referer_and_title_when_set():
    client = VllmClient("http://localhost:8000", "model", referer="https://example.com", title="My App")
    try:
        assert client._client.headers["HTTP-Referer"] == "https://example.com"
        assert client._client.headers["X-Title"] == "My App"
    finally:
        client.close()


def test_headers_omit_referer_and_title_when_unset():
    client = VllmClient("http://localhost:8000", "model")
    try:
        assert "HTTP-Referer" not in client._client.headers
        assert "X-Title" not in client._client.headers
    finally:
        client.close()


def test_headers_include_api_key_and_referer_together():
    client = VllmClient("http://localhost:8000", "model", api_key="secret", referer="https://example.com")
    try:
        assert client._client.headers["Authorization"] == "Bearer secret"
        assert client._client.headers["HTTP-Referer"] == "https://example.com"
        assert "X-Title" not in client._client.headers
    finally:
        client.close()


# ------------------------------------------------------------------
# API errors and vision detection
# ------------------------------------------------------------------

def _client_with(handler):
    real_client = httpx.Client
    with patch.object(
        httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    ):
        return VllmClient("http://test:8000", "my-model")


def _models(*entries):
    return lambda request: httpx.Response(200, json={"data": list(entries)})


def test_api_error_keeps_message_and_exit_code():
    client = _client_with(lambda r: httpx.Response(400, json={"error": {"message": "bad"}}))
    with pytest.raises(SystemExit) as info:
        client.chat([])
    assert isinstance(info.value, ApiError)
    assert info.value.status_code == 400
    # A string code makes Python print it and exit with status 1.
    assert info.value.code == str(info.value) == "API error 400: bad"


@pytest.mark.parametrize("modalities, expected", [
    (["text", "image"], True),
    (["text"], False),
    ([], False),
    ("image", None),
])
def test_supports_vision_reads_modalities(modalities, expected):
    entry = {"id": "my-model", "architecture": {"input_modalities": modalities}}
    other = {"id": "other", "architecture": {"input_modalities": ["text"]}}
    assert _client_with(_models(other, entry)).supports_vision() is expected


@pytest.mark.parametrize("entries", [
    [],
    [{"id": "other", "architecture": {"input_modalities": ["image"]}}],
    [{"id": "my-model"}],
    [{"id": "my-model", "architecture": None}],
    [{"id": "my-model", "architecture": {}}],
    ["my-model"],
])
def test_supports_vision_unknown_without_metadata(entries):
    assert _client_with(_models(*entries)).supports_vision() is None


@pytest.mark.parametrize("response", [
    httpx.Response(200, text="not json"),
    httpx.Response(200, json=["unexpected"]),
    httpx.Response(200, json={"data": None}),
    httpx.Response(404, json={"error": "no"}),
])
def test_supports_vision_unknown_on_bad_response(response):
    assert _client_with(lambda r: response).supports_vision() is None


@pytest.mark.parametrize("error", [httpx.ReadTimeout, httpx.ConnectError])
def test_supports_vision_unknown_on_transport_error(error):
    def handler(request):
        raise error("failed", request=request)

    assert _client_with(handler).supports_vision() is None


def test_supports_vision_request():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"data": []})

    _client_with(handler).supports_vision()
    assert str(seen[0].url) == "http://test:8000/v1/models"
    assert seen[0].extensions["timeout"]["read"] == 10.0
