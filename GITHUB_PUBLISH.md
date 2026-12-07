# 发布到 GitHub 的操作说明

本目录已是一个完成初始提交的本地 Git 仓库（源码 + 文档，不含课程数据）。
**创建远程仓库并推送需要 GitHub 账号凭据，须由本人完成。**

> 可见性建议：源码-only 不含课程数据，选 **Public** 合规且验收人可直接打开链接；
> 若选 **Private**，必须把验收教师账号加为 Collaborator，否则链接对验收人不可访问。

## 方式 A：GitHub CLI（推荐）

```bash
gh auth login                       # 浏览器登录，验证账号有效
gh auth status                      # 确认登录账号（截图留证）
gh repo create 202364078-topicE-financial-risk-scorecard --public --source=. --remote=origin --push
```

## 方式 B：网页建仓 + PAT 推送

1. 登录 https://github.com → New repository，建议命名 `202364078-topicE-financial-risk-scorecard`，可见性选 **Public**。
2. 生成本人 Personal Access Token（需 `repo` 权限）。
3. 在本目录执行：

```bash
git remote add origin https://github.com/<你的用户名>/202364078-topicE-financial-risk-scorecard.git
git push -u origin main
```

推送时用户名填 GitHub 账号名，密码填 PAT（不是账号密码）。

## 方式 C：WorkBuddy GitHub 连接器

在 WorkBuddy 中安装并授权 GitHub 连接器后，可直接用自然语言创建仓库、推送代码并查询仓库状态。

## 发布后一键验证（推荐）

在交付包根目录执行，自动生成 `07_GitHub/发布验证记录.md` 作为验收凭证：

```bash
python 07_GitHub/verify_github.py --url https://github.com/<用户名>/202364078-topicE-financial-risk-scorecard
```

私有仓库或需机器验证账号时加 `--token <PAT>`；加 `--no-run` 可跳过复跑。
脚本核验 7 项：账号登录有效、仓库可访问、远端提交一致、代码完整、数据合规、
代码可正常运行、链接与文档一致。详见 `07_GitHub/发布说明.md` 第四节。

## 人工验证清单

- [ ] 打开仓库 URL，确认页面可访问（私有仓库需登录本人账号或被邀请）
- [ ] 确认账号登录有效：`gh auth status` 或网页右上角显示本人头像（截图留证）
- [ ] 确认仓库包含 `run_all.py`、`common.py`、`README.md` 等全部源码
- [ ] 克隆到空目录，按 `DATA_PLACEMENT.md` 放入 4 张课程 CSV，执行 `run_all.py` 验证可运行
- [ ] 把最终仓库 URL 回填到 `07_GitHub/仓库信息.md` 与交付包 `README.md`，重新打包
