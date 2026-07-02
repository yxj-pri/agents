from __future__ import annotations

from typing import Any

from .models import IncomingCallback, NormalizedMessage, Sender


MEDIA_KEYS = ("image", "file", "voice", "video")


def require_mapping(value: Any, label: str) -> dict[str, Any]:
    """Validate a JSON object while keeping caller errors explicit."""
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object")
    return value


def parse_callback(payload: dict[str, Any]) -> IncomingCallback:
    """Parse the outer long-connection command envelope."""
    raw = require_mapping(payload, "payload")
    cmd = str(raw.get("cmd") or "")
    headers = require_mapping(raw.get("headers") or {}, "headers")
    body = require_mapping(raw.get("body") or {}, "body")
    if not cmd:
        raise ValueError("payload.cmd is required")
    return IncomingCallback(cmd=cmd, headers=headers, body=body, raw=raw)


def pick_first(mapping: dict[str, Any], *keys: str) -> Any:
    """Return the first present value across expected WeCom key variants."""
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def normalize_sender(body: dict[str, Any]) -> Sender:
    """Extract sender fields without assuming a single official variant."""
    raw_sender = body.get("from") or body.get("sender") or body.get("user") or {}
    if not isinstance(raw_sender, dict):
        raw_sender = {"value": raw_sender}
    return Sender(
        user_id=pick_first(raw_sender, "userid", "user_id", "id"),
        name=pick_first(raw_sender, "name", "nickname", "display_name"),
        alias=pick_first(raw_sender, "alias", "english_name"),
        raw=raw_sender,
    )


def normalize_text(body: dict[str, Any]) -> str | None:
    """Extract text content from likely text message structures."""
    text = body.get("text")
    if isinstance(text, dict):
        content = pick_first(text, "content", "text", "value")
        return str(content) if content not in (None, "") else None
    if isinstance(text, str):
        return text
    content = pick_first(body, "content", "question", "query")
    return str(content) if content not in (None, "") else None


def normalize_media(body: dict[str, Any]) -> dict[str, Any]:
    """Collect media structures that may need later download/decryption."""
    media: dict[str, Any] = {}
    for key in MEDIA_KEYS:
        value = body.get(key)
        if isinstance(value, dict):
            media[key] = value
    return media


def normalize_message(callback: IncomingCallback) -> NormalizedMessage:
    """Normalize message and event callbacks into one routing object."""
    body = callback.body
    msg_type = pick_first(body, "msgtype", "msg_type", "type")
    event_type = pick_first(body, "eventtype", "event_type")
    quote = body.get("quote") if isinstance(body.get("quote"), dict) else None
    return NormalizedMessage(
        callback_cmd=callback.cmd,
        msg_id=pick_first(body, "msgid", "msg_id", "message_id"),
        bot_id=pick_first(body, "aibotid", "aibot_id", "bot_id"),
        chat_id=pick_first(body, "chatid", "chat_id", "conversation_id"),
        chat_type=pick_first(body, "chattype", "chat_type"),
        msg_type=str(msg_type) if msg_type not in (None, "") else None,
        event_type=str(event_type) if event_type not in (None, "") else None,
        sender=normalize_sender(body),
        text=normalize_text(body),
        media=normalize_media(body),
        quote=quote,
        response_url=pick_first(body, "response_url", "responseUrl"),
        raw_body=body,
        raw_callback=callback.raw,
    )

