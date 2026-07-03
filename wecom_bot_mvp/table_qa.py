from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

from table_agent import safe_call_tool


DEFAULT_RECORD_FIELDS = ["项目名称", "基金名称", "投资金额", "退出金额", "剩余在投本金", "是否上市", "是否无锡", "十大行业"]


@dataclass(frozen=True)
class ToolPlan:
    """A compact tool decision that can later be produced by a real LLM."""

    tool: str
    params: dict[str, Any]
    confidence: float
    rationale: str


@dataclass(frozen=True)
class TableQaResult:
    """Structured result from table QA planning, execution, and rendering."""

    question: str
    plan: ToolPlan
    ok: bool
    error: dict[str, Any] | None
    result: dict[str, Any]
    markdown: str


def _contains_any(text: str, words: list[str]) -> bool:
    """Return whether any keyword appears in the normalized question text."""
    return any(word in text for word in words)


def _extract_limit(text: str, default: int = 10) -> int:
    """Infer a conservative Top-N limit from common Chinese wording."""
    if "20" in text or "二十" in text:
        return 20
    if "前5" in text or "前五" in text or "top5" in text.lower():
        return 5
    if "前10" in text or "前十" in text or "top10" in text.lower() or "排名前10" in text:
        return 10
    return default


def _amount_threshold_condition(text: str) -> dict[str, Any] | None:
    """Map common amount thresholds to a validated numeric condition."""
    if "1亿元" in text or "一亿元" in text or "超过1亿" in text:
        return {"field": "投资金额", "op": "gt", "value": 10000, "type": "number"}
    if "5000万" in text or "五千万" in text:
        return {"field": "投资金额", "op": "gt", "value": 5000, "type": "number"}
    if "3000万" in text or "三千万" in text:
        return {"field": "投资金额", "op": "gt", "value": 3000, "type": "number"}
    if "1000万" in text or "一千万" in text:
        return {"field": "投资金额", "op": "gt", "value": 1000, "type": "number"}
    return None


def plan_table_tool(question: str) -> ToolPlan:
    """Choose one table tool using deterministic rules that mirror LLM output."""
    text = question.replace(" ", "").replace("@机器人", "")
    wants_count = _contains_any(text, ["几家", "几个", "多少个", "数量", "占比"])
    wants_sum = _contains_any(text, ["合计", "总额", "累计", "总投资", "汇总"])
    wants_rank = _contains_any(text, ["最高", "最多", "最大", "前10", "前十", "前5", "前五", "排名"])
    asks_fund = "基金" in text and not _contains_any(text, ["项目中", "项目有", "项目清单", "项目数量"])

    if _contains_any(text, ["同一个项目", "多个基金", "重复", "去重", "重复统计"]):
        return ToolPlan(
            tool="duplicate_project_groups",
            params={"key_field": "除重用", "inconsistency_fields": ["基金名称", "投资时间", "十大行业", "工商注册地"], "limit": _extract_limit(text)},
            confidence=0.86,
            rationale="Duplicate-project wording maps to grouped project identity checks.",
        )

    if _contains_any(text, ["退出期后仍", "基金到期后", "快到期", "基金进入退出期"]):
        return ToolPlan(
            tool="project_fund_join_query",
            params={
                "project_derived": ["has_remaining_principal"] if _contains_any(text, ["剩余本金", "尚未退出", "还没退", "未退出"]) else [],
                "fund_derived": ["exit_phase"],
                "project_fields": ["项目名称", "基金名称", "投资时间", "目前阶段", "剩余在投本金"],
                "fund_fields": ["基金名称", "所处阶段", "基金到期日", "基金退出期，开始日"],
                "limit": _extract_limit(text),
            },
            confidence=0.82,
            rationale="The question needs project facts joined with fund lifecycle fields.",
        )

    if _contains_any(text, ["行业", "地区", "区县", "分布", "分组", "拆一下"]):
        group_by = "十大行业"
        if _contains_any(text, ["地区", "区县", "无锡各区"]):
            group_by = "具体无锡地区"
        derived = ["wuxi"] if "无锡" in text and "非无锡" not in text else []
        return ToolPlan(
            tool="advanced_project_query",
            params={"mode": "group", "derived": derived, "group_by": group_by, "metrics": ["投资金额"], "limit": _extract_limit(text)},
            confidence=0.78,
            rationale="Distribution wording is best answered with a grouped project query.",
        )

    derived: list[str] = []
    conditions: list[dict[str, Any]] = []
    comparisons: list[dict[str, Any]] = []
    filters: dict[str, Any] = {}

    if "非无锡" in text or "不在无锡" in text or "外地" in text:
        derived.append("non_wuxi")
    elif "无锡" in text or "本地" in text:
        derived.append("wuxi")

    if "投后上市" in text:
        derived.append("post_listed")
    elif "上市" in text or "IPO" in text:
        derived.append("listed")

    if _contains_any(text, ["未完全退出", "尚未退出", "还没退", "未退出", "在投", "还压着"]):
        derived.append("not_fully_exited")
    if _contains_any(text, ["完全退出", "已完全退出", "退干净"]):
        derived.append("fully_exited")
    if _contains_any(text, ["剩余本金", "剩余在投本金", "压着本金", "钱还压着"]):
        derived.append("has_remaining_principal")
    if _contains_any(text, ["浮亏", "估值下降", "没赚到钱"]):
        derived.append("float_loss")
    if _contains_any(text, ["浮盈", "账面收益", "账面赚钱"]):
        derived.append("float_gain")
    if _contains_any(text, ["IRR为负", "IRR负", "负IRR"]):
        derived.append("negative_irr")
    if _contains_any(text, ["重点行业"]):
        derived.append("key_industry")
    if "集成电路" in text:
        filters["industry"] = "集成电路"
    if "生物医药" in text:
        filters["industry"] = "生物医药"

    amount_condition = _amount_threshold_condition(text)
    if amount_condition:
        conditions.append(amount_condition)

    if _contains_any(text, ["估值大于剩余本金", "剩余估值大于剩余本金"]):
        comparisons.append({"left": "剩余在投项目估值", "op": "gt", "right": "剩余在投本金", "type": "number"})

    if asks_fund and _contains_any(text, ["缺少到期日", "到期日为空"]):
        return ToolPlan(
            tool="advanced_fund_query",
            params={"mode": "records", "derived": ["missing_due_date"], "fields": ["基金名称", "基金到期日", "状态"], "limit": _extract_limit(text)},
            confidence=0.84,
            rationale="The question asks for fund-level missing due dates.",
        )

    if wants_sum:
        sum_filters: dict[str, Any] = {}
        if "无锡" in text and "非无锡" not in text:
            sum_filters["wuxi"] = True
        if "上市" in text or "IPO" in text:
            sum_filters["listed"] = True
        return ToolPlan(
            tool="sum_projects",
            params={"filters": sum_filters, "metrics": ["投资金额", "退出金额", "剩余在投本金"]},
            confidence=0.74,
            rationale="The question asks for a total over project money fields.",
        )

    if wants_rank:
        return ToolPlan(
            tool="advanced_project_query",
            params={
                "mode": "rank",
                "derived": derived,
                "conditions": conditions,
                "comparisons": comparisons,
                "filters": filters,
                "metric": "退出金额" if "退出" in text and "投资金额" not in text else "投资金额",
                "fields": DEFAULT_RECORD_FIELDS,
                "limit": _extract_limit(text),
            },
            confidence=0.76,
            rationale="Ranking wording maps to an advanced project rank query.",
        )

    mode = "count" if wants_count else "records"
    params: dict[str, Any] = {"mode": mode, "derived": derived, "conditions": conditions, "comparisons": comparisons, "filters": filters}
    if mode == "records":
        params.update({"fields": DEFAULT_RECORD_FIELDS, "limit": _extract_limit(text)})
    return ToolPlan(
        tool="advanced_project_query",
        params=params,
        confidence=0.7,
        rationale="The fallback keeps facts in SQL while returning a safe project-level answer.",
    )


def _brief_result(result: dict[str, Any]) -> list[str]:
    """Convert a tool result into concise markdown lines."""
    lines: list[str] = []
    if "count" in result:
        lines.append(f"- count: {result['count']}")
    if "totals" in result:
        for field, value in result["totals"].items():
            lines.append(f"- {field}: {value}")
    if "record_count" in result:
        lines.append(f"- record_count: {result['record_count']}")
    if "group_count" in result:
        lines.append(f"- group_count: {result['group_count']}")
    if "value_count" in result:
        lines.append(f"- value_count: {result['value_count']}")
    return lines or ["- result: returned"]


def _sample_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Pick a small row sample from records, groups, or distinct values."""
    for key in ["records", "groups", "values"]:
        rows = result.get(key)
        if isinstance(rows, list) and rows:
            return rows[:5]
    return []


def render_table_answer(question: str, plan: ToolPlan, envelope: dict[str, Any]) -> str:
    """Render an executed table tool result as WeCom markdown."""
    result = envelope.get("result") or {}
    lines = [
        f"问题：{question}",
        "",
        f"工具：`{plan.tool}`",
        f"置信度：{plan.confidence:.2f}",
        f"口径：{plan.rationale}",
        "",
    ]
    if not envelope.get("ok"):
        error = envelope.get("error") or {}
        lines.extend(["查询未成功，但已返回安全兜底结果。", "", f"- error_type: {error.get('type')}", f"- message: {error.get('message')}"])
        return "\n".join(lines)

    lines.extend(["结果摘要：", *_brief_result(result)])
    rows = _sample_rows(result)
    if rows:
        lines.extend(["", "样例数据：", "```json", json.dumps(rows, ensure_ascii=False, indent=2), "```"])
    return "\n".join(lines)


def run_table_qa(question: str, route_params: dict[str, Any] | None = None) -> TableQaResult:
    """Plan and execute one table QA call with a guaranteed markdown response."""
    plan = plan_table_tool(question)
    envelope = safe_call_tool(plan.tool, plan.params)
    markdown = render_table_answer(question, plan, envelope)
    return TableQaResult(
        question=question,
        plan=plan,
        ok=bool(envelope.get("ok")),
        error=envelope.get("error"),
        result=envelope.get("result") or {},
        markdown=markdown,
    )


def table_qa_payload(result: TableQaResult) -> dict[str, Any]:
    """Expose a JSON-safe result for logs, tests, and future DS tracing."""
    return asdict(result)
