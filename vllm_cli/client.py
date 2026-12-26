from typing import Any, Dict, Generator, List, Optional

import httpx

from vllm_cli.sse import StreamInterrupted, parse_sse_events, parse_sse_stream


VISION_DETECTION_TIMEOUT = 10.0


class ApiError(SystemExit):
    """HTTP error response from the server. Exits the CLI unless a caller handles it."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


class VllmClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: Optional[str] = None,
        referer: Optional[str] = None,
        title: Optional[str] = None,
        timeout: float = 120.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        if referer:
            headers["HTTP-Referer"] = referer
        if title:
            headers["X-Title"] = title
        self._client = httpx.Client(headers=headers, timeout=timeout)

    # ------------------------------------------------------------------
    # Payload builders
    # ------------------------------------------------------------------

    def _completion_payload(self, prompt: str, **params: Any) -> dict:
        payload: dict = {"model": self.model, "prompt": prompt}
        for key in ("max_tokens", "temperature", "top_p", "stop"):
            if key in params and params[key] is not None:
                payload[key] = params[key]
        return payload

    def _chat_payload(self, messages: List[dict], **params: Any) -> dict:
        payload: dict = {"model": self.model, "messages": messages}
        for key in ("max_tokens", "temperature", "top_p"):
            if key in params and params[key] is not None:
                payload[key] = params[key]
        tools = params.get("tools")
        if tools:
            payload["tools"] = tools
        tool_choice = params.get("tool_choice")
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
        return payload

    # ------------------------------------------------------------------
    # Error handling
    # ------------------------------------------------------------------

    def _raise_for_status(self, resp: httpx.Response) -> None:
        try:
            body = resp.json()
            detail = body.get("error", {}).get("message") or resp.text
        except Exception:
            detail = resp.text
        raise ApiError(f"API error {resp.status_code}: {detail}", resp.status_code)

    # ------------------------------------------------------------------
    # Model metadata
    # ------------------------------------------------------------------

    def supports_vision(self) -> Optional[bool]:
        """Whether the server's model metadata lists image input for the configured
        model. None if that cannot be determined."""
        try:
            resp = self._client.get(
                f"{self.base_url}/v1/models", timeout=VISION_DETECTION_TIMEOUT
            )
            if not resp.is_success:
                return None
            body = resp.json()
        except (httpx.HTTPError, ValueError):
            return None

        models = body.get("data") if isinstance(body, dict) else None
        if not isinstance(models, list):
            return None
        for entry in models:
            if isinstance(entry, dict) and entry.get("id") == self.model:
                architecture = entry.get("architecture")
                if not isinstance(architecture, dict):
                    return None
                modalities = architecture.get("input_modalities")
                return "image" in modalities if isinstance(modalities, list) else None
        return None

    # ------------------------------------------------------------------
    # Non-streaming
    # ------------------------------------------------------------------

    def complete(self, prompt: str, **params: Any) -> dict:
        try:
            resp = self._client.post(
                f"{self.base_url}/v1/completions",
                json=self._completion_payload(prompt, **params),
            )
        except httpx.ConnectError:
            raise SystemExit(f"Connection error: could not reach {self.base_url}")
        except httpx.TimeoutException:
            raise SystemExit(f"Timeout: no response from {self.base_url}")
        if not resp.is_success:
            self._raise_for_status(resp)
        return resp.json()

    def chat(self, messages: List[dict], **params: Any) -> dict:
        try:
            resp = self._client.post(
                f"{self.base_url}/v1/chat/completions",
                json=self._chat_payload(messages, **params),
            )
        except httpx.ConnectError:
            raise SystemExit(f"Connection error: could not reach {self.base_url}")
        except httpx.TimeoutException:
            raise SystemExit(f"Timeout: no response from {self.base_url}")
        if not resp.is_success:
            self._raise_for_status(resp)
        return resp.json()

    # ------------------------------------------------------------------
    # Streaming
    # ------------------------------------------------------------------

    def complete_stream(self, prompt: str, **params: Any) -> Generator[str, None, None]:
        payload = self._completion_payload(prompt, **params)
        payload["stream"] = True
        try:
            with self._client.stream(
                "POST", f"{self.base_url}/v1/completions", json=payload
            ) as resp:
                if not resp.is_success:
                    resp.read()
                    self._raise_for_status(resp)
                try:
                    yield from parse_sse_stream(resp.iter_lines())
                except Exception as exc:
                    raise StreamInterrupted(str(exc)) from exc
        except httpx.ConnectError:
            raise SystemExit(f"Connection error: could not reach {self.base_url}")

    def chat_stream(self, messages: List[dict], **params: Any) -> Generator[str, None, None]:
        payload = self._chat_payload(messages, **params)
        payload["stream"] = True
        try:
            with self._client.stream(
                "POST", f"{self.base_url}/v1/chat/completions", json=payload
            ) as resp:
                if not resp.is_success:
                    resp.read()
                    self._raise_for_status(resp)
                try:
                    yield from parse_sse_stream(resp.iter_lines())
                except Exception as exc:
                    raise StreamInterrupted(str(exc)) from exc
        except httpx.ConnectError:
            raise SystemExit(f"Connection error: could not reach {self.base_url}")

    def chat_stream_events(self, messages: List[dict], **params: Any) -> Generator[dict, None, None]:
        """Like chat_stream, but yields structured events ({"type": "content", ...}
        or {"type": "tool_call_delta", ...} or {"type": "finish", ...}) so callers
        can accumulate tool calls in addition to content tokens."""
        payload = self._chat_payload(messages, **params)
        payload["stream"] = True
        try:
            with self._client.stream(
                "POST", f"{self.base_url}/v1/chat/completions", json=payload
            ) as resp:
                if not resp.is_success:
                    resp.read()
                    self._raise_for_status(resp)
                try:
                    yield from parse_sse_events(resp.iter_lines())
                except Exception as exc:
                    raise StreamInterrupted(str(exc)) from exc
        except httpx.ConnectError:
            raise SystemExit(f"Connection error: could not reach {self.base_url}")

    def close(self) -> None:
        self._client.close()
