from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .normalizer import normalize_message, parse_callback
from .replies import build_reply
from .router import dispatch_message
from .sender import CommandSender, send_result_payload
from .table_qa import run_table_qa, table_qa_payload


def process_callback(payload: dict[str, Any]) -> dict[str, Any]:
    """Run the pre-send pipeline from raw callback to reply command."""
    callback = parse_callback(payload)
    message = normalize_message(callback)
    task = dispatch_message(message)
    table_qa = None

    if task.route == "table_qa":
        table_qa = run_table_qa(message.text or "", task.params)
        reply = build_reply(message, task, markdown_override=table_qa.markdown)
    else:
        reply = build_reply(message, task)

    response = {
        "ok": True,
        "message": asdict(message),
        "dispatch": asdict(task),
        "reply": asdict(reply),
    }
    if table_qa:
        response["table_qa"] = table_qa_payload(table_qa)
    return response


def process_callback_with_sender(payload: dict[str, Any], sender: CommandSender | None = None) -> dict[str, Any]:
    """Run the callback pipeline and optionally send the prepared command."""
    response = process_callback(payload)
    reply = response.get("reply") or {}
    command = reply.get("command")
    send_result = None
    if sender and reply.get("should_send") and command:
        send_result = sender.send(command)
    response["send_result"] = send_result_payload(send_result)
    return response
