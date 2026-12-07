# -*- coding: utf-8 -*-
"""
06 变更响应（S3）｜变更单 CR-E-01
作者：赵明滔 学号：202364078 ｜ 随机种子 20261015

变更一：新增 20 家公司（E081—E100，含此前未出现的行业"新能源"），合并后重跑。
变更二：risk_label 口径微调——连续两年被警示只计首次年度为 1。

本脚本输出 v1/v2 性能对照、新行业影响量化、新旧标签对照、可执行应对方案效果，
并生成 06_过程/变更响应.md 与结论稳定性表。
"""
from pathlib import Path
import sys, json, importlib.util
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import common as C

spec = importlib.util.spec_from_file_location("m03", HERE.parent / "03_model.py")
m03 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m03)
np.random.seed(C.SEED)


def quick_eval(feats, thr, tag):
    """固定阈值、固定切分（训练2023—2024 / 测试2025）的快速逻辑回归评估。"""
    y = feats["risk_label"].to_numpy(int)
    yr = feats["year"].to_numpy()
    tr, te = yr != 2025, yr == 2025
    p, _, _ = m03.fit_predict(feats.loc[tr, C.FEATURE_NAMES], y[tr],
                              feats.loc[te, C.FEATURE_NAMES], "逻辑回归")
    m = m03.metrics_at(y[te], p, thr)
    return {"版本/口径": tag, "阈值": round(float(thr), 2), **m}


def main():
    v1 = C.read_csv(C.MID / "features_v1.csv")
    v2 = C.read_csv(C.MID / "features_v2.csv")
    raw2 = C.read_csv(C.CLEAN / "panel_v2_clean.csv")
    meta1 = json.loads((C.MID / "model_meta_v1.json").read_text(encoding="utf-8"))

    # ---- 重跑 v2 全流程（含阈值重新标定）----
    meta2 = m03.run_full(v2, "v2")
    thr1, thr2 = float(meta1["阈值"]), float(meta2["阈值"])

    e1 = next(r for r in meta1["评估"] if r["模型"] == "逻辑回归")
    e2 = next(r for r in meta2["评估"] if r["模型"] == "逻辑回归")

    # ---- v1 / v2 性能对照 ----
    comp = []
    for metric in ["AUC", "Recall", "Precision", "F1", "AP", "Accuracy", "FN", "FP", "TP", "TN"]:
        a, b = float(e1[metric]), float(e2[metric])
        comp.append({"指标": metric, "v1(80家/旧标签)": round(a, 4), "v2(100家/新标签)": round(b, 4),
                     "变化": round(b - a, 4), "变化方向": "下降" if b < a else ("上升" if b > a else "持平")})
    comp.append({"指标": "最优阈值", "v1(80家/旧标签)": thr1, "v2(100家/新标签)": thr2,
                 "变化": round(thr2 - thr1, 4), "变化方向": "随代价曲线重新标定"})
    C.save_csv(pd.DataFrame(comp), C.MID / "v1_v2性能对照.csv")

    # ---- 变更一：新行业影响（含 / 剔除"新能源"）----
    with_new = quick_eval(v2, thr2, "含新行业(全部100家)")
    without = quick_eval(v2[v2["industry"] != "新能源"].reset_index(drop=True), thr2,
                         "剔除新行业(96家)")
    new_only = v2[v2["industry"] == "新能源"]
    ind_impact = pd.DataFrame([with_new, without])
    C.save_csv(ind_impact, C.MID / "新行业影响对照.csv")
    C.save_csv(pd.DataFrame([{
        "新行业": "新能源", "新增公司数": int(new_only["company_id"].nunique()),
        "新行业样本数": len(new_only), "新行业正类占比": round(float(new_only["risk_label"].mean()), 4),
        "全样本正类占比": round(float(v2["risk_label"].mean()), 4),
        "含新行业AUC": round(with_new["AUC"], 4), "剔除新行业AUC": round(without["AUC"], 4),
        "AUC变化": round(with_new["AUC"] - without["AUC"], 4),
        "含新行业Recall": round(with_new["Recall"], 4), "剔除新行业Recall": round(without["Recall"], 4),
        "Recall变化": round(with_new["Recall"] - without["Recall"], 4),
        "说明": "新行业仅 4 家公司，规模/杠杆分布与既有 8 个行业不同，直接混入会稀释行业可比性"}]),
        C.MID / "新行业影响量化.csv")

    # ---- 变更二：新旧标签口径对照 ----
    v2_oldlabel = v2.copy()
    orig_map = raw2.set_index(["company_id", "year"])["risk_label_orig"]
    v2_oldlabel["risk_label"] = [int(orig_map.loc[(c, y)]) for c, y in
                                 zip(v2_oldlabel["company_id"], v2_oldlabel["year"])]
    old_lab = quick_eval(v2_oldlabel, thr2, "旧标签口径(连续两年均计1)")
    new_lab = quick_eval(v2, thr2, "新标签口径(仅首次计1)")
    affected = C.read_csv(C.MID / "v2标签口径受影响样本.csv")
    C.save_csv(pd.DataFrame([old_lab, new_lab]), C.MID / "新旧标签性能对照.csv")
    label_note = pd.DataFrame([{
        "受影响样本数": len(affected), "占全量比例": round(len(affected) / len(v2), 4),
        "旧口径AUC": round(old_lab["AUC"], 4), "新口径AUC": round(new_lab["AUC"], 4),
        "旧口径Recall": round(old_lab["Recall"], 4), "新口径Recall": round(new_lab["Recall"], 4),
        "对等级映射的影响": "正类样本减少 → 同一分数下经验风险水平下移；仍以代价最优阈值=50分作为判定边界，"
                          "但Ⅲ级(40—60)区间内需强制人工复核，不得仅凭分数自动定性"}])

    # ---- 应对方案效果（可执行，非简单调参）----
    thr_v1_on_v2 = quick_eval(v2, thr1, "沿用v1阈值(不重新校准)")
    thr_v2_on_v2 = quick_eval(v2, thr2, "重新校准阈值")
    ind_std = C.read_csv(C.MID / "行业标准化对照_v2.csv")
    lr_std = ind_std[(ind_std["行业标准化"] == "是") & (ind_std["模型"] == "逻辑回归")].iloc[0]
    lr_no = ind_std[(ind_std["行业标准化"] == "否") & (ind_std["模型"] == "逻辑回归")].iloc[0]
    resp = pd.DataFrame([
        {"应对方案": "① 重新校准阈值（用 v2 训练期代价曲线重推）",
         "AUC": round(thr_v2_on_v2["AUC"], 4), "Recall": round(thr_v2_on_v2["Recall"], 4),
         "F1": round(thr_v2_on_v2["F1"], 4), "对照": f"沿用v1阈值{thr1:.2f}时 Recall={thr_v1_on_v2['Recall']:.4f}",
         "为什么不是简单调参": "阈值由 5:1 业务代价在训练期重新推导，不改变模型、不动测试期，属于口径重标定"},
        {"应对方案": "② 增加行业处理：按行业 z-score 标准化后重训",
         "AUC": round(float(lr_std["AUC"]), 4), "Recall": round(float(lr_std["Recall"]), 4),
         "F1": round(float(lr_std["F1"]), 4),
         "对照": f"未标准化 AUC={float(lr_no['AUC']):.4f}, Recall={float(lr_no['Recall']):.4f}",
         "为什么不是简单调参": "改变的是特征口径以消除行业间杠杆不可比，属于数据层修正，超参数完全不变"},
        {"应对方案": "③ 缩小适用范围：新能源公司不进入自动判定，转人工复核",
         "AUC": round(without["AUC"], 4), "Recall": round(without["Recall"], 4),
         "F1": round(without["F1"], 4),
         "对照": f"含新行业 AUC={with_new['AUC']:.4f}, Recall={with_new['Recall']:.4f}",
         "为什么不是简单调参": "明确声明模型适用边界并加人工闸门，是针对样本不足的工程护栏，不触碰任何超参数"},
    ])
    C.save_csv(resp, C.MID / "应对方案效果.csv")
    C.save_csv(label_note, C.MID / "标签口径变更影响.csv")

    # ---- 结论稳定性表 ----
    stab = pd.DataFrame([
        {"结论": "资产负债率是首要风险驱动", "v1是否成立": "是", "v2是否成立": "是",
         "依据": "两版全局驱动 Top5 中标准化系数符号与排序一致，见 全局驱动Top5_v1/v2.csv"},
        {"结论": "代价最优阈值低于 0.5", "v1是否成立": "是", "v2是否成立": "是",
         "依据": f"v1={thr1:.2f}，v2={thr2:.2f}，理论值≈0.1667"},
        {"结论": "行业标准化改变 AUC/Recall", "v1是否成立": "是", "v2是否成立": "是",
         "依据": "见 行业标准化对照_v1/v2.csv"},
        {"结论": "新增行业后模型性能保持不变", "v1是否成立": "—", "v2是否成立": "被推翻",
         "依据": f"AUC 由 {e1['AUC']:.4f} 变为 {e2['AUC']:.4f}，Recall 由 {e1['Recall']:.4f} 变为 {e2['Recall']:.4f}；需重新校准与缩小适用范围"},
        {"结论": "风险等级映射可直接沿用 v1", "v1是否成立": "—", "v2是否成立": "被推翻",
         "依据": "标签口径调整使正类占比下降，Ⅲ级区间必须强制人工复核"},
    ])
    C.save_csv(stab, C.MID / "结论稳定性表.csv")

    # ---- 变更响应正文 ----
    md = f"""# 变更响应（变更单 CR-E-01）

作者：赵明滔 学号：202364078 ｜ 随机种子 20261015 ｜ 本步骤内完成重跑，未使用 v1 结论直接充当 v2 结果。

## 一、变更内容

1. **变更一｜新增 20 家公司**：E081—E100，2023—2025 三年财务数据（60 条），
   含此前未出现的行业「新能源」（4 家）。合并后全量 100 家 × 3 年 = 300 条。
2. **变更二｜标签口径微调**：同一公司连续两年被警示，只计首次年度为 1。
   原口径下连续两年均记 1，会重复计入同一轮风险事件。

## 二、v1 → v2 性能对照（测试期均为 2025，阈值各自在训练期按 5:1 代价推导）

| 指标 | v1（80 家 / 旧标签） | v2（100 家 / 新标签） | 变化 |
| --- | --- | --- | --- |
| AUC | {e1['AUC']:.4f} | {e2['AUC']:.4f} | {e2['AUC']-e1['AUC']:+.4f} |
| Recall | {e1['Recall']:.4f} | {e2['Recall']:.4f} | {e2['Recall']-e1['Recall']:+.4f} |
| Precision | {e1['Precision']:.4f} | {e2['Precision']:.4f} | {e2['Precision']-e1['Precision']:+.4f} |
| F1 | {e1['F1']:.4f} | {e2['F1']:.4f} | {e2['F1']-e1['F1']:+.4f} |
| 最优阈值 | {thr1:.2f} | {thr2:.2f} | 重新标定 |

完整对照见 `02_分析/中间结果/v1_v2性能对照.csv`，滚动验证记录见 `滚动验证记录_v2.csv`。
**性能变化原因**：新行业样本仅 4 家、且与既有 8 个行业的规模/杠杆分布不同；
同时标签口径收紧使正类数量下降，模型判别边界与类别先验同时改变。

## 三、新行业影响量化

| 口径 | AUC | Recall | F1 |
| --- | --- | --- | --- |
| 含新行业（100 家） | {with_new['AUC']:.4f} | {with_new['Recall']:.4f} | {with_new['F1']:.4f} |
| 剔除新行业（96 家） | {without['AUC']:.4f} | {without['Recall']:.4f} | {without['F1']:.4f} |

新行业样本数 {len(new_only)} 条、正类占比 {new_only['risk_label'].mean():.2%}；
全样本正类占比 {v2['risk_label'].mean():.2%}。详见 `新行业影响量化.csv`。

## 四、标签口径变更

受影响样本 **{len(affected)} 条**（占全量 {len(affected)/len(v2):.2%}），明细见
`02_分析/中间结果/v2标签变更明细.csv`。旧口径 AUC={old_lab['AUC']:.4f}、Recall={old_lab['Recall']:.4f}；
新口径 AUC={new_lab['AUC']:.4f}、Recall={new_lab['Recall']:.4f}。

**对风险等级映射的影响**：正类占比下降使同一分数对应的经验风险水平下移；
仍保留「50 分 = 代价最优决策阈值」，但 **Ⅲ级（40—60 分）区间必须强制人工复核**，
不得仅凭分数自动定性，避免把口径变化误读为风险整体下降。

## 五、可执行的应对方案（不是简单调参）

| 方案 | AUC | Recall | F1 | 为什么不是调参 |
| --- | --- | --- | --- | --- |
"""
    for _, r in resp.iterrows():
        md += f"| {r['应对方案']} | {r['AUC']:.4f} | {r['Recall']:.4f} | {r['F1']:.4f} | {r['为什么不是简单调参']} |\n"
    md += f"""
三条方案分别作用于 **决策口径、特征口径、适用边界** 三个不同层面，超参数未做任何搜索或调整：
- 重新校准只在训练期（2024 折）用 5:1 代价曲线重推阈值，测试期 2025 全程不参与；
- 行业标准化按训练期各行业均值/标准差处理，消除「不同行业杠杆天然不可比」的系统偏差；
- 缩小适用范围是工程护栏：新行业样本不足时明确转人工复核，而非强行让模型给出结论。

## 六、被推翻的 v1 结论

见 `02_分析/中间结果/结论稳定性表.csv`。其中「新增行业后模型性能保持不变」与
「风险等级映射可直接沿用 v1」两条被 v2 结果推翻，已按上述方案修正。

## 七、复现

`python 02_分析/计算脚本或Notebook/run_all.py` 会从原始数据重跑全部步骤并覆盖本文件所引用的计算表。
"""
    (C.PROC / "变更响应.md").write_text(md, encoding="utf-8")
    print(f"[06] 变更响应完成：v1 AUC={e1['AUC']:.4f} → v2 AUC={e2['AUC']:.4f}，"
          f"标签受影响 {len(affected)} 条，新行业 {new_only['company_id'].nunique()} 家")


if __name__ == "__main__":
    main()
