from __future__ import annotations

import unittest

from agent import DEFAULT_DB_PATH, safe_call_tool


class AgentToolSmokeTest(unittest.TestCase):
    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_distinct_project_values_returns_values(self) -> None:
        result = safe_call_tool(
            "distinct_project_values",
            {"field": "十大行业", "filters": {"wuxi": True}, "limit": 5},
        )
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(result["result"]["value_count"], 1)

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_rank_projects_returns_records(self) -> None:
        result = safe_call_tool(
            "rank_projects",
            {
                "filters": {"wuxi": True},
                "metric": "投资金额",
                "direction": "desc",
                "fields": ["项目名称", "基金名称", "投资金额"],
                "limit": 3,
            },
        )
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(result["result"]["record_count"], 1)

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_summarize_funds_returns_summary(self) -> None:
        result = safe_call_tool(
            "summarize_funds",
            {"filters": {"status": "在管"}, "metrics": ["基金初始认缴-5月", "基金初始实缴-5月"]},
        )
        self.assertTrue(result["ok"])
        self.assertIn("基金初始认缴-5月", result["result"]["summary"])

    def test_safe_call_tool_returns_structured_error(self) -> None:
        result = safe_call_tool("rank_projects", {"metric": "不存在字段"})
        self.assertFalse(result["ok"])
        self.assertIn("error", result)
        self.assertEqual(result["result"]["records"], [])


if __name__ == "__main__":
    unittest.main()

