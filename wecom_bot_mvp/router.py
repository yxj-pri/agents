from __future__ import annotations

from typing import Any

from .models import DispatchTask, NormalizedMessage


TABLE_KEYWORDS = (
    "基金",
    "项目",
    "投资",
    "退出",
    "估值",
    "上市",
    "无锡",
    "合计",
    "统计",
    "数量",
    "认缴",
    "实缴",
)


def base_params(message: NormalizedMessage) -> dict[str, Any]:
    """Build rich routing parameters for downstream handlers."""
    return {
        "callback_cmd": message.callback_cmd,
        "msg_id": message.msg_id,
        "bot_id": message.bot_id,
        "chat_id": message.chat_id,
        "chat_type": message.chat_type,
        "msg_type": message.msg_type,
        "event_type": message.event_type,
        "sender": {
            "user_id": message.sender.user_id,
            "name": message.sender.name,
            "alias": message.sender.alias,
            "raw": message.sender.raw,
        },
        "text": message.text,
        "media": message.media,
        "quote": message.quote,
        "response_url": message.response_url,
        "raw_body": message.raw_body,
    }


def is_table_question(text: str | None) -> bool:
    """Detect table-agent candidates with conservative keyword routing."""
    if not text:
        return False
    return any(keyword in text for keyword in TABLE_KEYWORDS)


def dispatch_message(message: NormalizedMessage) -> DispatchTask:
    """Select the next internal task before any WeCom reply is sent."""
    params = base_params(message)

    if message.callback_cmd == "aibot_event_callback":
        if message.event_type == "enter_chat":
            return DispatchTask("welcome", "user entered a single chat", params)
        if message.event_type == "template_card_event":
            return DispatchTask("template_card", "template card event", params)
        if message.event_type == "feedback_event":
            return DispatchTask("feedback", "user feedback event", params)
        if message.event_type == "disconnected_event":
            return DispatchTask("connection_notice", "old connection was disconnected", params)
        return DispatchTask("unsupported", "unknown event callback", params)

    if message.media:
        return DispatchTask("media_ingest", "message contains media metadata", params)

    if is_table_question(message.text):
        return DispatchTask("table_qa", "message looks like a fund/project table question", params)

    if message.callback_cmd == "aibot_msg_callback":
        return DispatchTask("raw_echo", "default text path returns raw parameters for DS", params)

    return DispatchTask("unsupported", "unknown message command", params)

