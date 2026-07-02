from __future__ import annotations

import sqlite3
from typing import Any

from .config import FILTER_FIELDS, KEY_INDUSTRIES
from .sql import compact_text, json_number_expr, json_text_expr, normalize_sql_expr, validate_group_field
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

