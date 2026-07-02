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
| `config.py` | Target metadata, field vocabularies, tool descriptions, default metrics, and `QueryContext`. |
| `db.py` | SQLite connection helper. |
| `sql.py` | JSON field SQL expressions, field validation, and SELECT helpers. |
| `conditions.py` | Simple filters, advanced conditions, field comparisons, and derived business predicates. |
| `operations.py` | Record lookup, count, sum, group, distinct, rank, summary, duplicate checks, and project-fund joins. |
| `params.py` | Required parameter validation helpers. |
| `tools.py` | Public tool functions, `TOOLS` registry, schema output, safe calls, and legacy question response. |
| `cli.py` | Shared CLI implementation. |
| `core.py` | Compatibility re-export for older imports. |

## Refactor Boundary

This refactor keeps the SQL behavior unchanged while making the call surface easier to find. New code should import from `table_agent`; older code can still import from `agent.py` or `table_agent.core`.
