from __future__ import annotations

import unittest

from agent import safe_call_tool as legacy_safe_call_tool
from table_agent import DEFAULT_DB_PATH, safe_call_tool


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

    def test_legacy_agent_import_still_works(self) -> None:
        result = legacy_safe_call_tool("rank_projects", {"metric": "不存在字段"})
        self.assertFalse(result["ok"])
        self.assertIn("error", result)

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_advanced_project_query_supports_derived_and_numeric_conditions(self) -> None:
        result = safe_call_tool(
            "advanced_project_query",
            {
                "mode": "count",
                "derived": ["listed", "has_remaining_principal"],
                "conditions": [{"field": "投资金额", "op": "gt", "value": 1000, "type": "number"}],
            },
        )
        self.assertTrue(result["ok"])
        self.assertIn("count", result["result"])

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_advanced_project_query_supports_field_comparison(self) -> None:
        result = safe_call_tool(
            "advanced_project_query",
            {
                "mode": "records",
                "comparisons": [{"left": "剩余在投项目估值", "op": "gt", "right": "剩余在投本金", "type": "number"}],
                "fields": ["项目名称", "剩余在投本金", "剩余在投项目估值"],
                "limit": 3,
            },
        )
        self.assertTrue(result["ok"])
        self.assertIn("records", result["result"])

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_duplicate_project_groups_returns_group_rows(self) -> None:
        result = safe_call_tool(
            "duplicate_project_groups",
            {"key_field": "除重用", "inconsistency_fields": ["基金名称", "投资时间"], "limit": 3},
        )
        self.assertTrue(result["ok"])
        self.assertIn("groups", result["result"])

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_project_fund_join_query_returns_joined_shape(self) -> None:
        result = safe_call_tool(
            "project_fund_join_query",
            {
                "project_derived": ["has_remaining_principal"],
                "fund_derived": ["exit_phase"],
                "project_fields": ["项目名称", "基金名称", "剩余在投本金"],
                "fund_fields": ["基金名称", "所处阶段", "基金到期日"],
                "limit": 3,
            },
        )
        self.assertTrue(result["ok"])
        self.assertIn("records", result["result"])


if __name__ == "__main__":
    unittest.main()
