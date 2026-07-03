# WeCom Pipeline Integration

This document summarizes the first runnable integration slice:

1. Accept a WeCom-style inbound payload.
2. Normalize and dispatch it to a route.
3. For `table_qa`, choose a table tool, execute it against the read-only SQLite database, and render a markdown reply command.
4. Optionally pass the prepared command to a sender implementation.

## Main Entry Points

`wecom_bot_mvp.process_callback(payload)` runs the local inbound pipeline and returns a JSON-safe response:

- `message`: normalized WeCom message fields.
- `dispatch`: selected route and routing parameters.
- `reply`: command payload ready for WeCom long-connection sending.
- `table_qa`: present only when the route is `table_qa`; includes the selected tool, parameters, result, and markdown.

`wecom_bot_mvp.process_callback_with_sender(payload, sender)` runs the same pipeline and then calls `sender.send(command)` when a reply should be sent.

## Sender Abstraction

`wecom_bot_mvp.sender.CommandSender` is the minimal interface needed by future WebSocket code:

```python
def send(self, command: dict) -> SendResult:
    ...
```

Current implementations:

- `FakeSender`: records commands in memory for smoke tests.
- `NoopSender`: acknowledges commands without network I/O.

A production WebSocket sender should keep the same interface and only replace the transport behavior.

## Table QA Flow

`wecom_bot_mvp.table_qa.plan_table_tool(question)` is a deterministic mock of the future LLM function-selection step. It returns:

- `tool`: one registered `table_agent` tool name.
- `params`: validated-style parameters for that tool.
- `confidence`: a planning confidence score.
- `rationale`: a short explanation of the selected query shape.

`wecom_bot_mvp.table_qa.run_table_qa(question)` executes:

```text
question -> ToolPlan -> table_agent.safe_call_tool(tool, params) -> markdown
```

The function always returns a `TableQaResult` with markdown. If the tool call fails, the markdown contains the safe error envelope instead of raising to the WeCom layer.

## Local Test Commands

```powershell
python -m unittest discover -s tests -p "*test.py"
python -m unittest discover -s tests -p "*smoke*.py"
python -m wecom_bot_mvp.cli --input samples\wecom_table_question.json --pretty
```

The HTTP smoke test also exercises:

```text
GET /process?payload=<url-encoded-json>
POST /process
```

## Current Boundary

This slice is ready for local inbound and outbound-command testing. It does not yet open a real WeCom WebSocket connection. The next transport step is to implement a production `CommandSender` that sends the command generated under `reply.command`.
