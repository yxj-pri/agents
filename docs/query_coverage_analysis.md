# Query Coverage Analysis

本文档基于当前 SQLite demo 库的表头做查询能力梳理，并模拟 100 个现实中常见问题，用来反推需要暴露给大模型的查询函数。

## Database Headers Reviewed

### Fund Fields

基金表共 74 个字段，核心字段族如下：

| 字段族 | 代表字段 |
|---|---|
| 身份与来源 | `基金名称`, `基金编号`, `数据来源`, `对接人` |
| 管理与分类 | `实际管理`, `母基金`, `基金分类`, `分类① （自主/合作）`, `分类③ （政府性/市场化）`, `分类④ （业务结构）`, `类型` |
| 地区与阶段 | `注册地`, `所处阶段`, `状态` |
| 日期 | `工商设立时间`, `成立日（投资期开始日）`, `基金备案日期`, `基金退出期，开始日`, `基金到期日`, `工商到日期`, `已退出/已注销清算时间` |
| 认缴与实缴 | `基金初始认缴-5月`, `基金初始认缴-4月`, `基金初始实缴-5月`, `基金初始实缴-4月`, `市财政认缴`, `国联认缴`, `国发认缴`, `锡创投认缴`, `市财政实缴`, `国联实缴`, `国发实缴`, `锡创投实缴` |
| 分配与收益 | `总分配_本金`, `收益`, `财政分配_本金`, `国联分配_本金`, `国发分配_本金`, `锡创投分配_本金` |
| 投资与估值 | `累计投资个数`, `直投+子_投资总额`, `扣完全退出_剩余在投个数`, `直投+子_剩余在投项目本金`, `直投+子_剩余在投项目估值`, `浮盈浮亏`, `基金最新估值` |
| 绩效指标 | `MOIC`, `DPI`, `TVPI`, `IRR` 相关字段 |
| 年度数据 | `本年回笼 【2026年】`, `2025年认缴`, `2025年实缴`, `2025年国联国发认缴`, `2025年国联国发实缴` |

### Project Fields

项目表共 29 个字段，核心字段族如下：

| 字段族 | 代表字段 |
|---|---|
| 身份与来源 | `项目名称`, `除重用`, `公司介绍`, `数据来源`, `序号` |
| 基金与管理 | `基金名称`, `母基金名称`, `实际管理`, `管理人` |
| 投资 | `投资金额`, `投资时间`, `2026投资金额` |
| 行业 | `465行业`, `十大行业`, `细分赛道` |
| 地区 | `工商注册地`, `是否无锡`, `具体无锡地区` |
| 阶段与退出 | `目前阶段`, `退出金额`, `其中，退出本金`, `退出时间` |
| 上市 | `是否上市`, `是否投后上市` |
| 剩余价值与绩效 | `剩余在投本金`, `剩余在投项目估值`, `IRR`, `moic`, `浮盈浮亏` |

## Function Families Abstracted

| 查询意图 | 函数族 | 说明 |
|---|---|---|
| 查一个对象 | `find_fund_exact`, `find_project_exact` | 用户给出完整或接近完整名称。 |
| 模糊找候选 | `search_funds`, `search_projects` | 用户给简称、片段、公司简称，需要消歧。 |
| 列明细 | `filter_funds`, `filter_projects` | “有哪些/列出/给我明细”。 |
| 算数量 | `count_funds`, `count_projects` | “多少只/几个/数量”。 |
| 算合计 | `sum_funds`, `sum_projects` | “合计/总额/总投资/总退出”。 |
| 分组统计 | `group_funds`, `group_projects` | “按行业/管理人/地区/阶段分类”。 |
| 枚举字段取值 | `distinct_fund_values`, `distinct_project_values` | “有哪些分类/阶段/行业/地区”。 |
| 排行 | `rank_funds`, `rank_projects` | “最高/最低/前十/后十”。 |
| 多指标摘要 | `summarize_funds`, `summarize_projects` | “整体情况/概览/仪表盘”。 |
| 复杂组合筛选 | `advanced_fund_query`, `advanced_project_query` | “上市且未完全退出且浮亏/金额超过阈值/字段间比较”。 |
| 重复与口径冲突 | `duplicate_project_groups` | “同一项目被多个基金投资/字段不一致/是否重复统计”。 |
| 项目基金穿透 | `project_fund_join_query` | “基金到期后仍有项目本金/基金状态和项目状态交叉”。 |
| 安全调用 | `safe_call_tool` | 出错也返回 `ok:false` 和空结果骨架。 |

## 100 Simulated Common Questions

| # | 用户问题 | 推荐工具 |
|---:|---|---|
| 1 | 无锡云林产业发展投资基金现在是什么状态？ | `find_fund_exact` |
| 2 | 帮我查一下云林基金的认缴和实缴。 | `search_funds` -> `find_fund_exact` |
| 3 | 某某基金的最新估值是多少？ | `find_fund_exact` |
| 4 | 这个基金什么时候成立的？ | `find_fund_exact` |
| 5 | 这个基金什么时候到期？ | `find_fund_exact` |
| 6 | 这个基金备案日期是什么？ | `find_fund_exact` |
| 7 | 这个基金属于自主还是合作？ | `find_fund_exact` |
| 8 | 这个基金是政府性还是市场化？ | `find_fund_exact` |
| 9 | 这个基金的业务结构分类是什么？ | `find_fund_exact` |
| 10 | 这个基金备注里写了什么？ | `find_fund_exact` |
| 11 | 隆达超合金是哪个基金投的？ | `search_projects` |
| 12 | 江苏隆达超合金股份有限公司投资金额是多少？ | `find_project_exact` |
| 13 | 某项目目前处于什么阶段？ | `find_project_exact` |
| 14 | 某项目是否上市？ | `find_project_exact` |
| 15 | 某项目是不是投后上市？ | `find_project_exact` |
| 16 | 某项目退出金额是多少？ | `find_project_exact` |
| 17 | 某项目剩余在投本金是多少？ | `find_project_exact` |
| 18 | 某项目剩余估值是多少？ | `find_project_exact` |
| 19 | 某项目属于哪个十大行业？ | `find_project_exact` |
| 20 | 某项目工商注册地在哪里？ | `find_project_exact` |
| 21 | 在管基金有多少只？ | `count_funds` |
| 22 | 已退出基金有多少只？ | `count_funds` |
| 23 | 注册地在无锡的基金有多少只？ | `count_funds` |
| 24 | 国联实际管理的基金有多少只？ | `count_funds` |
| 25 | 市场化基金有多少只？ | `count_funds` |
| 26 | 政府性基金有多少只？ | `count_funds` |
| 27 | 母基金相关基金有多少只？ | `count_funds` |
| 28 | 今年有回笼的基金有多少只？ | `filter_funds` 或 `rank_funds` |
| 29 | 2025 年有认缴的基金有哪些？ | `filter_funds` |
| 30 | 2025 年有实缴的基金有哪些？ | `filter_funds` |
| 31 | 在投项目有多少个？ | `count_projects` |
| 32 | 已退出项目有多少个？ | `count_projects` |
| 33 | 无锡项目有多少个？ | `count_projects` |
| 34 | 已上市项目有多少个？ | `count_projects` |
| 35 | 投后上市项目有多少个？ | `count_projects` |
| 36 | 集成电路项目有多少个？ | `count_projects` |
| 37 | 生物医药项目有多少个？ | `count_projects` |
| 38 | 新能源项目有多少个？ | `count_projects` |
| 39 | 某管理人管理的项目有多少个？ | `count_projects` |
| 40 | 某基金投了多少个项目？ | `count_projects` |
| 41 | 在管基金认缴总额是多少？ | `sum_funds` |
| 42 | 在管基金实缴总额是多少？ | `sum_funds` |
| 43 | 市财政认缴合计是多少？ | `sum_funds` |
| 44 | 国联认缴合计是多少？ | `sum_funds` |
| 45 | 国发认缴合计是多少？ | `sum_funds` |
| 46 | 锡创投认缴合计是多少？ | `sum_funds` |
| 47 | 国联国发实缴合计是多少？ | `sum_funds` |
| 48 | 基金最新估值合计是多少？ | `sum_funds` |
| 49 | 本年回笼合计是多少？ | `sum_funds` |
| 50 | 在管基金浮盈浮亏合计是多少？ | `sum_funds` |
| 51 | 所有项目投资金额合计是多少？ | `sum_projects` |
| 52 | 无锡项目投资金额合计是多少？ | `sum_projects` |
| 53 | 已上市项目投资金额合计是多少？ | `sum_projects` |
| 54 | 无锡已上市项目投资金额合计是多少？ | `sum_projects` |
| 55 | 项目退出金额合计是多少？ | `sum_projects` |
| 56 | 剩余在投本金合计是多少？ | `sum_projects` |
| 57 | 剩余在投项目估值合计是多少？ | `sum_projects` |
| 58 | 2026 年投资金额合计是多少？ | `sum_projects` |
| 59 | 集成电路项目投资金额合计是多少？ | `sum_projects` |
| 60 | 生物医药项目退出金额合计是多少？ | `sum_projects` |
| 61 | 按实际管理统计基金数量。 | `group_funds` |
| 62 | 按注册地统计基金数量。 | `group_funds` |
| 63 | 按所处阶段统计基金数量。 | `group_funds` |
| 64 | 按状态统计基金数量。 | `group_funds` |
| 65 | 按政府性/市场化分类统计基金认缴。 | `group_funds` |
| 66 | 按自主/合作分类统计基金实缴。 | `group_funds` |
| 67 | 按业务结构统计基金估值。 | `group_funds` |
| 68 | 按基金分类统计基金数量。 | `group_funds` |
| 69 | 按管理人统计项目投资金额。 | `group_projects` |
| 70 | 按基金名称统计项目数量和投资金额。 | `group_projects` |
| 71 | 按十大行业统计项目数量。 | `group_projects` |
| 72 | 按 465 行业统计投资金额。 | `group_projects` |
| 73 | 按细分赛道统计项目数量。 | `group_projects` |
| 74 | 按工商注册地统计项目数量。 | `group_projects` |
| 75 | 按目前阶段统计项目退出金额。 | `group_projects` |
| 76 | 按是否上市统计投资金额。 | `group_projects` |
| 77 | 基金有哪些状态？ | `distinct_fund_values` |
| 78 | 基金有哪些所处阶段？ | `distinct_fund_values` |
| 79 | 基金有哪些注册地？ | `distinct_fund_values` |
| 80 | 基金有哪些实际管理人？ | `distinct_fund_values` |
| 81 | 基金有哪些分类？ | `distinct_fund_values` |
| 82 | 项目有哪些十大行业？ | `distinct_project_values` |
| 83 | 项目有哪些 465 行业？ | `distinct_project_values` |
| 84 | 项目有哪些细分赛道？ | `distinct_project_values` |
| 85 | 项目有哪些目前阶段？ | `distinct_project_values` |
| 86 | 项目有哪些注册地？ | `distinct_project_values` |
| 87 | 认缴规模最大的 10 只基金是谁？ | `rank_funds` |
| 88 | 实缴规模最大的 10 只基金是谁？ | `rank_funds` |
| 89 | 最新估值最高的基金有哪些？ | `rank_funds` |
| 90 | 本年回笼最高的基金有哪些？ | `rank_funds` |
| 91 | IRR 最高的基金有哪些？ | `rank_funds` |
| 92 | DPI 最高的基金有哪些？ | `rank_funds` |
| 93 | 投资金额最大的 10 个项目是什么？ | `rank_projects` |
| 94 | 退出金额最大的 10 个项目是什么？ | `rank_projects` |
| 95 | 剩余估值最高的项目有哪些？ | `rank_projects` |
| 96 | IRR 最高的项目有哪些？ | `rank_projects` |
| 97 | 无锡项目投资金额 Top 10 是哪些？ | `rank_projects` |
| 98 | 集成电路项目投资金额 Top 10 是哪些？ | `rank_projects` |
| 99 | 给我在管基金的整体概览。 | `summarize_funds` |
| 100 | 给我无锡项目的整体投资、退出、剩余估值概览。 | `summarize_projects` |

## Resulting Gaps Closed

新增函数覆盖了原工具不够直接的三类问题：

1. **字段枚举类**：用户问“有哪些状态/行业/阶段”，现在由 `distinct_*_values` 直接回答。
2. **排行类**：用户问“最大/最高/Top 10/最低”，现在由 `rank_*` 直接回答。
3. **概览类**：用户问“整体情况/概览/看板”，现在由 `summarize_*` 一次返回多指标摘要。

## Redundancy and Safe Return Strategy

- 查询无命中时，函数返回空数组和 `record_count/value_count/group_count = 0`。
- `safe_call_tool` 捕获异常并返回 `ok:false`，同时保留 `tool`、`params`、`data_source`、空 `records` 和 `record_count=0`。
- CLI 已切换为 `safe_call_tool`，因此命令行参数错误也会输出 JSON，不会直接把 Python traceback 暴露给上层。
- 严格模式仍保留在 `call_tool`，便于测试或内部代码需要异常时使用。
