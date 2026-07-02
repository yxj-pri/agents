from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


RouteName = Literal[
    "welcome",
    "raw_echo",
    "table_qa",
    "media_ingest",
    "template_card",
    "feedback",
    "connection_notice",
    "unsupported",
]


@dataclass(frozen=True)
class IncomingCallback:
    """Normalized callback shape used by the internal pipeline."""

    cmd: str
    headers: dict[str, Any]
    body: dict[str, Any]
    raw: dict[str, Any]


@dataclass(frozen=True)
class Sender:
    """Best-effort sender identity extracted from WeCom callback variants."""

    user_id: str | None = None
    name: str | None = None
    alias: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedMessage:
    """Normalized user message or event parameters for routing."""

    callback_cmd: str
    msg_id: str | None
    bot_id: str | None
    chat_id: str | None
    chat_type: str | None
    msg_type: str | None
    event_type: str | None
    sender: Sender
    text: str | None
    media: dict[str, Any]
    quote: dict[str, Any] | None
    response_url: str | None
    raw_body: dict[str, Any]
    raw_callback: dict[str, Any]


@dataclass(frozen=True)
class DispatchTask:
    """Task selected after message normalization."""

    route: RouteName
    reason: str
    params: dict[str, Any]


@dataclass(frozen=True)
class ReplyEnvelope:
    """Payload ready for the future WebSocket sending layer."""

    should_send: bool
    command: dict[str, Any] | None
    route: RouteName
    task: dict[str, Any]

