# chat Specification

## Purpose
Provides an interactive multi-turn chat REPL for the CLI, sending conversation history to the vLLM `/v1/chat/completions` endpoint. TBD: expand with additional context as the capability evolves.

## Requirements

### Requirement: Interactive multi-turn chat session
The `chat` subcommand SHALL start an interactive REPL loop that sends user messages to `/v1/chat/completions` and maintains conversation history for the duration of the session.

#### Scenario: Chat session starts
- **WHEN** user runs `vllm-cli chat`
- **THEN** the tool prints a welcome line and a `You: ` prompt, then waits for user input

#### Scenario: Assistant response displayed
- **WHEN** user types a message and presses Enter
- **THEN** the tool sends the full conversation history to `/v1/chat/completions` and prints the assistant's reply under `Assistant: `

#### Scenario: Conversation history maintained
- **WHEN** user sends multiple messages in one session
- **THEN** each subsequent request includes all prior user and assistant messages as context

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

### Requirement: Chat session exit
The user SHALL be able to exit the chat session cleanly by typing `exit`, `quit`, or pressing Ctrl+C/Ctrl+D.

#### Scenario: Exit command ends session
- **WHEN** user types `exit` or `quit` at the prompt
- **THEN** the tool prints "Goodbye." and exits with code 0

#### Scenario: Ctrl+C ends session gracefully
- **WHEN** user presses Ctrl+C during a prompt or response
- **THEN** the tool exits with code 0 without printing a traceback

### Requirement: Chat session generation parameters
The `chat` subcommand SHALL support the same generation parameter flags as `complete`: `--max-tokens`, `--temperature`, `--top-p`.

#### Scenario: Temperature applied to chat requests
- **WHEN** user runs `vllm-cli chat --temperature 0.2`
- **THEN** every request in the session uses `temperature: 0.2`

### Requirement: Opt-in agentic mode flag
The `chat` subcommand SHALL accept a `--tools` flag (and corresponding `tools` config/env setting) that enables agentic mode for the session. Agentic mode SHALL be off by default.

#### Scenario: Tools disabled by default
- **WHEN** user runs `vllm-cli chat` without `--tools` and without `tools` configured
- **THEN** the session behaves exactly as before this change, with no tool schemas sent and no approval prompts possible

#### Scenario: Tools enabled via flag
- **WHEN** user runs `vllm-cli chat --tools`
- **THEN** the session sends built-in tool schemas with each request and is able to process tool calls from the model

### Requirement: Tools working directory flag
The `chat` subcommand SHALL accept a `--tools-root <dir>` flag that scopes filesystem and command tools to `<dir>` for the session, defaulting to the current working directory when not provided.

#### Scenario: Default tools root is launch directory
- **WHEN** user runs `vllm-cli chat --tools` without `--tools-root`
- **THEN** filesystem and command tools are scoped to the directory `vllm-cli` was launched from

### Requirement: Tool-call turn handling
When agentic mode is enabled and the model's response includes one or more tool calls, the `chat` subcommand SHALL, for each tool call in order: run the approval gate, execute the tool if approved, append the resulting `tool` role message(s) to the conversation history, and resend the updated history to the model. This SHALL repeat until a response contains no further tool calls, at which point the assistant's content is displayed as the reply.

#### Scenario: Single tool call resolved before reply
- **WHEN** the model responds with one tool call and, after approval and execution, is sent the tool result
- **THEN** the tool's subsequent reply (assistant content) is displayed to the user as the final "Assistant:" output for that turn

#### Scenario: Multiple sequential tool calls in one turn
- **WHEN** the model's response contains several tool calls
- **THEN** the system processes them one at a time (approval then execution) in the order returned, appending each tool result before resending

#### Scenario: Multi-round tool use
- **WHEN** the model's reply after receiving tool results itself contains further tool calls
- **THEN** the system continues the approve/execute/resend cycle until a reply contains no tool calls

### Requirement: Streaming tool-call accumulation
When agentic mode is enabled and streaming is active, the `chat` subcommand SHALL accumulate tool-call fragments delivered across multiple stream chunks into complete tool calls before beginning the approval flow, rather than approving or executing partial calls.

#### Scenario: Streamed tool call assembled before approval
- **WHEN** the model streams a tool call's name and arguments across multiple SSE chunks
- **THEN** the system waits until the stream signals the tool call is complete before presenting the approval prompt
