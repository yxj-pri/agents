from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .config import DEFAULT_DB_PATH, FILTER_FIELDS, NUMERIC_FIELDS, TARGETS, TOOL_DESCRIPTIONS, QueryContext
from .db import connect
from .operations import advanced_query, count_records, distinct_values, duplicate_groups, group_records, joined_project_fund_records, query_records, rank_records, sum_records, summarize_records
from .params import require_list_param, require_param
from .sql import headers_for
def get_schema(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        targets = {}
        for target in TARGETS:
            headers = headers_for(connection, target)
            targets[target] = {
                "fields": headers,
                "default_fields": [field for field in TARGETS[target]["default_fields"] if field in headers],
                "numeric_fields": [field for field in NUMERIC_FIELDS[target] if field in headers],
                "filters": list(FILTER_FIELDS[target].keys()),
            }
    return {"tool": "get_schema", "targets": targets, "data_source": str(ctx.db_path)}


def find_fund_exact(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return query_records(
            connection,
            target="fund",
            exact_name=require_param(params, "name"),
            filters=None,
            fields=params.get("fields"),
            limit=int(params.get("limit", 20)),
        )


def search_funds(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return query_records(
            connection,
            target="fund",
            filters={"keyword": require_param(params, "keyword")},
            fields=params.get("fields"),
            limit=int(params.get("limit", 20)),
        )


def filter_funds(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return query_records(
            connection,
            target="fund",
            filters=params.get("filters") or {},
            fields=params.get("fields"),
            limit=int(params.get("limit", 50)),
        )


def count_funds(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return count_records(connection, target="fund", filters=params.get("filters") or {})


def sum_funds(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return sum_records(
            connection,
            target="fund",
            filters=params.get("filters") or {},
            metrics=require_list_param(params, "metrics"),
        )


def group_funds(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return group_records(
            connection,
            target="fund",
            filters=params.get("filters") or {},
            group_by=require_param(params, "group_by"),
            metrics=params.get("metrics") or [],
            limit=int(params.get("limit", 50)),
        )


def distinct_fund_values(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return distinct_values(
            connection,
            target="fund",
            field=require_param(params, "field"),
            filters=params.get("filters") or {},
            limit=int(params.get("limit", 50)),
        )


def rank_funds(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return rank_records(
            connection,
            target="fund",
            filters=params.get("filters") or {},
            metric=require_param(params, "metric"),
            direction=str(params.get("direction", "desc")),
            fields=params.get("fields"),
            limit=int(params.get("limit", 20)),
        )


def summarize_funds(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return summarize_records(
            connection,
            target="fund",
            filters=params.get("filters") or {},
            metrics=params.get("metrics"),
        )


def find_project_exact(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return query_records(
            connection,
            target="project",
            exact_name=require_param(params, "name"),
            fund_name=params.get("fund_name"),
            filters=None,
            fields=params.get("fields"),
            limit=int(params.get("limit", 50)),
        )


def search_projects(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return query_records(
            connection,
            target="project",
            filters={"keyword": require_param(params, "keyword")},
            fields=params.get("fields"),
            limit=int(params.get("limit", 20)),
        )


def filter_projects(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return query_records(
            connection,
            target="project",
            filters=params.get("filters") or {},
            fields=params.get("fields"),
            limit=int(params.get("limit", 50)),
        )


def count_projects(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return count_records(connection, target="project", filters=params.get("filters") or {})


def sum_projects(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return sum_records(
            connection,
            target="project",
            filters=params.get("filters") or {},
            metrics=require_list_param(params, "metrics"),
        )


def group_projects(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return group_records(
            connection,
            target="project",
            filters=params.get("filters") or {},
            group_by=require_param(params, "group_by"),
            metrics=params.get("metrics") or [],
            limit=int(params.get("limit", 50)),
        )


def distinct_project_values(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return distinct_values(
            connection,
            target="project",
            field=require_param(params, "field"),
            filters=params.get("filters") or {},
            limit=int(params.get("limit", 50)),
        )


def rank_projects(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return rank_records(
            connection,
            target="project",
            filters=params.get("filters") or {},
            metric=require_param(params, "metric"),
            direction=str(params.get("direction", "desc")),
            fields=params.get("fields"),
            limit=int(params.get("limit", 20)),
        )


def summarize_projects(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return summarize_records(
            connection,
            target="project",
            filters=params.get("filters") or {},
            metrics=params.get("metrics"),
        )


def advanced_project_query(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return advanced_query(connection, target="project", params=params)


def advanced_fund_query(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return advanced_query(connection, target="fund", params=params)


def duplicate_project_groups(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return duplicate_groups(connection, params=params)


def project_fund_join_query(ctx: QueryContext, params: dict[str, Any]) -> dict[str, Any]:
    with connect(ctx.db_path) as connection:
        return joined_project_fund_records(connection, params=params)


TOOLS: dict[str, Callable[[QueryContext, dict[str, Any]], dict[str, Any]]] = {
    "get_schema": get_schema,
    "find_fund_exact": find_fund_exact,
    "search_funds": search_funds,
    "filter_funds": filter_funds,
    "count_funds": count_funds,
    "sum_funds": sum_funds,
    "group_funds": group_funds,
    "distinct_fund_values": distinct_fund_values,
    "rank_funds": rank_funds,
    "summarize_funds": summarize_funds,
    "find_project_exact": find_project_exact,
    "search_projects": search_projects,
    "filter_projects": filter_projects,
    "count_projects": count_projects,
    "sum_projects": sum_projects,
    "group_projects": group_projects,
    "distinct_project_values": distinct_project_values,
    "rank_projects": rank_projects,
    "summarize_projects": summarize_projects,
    "advanced_project_query": advanced_project_query,
    "advanced_fund_query": advanced_fund_query,
    "duplicate_project_groups": duplicate_project_groups,
    "project_fund_join_query": project_fund_join_query,
}

def tool_schema() -> dict[str, Any]:
    return {
        "usage": "LLM should choose one tool and provide JSON params. Python executes facts/calculation only.",
        "tools": [
            {
                "name": name,
                "description": TOOL_DESCRIPTIONS[name],
            }
            for name in TOOLS
        ],
        "param_examples": {
            "find_fund_exact": {
                "name": "无锡云林产业发展投资基金",
                "fields": ["基金名称", "状态", "基金初始认缴-5月", "基金初始实缴-5月"],
            },
            "search_projects": {
                "keyword": "隆达超合金",
                "fields": ["项目名称", "基金名称", "投资金额", "退出金额"],
            },
            "count_funds": {
                "filters": {"status": "在管"},
            },
            "sum_projects": {
                "filters": {"wuxi": True, "listed": True},
                "metrics": ["投资金额", "退出金额"],
            },
            "group_projects": {
                "filters": {"wuxi": True},
                "group_by": "十大行业",
                "metrics": ["投资金额"],
            },
            "distinct_project_values": {
                "field": "十大行业",
                "filters": {"wuxi": True},
                "limit": 20,
            },
            "rank_projects": {
                "filters": {"wuxi": True},
                "metric": "投资金额",
                "direction": "desc",
                "fields": ["项目名称", "基金名称", "投资金额", "十大行业"],
                "limit": 10,
            },
            "summarize_funds": {
                "filters": {"status": "在管"},
                "metrics": ["基金初始认缴-5月", "基金初始实缴-5月", "基金最新估值"],
            },
            "advanced_project_query": {
                "mode": "records",
                "derived": ["listed", "has_remaining_principal"],
                "conditions": [{"field": "浮盈浮亏", "op": "lt", "value": 0, "type": "number"}],
                "fields": ["项目名称", "基金名称", "是否上市", "剩余在投本金", "浮盈浮亏"],
                "limit": 20,
            },
            "duplicate_project_groups": {
                "key_field": "除重用",
                "inconsistency_fields": ["基金名称", "投资时间", "十大行业", "工商注册地", "目前阶段"],
                "only_inconsistent": False,
                "limit": 20,
            },
            "project_fund_join_query": {
                "project_derived": ["has_remaining_principal"],
                "fund_derived": ["exit_phase"],
                "project_fields": ["项目名称", "基金名称", "目前阶段", "剩余在投本金"],
                "fund_fields": ["基金名称", "状态", "所处阶段", "基金到期日"],
                "limit": 20,
            },
        },
    }


def call_tool(tool: str, params: dict[str, Any], db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    if tool not in TOOLS:
        raise ValueError(f"Unknown tool: {tool}. Available: {sorted(TOOLS)}")
    ctx = QueryContext(db_path=db_path)
    result = TOOLS[tool](ctx, params)
    result["tool"] = tool
    result["data_source"] = str(db_path)
    return result


def safe_call_tool(tool: str, params: dict[str, Any], db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    try:
        result = call_tool(tool, params, db_path)
        return {"ok": True, "error": None, "result": result}
    except Exception as exc:
        return {
            "ok": False,
            "error": {
                "type": exc.__class__.__name__,
                "message": str(exc),
            },
            "result": {
                "tool": tool,
                "params": params,
                "data_source": str(db_path),
                "records": [],
                "record_count": 0,
            },
        }


def legacy_question_response(question: str) -> dict[str, Any]:
    # Text understanding belongs to the LLM. This response is intentionally not a parser.
    return {
        "branch": "llm_tool_selection_required",
        "question": question,
        "instruction": "请让大模型先选择 tool 并生成 params，然后用 --tool/--params 调用本脚本。",
        "tool_schema": tool_schema(),
    }

