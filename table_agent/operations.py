from __future__ import annotations

import sqlite3
from typing import Any

from .conditions import build_advanced_where, build_where, equals_clause
from .config import DEFAULT_SUMMARY_METRICS, TARGETS
from .params import require_param
from .sql import headers_for, json_number_expr, json_path, json_text_expr, json_value_expr, require_target, select_sql, validate_fields, validate_group_field, validate_numeric_fields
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



