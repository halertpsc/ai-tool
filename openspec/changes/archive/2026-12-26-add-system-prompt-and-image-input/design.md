## Context

`chat_cmd` builds an in-memory `history` of message dicts and passes it to `VllmClient` through one of three paths: plain streaming, plain non-streaming, or `run_agent_turn` when tools are enabled. `--system` already seeds `history` with a system message, using the flag's value as the prompt text. Settings resolve as CLI flags > environment > config file.

`VllmClient._raise_for_status` raises `SystemExit`, so any API error ends the chat.

`GET /v1/models` has no standard vision field. OpenRouter adds `architecture.input_modalities`; plain vLLM reports nothing about modalities.

## Goals / Non-Goals

**Goals:**
- Keep a system prompt in a file, set it once and have every chat use it
- Attach local or remote images at any point in a chat, with or without `--tools`
- Avoid sending images to models known not to support them, while letting the user override a wrong answer

**Non-Goals:**
- Changing the system prompt during a chat, or passing it as inline text
- Fixing how `config_write` saves values containing newlines. This is an existing bug, but the config stores only a path, so this change does not trigger it
- An `--image` startup flag, or images in `complete` (it uses the text-only `/v1/completions` endpoint)
- A command-line flag for `vision`; the environment variable covers one-off overrides
- Letting tools return images to the model
- Resizing or converting images, clipboard paste, or displaying images in the terminal

## Decisions

### 1. System prompt: a path to a file
`system-prompt` joins the existing key tables, with `VLLM_SYSTEM_PROMPT` in `ENV_MAP`. `chat` uses `--system` when it is not `None`, otherwise the setting. Both hold a path, and an empty value means no system prompt.

A helper in `vllm_cli/config.py` expands `~` and reads the file once, at chat startup and before the first prompt. It decodes as UTF-8 and drops a leading byte order mark, which Windows editors may add. The content is otherwise sent unchanged, except that a file with only whitespace means no system message. A missing, unreadable or non-UTF-8 file ends the command with exit code 1.

The value is never treated as prompt text when the file is missing: a mistyped path would silently become the prompt.

The `.md` extension is the documented convention but is not enforced, since the content is sent as plain text either way.

*Alternatives*: a separate `--system-file` flag beside inline `--system`, or an `@path` prefix. Both rejected in favour of one consistent meaning for the flag and the setting.

### 2. Store an absolute path
`config set system-prompt` checks that the file exists, then saves its absolute path. A relative path would otherwise depend on the directory each chat is started from. Checking at this point also catches prompt text entered by mistake. An empty value is saved as is and clears the default.

Relative paths in `--system` and `VLLM_SYSTEM_PROMPT` resolve against the current directory.

### 3. Image handling lives in `vllm_cli/images.py`
The module parses the `/image` argument, loads the image and builds message content. This keeps `chat.py` to session flow and makes the logic testable without the REPL.

- The whole remainder of the line is the source, so unquoted paths with spaces work. One pair of matching surrounding quotes is removed, since terminals add them on drag-and-drop. `~` is expanded.
- **Local files** are read when attached, so errors appear immediately, then encoded as a base64 `data:` URL. The type comes from the file's leading bytes, not its extension. PNG, JPEG, WebP and GIF are accepted, up to 20 MB.
- **`http(s)://` URLs** are passed to the server unchanged. The CLI does not download them, so the server must be able to reach them.
- Relative paths resolve against the current directory. `--tools-root` and tool approval do not apply, because the user names the file, not the model.

### 4. Message format
A message with images has `content` set to a list: one `text` part, then one `image_url` part per image. Messages without images keep plain string content, so existing requests do not change. All three request paths pass message dicts through untouched and need no format changes.

### 5. Vision support: override, then detection, then try
The `vision` setting is resolved at chat startup and an invalid value is reported there:

| `vision` | Behaviour |
|---|---|
| `true` | Images allowed, no detection request |
| `false` | Images refused, no detection request |
| `auto` or unset | Use detection |

Detection is a new `VllmClient.supports_vision()` returning `True`, `False` or `None`. It requests `/v1/models`, finds the entry whose `id` equals the configured model, and checks `architecture.input_modalities` for `image`. A missing entry or field, an unexpected response, an HTTP error or a timeout all give `None`. `None` allows the image and leaves the decision to the server.

It runs on the first `/image` that supplies a source, with a 10 second timeout, and the result is kept for the session. Chats without images make no extra request.

The setting is stored as a string because it has three states. A hand-written TOML boolean is also accepted.

*Alternatives*: guessing from the model name was rejected as unreliable, especially with vLLM's custom served names. Refusing when support is unknown was rejected because it would block every vision model on plain vLLM until configured.

### 6. Recover from a rejected image
`_raise_for_status` will raise `ApiError`, a subclass of `SystemExit` with a `status_code`. Every existing caller keeps its current message and exit code.

`chat` records the history length before each turn. If a turn that adds new images raises `ApiError`, it prints the error, truncates history to that length and prompts again. Truncating matters because a rejected image left in history would make every later request fail too. It also removes any tool messages added during the turn.

`ApiError` on turns without new images, connection failures and interrupted streams still end the session as they do now.

*Alternative*: keep the chat alive after every API error. Reasonable, but it changes behaviour unrelated to this request.

## Risks / Trade-offs

- [Existing `--system "text"` usage breaks] → The error names the path it tried and says that a file path is expected; the README documents the change
- [The configured prompt file may later be moved or deleted] → Chat stops at startup with an error naming the path, instead of silently running without the prompt
- [Images stay in history and are resent on every turn, increasing request size and token use] → Documented in the README; starting a new chat clears them
- [Some servers limit images per request, so a second image can fail after the first succeeded] → The failed message is dropped and the chat continues
- [An error on an image turn may have another cause, such as a bad API key] → The server's own message is shown, and no claim is made that vision is the cause
- [Tools may already have run in a turn that is then dropped, so the model forgets their effects] → The notice says the message was dropped; completed tool actions are not undone
- [`vision` is global but support varies by model] → `auto` is the default, and `VLLM_VISION` can override it for one run
- [Server metadata may be wrong] → The refusal message names the `vision` setting
