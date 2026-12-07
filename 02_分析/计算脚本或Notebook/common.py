# -*- coding: utf-8 -*-
"""
题目E 公共配置与工具模块
《人工智能工具应用实践》期末大作业 | 上市公司财务风险预警与可解释记分卡
作者：赵明滔  学号：202364078  班级：23级大数据（金融大数据分析方向）班

说明：
- 全部路径均相对于本交付包根目录自动定位，不含任何硬编码绝对路径。
- 随机种子固定为 20261015（教师 S1 发放），保证一条命令可复现。
- 本模块只负责"口径定义"，不做任何建模决策；建模逻辑见 03_model.py。
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261015
COST_FN = 5          # 漏判代价
COST_FP = 1          # 误判代价
COST_RATIO = COST_FN / COST_FP
PDO = 20.0           # 记分卡：分数每增加 PDO 分，风险赔率翻倍
BASE_SCORE = 50.0    # 基准分：对应"代价最优决策阈值"

YEARS = [2023, 2024, 2025]
TRAIN_YEARS = [2023, 2024]
CALIB_YEAR = 2024    # 阈值标定集（属于训练期，绝不触碰测试期）
TEST_YEAR = 2025     # 最终测试期


def _find_root() -> Path:
    """向上查找包含 README.md 与 01_数据 的交付包根目录。"""
    here = Path(__file__).resolve()
    for cand in [here, *here.parents]:
        if (cand / "README.md").exists() and (cand / "01_数据").exists():
            return cand
    raise RuntimeError("未找到交付包根目录（应包含 README.md 与 01_数据/）")


ROOT = _find_root()
RAW = ROOT / "01_数据" / "原始数据"
CLEAN = ROOT / "01_数据" / "清洗后数据"
CALC = ROOT / "02_分析" / "计算脚本或Notebook"
MID = ROOT / "02_分析" / "中间结果"
FIG = ROOT / "02_分析" / "图"
APP = ROOT / "03_应用"
REPORT = ROOT / "04_报告"
PROC = ROOT / "06_过程"
HAND = PROC / "手算稿"
RECON = PROC / "对账表"
DEFENSE = PROC / "答辩记录"

for _d in (CLEAN, MID, FIG, APP, REPORT, PROC, HAND, RECON, DEFENSE):
    _d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 一、泄漏排查口径（逐字段披露时点判定）
# ---------------------------------------------------------------------------
# 预测时点定义：第 t 年年报财务数据已披露、第 t+1 年风险警示认定结果尚未公布。
# 判定原则：只使用"在预测时点已经公开、且不属于认定结果本身或其同源伴随结论"的信息。
LEAKAGE_ROWS = [
    # 字段, 所属表, 披露时点, 预测时点可得, 结论, 处理, 依据
    ("company_id", "两表", "上市即有，静态", "可得", "标识列", "不作特征", "仅作面板主键与分组键，入模会让模型记忆公司个体"),
    ("company_name", "company_info", "上市即有，静态", "可得", "标识列", "不作特征", "虚构名称，无财务含义；入模等于记忆个体"),
    ("industry", "company_info", "上市即有，静态", "可得", "分组列", "仅用于行业标准化分组，不直接入模",
     "行业间杠杆天然不可比；直接 one-hot 入模会把行业占比差异变成风险判断，属歧视性变量"),
    ("region", "company_info", "工商登记，静态", "可得", "敏感属性", "不作特征",
     "注册地省份与财务风险无因果联系，入模构成地域歧视，合规红线排除"),
    ("listing_year", "company_info", "上市即有，静态", "可得", "可派生", "派生为『上市年限』", "绝对年份无业务含义，转为相对年限"),
    ("employees", "company_info", "年报披露，随第 t 年年报", "可得", "可派生", "取自然对数派生『员工规模对数』", "消除右偏量纲影响"),
    ("year", "financial_panel", "会计年度标识", "可得", "时间键", "仅用于滚动验证切分，不作特征",
     "入模会让模型记忆各年度标签先验（2025 标签对应 2026），构成时间泄漏"),
    ("revenue", "financial_panel", "第 t 年年报利润表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("total_assets", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("total_liabilities", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("current_assets", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("current_liabilities", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("inventory", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("receivables", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("cash", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("net_profit", "financial_panel", "第 t 年年报利润表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("gross_profit", "financial_panel", "第 t 年年报利润表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("operating_cash_flow", "financial_panel", "第 t 年年报现金流量表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("interest_expense", "financial_panel", "第 t 年年报财务费用附注，随年报披露", "可得", "保留", "保留", "年报附注项目，预测时点已公开"),
    ("ebit", "financial_panel", "第 t 年年报利润表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("equity", "financial_panel", "第 t 年年报资产负债表，随年报披露", "可得", "保留", "保留", "年报主表项目，预测时点已公开"),
    ("revenue_prev", "financial_panel", "第 t 年年报比较期（上年数），与本期同日披露", "可得", "保留", "保留",
     "上年比较数与本期同时披露，非未来信息"),
    ("net_profit_prev", "financial_panel", "第 t 年年报比较期（上年数），与本期同日披露", "可得", "保留", "保留",
     "上年比较数与本期同时披露，非未来信息"),
    ("pledge_ratio", "financial_panel", "第 t 年年报『股份变动及股东情况』，随年报披露", "可得", "保留", "保留",
     "年报附注治理类信息，预测时点已公开，是合理的前瞻治理信号"),
    ("audit_opinion", "financial_panel", "第 t 年审计报告结论，与风险警示认定同期定稿", "不可得（同期后验）", "剔除",
     "剔除（另设敏感性对照实验量化其影响）",
     "非标准审计意见本身就是交易所『其他风险警示』的触发情形之一，与 t+1 年认定同源、同期；"
     "在『仅凭已披露报表项目做前瞻判断』的口径下属结果性伴随信息，不构成可得预测变量"),
    ("risk_label", "financial_panel", "第 t+1 年风险警示结果，晚于预测时点", "不可得", "标签", "剔除（目标变量）",
     "标签本身，且禁止使用标签或标签衍生变量做特征"),
]
LEAKAGE_COLS = ["字段名", "所属表", "披露时点", "预测时点可得性", "判定结论", "处理方式", "判断依据"]

EXCLUDED_RAW = {"risk_label", "audit_opinion", "company_id", "company_name",
                "region", "year", "industry", "listing_year", "employees"}


# ---------------------------------------------------------------------------
# 二、特征口径卡（六类，共 21 个，入模 21 个）
# ---------------------------------------------------------------------------
FEATURE_DEFS = [
    # (特征名, 类别, 计算公式, 预期方向, 业务含义)
    ("资产负债率",   "偿债能力", "total_liabilities / total_assets",                 "正向(+)", "杠杆越高，偿付压力越大"),
    ("流动比率",     "偿债能力", "current_assets / current_liabilities",            "负向(-)", "短期偿债缓冲越厚越安全"),
    ("速动比率",     "偿债能力", "(current_assets - inventory) / current_liabilities", "负向(-)", "剔除存货后的即时偿债能力"),
    ("现金比率",     "偿债能力", "cash / current_liabilities",                      "负向(-)", "现金类资产对流动负债的覆盖"),
    ("利息保障倍数", "偿债能力", "ebit / interest_expense",                         "负向(-)", "经营利润覆盖利息支出的倍数"),
    ("净利率",       "盈利能力", "net_profit / revenue",                            "负向(-)", "单位收入的最终盈利"),
    ("毛利率",       "盈利能力", "gross_profit / revenue",                          "负向(-)", "产品竞争力与成本结构"),
    ("总资产净利率", "盈利能力", "net_profit / total_assets",                       "负向(-)", "资产运用效率的综合结果"),
    ("净资产收益率", "盈利能力", "net_profit / equity",                             "负向(-)", "股东权益回报水平"),
    ("总资产周转率", "营运能力", "revenue / total_assets",                          "负向(-)", "资产创造收入的效率"),
    ("应收账款周转率", "营运能力", "revenue / receivables",                          "负向(-)", "回款效率，越低越可能资金链紧张"),
    ("存货周转率",   "营运能力", "revenue / inventory",                             "负向(-)", "存货变现效率"),
    ("经营现金流营收比", "现金流", "operating_cash_flow / revenue",                 "负向(-)", "收入含金量"),
    ("经营现金流负债比", "现金流", "operating_cash_flow / total_liabilities",       "负向(-)", "经营现金流对总负债的覆盖"),
    ("经营现金流资产比", "现金流", "operating_cash_flow / total_assets",            "负向(-)", "资产产生现金的能力"),
    ("营收增长率",   "成长性", "(revenue - revenue_prev) / |revenue_prev|",         "负向(-)", "收缩通常伴随风险上升"),
    ("净利润增长率", "成长性", "(net_profit - net_profit_prev) / |net_profit_prev|", "负向(-)", "盈利恶化速度"),
    ("股权质押率",   "治理与结构", "pledge_ratio",                                  "正向(+)", "控股股东质押比例高，风险传导强"),
    ("规模对数",     "治理与结构", "ln(total_assets)",                              "负向(-)", "规模越小抗风险能力越弱"),
    ("上市年限",     "治理与结构", "year - listing_year",                           "待检验", "上市时长与风险关系需数据验证"),
    ("员工规模对数", "治理与结构", "ln(employees)",                                 "负向(-)", "经营体量的代理变量"),
]
FEATURE_NAMES = [d[0] for d in FEATURE_DEFS]
CATEGORIES = ["偿债能力", "盈利能力", "营运能力", "现金流", "成长性", "治理与结构"]


def sdiv(a, b):
    """安全除法：分母为 0 / 缺失时返回 NaN，绝不用 0 填补比率字段。"""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    ok = np.isfinite(b) & (np.abs(b) > 1e-9)
    out = np.full(a.shape, np.nan)
    out[ok] = a[ok] / b[ok]
    return out


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """由清洗后面板计算六类 21 个特征。df 需已合并 company_info 静态字段。"""
    g = lambda k: df[k].to_numpy(dtype=float)
    x = pd.DataFrame(index=df.index)
    x["资产负债率"] = sdiv(g("total_liabilities"), g("total_assets"))
    x["流动比率"] = sdiv(g("current_assets"), g("current_liabilities"))
    x["速动比率"] = sdiv(g("current_assets") - g("inventory"), g("current_liabilities"))
    x["现金比率"] = sdiv(g("cash"), g("current_liabilities"))
    x["利息保障倍数"] = sdiv(g("ebit"), g("interest_expense"))
    x["净利率"] = sdiv(g("net_profit"), g("revenue"))
    x["毛利率"] = sdiv(g("gross_profit"), g("revenue"))
    x["总资产净利率"] = sdiv(g("net_profit"), g("total_assets"))
    x["净资产收益率"] = sdiv(g("net_profit"), g("equity"))
    x["总资产周转率"] = sdiv(g("revenue"), g("total_assets"))
    x["应收账款周转率"] = sdiv(g("revenue"), g("receivables"))
    x["存货周转率"] = sdiv(g("revenue"), g("inventory"))
    x["经营现金流营收比"] = sdiv(g("operating_cash_flow"), g("revenue"))
    x["经营现金流负债比"] = sdiv(g("operating_cash_flow"), g("total_liabilities"))
    x["经营现金流资产比"] = sdiv(g("operating_cash_flow"), g("total_assets"))
    x["营收增长率"] = sdiv(g("revenue") - g("revenue_prev"), np.abs(g("revenue_prev")))
    x["净利润增长率"] = sdiv(g("net_profit") - g("net_profit_prev"), np.abs(g("net_profit_prev")))
    x["股权质押率"] = g("pledge_ratio")
    x["规模对数"] = np.log(np.where(g("total_assets") > 0, g("total_assets"), np.nan))
    x["上市年限"] = g("year") - g("listing_year")
    x["员工规模对数"] = np.log(np.where(g("employees") > 0, g("employees"), np.nan))
    return x[FEATURE_NAMES]


def save_csv(df, path, **kw):
    """统一以 UTF-8-SIG 输出，保证 Excel/WPS 直接打开不乱码。"""
    df.to_csv(path, index=False, encoding="utf-8-sig", **kw)
    return path


def read_csv(path):
    return pd.read_csv(path, encoding="utf-8-sig")


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def grade_of(score):
    """0—100 风险分 → 5 级预警（等宽 20 分，50 分为代价最优决策阈值）。"""
    if score < 20:
        return "Ⅰ级 正常", "低风险，按年度常规复查", "每年 1 次"
    if score < 40:
        return "Ⅱ级 关注", "低风险但需留意趋势，纳入观察名单", "每半年 1 次"
    if score < 60:
        return "Ⅲ级 一般预警", "模型判定进入人工复核队列（≥50 分）", "每季度 1 次"
    if score < 80:
        return "Ⅳ级 高风险预警", "优先安排人工复核与授信重检", "每月 1 次"
    return "Ⅴ级 严重预警", "立即人工复核，暂停新增授信", "即时复核"


GRADE_ROWS = [
    ("Ⅰ级 正常", 0, 20, "低风险，财务结构稳健", "按年度常规复查，无需专项动作", "每年 1 次", "分数 < 阈值 50，模型判为负类"),
    ("Ⅱ级 关注", 20, 40, "整体可控但个别指标偏弱", "纳入观察名单，关注三年趋势", "每半年 1 次", "分数 < 阈值 50"),
    ("Ⅲ级 一般预警", 40, 60, "临界区间，含代价最优决策阈值 50 分", "进入人工复核队列，核对 Top3 驱动", "每季度 1 次", "≥50 分即模型判为高风险"),
    ("Ⅳ级 高风险预警", 60, 80, "多项偿债/治理指标恶化", "优先人工复核与授信重检", "每月 1 次", "每 20 分约对应风险赔率翻倍"),
    ("Ⅴ级 严重预警", 80, 100, "高杠杆叠加治理风险", "立即人工复核，暂停新增授信", "即时复核", "分数上限截断 100"),
]
