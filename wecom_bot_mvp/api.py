from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from .processor import process_callback


class WeComBotRequestHandler(BaseHTTPRequestHandler):
    """Tiny HTTP adapter for local smoke tests and future API wrapping."""

    server_version = "WeComBotMVP/0.1"

    def do_GET(self) -> None:
        """Handle health checks and URL-parameter callback simulation."""
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self.write_json(200, {"ok": True, "service": "wecom_bot_mvp"})
            return

        if parsed.path == "/process":
            query = parse_qs(parsed.query)
            payload_values = query.get("payload")
            if not payload_values:
                self.write_json(400, {"ok": False, "error": "Missing URL query parameter: payload"})
                return
            self.process_payload_text(payload_values[0])
            return

        self.write_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        """Handle JSON body callback simulation."""
        parsed = urlparse(self.path)
        if parsed.path != "/process":
            self.write_json(404, {"ok": False, "error": "Not found"})
            return

        length = int(self.headers.get("Content-Length") or "0")
        body = self.rfile.read(length).decode("utf-8")
        self.process_payload_text(body)

    def process_payload_text(self, text: str) -> None:
        """Decode JSON, run the pipeline, and return JSON output."""
        try:
            payload = json.loads(text)
            if not isinstance(payload, dict):
                raise ValueError("Payload must be a JSON object")
            result = process_callback(payload)
        except Exception as exc:
            self.write_json(400, {"ok": False, "error": str(exc)})
            return
        self.write_json(200, result)

    def write_json(self, status: int, payload: dict[str, Any]) -> None:
        """Write a UTF-8 JSON response."""
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep smoke test output clean."""
        return


def run_server(host: str, port: int) -> None:
    """Run the local HTTP smoke-test adapter."""
    server = HTTPServer((host, port), WeComBotRequestHandler)
    print(f"Serving WeCom bot MVP API at http://{host}:{server.server_port}")
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a local WeCom bot MVP HTTP adapter.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    run_server(args.host, args.port)


if __name__ == "__main__":
    main()

