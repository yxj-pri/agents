# Table Agent Package

This package exposes the SQLite fact and calculation tools used by the WeCom bot MVP.

## Public Imports

Use `table_agent` for new code:

```python
from table_agent import safe_call_tool, tool_schema
```

The root `agent.py` file remains as a compatibility wrapper for existing commands and imports.

## Runtime Entrypoints

```powershell
python -m table_agent --list-tools
python -B agent.py --list-tools
```

Both commands call the same implementation.

## Current Layout

| File | Purpose |
|---|---|
| `__init__.py` | Curated public API for callers and tests. |
| `__main__.py` | `python -m table_agent` CLI entrypoint. |
| `core.py` | Current implementation module for schema config, SQL helpers, query operations, tool registry, safe calls, and CLI. |

## Refactor Boundary

This is a low-risk package refactor. It keeps the SQL behavior unchanged while making the call surface easier to find. A later deeper split can move `core.py` sections into `config.py`, `sql.py`, `conditions.py`, `operations.py`, and `registry.py` once the package API is stable.

