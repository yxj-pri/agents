# LLM Tool Calling Guide

本文档面向 DS/LLM，用来把用户自然语言问题稳定转换成 `table_agent` 的 `tool + params`。模型不应该生成 SQL，也不应该直接猜数据库字段；它只选择工具并生成结构化参数。

## Output Contract

LLM 应输出一个 JSON 对象：

```json
{
  "tool": "advanced_project_query",
  "params": {
    "mode": "count",
    "derived": ["listed", "has_remaining_principal"]
  },
  "answer_plan": "Use count as the final answer. Mention the listed and remaining-principal口径."
}
```

后端调用：

```python
from table_agent import safe_call_tool

result = safe_call_tool(tool, params)
```

LLM 最终回答时只使用 `result` 中的数据，不编造缺失字段。

## Tool Selection Rule

| 用户意图 | 首选工具 |
|---|---|
| 不确定字段、需要看字段列表 | `get_schema` |
| 查某个基金/项目的事实 | `find_fund_exact`, `find_project_exact` |
| 名称不完整、简称、片段 | `search_funds`, `search_projects` |
| 列明细 | `filter_funds`, `filter_projects` |
| 数量 | `count_funds`, `count_projects` |
| 合计金额 | `sum_funds`, `sum_projects` |
| 分组统计 | `group_funds`, `group_projects` |
| 枚举有哪些状态/行业/地区 | `distinct_fund_values`, `distinct_project_values` |
| Top N / 最高 / 最低 | `rank_funds`, `rank_projects` |
| 整体概览 / 多指标摘要 | `summarize_funds`, `summarize_projects` |
| 复杂条件、字段间比较、派生口径 | `advanced_project_query`, `advanced_fund_query` |
| 同一项目、多基金、去重、字段不一致 | `duplicate_project_groups` |
| 项目问题叠加基金状态/到期/成立日期 | `project_fund_join_query` |

## Escalation Rule

优先用简单工具。只有出现以下词义时升级到高级工具：

- 并且、但是、同时、剔除、仍有、为空、不为空
- 超过、低于、大于、小于、等于、不等于
- A 字段大于 B 字段，例如“剩余估值大于剩余本金”
- 已上市且未完全退出、浮亏、负 IRR、无锡且重点行业
- 基金进入退出期后仍有项目、基金到期后仍有剩余本金

## Common Fields

### Project

| 概念 | 字段 |
|---|---|
| 项目名 | `项目名称`, `除重用` |
| 基金 | `基金名称`, `母基金名称` |
| 金额 | `投资金额`, `退出金额`, `其中，退出本金`, `剩余在投本金`, `剩余在投项目估值`, `浮盈浮亏`, `2026投资金额` |
| 绩效 | `IRR`, `moic` |
| 时间 | `投资时间`, `退出时间` |
| 行业 | `465行业`, `十大行业`, `细分赛道` |
| 地区 | `工商注册地`, `是否无锡`, `具体无锡地区` |
| 状态 | `目前阶段`, `是否上市`, `是否投后上市` |

### Fund

| 概念 | 字段 |
|---|---|
| 基金名 | `基金名称`, `基金编号` |
| 管理 | `实际管理`, `母基金`, `基金分类` |
| 分类 | `分类① （自主/合作）`, `分类③ （政府性/市场化）`, `分类④ （业务结构）`, `类型` |
| 阶段状态 | `所处阶段`, `状态` |
| 日期 | `成立日（投资期开始日）`, `基金备案日期`, `基金退出期，开始日`, `基金到期日` |
| 金额 | `基金初始认缴-5月`, `基金初始实缴-5月`, `基金最新估值`, `本年回笼 【2026年】` |
| 绩效 | `MOIC`, `DPI`, `TVPI`, `IRR` 相关字段 |

## Derived Conditions

### Project Derived

| derived | 含义 |
|---|---|
| `listed` | 已上市或投后上市。 |
| `pre_listed` | 投资前/字段上已上市。 |
| `post_listed` | 投后上市。 |
| `exited` | 阶段含退出或退出金额/退出本金大于 0。 |
| `fully_exited` | 完全退出或剩余本金为 0。 |
| `not_fully_exited` | 未完全退出。 |
| `has_remaining_principal` | 剩余在投本金大于 0。 |
| `no_remaining_principal` | 剩余在投本金等于 0。 |
| `float_loss` | 浮盈浮亏小于 0。 |
| `float_gain` | 浮盈浮亏大于 0。 |
| `negative_irr` | IRR 小于 0。 |
| `wuxi` | `是否无锡` 为是，或注册地/具体无锡地区含无锡。 |
| `non_wuxi` | 非无锡。 |
| `missing_valuation` | 剩余估值为空。 |
| `key_industry` | 默认重点行业列表。正式口径需业务确认。 |

### Fund Derived

| derived | 含义 |
|---|---|
| `active` | 排除已退出、已清算、已注销。 |
| `inactive` | 状态为已退出、已清算、已注销。 |
| `exit_phase` | 所处阶段包含退出期。 |
| `missing_due_date` | 基金到期日为空。 |
| `has_investment` | 累计投资个数大于 0。 |
| `low_paid_in_ratio` | 实缴/认缴低于 20%。 |

## Advanced Query Params

```json
{
  "mode": "records | count | group | rank | summary",
  "filters": {"industry": "集成电路", "wuxi": true},
  "derived": ["listed", "has_remaining_principal"],
  "conditions": [
    {"field": "投资金额", "op": "gt", "value": 5000, "type": "number"}
  ],
  "comparisons": [
    {"left": "剩余在投项目估值", "op": "gt", "right": "剩余在投本金", "type": "number"}
  ],
  "fields": ["项目名称", "基金名称", "投资金额"],
  "group_by": "十大行业",
  "metrics": ["投资金额"],
  "metric": "投资金额",
  "direction": "desc",
  "limit": 20
}
```

Operators:

| type | op |
|---|---|
| `number` | `gt`, `gte`, `lt`, `lte`, `eq`, `neq` |
| `text` | `contains`, `not_contains`, `eq`, `neq`, `empty`, `not_empty`, `in` |
| `date` | `gt`, `gte`, `lt`, `lte`, `eq`, `neq`, `year_eq`, `year_gte`, `year_lte` |

## Mapping Examples

### 已上市项目中，还有剩余在投本金的有几个？

```json
{
  "tool": "advanced_project_query",
  "params": {
    "mode": "count",
    "derived": ["listed", "has_remaining_principal"]
  }
}
```

### 投资金额超过 1 亿元并且注册地在无锡的项目有几个？

当前金额单位按库内口径使用，若库内单位是万元，则 1 亿元 = 10000。

```json
{
  "tool": "advanced_project_query",
  "params": {
    "mode": "count",
    "derived": ["wuxi"],
    "conditions": [
      {"field": "投资金额", "op": "gt", "value": 10000, "type": "number"}
    ]
  }
}
```

### 已上市项目中，剩余估值大于剩余本金的有几个？

```json
{
  "tool": "advanced_project_query",
  "params": {
    "mode": "count",
    "derived": ["listed"],
    "comparisons": [
      {"left": "剩余在投项目估值", "op": "gt", "right": "剩余在投本金", "type": "number"}
    ]
  }
}
```

### 同一个项目被多个基金投资的有哪些？

```json
{
  "tool": "duplicate_project_groups",
  "params": {
    "key_field": "除重用",
    "inconsistency_fields": ["基金名称"],
    "limit": 50
  }
}
```

### 基金进入退出期后仍有剩余本金项目有哪些？

```json
{
  "tool": "project_fund_join_query",
  "params": {
    "project_derived": ["has_remaining_principal"],
    "fund_derived": ["exit_phase"],
    "project_fields": ["项目名称", "基金名称", "目前阶段", "剩余在投本金"],
    "fund_fields": ["基金名称", "所处阶段", "基金到期日"],
    "limit": 50
  }
}
```

## Multi-Turn Questions

函数层不保存会话。多轮追问必须由机器人层保存上一轮：

```json
{
  "last_tool": "advanced_project_query",
  "last_params": {"derived": ["post_listed"]},
  "last_result_ids": [1, 2, 3]
}
```

如果用户说“刚才那些里面，只看无锡项目”，优先复用上一轮 `params`，追加 `derived:["wuxi"]` 或 `filters`。

## Missing Field Policy

遇到以下问题不要硬答：

| 问题 | 原因 |
|---|---|
| 退市项目 | 当前无结构化退市字段。 |
| 投资后 N 年内上市 | 当前无结构化上市日期。 |
| 按回款时间统计 | 当前无独立回款时间字段。 |
| 本月比上月项目投资金额 | 项目表无月度投资金额字段。 |
| 出资时间 vs 首次投资时间 | 当前字段不足以稳定区分。 |

标准回答：

```text
当前库里没有【字段名】字段，不能可靠回答这个问题。可以先按【可用替代字段】做近似统计，但需要你确认口径。
```

## Final Answer Rules

- 回答时说明口径，例如“已上市按 `listed`，无锡按 `是否无锡/注册地/具体无锡地区` 综合判断”。
- 如果结果来自 `safe_call_tool` 且 `ok:false`，先说明无法查询，再给错误原因。
- 如果返回空列表，回答“按当前口径未查到”，不要说数据库一定不存在。
- 不展示 SQL 给普通用户，除非用户要求审计。
- 金额单位沿用数据库字段口径；如需亿元/万元换算，先说明换算。

