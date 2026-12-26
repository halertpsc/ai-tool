import os
import sys
from typing import Dict, Generator, List, Optional

import click

from vllm_cli.agent import run_agent_turn
from vllm_cli.client import ApiError, VllmClient
from vllm_cli.config import (
    coerce_bool,
    load_system_prompt,
    normalize_vision,
    require_url,
    resolve_settings,
)
from vllm_cli.images import Image, ImageError, build_user_content, load_image, parse_source
from vllm_cli.sse import StreamInterrupted

IMAGE_USAGE = (
    "Usage: /image <path-or-url> attaches an image to your next message; "
    "/image --clear discards pending images."
)


@click.command()
@click.option(
    "--system",
    default=None,
    metavar="PATH",
    help="Path to a file containing the system prompt (overrides the system-prompt "
    'setting; "" disables it)',
)
@click.option("--max-tokens", type=int, default=None, help="Max tokens per response")
@click.option(
    "--temperature",
    type=click.FloatRange(0.0, 2.0),
    default=None,
    help="Sampling temperature (0.0–2.0)",
)
@click.option(
    "--top-p",
    type=click.FloatRange(0.0, 1.0),
    default=None,
    help="Top-p nucleus sampling (0.0–1.0)",
)
@click.option(
    "--tools",
    "use_tools",
    is_flag=True,
    default=None,
    help="Enable agentic mode: model may call built-in tools (each execution requires approval)",
)
@click.option(
    "--tools-root",
    default=None,
    help="Working directory that file/command tools are scoped to (default: current directory)",
)
@click.pass_context
def chat_cmd(
    ctx: click.Context,
    system: Optional[str],
    max_tokens: Optional[int],
    temperature: Optional[float],
    top_p: Optional[float],
    use_tools: Optional[bool],
    tools_root: Optional[str],
) -> None:
    """Start an interactive multi-turn chat session."""
    settings = resolve_settings(ctx.obj)
    url = require_url(settings)
    model = settings.get("model") or "default"
    api_key = settings.get("api-key")
    referer = settings.get("referer")
    title = settings.get("title")
    use_stream = sys.stdout.isatty()

    tools_enabled = use_tools if use_tools is not None else coerce_bool(settings.get("tools"))
    resolved_tools_root = tools_root or settings.get("tools-root") or os.getcwd()

    try:
        vision = normalize_vision(settings.get("vision"))
    except ValueError as exc:
        raise SystemExit(f"Error: {exc}")
    system_prompt = load_system_prompt(
        system if system is not None else settings.get("system-prompt")
    )

    params: Dict = {}
    if max_tokens is not None:
        params["max_tokens"] = max_tokens
    elif "max-tokens" in settings:
        params["max_tokens"] = int(settings["max-tokens"])
    if temperature is not None:
        params["temperature"] = temperature
    elif "temperature" in settings:
        params["temperature"] = float(settings["temperature"])
    if top_p is not None:
        params["top_p"] = top_p

    history: List[dict] = []
    if system_prompt:
        history.append({"role": "system", "content": system_prompt})

    client = VllmClient(url, model, api_key, referer, title)
    attachments = _ImageAttachments(client, vision)
    click.echo(
        f"vllm-cli chat | model: {model} | '/image <path-or-url>' to attach an image | "
        "type 'exit' or 'quit' to end\n"
    )

    try:
        while True:
            try:
                user_input = click.prompt("You", prompt_suffix=": ")
            except (EOFError, KeyboardInterrupt):
                click.echo("\nGoodbye.")
                break

            stripped = user_input.strip()
            if stripped.lower() in ("exit", "quit"):
                click.echo("Goodbye.")
                break

            if stripped == "/image" or stripped.startswith("/image "):
                attachments.handle_command(stripped[len("/image"):].strip())
                continue

            images = attachments.take()
            turn_start = len(history)
            history.append({"role": "user", "content": build_user_content(stripped, images)})

            try:
                if tools_enabled:
                    reply = run_agent_turn(client, history, resolved_tools_root, use_stream, params)
                elif use_stream:
                    click.echo("Assistant: ", nl=False)
                    reply = _stream_reply(client, list(history), params)
                else:
                    click.echo("Assistant: ", nl=False)
                    result = client.chat(list(history), **params)
                    reply = result["choices"][0]["message"]["content"]
                    click.echo(reply)
            except ApiError as exc:
                if not images:
                    raise
                # A rejected image left in history would make every later request fail.
                del history[turn_start:]
                if not tools_enabled:
                    click.echo()  # end the "Assistant: " line
                click.echo(str(exc), err=True)
                click.echo("Your message and its images were dropped from the conversation.", err=True)
                continue
            except StreamInterrupted as exc:
                click.echo(f"\nStream interrupted: {exc}", err=True)
                sys.exit(1)

            if reply:
                history.append({"role": "assistant", "content": reply})

    except KeyboardInterrupt:
        click.echo("\nGoodbye.")
    finally:
        client.close()


class _ImageAttachments:
    """Images waiting for the next message, and whether the model may receive them."""

    def __init__(self, client: VllmClient, vision: str) -> None:
        self._client = client
        self._vision = vision
        self._detected = False
        self._detected_support: Optional[bool] = None
        self._pending: List[Image] = []

    def take(self) -> List[Image]:
        """Return the pending images and clear them."""
        images, self._pending = self._pending, []
        return images

    def handle_command(self, argument: str) -> None:
        """Run `/image` with the text that followed it."""
        if not argument:
            self._show()
        elif argument == "--clear":
            self._pending = []
            click.echo("Pending images cleared.")
        else:
            self._attach(argument)

    def _show(self) -> None:
        if self._pending:
            click.echo("Pending images:")
            for image in self._pending:
                click.echo(f"  {image.source}")
        else:
            click.echo("No pending images.")
        click.echo(IMAGE_USAGE)

    def _attach(self, argument: str) -> None:
        refusal = self._refusal()
        if refusal:
            click.echo(refusal, err=True)
            return
        try:
            image = load_image(parse_source(argument))
        except ImageError as exc:
            click.echo(f"Error: {exc}", err=True)
            return
        self._pending.append(image)
        click.echo(f"Attached {image.source} to your next message ({len(self._pending)} pending).")

    def _refusal(self) -> Optional[str]:
        """Why images may not be sent, or None if they may."""
        if self._vision == "true":
            return None
        if self._vision == "false":
            return "Image not attached: images are disabled by the 'vision' setting (false)."
        if not self._detected:
            self._detected_support = self._client.supports_vision()
            self._detected = True
        # None means unknown: let the server decide when the message is sent.
        if self._detected_support is False:
            return (
                f"Image not attached: model '{self._client.model}' does not report vision "
                "support. To send images anyway, run `vllm-cli config set vision true` "
                "or set VLLM_VISION=true."
            )
        return None


def _stream_reply(client: VllmClient, history: List[dict], params: dict) -> str:
    """Stream chat response to stdout, return the full collected text."""
    collected: List[str] = []
    try:
        for token in client.chat_stream(history, **params):
            sys.stdout.write(token)
            sys.stdout.flush()
            collected.append(token)
        sys.stdout.write("\n")
        sys.stdout.flush()
    except StreamInterrupted:
        sys.stdout.write("\n")
        sys.stdout.flush()
        raise
    return "".join(collected)
