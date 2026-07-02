from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
AGENT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = AGENT_ROOT.parent
DEFAULT_DB_PATH = WORKSPACE_ROOT / "fund_local_demo" / "instance" / "funddatabase_demo.sqlite"


TARGETS = {
    "fund": {
        "table": "fund_list_rows",
        "meta_table": "fund_list_meta",
        "meta_id_col": "fund_list_meta_id",
        "id_col": "fund_list_row_id",
        "name_fields": ["基金名称"],
        "default_fields": [
            "基金名称",
            "实际管理",
            "分类① （自主/合作）",
            "分类③ （政府性/市场化）",
            "分类④ （业务结构）",
            "注册地",
            "类型",
            "所处阶段",
            "状态",
            "基金初始认缴-5月",
            "基金初始实缴-5月",
            "基金最新估值",
            "备注",
        ],
    },
    "project": {
        "table": "project_list_rows",
        "meta_table": "project_list_meta",
        "meta_id_col": "project_list_meta_id",
        "id_col": "project_list_row_id",
        "name_fields": ["项目名称", "除重用"],
        "default_fields": [
            "项目名称",
            "基金名称",
            "管理人",
            "投资金额",
            "投资时间",
            "465行业",
            "十大行业",
            "细分赛道",
            "工商注册地",
            "是否无锡",
            "目前阶段",
            "退出金额",
            "退出时间",
            "是否上市",
            "是否投后上市",
            "剩余在投本金",
            "剩余在投项目估值",
        ],
    },
}


# Filter vocabulary is intentionally small and explicit. The LLM maps natural
# language into these keys; this script maps keys into audited SQL predicates.
FILTER_FIELDS = {
    "fund": {
        "name": ["基金名称"],
        "keyword": ["基金名称", "实际管理", "类型", "注册地", "所处阶段", "状态", "备注"],
        "manager": ["实际管理"],
        "status": ["状态", "所处阶段"],
        "stage": ["所处阶段"],
        "region": ["注册地"],
        "industry": ["类型", "分类④ （业务结构）"],
        "category": ["分类① （自主/合作）", "分类③ （政府性/市场化）", "分类④ （业务结构）", "类型"],
    },
    "project": {
        "name": ["项目名称", "除重用"],
        "keyword": ["项目名称", "除重用", "基金名称", "管理人", "465行业", "十大行业", "细分赛道", "工商注册地", "目前阶段"],
        "fund_name": ["基金名称"],
        "manager": ["管理人", "实际管理"],
        "status": ["目前阶段"],
        "stage": ["目前阶段"],
        "region": ["工商注册地", "具体无锡地区"],
        "industry": ["465行业", "十大行业", "细分赛道"],
        "listed": ["是否上市", "是否投后上市"],
        "wuxi": ["是否无锡", "工商注册地", "具体无锡地区"],
    },
}


# Only fields listed here can be used by SUM/GROUP metrics. This prevents the
# model from asking SQLite to numerically aggregate arbitrary text columns.
NUMERIC_FIELDS = {
    "fund": [
        "基金初始认缴-5月",
        "基金初始实缴-5月",
        "市财政认缴",
        "国联认缴",
        "国发认缴",
        "锡创投认缴",
        "国联国发（含锡创投）认缴-5月",
        "市财政实缴",
        "国联实缴",
        "国发实缴",
        "锡创投实缴",
        "国联国发（含锡创投）实缴-5月",
        "总分配_本金",
        "收益",
        "累计投资个数",
        "直投+子_投资总额",
        "扣完全退出_剩余在投个数",
        "直投+子_剩余在投项目本金",
        "直投+子_剩余在投项目估值",
        "浮盈浮亏",
        "基金最新估值",
        "（剩余在投项目估值+已回笼）/投资成本_基金回报倍数 MOIC",
        "已分配/实缴_变现乘数 DPI",
        "（已分配+基金目前估值）/实缴_总投资倍数 TVPI",
        "（已分配+基金目前估值-实缴）/实缴/时间_IRR",
        "本年回笼 【2026年】",
    ],
    "project": [
        "投资金额",
        "退出金额",
        "其中，退出本金",
        "剩余在投本金",
        "剩余在投项目估值",
        "IRR",
        "moic",
        "浮盈浮亏",
        "2026投资金额",
    ],
}


TOOL_DESCRIPTIONS = {
    "get_schema": "读取可查询的数据对象、字段和数值字段。LLM 在不确定字段名时先调用它。",
    "find_fund_exact": "按基金名称精确查找基金事实。适合用户给出完整或接近完整基金名。",
    "search_funds": "按关键词模糊查找基金候选。适合对象名不完整，需要先消歧。",
    "filter_funds": "按管理人、状态、阶段、地区、行业/分类等筛选基金明细。",
    "count_funds": "按筛选条件统计基金数量。",
    "sum_funds": "按筛选条件合计基金数值字段，例如认缴、实缴、估值、回笼。",
    "group_funds": "按一个基金字段分组统计数量和可选数值字段合计。",
    "distinct_fund_values": "枚举基金字段的常见取值及数量，例如管理人、阶段、注册地、基金分类。",
    "rank_funds": "按基金数值字段做 Top/Bottom 排行，例如估值、认缴、实缴、IRR、回笼。",
    "summarize_funds": "对基金筛选结果做多指标摘要，返回 count、sum、avg、min、max。",
    "find_project_exact": "按项目名称精确查找项目事实，可附加基金名称缩小范围。",
    "search_projects": "按关键词模糊查找项目候选。适合项目名、公司名不完整，需要先消歧。",
    "filter_projects": "按基金、管理人、阶段、地区、行业、上市、无锡等筛选项目明细。",
    "count_projects": "按筛选条件统计项目数量。",
    "sum_projects": "按筛选条件合计项目数值字段，例如投资金额、退出金额、剩余本金、估值。",
    "group_projects": "按一个项目字段分组统计数量和可选数值字段合计。",
    "distinct_project_values": "枚举项目字段的常见取值及数量，例如行业、阶段、注册地、是否上市。",
    "rank_projects": "按项目数值字段做 Top/Bottom 排行，例如投资金额、退出金额、估值、IRR。",
    "summarize_projects": "对项目筛选结果做多指标摘要，返回 count、sum、avg、min、max。",
    "advanced_project_query": "项目高级查询：支持派生口径、数值/日期阈值、字段间比较、明细/计数/分组/排行/摘要。",
    "advanced_fund_query": "基金高级查询：支持派生口径、数值/日期阈值、字段间比较、明细/计数/分组/排行/摘要。",
    "duplicate_project_groups": "查找重复项目、共同投资项目及同一项目多基金/多时间/多字段不一致情况。",
    "project_fund_join_query": "项目表按基金名称穿透连接基金表，用于基金状态、到期日、成立日与项目数据交叉核验。",
}


DEFAULT_SUMMARY_METRICS = {
    "fund": ["基金初始认缴-5月", "基金初始实缴-5月", "基金最新估值", "本年回笼 【2026年】"],
    "project": ["投资金额", "退出金额", "剩余在投本金", "剩余在投项目估值", "2026投资金额"],
}


KEY_INDUSTRIES = ["集成电路", "生物医药", "新能源", "先进制造", "软件和信息技术服务", "人工智能"]


@dataclass(frozen=True)
class QueryContext:
    db_path: Path


