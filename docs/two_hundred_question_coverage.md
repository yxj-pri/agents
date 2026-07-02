# Two Hundred Question Coverage Review

本文档基于用户给出的 15 类约 200 个问题，审计现有工具是否能返回相应数据，并把复杂问题收敛到少数高级函数，避免为每个自然语言问题单独造函数。

## Coverage Legend

| 标记 | 含义 |
|---|---|
| Direct | 简单函数即可覆盖，例如 `count_projects`, `sum_projects`, `group_projects`, `rank_projects`。 |
| Advanced | 需要 `advanced_project_query` 或 `advanced_fund_query` 的派生口径、阈值条件、字段间比较。 |
| Duplicate | 需要 `duplicate_project_groups` 做同一项目去重、重复投资、字段不一致检查。 |
| Join | 需要 `project_fund_join_query` 把项目表和基金表按基金名称连接。 |
| Partial | 数据可部分支持，但缺少关键字段或需要人工定义口径。 |
| Not Available | 当前数据库没有可靠字段，不能给出事实型答案。 |

## Minimal Tool Architecture

优先让大模型使用简单函数；只有遇到复杂组合时再升级到高级函数。

| 层级 | 工具 |
|---|---|
| 单对象查找 | `find_fund_exact`, `find_project_exact`, `search_funds`, `search_projects` |
| 简单统计 | `filter_*`, `count_*`, `sum_*`, `group_*`, `distinct_*`, `rank_*`, `summarize_*` |
| 复杂筛选 | `advanced_project_query`, `advanced_fund_query` |
| 重复/去重/冲突 | `duplicate_project_groups` |
| 项目-基金穿透 | `project_fund_join_query` |
| 安全返回 | `safe_call_tool` |

## Category Coverage

| 类别 | 覆盖结论 | 推荐工具 | 说明 |
|---|---|---|---|
| 一、上市、退出、状态交叉类 | Advanced / Partial | `advanced_project_query` | 已上市、投后上市、完全退出、剩余本金、浮亏、IRR 负数、退出金额排行都可覆盖；“退市”缺少独立字段，只能 Partial。 |
| 二、金额、地区、行业组合类 | Advanced | `advanced_project_query` | 金额阈值、无锡/非无锡、行业、MOIC/IRR、字段间比较均可覆盖。 |
| 三、基金、项目穿透统计类 | Duplicate / Join / Partial | `duplicate_project_groups`, `project_fund_join_query` | 同项目多基金、多主体、多时间、字段不一致可覆盖；“母基金实际覆盖”需先确认母基金/子基金口径。 |
| 四、退出、剩余本金、账面价值异常类 | Advanced | `advanced_project_query` | 通过 `conditions` 和 `comparisons` 覆盖剩余本金、退出本金、退出金额、估值、浮盈浮亏之间的逻辑异常。 |
| 五、时间维度复杂筛选类 | Advanced / Join / Partial | `advanced_project_query`, `project_fund_join_query` | ISO 日期可按字符串比较或年份比较；“投资后 3 年内上市”缺上市时间字段，只能 Partial。 |
| 六、行业、区域、阶段交叉类 | Direct / Advanced | `group_projects`, `advanced_project_query` | 行业/区县/阶段交叉、平均值、Top N 可覆盖；“占比”需要两次 count 或 group 后由大模型计算。 |
| 七、自然语言不守规矩问法 | Advanced / Partial | `advanced_project_query`, `advanced_fund_query` | 可映射为资金沉淀、浮亏、未退出、估值下降、投多回少等派生条件；语义需要大模型先转成结构化条件。 |
| 八、机器人稳定性刁钻追问 | Advanced / Duplicate / Partial | `advanced_project_query`, `duplicate_project_groups` | 多轮上下文中的“刚才那些项目”需要上层会话保存 record ids；函数层支持继续筛选，但不保存上下文。 |
| 九、排序、Top N、占比类 | Direct / Advanced | `rank_projects`, `advanced_project_query` | Top N 可直接返回；Top N 后再数无锡/上市/退出，可用 advanced rank 后由大模型整理。 |
| 十、报表核验与口径冲突类 | Join / Partial / Not Available | `project_fund_join_query`, `group_projects` | 项目表 vs 基金表金额合计可部分核验；“本月比上月”缺项目月度字段，Not Available。 |
| 十一、风险提示与异常识别类 | Advanced / Join | `advanced_project_query`, `advanced_fund_query`, `project_fund_join_query` | 缺估值、缺行业、缺注册地、异常 IRR/MOIC、到期基金仍有项目等可覆盖。 |
| 十二、含糊表达问题 | Advanced / Partial | `advanced_project_query`, `advanced_fund_query` | “投得比较多/退出效率高/资金使用率低”需要预设阈值或排序口径。 |
| 十三、复杂统计口径转换类 | Duplicate / Advanced / Partial | `duplicate_project_groups`, `advanced_project_query` | 去重 vs 不去重、注册地 vs 是否无锡可支持；回款时间、出资时间字段不足。 |
| 十四、多轮追问测试 | Advanced / Duplicate / Partial | `advanced_project_query`, `duplicate_project_groups` | 函数可支持每一步，但“这些项目”依赖上层保存上一轮结果。 |
| 十五、管理层汇报场景 | Direct / Advanced / Join | `summarize_*`, `rank_*`, `advanced_*`, `project_fund_join_query` | 可产出清单和统计底稿，大模型负责组织汇报文字。 |

## Key Gaps by Data Field

| 问题类型 | 当前缺口 |
|---|---|
| 退市 | 无“退市/摘牌日期/是否退市”字段。 |
| 上市时间 | 无结构化上市日期，无法可靠回答“投资后 N 年内上市”。 |
| 回款时间 | 只有 `退出时间`，无独立回款时间。 |
| 月度投资对比 | 项目表无上月/本月项目投资金额字段。 |
| 母基金穿透口径 | 有 `母基金名称` 和基金表 `母基金`，但是否穿透、是否重复统计需要业务规则。 |
| 重点行业 | 当前用 `KEY_INDUSTRIES` 作为默认口径，后续应由你确认正式名单。 |
| 多轮上下文 | 函数无会话记忆，需要机器人层保存上一轮 result ids 或 filter params。 |

## Example Mappings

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

### 投资金额超过 1 亿元并且注册地在无锡的项目有哪些？

```json
{
  "tool": "advanced_project_query",
  "params": {
    "mode": "records",
    "derived": ["wuxi"],
    "conditions": [
      {"field": "投资金额", "op": "gt", "value": 10000, "type": "number"}
    ],
    "fields": ["项目名称", "基金名称", "投资金额", "工商注册地", "是否无锡"]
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
    "fund_fields": ["基金名称", "所处阶段", "基金到期日"]
  }
}
```

## Recommended Model Rule

1. 名称查找、简单数量、合计、分组、排行：优先简单工具。
2. 出现“且/并且/但/超过/低于/为空/不为空/大于另一个字段/状态交叉”：用 `advanced_project_query` 或 `advanced_fund_query`。
3. 出现“同一项目/重复/去重/多个基金/字段不一致/口径冲突”：用 `duplicate_project_groups`。
4. 出现“基金到期、基金成立、基金状态 + 项目投资/退出/剩余本金”：用 `project_fund_join_query`。
5. 涉及退市、上市时间、回款时间、本月比上月等缺字段问题：返回 Partial/Not Available，并说明缺哪个字段。

