# Function Reference

本文档汇总当前仓库中的主要功能函数、数据模型和入口。它面向后续开发者，用来快速判断“应该从哪里接入、改哪里、测试哪里”。

## WeCom Bot MVP

### `wecom_bot_mvp.processor`

| 函数 | 职责 | 输入 | 输出 |
|---|---|---|---|
| `process_callback(payload)` | 企业微信 MVP 主入口，串联解析、归一化、分派和回复构造。 | 原始企微回调 JSON `dict`。 | `{"ok", "message", "dispatch", "reply"}`。 |

典型流程：

1. `parse_callback`
2. `normalize_message`
3. `dispatch_message`
4. `build_reply`

### `wecom_bot_mvp.normalizer`

| 函数 | 职责 | 输入 | 输出 |
|---|---|---|---|
| `require_mapping(value, label)` | 校验输入必须是 JSON object。 | 任意值、字段名。 | `dict`，否则抛 `ValueError`。 |
| `parse_callback(payload)` | 解析长连接外层 envelope。 | 原始 payload。 | `IncomingCallback`。 |
| `pick_first(mapping, *keys)` | 兼容不同字段命名，取第一个非空字段。 | 字典和候选 key。 | 第一个非空值或 `None`。 |
| `normalize_sender(body)` | 提取发送者身份。 | 回调 `body`。 | `Sender`。 |
| `normalize_text(body)` | 提取文本内容。 | 回调 `body`。 | 文本字符串或 `None`。 |
| `normalize_media(body)` | 收集 `image/file/voice/video` 媒体参数。 | 回调 `body`。 | 媒体参数 `dict`。 |
| `normalize_message(callback)` | 将消息/事件统一成内部结构。 | `IncomingCallback`。 | `NormalizedMessage`。 |

### `wecom_bot_mvp.router`

| 函数 | 职责 | 输入 | 输出 |
|---|---|---|---|
| `base_params(message)` | 生成下游任务需要的完整参数包。 | `NormalizedMessage`。 | 参数 `dict`。 |
| `is_table_question(text)` | 用保守关键词判断是否进入表格问答框架。 | 文本或 `None`。 | `bool`。 |
| `dispatch_message(message)` | 按消息类型、事件类型、文本关键词分派任务。 | `NormalizedMessage`。 | `DispatchTask`。 |

当前路由：

| 路由 | 含义 |
|---|---|
| `raw_echo` | 默认文本路径，回传完整原始/归一化参数，便于 DS 后续处理。 |
| `table_qa` | 基金、项目、投资、退出、估值等表格问题占位。 |
| `media_ingest` | 文件、图片、语音、视频处理占位。 |
| `welcome` | 用户进入单聊事件。 |
| `template_card` | 模板卡片交互事件占位。 |
| `feedback` | 用户反馈事件占位。 |
| `connection_notice` | 连接断开事件，不生成回复。 |
| `unsupported` | 未识别消息或事件。 |

### `wecom_bot_mvp.replies`

| 函数 | 职责 | 输入 | 输出 |
|---|---|---|---|
| `new_req_id()` | 生成回复 command 的请求 ID。 | 无。 | UUID 字符串。 |
| `compact_json(value)` | 将参数压缩成 JSON 文本，方便放入 markdown。 | 任意 JSON 可序列化对象。 | JSON 字符串。 |
| `truncate_text(value, max_chars=MAX_MARKDOWN_CHARS)` | 控制 markdown 回复长度。 | 文本、最大长度。 | 截断后的文本。 |
| `markdown_command(message, content)` | 构造普通 markdown 回复 command。 | `NormalizedMessage`、markdown 内容。 | `aibot_respond_msg` command。 |
| `welcome_command(message)` | 构造进入会话欢迎语 command。 | `NormalizedMessage`。 | `aibot_respond_welcome_msg` command。 |
| `render_raw_echo(task)` | 将分派参数渲染为原始参数回显 markdown。 | `DispatchTask`。 | markdown 文本。 |
| `render_placeholder(task)` | 为后续业务占位路由生成结构化 markdown。 | `DispatchTask`。 | markdown 文本。 |
| `build_reply(message, task)` | 将任务转换为待发送 command。 | `NormalizedMessage`、`DispatchTask`。 | `ReplyEnvelope`。 |

### `wecom_bot_mvp.api`

| 类/函数 | 职责 | 输入 | 输出 |
|---|---|---|---|
| `WeComBotRequestHandler` | 本地 HTTP API adapter，用于 smoke test 和未来 API 包装。 | HTTP 请求。 | HTTP JSON 响应。 |
| `do_GET()` | 处理 `GET /health` 和 `GET /process?payload=...`。 | URL 请求。 | JSON 响应。 |
| `do_POST()` | 处理 `POST /process`。 | JSON body。 | JSON 响应。 |
| `process_payload_text(text)` | 解码 JSON 并调用 `process_callback`。 | JSON 字符串。 | HTTP JSON 响应。 |
| `write_json(status, payload)` | 写出 UTF-8 JSON 响应。 | HTTP status、payload。 | 无返回。 |
| `log_message(format, *args)` | 静默 HTTP server 默认日志。 | 日志参数。 | 无返回。 |
| `run_server(host, port)` | 启动本地 HTTP adapter。 | host、port。 | 长运行服务。 |
| `main()` | API CLI 入口。 | 命令行参数。 | 启动服务。 |

### `wecom_bot_mvp.cli`

| 函数 | 职责 | 输入 | 输出 |
|---|---|---|---|
| `load_payload(args)` | 从 `--input` 文件或 stdin 读取 JSON payload。 | argparse 参数。 | payload `dict`。 |
| `main()` | CLI 入口，调用 `process_callback` 并打印 JSON。 | 命令行参数。 | stdout JSON。 |

### `wecom_bot_mvp.models`

| 类型 | 职责 | 关键字段 |
|---|---|---|
| `IncomingCallback` | 原始长连接 envelope 的内部表示。 | `cmd`, `headers`, `body`, `raw` |
| `Sender` | 发送者信息。 | `user_id`, `name`, `alias`, `raw` |
| `NormalizedMessage` | 归一化后的消息/事件。 | `callback_cmd`, `msg_id`, `bot_id`, `chat_id`, `msg_type`, `event_type`, `text`, `media`, `raw_body` |
| `DispatchTask` | 路由后的任务。 | `route`, `reason`, `params` |
| `ReplyEnvelope` | 待发送回复包。 | `should_send`, `command`, `route`, `task` |

## SQLite Table Agent

`table_agent` 是事实查询和计算工具箱。它不做自然语言理解，只执行 LLM 已经选择好的工具和结构化参数。根目录 `agent.py` 现在保留为兼容入口；实际实现已拆到 `table_agent/config.py`、`sql.py`、`conditions.py`、`operations.py`、`tools.py` 和 `cli.py`。

### Connection and SQL Helpers

| 函数 | 职责 |
|---|---|
| `connect(db_path)` | 打开 SQLite，并设置 `sqlite3.Row`。 |
| `compact_text(value)` | 文本归一化，用于模糊/精确匹配。 |
| `json_path(field)` | 为中文字段名生成 SQLite JSON path。 |
| `json_value_expr(field)` | 生成 `json_extract` 表达式。 |
| `json_text_expr(field)` | 生成文本读取表达式。 |
| `json_number_expr(field)` | 生成数值聚合表达式。 |
| `normalize_sql_expr(field)` | 生成 SQL 内文本归一化表达式。 |
| `select_sql(target, fields)` | 生成查询 projection。 |
| `contains_clause(fields, value)` | 生成多字段 `LIKE` 条件。 |
| `equals_clause(fields, value)` | 生成多字段精确匹配条件。 |
| `build_where(target, filters)` | 将结构化 filters 转成 SQL where 和参数。 |
| `rows_to_dicts(rows)` | 将 SQLite row 转成普通 `dict`。 |

### Validation Helpers

| 函数 | 职责 |
|---|---|
| `require_target(target)` | 校验查询对象是 `fund` 或 `project`。 |
| `headers_for(connection, target)` | 读取目标表字段。 |
| `validate_fields(connection, target, fields)` | 校验可查询字段。 |
| `validate_numeric_fields(connection, target, fields)` | 校验可聚合数值字段。 |
| `validate_group_field(connection, target, group_by)` | 校验分组字段。 |
| `require_param(params, key)` | 校验必填字符串参数。 |
| `require_list_param(params, key)` | 校验必填列表参数。 |

### Core Query Functions

| 函数 | 职责 | 典型用途 |
|---|---|---|
| `query_records(...)` | 查明细记录。 | 精确查找、模糊候选、筛选列表。 |
| `count_records(...)` | 统计数量。 | “多少只/几个”。 |
| `sum_records(...)` | 对数值字段求和。 | “合计/总额”。 |
| `group_records(...)` | 分组计数和可选求和。 | “按行业/管理人/阶段分类”。 |

### Public Tool Functions

这些是 LLM-facing 层应该调用的稳定工具函数。

| 工具函数 | 职责 |
|---|---|
| `get_schema(ctx, params)` | 返回可查询对象、字段、数值字段和过滤器。 |
| `find_fund_exact(ctx, params)` | 按基金名称精确查找基金。 |
| `search_funds(ctx, params)` | 按关键词模糊查找基金候选。 |
| `filter_funds(ctx, params)` | 筛选基金明细。 |
| `count_funds(ctx, params)` | 统计基金数量。 |
| `sum_funds(ctx, params)` | 合计基金数值字段。 |
| `group_funds(ctx, params)` | 基金分组统计。 |
| `distinct_fund_values(ctx, params)` | 枚举基金字段的已有取值及数量。 |
| `rank_funds(ctx, params)` | 按基金数值字段做 Top/Bottom 排行。 |
| `summarize_funds(ctx, params)` | 对基金筛选结果做 count、sum、avg、min、max 摘要。 |
| `find_project_exact(ctx, params)` | 按项目名称精确查找项目，可用基金名缩小范围。 |
| `search_projects(ctx, params)` | 按关键词模糊查找项目候选。 |
| `filter_projects(ctx, params)` | 筛选项目明细。 |
| `count_projects(ctx, params)` | 统计项目数量。 |
| `sum_projects(ctx, params)` | 合计项目数值字段。 |
| `group_projects(ctx, params)` | 项目分组统计。 |
| `distinct_project_values(ctx, params)` | 枚举项目字段的已有取值及数量。 |
| `rank_projects(ctx, params)` | 按项目数值字段做 Top/Bottom 排行。 |
| `summarize_projects(ctx, params)` | 对项目筛选结果做 count、sum、avg、min、max 摘要。 |
| `advanced_project_query(ctx, params)` | 项目高级查询，支持派生口径、阈值条件、字段间比较、明细/计数/分组/排行/摘要。 |
| `advanced_fund_query(ctx, params)` | 基金高级查询，支持派生口径、阈值条件、字段间比较、明细/计数/分组/排行/摘要。 |
| `duplicate_project_groups(ctx, params)` | 查同一项目多基金、多投资时间、多字段不一致等重复项目问题。 |
| `project_fund_join_query(ctx, params)` | 项目表按基金名称连接基金表，处理项目和基金状态/日期交叉问题。 |

### Agent Entrypoints

| 函数 | 职责 |
|---|---|
| `tool_schema()` | 输出工具说明和参数示例。 |
| `call_tool(tool, params, db_path=DEFAULT_DB_PATH)` | 根据工具名调用对应 public tool。 |
| `safe_call_tool(tool, params, db_path=DEFAULT_DB_PATH)` | 安全调用工具，成功返回 `ok:true`，异常返回 `ok:false` 和空结果骨架。 |
| `legacy_question_response(question)` | 兼容旧入口，提示需要 LLM 先选工具。 |
| `main()` | `agent.py` 和 `python -m table_agent` 共用的命令行入口。 |

## Tests

| 文件 | 覆盖内容 |
|---|---|
| `tests/smoke_test.py` | 直接调用 `process_callback`，覆盖文本、表格问题、文件、进入会话事件。 |
| `tests/api_smoke_test.py` | 启动本地 HTTP server，覆盖 `GET /health`、`POST /process`、`GET /process?payload=...`。 |
| `tests/agent_tool_smoke_test.py` | 使用真实 SQLite demo 库覆盖字段枚举、排行、摘要和安全错误返回。 |

## Recommended Extension Points

| 要做的事 | 建议接入点 |
|---|---|
| 接真实企业微信 WebSocket | 在外层连接服务中调用 `process_callback`，然后发送 `reply.command`。 |
| 接 DS 或大模型处理普通问题 | 替换或扩展 `raw_echo` route 的 handler。 |
| 接查表问答 | 在 `table_qa` route 下调用 `table_agent.safe_call_tool` 或 `table_agent.call_tool`。 |
| 处理文件/图片/视频 | 在 `media_ingest` route 下补下载、AES 解密、对象存储和解析。 |
| 增加新消息类型 | 先扩展 `normalize_message`，再扩展 `dispatch_message` 和 `build_reply`。 |

## Advanced Query Parameters

`advanced_project_query` 和 `advanced_fund_query` 共享同一套参数：

| 参数 | 含义 |
|---|---|
| `mode` | `records`, `count`, `group`, `rank`, `summary`。 |
| `filters` | 兼容原有 `keyword/manager/status/industry/wuxi/listed` 等简单过滤。 |
| `derived` | 派生口径，例如项目的 `listed`, `post_listed`, `fully_exited`, `has_remaining_principal`, `float_loss`, `wuxi`, `key_industry`；基金的 `active`, `inactive`, `exit_phase`, `missing_due_date`, `has_investment`, `low_paid_in_ratio`。 |
| `conditions` | 单字段条件，例如 `{"field":"投资金额","op":"gt","value":5000,"type":"number"}`。 |
| `comparisons` | 字段间比较，例如 `{"left":"剩余在投项目估值","op":"gt","right":"剩余在投本金","type":"number"}`。 |
| `fields` | `records/rank` 模式返回字段。 |
| `metrics` | `group/summary` 模式数值字段。 |
| `group_by` | `group` 模式分组字段。 |
| `metric` | `rank` 模式排序指标。 |
