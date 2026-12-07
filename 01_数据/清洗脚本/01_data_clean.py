# -*- coding: utf-8 -*-
"""
01 数据清洗脚本（S1 / S2）
作者：赵明滔 学号：202364078 ｜ 随机种子 20261015

流程：读入原始 4 张 CSV → 面板主键唯一性校验 → 缺失统计 →
      （仅用训练期 2023—2024）按行业中位数填补 → 异常值缩尾 →
      v2 标签口径重算 → 输出清洗后面板与全部过程记录。

严禁：用 0 填补财务比率；用测试期(2025)数据计算任何填补值或缩尾边界。
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "02_分析" / "计算脚本或Notebook"))
import common as C

np.random.seed(C.SEED)
pd.set_option("display.width", 160)

NUM_RAW = ["revenue", "total_assets", "total_liabilities", "current_assets",
           "current_liabilities", "inventory", "receivables", "cash",
           "net_profit", "gross_profit", "operating_cash_flow", "interest_expense",
           "ebit", "equity", "revenue_prev", "net_profit_prev", "pledge_ratio"]
IMPUTE_COLS = ["total_assets", "current_assets", "current_liabilities",
               "interest_expense", "revenue_prev"]   # 数据说明中列明的缺失集中字段


def load_raw(ext: bool):
    ci = C.read_csv(C.RAW / "company_info.csv")
    fp = C.read_csv(C.RAW / "financial_panel.csv")
    if ext:
        ci = pd.concat([ci, C.read_csv(C.RAW / "company_info_ext.csv")], ignore_index=True)
        fp = pd.concat([fp, C.read_csv(C.RAW / "financial_panel_ext.csv")], ignore_index=True)
    return ci, fp


def relabel_v2(fp: pd.DataFrame):
    """变更单·变更二：同一公司连续两年被警示，只计首次年度为 1。"""
    fp = fp.sort_values(["company_id", "year"]).reset_index(drop=True)
    orig = fp["risk_label"].astype(int).to_numpy().copy()
    new = orig.copy()
    affected = []
    for _, idx in fp.groupby("company_id").groups.items():
        idx = list(idx)
        prev_orig = 0
        for i in idx:
            if orig[i] == 1 and prev_orig == 1:
                new[i] = 0
                affected.append((fp.at[i, "company_id"], int(fp.at[i, "year"])))
            prev_orig = orig[i]
    fp["risk_label_orig"] = orig
    fp["risk_label"] = new
    return fp, affected


def clean_one(ext: bool):
    tag = "v2" if ext else "v1"
    ci, fp = load_raw(ext)
    rec = {}

    # ---- 1. 主键与结构校验 ----
    dup = int(fp.duplicated(subset=["company_id", "year"]).sum())
    n_company = fp["company_id"].nunique()
    years = sorted(fp["year"].unique().tolist())
    rec["记录数"] = len(fp)
    rec["公司数"] = n_company
    rec["年度范围"] = f"{years[0]}—{years[-1]}"
    rec["主键重复数"] = dup
    rec["每公司年度数是否均为3"] = bool((fp.groupby("company_id")["year"].nunique() == 3).all())
    if dup:
        fp = fp.drop_duplicates(subset=["company_id", "year"], keep="first")
    ci_dup = int(ci.duplicated(subset=["company_id"]).sum())
    rec["公司表主键重复数"] = ci_dup

    # ---- 2. 标签口径（v2 变更二）----
    affected = []
    if ext:
        fp, affected = relabel_v2(fp)
    else:
        fp["risk_label_orig"] = fp["risk_label"].astype(int)
    rec["标签口径变更受影响样本数"] = len(affected)

    # ---- 3. 缺失统计（清洗前）----
    miss_rows = []
    for col in fp.columns:
        if fp[col].isna().sum() > 0:
            miss_rows.append({"版本": tag, "字段": col, "缺失数": int(fp[col].isna().sum()),
                              "缺失率": round(float(fp[col].isna().mean()), 4),
                              "处理": "行业中位数填补（训练期）"})
    miss_df = pd.DataFrame(miss_rows)
    rec["有缺失字段数"] = len(miss_rows)

    # ---- 4. 合并静态信息 ----
    df = fp.merge(ci[["company_id", "company_name", "industry", "region",
                      "listing_year", "employees"]], on="company_id", how="left", validate="many_to_one")

    # ---- 5. 缺失填补：只用训练期(2023—2024)、按行业中位数 ----
    train_mask = df["year"].isin(C.TRAIN_YEARS)
    imp_records = []
    for col in IMPUTE_COLS:
        n_before = int(df[col].isna().sum())
        if n_before == 0:
            continue
        df[f"miss_{col}"] = df[col].isna().astype(int)
        med = df.loc[train_mask].groupby("industry")[col].median()
        glob = float(df.loc[train_mask, col].median())
        fill = df["industry"].map(med).fillna(glob)
        df[col] = df[col].fillna(fill)
        imp_records.append({"版本": tag, "字段": col, "清洗前缺失数": n_before,
                            "填补口径": "训练期(2023—2024)分行业中位数，回退全局中位数",
                            "全局中位数": round(glob, 2),
                            "清洗后缺失数": int(df[col].isna().sum()),
                            "是否用0填补": "否"})

    # ---- 6. 异常值缩尾：边界只由训练期分位数决定 ----
    win_records = []
    for col in NUM_RAW:
        tr = df.loc[train_mask, col].dropna()
        lo, hi = float(tr.quantile(0.01)), float(tr.quantile(0.99))
        before = df[col].copy()
        df[col] = df[col].clip(lower=lo, upper=hi)
        n = int((before != df[col]).sum())
        win_records.append({"版本": tag, "字段": col, "训练期1%分位": round(lo, 2),
                            "训练期99%分位": round(hi, 2), "被缩尾记录数": n,
                            "边界来源": "仅训练期 2023—2024"})

    # ---- 7. 类别不平衡 ----
    pos = int((df["risk_label"] == 1).sum())
    rec["正类数"] = pos
    rec["正类占比"] = round(pos / len(df), 4)
    rec["负类数"] = len(df) - pos

    # ---- 8. 输出 ----
    out = C.CLEAN / (f"panel_{tag}_clean.csv")
    C.save_csv(df, out)
    C.save_csv(pd.DataFrame([rec]), C.MID / f"清洗记录_{tag}.csv")
    C.save_csv(miss_df, C.MID / f"缺失统计_{tag}.csv")
    C.save_csv(pd.DataFrame(imp_records), C.MID / f"缺失处理清单_{tag}.csv")
    C.save_csv(pd.DataFrame(win_records), C.MID / f"异常值处理记录_{tag}.csv")
    C.save_csv(pd.DataFrame(affected, columns=["company_id", "year"]),
               C.MID / "v2标签口径受影响样本.csv")
    C.save_csv(pd.DataFrame([{"company_id": k, "year": y, "原标签": 1, "新标签": 0}
                             for k, y in affected]), C.MID / "v2标签变更明细.csv")
    C.save_csv(df.groupby(["year", "industry"]).agg(
        样本数=("risk_label", "size"), 正类数=("risk_label", "sum"),
        正类占比=("risk_label", "mean")).reset_index(),
        C.MID / f"不平衡与行业分布_{tag}.csv")

    # 主键校验明细
    pk = pd.DataFrame([{"检查项": "面板主键(company_id+year)唯一性", "结果": "通过" if dup == 0 else f"发现{dup}条重复并保留首条",
                        "记录数": len(fp), "公司数": n_company, "年度数": len(years),
                        "年度范围": rec["年度范围"], "标签口径": "下一年度是否被实施风险警示"},
                       {"检查项": "公司表主键(company_id)唯一性", "结果": "通过" if ci_dup == 0 else f"发现{ci_dup}条重复",
                        "记录数": len(ci), "公司数": n_company, "年度数": "", "年度范围": "", "标签口径": ""}])
    C.save_csv(pk, C.MID / f"主键校验_{tag}.csv")
    print(f"[{tag}] 清洗完成 -> {out.name}, {len(df)} 行, 正类占比 {rec['正类占比']:.2%}, "
          f"标签变更影响 {len(affected)} 条")
    return df


if __name__ == "__main__":
    clean_one(ext=False)
    clean_one(ext=True)
