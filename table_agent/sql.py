from __future__ import annotations

import json
import sqlite3
from typing import Any

from .config import NUMERIC_FIELDS, TARGETS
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



