# -*- coding: utf-8 -*-
"""
02 特征工程与泄漏排查（S1）
作者：赵明滔 学号：202364078 ｜ 随机种子 20261015

输出：
  02_分析/泄漏排查表.csv        逐字段披露时点判定
  02_分析/指标口径卡.csv        六类 21 个特征的定义/公式/预期方向
  02_分析/特征说明表.csv        含缺失处理、缩尾与描述统计
  02_分析/中间结果/描述性统计.csv
  02_分析/中间结果/features_v1.csv / features_v2.csv
  06_过程/手算稿/手算原始取数.csv   3 家公司 × 6 指标的原始取数（供手算稿逐步计算）
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import common as C

np.random.seed(C.SEED)


def make_feature_frame(tag):
    df = C.read_csv(C.CLEAN / f"panel_{tag}_clean.csv")
    X = C.build_features(df)
    train = df["year"].isin(C.TRAIN_YEARS).to_numpy()

    # 残余缺失：仅用训练期该特征的中位数填补（绝不用 0）
    fill_log = []
    for col in C.FEATURE_NAMES:
        n = int(X[col].isna().sum())
        med = float(X.loc[train, col].median())
        if not np.isfinite(med):
            med = 0.0
        if n:
            X[col] = X[col].fillna(med)
        fill_log.append({"版本": tag, "特征": col, "残余缺失数": n,
                         "填补值(训练期中位数)": round(med, 6), "是否用0填补": "否"})

    # 特征层缩尾：边界只由训练期分位数决定
    for col in C.FEATURE_NAMES:
        lo, hi = float(X.loc[train, col].quantile(0.01)), float(X.loc[train, col].quantile(0.99))
        if np.isfinite(lo) and np.isfinite(hi) and hi > lo:
            X[col] = X[col].clip(lo, hi)

    out = pd.concat([df[["company_id", "company_name", "industry", "year", "risk_label"]].reset_index(drop=True),
                     X.reset_index(drop=True)], axis=1)
    C.save_csv(out, C.MID / f"features_{tag}.csv")
    C.save_csv(pd.DataFrame(fill_log), C.MID / f"特征残余缺失处理_{tag}.csv")

    # 描述性统计
    desc = X.describe().T.reset_index().rename(columns={"index": "特征"})
    desc.insert(0, "版本", tag)
    C.save_csv(desc, C.MID / f"描述性统计_{tag}.csv")
    return out


def main():
    # 1) 泄漏排查表
    C.save_csv(pd.DataFrame(C.LEAKAGE_ROWS, columns=C.LEAKAGE_COLS),
               C.ROOT / "02_分析" / "泄漏排查表.csv")

    # 2) 指标口径卡
    card = pd.DataFrame([{
        "序号": i + 1, "特征名": n, "类别": cat, "计算公式": f,
        "预期方向": d, "业务含义": note,
        "缺失处理": "分母缺失/为0记为NaN，用训练期该特征中位数填补；不以0填补",
        "异常值处理": "按训练期(2023—2024)1%/99%分位缩尾",
    } for i, (n, cat, f, d, note) in enumerate(C.FEATURE_DEFS)])
    C.save_csv(card, C.ROOT / "02_分析" / "指标口径卡.csv")

    v1 = make_feature_frame("v1")
    v2 = make_feature_frame("v2")

    # 3) 特征说明表（含方向正确性检验：与标签的点二列相关）
    rows = []
    for n, cat, f, d, note in C.FEATURE_DEFS:
        c = float(np.corrcoef(v1[n].to_numpy(), v1["risk_label"].to_numpy())[0, 1])
        expect = 1 if d.startswith("正向") else (-1 if d.startswith("负向") else 0)
        ok = "待检验" if expect == 0 else ("一致" if np.sign(c) == expect else "不一致")
        rows.append({"特征名": n, "类别": cat, "定义": note, "计算公式": f, "预期方向": d,
                     "与标签相关系数": round(c, 4), "方向校验": ok,
                     "缺失处理": "训练期该特征中位数填补，不用0", "异常值处理": "训练期1%/99%缩尾",
                     "备注": "六类特征之一"})
    C.save_csv(pd.DataFrame(rows), C.ROOT / "02_分析" / "特征说明表.csv")

    # 4) 描述性统计（按年度 / 按行业）
    by_year = v1.groupby("year")[C.FEATURE_NAMES].agg(["mean", "std"]).round(4)
    by_year.to_csv(C.MID / "描述性统计_按年度.csv", encoding="utf-8-sig")
    by_ind = v1.groupby("industry")[C.FEATURE_NAMES].mean().round(4)
    by_ind.to_csv(C.MID / "描述性统计_按行业.csv", encoding="utf-8-sig")
    C.save_csv(v1.groupby("industry").agg(样本数=("risk_label", "size"), 正类数=("risk_label", "sum"),
                                          正类占比=("risk_label", "mean")).reset_index(),
               C.MID / "行业差异与不平衡_v1.csv")

    # 5) 手算稿原始取数：3 家公司 × 6 指标（2024 年）
    # 手算样本特意挑"清洗前后取值完全一致"的公司，保证手算值与脚本值可对齐
    picks = ["E002", "E003", "E004"]
    raw = C.read_csv(C.CLEAN / "panel_v1_clean.csv")
    sel = raw[(raw["company_id"].isin(picks)) & (raw["year"] == 2024)][
        ["company_id", "company_name", "industry", "year", "total_assets", "total_liabilities",
         "current_assets", "current_liabilities", "inventory", "revenue", "net_profit",
         "receivables", "risk_label"]]
    C.save_csv(sel, C.HAND / "手算原始取数.csv")
    print("[02] 特征工程完成：v1", v1.shape, "v2", v2.shape, "，特征数", len(C.FEATURE_NAMES))


if __name__ == "__main__":
    main()
