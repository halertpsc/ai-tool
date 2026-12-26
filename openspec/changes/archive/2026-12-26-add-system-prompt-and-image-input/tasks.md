## 1. Configuration

- [x] 1.1 Add `system-prompt` and `vision` to `VALID_KEYS`, `KEY_MAP`, `KEY_TYPES` and `ENV_MAP` (`VLLM_SYSTEM_PROMPT`, `VLLM_VISION`) in `vllm_cli/config.py`
- [x] 1.2 In `config set`, check that the `system-prompt` file exists and save its absolute path; exit with code 2 without writing if it does not exist; accept an empty value
- [x] 1.3 Add a helper in `config.py` that normalizes `vision` to `auto`, `true` or `false`, accepting TOML booleans and any case, and rejects other values
- [x] 1.4 Use the helper in `config set` so invalid `vision` values exit with code 2 without writing the file
- [x] 1.5 Test set/get for both keys, relative path saved as absolute, missing prompt file, clearing the prompt, environment-over-file precedence, and valid and invalid `vision` values

## 2. System prompt

- [x] 2.1 Add a helper in `config.py` that loads a prompt file: expand `~`, decode UTF-8 with an optional byte order mark, return nothing for an empty path or blank file, and exit with code 1 and a clear error if the file cannot be used
- [x] 2.2 In `chat_cmd`, load the file named by `--system` when given, otherwise by the `system-prompt` setting, before the first prompt; update the `--system` help text to say it takes a file path
- [x] 2.3 Update the existing `test_chat_system_prompt`, which passes prompt text, to use a file
- [x] 2.4 Test the configured default, flag override, `--system ""`, unset, multi-line, blank file, byte order mark, missing file, directory and invalid UTF-8 cases

## 3. Client

- [x] 3.1 Add `ApiError(SystemExit)` with `status_code` and raise it from `_raise_for_status`; test that the message and exit code are unchanged
- [x] 3.2 Add `VllmClient.supports_vision()` returning `True`, `False` or `None` from `/v1/models`, with a 10 second timeout
- [x] 3.3 Test detection for: image listed, image not listed, model missing, no modality field, malformed response, HTTP error, timeout

## 4. Image handling

- [x] 4.1 Create `vllm_cli/images.py` with source parsing (quotes, spaces, `~`), URL passthrough, and local loading with format detection, the 20 MB limit and base64 encoding
- [x] 4.2 Add a function that builds user message content: a plain string without images, otherwise a text part followed by `image_url` parts
- [x] 4.3 Test each format, wrong extension, unsupported content, missing file, directory, oversized file, quoted and spaced paths, and URLs

## 5. Chat integration

- [x] 5.1 Handle `/image <source>`, `/image` and `/image --clear` in the chat loop, keeping pending images until the next message
- [x] 5.2 Resolve `vision` at startup, and on attach apply the setting or the cached detection result, with refusal messages as specified
- [x] 5.3 Attach pending images to the next user message on all three request paths, then clear them
- [x] 5.4 On `ApiError` in a turn with new images, print the error and dropped-message notice, truncate history to its length before the turn, and continue
- [x] 5.5 Mention `/image` in the chat welcome line
- [x] 5.6 Test attach, multiple images, show, clear, `/images` passthrough, invalid source, and that later messages carry no new image
- [x] 5.7 Test vision `true`, `false` and `auto` with each detection result, that detection runs once, and that it never runs without images
- [x] 5.8 Test recovery after rejection with and without `--tools`, in streaming and non-streaming modes, and that errors on text-only turns still exit with code 1

## 6. Documentation and validation

- [x] 6.1 Document the system prompt file setting, the breaking change to `--system`, `/image`, the `vision` setting and the cost of images staying in history in `README.md`
- [x] 6.2 Run the full test suite
- [x] 6.3 Manually test an image with a vision model, a refusal with a text-only model, and a multi-line system prompt file configured with a relative path and used from another directory
