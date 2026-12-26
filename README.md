# vllm-cli

Command-line interface for vLLM-hosted (or other OpenAI-compatible) models.

## Quick install

vllm-cli isn't published to PyPI yet, so install it with the bootstrap
script for your platform. It clones this repository, creates an isolated
virtual environment, installs vllm-cli and its dependencies into it, and
puts a `vllm-cli` command on your `PATH`. Prerequisites (`git`, Python
>= 3.9) are installed automatically via your platform's package manager
(apt/dnf/pacman/brew on Linux/macOS, winget/choco on Windows) if missing.

**Linux/macOS:**

```bash
curl -fsSL https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.sh | bash
# or
wget -qO- https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.sh | bash
```

Safer alternative (download, inspect, then run):

```bash
curl -fsSL -o install.sh https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.sh
bash install.sh
```

**Windows (PowerShell):**

```powershell
iwr https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.ps1 | iex
```

Safer alternative (download, inspect, then run):

```powershell
iwr -useb -o install.ps1 https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.ps1
powershell -ExecutionPolicy Bypass -File install.ps1
```

Open a new terminal after installing so the updated `PATH` takes effect,
then run `vllm-cli --help`.

**Install location:** `~/.vllm-cli` on Linux/macOS,
`%LOCALAPPDATA%\vllm-cli` on Windows (source in `src/`, virtual environment
in `venv/`).

**Updating:** re-run the same install command — an existing install is
detected and updated in place (`git pull` + reinstall) rather than
reinstalled from scratch.

**Uninstalling:** delete the install directory above, then remove its
launcher from your `PATH`: `~/.local/bin/vllm-cli` on Linux/macOS, or
`%LOCALAPPDATA%\vllm-cli\bin` on Windows (also remove that folder from your
user `PATH` environment variable).

## Commands

- `vllm-cli complete "<prompt>"` — single-shot completion
- `vllm-cli chat` — interactive multi-turn chat session
- `vllm-cli config set|get|show` — manage persistent configuration

Configuration (server URL, model, API key, etc.) is resolved with priority
CLI flags > environment variables > config file (`vllm-cli config set ...`).

## System prompt

Keep the system prompt in a text file (typically Markdown, UTF-8) and pass
its path:

```
vllm-cli chat --system prompt.md
```

To use it in every chat, save it as the default (env var:
`VLLM_SYSTEM_PROMPT`):

```
vllm-cli config set system-prompt prompt.md
```

`config set` stores the absolute path, so the default works from any
directory. The file is read once, when the chat starts. `--system` overrides
the default for one session, `--system ""` disables it for one session, and
`vllm-cli config set system-prompt ""` clears it.

**Breaking change:** `--system` used to take the prompt text itself. Inline
text such as `--system "Be concise"` now fails with a file error; put the
text in a file and pass its path.

## Images

Inside `vllm-cli chat`, attach images to your next message with `/image`:

```
You: /image photo.png
You: /image https://example.com/cat.jpg
You: What do these pictures have in common?
```

- `/image <path-or-url>` attaches an image; repeat it to attach several
- `/image` shows the pending images
- `/image --clear` discards them

Local files can be PNG, JPEG, WebP or GIF, up to 20 MB. Paths may contain
spaces, with or without quotes. URLs are passed to the server as they are, so
the server must be able to reach them.

Images stay in the conversation history and are sent again with every later
message, which increases request size and token use. Start a new chat to drop
them. If the server rejects a message with a new image, the error is shown,
that message is dropped, and the chat continues.

On the first `/image`, vllm-cli checks the server's model metadata for vision
support. It refuses images if the model reports no support, and sends them if
the server gives no information (plain vLLM does not). Override this with the
`vision` setting (env var: `VLLM_VISION`):

```
vllm-cli config set vision true    # always allow images
vllm-cli config set vision false   # never allow images
vllm-cli config set vision auto    # detect (default)
```

## Agentic tools

`vllm-cli chat` can optionally let the model call a small set of built-in
tools to read/write files, fetch web pages, and run CLI commands. This is
off by default.

```
vllm-cli chat --tools
vllm-cli chat --tools --tools-root ./my-project
```

Or persist it: `vllm-cli config set tools true` and
`vllm-cli config set tools-root /path/to/project` (env vars: `VLLM_TOOLS`,
`VLLM_TOOLS_ROOT`).

Built-in tools:

- `read_file` — read a file's contents
- `write_file` — create or overwrite a file
- `edit_file` — replace an exact, unique text snippet in a file
- `list_dir` — list a directory's entries
- `fetch_url` — HTTP GET an `http(s)://` URL
- `run_command` — run a CLI command as a subprocess

File and command tools are scoped to a working directory (`--tools-root`,
default: the directory you launched `vllm-cli` from) and refuse to touch
paths outside it.

**Every tool call requires your explicit approval.** Before any tool runs,
vllm-cli prints the tool name and its exact arguments (the resolved file
path, the literal command, the URL) and asks you to confirm. There is no
flag to bypass this — if you deny a call, the model is told the call was
denied and the conversation continues. In a non-interactive session (no
TTY), tool calls are automatically denied rather than silently approved.
