from __future__ import annotations

import unittest

from table_agent import DEFAULT_DB_PATH, safe_call_tool, tool_schema


TOOL_CASES = [
    ("get_schema", {}),
    ("find_fund_exact", {"name": "合计", "fields": ["基金名称", "状态"], "limit": 3}),
    ("search_funds", {"keyword": "无锡", "fields": ["基金名称", "状态"], "limit": 3}),
    ("filter_funds", {"filters": {"status": "在管"}, "fields": ["基金名称", "状态"], "limit": 3}),
    ("count_funds", {"filters": {"status": "在管"}}),
    ("sum_funds", {"filters": {"status": "在管"}, "metrics": ["基金初始认缴-5月"]}),
    ("group_funds", {"group_by": "状态", "metrics": ["基金初始认缴-5月"], "limit": 3}),
    ("distinct_fund_values", {"field": "状态", "limit": 3}),
    ("rank_funds", {"metric": "基金最新估值", "fields": ["基金名称", "基金最新估值"], "limit": 3}),
    ("summarize_funds", {"filters": {"status": "在管"}, "metrics": ["基金初始认缴-5月"]}),
    ("find_project_exact", {"name": "无锡邑文微电子科技股份有限公司", "fields": ["项目名称", "基金名称"], "limit": 3}),
    ("search_projects", {"keyword": "无锡", "fields": ["项目名称", "基金名称"], "limit": 3}),
    ("filter_projects", {"filters": {"wuxi": True}, "fields": ["项目名称", "是否无锡"], "limit": 3}),
    ("count_projects", {"filters": {"wuxi": True}}),
    ("sum_projects", {"filters": {"wuxi": True}, "metrics": ["投资金额"]}),
    ("group_projects", {"group_by": "十大行业", "metrics": ["投资金额"], "limit": 3}),
    ("distinct_project_values", {"field": "十大行业", "limit": 3}),
    ("rank_projects", {"metric": "投资金额", "fields": ["项目名称", "投资金额"], "limit": 3}),
    ("summarize_projects", {"filters": {"wuxi": True}, "metrics": ["投资金额"]}),
    ("advanced_project_query", {"mode": "count", "derived": ["listed", "has_remaining_principal"]}),
    ("advanced_fund_query", {"mode": "records", "derived": ["missing_due_date"], "fields": ["基金名称", "基金到期日"], "limit": 3}),
    ("duplicate_project_groups", {"key_field": "除重用", "inconsistency_fields": ["基金名称"], "limit": 3}),
    (
        "project_fund_join_query",
        {
            "project_derived": ["has_remaining_principal"],
            "fund_derived": ["exit_phase"],
            "project_fields": ["项目名称", "基金名称", "剩余在投本金"],
            "fund_fields": ["基金名称", "所处阶段"],
            "limit": 3,
        },
    ),
]


class ToolInvocationTest(unittest.TestCase):
    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_all_registered_tools_have_invocation_cases(self) -> None:
        registered = {tool["name"] for tool in tool_schema()["tools"]}
        covered = {tool for tool, _params in TOOL_CASES}
        self.assertEqual(registered, covered)

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_all_tool_cases_return_successful_envelopes(self) -> None:
        for tool, params in TOOL_CASES:
            with self.subTest(tool=tool):
                result = safe_call_tool(tool, params)
                self.assertTrue(result["ok"], result.get("error"))
                self.assertEqual(result["result"]["tool"], tool)
                self.assertIn("data_source", result["result"])

    def test_unknown_tool_returns_safe_error(self) -> None:
        result = safe_call_tool("not_a_tool", {})
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["type"], "ValueError")


if __name__ == "__main__":
    unittest.main()

