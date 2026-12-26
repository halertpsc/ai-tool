# config-management Specification

## Purpose
Manages persistent CLI configuration (server URL, model, API key, and generation defaults) via a TOML config file, `config` subcommands, and environment variable overrides. TBD: expand with additional context as the capability evolves.

## Requirements

### Requirement: Persistent configuration file
The tool SHALL store configuration in a TOML file at `~/.config/vllm-cli/config.toml` (Unix) or `%APPDATA%\vllm-cli\config.toml` (Windows). The file SHALL be created automatically on first write. If no config file exists, all settings MUST be provided via CLI flags or environment variables.

#### Scenario: Config file auto-created on first set
- **WHEN** user runs `vllm-cli config set url http://localhost:8000` and no config file exists
- **THEN** the tool creates the config directory and file, writes the value, and confirms with "Set url = http://localhost:8000"

#### Scenario: Missing required config surfaced clearly
- **WHEN** no URL is configured and user runs `vllm-cli complete "hello"` without `--url`
- **THEN** the tool prints "Error: server URL is not configured. Run `vllm-cli config set url <URL>` or use --url" and exits with code 1

### Requirement: config set subcommand
The `config set <key> <value>` command SHALL write a key-value pair to the config file. Supported keys: `url`, `model`, `api-key`, `max-tokens`, `temperature`, `referer`, `title`, `tools`, `tools-root`, `system-prompt`, `vision`.

#### Scenario: Setting URL persists
- **WHEN** user runs `vllm-cli config set url http://myserver:8000`
- **THEN** subsequent `vllm-cli complete` calls use `http://myserver:8000` without requiring `--url`

#### Scenario: Unknown key rejected
- **WHEN** user runs `vllm-cli config set unknown-key value`
- **THEN** the tool prints an error listing valid keys and exits with code 2

#### Scenario: Setting referer persists
- **WHEN** user runs `vllm-cli config set referer https://example.com`
- **THEN** subsequent API requests include the `HTTP-Referer: https://example.com` header

#### Scenario: Setting title persists
- **WHEN** user runs `vllm-cli config set title "My App"`
- **THEN** subsequent API requests include the `X-Title: My App` header

#### Scenario: Setting system prompt persists
- **WHEN** user runs `vllm-cli config set system-prompt prompt.md` and the file exists
- **THEN** subsequent `vllm-cli chat` sessions use the contents of that file as the system prompt without requiring `--system`

### Requirement: config get subcommand
The `config get <key>` command SHALL print the current value of a single config key to stdout.

#### Scenario: Get existing key
- **WHEN** user runs `vllm-cli config get url` after setting url
- **THEN** the tool prints the configured URL and exits with code 0

#### Scenario: Get unset key
- **WHEN** user runs `vllm-cli config get model` and model is not set
- **THEN** the tool prints "(not set)" and exits with code 0

### Requirement: config show subcommand
The `config show` command SHALL print all current configuration values in a readable table format, masking the `api-key` value.

#### Scenario: All values displayed
- **WHEN** user runs `vllm-cli config show`
- **THEN** the tool prints a table of all config keys and their values, with api-key shown as `****` if set

### Requirement: Environment variable overrides
The tool SHALL read configuration from environment variables (`VLLM_URL`, `VLLM_MODEL`, `VLLM_API_KEY`, `VLLM_REFERER`, `VLLM_TITLE`, `VLLM_TOOLS`, `VLLM_TOOLS_ROOT`, `VLLM_SYSTEM_PROMPT`, `VLLM_VISION`) with precedence: CLI flags > env vars > config file.

#### Scenario: Env var used as fallback
- **WHEN** `VLLM_URL=http://env-server:8000` is set and no `--url` flag is given
- **THEN** the tool uses `http://env-server:8000` as the server URL

#### Scenario: Referer and title env vars used as fallback
- **WHEN** `VLLM_REFERER=https://example.com` and `VLLM_TITLE=My App` are set and no `--referer`/`--title` flags are given
- **THEN** the tool sends `HTTP-Referer: https://example.com` and `X-Title: My App` headers on API requests

#### Scenario: System prompt env var overrides config file
- **WHEN** `VLLM_SYSTEM_PROMPT` names a file, `system-prompt` names a different file in the config file, and no `--system` flag is given
- **THEN** `vllm-cli chat` uses the contents of the file named by `VLLM_SYSTEM_PROMPT`

#### Scenario: Vision env var overrides config file
- **WHEN** `VLLM_VISION=false` is set and the config file has `vision` set to `true`
- **THEN** `vllm-cli chat` refuses images

### Requirement: Optional attribution headers
The tool SHALL support optional `referer` and `title` configuration values. When set (via config file, environment variable, or CLI flag), the tool SHALL send them as `HTTP-Referer` and `X-Title` request headers respectively on every API call. When unset, the tool SHALL NOT send these headers. Unlike `api-key`, these values are not treated as sensitive.

#### Scenario: Headers omitted when unset
- **WHEN** neither `referer` nor `title` is configured by any source
- **THEN** API requests are sent without `HTTP-Referer` or `X-Title` headers

#### Scenario: Referer and title shown unmasked in config show
- **WHEN** user runs `vllm-cli config show` with `referer` and `title` set
- **THEN** the tool prints their plain-text values (not masked, unlike `api-key`)

### Requirement: System prompt setting is a file path
The `system-prompt` setting SHALL hold the path to a file containing the system prompt. `config set system-prompt <path>` SHALL verify that the file exists and save its absolute path. An empty value SHALL clear the default system prompt.

#### Scenario: Relative path saved as absolute
- **WHEN** user runs `vllm-cli config set system-prompt prompt.md` in a directory containing `prompt.md`
- **THEN** the absolute path is saved, and chat sessions started from any directory use that file

#### Scenario: Missing file rejected
- **WHEN** user runs `vllm-cli config set system-prompt "Be concise"` and no such file exists
- **THEN** the tool prints an error stating that a path to an existing file is expected, exits with code 2 and leaves the config file unchanged

#### Scenario: Default cleared
- **WHEN** user runs `vllm-cli config set system-prompt ""`
- **THEN** later chat sessions send no system message unless another source provides one

### Requirement: Vision setting values
The `vision` setting SHALL accept `auto`, `true` or `false`, ignoring case, and SHALL behave as `auto` when unset.

#### Scenario: Valid value saved
- **WHEN** user runs `vllm-cli config set vision true`
- **THEN** the value is saved and later chat sessions use it

#### Scenario: Invalid value rejected by config set
- **WHEN** user runs `vllm-cli config set vision maybe`
- **THEN** the tool prints an error listing the accepted values, exits with code 2 and leaves the config file unchanged

#### Scenario: Invalid environment value reported
- **WHEN** `VLLM_VISION=maybe` is set and user runs `vllm-cli chat`
- **THEN** the tool prints an error listing the accepted values and exits with code 1 before prompting
