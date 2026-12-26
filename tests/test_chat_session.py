"""chat and config commands run with real settings and a real client over a fake server."""

import json

import click.testing
import httpx
import pytest
from click.testing import CliRunner

import vllm_cli.config as cfg_module
from vllm_cli.main import cli

PNG = b"\x89PNG\r\n\x1a\nrest"
URL_A = "https://example.com/a.png"
URL_B = "https://example.com/b.png"


class FakeServer:
    def __init__(self):
        self.requests = []  # chat payloads
        self.model_requests = 0
        self.modalities = None
        self.replies = []  # queued httpx.Response objects; default is a plain reply

    def handle(self, request):
        if request.url.path == "/v1/models":
            self.model_requests += 1
            entry = {"id": "test-model"}
            if self.modalities is not None:
                entry["architecture"] = {"input_modalities": self.modalities}
            return httpx.Response(200, json={"data": [entry]})
        payload = json.loads(request.content)
        self.requests.append(payload)
        if self.replies:
            return self.replies.pop(0)
        if payload.get("stream"):
            chunk = json.dumps({"choices": [{"delta": {"content": "ok"}}]})
            return httpx.Response(200, text=f"data: {chunk}\n\ndata: [DONE]\n\n")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    def messages(self, index=-1):
        return self.requests[index]["messages"]


@pytest.fixture(autouse=True)
def config_file(tmp_path, monkeypatch):
    path = tmp_path / "config" / "config.toml"
    monkeypatch.setattr(cfg_module, "get_config_path", lambda: path)
    for env_var in cfg_module.ENV_MAP.values():
        monkeypatch.delenv(env_var, raising=False)
    monkeypatch.chdir(tmp_path)
    return path


@pytest.fixture
def server(monkeypatch):
    fake = FakeServer()

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(fake.handle), **kwargs),
    )
    return fake


def run(*args, lines=()):
    text = "".join(f"{line}\n" for line in lines)
    return CliRunner().invoke(cli, list(args), input=text)


def chat(*args, lines=("Hi",)):
    return run("--url", "http://test", "--model", "test-model", "chat", *args,
               lines=[*lines, "quit"])


def image_urls(message):
    if isinstance(message["content"], str):
        return []
    return [p["image_url"]["url"] for p in message["content"] if p["type"] == "image_url"]


# ------------------------------------------------------------------
# config set
# ------------------------------------------------------------------

def test_config_system_prompt_saved_absolute(tmp_path):
    (tmp_path / "prompt.md").write_text("x", encoding="utf-8")
    assert run("config", "set", "system-prompt", "prompt.md").exit_code == 0
    assert cfg_module.config_read()["system-prompt"] == str(tmp_path / "prompt.md")
    assert "prompt.md" in run("config", "get", "system-prompt").output


@pytest.mark.parametrize("value", ["Be concise", ".", "long prompt " * 1000])
def test_config_system_prompt_missing_file(config_file, value):
    result = run("config", "set", "system-prompt", value)
    assert result.exit_code == 2
    assert "existing file" in result.output
    assert not config_file.exists()


def test_config_system_prompt_cleared(server, tmp_path):
    (tmp_path / "prompt.md").write_text("x", encoding="utf-8")
    run("config", "set", "system-prompt", "prompt.md")
    assert run("config", "set", "system-prompt", "").exit_code == 0
    assert chat().exit_code == 0
    assert [m["role"] for m in server.messages()] == ["user"]


@pytest.mark.parametrize("value, saved", [("auto", "auto"), ("TRUE", "true"), ("False", "false")])
def test_config_vision_valid(value, saved):
    assert run("config", "set", "vision", value).exit_code == 0
    assert cfg_module.config_read()["vision"] == saved
    assert saved in run("config", "get", "vision").output


@pytest.mark.parametrize("value", ["maybe", "1", ""])
def test_config_vision_invalid(config_file, value):
    result = run("config", "set", "vision", value)
    assert result.exit_code == 2
    assert "auto, true, false" in result.output
    assert not config_file.exists()


# ------------------------------------------------------------------
# System prompt
# ------------------------------------------------------------------

def test_no_system_prompt(server):
    chat()
    assert server.messages() == [{"role": "user", "content": "Hi"}]


def test_system_prompt_precedence(server, tmp_path, monkeypatch):
    for name in ("file", "env", "flag"):
        (tmp_path / f"{name}.md").write_text(f"from {name}", encoding="utf-8")
    run("config", "set", "system-prompt", "file.md")

    # The saved path must work from another directory.
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")
    chat()
    assert server.messages()[0] == {"role": "system", "content": "from file"}

    monkeypatch.setenv("VLLM_SYSTEM_PROMPT", "../env.md")
    chat()
    assert server.messages()[0] == {"role": "system", "content": "from env"}

    chat("--system", "../flag.md")
    assert [m["content"] for m in server.messages()] == ["from flag", "Hi"]

    chat("--system", "")
    assert [m["role"] for m in server.messages()] == ["user"]


@pytest.mark.parametrize("data, expected", [
    (b"# Title\r\n\r\n- caf\xc3\xa9\n", "# Title\r\n\r\n- caf\u00e9\n"),
    (b"\xef\xbb\xbfBe concise", "Be concise"),
    (b"", None),
    (b" \r\n\t", None),
    (b"\xef\xbb\xbf\n", None),
])
def test_system_prompt_contents(server, tmp_path, data, expected):
    (tmp_path / "prompt.md").write_bytes(data)
    assert chat("--system", "prompt.md").exit_code == 0
    system = [m["content"] for m in server.messages() if m["role"] == "system"]
    assert system == ([] if expected is None else [expected])


@pytest.mark.parametrize("path", ["missing.md", "folder", "latin1.md"])
@pytest.mark.parametrize("from_setting", [False, True])
def test_system_prompt_file_unusable(server, tmp_path, monkeypatch, path, from_setting):
    (tmp_path / "folder").mkdir()
    (tmp_path / "latin1.md").write_bytes(b"caf\xe9")
    if from_setting:
        monkeypatch.setenv("VLLM_SYSTEM_PROMPT", path)
        result = chat()
    else:
        result = chat("--system", path)
    assert result.exit_code == 1
    assert path in result.output and "path to a UTF-8 text file" in result.output
    assert "You:" not in result.output
    assert not server.requests


# ------------------------------------------------------------------
# Attaching images
# ------------------------------------------------------------------

def test_local_image_sent_once_and_kept_in_history(server, tmp_path):
    (tmp_path / "my cat.png").write_bytes(PNG)
    result = chat(lines=['/image "my cat.png"', "What is it?", "Thanks"])
    assert result.exit_code == 0
    assert "Attached my cat.png" in result.output
    first, second = server.messages(0), server.messages(1)
    assert len(first) == 1
    assert first[0]["content"][0] == {"type": "text", "text": "What is it?"}
    assert image_urls(first[0])[0].startswith("data:image/png;base64,")
    assert second[0] == first[0]
    assert second[-1] == {"role": "user", "content": "Thanks"}


@pytest.fixture(params=[False, True], ids=["sync", "stream"])
def stream(request, monkeypatch):
    if request.param:
        # CliRunner replaces sys.stdout with this class; chat streams only to a TTY.
        monkeypatch.setattr(click.testing._NamedTextIOWrapper, "isatty", lambda self: True,
                            raising=False)
    return request.param


@pytest.mark.parametrize("args", [[], ["--tools"]])
def test_images_on_every_request_path(server, stream, args):
    result = chat(*args, lines=[f"/image {URL_A}", f"/image {URL_B}", "Compare"])
    assert result.exit_code == 0
    assert bool(server.requests[0].get("stream")) is stream
    assert ("tools" in server.requests[0]) is bool(args)
    assert image_urls(server.messages()[0]) == [URL_A, URL_B]


def test_show_and_clear(server):
    result = chat(lines=["/image", f"/image {URL_A}", "/image", "/image --clear", "Hi"])
    assert "No pending images." in result.output
    assert f"Pending images:\n  {URL_A}" in result.output
    assert "Usage: /image" in result.output
    assert server.messages() == [{"role": "user", "content": "Hi"}]


def test_similar_input_is_a_message(server):
    chat(lines=["/images are great"])
    assert server.messages() == [{"role": "user", "content": "/images are great"}]


def test_invalid_source_keeps_pending(server):
    result = chat(lines=[f"/image {URL_A}", "/image missing.png", "Hi"])
    assert result.exit_code == 0
    assert "missing.png" in result.output
    assert image_urls(server.messages()[0]) == [URL_A]


# ------------------------------------------------------------------
# Vision support
# ------------------------------------------------------------------

@pytest.mark.parametrize("vision, modalities, allowed, detections", [
    (None, ["text", "image"], True, 1),
    (None, ["text"], False, 1),
    (None, None, True, 1),
    ("auto", ["text"], False, 1),
    ("true", ["text"], True, 0),
    ("false", ["text", "image"], False, 0),
])
def test_vision_setting_and_detection(server, vision, modalities, allowed, detections):
    if vision:
        run("config", "set", "vision", vision)
    server.modalities = modalities
    result = chat(lines=[f"/image {URL_A}", f"/image {URL_B}", "Hi"])
    assert result.exit_code == 0
    assert image_urls(server.messages()[0]) == ([URL_A, URL_B] if allowed else [])
    assert server.model_requests == detections
    if not allowed:
        assert "vision" in result.output and "Image not attached" in result.output


def test_vision_env_overrides_file_and_toml_boolean_accepted(server, config_file, monkeypatch):
    config_file.parent.mkdir()
    config_file.write_text("vision = true\n", encoding="utf-8")
    server.modalities = ["text"]
    chat(lines=[f"/image {URL_A}", "Hi"])
    assert image_urls(server.messages()[0]) == [URL_A]

    monkeypatch.setenv("VLLM_VISION", "false")
    chat(lines=[f"/image {URL_A}", "Hi"])
    assert image_urls(server.messages()[0]) == []


def test_invalid_vision_reported_at_startup(server, monkeypatch):
    monkeypatch.setenv("VLLM_VISION", "maybe")
    result = chat()
    assert result.exit_code == 1
    assert "auto, true, false" in result.output
    assert "You:" not in result.output


def test_no_detection_without_attaching(server):
    chat(lines=["Hi", "/image", "/image --clear"])
    assert server.model_requests == 0


# ------------------------------------------------------------------
# Rejected images
# ------------------------------------------------------------------

def rejection():
    return httpx.Response(400, json={"error": {"message": "no images here"}})


@pytest.mark.parametrize("args", [[], ["--tools"]])
def test_chat_continues_after_rejected_image(server, stream, args):
    server.replies = [rejection()]
    result = chat(*args, lines=[f"/image {URL_A}", "Look", "Hi"])
    assert result.exit_code == 0
    assert "API error 400: no images here" in result.output
    assert "dropped" in result.output
    assert server.messages() == [{"role": "user", "content": "Hi"}]


def test_rejection_after_tool_round_drops_whole_turn(server):
    tool_call = {"id": "1", "function": {"name": "nope", "arguments": "{}"}}
    server.replies = [
        httpx.Response(200, json={"choices": [{"message": {"tool_calls": [tool_call]}}]}),
        rejection(),
    ]
    result = chat("--tools", lines=[f"/image {URL_A}", "Look", "Hi"])
    assert result.exit_code == 0
    assert len(server.messages(1)) == 3
    assert server.messages() == [{"role": "user", "content": "Hi"}]


@pytest.mark.parametrize("args", [[], ["--tools"]])
def test_error_without_new_image_still_exits(server, stream, args):
    # The first turn carries an image and succeeds; the second is text-only and fails.
    original = server.handle

    def fail_second(request):
        if server.requests:
            server.replies = [rejection()]
        return original(request)

    server.handle = fail_second
    result = chat(*args, lines=[f"/image {URL_A}", "Look", "More", "Never sent"])
    assert result.exit_code == 1
    assert "API error 400: no images here" in result.output
    assert len(server.requests) == 2
