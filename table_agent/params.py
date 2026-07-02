from __future__ import annotations

from typing import Any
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

