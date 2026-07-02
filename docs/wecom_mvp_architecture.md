# WeCom Bot MVP Architecture

This MVP covers only the part after a WeCom callback is received and before a reply command is sent through the future WebSocket layer.

## Current Scope

- Parse a long-connection callback JSON object.
- Normalize likely message, sender, chat, quote, event, and media parameters.
- Dispatch the message to a coarse internal route.
- Build a reply command payload without opening any WeCom connection.
- Keep table QA, knowledge QA, and media processing as explicit placeholders.

## Assumed Callback Parameters

- Outer command: `cmd`, `headers.req_id`, and `body`.
- Message body: `msgid`, `aibotid` or `bot_id`, `chatid`, `chattype`, `from`, `msgtype`.
- Text message: `text.content`.
- Media message: `image`, `file`, `voice`, or `video`, with optional `url`, `aeskey`, `filename`, and `size`.
- Event callback: `eventtype`, especially `enter_chat`, `template_card_event`, `feedback_event`, and `disconnected_event`.
- Quote: optional `quote` object.
- Compatibility: optional `response_url`, even though the long-connection path should reply through WebSocket commands.

## Routes

- `raw_echo`: default text path; returns raw normalized parameters for later DS handling.
- `table_qa`: reserved for fund/project table questions.
- `media_ingest`: reserved for file/image/video download and decryption.
- `welcome`: returns a welcome command for `enter_chat`.
- `template_card`: reserved for template-card button handling.
- `feedback`: reserved for user feedback.
- `connection_notice`: records disconnected events and does not reply.
- `unsupported`: returns a structured placeholder.

## Run

```powershell
python -m wecom_bot_mvp.cli --input samples/wecom_text_message.json --pretty
```

## Smoke Test

```powershell
python -m unittest discover -s tests -p "*smoke*.py"
```

