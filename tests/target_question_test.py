from __future__ import annotations

import unittest

from table_agent import DEFAULT_DB_PATH, safe_call_tool


TARGET_QUESTION_CASES = [
    {
        "question": "投后上市的项目有几家？",
        "tool": "advanced_project_query",
        "params": {"mode": "count", "derived": ["post_listed"]},
        "required": ["count"],
    },
    {
        "question": "已上市项目中，还有剩余在投本金的有几个？",
        "tool": "advanced_project_query",
        "params": {"mode": "count", "derived": ["listed", "has_remaining_principal"]},
        "required": ["count"],
    },
    {
        "question": "已上市项目中，账面仍有浮亏的有哪些？",
        "tool": "advanced_project_query",
        "params": {
            "mode": "records",
            "derived": ["listed", "float_loss"],
            "fields": ["项目名称", "基金名称", "是否上市", "浮盈浮亏"],
            "limit": 10,
        },
        "required": ["records", "record_count"],
    },
    {
        "question": "投资金额超过1亿元并且注册地在无锡的项目有几个？",
        "tool": "advanced_project_query",
        "params": {
            "mode": "count",
            "derived": ["wuxi"],
            "conditions": [{"field": "投资金额", "op": "gt", "value": 10000, "type": "number"}],
        },
        "required": ["count"],
    },
    {
        "question": "投资金额超过1亿元但不在无锡的项目有哪些？",
        "tool": "advanced_project_query",
        "params": {
            "mode": "records",
            "derived": ["non_wuxi"],
            "conditions": [{"field": "投资金额", "op": "gt", "value": 10000, "type": "number"}],
            "fields": ["项目名称", "基金名称", "投资金额", "工商注册地", "是否无锡"],
            "limit": 10,
        },
        "required": ["records", "record_count"],
    },
    {
        "question": "已上市项目中，剩余估值大于剩余本金的有几个？",
        "tool": "advanced_project_query",
        "params": {
            "mode": "count",
            "derived": ["listed"],
            "comparisons": [{"left": "剩余在投项目估值", "op": "gt", "right": "剩余在投本金", "type": "number"}],
        },
        "required": ["count"],
    },
    {
        "question": "同一个项目被多个基金投资的有哪些？",
        "tool": "duplicate_project_groups",
        "params": {"key_field": "除重用", "inconsistency_fields": ["基金名称"], "limit": 10},
        "required": ["groups", "group_count"],
    },
    {
        "question": "哪些项目存在多个投资时间？",
        "tool": "duplicate_project_groups",
        "params": {"key_field": "除重用", "inconsistency_fields": ["投资时间"], "only_inconsistent": True, "limit": 10},
        "required": ["groups", "group_count"],
    },
    {
        "question": "已完全退出但仍有剩余在投本金的项目有哪些？",
        "tool": "advanced_project_query",
        "params": {
            "mode": "records",
            "derived": ["fully_exited", "has_remaining_principal"],
            "fields": ["项目名称", "基金名称", "目前阶段", "剩余在投本金"],
            "limit": 10,
        },
        "required": ["records", "record_count"],
    },
    {
        "question": "剩余在投本金为0但剩余项目估值不为0的有哪些？",
        "tool": "advanced_project_query",
        "params": {
            "mode": "records",
            "conditions": [
                {"field": "剩余在投本金", "op": "eq", "value": 0, "type": "number"},
                {"field": "剩余在投项目估值", "op": "neq", "value": 0, "type": "number"},
            ],
            "fields": ["项目名称", "剩余在投本金", "剩余在投项目估值"],
            "limit": 10,
        },
        "required": ["records", "record_count"],
    },
    {
        "question": "2024年以后投资且投资金额超过5000万元的项目有哪些？",
        "tool": "advanced_project_query",
        "params": {
            "mode": "records",
            "conditions": [
                {"field": "投资时间", "op": "year_gte", "value": 2024, "type": "date"},
                {"field": "投资金额", "op": "gt", "value": 5000, "type": "number"},
            ],
            "fields": ["项目名称", "投资时间", "投资金额"],
            "limit": 10,
        },
        "required": ["records", "record_count"],
    },
    {
        "question": "集成电路项目中，无锡项目占比是多少？",
        "tool": "advanced_project_query",
        "params": {"mode": "count", "filters": {"industry": "集成电路"}, "derived": ["wuxi"]},
        "required": ["count"],
        "note": "The denominator needs a second count with only industry=集成电路.",
    },
    {
        "question": "无锡项目中，哪个行业投资金额最高？",
        "tool": "advanced_project_query",
        "params": {"mode": "group", "derived": ["wuxi"], "group_by": "十大行业", "metrics": ["投资金额"], "limit": 10},
        "required": ["groups", "group_count"],
    },
    {
        "question": "基金进入退出期后仍新增投资的项目有哪些？",
        "tool": "project_fund_join_query",
        "params": {
            "fund_derived": ["exit_phase"],
            "project_fields": ["项目名称", "基金名称", "投资时间", "目前阶段"],
            "fund_fields": ["基金名称", "所处阶段", "基金退出期，开始日"],
            "limit": 10,
        },
        "required": ["records", "record_count"],
        "note": "A stricter answer may add a date comparison after confirming date quality.",
    },
    {
        "question": "哪些基金缺少到期日？",
        "tool": "advanced_fund_query",
        "params": {"mode": "records", "derived": ["missing_due_date"], "fields": ["基金名称", "基金到期日", "状态"], "limit": 10},
        "required": ["records", "record_count"],
    },
    {
        "question": "请汇总公司目前在投项目中金额最大的20个项目。",
        "tool": "advanced_project_query",
        "params": {
            "mode": "rank",
            "derived": ["not_fully_exited"],
            "metric": "投资金额",
            "fields": ["项目名称", "基金名称", "目前阶段", "投资金额"],
            "limit": 20,
        },
        "required": ["records", "record_count"],
    },
]


class TargetQuestionTest(unittest.TestCase):
    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_target_questions_return_required_data_shapes(self) -> None:
        for case in TARGET_QUESTION_CASES:
            with self.subTest(question=case["question"]):
                result = safe_call_tool(case["tool"], case["params"])
                self.assertTrue(result["ok"], result.get("error"))
                for key in case["required"]:
                    self.assertIn(key, result["result"])

    @unittest.skipUnless(DEFAULT_DB_PATH.exists(), "SQLite demo database is not available")
    def test_ratio_question_can_get_denominator_and_numerator(self) -> None:
        denominator = safe_call_tool("count_projects", {"filters": {"industry": "集成电路"}})
        numerator = safe_call_tool(
            "advanced_project_query",
            {"mode": "count", "filters": {"industry": "集成电路"}, "derived": ["wuxi"]},
        )
        self.assertTrue(denominator["ok"])
        self.assertTrue(numerator["ok"])
        self.assertIn("count", denominator["result"])
        self.assertIn("count", numerator["result"])


if __name__ == "__main__":
    unittest.main()

