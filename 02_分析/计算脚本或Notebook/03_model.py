# -*- coding: utf-8 -*-
"""
03 建模与验证（S2）
作者：赵明滔 学号：202364078 ｜ 随机种子 20261015

遵守的护栏：
  * 按时间滚动验证（walk-forward），不做一次随机切分；折数 >= 2 且写明时间边界。
  * 阈值只用训练期(2024 折)预测按 漏判:误判=5:1 推导，绝不用测试期(2025)调参。
  * 不使用 risk_label / audit_opinion（泄漏字段）作为特征。
  * 同时报告 AUC、Recall、Precision、F1，不只报 Accuracy。
"""
from pathlib import Path
import sys, json
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import (train_test_split, StratifiedKFold,
                                     cross_val_predict)
from sklearn.metrics import (roc_auc_score, average_precision_score, roc_curve,
                             precision_recall_curve, confusion_matrix,
                             precision_score, recall_score, f1_score, accuracy_score)

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import common as C

np.random.seed(C.SEED)
FOLDS = [("折1", [2023], 2024), ("折2", [2023, 2024], 2025)]


def make_model(kind):
    if kind == "逻辑回归":
        return LogisticRegression(max_iter=3000, C=1.0, random_state=C.SEED)
    return RandomForestClassifier(n_estimators=300, max_depth=5, min_samples_leaf=3,
                                  max_features="sqrt", random_state=C.SEED, n_jobs=1)


def industry_standardize(df, feats, train_mask):
    """按行业做 z-score；均值/标准差只用训练期样本计算，再应用到全量。"""
    out = feats.copy()
    key = df["industry"].to_numpy()
    for col in C.FEATURE_NAMES:
        vals = out[col].to_numpy(dtype=float)
        for ind in np.unique(key):
            m = (key == ind) & train_mask
            mu, sd = np.nanmean(vals[m]), np.nanstd(vals[m])
            if not np.isfinite(sd) or sd < 1e-9:
                sd = 1.0
            sel = key == ind
            out.loc[sel, col] = (vals[sel] - mu) / sd
    return out


def fit_predict(Xtr, ytr, Xva, kind, scale=True):
    sc = None
    if scale:
        sc = StandardScaler().fit(Xtr)
        Xtr, Xva = sc.transform(Xtr), sc.transform(Xva)
    m = make_model(kind)
    m.fit(Xtr, ytr)
    p = m.predict_proba(Xva)[:, 1]
    return p, m, sc


def metrics_at(y, p, thr):
    pred = (p >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "AUC": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan"),
        "AP": float(average_precision_score(y, p)),
        "Recall": float(recall_score(y, pred, zero_division=0)),
        "Precision": float(precision_score(y, pred, zero_division=0)),
        "F1": float(f1_score(y, pred, zero_division=0)),
        "Accuracy": float(accuracy_score(y, pred)),
        "TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp),
        "正类数": int(np.sum(y)), "样本数": int(len(y)),
    }


def derive_threshold(y, p):
    """按业务代价 5*FN + 1*FP 在训练期(折1验证)预测上求最优阈值。"""
    grid = np.round(np.arange(0.02, 0.981, 0.01), 2)
    rows = []
    for t in grid:
        pred = (p >= t).astype(int)
        tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
        cost = C.COST_FN * fn + C.COST_FP * fp
        rows.append({"阈值": t, "漏判FN": int(fn), "误判FP": int(fp),
                     "业务代价": float(cost), "Recall": float(recall_score(y, pred, zero_division=0)),
                     "Precision": float(precision_score(y, pred, zero_division=0)),
                     "F1": float(f1_score(y, pred, zero_division=0))})
    curve = pd.DataFrame(rows)
    theoretical = C.COST_FP / (C.COST_FN + C.COST_FP)   # 解析解 = 1/6 ≈ 0.1667
    minc = float(curve["业务代价"].min())
    ties = curve.loc[curve["业务代价"] <= minc, "阈值"].to_numpy()
    # 代价平台存在并列最小时，按"最接近解析解"打破平局，避免小样本上的阈值漂移
    best = float(ties[np.argmin(np.abs(ties - theoretical))])
    return best, theoretical, curve


def derive_threshold_oof(feats, train_mask, y):
    """在训练期(2023—2024)内做 5 折分层 OOF，用 OOF 预测推导阈值。

    为什么不用折1单独标定：折1 仅 1 个年度、约 100 条且只由 2023 训练，
    概率未校准，代价曲线会出现很宽的平台甚至漂移（记录见 阈值代价曲线_折1_*.csv）。
    训练期池化 OOF 有 200 条、覆盖两个年度，仍严格不触碰测试期 2025。
    """
    from sklearn.linear_model import LogisticRegression as _LR
    pipe = make_pipeline(StandardScaler(), _LR(max_iter=3000, C=1.0, random_state=C.SEED))
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=C.SEED)
    p_oof = cross_val_predict(pipe, feats.loc[train_mask, C.FEATURE_NAMES],
                              y[train_mask], cv=cv, method="predict_proba")[:, 1]
    return derive_threshold(y[train_mask], p_oof)


def run_full(feats, tag):
    """对给定特征表跑完整流程，返回结果字典（v1 / v2 复用）。"""
    y = feats["risk_label"].to_numpy(dtype=int)
    yr = feats["year"].to_numpy()
    fold_rows, oof = [], {}

    for fname, tr_years, va_year in FOLDS:
        tr, va = np.isin(yr, tr_years), yr == va_year
        Xtr, Xva = feats.loc[tr, C.FEATURE_NAMES], feats.loc[va, C.FEATURE_NAMES]
        ytr, yva = y[tr], y[va]
        for kind in ["逻辑回归", "随机森林"]:
            p, _, _ = fit_predict(Xtr, ytr, Xva, kind)
            for thr_label, thr in [("默认0.5", 0.5)]:
                m = metrics_at(yva, p, thr)
                fold_rows.append({"版本": tag, "折": fname, "训练年度": "-".join(map(str, tr_years)),
                                  "验证年度": va_year, "模型": kind, "阈值口径": thr_label,
                                  "阈值": thr, **m})
            oof[(fname, kind)] = (yva, p, Xva.index)

    # ---- 阈值：解析解 + 训练期池化 OOF 代价曲线（绝不用测试期） ----
    tr_all = yr != 2025
    thr, thr_theory, curve = derive_threshold_oof(feats, tr_all, y)
    C.save_csv(curve, C.MID / f"阈值代价曲线_{tag}.csv")
    y_cal, p_cal, _ = oof[("折1", "逻辑回归")]
    _, _, curve_fold1 = derive_threshold(y_cal, p_cal)
    C.save_csv(curve_fold1, C.MID / f"阈值代价曲线_折1_{tag}.csv")

    # 用代价最优阈值重算所有折
    for r in fold_rows:
        fname, kind = r["折"], r["模型"]
        yva, p, _ = oof[(fname, kind)]
        m = metrics_at(yva, p, thr)
        r.update({"阈值口径": "代价最优5:1", "阈值": thr, **m})
    folds_df = pd.DataFrame(fold_rows)

    # ---- 最终测试期（2025）：训练 2023+2024，测试 2025 ----
    tr, te = yr != 2025, yr == 2025
    test_rows, test_preds = [], {}
    for kind in ["逻辑回归", "随机森林"]:
        p, model, sc = fit_predict(feats.loc[tr, C.FEATURE_NAMES], y[tr],
                                   feats.loc[te, C.FEATURE_NAMES], kind)
        m = metrics_at(y[te], p, thr)
        test_rows.append({"版本": tag, "模型": kind, "切分方式": "滚动验证折2（训练2023-2024 / 测试2025）",
                          "特征集": f"六类{len(C.FEATURE_NAMES)}特征", "阈值": thr, **m})
        test_preds[kind] = p
    test_df = pd.DataFrame(test_rows)

    # 混淆矩阵明细
    cm_rows = []
    for kind, p in test_preds.items():
        pred = (p >= thr).astype(int)
        tn, fp, fn, tp = confusion_matrix(y[te], pred, labels=[0, 1]).ravel()
        cm_rows.append({"版本": tag, "模型": kind, "阈值": thr,
                        "实际负类_判负TN": int(tn), "实际负类_判正FP": int(fp),
                        "实际正类_判负FN": int(fn), "实际正类_判正TP": int(tp),
                        "漏判代价系数": C.COST_FN, "误判代价系数": C.COST_FP,
                        "业务代价": C.COST_FN * int(fn) + C.COST_FP * int(fp)})
    C.save_csv(pd.DataFrame(cm_rows), C.MID / f"混淆矩阵_{tag}.csv")

    # ---- 行业标准化对照实验（同一测试期 2025）----
    ind_rows = []
    for std in [False, True]:
        f = industry_standardize(feats, feats[C.FEATURE_NAMES], tr) if std else feats[C.FEATURE_NAMES]
        for kind in ["逻辑回归", "随机森林"]:
            p, _, _ = fit_predict(f.loc[tr], y[tr], f.loc[te], kind)
            m = metrics_at(y[te], p, thr)
            ind_rows.append({"版本": tag, "行业标准化": "是" if std else "否", "模型": kind, **m})
    ind_df = pd.DataFrame(ind_rows)
    C.save_csv(ind_df, C.MID / f"行业标准化对照_{tag}.csv")

    # ---- 全局 Top5 驱动（训练期 2023+2024 标准化逻辑回归系数）----
    Xtr = feats.loc[tr, C.FEATURE_NAMES]
    sc = StandardScaler().fit(Xtr)
    lr = LogisticRegression(max_iter=3000, random_state=C.SEED).fit(sc.transform(Xtr), y[tr])
    coefs = lr.coef_[0]
    rf = RandomForestClassifier(n_estimators=300, max_depth=5, min_samples_leaf=3,
                                random_state=C.SEED, n_jobs=1).fit(Xtr, y[tr])
    imp = rf.feature_importances_
    expect = {n: (1 if d.startswith("正向") else (-1 if d.startswith("负向") else 0))
              for n, cat, f, d, note in C.FEATURE_DEFS}
    drv = pd.DataFrame({"特征": C.FEATURE_NAMES, "标准化系数": coefs,
                        "系数绝对值": np.abs(coefs), "随机森林重要性": imp})
    drv["方向"] = np.where(drv["标准化系数"] > 0, "推高风险", "降低风险")
    drv["与预期方向一致"] = [("待检验" if expect[n] == 0 else
                          ("一致" if np.sign(c) == expect[n] else "不一致"))
                         for n, c in zip(C.FEATURE_NAMES, coefs)]
    drv = drv.sort_values("系数绝对值", ascending=False).reset_index(drop=True)
    drv.insert(0, "排名", range(1, len(drv) + 1))
    C.save_csv(drv, C.MID / f"全局驱动因素_{tag}.csv")
    top5 = drv.head(5)
    C.save_csv(top5, C.MID / f"全局驱动Top5_{tag}.csv")

    # ---- 个案解释：2025 测试期 3 家公司 ----
    p_lr = test_preds["逻辑回归"]
    te_df = feats.loc[te].copy().reset_index(drop=True)
    te_df["预测概率"] = p_lr
    pos_idx = te_df[te_df["risk_label"] == 1].sort_values("预测概率", ascending=False).index
    neg_idx = te_df[te_df["risk_label"] == 0].sort_values("预测概率", ascending=True).index
    mid_idx = te_df.assign(d=(te_df["预测概率"] - thr).abs()).sort_values("d").index
    chosen = []
    for label, idx in [("高风险个案", pos_idx[0] if len(pos_idx) else 0),
                       ("临界个案", mid_idx[0]),
                       ("低风险个案", neg_idx[0] if len(neg_idx) else 0)]:
        chosen.append((label, int(idx)))
    z_all = sc.transform(feats.loc[te, C.FEATURE_NAMES])
    case_rows = []
    for label, i in chosen:
        row = te_df.iloc[i]
        contrib = coefs * z_all[i]
        order = np.argsort(-np.abs(contrib))[:3]
        for rank, j in enumerate(order, 1):
            case_rows.append({
                "个案类型": label, "company_id": row["company_id"], "company_name": row["company_name"],
                "industry": row["industry"], "year": int(row["year"]), "实际标签": int(row["risk_label"]),
                "预测概率": round(float(row["预测概率"]), 4), "Top": rank,
                "驱动特征": C.FEATURE_NAMES[j], "该特征值": round(float(row[C.FEATURE_NAMES[j]]), 4),
                "标准化系数": round(float(coefs[j]), 4), "标准化偏离": round(float(z_all[i][j]), 4),
                "对logit贡献": round(float(contrib[j]), 4),
                "作用方向": "推高风险" if contrib[j] > 0 else "降低风险"})
    C.save_csv(pd.DataFrame(case_rows), C.MID / f"个案解释_{tag}.csv")

    # ---- 曲线数据（供绘图）----
    fpr, tpr, _ = roc_curve(y[te], p_lr)
    pr, rc, _ = precision_recall_curve(y[te], p_lr)
    C.save_csv(pd.DataFrame({"FPR": fpr, "TPR": tpr}), C.MID / f"ROC曲线数据_{tag}.csv")
    C.save_csv(pd.DataFrame({"Precision": pr, "Recall": rc}), C.MID / f"PR曲线数据_{tag}.csv")
    C.save_csv(pd.DataFrame({"company_id": te_df["company_id"], "year": te_df["year"],
                             "真实标签": te_df["risk_label"], "逻辑回归概率": p_lr,
                             "随机森林概率": test_preds["随机森林"]}),
               C.MID / f"测试期预测明细_{tag}.csv")

    # ---- AI 纠错：4 处方法性错误的"修正前 vs 修正后"量化 ----
    err_rows = []
    # (a) 随机切分 vs 滚动验证
    from sklearn.model_selection import train_test_split
    Xa, Xb, ya, yb = train_test_split(feats[C.FEATURE_NAMES], y, test_size=0.25,
                                      random_state=C.SEED, stratify=y)
    p_rand, _, _ = fit_predict(Xa, ya, Xb, "逻辑回归")
    m_rand = metrics_at(yb, p_rand, 0.5)
    m_walk = metrics_at(y_cal, p_cal, 0.5)
    err_rows.append({"错误编号": 1, "方法性错误": "用一次随机切分代替按时间滚动验证",
                     "修正前指标": f"随机切分 AUC={m_rand['AUC']:.4f}, Recall@0.5={m_rand['Recall']:.4f}",
                     "修正后指标": f"滚动验证折1 AUC={m_walk['AUC']:.4f}, Recall@0.5={m_walk['Recall']:.4f}",
                     "判断依据": "随机切分让同一公司不同年度同时落在训练与测试，时间泄漏使指标虚高"})
    # (b) 0.5 阈值
    m05 = metrics_at(y[te], p_lr, 0.5)
    mthr = metrics_at(y[te], p_lr, thr)
    err_rows.append({"错误编号": 2, "方法性错误": "沿用默认 0.5 分类阈值",
                     "修正前指标": f"Recall={m05['Recall']:.4f}, 业务代价={5*m05['FN']+m05['FP']}",
                     "修正后指标": f"Recall={mthr['Recall']:.4f}, 业务代价={5*mthr['FN']+mthr['FP']}, 阈值={thr:.2f}",
                     "判断依据": "漏判:误判=5:1，理论最优阈值≈1/(1+5)=0.1667，0.5 会漏掉大量高风险公司"})
    # (c) 误用泄漏字段 audit_opinion
    raw = C.read_csv(C.CLEAN / f"panel_{tag}_clean.csv")
    Xleak = feats[C.FEATURE_NAMES].copy()
    Xleak["audit_opinion"] = raw["audit_opinion"].to_numpy()
    cols_leak = list(Xleak.columns)
    p_leak, _, _ = fit_predict(Xleak.loc[tr], y[tr], Xleak.loc[te], "逻辑回归")
    m_leak = metrics_at(y[te], p_leak, thr)
    err_rows.append({"错误编号": 3, "方法性错误": "把 audit_opinion 当作普通特征入模（同期后验信息）",
                     "修正前指标": f"含泄漏字段 AUC={m_leak['AUC']:.4f}, Recall={m_leak['Recall']:.4f}",
                     "修正后指标": f"剔除后 AUC={mthr['AUC']:.4f}, Recall={mthr['Recall']:.4f}",
                     "判断依据": "审计意见与风险警示认定同源同期，且为交易所风险警示触发情形之一，不属于预测时点可得信息"})
    # (d) 只报 Accuracy
    err_rows.append({"错误编号": 4, "方法性错误": "只报 Accuracy，忽略类别不平衡",
                     "修正前指标": f"Accuracy={m05['Accuracy']:.4f}（负类占比 {1-y[te].mean():.2%} 时全判负即可达到）",
                     "修正后指标": f"AUC={mthr['AUC']:.4f}, Recall={mthr['Recall']:.4f}, Precision={mthr['Precision']:.4f}, F1={mthr['F1']:.4f}",
                     "判断依据": "正类仅约 26%，Accuracy 无法反映漏判代价，须同时报告 AUC/Recall/Precision/F1"})
    C.save_csv(pd.DataFrame(err_rows), C.MID / f"AI纠错指标对照_{tag}.csv")

    # ---- 验证记录 ----
    vr = []
    for fname, tr_years, va_year in FOLDS:
        vr.append({"版本": tag, "折": fname, "训练期时间边界": f"{min(tr_years)}—{max(tr_years)}",
                   "验证期时间边界": str(va_year), "训练样本数": int(np.isin(yr, tr_years).sum()),
                   "验证样本数": int((yr == va_year).sum()),
                   "是否用验证期调参": "否（折1仅用于阈值标定，属训练期；折2为最终测试，参数固定）"})
    C.save_csv(pd.DataFrame(vr), C.MID / f"验证记录_{tag}.csv")

    # ---- 模型评估记录（材料包模板列）----
    ev = []
    for r in test_rows:
        ev.append({"模型": r["模型"], "切分方式": r["切分方式"], "特征集": r["特征集"],
                   "AUC": round(r["AUC"], 4), "AP": round(r["AP"], 4),
                   "Recall": round(r["Recall"], 4), "Precision": round(r["Precision"], 4),
                   "F1": round(r["F1"], 4), "Accuracy": round(r["Accuracy"], 4),
                   "FN": r["FN"], "FP": r["FP"], "TP": r["TP"], "TN": r["TN"],
                   "阈值": round(thr, 2), "备注": f"测试期2025；Accuracy 仅参考，不作为验收指标"})
    if tag == "v1":
        C.save_csv(pd.DataFrame(ev), C.ROOT / "02_分析" / "模型评估记录.csv")

    C.save_csv(folds_df, C.MID / f"滚动验证记录_{tag}.csv")
    C.save_csv(test_df, C.MID / f"测试期评估_{tag}.csv")
    C.save_csv(ind_df, C.MID / f"行业标准化对照_{tag}.csv")

    meta = {"版本": tag, "阈值": float(thr), "理论阈值": float(thr_theory),
            "阈值标定口径": "解析解 C_FP/(C_FN+C_FP)=1/6 + 训练期(2023—2024)5折OOF代价曲线；并列最小时取最接近解析解者",
            "代价比例": "5:1", "特征数": len(C.FEATURE_NAMES),
            "测试期": 2025, "训练期": "2023—2024",
            "模型系数": {n: float(c) for n, c in zip(C.FEATURE_NAMES, coefs)},
            "评估": ev, "行业标准化对照": ind_df.to_dict("records"),
            "AI纠错": err_rows,
            "个案": [{"类型": l, "company_id": te_df.iloc[i]["company_id"],
                      "company_name": te_df.iloc[i]["company_name"],
                      "预测概率": float(te_df.iloc[i]["预测概率"]),
                      "实际标签": int(te_df.iloc[i]["risk_label"])} for l, i in chosen]}
    (C.MID / f"model_meta_{tag}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[03] {tag} 建模完成：阈值={thr:.2f}（理论 {thr_theory:.4f}）")
    for r in test_rows:
        print(f"     {r['模型']}: AUC={r['AUC']:.4f} Recall={r['Recall']:.4f} "
              f"Precision={r['Precision']:.4f} F1={r['F1']:.4f}")
    return meta


if __name__ == "__main__":
    v1 = C.read_csv(C.MID / "features_v1.csv")
    run_full(v1, "v1")
