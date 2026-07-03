from __future__ import annotations

import json
import unittest
from pathlib import Path

from wecom_bot_mvp import FakeSender, process_callback, process_callback_with_sender
from wecom_bot_mvp.table_qa import plan_table_tool, run_table_qa


ROOT = Path(__file__).resolve().parents[1]


def load_sample(name: str) -> dict:
    """Load a committed callback fixture for pipeline tests."""
    return json.loads((ROOT / "samples" / name).read_text(encoding="utf-8"))


class WeComPipelineTest(unittest.TestCase):
    def test_planner_maps_sample_sum_question_to_sum_projects(self) -> None:
        plan = plan_table_tool("@机器人 无锡已上市项目的投资金额合计是多少？")
        self.assertEqual(plan.tool, "sum_projects")
        self.assertEqual(plan.params["filters"], {"wuxi": True, "listed": True})
        self.assertIn("投资金额", plan.params["metrics"])

    def test_table_qa_returns_safe_markdown(self) -> None:
        result = run_table_qa("已上市项目中，还有剩余在投本金的有几个？")
        self.assertTrue(result.ok, result.error)
        self.assertEqual(result.plan.tool, "advanced_project_query")
        self.assertIn("工具：`advanced_project_query`", result.markdown)
        self.assertIn("count", result.result)

    def test_process_callback_includes_table_qa_trace(self) -> None:
        result = process_callback(load_sample("wecom_table_question.json"))
        self.assertEqual(result["dispatch"]["route"], "table_qa")
        self.assertEqual(result["table_qa"]["plan"]["tool"], "sum_projects")
        self.assertEqual(result["reply"]["command"]["cmd"], "aibot_respond_msg")

    def test_process_callback_with_sender_records_reply_command(self) -> None:
        sender = FakeSender()
        result = process_callback_with_sender(load_sample("wecom_table_question.json"), sender)
        self.assertTrue(result["send_result"]["ok"])
        self.assertEqual(len(sender.sent_commands), 1)
        self.assertEqual(sender.sent_commands[0]["cmd"], "aibot_respond_msg")
        self.assertIn("markdown", sender.sent_commands[0]["body"])


if __name__ == "__main__":
    unittest.main()
