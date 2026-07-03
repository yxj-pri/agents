from __future__ import annotations

import json
import uuid
from dataclasses import asdict
from typing import Any

from .models import DispatchTask, NormalizedMessage, ReplyEnvelope


MAX_MARKDOWN_CHARS = 3800


def new_req_id() -> str:
    """Create a request id for correlating reply commands and logs."""
    return str(uuid.uuid4())


def compact_json(value: Any) -> str:
    """Serialize parameters in a DS-friendly form for WeCom markdown."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def truncate_text(value: str, max_chars: int = MAX_MARKDOWN_CHARS) -> str:
    """Keep one reply command inside a conservative display size."""
    if len(value) <= max_chars:
        return value
    return value[: max_chars - 80] + "\n\n...[truncated for reply payload size]..."


def markdown_command(message: NormalizedMessage, content: str) -> dict[str, Any]:
    """Build a long-connection reply command without sending it."""
    return {
        "cmd": "aibot_respond_msg",
        "headers": {"req_id": new_req_id()},
        "body": {
            "msgid": message.msg_id,
            "msgtype": "markdown",
            "markdown": {"content": truncate_text(content)},
            "finish": True,
        },
    }


def welcome_command(message: NormalizedMessage) -> dict[str, Any]:
    """Build a welcome command for the enter-chat event."""
    return {
        "cmd": "aibot_respond_welcome_msg",
        "headers": {"req_id": new_req_id()},
        "body": {
            "msgid": message.msg_id,
            "msgtype": "markdown",
            "markdown": {"content": "你好，我已准备好接收你的问题。"},
        },
    }


def render_raw_echo(task: DispatchTask) -> str:
    """Return raw parameters so WeCom-side DS can interpret them later."""
    return "已收到消息，以下是原始参数：\n\n```json\n" + compact_json(task.params) + "\n```"


def render_placeholder(task: DispatchTask) -> str:
    """Return a structured placeholder for routes implemented later."""
    payload = {
        "route": task.route,
        "reason": task.reason,
        "next_step": "This route is intentionally reserved for later business processing.",
        "params": task.params,
    }
    return "该消息已进入后续处理框架：\n\n```json\n" + compact_json(payload) + "\n```"


def build_reply(message: NormalizedMessage, task: DispatchTask, markdown_override: str | None = None) -> ReplyEnvelope:
    """Convert a dispatch task into the command expected by the future sender."""
    task_dict = asdict(task)

    if task.route == "connection_notice":
        return ReplyEnvelope(False, None, task.route, task_dict)

    if task.route == "welcome":
        return ReplyEnvelope(True, welcome_command(message), task.route, task_dict)

    if task.route == "raw_echo":
        return ReplyEnvelope(True, markdown_command(message, render_raw_echo(task)), task.route, task_dict)

    if markdown_override is not None:
        return ReplyEnvelope(True, markdown_command(message, markdown_override), task.route, task_dict)

    if task.route in {"table_qa", "media_ingest", "template_card", "feedback"}:
        return ReplyEnvelope(True, markdown_command(message, render_placeholder(task)), task.route, task_dict)

    return ReplyEnvelope(True, markdown_command(message, render_placeholder(task)), task.route, task_dict)
