# image-input Specification

## Purpose
Lets the user attach local or remote images to chat messages, checks whether the model supports vision, and recovers when the server rejects an image.

## Requirements

### Requirement: Attach images in chat
The `chat` subcommand SHALL accept a `/image <source>` command at the `You: ` prompt, where `<source>` is a local file path or an `http://` or `https://` URL. The image SHALL be held as pending and included with the next message the user sends. The command itself SHALL NOT be sent to the model. The command SHALL work both with and without agentic mode.

#### Scenario: Local image attached to next message
- **WHEN** user enters `/image photo.png` and then `What is in this picture?`
- **THEN** the tool confirms the attachment, and sends one user message containing the text followed by the image as a base64 `data:` URL

#### Scenario: Remote image attached
- **WHEN** user enters `/image https://example.com/cat.jpg` and then a message
- **THEN** the message contains that URL unchanged and the tool does not download the image itself

#### Scenario: Several images attached
- **WHEN** user enters `/image` with a source twice and then sends a message
- **THEN** that message contains both images in the order they were attached

#### Scenario: Image not attached to later messages
- **WHEN** user sends a second message after one that carried an image
- **THEN** the second message carries no image, while the first message and its image remain in the conversation history

#### Scenario: Path with spaces or quotes
- **WHEN** user enters `/image C:\My Pictures\cat.png` or `/image "C:\My Pictures\cat.png"`
- **THEN** the tool attaches the file at `C:\My Pictures\cat.png`

#### Scenario: Text-only messages unchanged
- **WHEN** user sends a message with no pending images
- **THEN** the message content is sent as a plain string

#### Scenario: Similar input is not a command
- **WHEN** user enters text such as `/images are great`
- **THEN** the text is sent to the model as a normal message

### Requirement: Manage pending images
The user SHALL be able to view and discard pending images before sending them.

#### Scenario: Show pending images
- **WHEN** user enters `/image` with no source
- **THEN** the tool prints the pending images, or states that there are none, together with usage help

#### Scenario: Clear pending images
- **WHEN** user enters `/image --clear`
- **THEN** all pending images are discarded and the next message is sent without them

### Requirement: Local image validation
The tool SHALL validate a local image when it is attached. It SHALL accept PNG, JPEG, WebP and GIF files up to 20 MB, identifying the format from the file contents. An invalid source SHALL produce an error message and SHALL NOT end the session or change the pending images.

#### Scenario: File missing or unreadable
- **WHEN** user enters `/image` with a path that does not exist, is a directory or cannot be read
- **THEN** the tool prints an error naming the path and prompts again

#### Scenario: Unsupported format
- **WHEN** user attaches a file whose contents are not a supported image format, regardless of its extension
- **THEN** the tool prints an error listing the supported formats and prompts again

#### Scenario: File too large
- **WHEN** user attaches a file larger than 20 MB
- **THEN** the tool prints an error stating the limit and prompts again

### Requirement: Vision support detection
When the `vision` setting is `auto` or unset, the tool SHALL determine vision support from the configured model's entry in the server's `/v1/models` response. Detection SHALL run only when the user first attaches an image, and its result SHALL be reused for the rest of the session.

#### Scenario: Server reports vision support
- **WHEN** the model's `architecture.input_modalities` includes `image`
- **THEN** the image is attached

#### Scenario: Server reports no vision support
- **WHEN** the model's `architecture.input_modalities` is present and does not include `image`
- **THEN** the tool refuses the image, states that the model does not report vision support, and names the `vision` setting as the way to override this

#### Scenario: Support cannot be determined
- **WHEN** the models request fails or times out, the model is not listed, or its entry has no modality information
- **THEN** the image is attached and the server decides when the message is sent

#### Scenario: No detection without images
- **WHEN** user completes a chat session without attaching an image
- **THEN** no request is made to `/v1/models`

### Requirement: Vision detection override
The `vision` setting SHALL take precedence over detection. When it is `true` or `false`, the tool SHALL NOT make a detection request.

#### Scenario: Vision forced on
- **WHEN** `vision` is `true` and the server's metadata reports no image support
- **THEN** the image is attached

#### Scenario: Vision forced off
- **WHEN** `vision` is `false` and user attaches an image
- **THEN** the tool refuses it and states that the `vision` setting disables images

### Requirement: Recovery from rejected images
When the server returns an HTTP error for a turn whose message carries newly attached images, the tool SHALL print the server's error, remove that turn from the conversation history, state that the message was dropped, and prompt again.

#### Scenario: Server rejects an image
- **WHEN** the server responds with HTTP 400 to a message with a new image
- **THEN** the tool prints the error and the session continues

#### Scenario: Chat usable after rejection
- **WHEN** user sends a text message after an image was rejected
- **THEN** the request contains neither the rejected message nor its image

#### Scenario: Errors on other turns unchanged
- **WHEN** the server returns an HTTP error for a turn with no newly attached images
- **THEN** the tool prints the error and exits with code 1, as before this change
