# Test Plan

This project now has three test layers.

## Smoke Tests

Smoke tests verify that the WeCom MVP pipeline, HTTP API adapter, and table-agent core paths still run.

```powershell
python -m unittest discover -s tests -p "*smoke*.py"
python -m unittest discover -s tests -p "*test.py"
```

## Tool Invocation Tests

`tests/tool_invocation_test.py` verifies every registered `table_agent` tool has a minimal valid invocation case and returns a safe envelope.

```powershell
python -m unittest tests.tool_invocation_test
```

## Target Question Tests

`tests/target_question_test.py` maps representative management-style questions to concrete tool calls and validates that each result contains the data shape needed for an answer.

```powershell
python -m unittest tests.target_question_test
```

The target-question tests do not attempt natural-language parsing. They validate the backend contract after an LLM has selected a tool and produced structured params.
