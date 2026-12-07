# 发布到 GitHub 的操作说明

本目录已是一个完成初始提交的本地 Git 仓库（源码 + 文档，不含课程数据）。
**创建远程仓库并推送需要 GitHub 账号凭据，须由本人完成。**

## 方式 A：GitHub CLI（推荐）

```bash
gh auth login                       # 浏览器登录，验证账号有效
gh repo create 202364078-topicE-financial-risk-scorecard --private --source=. --remote=origin --push
```

## 方式 B：网页建仓 + PAT 推送

1. 登录 https://github.com → New repository，建议命名 `202364078-topicE-financial-risk-scorecard`，可见性选 **Private**。
2. 生成本人 Personal Access Token（需 `repo` 权限）。
3. 在本目录执行：

```bash
git remote add origin https://github.com/<你的用户名>/202364078-topicE-financial-risk-scorecard.git
git push -u origin main
```

推送时用户名填 GitHub 账号名，密码填 PAT（不是账号密码）。

## 方式 C：WorkBuddy GitHub 连接器

在 WorkBuddy 中安装并授权 GitHub 连接器后，可直接用自然语言创建仓库、推送代码并查询仓库状态。

## 发布后验证清单

- [ ] 打开仓库 URL，确认页面可访问（私有仓库需登录本人账号后可见）
- [ ] 确认账号登录有效：`gh auth status` 或网页右上角显示本人头像
- [ ] 确认仓库包含 `run_all.py`、`common.py`、`README.md` 等全部源码
- [ ] 克隆到空目录，按 `DATA_PLACEMENT.md` 放入 4 张课程 CSV，执行 `run_all.py` 验证可运行
- [ ] 把最终仓库 URL 回填到 `07_GitHub/仓库信息.md` 与交付包 `README.md`
