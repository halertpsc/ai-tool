## Why

A chat system prompt can only be given as inline text through `chat --system`, so it has to be retyped for every session and is awkward for anything longer than a sentence. The chat is also text-only: there is no way to show an image to a model that supports vision.

## What Changes

- **BREAKING**: `chat --system` takes the path to a file containing the system prompt (typically a `.md` file) instead of the prompt text. Inline text such as `--system "Be concise"` now fails with a file error.
- Add a persistent `system-prompt` setting (config file and `VLLM_SYSTEM_PROMPT`), also a file path, that `chat` uses by default. `--system` overrides it for one session, and `--system ""` disables it for one session.
- Add a `/image <path-or-url>` command inside `chat` that attaches an image to the next message. `/image` shows what is pending and `/image --clear` discards it.
- Detect whether the model supports vision from the server's model metadata. Refuse images when the server reports no support; when it reports nothing, send the image.
- Add a `vision` setting (`auto`, `true` or `false`; config file and `VLLM_VISION`) that overrides detection.
- When the server rejects a message carrying a new image, show the error, drop that message and keep the chat running instead of exiting.

## Capabilities

### New Capabilities
- `image-input`: attaching images to chat messages, vision support detection and its override, and handling of rejected images

### Modified Capabilities
- `chat`: the session system prompt is read from a file, named by `--system` or by the `system-prompt` setting
- `config-management`: new `system-prompt` and `vision` keys and environment variables, with validation of their values

## Impact

- **Code**: `vllm_cli/commands/chat.py`, `vllm_cli/client.py`, `vllm_cli/config.py`, `vllm_cli/commands/config_cmd.py`, and a new `vllm_cli/images.py`
- **API**: messages with images use the OpenAI multi-part `content` format on `/v1/chat/completions`; detection reads `GET /v1/models`
- **Dependencies**: none added
- **Compatibility**: scripts that pass prompt text to `--system` must put it in a file and pass the path. Text-only messages are sent exactly as before. Chat input that is `/image`, or starts with `/image ` followed by text, is now a command and no longer goes to the model.
- **Docs**: README sections for both features
