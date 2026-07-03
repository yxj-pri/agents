"""Minimal WeCom bot message pipeline before the real WebSocket sender."""

from .processor import process_callback, process_callback_with_sender
from .sender import FakeSender, NoopSender, SendResult

__all__ = ["FakeSender", "NoopSender", "SendResult", "process_callback", "process_callback_with_sender"]
