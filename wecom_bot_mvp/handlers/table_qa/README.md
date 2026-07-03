# Table QA Handler

The runnable integration now lives in `wecom_bot_mvp.table_qa`.

Current flow:

```text
question -> deterministic ToolPlan -> table_agent.safe_call_tool -> markdown
```

The deterministic planner is intentionally small. It is a local stand-in for the future DS/LLM function-selection step, so the WeCom pipeline can already test inbound payloads, table-tool execution, reply command generation, and sender abstraction without opening a production WebSocket connection.
