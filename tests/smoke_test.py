from __future__ import annotations

import json
import unittest
from pathlib import Path

from wecom_bot_mvp import process_callback


ROOT = Path(__file__).resolve().parents[1]


def load_sample(name: str) -> dict:
    """Load a committed callback fixture for smoke tests."""
    return json.loads((ROOT / "samples" / name).read_text(encoding="utf-8"))


class WeComMvpSmokeTest(unittest.TestCase):
    def test_text_message_returns_raw_echo_command(self) -> None:
        result = process_callback(load_sample("wecom_text_message.json"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["dispatch"]["route"], "raw_echo")
        self.assertTrue(result["reply"]["should_send"])
        self.assertEqual(result["reply"]["command"]["cmd"], "aibot_respond_msg")
        self.assertIn("raw_body", result["dispatch"]["params"])

    def test_table_question_executes_table_qa_and_returns_markdown(self) -> None:
        result = process_callback(load_sample("wecom_table_question.json"))
        self.assertEqual(result["dispatch"]["route"], "table_qa")
        self.assertTrue(result["table_qa"]["ok"], result["table_qa"].get("error"))
        self.assertEqual(result["table_qa"]["plan"]["tool"], "sum_projects")
        content = result["reply"]["command"]["body"]["markdown"]["content"]
        self.assertIn("工具：`sum_projects`", content)
        self.assertIn("结果摘要", content)

    def test_file_message_is_routed_to_media_placeholder(self) -> None:
        result = process_callback(load_sample("wecom_file_message.json"))
        self.assertEqual(result["dispatch"]["route"], "media_ingest")
        self.assertEqual(result["message"]["media"]["file"]["aeskey"], "SAMPLE_AES_KEY")

    def test_enter_chat_event_returns_welcome_command(self) -> None:
        result = process_callback(load_sample("wecom_enter_chat_event.json"))
        self.assertEqual(result["dispatch"]["route"], "welcome")
        self.assertEqual(result["reply"]["command"]["cmd"], "aibot_respond_welcome_msg")


if __name__ == "__main__":
    unittest.main()
