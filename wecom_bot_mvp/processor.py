from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .normalizer import normalize_message, parse_callback
from .replies import build_reply
from .router import dispatch_message


def process_callback(payload: dict[str, Any]) -> dict[str, Any]:
    """Run the pre-send pipeline from raw callback to reply command."""
    callback = parse_callback(payload)
    message = normalize_message(callback)
    task = dispatch_message(message)
    reply = build_reply(message, task)
    return {
        "ok": True,
        "message": asdict(message),
        "dispatch": asdict(task),
        "reply": asdict(reply),
    }

