from __future__ import annotations

import json
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from wecom_bot_mvp.api import WeComBotRequestHandler


ROOT = Path(__file__).resolve().parents[1]


def load_sample(name: str) -> dict:
    """Load a committed callback fixture for API smoke tests."""
    return json.loads((ROOT / "samples" / name).read_text(encoding="utf-8"))


class WeComMvpApiSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = HTTPServer(("127.0.0.1", 0), WeComBotRequestHandler)
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get_json(self, path: str) -> dict:
        """Request a JSON document from the local test server."""
        with urlopen(self.base_url + path, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))

    def post_json(self, path: str, payload: dict) -> dict:
        """Post JSON to the local test server and decode the result."""
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))

    def test_health_endpoint(self) -> None:
        result = self.get_json("/health")
        self.assertTrue(result["ok"])

    def test_post_process_accepts_json_body_and_returns_reply_command(self) -> None:
        result = self.post_json("/process", load_sample("wecom_text_message.json"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["dispatch"]["route"], "raw_echo")
        self.assertEqual(result["reply"]["command"]["cmd"], "aibot_respond_msg")

    def test_get_process_accepts_url_encoded_payload_parameter(self) -> None:
        payload = json.dumps(load_sample("wecom_table_question.json"), ensure_ascii=False)
        result = self.get_json("/process?payload=" + quote(payload, safe=""))
        self.assertTrue(result["ok"])
        self.assertEqual(result["dispatch"]["route"], "table_qa")
        self.assertEqual(result["table_qa"]["plan"]["tool"], "sum_projects")
        self.assertIn("markdown", result["reply"]["command"]["body"])


if __name__ == "__main__":
    unittest.main()
