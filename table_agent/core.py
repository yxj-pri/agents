from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


AGENT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = AGENT_ROOT.parent
DEFAULT_DB_PATH = WORKSPACE_ROOT / "fund_local_demo" / "instance" / "funddatabase_demo.sqlite"


TARGETS = {
    "fund": {
        "table": "fund_list_rows",
        "meta_table": "fund_list_meta",
        "meta_id_col": "fund_list_meta_id",
        "id_col": "fund_list_row_id",
        "name_fields": ["基金名称"],
        "default_fields": [
            "基金名称",
            "实际管理",
            "分类① （自主/合作）",
            "分类③ （政府性/市场化）",
            "分类④ （业务结构）",
            "注册地",
            "类型",
            "所处阶段",
            "状态",
            "基金初始认缴-5月",
            "基金初始实缴-5月",
            "基金最新估值",
            "备注",
        ],
    },
    "project": {
        "table": "project_list_rows",
        "meta_table": "project_list_meta",
        "meta_id_col": "project_list_meta_id",
        "id_col": "project_list_row_id",
        "name_fields": ["项目名称", "除重用"],
        "default_fields": [
            "项目名称",
            "基金名称",
            "管理人",
            "投资金额",
            "投资时间",
            "465行业",
            "十大行业",
            "细分赛道",
            "工商注册地",
            "是否无锡",
            "目前阶段",
            "退出金额",
            "退出时间",
            "是否上市",
            "是否投后上市",
            "剩余在投本金",
            "剩余在投项目估值",
        ],
    },
}


# Filter vocabulary is intentionally small and explicit. The LLM maps natural
# language into these keys; this script maps keys into audited SQL predicates.
FILTER_FIELDS = {
    "fund": {
        "name": ["基金名称"],
        "keyword": ["基金名称", "实际管理", "类型", "注册地", "所处阶段", "状态", "备注"],
        "manager": ["实际管理"],
        "status": ["状态", "所处阶段"],
        "stage": ["所处阶段"],
        "region": ["注册地"],
        "industry": ["类型", "分类④ （业务结构）"],
        "category": ["分类① （自主/合作）", "分类③ （政府性/市场化）", "分类④ （业务结构）", "类型"],
    },
    "project": {
        "name": ["项目名称", "除重用"],
        "keyword": ["项目名称", "除重用", "基金名称", "管理人", "465行业", "十大行业", "细分赛道", "工商注册地", "目前阶段"],
        "fund_name": ["基金名称"],
        "manager": ["管理人", "实际管理"],
        "status": ["目前阶段"],
        "stage": ["目前阶段"],
        "region": ["工商注册地", "具体无锡地区"],
        "industry": ["465行业", "十大行业", "细分赛道"],
        "listed": ["是否上市", "是否投后上市"],
        "wuxi": ["是否无锡", "工商注册地", "具体无锡地区"],
    },
}


# Only fields listed here can be used by SUM/GROUP metrics. This prevents the
# model from asking SQLite to numerically aggregate arbitrary text columns.
NUMERIC_FIELDS = {
    "fund": [
        "基金初始认缴-5月",
        "基金初始实缴-5月",
        "市财政认缴",
        "国联认缴",
        "国发认缴",
        "锡创投认缴",
        "国联国发（含锡创投）认缴-5月",
        "市财政实缴",
        "国联实缴",
        "国发实缴",
        "锡创投实缴",
        "国联国发（含锡创投）实缴-5月",
        "总分配_本金",
        "收益",
        "累计投资个数",
        "直投+子_投资总额",
        "扣完全退出_剩余在投个数",
        "直投+子_剩余在投项目本金",
        "直投+子_剩余在投项目估值",
        "浮盈浮亏",
        "基金最新估值",
        "（剩余在投项目估值+已回笼）/投资成本_基金回报倍数 MOIC",
        "已分配/实缴_变现乘数 DPI",
        "（已分配+基金目前估值）/实缴_总投资倍数 TVPI",
        "（已分配+基金目前估值-实缴）/实缴/时间_IRR",
        "本年回笼 【2026年】",
    ],
    "project": [
        "投资金额",
        "退出金额",
        "其中，退出本金",
        "剩余在投本金",
        "剩余在投项目估值",
        "IRR",
        "moic",
        "浮盈浮亏",
        "2026投资金额",
    ],
}


TOOL_DESCRIPTIONS = {
    "get_schema": "读取可查询的数据对象、字段和数值字段。LLM 在不确定字段名时先调用它。",
    "find_fund_exact": "按基金名称精确查找基金事实。适合用户给出完整或接近完整基金名。",
    "search_funds": "按关键词模糊查找基金候选。适合对象名不完整，需要先消歧。",
    "filter_funds": "按管理人、状态、阶段、地区、行业/分类等筛选基金明细。",
    "count_funds": "按筛选条件统计基金数量。",
    "sum_funds": "按筛选条件合计基金数值字段，例如认缴、实缴、估值、回笼。",
    "group_funds": "按一个基金字段分组统计数量和可选数值字段合计。",
    "distinct_fund_values": "枚举基金字段的常见取值及数量，例如管理人、阶段、注册地、基金分类。",
    "rank_funds": "按基金数值字段做 Top/Bottom 排行，例如估值、认缴、实缴、IRR、回笼。",
    "summarize_funds": "对基金筛选结果做多指标摘要，返回 count、sum、avg、min、max。",
    "find_project_exact": "按项目名称精确查找项目事实，可附加基金名称缩小范围。",
    "search_projects": "按关键词模糊查找项目候选。适合项目名、公司名不完整，需要先消歧。",
    "filter_projects": "按基金、管理人、阶段、地区、行业、上市、无锡等筛选项目明细。",
    "count_projects": "按筛选条件统计项目数量。",
    "sum_projects": "按筛选条件合计项目数值字段，例如投资金额、退出金额、剩余本金、估值。",
    "group_projects": "按一个项目字段分组统计数量和可选数值字段合计。",
    "distinct_project_values": "枚举项目字段的常见取值及数量，例如行业、阶段、注册地、是否上市。",
    "rank_projects": "按项目数值字段做 Top/Bottom 排行，例如投资金额、退出金额、估值、IRR。",
    "summarize_projects": "对项目筛选结果做多指标摘要，返回 count、sum、avg、min、max。",
    "advanced_project_query": "项目高级查询：支持派生口径、数值/日期阈值、字段间比较、明细/计数/分组/排行/摘要。",
    "advanced_fund_query": "基金高级查询：支持派生口径、数值/日期阈值、字段间比较、明细/计数/分组/排行/摘要。",
    "duplicate_project_groups": "查找重复项目、共同投资项目及同一项目多基金/多时间/多字段不一致情况。",
    "project_fund_join_query": "项目表按基金名称穿透连接基金表，用于基金状态、到期日、成立日与项目数据交叉核验。",
}


DEFAULT_SUMMARY_METRICS = {
    "fund": ["基金初始认缴-5月", "基金初始实缴-5月", "基金最新估值", "本年回笼 【2026年】"],
    "project": ["投资金额", "退出金额", "剩余在投本金", "剩余在投项目估值", "2026投资金额"],
}


KEY_INDUSTRIES = ["集成电路", "生物医药", "新能源", "先进制造", "软件和信息技术服务", "人工智能"]


@dataclass(frozen=True)
class QueryContext:
    db_path: Path


def connect(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


def compact_text(value: str) -> str:
    return "".join(str(value).lower().split())


def json_path(field: str) -> str:
    # SQLite JSON1 path. Quoted member names are required for Chinese headers and punctuation.
    escaped = field.replace("\\", "\\\\").replace('"', '\\"')
    return f'$."{escaped}"'


def json_value_expr(field: str) -> str:
    return f"json_extract(values_json, '{json_path(field)}')"


def json_text_expr(field: str) -> str:
    return f"COALESCE(CAST({json_value_expr(field)} AS TEXT), '')"


def json_number_expr(field: str) -> str:
    text = json_text_expr(field)
    return f"CAST(REPLACE(REPLACE({text}, ',', ''), '万元', '') AS REAL)"


def normalize_sql_expr(field: str) -> str:
    text = json_text_expr(field)
    return f"LOWER(REPLACE(REPLACE(REPLACE({text}, ' ', ''), CHAR(10), ''), CHAR(13), ''))"


def require_target(target: str) -> dict[str, Any]:
    if target not in TARGETS:
        raise ValueError(f"Unsupported target: {target}")
    return TARGETS[target]


def headers_for(connection: sqlite3.Connection, target: str) -> list[str]:
    config = require_target(target)
    row = connection.execute(
        f"SELECT headers_json FROM {config['meta_table']} WHERE {config['meta_id_col']} = 1"
    ).fetchone()
    return json.loads(row["headers_json"]) if row else []


def validate_fields(connection: sqlite3.Connection, target: str, fields: list[str] | None) -> list[str]:
    headers = headers_for(connection, target)
    defaults = [field for field in TARGETS[target]["default_fields"] if field in headers]
    requested = fields or defaults
    unknown = [field for field in requested if field not in headers]
    if unknown:
        raise ValueError(f"Unknown {target} fields: {unknown}")
    return requested


def validate_numeric_fields(connection: sqlite3.Connection, target: str, fields: list[str]) -> list[str]:
    headers = set(headers_for(connection, target))
    allowed = [field for field in NUMERIC_FIELDS[target] if field in headers]
    unknown = [field for field in fields if field not in allowed]
    if unknown:
        raise ValueError(f"Unsupported numeric {target} fields: {unknown}. Allowed: {allowed}")
    return fields


def validate_group_field(connection: sqlite3.Connection, target: str, group_by: str) -> str:
    headers = headers_for(connection, target)
    if group_by not in headers:
        raise ValueError(f"Unknown group_by field: {group_by}")
    return group_by


def select_sql(target: str, fields: list[str]) -> str:
    config = require_target(target)
    cols = [
        f"{config['id_col']} AS record_id",
        "source_row AS source_row",
    ]
    cols.extend(f"{json_value_expr(field)} AS [{field}]" for field in fields)
    return ", ".join(cols)


# SQL predicate builders. They keep text normalization inside SQLite so Python
# does not perform row-by-row filtering after loading data.
def contains_clause(fields: list[str], value: str) -> tuple[str, list[Any]]:
    needle = f"%{compact_text(value)}%"
    clause = "(" + " OR ".join(f"{normalize_sql_expr(field)} LIKE ?" for field in fields) + ")"
    return clause, [needle] * len(fields)


def equals_clause(fields: list[str], value: str) -> tuple[str, list[Any]]:
    needle = compact_text(value)
    clause = "(" + " OR ".join(f"{normalize_sql_expr(field)} = ?" for field in fields) + ")"
    return clause, [needle] * len(fields)


def build_where(target: str, filters: dict[str, Any] | None) -> tuple[str, list[Any]]:
    filters = filters or {}
    clauses: list[str] = []
    params: list[Any] = []
    filter_fields = FILTER_FIELDS[target]

    for key in ["keyword", "name", "fund_name", "manager", "stage", "region", "industry", "category"]:
        value = filters.get(key)
        if value in (None, ""):
            continue
        fields = filter_fields.get(key)
        if not fields:
            continue
        clause, clause_params = contains_clause(fields, str(value))
        clauses.append(clause)
        params.extend(clause_params)

    status = filters.get("status")
    if status not in (None, ""):
        if target == "fund" and status == "在管":
            inactive = ["已退出", "已清算", "已注销"]
            status_expr = normalize_sql_expr("状态")
            stage_expr = normalize_sql_expr("所处阶段")
            for item in inactive:
                clauses.append(f"{status_expr} NOT LIKE ?")
                clauses.append(f"{stage_expr} NOT LIKE ?")
                params.extend([f"%{compact_text(item)}%", f"%{compact_text(item)}%"])
        elif target == "project" and status == "在管":
            clause, clause_params = contains_clause(["目前阶段"], "在投")
            clauses.append(clause)
            params.extend(clause_params)
        else:
            fields = filter_fields["status"]
            clause, clause_params = contains_clause(fields, str(status))
            clauses.append(clause)
            params.extend(clause_params)

    if target == "project" and filters.get("listed") is not None:
        if filters.get("listed"):
            clauses.append(
                "("
                f"{normalize_sql_expr('是否上市')} = ? OR "
                f"{normalize_sql_expr('是否投后上市')} = ?"
                ")"
            )
            params.extend([compact_text("已上市"), compact_text("是")])
        else:
            clauses.append(
                "("
                f"{normalize_sql_expr('是否上市')} != ? AND "
                f"{normalize_sql_expr('是否投后上市')} != ?"
                ")"
            )
            params.extend([compact_text("已上市"), compact_text("是")])

    if target == "project" and filters.get("wuxi") is not None:
        if filters.get("wuxi"):
            clauses.append(
                "("
                f"{normalize_sql_expr('是否无锡')} IN ('是', 'true', '1') OR "
                f"{normalize_sql_expr('工商注册地')} LIKE ? OR "
                f"{normalize_sql_expr('具体无锡地区')} LIKE ?"
                ")"
            )
            params.extend(["%无锡%", "%无锡%"])
        else:
            clauses.append(
                "("
                f"{normalize_sql_expr('是否无锡')} NOT IN ('是', 'true', '1') AND "
                f"{normalize_sql_expr('工商注册地')} NOT LIKE ? AND "
                f"{normalize_sql_expr('具体无锡地区')} NOT LIKE ?"
                ")"
            )
            params.extend(["%无锡%", "%无锡%"])

    if not clauses:
        return "", []
    return " WHERE " + " AND ".join(clauses), params


def numeric_compare_clause(field: str, op: str, value: Any) -> tuple[str, list[Any]]:
    operators = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<=", "eq": "=", "neq": "!="}
    if op not in operators:
        raise ValueError(f"Unsupported numeric operator: {op}")
    return f"{json_number_expr(field)} {operators[op]} ?", [float(value)]


def text_compare_clause(field: str, op: str, value: Any) -> tuple[str, list[Any]]:
    text = normalize_sql_expr(field)
    needle = compact_text(str(value))
    if op == "contains":
        return f"{text} LIKE ?", [f"%{needle}%"]
    if op == "not_contains":
        return f"{text} NOT LIKE ?", [f"%{needle}%"]
    if op == "eq":
        return f"{text} = ?", [needle]
    if op == "neq":
        return f"{text} != ?", [needle]
    if op == "empty":
        return f"{json_text_expr(field)} = ''", []
    if op == "not_empty":
        return f"{json_text_expr(field)} != ''", []
    if op == "in":
        values = value if isinstance(value, list) else [value]
        placeholders = ", ".join("?" for _ in values)
        return f"{text} IN ({placeholders})", [compact_text(str(item)) for item in values]
    raise ValueError(f"Unsupported text operator: {op}")


def date_compare_clause(field: str, op: str, value: Any) -> tuple[str, list[Any]]:
    # Current source dates are mostly ISO-like strings, so lexical comparison is usable.
    operators = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<=", "eq": "=", "neq": "!="}
    if op == "year_eq":
        return f"SUBSTR({json_text_expr(field)}, 1, 4) = ?", [str(value)]
    if op == "year_gte":
        return f"SUBSTR({json_text_expr(field)}, 1, 4) >= ?", [str(value)]
    if op == "year_lte":
        return f"SUBSTR({json_text_expr(field)}, 1, 4) <= ?", [str(value)]
    if op not in operators:
        raise ValueError(f"Unsupported date operator: {op}")
    return f"{json_text_expr(field)} {operators[op]} ?", [str(value)]


def condition_clause(connection: sqlite3.Connection, target: str, condition: dict[str, Any]) -> tuple[str, list[Any]]:
    field = validate_group_field(connection, target, str(condition.get("field") or ""))
    kind = str(condition.get("type") or "number")
    op = str(condition.get("op") or "eq")
    value = condition.get("value")
    if kind == "number":
        return numeric_compare_clause(field, op, value)
    if kind == "text":
        return text_compare_clause(field, op, value)
    if kind == "date":
        return date_compare_clause(field, op, value)
    raise ValueError(f"Unsupported condition type: {kind}")


def field_comparison_clause(
    connection: sqlite3.Connection,
    target: str,
    comparison: dict[str, Any],
) -> tuple[str, list[Any]]:
    left = validate_group_field(connection, target, str(comparison.get("left") or ""))
    right = validate_group_field(connection, target, str(comparison.get("right") or ""))
    op = str(comparison.get("op") or "eq")
    kind = str(comparison.get("type") or "number")
    operators = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<=", "eq": "=", "neq": "!="}
    if op not in operators:
        raise ValueError(f"Unsupported comparison operator: {op}")
    if kind == "number":
        return f"{json_number_expr(left)} {operators[op]} {json_number_expr(right)}", []
    if kind == "date":
        return f"{json_text_expr(left)} {operators[op]} {json_text_expr(right)}", []
    if kind == "text":
        return f"{normalize_sql_expr(left)} {operators[op]} {normalize_sql_expr(right)}", []
    raise ValueError(f"Unsupported comparison type: {kind}")


def derived_project_clause(name: str) -> tuple[str, list[Any]]:
    listed = f"{normalize_sql_expr('是否上市')} LIKE ?"
    post_listed = f"{normalize_sql_expr('是否投后上市')} IN ('是', 'true', '1', '已上市')"
    fully_exited = f"({normalize_sql_expr('目前阶段')} LIKE ? OR {json_number_expr('剩余在投本金')} = 0)"
    if name == "listed":
        return f"({listed} OR {post_listed})", ["%已上市%"]
    if name == "pre_listed":
        return listed, ["%已上市%"]
    if name == "post_listed":
        return post_listed, []
    if name == "exited":
        return f"({normalize_sql_expr('目前阶段')} LIKE ? OR {json_number_expr('退出金额')} > 0 OR {json_number_expr('其中，退出本金')} > 0)", ["%退出%"]
    if name == "fully_exited":
        return fully_exited, ["%完全退出%"]
    if name == "not_fully_exited":
        return f"NOT {fully_exited}", ["%完全退出%"]
    if name == "has_remaining_principal":
        return numeric_compare_clause("剩余在投本金", "gt", 0)
    if name == "no_remaining_principal":
        return numeric_compare_clause("剩余在投本金", "eq", 0)
    if name == "float_loss":
        return numeric_compare_clause("浮盈浮亏", "lt", 0)
    if name == "float_gain":
        return numeric_compare_clause("浮盈浮亏", "gt", 0)
    if name == "negative_irr":
        return numeric_compare_clause("IRR", "lt", 0)
    if name == "wuxi":
        return (
            "("
            f"{normalize_sql_expr('是否无锡')} IN ('是', 'true', '1') OR "
            f"{normalize_sql_expr('工商注册地')} LIKE ? OR "
            f"{normalize_sql_expr('具体无锡地区')} LIKE ?"
            ")",
            ["%无锡%", "%无锡%"],
        )
    if name == "non_wuxi":
        return (
            "("
            f"{normalize_sql_expr('是否无锡')} NOT IN ('是', 'true', '1') AND "
            f"{normalize_sql_expr('工商注册地')} NOT LIKE ? AND "
            f"{normalize_sql_expr('具体无锡地区')} NOT LIKE ?"
            ")",
            ["%无锡%", "%无锡%"],
        )
    if name == "missing_valuation":
        return text_compare_clause("剩余在投项目估值", "empty", None)
    if name == "key_industry":
        return text_compare_clause("十大行业", "in", KEY_INDUSTRIES)
    raise ValueError(f"Unsupported project derived condition: {name}")


def derived_fund_clause(name: str) -> tuple[str, list[Any]]:
    if name == "active":
        clauses = []
        params = []
        for item in ["已退出", "已清算", "已注销"]:
            clauses.append(f"{normalize_sql_expr('状态')} NOT LIKE ?")
            clauses.append(f"{normalize_sql_expr('所处阶段')} NOT LIKE ?")
            params.extend([f"%{compact_text(item)}%", f"%{compact_text(item)}%"])
        return " AND ".join(clauses), params
    if name == "inactive":
        return (
            f"({normalize_sql_expr('状态')} LIKE ? OR {normalize_sql_expr('状态')} LIKE ? OR {normalize_sql_expr('状态')} LIKE ?)",
            ["%已退出%", "%已清算%", "%已注销%"],
        )
    if name == "exit_phase":
        return f"{normalize_sql_expr('所处阶段')} LIKE ?", ["%退出期%"]
    if name == "missing_due_date":
        return text_compare_clause("基金到期日", "empty", None)
    if name == "has_investment":
        return numeric_compare_clause("累计投资个数", "gt", 0)
    if name == "low_paid_in_ratio":
        return f"({json_number_expr('基金初始认缴-5月')} > 0 AND {json_number_expr('基金初始实缴-5月')} / {json_number_expr('基金初始认缴-5月')} < 0.2)", []
    raise ValueError(f"Unsupported fund derived condition: {name}")


def build_advanced_where(
    connection: sqlite3.Connection,
    target: str,
    filters: dict[str, Any] | None,
    conditions: list[dict[str, Any]] | None,
    comparisons: list[dict[str, Any]] | None,
    derived: list[str] | None,
) -> tuple[str, list[Any]]:
    base_where, params = build_where(target, filters)
    clauses: list[str] = []
    for condition in conditions or []:
        clause, clause_params = condition_clause(connection, target, condition)
        clauses.append(clause)
        params.extend(clause_params)
    for comparison in comparisons or []:
        clause, clause_params = field_comparison_clause(connection, target, comparison)
        clauses.append(clause)
        params.extend(clause_params)
    for name in derived or []:
        if target == "project":
            clause, clause_params = derived_project_clause(name)
        else:
            clause, clause_params = derived_fund_clause(name)
        clauses.append(clause)
        params.extend(clause_params)
    if not clauses:
        return base_where, params
    return (base_where + " AND " if base_where else " WHERE ") + " AND ".join(f"({item})" for item in clauses), params


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


# Category 1: record lookup. Use this for exact object facts and filtered
# detail lists. Projection, filtering, ordering, and limits are all SQL-level.
def query_records(
    connection: sqlite3.Connection,
    *,
    target: str,
    filters: dict[str, Any] | None,
    fields: list[str] | None,
    limit: int,
    exact_name: str | None = None,
    fund_name: str | None = None,
) -> dict[str, Any]:
    config = require_target(target)
    selected_fields = validate_fields(connection, target, fields)
    where_filters = dict(filters or {})
    if target == "project" and fund_name:
        where_filters["fund_name"] = fund_name
    where_sql, params = build_where(target, where_filters)
    extra_clauses: list[str] = []
    if exact_name:
        exact_clause, exact_params = equals_clause(config["name_fields"], exact_name)
        extra_clauses.append(exact_clause)
        params.extend(exact_params)
    if extra_clauses:
        where_sql = (where_sql + " AND " if where_sql else " WHERE ") + " AND ".join(extra_clauses)
    sql = (
        f"SELECT {select_sql(target, selected_fields)} "
        f"FROM {config['table']}"
        f"{where_sql} "
        f"ORDER BY {config['id_col']} "
        "LIMIT ?"
    )
    rows = connection.execute(sql, [*params, max(1, min(int(limit), 200))]).fetchall()
    return {
        "target": target,
        "operation": "record_lookup",
        "filters": {**where_filters, **({"exact_name": exact_name} if exact_name else {})},
        "fields": selected_fields,
        "records": rows_to_dicts(rows),
        "record_count": len(rows),
        "sql": sql,
    }


# Category 2: scalar statistics. Use these for questions like "how many" and
# "what is the total"; counts and sums are computed by SQLite.
def count_records(connection: sqlite3.Connection, *, target: str, filters: dict[str, Any] | None) -> dict[str, Any]:
    config = require_target(target)
    where_sql, params = build_where(target, filters)
    sql = f"SELECT COUNT(*) AS count FROM {config['table']}{where_sql}"
    row = connection.execute(sql, params).fetchone()
    return {
        "target": target,
        "operation": "count",
        "filters": filters or {},
        "count": int(row["count"]),
        "sql": sql,
    }


def sum_records(
    connection: sqlite3.Connection,
    *,
    target: str,
    filters: dict[str, Any] | None,
    metrics: list[str],
) -> dict[str, Any]:
    config = require_target(target)
    metric_fields = validate_numeric_fields(connection, target, metrics)
    where_sql, params = build_where(target, filters)
    cols = [f"COUNT(*) AS count"]
    cols.extend(f"ROUND(SUM({json_number_expr(field)}), 6) AS [{field}]" for field in metric_fields)
    sql = f"SELECT {', '.join(cols)} FROM {config['table']}{where_sql}"
    row = dict(connection.execute(sql, params).fetchone())
    totals = {field: row[field] for field in metric_fields}
    return {
        "target": target,
        "operation": "sum",
        "filters": filters or {},
        "metrics": metric_fields,
        "count": int(row["count"]),
        "totals": totals,
        "sql": sql,
    }


# Category 3: grouped statistics. Use this for "by manager/industry/stage"
# questions; SQLite performs GROUP BY and optional SUM metrics.
def group_records(
    connection: sqlite3.Connection,
    *,
    target: str,
    filters: dict[str, Any] | None,
    group_by: str,
    metrics: list[str] | None,
    limit: int,
) -> dict[str, Any]:
    config = require_target(target)
    group_field = validate_group_field(connection, target, group_by)
    metric_fields = validate_numeric_fields(connection, target, metrics or [])
    where_sql, params = build_where(target, filters)
    group_expr = json_value_expr(group_field)
    cols = [f"{group_expr} AS [{group_field}]", "COUNT(*) AS count"]
    cols.extend(f"ROUND(SUM({json_number_expr(field)}), 6) AS [{field}]" for field in metric_fields)
    sql = (
        f"SELECT {', '.join(cols)} "
        f"FROM {config['table']}"
        f"{where_sql} "
        f"GROUP BY {group_expr} "
        "ORDER BY count DESC "
        "LIMIT ?"
    )
    rows = connection.execute(sql, [*params, max(1, min(int(limit), 200))]).fetchall()
    return {
        "target": target,
        "operation": "group",
        "filters": filters or {},
        "group_by": group_field,
        "metrics": metric_fields,
        "groups": rows_to_dicts(rows),
        "group_count": len(rows),
        "sql": sql,
    }


# Category 4: field exploration. Use this when the model needs to know which
# values exist in a field before selecting a precise filter.
def distinct_values(
    connection: sqlite3.Connection,
    *,
    target: str,
    field: str,
    filters: dict[str, Any] | None,
    limit: int,
) -> dict[str, Any]:
    config = require_target(target)
    group_field = validate_group_field(connection, target, field)
    where_sql, params = build_where(target, filters)
    value_expr = json_text_expr(group_field)
    non_empty = f"{value_expr} != ''"
    where_sql = (where_sql + " AND " if where_sql else " WHERE ") + non_empty
    sql = (
        f"SELECT {value_expr} AS value, COUNT(*) AS count "
        f"FROM {config['table']}"
        f"{where_sql} "
        f"GROUP BY {value_expr} "
        "ORDER BY count DESC, value ASC "
        "LIMIT ?"
    )
    rows = connection.execute(sql, [*params, max(1, min(int(limit), 200))]).fetchall()
    return {
        "target": target,
        "operation": "distinct",
        "filters": filters or {},
        "field": group_field,
        "values": rows_to_dicts(rows),
        "value_count": len(rows),
        "sql": sql,
    }


# Category 5: rankings. Use this for Top/Bottom questions; the metric is kept
# explicit and validated against numeric fields.
def rank_records(
    connection: sqlite3.Connection,
    *,
    target: str,
    filters: dict[str, Any] | None,
    metric: str,
    direction: str,
    fields: list[str] | None,
    limit: int,
) -> dict[str, Any]:
    config = require_target(target)
    metric_field = validate_numeric_fields(connection, target, [metric])[0]
    selected_fields = validate_fields(connection, target, fields)
    if metric_field not in selected_fields:
        selected_fields = [*selected_fields, metric_field]
    order = "ASC" if str(direction).lower() in {"asc", "bottom", "lowest", "min"} else "DESC"
    where_sql, params = build_where(target, filters)
    metric_expr = json_number_expr(metric_field)
    sql = (
        f"SELECT {select_sql(target, selected_fields)}, ROUND({metric_expr}, 6) AS metric_value "
        f"FROM {config['table']}"
        f"{where_sql} "
        f"ORDER BY metric_value {order}, {config['id_col']} ASC "
        "LIMIT ?"
    )
    rows = connection.execute(sql, [*params, max(1, min(int(limit), 200))]).fetchall()
    return {
        "target": target,
        "operation": "rank",
        "filters": filters or {},
        "metric": metric_field,
        "direction": "asc" if order == "ASC" else "desc",
        "fields": selected_fields,
        "records": rows_to_dicts(rows),
        "record_count": len(rows),
        "sql": sql,
    }


# Category 6: multi-metric summaries. Use this for compact dashboards where the
# user asks for totals, averages, extremes, and counts together.
def summarize_records(
    connection: sqlite3.Connection,
    *,
    target: str,
    filters: dict[str, Any] | None,
    metrics: list[str] | None,
) -> dict[str, Any]:
    config = require_target(target)
    requested_metrics = metrics or DEFAULT_SUMMARY_METRICS[target]
    available = set(headers_for(connection, target))
    metric_fields = validate_numeric_fields(
        connection,
        target,
        [field for field in requested_metrics if field in available],
    )
    where_sql, params = build_where(target, filters)
    cols = ["COUNT(*) AS count"]
    for field in metric_fields:
        number = json_number_expr(field)
        cols.extend(
            [
                f"ROUND(SUM({number}), 6) AS [{field}__sum]",
                f"ROUND(AVG({number}), 6) AS [{field}__avg]",
                f"ROUND(MIN({number}), 6) AS [{field}__min]",
                f"ROUND(MAX({number}), 6) AS [{field}__max]",
            ]
        )
    sql = f"SELECT {', '.join(cols)} FROM {config['table']}{where_sql}"
    row = dict(connection.execute(sql, params).fetchone())
    metrics_summary = {
        field: {
            "sum": row.get(f"{field}__sum"),
            "avg": row.get(f"{field}__avg"),
            "min": row.get(f"{field}__min"),
            "max": row.get(f"{field}__max"),
        }
        for field in metric_fields
    }
    return {
        "target": target,
        "operation": "summary",
        "filters": filters or {},
        "metrics": metric_fields,
        "count": int(row["count"]),
        "summary": metrics_summary,
        "sql": sql,
    }


def advanced_query(
    connection: sqlite3.Connection,
    *,
    target: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    config = require_target(target)
    mode = str(params.get("mode") or "records")
    filters = params.get("filters") or {}
    conditions = params.get("conditions") or []
    comparisons = params.get("comparisons") or []
    derived = params.get("derived") or []
    where_sql, sql_params = build_advanced_where(connection, target, filters, conditions, comparisons, derived)

    if mode == "count":
        sql = f"SELECT COUNT(*) AS count FROM {config['table']}{where_sql}"
        row = connection.execute(sql, sql_params).fetchone()
        return {
            "target": target,
            "operation": "advanced_count",
            "filters": filters,
            "conditions": conditions,
            "comparisons": comparisons,
            "derived": derived,
            "count": int(row["count"]),
            "sql": sql,
        }

    if mode == "group":
        group_field = validate_group_field(connection, target, require_param(params, "group_by"))
        metric_fields = validate_numeric_fields(connection, target, params.get("metrics") or [])
        group_expr = json_value_expr(group_field)
        cols = [f"{group_expr} AS [{group_field}]", "COUNT(*) AS count"]
        cols.extend(f"ROUND(SUM({json_number_expr(field)}), 6) AS [{field}]" for field in metric_fields)
        sql = (
            f"SELECT {', '.join(cols)} FROM {config['table']}"
            f"{where_sql} GROUP BY {group_expr} ORDER BY count DESC LIMIT ?"
        )
        rows = connection.execute(sql, [*sql_params, max(1, min(int(params.get("limit", 50)), 200))]).fetchall()
        return {
            "target": target,
            "operation": "advanced_group",
            "filters": filters,
            "conditions": conditions,
            "comparisons": comparisons,
            "derived": derived,
            "group_by": group_field,
            "metrics": metric_fields,
            "groups": rows_to_dicts(rows),
            "group_count": len(rows),
            "sql": sql,
        }

    if mode == "rank":
        metric_field = validate_numeric_fields(connection, target, [require_param(params, "metric")])[0]
        selected_fields = validate_fields(connection, target, params.get("fields"))
        if metric_field not in selected_fields:
            selected_fields = [*selected_fields, metric_field]
        order = "ASC" if str(params.get("direction", "desc")).lower() in {"asc", "bottom", "lowest", "min"} else "DESC"
        metric_expr = json_number_expr(metric_field)
        sql = (
            f"SELECT {select_sql(target, selected_fields)}, ROUND({metric_expr}, 6) AS metric_value "
            f"FROM {config['table']}{where_sql} "
            f"ORDER BY metric_value {order}, {config['id_col']} ASC LIMIT ?"
        )
        rows = connection.execute(sql, [*sql_params, max(1, min(int(params.get("limit", 20)), 200))]).fetchall()
        return {
            "target": target,
            "operation": "advanced_rank",
            "filters": filters,
            "conditions": conditions,
            "comparisons": comparisons,
            "derived": derived,
            "metric": metric_field,
            "direction": "asc" if order == "ASC" else "desc",
            "fields": selected_fields,
            "records": rows_to_dicts(rows),
            "record_count": len(rows),
            "sql": sql,
        }

    if mode == "summary":
        requested_metrics = params.get("metrics") or DEFAULT_SUMMARY_METRICS[target]
        metric_fields = validate_numeric_fields(connection, target, requested_metrics)
        cols = ["COUNT(*) AS count"]
        for field in metric_fields:
            number = json_number_expr(field)
            cols.extend(
                [
                    f"ROUND(SUM({number}), 6) AS [{field}__sum]",
                    f"ROUND(AVG({number}), 6) AS [{field}__avg]",
                    f"ROUND(MIN({number}), 6) AS [{field}__min]",
                    f"ROUND(MAX({number}), 6) AS [{field}__max]",
                ]
            )
        sql = f"SELECT {', '.join(cols)} FROM {config['table']}{where_sql}"
        row = dict(connection.execute(sql, sql_params).fetchone())
        summary = {
            field: {
                "sum": row.get(f"{field}__sum"),
                "avg": row.get(f"{field}__avg"),
                "min": row.get(f"{field}__min"),
                "max": row.get(f"{field}__max"),
            }
            for field in metric_fields
        }
        return {
            "target": target,
            "operation": "advanced_summary",
            "filters": filters,
            "conditions": conditions,
            "comparisons": comparisons,
            "derived": derived,
            "metrics": metric_fields,
            "count": int(row["count"]),
            "summary": summary,
            "sql": sql,
        }

    selected_fields = validate_fields(connection, target, params.get("fields"))
    sql = (
        f"SELECT {select_sql(target, selected_fields)} FROM {config['table']}"
        f"{where_sql} ORDER BY {config['id_col']} ASC LIMIT ?"
    )
    rows = connection.execute(sql, [*sql_params, max(1, min(int(params.get("limit", 50)), 200))]).fetchall()
    return {
        "target": target,
        "operation": "advanced_records",
        "filters": filters,
        "conditions": conditions,
        "comparisons": comparisons,
        "derived": derived,
        "fields": selected_fields,
        "records": rows_to_dicts(rows),
        "record_count": len(rows),
        "sql": sql,
    }


def duplicate_groups(
    connection: sqlite3.Connection,
    *,
    params: dict[str, Any],
) -> dict[str, Any]:
    config = require_target("project")
    key_field = validate_group_field(connection, "project", str(params.get("key_field") or "除重用"))
    fields = [validate_group_field(connection, "project", field) for field in params.get("inconsistency_fields") or []]
    where_sql, sql_params = build_advanced_where(
        connection,
        "project",
        params.get("filters") or {},
        params.get("conditions") or [],
        params.get("comparisons") or [],
        params.get("derived") or [],
    )
    key_expr = json_text_expr(key_field)
    cols = [f"{key_expr} AS project_key", "COUNT(*) AS row_count"]
    cols.extend(f"COUNT(DISTINCT {json_text_expr(field)}) AS [{field}__distinct_count]" for field in fields)
    having = ["COUNT(*) > 1", f"{key_expr} != ''"]
    having.extend(f"COUNT(DISTINCT {json_text_expr(field)}) > 1" for field in fields if params.get("only_inconsistent"))
    sql = (
        f"SELECT {', '.join(cols)} FROM {config['table']}"
        f"{where_sql} GROUP BY {key_expr} HAVING {' AND '.join(having)} "
        "ORDER BY row_count DESC, project_key ASC LIMIT ?"
    )
    rows = connection.execute(sql, [*sql_params, max(1, min(int(params.get("limit", 50)), 200))]).fetchall()
    return {
        "target": "project",
        "operation": "duplicate_groups",
        "key_field": key_field,
        "inconsistency_fields": fields,
        "groups": rows_to_dicts(rows),
        "group_count": len(rows),
        "sql": sql,
    }


def joined_project_fund_records(connection: sqlite3.Connection, *, params: dict[str, Any]) -> dict[str, Any]:
    project = require_target("project")
    fund = require_target("fund")
    project_fields = validate_fields(connection, "project", params.get("project_fields") or TARGETS["project"]["default_fields"])
    fund_fields = validate_fields(connection, "fund", params.get("fund_fields") or ["基金名称", "状态", "所处阶段", "基金到期日", "成立日（投资期开始日）"])
    project_where, project_params = build_advanced_where(
        connection,
        "project",
        params.get("project_filters") or {},
        params.get("project_conditions") or [],
        params.get("project_comparisons") or [],
        params.get("project_derived") or [],
    )
    fund_where, fund_params = build_advanced_where(
        connection,
        "fund",
        params.get("fund_filters") or {},
        params.get("fund_conditions") or [],
        params.get("fund_comparisons") or [],
        params.get("fund_derived") or [],
    )
    project_cols = [
        f"p.{project['id_col']} AS project_record_id",
        "p.source_row AS project_source_row",
    ]
    project_cols.extend(f"json_extract(p.values_json, '{json_path(field)}') AS [project.{field}]" for field in project_fields)
    fund_cols = [
        f"f.{fund['id_col']} AS fund_record_id",
        "f.source_row AS fund_source_row",
    ]
    fund_cols.extend(f"json_extract(f.values_json, '{json_path(field)}') AS [fund.{field}]" for field in fund_fields)
    project_join_name = f"LOWER(REPLACE(REPLACE(REPLACE(COALESCE(CAST(json_extract(p.values_json, '{json_path('基金名称')}') AS TEXT), ''), ' ', ''), CHAR(10), ''), CHAR(13), ''))"
    fund_join_name = f"LOWER(REPLACE(REPLACE(REPLACE(COALESCE(CAST(json_extract(f.values_json, '{json_path('基金名称')}') AS TEXT), ''), ' ', ''), CHAR(10), ''), CHAR(13), ''))"
    where_parts = []
    params_all: list[Any] = []
    if project_where:
        where_parts.append(project_where.replace(" WHERE ", "", 1).replace("values_json", "p.values_json"))
        params_all.extend(project_params)
    if fund_where:
        where_parts.append(fund_where.replace(" WHERE ", "", 1).replace("values_json", "f.values_json"))
        params_all.extend(fund_params)
    where_sql = " WHERE " + " AND ".join(f"({item})" for item in where_parts) if where_parts else ""
    sql = (
        f"SELECT {', '.join(project_cols + fund_cols)} "
        f"FROM {project['table']} p JOIN {fund['table']} f ON {project_join_name} = {fund_join_name}"
        f"{where_sql} ORDER BY p.{project['id_col']} ASC LIMIT ?"
    )
    rows = connection.execute(sql, [*params_all, max(1, min(int(params.get("limit", 50)), 200))]).fetchall()
    return {
        "target": "project_fund_join",
        "operation": "joined_records",
        "project_fields": project_fields,
        "fund_fields": fund_fields,
        "records": rows_to_dicts(rows),
        "record_count": len(rows),
        "sql": sql,
    }


# Public tool implementations. These thin wrappers are the only functions an
# LLM-facing layer should call; they validate params and delegate to SQL helpers.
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


def require_param(params: dict[str, Any], key: str) -> str:
    value = params.get(key)
    if value in (None, ""):
        raise ValueError(f"Missing required parameter: {key}")
    return str(value)


def require_list_param(params: dict[str, Any], key: str) -> list[str]:
    value = params.get(key)
    if not isinstance(value, list) or not value:
        raise ValueError(f"Missing required list parameter: {key}")
    return [str(item) for item in value]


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


def main() -> None:
    parser = argparse.ArgumentParser(description="SQLite fact/calculation tools for wuxijob fund data.")
    parser.add_argument("question", nargs="*", help="兼容入口：不解析文本，只返回工具选择说明")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite database path")
    parser.add_argument("--list-tools", action="store_true", help="输出可供 LLM 选择的工具说明")
    parser.add_argument("--tool", help="工具名，例如 find_fund_exact/count_projects/sum_projects")
    parser.add_argument("--params", default="{}", help="工具参数 JSON")
    args = parser.parse_args()

    if args.list_tools:
        print(json.dumps(tool_schema(), ensure_ascii=False, indent=2))
        return

    if args.tool:
        params = json.loads(args.params)
        result = safe_call_tool(args.tool, params, Path(args.db))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    question = " ".join(args.question).strip()
    if question:
        print(json.dumps(legacy_question_response(question), ensure_ascii=False, indent=2))
        return

    raise SystemExit("请使用 --list-tools 或 --tool/--params。")


if __name__ == "__main__":
    main()
