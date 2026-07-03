# wuxijob table agent

这个目录现在放的是“事实和计算工具箱”，不是自然语言理解器。

## 企业微信长连接 MVP

本目录新增了一个最小可行版本的企业微信消息处理骨架，范围限定在：

`收到企微回调 JSON -> 归一化消息参数 -> 分派任务 -> 表格问答工具调用 -> 生成待回传 command`

它不负责真实 WebSocket 连接；当前提供 `FakeSender`/`NoopSender`，用于测试未来发送层要接收的 command。

运行样例：

```powershell
python -m wecom_bot_mvp.cli --input samples/wecom_text_message.json --pretty
python -m wecom_bot_mvp.cli --input samples/wecom_table_question.json --pretty
```

本地 API 模拟：

```powershell
python -m wecom_bot_mvp.api --host 127.0.0.1 --port 8765
```

接口：

- `GET /health`
- `POST /process`：JSON body 为企微回调 payload
- `GET /process?payload=...`：URL 编码后的企微回调 payload

Smoke test：

```powershell
python -m unittest discover -s tests -p "*smoke*.py"
```

架构说明见：

`docs/wecom_mvp_architecture.md`

企微入站、表格问答、sender 集成说明见：

`docs/wecom_pipeline_integration.md`

函数总览见：

`docs/function_reference.md`

查询覆盖分析和 100 个常见问题模拟见：

`docs/query_coverage_analysis.md`

200 个复杂问题覆盖审计见：

`docs/two_hundred_question_coverage.md`

测试计划见：

`docs/test_plan.md`

本地数据库访问说明见：

`docs/database_access.md`

LLM/DS 函数调用指引见：

`docs/llm_tool_calling_guide.md`

数据源：

`..\fund_local_demo\instance\funddatabase_demo.sqlite`

Excel 到 SQLite 的导入逻辑仍在 `..\fund_local_demo\scripts` 里。

## 设计边界

推荐流程：

1. 企业微信或前端收到用户问题。
2. 大模型判断应该调用哪个工具，并生成结构化 `params`。
3. `table_agent` 只执行 SQLite 查询、筛选、统计和求和；`agent.py` 保留为兼容入口。
4. 大模型拿工具返回的 `records`、`count`、`totals`、`groups` 汇总表达。

也就是说：

- 大模型负责：文本理解、对象消歧、函数选择、最终表达。
- Python 负责：事实查找、筛选、计数、求和、分组统计。

## 查看工具

```powershell
python -B agent.py --list-tools
```

新代码也可以直接使用包入口：

```powershell
python -m table_agent --list-tools
```

## 精确信息查找

基金精确查找，适合已经知道完整基金名：

```powershell
python -B agent.py --tool find_fund_exact --params '{"name":"无锡云林产业发展投资基金（有限合伙）","fields":["基金名称","状态","基金初始认缴-5月","基金初始实缴-5月"]}'
```

项目精确查找，适合已经知道完整项目名；如同一项目被多只基金投资，可加 `fund_name` 缩小：

```powershell
python -B agent.py --tool find_project_exact --params '{"name":"江苏隆达超合金股份有限公司","fund_name":"无锡云林产业发展投资基金","fields":["项目名称","基金名称","投资金额","退出金额"]}'
```

## 模糊候选查找

对象名不完整时，让大模型先调用模糊查找做消歧：

```powershell
python -B agent.py --tool search_projects --params '{"keyword":"隆达超合金","fields":["项目名称","基金名称","投资金额","退出金额"],"limit":10}'
```

## 筛选明细

```powershell
python -B agent.py --tool filter_projects --params '{"filters":{"wuxi":true,"listed":true},"fields":["项目名称","基金名称","是否上市","投资金额"],"limit":20}'
```

常用 `filters`：

- 基金：`keyword`、`name`、`manager`、`status`、`stage`、`region`、`industry`、`category`
- 项目：`keyword`、`name`、`fund_name`、`manager`、`status`、`stage`、`region`、`industry`、`listed`、`wuxi`

## 筛选统计

计数：

```powershell
python -B agent.py --tool count_funds --params '{"filters":{"status":"在管"}}'
```

求和：

```powershell
python -B agent.py --tool sum_projects --params '{"filters":{"wuxi":true,"listed":true},"metrics":["投资金额","退出金额"]}'
```

分组：

```powershell
python -B agent.py --tool group_projects --params '{"filters":{"wuxi":true},"group_by":"十大行业","metrics":["投资金额"],"limit":20}'
```

## 给大模型的选择规则

- 用户给完整基金/项目名：优先 `find_fund_exact` 或 `find_project_exact`。
- 用户给简称、片段、公司简称：先 `search_funds` 或 `search_projects`，多命中时向用户澄清。
- 用户问“有哪些/列出/明细”：用 `filter_funds` 或 `filter_projects`。
- 用户问“多少只/几个/数量”：用 `count_funds` 或 `count_projects`。
- 用户问“合计/总额/总投资/总退出”：用 `sum_funds` 或 `sum_projects`。
- 用户问“按行业/管理人/阶段分类”：用 `group_funds` 或 `group_projects`。

工具返回的 `sql` 用于审计和调试，不建议直接展示给普通用户。

## 企业微信智能机器人文件结论

企业微信公开开发者文档能确认：群机器人消息推送支持 `file` 消息，文件需先通过 `webhook/upload_media?key=KEY&type=file` 上传得到 `media_id`，再用 `msgtype=file` 发送。这是“发文件附件”，不是让机器人理解数据库文件。

智能机器人公开文档主要描述接收消息、主动回复、长连接/API 模式等消息协议，没有看到 SQLite、Access、`.db`、`.sqlite` 这类数据库文件作为知识库上传并解析的说明。

因此对查表 agent 更稳的方案是：数据库留在服务端或本地，企业微信机器人只接收问题，后端调用本工具箱查询 SQLite，再返回摘要、明细或导出的 xlsx/csv 附件。

参考：

- 企业微信开发者中心，消息推送配置说明：`https://developer.work.weixin.qq.com/document/path/91770`
- 企业微信开发者中心，智能机器人接收消息：`https://developer.work.weixin.qq.com/document/path/100719`
- 企业微信开发者中心，智能机器人长连接：`https://developer.work.weixin.qq.com/document/path/101463`
- 企业微信开发者中心，API 模式机器人文档使用说明：`https://developer.work.weixin.qq.com/document/path/101468`
