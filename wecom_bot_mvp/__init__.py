"""Minimal WeCom bot message pipeline before the real WebSocket sender."""

from .processor import process_callback

__all__ = ["process_callback"]

