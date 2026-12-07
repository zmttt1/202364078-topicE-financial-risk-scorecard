# -*- coding: utf-8 -*-
"""
一键复现入口（题目 E）
作者：赵明滔 学号：202364078 ｜ 随机种子 20261015

用法（在交付包根目录执行）：
    python 02_分析/计算脚本或Notebook/run_all.py

从 01_数据/原始数据/ 的 4 张 CSV 出发，重新生成全部成果。
"""
from pathlib import Path
import sys, subprocess

ROOT = Path(__file__).resolve().parents[2]
STEPS = [
    ("01_数据/清洗脚本/01_data_clean.py", "数据清洗 + 主键校验 + v2 标签口径重算"),
    ("02_分析/计算脚本或Notebook/02_features.py", "特征工程 + 泄漏排查表 + 指标口径卡"),
    ("02_分析/计算脚本或Notebook/03_model.py", "v1 滚动验证 + 阈值推导 + 驱动/个案"),
    ("02_分析/计算脚本或Notebook/06_change_v2.py", "变更响应 v1/v2 对照 + 应对方案"),
    ("02_分析/计算脚本或Notebook/04_scorecard.py", "WOE 可解释记分卡 + 等级映射 + 页面数据"),
    ("02_分析/计算脚本或Notebook/05_plots.py", "6 张图表 + 图注"),
    ("02_分析/计算脚本或Notebook/07_process_docs.py", "手算稿/对账表/决策日志/AI 记录/过程文档"),
    ("03_应用/build_app.py", "单文件 HTML 记分卡页面"),
    ("04_报告/build_report.py", "分析报告.pdf + 一页纸摘要.pdf + 分析报告.md"),
]


def main():
    print("=" * 78)
    print("题目E｜上市公司财务风险预警与可解释记分卡｜赵明滔 202364078")
    print(f"根目录：{ROOT}")
    print("=" * 78)
    for i, (rel, desc) in enumerate(STEPS, 1):
        p = ROOT / rel
        print(f"\n[{i}/{len(STEPS)}] {desc}\n    -> {rel}")
        r = subprocess.run([sys.executable, str(p)], cwd=str(ROOT), check=False)
        if r.returncode != 0:
            print(f"\n[FAIL] 第 {i} 步失败：{rel}（退出码 {r.returncode}）")
            sys.exit(r.returncode)
    print("\n" + "=" * 78)
    print("全部完成。成果位置：")
    print("  02_分析/中间结果/      计算表与模型结果")
    print("  02_分析/图/            6 张 PNG + 图注.md")
    print("  03_应用/记分卡.html    单文件离线页面（双击打开）")
    print("  04_报告/分析报告.pdf   正文 8—12 页报告")
    print("  04_报告/一页纸摘要.pdf 管理层摘要")
    print("  06_过程/               手算稿、对账表、决策日志、AI 纠错记录等")
    print("=" * 78)


if __name__ == "__main__":
    main()
