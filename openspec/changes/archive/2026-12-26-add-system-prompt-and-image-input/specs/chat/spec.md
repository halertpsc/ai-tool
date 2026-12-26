## MODIFIED Requirements

### Requirement: Chat session system prompt
The `chat` subcommand SHALL accept an optional `--system <path>` flag naming a file whose contents are the system prompt prepended to all requests in the session. When the flag is not given, the file named by the `system-prompt` setting SHALL be used if configured. The file SHALL be read as UTF-8 text once, when the session starts. The flag and the setting SHALL NOT be interpreted as prompt text. An empty path, or a file that is empty or contains only whitespace, SHALL mean that no system message is sent.

#### Scenario: System prompt included in request
- **WHEN** `prompt.md` contains `You are a helpful coding assistant` and user runs `vllm-cli chat --system prompt.md`
- **THEN** every request includes a system message with that content as the first message

#### Scenario: Multi-line prompt file
- **WHEN** the prompt file contains several lines of Markdown
- **THEN** the system message contains the full text with its line breaks

#### Scenario: Configured system prompt used by default
- **WHEN** `system-prompt` names a file containing `Be concise` and user runs `vllm-cli chat` without `--system`
- **THEN** every request includes a system message with content `Be concise` as the first message

#### Scenario: Flag overrides configured system prompt
- **WHEN** `system-prompt` is configured and user runs `vllm-cli chat --system french.md`
- **THEN** requests contain only the contents of `french.md` as the system message

#### Scenario: Configured system prompt disabled for one session
- **WHEN** `system-prompt` is configured and user runs `vllm-cli chat --system ""`
- **THEN** requests contain no system message

#### Scenario: Empty prompt file
- **WHEN** the prompt file is empty or contains only whitespace
- **THEN** requests contain no system message

#### Scenario: Prompt file cannot be used
- **WHEN** the path given by `--system` or `system-prompt` does not exist, is a directory, cannot be read or is not valid UTF-8
- **THEN** the tool prints an error naming the path and stating that a file path is expected, and exits with code 1 before prompting

#### Scenario: No system prompt configured
- **WHEN** neither `--system` nor `system-prompt` is set
- **THEN** requests contain no system message
