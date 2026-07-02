from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .processor import process_callback


def load_payload(args: argparse.Namespace) -> dict[str, Any]:
    """Load callback JSON from a file or stdin."""
    if args.input:
        text = Path(args.input).read_text(encoding="utf-8")
    else:
        text = sys.stdin.read()
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Input JSON must be an object")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Process a WeCom callback before WebSocket reply sending.")
    parser.add_argument("--input", "-i", help="Path to a sample WeCom callback JSON file")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print output JSON")
    args = parser.parse_args()

    result = process_callback(load_payload(args))
    indent = 2 if args.pretty else None
    print(json.dumps(result, ensure_ascii=False, indent=indent))


if __name__ == "__main__":
    main()

