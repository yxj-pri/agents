from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class SendResult:
    """Result returned by a command sender implementation."""

    ok: bool
    transport: str
    command: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


class CommandSender(Protocol):
    """Minimal sender contract for future WeCom WebSocket integration."""

    def send(self, command: dict[str, Any]) -> SendResult:
        """Send one prepared WeCom command and return a structured result."""


@dataclass
class FakeSender:
    """In-memory sender used by smoke tests and local pipeline validation."""

    transport: str = "fake"
    sent_commands: list[dict[str, Any]] = field(default_factory=list)

    def send(self, command: dict[str, Any]) -> SendResult:
        """Record one command without touching the network."""
        self.sent_commands.append(command)
        return SendResult(ok=True, transport=self.transport, command=command)


@dataclass
class NoopSender:
    """Sender that acknowledges commands while deliberately not sending them."""

    transport: str = "noop"

    def send(self, command: dict[str, Any]) -> SendResult:
        """Return a successful acknowledgement for dry-run workflows."""
        return SendResult(ok=True, transport=self.transport, command=command)


def send_result_payload(result: SendResult | None) -> dict[str, Any] | None:
    """Convert a send result into a JSON-safe payload."""
    return asdict(result) if result else None
