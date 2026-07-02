from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import DEFAULT_DB_PATH
from .tools import legacy_question_response, safe_call_tool, tool_schema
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



