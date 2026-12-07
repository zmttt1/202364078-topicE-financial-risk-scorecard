# 数据放置说明（重要）

本仓库**只包含源码与文档，不包含课程原始数据**。

原因：课程《学术诚信与数据合规》明确要求「不得将课程数据用于课程以外的商业用途或公开发布」。因此公开仓库中已排除 `01_数据/原始数据/`、`01_数据/清洗后数据/`、`02_分析/中间结果/`、生成的 PNG/PDF 以及内嵌数据的单文件 HTML（见 `.gitignore`）。

## 本地运行前

从课程材料包取得以下 4 张 CSV，放到 `01_数据/原始数据/`：

- `company_info.csv`（80 行）
- `financial_panel.csv`（240 行）
- `company_info_ext.csv`（20 行，第三步增量）
- `financial_panel_ext.csv`（60 行，第三步增量）

然后执行：

```bash
python -m pip install -r requirements.txt
python 02_分析/计算脚本或Notebook/run_all.py
```

即可从原始数据重新生成全部成果。**数据文件不会被提交到 Git**（`.gitignore` 已排除）。

## 若需提交完整交付包

请创建**私有仓库**后再纳入数据与成果文件；公开仓库请保持当前源码-only 形态。
