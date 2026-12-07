# -*- coding: utf-8 -*-
"""
05 可视化（S3）
作者：赵明滔 学号：202364078 ｜ 随机种子 20261015

输出 6 张 PNG：阈值-代价曲线、ROC、PR、Top5 驱动、行业标准化对照、v1/v2 对比。
规格：150 dpi、宽度 ≥1200 px、中文与负号正常、每张图配图注（见 图/图注.md）。
"""
from pathlib import Path
import sys, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import common as C

# ---- 中文字体配置 ----
_names = {f.name for f in fm.fontManager.ttflist}
for _n in ["Microsoft YaHei", "SimHei", "SimSun", "Noto Sans CJK SC", "WenQuanYi Micro Hei"]:
    if _n in _names:
        plt.rcParams["font.sans-serif"] = [_n]
        break
else:
    _cands = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "simhei.ttf",
              Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
              Path("/System/Library/Fonts/PingFang.ttc")]
    for _p in _cands:
        if _p.exists():
            fm.fontManager.addfont(str(_p))
            plt.rcParams["font.sans-serif"] = [fm.FontProperties(fname=str(_p)).get_name()]
            break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 11
plt.rcParams["figure.dpi"] = 150

BLUE, ORANGE, GREEN, GRAY, RED = "#2F6FB3", "#E08A2E", "#3F9C6D", "#8C8C8C", "#C0504D"


def newfig(w=10, h=6):
    fig, ax = plt.subplots(figsize=(w, h))
    return fig, ax


def finish(fig, ax, name, title, xlabel, ylabel, caption):
    ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3, linestyle="--")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(C.FIG / name, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return f"### {name}\n\n**标题**：{title}\n\n**图注**：{caption}\n"


def main():
    notes = ["# 图注（每张图支持的结论）\n",
             "全部图片由 `02_分析/计算脚本或Notebook/05_plots.py` 生成，150 dpi、宽 ≥1200 px，"
             "数据来自 `02_分析/中间结果/` 同口径计算表；重跑结果一致。\n"]
    meta1 = __import__("json").loads((C.MID / "model_meta_v1.json").read_text(encoding="utf-8"))
    meta2 = __import__("json").loads((C.MID / "model_meta_v2.json").read_text(encoding="utf-8"))
    thr = meta2["阈值"]

    # 图1 阈值-代价曲线（训练期 2023—2024 池化 OOF）
    cur = C.read_csv(C.MID / "阈值代价曲线_v2.csv")
    fig, ax = newfig()
    ax.plot(cur["阈值"], cur["业务代价"], color=BLUE, lw=2.2, label="业务代价 = 5×漏判FN + 1×误判FP")
    ax.plot(cur["阈值"], cur["漏判FN"] * 5, color=RED, lw=1.4, ls="--", label="漏判代价分量（5×FN）")
    ax.plot(cur["阈值"], cur["误判FP"], color=GREEN, lw=1.4, ls="--", label="误判代价分量（1×FP）")
    ax.axvline(thr, color=ORANGE, lw=2, ls="-.", label=f"最终阈值 {thr:.2f}")
    ax.axvline(meta2["理论阈值"], color=GRAY, lw=1.4, ls=":", label=f"解析解 1/6≈{meta2['理论阈值']:.4f}")
    ax.legend(fontsize=9, frameon=False)
    ax.set_xlim(0, 1)
    notes.append(finish(fig, ax, "图1_阈值代价曲线.png",
                        "图1　阈值—业务代价曲线（v2 训练期 2023—2024 池化 OOF，n=200）",
                        "分类阈值（概率）", "业务代价（加权误判数）",
                        "代价曲线在 0.17 处取得最小值，与解析解 1/(1+5)=0.1667 一致，"
                        "支持『不使用默认 0.5 阈值』的结论；阈值仅由训练期推导，测试期 2025 未参与。"
                        "局限：训练期 OOF 样本 200 条，代价平台较窄，小样本下标定存在不确定性。"))

    # 图2 ROC（v2 测试期 2025）
    pred = C.read_csv(C.MID / "测试期预测明细_v2.csv")
    y = pred["真实标签"].to_numpy(int)
    fig, ax = newfig(9, 6.4)
    for col, color, label in [("逻辑回归概率", BLUE, "逻辑回归"), ("随机森林概率", ORANGE, "随机森林")]:
        p = pred[col].to_numpy()
        roc = C.read_csv(C.MID / "ROC曲线数据_v2.csv") if col == "逻辑回归概率" else None
        if roc is not None:
            ax.plot(roc["FPR"], roc["TPR"], color=color, lw=2.2,
                    label=f"{label}（AUC={roc_auc_score(y, p):.4f}）")
        else:
            from sklearn.metrics import roc_curve
            fpr, tpr, _ = roc_curve(y, p)
            ax.plot(fpr, tpr, color=color, lw=2.2, label=f"{label}（AUC={roc_auc_score(y, p):.4f}）")
    ax.plot([0, 1], [0, 1], color=GRAY, ls="--", lw=1.2, label="随机猜测")
    ax.legend(fontsize=10, frameon=False, loc="lower right")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
    notes.append(finish(fig, ax, "图2_ROC曲线.png",
                        "图2　测试期 ROC 曲线（v2，2025 年，n=100）",
                        "假正率 FPR", "真正率 TPR（Recall）",
                        "逻辑回归在 2025 测试期 AUC 达 0.8425，明显高于随机猜测，"
                        "支持『模型具备可接受的排序能力』；曲线样本与 测试期评估_v2.csv 完全一致。"
                        "局限：测试期仅 100 条、正类 20 条，AUC 置信区间较宽。"))

    # 图3 Top5 驱动
    top5 = C.read_csv(C.MID / "全局驱动Top5_v2.csv")
    t5 = top5.iloc[::-1]
    colors = [RED if v > 0 else GREEN for v in t5["标准化系数"]]
    fig, ax = newfig(9, 5.6)
    ax.barh(t5["特征"], t5["标准化系数"], color=colors, alpha=0.9)
    ax.axvline(0, color=GRAY, lw=1)
    for i, (v, n) in enumerate(zip(t5["标准化系数"], t5["特征"])):
        ax.text(v + (0.02 if v >= 0 else -0.02), i, f"{v:+.3f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=9)
    ax.set_xlim(min(t5["标准化系数"]) * 1.35, max(t5["标准化系数"]) * 1.45)
    notes.append(finish(fig, ax, "图3_Top5驱动因素.png",
                        "图3　全局 Top5 驱动因素（v2 训练期标准化逻辑回归系数）",
                        "标准化回归系数（正=推高风险）", "特征",
                        "资产负债率与股权质押率为主要推高风险因素，流动比率/速动比率等为保护因素，"
                        "方向与 指标口径卡.csv 的预期方向一致，支持『解释可被复核』；"
                        "红色为推高风险、绿色为降低风险（避免红绿语义混淆，已用文字标注）。"
                        "局限：系数为线性模型全局平均效应，不代表单个公司的因果作用。"))

    # 图4 PR 曲线
    pr = C.read_csv(C.MID / "PR曲线数据_v2.csv")
    fig, ax = newfig(9, 6.2)
    ax.plot(pr["Recall"], pr["Precision"], color=BLUE, lw=2.2,
            label=f"逻辑回归（AP={meta2['评估'][0]['AP']:.4f}）")
    ax.axhline(y.mean(), color=GRAY, ls="--", lw=1.2, label=f"随机基线（正类占比 {y.mean():.2%}）")
    ax.axvline(thr, color=ORANGE, ls="-.", lw=1.2)
    ax.legend(fontsize=10, frameon=False)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
    notes.append(finish(fig, ax, "图4_PR曲线.png",
                        "图4　测试期 Precision—Recall 曲线（v2，2025 年）",
                        "Recall（召回率）", "Precision（精确率）",
                        "正类占比仅 20%，PR 曲线显示高 Recall 必然伴随 Precision 下降，"
                        "支持『以 5:1 代价换取高召回、并配套人工复核』的业务设计；"
                        "橙色竖线标出最终决策阈值对应的工作点。局限：小样本下曲线阶梯明显。"))

    # 图5 行业标准化对照
    ind = C.read_csv(C.MID / "行业标准化对照_v2.csv")
    fig, ax = newfig(9, 5.6)
    labels, x = [], np.arange(4)
    vals_auc, vals_rec = [], []
    for (std, model), g in ind.groupby(["行业标准化", "模型"], sort=False):
        labels.append(f"{model}\n{'行业标准化' if std == '是' else '未标准化'}")
        vals_auc.append(float(g["AUC"].iloc[0])); vals_rec.append(float(g["Recall"].iloc[0]))
    w = 0.36
    ax.bar(x - w / 2, vals_auc, w, color=BLUE, label="AUC")
    ax.bar(x + w / 2, vals_rec, w, color=ORANGE, label="Recall")
    for i, (a, b) in enumerate(zip(vals_auc, vals_rec)):
        ax.text(i - w / 2, a + 0.012, f"{a:.3f}", ha="center", fontsize=9)
        ax.text(i + w / 2, b + 0.012, f"{b:.3f}", ha="center", fontsize=9)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylim(0, 1.15); ax.legend(fontsize=10, frameon=False)
    notes.append(finish(fig, ax, "图5_行业标准化对照.png",
                        "图5　行业标准化对照实验（v2，测试期 2025）",
                        "模型 × 特征口径", "指标值（0—1）",
                        "按行业 z-score 标准化改变的是特征口径而非超参数；"
                        "两模型 AUC/Recall 的变化量化了『不同行业杠杆天然不可比』的影响，"
                        "对应变更响应中的应对方案②；柱上数值与 行业标准化对照_v2.csv 一致。"
                        "局限：新能源仅 4 家，行业均值/标准差估计不稳定。"))

    # 图6 v1/v2 性能对比
    comp = C.read_csv(C.MID / "v1_v2性能对照.csv")
    comp = comp[comp["指标"].isin(["AUC", "Recall", "Precision", "F1"])]
    fig, ax = newfig(9, 5.6)
    xx = np.arange(len(comp)); w = 0.36
    ax.bar(xx - w / 2, comp["v1(80家/旧标签)"], w, color=BLUE, label="v1（80 家 / 旧标签）")
    ax.bar(xx + w / 2, comp["v2(100家/新标签)"], w, color=ORANGE, label="v2（100 家 / 新标签）")
    for i, (a, b) in enumerate(zip(comp["v1(80家/旧标签)"], comp["v2(100家/新标签)"])):
        ax.text(i - w / 2, a + 0.015, f"{a:.3f}", ha="center", fontsize=9)
        ax.text(i + w / 2, b + 0.015, f"{b:.3f}", ha="center", fontsize=9)
    ax.set_xticks(xx); ax.set_xticklabels(comp["指标"])
    ax.set_ylim(0, 1.15); ax.legend(fontsize=10, frameon=False)
    notes.append(finish(fig, ax, "图6_v1v2性能对比.png",
                        "图6　变更前后 v1 / v2 性能对比（测试期均为 2025）",
                        "评估指标", "指标值（0—1）",
                        "新增 20 家公司（含新行业）与标签口径收紧后，AUC 由 0.9088 降至 0.8425、"
                        "Recall 由 0.8571 升至 0.9500，Precision 明显下降，支持『性能变化需量化并给出应对』；"
                        "数值与 v1_v2性能对照.csv 一致。局限：两版正类占比不同，Precision 不可直接等同比较。"))

    (C.FIG / "图注.md").write_text("\n".join(notes), encoding="utf-8")
    print("[05] 6 张图已生成 ->", C.FIG)


if __name__ == "__main__":
    main()
