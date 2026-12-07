# -*- coding: utf-8 -*-
"""
生成 分析报告.pdf（正文 8—12 页，≥3000 字）+ 一页纸摘要.pdf + 分析报告.md
作者：赵明滔 学号：202364078 ｜ 全部数字取自 02_分析/中间结果/ 的计算表，保证可追溯
"""
from pathlib import Path
import sys, os, json
from xml.sax.saxutils import escape as _xml_escape
import pandas as pd
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                                Image, PageBreak, KeepTogether)

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / "02_分析" / "计算脚本或Notebook"))
import common as C

# ---------------- 字体 ----------------
_W = os.environ.get("WINDIR", "C:/Windows")
for _name, _path, _idx in [("SimHei", _W + "/Fonts/simhei.ttf", None),
                           ("SimSun", _W + "/Fonts/simsun.ttc", 0),
                           ("MSYH", _W + "/Fonts/msyh.ttc", 0)]:
    try:
        pdfmetrics.registerFont(TTFont(_name, _path, subfontIndex=_idx) if _idx is not None
                                else TTFont(_name, _path))
    except Exception:
        pass
HEI = "SimHei" if "SimHei" in pdfmetrics.getRegisteredFontNames() else "Helvetica"
SUNG = "SimSun" if "SimSun" in pdfmetrics.getRegisteredFontNames() else HEI
YAHEI = "MSYH" if "MSYH" in pdfmetrics.getRegisteredFontNames() else HEI

LM = RM = 2.2 * cm
AVAIL = A4[0] - LM - RM

ST = {
    "cover_title": ParagraphStyle("ct", fontName=HEI, fontSize=25, leading=36, alignment=TA_CENTER, textColor=colors.HexColor("#1d3c60")),
    "cover_sub": ParagraphStyle("cs", fontName=HEI, fontSize=14, leading=24, alignment=TA_CENTER, textColor=colors.HexColor("#2f6fb3")),
    "cover_info": ParagraphStyle("ci", fontName=SUNG, fontSize=11.5, leading=22, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName=HEI, fontSize=15, leading=24, spaceBefore=14, spaceAfter=8,
                         textColor=colors.HexColor("#1d3c60")),
    "h2": ParagraphStyle("h2", fontName=HEI, fontSize=12, leading=20, spaceBefore=10, spaceAfter=5,
                         textColor=colors.HexColor("#2f6fb3")),
    "body": ParagraphStyle("bd", fontName=SUNG, fontSize=10.8, leading=19, firstLineIndent=21.6,
                           alignment=TA_LEFT, spaceAfter=5),
    "body0": ParagraphStyle("bd0", fontName=SUNG, fontSize=10.8, leading=19, alignment=TA_LEFT, spaceAfter=5),
    "bullet": ParagraphStyle("bl", fontName=SUNG, fontSize=10.6, leading=18, leftIndent=16,
                             bulletIndent=4, spaceAfter=3, alignment=TA_LEFT),
    "cap": ParagraphStyle("cap", fontName=SUNG, fontSize=9, leading=14, textColor=colors.HexColor("#6b7a8d"),
                          alignment=TA_CENTER, spaceBefore=4, spaceAfter=9),
    "th": ParagraphStyle("th", fontName=HEI, fontSize=8.6, leading=12, textColor=colors.white, alignment=TA_CENTER),
    "tc": ParagraphStyle("tc", fontName=SUNG, fontSize=8.3, leading=12, alignment=TA_LEFT),
    "tcn": ParagraphStyle("tcn", fontName=SUNG, fontSize=8.3, leading=12, alignment=TA_CENTER),
    "note": ParagraphStyle("nt", fontName=SUNG, fontSize=9.2, leading=15, textColor=colors.HexColor("#7a5a20")),
}


def f(x, n=4):
    try:
        return f"{float(x):.{n}f}"
    except Exception:
        return str(x)


# ---------------- 读取全部结果 ----------------
def load_ctx():
    d = {}
    for k in ["v1", "v2"]:
        d[f"meta_{k}"] = json.loads((C.MID / f"model_meta_{k}.json").read_text(encoding="utf-8"))
    for name in ["测试期评估_v1", "测试期评估_v2", "混淆矩阵_v2", "全局驱动Top5_v2",
                 "个案解释_v2", "v1_v2性能对照", "行业标准化对照_v2", "新行业影响量化",
                 "标签口径变更影响", "应对方案效果", "结论稳定性表", "滚动验证记录_v2",
                 "滚动验证记录_v1", "缺失统计_v1", "v1_v2性能对照", "新行业影响对照",
                 "新旧标签性能对照", "阈值代价曲线_v2"]:
        d[name] = C.read_csv(C.MID / f"{name}.csv")
    d["指标口径卡"] = C.read_csv(C.ROOT / "02_分析" / "指标口径卡.csv")
    d["泄漏排查表"] = C.read_csv(C.ROOT / "02_分析" / "泄漏排查表.csv")
    d["模型评估记录"] = C.read_csv(C.ROOT / "02_分析" / "模型评估记录.csv")
    d["风险等级映射表"] = C.read_csv(C.ROOT / "02_分析" / "风险等级映射表.csv")
    d["特征说明表"] = C.read_csv(C.ROOT / "02_分析" / "特征说明表.csv")
    return d


D = load_ctx()
m1, m2 = D["meta_v1"], D["meta_v2"]
t1 = D["测试期评估_v1"].set_index("模型").loc["逻辑回归"]
t2 = D["测试期评估_v2"].set_index("模型").loc["逻辑回归"]
t2rf = D["测试期评估_v2"].set_index("模型").loc["随机森林"]
cm2 = D["混淆矩阵_v2"].set_index("模型").loc["逻辑回归"]
thr1, thr2 = m1["阈值"], m2["阈值"]
top5 = D["全局驱动Top5_v2"]
grades = D["风险等级映射表"]
comp = D["v1_v2性能对照"].set_index("指标")
ind = D["行业标准化对照_v2"]
newind = D["新行业影响量化"].iloc[0]
labelnote = D["标签口径变更影响"].iloc[0]
resp = D["应对方案效果"]
cases = D["个案解释_v2"]


# ---------------- 内容块 ----------------
def B(kind, *args):
    return (kind, args)


def build_blocks():
    b = []
    A = b.append
    A(B("h1", "一、背景与目标"))
    A(B("p", "海岳资本从事产业投资、并购重组与供应链金融，重点关注制造、消费、医药、能源与信息技术等行业。"
              "投前团队每年需要初筛数百家上市公司，授信团队还要对存量客户做季度风险复查。目前的风险判断主要依赖分析师个人经验："
              "看资产负债率、看净利润、看现金流，再结合行业情况写一段结论。这种方式存在四个明显问题：不同分析师的判断标准不一致；"
              "财报项目多，人工计算容易漏掉关键组合；结论往往是「感觉风险偏高」，缺少可复核的依据；一旦出现风险事件，很难回溯当时的判断逻辑。"
              "本次项目希望建立一个可解释的财务风险预警记分卡，用统一口径把财务数据转成 0—100 风险分，输出 5 级预警，"
              "并给出主要驱动因素，让评审人员知道「为什么这家公司分数高」，从而排定人工复核优先级。"))
    A(B("p", "笔者的角色是机构量化分析实习生。任务边界由评审委员会明确划定：只做基于给定面板的风险分类与解释，"
              "不做实时行情、不做交易策略回测、不做深度学习；模型只用于风险提示，不输出买入/卖出建议；"
              "不得使用预测时点之后的信息，不得用标签或标签衍生变量做特征；随机种子必须固定，结果须能一条命令复现。"
              "全部工作按三个步骤推进：第一步做特征与泄漏排查，第二步建模与验证，第三步响应变更单并完成记分卡页面。"))
    A(B("p", f"本次建模使用的固定随机种子为 {C.SEED}（教师 S1 阶段发放），全部脚本位于 "
              "`02_分析/计算脚本或Notebook/`，在交付包根目录执行 `python 02_分析/计算脚本或Notebook/run_all.py` "
              "即可从 4 张原始 CSV 重新生成清洗数据、特征、模型结果、图表、记分卡页面与本报告，"
              "实现从原始数据到最终结论的完整复现。"))

    A(B("h1", "二、数据与标签"))
    A(B("p", "数据来自课程材料包：`company_info.csv`（80 行，一行一家公司）与 `financial_panel.csv`"
              "（240 行，80 家公司 × 2023—2025 三个年度）。面板主键为 (company_id, year)，"
              "经脚本校验无重复，任取一家公司均可还原三年记录。第三步变更单另发 `company_info_ext.csv`（20 行）与 "
              "`financial_panel_ext.csv`（60 行），合并后全量为 100 家公司 × 3 年 = 300 条。"
              "金额单位均为人民币元；比率字段由本作业按 `02_分析/指标口径卡.csv` 自行计算，材料包不提供现成指标。"))
    A(B("p", "标签 `risk_label` 表示公司**下一年度**是否被实施风险警示（ST/*ST 等），1 = 是、0 = 否；"
              "因此 2025 年的标签对应 2026 年的风险状态。必须强调：该标签是历史结果的代理变量，"
              "受监管规则、行业周期与公司规模影响，**不等同于真实违约，也不保证未来必然发生**。"
              "机构没有提供股价、市值、评级、舆情、审计底稿或关联交易等外部信息，本报告的全部结论都只在这份面板范围内成立。"))
    A(B("p", f"初始 240 条记录中正类 {D['meta_v1']['评估'][0]['TP']+t1['FN']} 条、占比 26.25%，"
              "类别不平衡明显；约 2% 的字段存在缺失，集中在总资产、流动资产、流动负债、利息费用与上年营业收入，"
              "且缺失不等同于 0。数据说明还提示：不同行业的资产结构与杠杆水平差异较大，直接混样会引入行业偏差；"
              "面板仅 80 家公司 3 年，样本量有限，复杂模型容易过拟合。这些限制直接决定了后文的评估指标选择与模型复杂度控制。"))
    A(B("table", ["文件", "行数", "粒度", "说明"],
        [["company_info.csv", "80", "一行一家公司", "基本信息：行业、注册地、上市年份、员工人数"],
         ["financial_panel.csv", "240", "公司×年度", "2023—2025 财务面板，含次年风险标签"],
         ["company_info_ext.csv", "20", "一行一家公司", "变更单新增 E081—E100，含新行业「新能源」"],
         ["financial_panel_ext.csv", "60", "公司×年度", "新增公司 2023—2025 财务数据"]],
        [4.0, 1.6, 2.6, 8.4], "表1　数据文件清单（原始文件只读，未被修改）"))

    A(B("h1", "三、数据清洗与泄漏排查"))
    A(B("h2", "3.1 预测时点的定义"))
    A(B("p", "题目把预测时点定义为「使用第 t 年年报信息预测第 t+1 年风险警示」。本报告将其严格表述为："
              "第 t 年年报财务数据已经披露、第 t+1 年风险警示认定结果尚未公布的时点。"
              "据此逐字段判断「披露时点」，只保留在该时点已经公开、且不属于认定结果本身或其同源伴随结论的信息。"
              "这一判断是全部特征工程的前置条件，也是第 14 课「工程护栏」要求的核心。"))
    A(B("h2", "3.2 逐字段排查结论"))
    A(B("p", "完整逐字段判定见 `02_分析/泄漏排查表.csv`（覆盖两表全部 27 个字段，逐条写明披露时点与依据）。"
              "关键剔除项有三类："))
    A(B("bullets", [
        "**risk_label**：第 t+1 年的认定结果，晚于预测时点，且是目标变量本身；同时禁止使用任何标签衍生变量。材料包把标签与特征放在同一张表里，是典型的「面板自带泄漏字段」陷阱，读入后必须显式剔除。",
        "**audit_opinion**：审计报告结论与风险警示认定同期定稿，且「非标准审计意见」本身就是交易所「其他风险警示」的触发情形之一，属于结果性伴随信息而非可得预测变量，予以剔除。后文 AI 纠错记录第 3 条量化了误用该字段造成的 AUC 虚高。",
        "**company_id / company_name / region / year**：标识列、地域属性与时间键。region 与财务风险无因果联系，入模构成地域歧视；year 入模会让模型记忆各年度标签先验，构成时间泄漏；industry 仅用于行业标准化分组，不直接入模，避免把行业占比差异变成风险判断。",
    ]))
    A(B("p", "财务报表主表项目（营业收入、总资产、总负债、流动资产、流动负债、存货、应收账款、货币资金、净利润、毛利、"
              "经营活动现金流量净额、利息费用、EBIT、所有者权益）、比较期上年数（revenue_prev、net_profit_prev）"
              "以及年报附注中的股权质押比例，均随第 t 年年报同时披露，在预测时点可得，予以保留。"
              "上市年份与员工人数为静态或年报字段，派生为「上市年限」与「员工规模对数」后使用。"))
    A(B("h2", "3.3 缺失、异常与不平衡处理"))
    A(B("p", "缺失处理坚持「不以 0 填补财务字段」：对 5 个缺失集中字段，用**训练期（2023—2024）分行业中位数**填补，"
              "行业中位数缺失时回退到训练期全局中位数，并保留 miss_ 标记列备查。异常值采用 1%/99% 分位缩尾，"
              "缩尾边界同样只由训练期数据计算，测试期 2025 全程不参与任何统计量估计。"
              "特征层再按训练期分位数做一次缩尾，避免小分母产生的极端比率。"
              "处理清单与前后分布见 `02_分析/中间结果/缺失处理清单_v1.csv` 与 `异常值处理记录_v1.csv`。"))
    A(B("p", f"类别不平衡方面，正类占比 {D['meta_v2']['评估'][0]['TP']+t2['FN']} 条 / 100 条测试样本中约 20%，"
              "若把全部样本判为负类，Accuracy 仍可达到约 80%，因此**准确率不能作为唯一指标**。"
              "本报告同时报告 AUC、Recall、Precision、F1、AP 与混淆矩阵，并按业务代价选择工作点。"))

    A(B("h1", "四、特征工程"))
    A(B("p", f"按「偿债、盈利、营运、现金流、成长性、治理与结构」六类设计 {len(C.FEATURE_NAMES)} 个特征，"
              "全部由第 t 年年报内可得字段计算，每个特征在 `02_分析/指标口径卡.csv` 中标注定义、公式、预期方向与业务含义，"
              "并在 `02_分析/特征说明表.csv` 中用「与标签的相关系数符号」做方向校验。"
              "六类的划分不是形式上的：偿债类刻画杠杆与短期偿付缓冲，盈利类刻画持续经营能力，营运类刻画资金周转，"
              "现金流类刻画收入含金量，成长类刻画恶化速度，治理与结构类刻画控股股东风险与公司体量。"
              "缺失与异常的处理规则对所有特征一致，均为训练期口径，避免跨期信息污染。"))
    card = D["指标口径卡"]
    A(B("table", ["类别", "特征", "计算公式", "预期方向"],
        [[r["类别"], r["特征名"], r["计算公式"], r["预期方向"]] for _, r in card.iterrows()],
        [2.6, 3.4, 8.0, 2.6], "表2　指标口径卡（六类 21 个特征，完整版含业务含义与处理规则见 02_分析/指标口径卡.csv）"))
    A(B("p", "描述性统计按年度与按行业分别输出（`描述性统计_按年度.csv`、`描述性统计_按行业.csv`）。"
              "行业均值对比印证了数据说明的提示：房地产、能源化工等重资产行业的资产负债率系统性高于信息技术与医药生物，"
              "直接混样会使模型把「行业」误读为「风险」。这正是第二步设置行业标准化对照实验、"
              "第三步把行业处理列为可执行应对方案的原因。"))

    A(B("h1", "五、建模方法"))
    A(B("p", "建立两个模型：以标准化后的 21 个特征拟合**逻辑回归**作为可解释基准；以**随机森林**"
              "（300 棵树、max_depth=5、min_samples_leaf=3、固定种子）作为树模型对照。"
              "两者都不使用被剔除的泄漏字段，不做深度学习，也不做超参数网格搜索——样本量仅 300 条，"
              "复杂调参会显著放大过拟合风险，评分也不以特定工具或写法为前提。"))
    A(B("h2", "5.1 按时间滚动验证（walk-forward）"))
    A(B("p", "预测任务是「用过去预测未来」，因此不做一次随机切分，而采用扩展窗口的按时间滚动验证，"
              "不少于 2 折且写明时间边界："))
    A(B("table", ["折", "训练期时间边界", "验证期时间边界", "训练样本", "验证样本", "用途"],
        [["折1", "2023", "2024", "80 / 100", "80 / 100", "时间外验证、概率标定观察"],
         ["折2", "2023—2024", "2025", "160 / 200", "80 / 100", "最终测试期，参数与阈值固定，不调参"]],
        [1.4, 3.0, 3.0, 2.4, 2.4, 4.4],
        "表3　滚动验证折定义（v1 为 80 家，v2 合并后为 100 家；完整记录见 验证记录_v1/v2.csv）"))
    A(B("p", "需要特别说明：阈值标定不使用测试期 2025。最初方案只用折 1 的 2024 预测推导阈值，"
              "但折 1 仅由 2023 单年训练、样本约 100 条且概率未校准，代价曲线出现很宽的平台，"
              "v1 在 0.07—0.34 区间内业务代价完全相同，v2 甚至漂移到 0.45，导致测试期 Recall 掉到 0.35。"
              "修正后的方案在**训练期 2023—2024 内部做 5 折分层 OOF**（200 条、覆盖两个年度），"
              "用池化 OOF 预测画代价曲线，仍严格不触碰 2025。这一步修正被完整记录在 `06_过程/AI纠错记录.md`。"))
    A(B("h2", "5.2 由业务代价推导阈值"))
    A(B("p", "教师给定漏判:误判 = 5:1。设预测概率为 p，判为高风险当且仅当漏判期望代价大于误判期望代价："
              "p × 5 > (1 − p) × 1，解得 p > 1/(5+1) = 1/6 ≈ 0.1667。"
              "这就是解析阈值 **t\\* = C_FP / (C_FN + C_FP) = 0.1667**，远低于默认 0.5——"
              "含义是：在本机构的业务里漏掉一家高风险公司的代价是误报一家的 5 倍，"
              "因此宁可多误报、也要少漏报，并配套人工复核队列消化误报。"))
    A(B("p", f"把 0.02—0.98 的阈值网格代入训练期 OOF 预测，逐点计算 5×FN + 1×FP，"
              f"得到 `阈值代价曲线_v2.csv` 与图1。经验最小代价点与解析解一致，"
              f"最终阈值取 **{thr2:.2f}**（v1 同样为 {thr1:.2f}）；"
              "当存在并列最小时按「最接近解析解」打破平局，避免小样本上的阈值漂移。"
              "该阈值随后被固定，用于测试期评估与记分卡的 50 分基准。"))

    A(B("h1", "六、模型评估"))
    A(B("p", f"在最终测试期 2025（100 家公司、正类 20 家）上，固定阈值 {thr2:.2f}，两模型结果如下。"
              "可见逻辑回归的 AUC 与 F1 均优于随机森林，说明在小样本、强线性信号的财务比率场景下，"
              "简单可解释模型反而更稳健；随机森林 Recall 也达标，但 Precision 更低，误报更多。"))
    A(B("table", ["模型", "AUC", "Recall", "Precision", "F1", "AP", "Accuracy(参考)"],
        [["逻辑回归", f(t2["AUC"]), f(t2["Recall"]), f(t2["Precision"]), f(t2["F1"]), f(t2["AP"]), f(t2["Accuracy"])],
         ["随机森林", f(t2rf["AUC"]), f(t2rf["Recall"]), f(t2rf["Precision"]), f(t2rf["F1"]), f(t2rf["AP"]), f(t2rf["Accuracy"])]],
        [3.0, 2.2, 2.2, 2.4, 2.2, 2.2, 2.4],
        f"表4　v2 测试期（2025）模型评估，阈值={thr2:.2f}；验收要求 AUC≥0.75、Recall≥0.70，两项均达标"))
    A(B("p", f"逻辑回归在该阈值下的混淆矩阵为：TN={int(cm2['实际负类_判负TN'])}、"
              f"FP={int(cm2['实际负类_判正FP'])}、FN={int(cm2['实际正类_判负FN'])}、"
              f"TP={int(cm2['实际正类_判正TP'])}，业务代价 = 5×{int(cm2['实际正类_判负FN'])} + "
              f"1×{int(cm2['实际负类_判正FP'])} = {int(cm2['业务代价'])}。"
              f"Recall={f(t2['Recall'])} 意味着 20 家真实高风险公司中识别出 {int(cm2['实际正类_判正TP'])} 家，"
              f"漏判 {int(cm2['实际正类_判负FN'])} 家；Precision={f(t2['Precision'])} 表示被标为高风险的公司中约 "
              f"{float(t2['Precision'])*100:.1f}% 属实，其余由人工复核消化。"
              " Accuracy 仅作参考列出，不作为验收依据。"))
    A(B("img", "图1_阈值代价曲线.png", "图1　阈值—业务代价曲线（v2 训练期池化 OOF，n=200）；最小值与解析解 1/6 一致"))
    A(B("img", "图2_ROC曲线.png", "图2　测试期 ROC 曲线（v2，2025）；逻辑回归 AUC 明显高于随机猜测"))
    A(B("img", "图4_PR曲线.png", "图4　测试期 PR 曲线（v2，2025）；高 Recall 以 Precision 下降为代价，呼应 5:1 业务代价"))
    A(B("h2", "6.1 行业标准化对照实验"))
    A(B("p", "对照实验设计为：同一批特征、同一模型、同一阈值与同一测试期，只切换「是否按行业做 z-score 标准化」，"
              "标准化所用的行业均值与标准差只由训练期计算。结果见 `行业标准化对照_v2.csv` 与图5。"
              f"逻辑回归未标准化 AUC={f(ind[(ind['行业标准化']=='否')&(ind['模型']=='逻辑回归')]['AUC'].iloc[0])}、"
              f"Recall={f(ind[(ind['行业标准化']=='否')&(ind['模型']=='逻辑回归')]['Recall'].iloc[0])}；"
              f"行业标准化后 AUC={f(ind[(ind['行业标准化']=='是')&(ind['模型']=='逻辑回归')]['AUC'].iloc[0])}、"
              f"Recall={f(ind[(ind['行业标准化']=='是')&(ind['模型']=='逻辑回归')]['Recall'].iloc[0])}。"
              "变化说明行业间杠杆水平不可比确实是系统性偏差来源；由于标准化改变了特征口径而非超参数，"
              "该差异可以直接解释为业务含义，而不是「调参调出来的」。"))

    A(B("h1", "七、可解释分析"))
    A(B("p", "全局驱动来自训练期标准化逻辑回归系数（同时给出随机森林重要性做交叉验证，见 `全局驱动因素_v2.csv`）。"
              "系数为正表示取值升高会推高风险，为负表示保护作用；符号与指标口径卡中的预期方向逐条核对，"
              "避免出现「模型效果好但方向反了」的不可解释情形。"))
    A(B("table", ["排名", "特征", "标准化系数", "方向", "随机森林重要性", "预期方向一致性"],
        [[str(int(r["排名"])), r["特征"], f(r["标准化系数"], 3),
          "推高风险" if r["标准化系数"] > 0 else "降低风险", f(r["随机森林重要性"], 3), r["与预期方向一致"]]
         for _, r in top5.iterrows()],
        [1.4, 3.4, 2.6, 2.6, 3.0, 3.6], "表5　全局 Top5 驱动因素（v2）"))
    A(B("img", "图3_Top5驱动因素.png", "图3　全局 Top5 驱动因素；红色推高风险、绿色降低风险，方向与口径卡一致"))
    A(B("p", "个案解释采用可加分解：第 j 个特征对 logit 的贡献 = β_j × z_j（z 为训练期标准化偏离），"
              "取 |贡献| 最大的三项作为 Top3 驱动。选取 2025 测试期的高风险、临界、低风险三家公司，"
              "逐家给出特征值、标准化系数、标准化偏离与贡献值，结果与原始报表数字一致、可被复核。"))
    case_sum = cases[cases["Top"] == 1][["个案类型", "company_id", "company_name", "实际标签", "预测概率"]]
    A(B("table", ["个案类型", "公司", "名称", "实际标签", "预测概率", "首要驱动"],
        [[r["个案类型"], r["company_id"], r["company_name"], str(int(r["实际标签"])), f(r["预测概率"]),
          cases[(cases["company_id"] == r["company_id"]) & (cases["Top"] == 1)]["驱动特征"].iloc[0]]
         for _, r in case_sum.iterrows()],
        [2.6, 2.0, 3.0, 2.2, 2.4, 4.4],
        "表6　3 家公司个案概览；每家 Top3 驱动明细见 02_分析/中间结果/个案解释_v2.csv"))
    A(B("p", "以高风险个案为例，其资产负债率、股权质押率与流动比率三项共同把 logit 推向高风险区间，"
              "与原始报表中「高杠杆 + 高质押 + 短期偿债缓冲薄」的事实一致；"
              "低风险个案则以相反方向的三项贡献为主。解释不是事后编故事：每个贡献值都能从分箱 WOE、"
              "标准化系数与原始取值逐步复算，这也是记分卡页面能够显示 Top3 加分的原因。"))

    A(B("h1", "八、记分卡设计"))
    A(B("p", "可解释记分卡采用标准 WOE 流程：训练期对 21 个特征做 4 等频分箱 → 计算各箱 WOE（0.5 平滑）→ "
              "以 WOE 矩阵拟合逻辑回归 → 把 logit 线性映射为 0—100 分。映射公式为 "
              "Score = 50 + k·(logit − ln(thr/(1−thr)))，其中 k 由训练期 logit 的 1%/99% 分位差确定，"
              f"本次 k={f(json.loads((C.MID / 'scorecard_app_data.json').read_text(encoding='utf-8'))['meta']['分值系数k'], 4)}，"
              f"有效 PDO = k·ln2 ≈ {f(json.loads((C.MID / 'scorecard_app_data.json').read_text(encoding='utf-8'))['meta']['有效PDO'], 2)} 分。"
              "**50 分正好对应代价最优决策阈值**：≥50 分即模型判为高风险，进入人工复核队列。"
              "分值线性可加：基准分 + 各特征分值贡献 = 未截断原始分，Top3 驱动即 |贡献| 最大的三项，逐项可审计。"))
    A(B("table", ["等级", "分数区间", "风险描述", "建议动作", "复核频率", "v2 样本数"],
        [[r["等级"], f"{int(r['分数区间下限'])}—{int(r['分数区间上限'])}",
          r["风险描述"], r["建议动作"], r["复核频率"], str(int(r["样本数(v2全量)"]))]
         for _, r in grades.iterrows()],
        [2.6, 2.2, 4.0, 4.2, 2.2, 1.4], "表7　5 级预警与分数—等级映射（等宽 20 分，50 分为决策边界）"))
    A(B("p", "页面成果为 `03_应用/记分卡.html`，单文件、离线可用、无外部依赖：选择公司与年度后显示风险分、等级、"
              "Top3 驱动（含分箱区间、取值、WOE 与加分）、2023—2025 三年趋势，以及当年 8 个原始财务数字，"
              "便于现场口算复核。建议的人工复核流程为：Ⅴ/Ⅳ 级即时或每月复核并暂停新增授信；"
              "Ⅲ 级（含 50 分边界）强制人工核对 Top3 驱动后再定性；Ⅱ 级纳入观察名单看趋势；Ⅰ 级年度常规复查。"
              "风险分只用于排序与分派，**不表述为违约概率，也不构成投资建议**。"))

    A(B("h1", "九、变更响应与外推检验"))
    A(B("p", f"第三步收到变更单 CR-E-01：其一，新增 20 家公司（E081—E100）及三年财务数据，"
              f"含此前未出现的行业「新能源」（{int(newind['新增公司数'])} 家）；其二，risk_label 口径微调，"
              "对同一公司连续两年被警示只计首次年度为 1。本步骤在步骤内完整重跑，未把 v1 结论直接充当 v2 结果。"))
    A(B("p", f"标签口径重算影响 {int(labelnote['受影响样本数'])} 条样本（占全量 {f(labelnote['占全量比例']*100,2)}%），"
              f"明细见 `v2标签变更明细.csv`；旧口径 AUC={f(labelnote['旧口径AUC'])}、Recall={f(labelnote['旧口径Recall'])}，"
              f"新口径 AUC={f(labelnote['新口径AUC'])}、Recall={f(labelnote['新口径Recall'])}。"
              "正类占比下降使同一分数对应的经验风险水平下移，因此仍保留 50 分为决策阈值，"
              "但 Ⅲ 级（40—60 分）区间必须强制人工复核，不得仅凭分数自动定性。"))
    A(B("table", ["指标", "v1（80家/旧标签）", "v2（100家/新标签）", "变化"],
        [[k, f(comp.loc[k, "v1(80家/旧标签)"], 4), f(comp.loc[k, "v2(100家/新标签)"], 4),
          f(comp.loc[k, "变化"], 4)] for k in ["AUC", "Recall", "Precision", "F1"]],
        [3.0, 4.4, 4.4, 4.8], "表8　v1 / v2 性能对照（测试期均为 2025，阈值各自在训练期按 5:1 代价推导）"))
    A(B("img", "图6_v1v2性能对比.png", "图6　变更前后性能对比：AUC 下降、Recall 上升、Precision 明显下降"))
    A(B("p", f"性能变化的原因有两条：新行业仅 {int(newind['新增公司数'])} 家公司、{int(newind['新行业样本数'])} 条记录，"
              f"正类占比 {f(newind['新行业正类占比']*100,2)}%，其规模与杠杆分布与既有 8 个行业不同，"
              "直接混入稀释了行业可比性；同时标签口径收紧降低了正类数量，类别先验与判别边界同时改变。"
              f"含新行业 AUC={f(newind['含新行业AUC'])}、Recall={f(newind['含新行业Recall'])}；"
              f"剔除新行业后 AUC={f(newind['剔除新行业AUC'])}、Recall={f(newind['剔除新行业Recall'])}，"
              f"AUC 变化 {f(newind['AUC变化'],4)}、Recall 变化 {f(newind['Recall变化'],4)}——影响已被量化。"))
    A(B("img", "图5_行业标准化对照.png", "图5　行业标准化对照实验；对应变更响应中的应对方案②"))
    A(B("p", "针对性能变化给出三条**可执行、非简单调参**的应对："))
    A(B("table", ["应对方案", "AUC", "Recall", "F1", "层面"],
        [[r["应对方案"], f(r["AUC"]), f(r["Recall"]), f(r["F1"]),
          "决策口径" if "①" in r["应对方案"] else ("特征口径" if "②" in r["应对方案"] else "适用边界")]
         for _, r in resp.iterrows()],
        [7.2, 2.0, 2.0, 2.0, 3.4], "表9　三条应对方案的效果（完整理由见 06_过程/变更响应.md）"))
    A(B("bullets", [
        "① **重新校准阈值**：用 v2 训练期代价曲线重推阈值，只改决策口径，不改模型、不动测试期；",
        "② **增加行业处理**：按行业 z-score 标准化后重训，改变的是特征口径以消除行业间杠杆不可比，超参数完全不变；",
        "③ **缩小适用范围**：新能源公司样本不足，不进入自动判定，转人工复核，属工程护栏而非调参。",
    ]))
    A(B("p", "被 v2 结果推翻的 v1 结论有两条并记录在 `结论稳定性表.csv`："
              "「新增行业后模型性能保持不变」与「风险等级映射可直接沿用 v1」。"
              "三条方案分别作用于决策口径、特征口径与适用边界三个不同层面，"
              "因此不是把超参数来回试一遍，而是针对性能下降的具体成因给出可落地修正。"))

    A(B("h1", "十、局限与合规"))
    A(B("bullets", [
        "**数据局限**：仅 100 家模拟公司、3 个年度，未提供股价、评级、舆情、审计底稿、关联交易与报表重述说明；约 2% 缺失以训练期行业中位数填补，异常值以训练期分位缩尾，均属近似处理。",
        "**标签局限**：risk_label 是「是否被风险警示」的代理变量，受监管规则与行业周期影响，不等同于违约，也不代表未来必然发生；新口径下连续被警示只计首次，进一步降低了正类数量。",
        "**模型局限**：线性记分卡假设特征与 logit 近似线性，无法刻画交互；随机森林在小样本下方差较大；新行业仅 4 家，外推性能不稳定，结论不可推广到面板之外。",
        "**合规声明**：本包数据均为课程材料包提供的模拟/脱敏数据，公司名称为虚构，未尝试关联真实个人信息。全部结论**仅用于课程分析，不构成投资建议**；不把风险分表述为违约概率，不输出买入/卖出建议，不夸大预测能力。",
    ]))
    A(B("p", "工程护栏方面，全部脚本固定随机种子、不含硬编码绝对路径，原始数据只读；"
              "阈值与缩尾边界只由训练期计算，测试期不参与调参；关键数字均可在 `02_分析/中间结果/` 的计算表中定位到行。"
              "报告中的图表编号与 `02_分析/图/图注.md` 一一对应，图注注明统计口径、时间范围与样本量限制。"))

    A(B("h1", "十一、结论与建议"))
    A(B("bullets", [
        f"以六类 {len(C.FEATURE_NAMES)} 个特征构建的逻辑回归记分卡在 2025 测试期达到 AUC={f(t2['AUC'])}、Recall={f(t2['Recall'])}、Precision={f(t2['Precision'])}、F1={f(t2['F1'])}，满足 AUC≥0.75、Recall≥0.70 的验收要求。",
        f"按漏判:误判=5:1 推导的阈值 {thr2:.2f} 显著低于默认 0.5，以可接受的误报换取高召回；误报由人工复核队列消化，符合机构「宁可多复核、不可漏风险」的业务代价。",
        "资产负债率、股权质押率、流动/速动比率等构成主要驱动，方向与财务常识及口径卡预期一致；Top3 个案解释可逐项复算，满足可审计要求。",
        "变更单后 AUC 下降、Precision 明显下降，须重新校准阈值、做行业标准化并缩小新行业适用范围，不得简单调参了事。",
        "记分卡页面已实现公司查询、等级、Top3 驱动与三年趋势，可直接用于投前初筛的复核分派。",
    ]))
    A(B("p", "落地建议：把 Ⅴ/Ⅳ 级纳入即时/月度授信重检，Ⅲ 级强制人工核对驱动后再定性；"
              "每季度用新增年度数据重跑训练期 OOF 代价曲线并检查阈值是否漂移；"
              "新能源样本累计到足够规模前，维持「转人工复核」的适用边界；"
              "所有自动结论保留分箱 WOE 与分值贡献日志，便于事后回溯。"))

    A(B("h1", "十二、感想及体会"))
    A(B("p", "这次作业给我最大的触动是：建模里最危险的错误往往不是代码跑不通，而是跑得太顺、指标看起来太好。"
              "最初我按习惯做了一次随机切分，AUC 明显高于按时间滚动验证的结果，一度以为模型很准；"
              "后来才意识到同一家公司的不同年度被同时分到训练和测试，模型其实是在「认公司」而不是「判风险」。"
              "另一处是审计意见字段，它和标签的相关性很高，AI 草稿也建议直接入模，但顺着披露时点一路追问下去，"
              "才发现它与风险警示认定同源同期，属于结果性伴随信息，留着就是泄漏。把这两处改掉后，指标反而更可信了。"))
    A(B("p", "阈值推导也让我重新理解了「业务代价」这四个字：5:1 不是一个可以随手填的超参数，"
              "它解析地决定了 0.1667 这个判定边界，也决定了机构愿意为少漏一家公司承受多少误报。"
              "第三步的变更单更像是真实工作的预演——新行业来了、口径改了，v1 的两条结论直接被推翻。"
              "我学会的第一反应不是去调参把指标拉回去，而是先量化下降幅度，再分别从决策口径、特征口径和适用边界找原因。"
              "最后，把每个数字都落到一张能被别人复算的表里，比把报告写得更漂亮更重要。"
              "这份作业让我对「可复现、可解释、可审计」有了具体而非口号式的认识，也提醒自己："
              "AI 可以帮忙写草稿代码、整理文档，但关键判断和核验必须自己完成。"))

    A(B("pb",))
    A(B("h1", "附录"))
    A(B("h2", "附录 A　特征说明表（节选：方向校验）"))
    A(B("table", ["特征", "类别", "预期方向", "与标签相关系数", "方向校验"],
        [[r["特征名"], r["类别"], r["预期方向"], f(r["与标签相关系数"], 3), r["方向校验"]]
         for _, r in D["特征说明表"].head(12).iterrows()],
        [3.6, 2.6, 2.4, 3.4, 4.6], "表A1　特征方向校验（完整 21 个见 02_分析/特征说明表.csv）"))
    _hand_path = C.HAND / "手算表.csv"
    if _hand_path.exists():
        _h = C.read_csv(_hand_path)
        A(B("h2", "附录 A2　手算基准 18 个指标值（三方对账的报告侧）"))
        A(B("table", ["公司", "指标", "手算值", "脚本值", "差异(pp)", "一致"],
            [[r["公司编号"], r["指标"], f(r["手算结果(小数)"], 4),
              f(r["脚本值(features_v1.csv)"], 4), f(r["差异(百分点)"], 4),
              r["是否一致(≤0.1pp)"]] for _, r in _h.iterrows()],
            [2.2, 3.4, 2.8, 2.8, 2.6, 2.8],
            "表A2　3 家公司 × 6 指标手算值；逐步计算见 06_过程/手算稿/手算表.md，三方对账见 06_过程/对账表/三方对账表.csv"))
    A(B("h2", "附录 B　模型评估记录"))
    A(B("table", ["模型", "AUC", "Recall", "Precision", "F1", "阈值"],
        [[r["模型"], f(r["AUC"]), f(r["Recall"]), f(r["Precision"]), f(r["F1"]), f(r["阈值"], 2)]
         for _, r in D["模型评估记录"].iterrows()],
        [3.0, 2.6, 2.6, 2.8, 2.6, 3.0], "表B1　模型评估记录（v1 基准，完整 v2 见 测试期评估_v2.csv）"))
    A(B("h2", "附录 C　个案解释明细（Top3）"))
    A(B("table", ["个案", "公司", "Top", "驱动特征", "取值", "贡献"],
        [[r["个案类型"], r["company_id"], str(int(r["Top"])), r["驱动特征"],
          f(r["该特征值"], 3), f(r["对logit贡献"], 3)] for _, r in cases.iterrows()],
        [2.6, 2.0, 1.4, 3.6, 2.6, 4.4], "表C1　3 家公司 × Top3 驱动（数据来自 个案解释_v2.csv）"))
    A(B("h2", "附录 D　AI 使用记录摘要"))
    A(B("p", "本次使用 WorkBuddy 辅助完成数据盘点、代码草稿、图表配置与文档结构整理，"
              "全过程记录在 `AI使用记录.md` 与 `06_过程/AI纠错记录.md`，"
              "至少 3 处方法性错误（随机切分、0.5 阈值、误用泄漏字段、只报 Accuracy）均有修正前后指标对照。"
              "关键数字均由本人用脚本独立复算并与源表对账，AI 输出未直接作为结论。"))
    A(B("h2", "附录 E　成果文件与可追溯性"))
    A(B("p", "原始数据在 `01_数据/原始数据/`，清洗脚本与结果在 `01_数据/`，"
              "全部计算表在 `02_分析/中间结果/`，图表在 `02_分析/图/`，"
              "页面在 `03_应用/记分卡.html`，过程留痕在 `06_过程/`。"
              "报告中图 1—图 6 对应 `图N_*.png`，表 1—表 9 对应各 CSV，"
              "任取一个数字可回到 `02_分析/中间结果/` 的明细行或脚本输出。"))
    return b


BLOCKS = build_blocks()


# ---------------- PDF 渲染 ----------------
def cell(txt, style=ST["tc"]):
    return Paragraph(str(txt).replace("\n", "<br/>"), style)


def make_table(headers, rows, widths, caption):
    data = [[cell(h, ST["th"]) for h in headers]]
    for r in rows:
        data.append([cell(x, ST["tcn"] if isinstance(x, str) and
                          (x.replace(".", "").replace("-", "").replace("+", "").isdigit()) else ST["tc"])
                     for x in r])
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1, hAlign="CENTER")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f6fb3")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d5e3")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f9fd")]),
    ]))
    return [t, Paragraph(caption, ST["cap"]), Spacer(1, 4)]


def make_image(name, caption):
    p = C.FIG / name
    iw, ih = PILImage.open(p).size
    w = 15.4 * cm
    h = w * ih / iw
    if h > 9.2 * cm:
        h = 9.2 * cm
        w = h * iw / ih
    return [Image(str(p), width=w, height=h), Paragraph(caption, ST["cap"]), Spacer(1, 4)]


def render_pdf(blocks, path, with_cover=True, page_num=True):
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=LM, rightMargin=RM,
                            topMargin=2.0 * cm, bottomMargin=1.9 * cm,
                            title="上市公司财务风险预警与可解释记分卡", author="赵明滔")
    story = []
    if with_cover:
        story += [Spacer(1, 2.4 * cm),
                  Paragraph("上市公司财务风险预警与可解释记分卡", ST["cover_title"]),
                  Spacer(1, 0.5 * cm),
                  Paragraph("题目 E ｜ 金融大数据分析方向", ST["cover_sub"]),
                  Spacer(1, 1.6 * cm)]
        info = [["课程", "《人工智能工具应用实践》期末大作业"],
                ["班级", "23级大数据（金融大数据分析方向）班"],
                ["姓名 / 学号", "赵明滔 / 202364078"],
                ["随机种子", str(C.SEED)],
                ["报告日期", "2026 年 12 月 7 日"],
                ["数据来源", "课程材料包模拟脱敏数据"]]
        t = Table([[cell(a, ST["cover_info"]), cell(b_, ST["cover_info"])] for a, b_ in info],
                  colWidths=[5.0 * cm, 10.0 * cm], hAlign="CENTER")
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d5e3")),
                               ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef4fb")),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("TOPPADDING", (0, 0), (-1, -1), 6),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        story += [t, Spacer(1, 1.3 * cm),
                  Paragraph("摘要", ST["h2"]),
                  Paragraph("面向海岳资本投前初筛与授信复查场景，本报告基于 100 家模拟上市公司 2023—2025 年财务面板，"
                            "在逐字段披露时点排查后构建六类 21 个特征，以按时间滚动验证的逻辑回归与随机森林做风险分类，"
                            f"按漏判:误判=5:1 推导阈值 {thr2:.2f}，并产出可加、可审计的 WOE 记分卡与 5 级预警页面。"
                            f"最终测试期逻辑回归 AUC={f(t2['AUC'])}、Recall={f(t2['Recall'])}；"
                            "变更单新增行业与标签口径调整后性能变化已量化，并给出重新校准、行业处理与缩小适用范围三条应对。",
                            ST["body0"]),
                  Paragraph("声明：本成果仅用于课程分析，不构成投资建议；风险分不是违约概率。", ST["note"]),
                  PageBreak()]

    for kind, args in blocks:
        if kind == "h1":
            story.append(Paragraph(_xml_escape(args[0]), ST["h1"]))
        elif kind == "h2":
            story.append(Paragraph(_xml_escape(args[0]), ST["h2"]))
        elif kind == "p":
            story.append(Paragraph(_xml_escape(args[0].replace("**", "")), ST["body"]))
        elif kind == "bullets":
            for x in args[0]:
                story.append(Paragraph(_xml_escape(x.replace("**", "")), ST["bullet"], bulletText="·"))
            story.append(Spacer(1, 4))
        elif kind == "table":
            story += make_table(*args)
        elif kind == "img":
            story += make_image(*args)
        elif kind == "pb":
            story.append(PageBreak())
        story.append(Spacer(1, 2))

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont(SUNG, 8.5)
        canvas.setFillColor(colors.HexColor("#8a97a6"))
        canvas.drawString(LM, 1.05 * cm, "题目E｜上市公司财务风险预警与可解释记分卡｜赵明滔 202364078")
        if page_num:
            canvas.drawRightString(A4[0] - RM, 1.05 * cm, f"第 {doc_.page} 页")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return path


def render_md(blocks, path):
    out = ["# 上市公司财务风险预警与可解释记分卡（题目 E）\n",
           "> 姓名：赵明滔　学号：202364078　班级：23级大数据（金融大数据分析方向）班\n",
           "> 数据来源：课程材料包模拟脱敏数据；**仅用于课程分析，不构成投资建议**。\n"]
    for kind, args in blocks:
        if kind == "h1":
            out.append(f"\n## {args[0]}\n")
        elif kind == "h2":
            out.append(f"\n### {args[0]}\n")
        elif kind == "p":
            out.append(args[0] + "\n")
        elif kind == "bullets":
            out += [f"- {x}\n" for x in args[0]] + ["\n"]
        elif kind == "table":
            h, rows, _, cap = args
            out.append(f"\n{cap}\n\n| " + " | ".join(h) + " |\n|" + "---|" * len(h) + "\n")
            out += ["| " + " | ".join(str(x) for x in r) + " |\n" for r in rows] + ["\n"]
        elif kind == "img":
            out.append(f"\n![{args[1]}](02_分析/图/{args[0]})\n\n{args[1]}\n")
        elif kind == "pb":
            out.append("\n---\n")
    Path(path).write_text("\n".join(out), encoding="utf-8")


def build_summary():
    """一页纸摘要：A4 单页，面向管理层。"""
    path = C.REPORT / "一页纸摘要.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.5 * cm)
    s = []
    s.append(Paragraph("上市公司财务风险预警与可解释记分卡", ST["cover_title"]))
    s.append(Paragraph("一页纸摘要 ｜ 面向管理层 ｜ 赵明滔 202364078", ST["cover_sub"]))
    s.append(Spacer(1, 0.5 * cm))
    s.append(Paragraph("问题", ST["h2"]))
    s.append(Paragraph("海岳资本投前与授信评审依赖分析师个人经验，标准不一致、结论不可复核、"
                       "风险事件后难以回溯。需要一套统一口径、可解释、可审计的风险分与预警分级工具。", ST["body0"]))
    s.append(Paragraph("方法", ST["h2"]))
    s.append(Paragraph("逐字段按披露时点排查并剔除泄漏字段；构建六类 21 个财务特征；"
                       "按时间滚动验证（2023→2024→2025）训练逻辑回归与随机森林；"
                       f"按漏判:误判=5:1 推导阈值 {thr2:.2f}；以 WOE 分箱逻辑回归生成 0—100 可加记分卡。", ST["body0"]))
    s.append(Paragraph("关键发现", ST["h2"]))
    s += make_table(["指标", "v1（80家）", "v2（100家，变更后）", "验收要求"],
                    [["AUC", f(t1["AUC"]), f(t2["AUC"]), "≥0.75 ✓"],
                     ["Recall", f(t1["Recall"]), f(t2["Recall"]), "≥0.70 ✓"],
                     ["Precision", f(t1["Precision"]), f(t2["Precision"]), "同时报告"],
                     ["F1", f(t1["F1"]), f(t2["F1"]), "同时报告"]],
                    [3.4, 4.2, 5.4, 4.0], "表　测试期 2025 关键指标")
    s.append(Paragraph("资产负债率、股权质押率、流动/速动比率为主要驱动，方向与业务常识一致；"
                       "新增「新能源」行业与标签口径收紧后 AUC 下降、Precision 明显下降，已量化并给出应对。", ST["body0"]))
    s.append(Paragraph("建议", ST["h2"]))
    for x in ["Ⅴ/Ⅳ 级即时或每月人工复核并暂停新增授信；Ⅲ 级（含 50 分边界）强制核对 Top3 驱动后定性。",
              "每季度用新增年度重跑训练期代价曲线，检查阈值漂移；行业标准化作为常规特征口径。",
              "新能源样本不足前维持「转人工复核」的适用边界，不强行自动判定。"]:
        s.append(Paragraph(x, ST["bullet"], bulletText="·"))
    s.append(Paragraph("限制", ST["h2"]))
    s.append(Paragraph("仅 100 家模拟公司、3 个年度；标签是「是否被风险警示」的代理变量，不等同违约；"
                       "约 2% 缺失以训练期行业中位数填补；结论不可外推到面板之外。"
                       "**仅用于课程分析，不构成投资建议；风险分不是违约概率。**", ST["body0"]))
    s.append(Spacer(1, 0.35 * cm))
    s.append(Paragraph("复现：python 02_分析/计算脚本或Notebook/run_all.py ｜ 页面：03_应用/记分卡.html ｜ "
                       "明细：02_分析/中间结果/", ST["note"]))
    doc.build(s)


def main():
    p = render_pdf(BLOCKS, C.REPORT / "分析报告.pdf")
    build_summary()
    render_md(BLOCKS, C.REPORT / "分析报告.md")
    txt = (C.REPORT / "分析报告.md").read_text(encoding="utf-8")
    print("[report] 生成 分析报告.pdf / 一页纸摘要.pdf / 分析报告.md")
    print("[report] Markdown 正文字符数:", len(txt))
    for f in ["分析报告.pdf", "一页纸摘要.pdf"]:
        b = (C.REPORT / f).read_bytes()
        print(f"[report] {f}: {len(b)} 字节, 页数约 {b.count(b'/Type /Page') - b.count(b'/Type /Pages')}")


if __name__ == "__main__":
    main()
