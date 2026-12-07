# -*- coding: utf-8 -*-
"""
04 可解释记分卡（S3）
作者：赵明滔 学号：202364078 ｜ 随机种子 20261015

方法：训练期分箱 → WOE 编码 → 逻辑回归 → 线性映射为 0—100 分。
      Score = 50 + k·(logit − logit(阈值))，其中 50 分对应代价最优决策阈值；
      每个特征的分值贡献 = k·β_j·WOE_j，可加、可审计，Top3 驱动即贡献最大的三项。
      不使用任何预测时点之后的信息，不使用标签或标签衍生变量。
"""
from pathlib import Path
import sys, json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import common as C

np.random.seed(C.SEED)
N_BINS = 4
RAW8 = ["revenue", "total_assets", "total_liabilities", "current_assets",
        "current_liabilities", "inventory", "net_profit", "operating_cash_flow"]
RAW8_CN = ["营业收入(元)", "总资产(元)", "总负债(元)", "流动资产(元)",
           "流动负债(元)", "存货(元)", "净利润(元)", "经营活动现金流量净额(元)"]


def bin_edges(v, n=N_BINS):
    qs = np.quantile(v, np.linspace(0, 1, n + 1))
    e = np.unique(qs[1:-1])
    return e[np.isfinite(e)]


def build_woe(feats, train_mask, thr):
    cols = C.FEATURE_NAMES
    Xtr = feats.loc[train_mask, cols].to_numpy(dtype=float)
    ytr = feats.loc[train_mask, "risk_label"].to_numpy(dtype=int)
    bad, good = ytr.sum(), len(ytr) - ytr.sum()
    info, Wtr = {}, np.zeros((len(Xtr), len(cols)))
    for j, col in enumerate(cols):
        v = Xtr[:, j]
        edges = bin_edges(v)
        b = np.searchsorted(edges, v, side="right")
        wmap = {}
        for k in range(len(edges) + 1):
            m = b == k
            bad_b, good_b = ytr[m].sum(), m.sum() - ytr[m].sum()
            w = np.log(((bad_b + 0.5) / (bad + 0.5)) / ((good_b + 0.5) / (good + 0.5)))
            wmap[k] = float(w)
        Wtr[:, j] = [wmap[k] for k in b]
        info[col] = {"edges": [float(x) for x in edges], "woe": wmap}
    lr = LogisticRegression(max_iter=3000, C=1.0, random_state=C.SEED).fit(Wtr, ytr)
    beta, intercept = lr.coef_[0], float(lr.intercept_[0])

    def transform(df):
        W = np.zeros((len(df), len(cols)))
        detail = []
        for j, col in enumerate(cols):
            v = df[col].to_numpy(dtype=float)
            edges = np.array(info[col]["edges"])
            b = np.searchsorted(edges, v, side="right")
            W[:, j] = [info[col]["woe"].get(int(k), 0.0) for k in b]
        return W

    W_all = transform(feats)
    logit = intercept + W_all @ beta
    logit_train = logit[train_mask]
    q01, q99 = np.quantile(logit_train, [0.01, 0.99])
    k = 90.0 / max(q99 - q01, 1e-6)
    logit_thr = float(np.log(thr / (1 - thr)))
    base = 50.0 + k * (intercept - logit_thr)
    contrib = k * W_all * beta                      # 每个特征的分值贡献，可加
    raw_score = 50.0 + k * (logit - logit_thr)
    score = np.clip(raw_score, 0, 100)
    return dict(info=info, beta=beta, intercept=intercept, k=float(k), logit_thr=logit_thr,
                base=float(base), W=W_all, contrib=contrib, logit=logit,
                raw_score=raw_score, score=score, p=C.sigmoid(logit),
                pdo_effective=float(k * np.log(2)))


def bin_text(col, value, info):
    e = info[col]["edges"]
    if len(e) == 0:
        return "全样本单一分箱"
    idx = int(np.searchsorted(np.array(e), value, side="right"))
    lo = -np.inf if idx == 0 else e[idx - 1]
    hi = np.inf if idx >= len(e) else e[idx]
    ls = "-∞" if not np.isfinite(lo) else f"{lo:.3f}"
    hs = "+∞" if not np.isfinite(hi) else f"{hi:.3f}"
    return f"[{ls}, {hs})"


def main():
    # 阈值优先取 v2（变更单重跑后重新标定），回退 v1
    meta_path = C.MID / "model_meta_v2.json"
    if not meta_path.exists():
        meta_path = C.MID / "model_meta_v1.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    thr = float(meta["阈值"])

    feats = C.read_csv(C.MID / "features_v2.csv")
    clean = C.read_csv(C.CLEAN / "panel_v2_clean.csv")
    train_mask = feats["year"].isin(C.TRAIN_YEARS).to_numpy()
    sc = build_woe(feats, train_mask, thr)

    # ---- 分箱 WOE 明细 ----
    woe_rows = []
    for j, col in enumerate(C.FEATURE_NAMES):
        for b, w in sc["info"][col]["woe"].items():
            woe_rows.append({"特征": col, "分箱序号": int(b) + 1,
                             "分箱上界": sc["info"][col]["edges"][b] if b < len(sc["info"][col]["edges"]) else "+∞",
                             "WOE": round(w, 6), "逻辑回归系数β": round(float(sc["beta"][j]), 6),
                             "分值系数k": round(sc["k"], 6)})
    C.save_csv(pd.DataFrame(woe_rows), C.MID / "记分卡分箱WOE明细.csv")

    # ---- 全量分值明细 ----
    rows = []
    for i, r in feats.iterrows():
        g, act, freq = C.grade_of(float(sc["score"][i]))
        order = np.argsort(-np.abs(sc["contrib"][i]))[:3]
        rows.append({
            "company_id": r["company_id"], "company_name": r["company_name"],
            "industry": r["industry"], "year": int(r["year"]),
            "实际标签": int(r["risk_label"]), "预测概率": round(float(sc["p"][i]), 4),
            "logit": round(float(sc["logit"][i]), 4), "基准分": round(sc["base"], 2),
            "原始分(未截断)": round(float(sc["raw_score"][i]), 2),
            "风险分": round(float(sc["score"][i]), 1), "预警等级": g,
            "Top1驱动": C.FEATURE_NAMES[order[0]], "Top1分值": round(float(sc["contrib"][i][order[0]]), 2),
            "Top2驱动": C.FEATURE_NAMES[order[1]], "Top2分值": round(float(sc["contrib"][i][order[1]]), 2),
            "Top3驱动": C.FEATURE_NAMES[order[2]], "Top3分值": round(float(sc["contrib"][i][order[2]]), 2),
            "建议动作": act, "复核频率": freq})
    detail = pd.DataFrame(rows)
    C.save_csv(detail, C.MID / "记分卡分值明细.csv")

    # ---- 风险等级映射表（材料包模板列）----
    grade_rows = []
    for name, lo, hi, desc, act, freq, note in C.GRADE_ROWS:
        n = int(((detail["风险分"] >= lo) & (detail["风险分"] < hi if hi < 100 else detail["风险分"] <= 100)).sum())
        grade_rows.append({"等级": name, "分数区间下限": lo, "分数区间上限": hi,
                           "风险描述": desc, "建议动作": act, "复核频率": freq,
                           "样本数(v2全量)": n, "占比": round(n / len(detail), 4), "备注": note})
    C.save_csv(pd.DataFrame(grade_rows), C.ROOT / "02_分析" / "风险等级映射表.csv")

    # ---- 页面数据（内嵌到单文件 HTML）----
    raw_lookup = clean.set_index(["company_id", "year"])
    companies = {}
    for i, r in feats.iterrows():
        cid, yr = r["company_id"], int(r["year"])
        order = np.argsort(-np.abs(sc["contrib"][i]))[:3]
        drivers = []
        for j in order:
            col = C.FEATURE_NAMES[j]
            drivers.append({"name": col, "value": round(float(r[col]), 4),
                            "bin": bin_text(col, float(r[col]), sc["info"]),
                            "woe": round(float(sc["W"][i][j]), 4),
                            "points": round(float(sc["contrib"][i][j]), 2),
                            "direction": "推高风险" if sc["contrib"][i][j] > 0 else "降低风险"})
        try:
            rr = raw_lookup.loc[(cid, yr)]
            raw8 = {cn: (None if pd.isna(rr[k]) else round(float(rr[k]), 2)) for k, cn in zip(RAW8, RAW8_CN)}
        except KeyError:
            raw8 = {cn: None for cn in RAW8_CN}
        g, act, freq = C.grade_of(float(sc["score"][i]))
        rec = {"year": yr, "score": round(float(sc["score"][i]), 1), "grade": g,
               "action": act, "freq": freq, "p": round(float(sc["p"][i]), 4),
               "label": int(r["risk_label"]), "base": round(sc["base"], 2),
               "drivers": drivers, "raw8": raw8}
        companies.setdefault(cid, {"company_id": cid, "company_name": r["company_name"],
                                   "industry": r["industry"], "years": []})["years"].append(rec)
    app_data = {
        "meta": {"题目": "上市公司财务风险预警与可解释记分卡",
                 "姓名": "赵明滔", "学号": "202364078", "随机种子": C.SEED,
                 "阈值": round(thr, 2), "代价比例": "漏判:误判=5:1",
                 "基准分": round(sc["base"], 2), "分值系数k": round(sc["k"], 4),
                 "有效PDO": round(sc["pdo_effective"], 2),
                 "训练期": "2023—2024", "样本": "100家公司×3年=300条（含变更单新增20家）",
                 "特征数": len(C.FEATURE_NAMES),
                 "声明": "仅用于课程分析，不构成投资建议；风险分不是违约概率"},
        "companies": sorted(companies.values(), key=lambda x: x["company_id"]),
    }
    (C.MID / "scorecard_app_data.json").write_text(
        json.dumps(app_data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---- 设计说明 ----
    txt = f"""# 可解释记分卡设计说明

## 1. 分数映射

训练期（2023—2024）对 {len(C.FEATURE_NAMES)} 个特征做 {N_BINS} 等频分箱，计算各箱 WOE，
以 WOE 矩阵拟合逻辑回归，得到 logit = {sc['intercept']:.4f} + Σ β_j·WOE_j。

按代价最优阈值 thr = {thr:.2f}（漏判:误判 = 5:1）标定基准：

    Score = 50 + k · (logit − ln(thr/(1−thr)))，  k = {sc['k']:.4f}
    k 由训练期 logit 的 1%/99% 分位差确定（90 分跨度），故分数不受测试期分布影响。
    有效 PDO = k·ln2 = {sc['pdo_effective']:.2f} 分（分数每增加该分值，风险赔率翻倍）。

因此 **50 分 = 代价最优决策边界**：≥50 分即模型判为高风险，进入人工复核队列。
分值线性可加：基准分 {sc['base']:.2f} + 各特征分值贡献 = 未截断原始分，
"Top3 驱动"即 |贡献| 最大的三个特征，逐项可回到分箱 WOE 与原始取值。

## 2. 五级预警

等宽 20 分一档，共 5 级；50 分落在 Ⅲ 级下沿之上，与业务复核队列一致。
各档样本数与建议动作见 `02_分析/风险等级映射表.csv`。

## 3. 使用方式

打开 `03_应用/记分卡.html` → 选择公司 → 查看风险分、等级、Top3 驱动（含分箱区间与加分）
与 2023—2025 三年趋势；页面同时给出 8 个原始财务数字，便于现场口算复核。

## 4. 边界

风险分是**排序与分派工具**，不是违约概率，也不是投资建议。模型只在本次课程面板
（100 家模拟公司、2023—2025）范围内有效；新行业样本量小，结论外推需谨慎。
"""
    (C.ROOT / "02_分析" / "记分卡设计说明.md").write_text(txt, encoding="utf-8")
    print(f"[04] 记分卡完成：{len(detail)} 条记录，阈值={thr:.2f}，k={sc['k']:.4f}，"
          f"页面数据 {len(app_data['companies'])} 家公司")
    return sc


if __name__ == "__main__":
    main()
