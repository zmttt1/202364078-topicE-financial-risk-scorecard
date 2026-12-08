# -*- coding: utf-8 -*-
"""
题目 E · GitHub 发布验证脚本（本人发布后运行）

作用：把「账号登录有效 / 仓库可访问 / 代码可正常运行 / 链接与文档一致」
      从口头声明变成可留档的机器验证证据，输出《发布验证记录.md》。

用法（在交付包根目录或任意目录均可）：

    python 07_GitHub/verify_github.py --url https://github.com/<用户名>/202364078-topicE-financial-risk-scorecard

可选：
    --token <PAT>      私有仓库必填；不填时自动读环境变量 GITHUB_TOKEN / GH_TOKEN
    --data-dir <路径>  4 张课程原始 CSV 所在目录，默认 <交付包>/01_数据/原始数据
    --out <路径>       验证记录输出路径，默认 <交付包>/07_GitHub/发布验证记录.md
    --no-run           跳过「克隆后复跑 run_all.py」（耗时约 1 分钟）
    --local-repo <路径> 本地 github_repo 路径，用于比对提交一致性

前置条件：已完成发布（方式 A/B/C 见 07_GitHub/发布说明.md），并已配置 git 凭据或提供 PAT。
私有仓库在本机推送过一次后，Windows 凭据管理器通常已保存凭据，可不带 --token 运行。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "07_GitHub" / "发布验证记录.md"
DEFAULT_DATA = ROOT / "01_数据" / "原始数据"
INFO_MD = ROOT / "07_GitHub" / "仓库信息.md"

# 发布基线提交，用于确认远端推送的是同一份代码而非空仓库/旧版本。
# 优先取本地仓库当前 HEAD（本脚本位于 <仓库>/07_GitHub/），因此跟随最新提交；
# 在非 git 目录中运行（如验收方解压后）时回退到打包时的提交号。
_FALLBACK_HEAD = "9655fff"


def _detect_head() -> str:
    try:
        p = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
        sha = (p.stdout or "").strip()
        if p.returncode == 0 and len(sha) == 40:
            return sha
    except Exception:
        pass
    return _FALLBACK_HEAD


# 若本人在发布后又追加提交，远端 HEAD 与本值不同属正常，脚本给出 WARN 并提示确认，不判 FAIL。
EXPECTED_HEAD = _detect_head()

REQUIRED_FILES = [
    "README.md",
    "requirements.txt",
    "AI使用记录.md",
    "GITHUB_PUBLISH.md",
    "DATA_PLACEMENT.md",
    "01_数据/清洗脚本/01_data_clean.py",
    "02_分析/计算脚本或Notebook/common.py",
    "02_分析/计算脚本或Notebook/02_features.py",
    "02_分析/计算脚本或Notebook/03_model.py",
    "02_分析/计算脚本或Notebook/04_scorecard.py",
    "02_分析/计算脚本或Notebook/05_plots.py",
    "02_分析/计算脚本或Notebook/06_change_v2.py",
    "02_分析/计算脚本或Notebook/07_process_docs.py",
    "02_分析/计算脚本或Notebook/run_all.py",
    "03_应用/build_app.py",
    "04_报告/build_report.py",
    "07_GitHub/发布说明.md",
    "07_GitHub/仓库信息.md",
]

DATA_CSVS = [
    "company_info.csv",
    "financial_panel.csv",
    "company_info_ext.csv",
    "financial_panel_ext.csv",
]

RUN_OUTPUTS = [
    "02_分析/图/图1_阈值代价曲线.png",
    "03_应用/记分卡.html",
    "04_报告/分析报告.pdf",
    "04_报告/一页纸摘要.pdf",
    "06_过程/对账表/三方对账表.csv",
]

RESULTS: list[dict] = []


def add(no: int, name: str, status: str, evidence: str) -> None:
    RESULTS.append({"no": no, "name": name, "status": status, "evidence": evidence})
    print(f"  [{status:<6}] {no}. {name} — {evidence[:110]}")


def mask(text: str, token: str | None) -> str:
    return text.replace(token, "***TOKEN***") if token else text


def api_get(path: str, token: str | None):
    url = "https://api.github.com" + path
    headers = {
        "User-Agent": "topicE-verify/1.0",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = json.loads(r.read().decode("utf-8"))
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:
        return None, {"error": f"{type(e).__name__}: {e}"}


def git_env() -> dict:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"   # 关键：禁止交互式凭据弹窗导致脚本挂起
    env["GIT_ASKPASS"] = ""
    return env


def run_git(args: list[str], timeout: int = 90):
    try:
        p = subprocess.run(
            ["git", *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, env=git_env(),
        )
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "git 命令超时"
    except Exception as e:
        return -1, f"{type(e).__name__}: {e}"


def auth_url(url: str, token: str | None) -> str:
    if token and url.startswith("https://"):
        return url.replace("https://", f"https://{token}@", 1)
    return url


def parse_repo(url: str):
    m = re.search(r"github\.com[/:]([^/]+)/([^/\s?#]+?)(?:\.git)?/?$", url.strip())
    if not m:
        return None
    return m.group(1), m.group(2)


def resolve_url(cli_url: str | None) -> str | None:
    if cli_url:
        return cli_url.strip()
    if INFO_MD.exists():
        txt = INFO_MD.read_text(encoding="utf-8")
        m = re.search(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", txt)
        if m and "【未发布" not in txt.split(m.group(0))[0][-60:]:
            return m.group(0)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(
        description="题目E GitHub 发布验证：生成可留档的验证证据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--url", help="线上仓库 URL，例如 https://github.com/<用户名>/202364078-topicE-financial-risk-scorecard")
    ap.add_argument("--token", help="GitHub PAT（私有仓库需要）；默认读 GITHUB_TOKEN / GH_TOKEN")
    ap.add_argument("--data-dir", default=str(DEFAULT_DATA), help="4 张课程原始 CSV 所在目录")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="验证记录输出路径")
    ap.add_argument("--local-repo", help="本地 github_repo 路径（可选，用于提交一致性比对）")
    ap.add_argument("--no-run", action="store_true", help="跳过克隆后复跑 run_all.py")
    args = ap.parse_args()

    token = args.token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    url = resolve_url(args.url)
    if not url:
        print("未检测到仓库 URL。请先按 07_GitHub/发布说明.md 完成发布，然后：\n")
        print("  python 07_GitHub/verify_github.py --url https://github.com/<用户名>/<仓库名>\n")
        print("或先把真实 URL 回填到 07_GitHub/仓库信息.md 后不带参数运行。")
        return 2

    repo = parse_repo(url)
    if not repo:
        print(f"无法从 URL 解析 owner/repo：{url}")
        return 2
    owner, name = repo
    api_path = f"/repos/{owner}/{name}"
    clone_url = auth_url(url if url.endswith(".git") else url + ".git", token)

    print(f"仓库 URL  : {url}")
    print(f"API 路径  : {api_path}")
    print(f"凭据      : {'PAT 已提供' if token else '无 PAT（公开仓库匿名 / 或依赖本机已保存的 git 凭据）'}")
    print("开始验证 ...\n")

    # ---- 1. 账号登录有效性（最强机器证据：GET /user 返回本人 login） ----
    if token:
        status, body = api_get("/user", token)
        if status == 200 and isinstance(body, dict) and body.get("login"):
            add(1, "账号登录有效", "PASS",
                f"PAT 认证成功，GET /user → login={body.get('login')}，HTTP 200")
        else:
            add(1, "账号登录有效", "FAIL", f"GET /user 返回 HTTP {status}，PAT 无效或权限不足")
    else:
        code, out = run_git(["--version"])
        gh = shutil.which("gh")
        if gh:
            try:
                p = subprocess.run([gh, "auth", "status"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=30, env=git_env())
                txt = (p.stdout or "") + (p.stderr or "")
                if p.returncode == 0 and "Logged in to github.com" in txt:
                    add(1, "账号登录有效", "PASS", "gh auth status：已登录 github.com（详见命令输出）")
                else:
                    add(1, "账号登录有效", "MANUAL", "gh auth status 未确认登录；请网页登录后截图右上角头像作为凭证")
            except Exception as e:
                add(1, "账号登录有效", "MANUAL", f"gh auth status 执行异常 {type(e).__name__}；请网页登录截图")
        else:
            add(1, "账号登录有效", "MANUAL",
                "本机无 gh CLI 且未提供 PAT；请网页登录 https://github.com/login 并截图右上角本人头像，"
                "或带 --token 重跑以获得机器可验证证据")

    # ---- 2. 仓库可访问（API 元数据） ----
    status, body = api_get(api_path, token)
    if status == 200 and isinstance(body, dict):
        add(2, "仓库可访问", "PASS",
            f"GET {api_path} → HTTP 200；full_name={body.get('full_name')}；"
            f"private={body.get('private')}；default_branch={body.get('default_branch')}；"
            f"pushed_at={body.get('pushed_at')}")
    elif status == 404:
        add(2, "仓库可访问", "FAIL",
            "HTTP 404：仓库不存在，或为私有仓库但未提供有效 PAT（私有仓库匿名访问返回 404）")
    else:
        add(2, "仓库可访问", "FAIL", f"HTTP {status}；{str(body)[:120]}")

    # ---- 3. 远端分支与提交一致性 ----
    code, out = run_git(["ls-remote", clone_url, "HEAD", "refs/heads/main"])
    if code == 0 and out.strip():
        lines = [l for l in out.splitlines() if l.strip()]
        head_sha = next((l.split()[0] for l in lines if l.endswith("HEAD")), "")
        has_main = any(l.endswith("refs/heads/main") for l in lines)
        ev = f"git ls-remote 成功；main 分支={'有' if has_main else '无'}；远端 HEAD={head_sha[:12] or 'n/a'}"
        if head_sha and head_sha.startswith(EXPECTED_HEAD[:7]):
            add(3, "远端提交一致", "PASS", ev + f"；与本地初始提交 {EXPECTED_HEAD[:7]} 一致")
        else:
            add(3, "远端提交一致", "WARN", ev + f"；与本地 {EXPECTED_HEAD[:7]} 不同，请确认是否为本人后续提交")
    else:
        add(3, "远端提交一致", "FAIL",
            f"git ls-remote 失败：{mask(out.strip()[:160], token)}（私有仓库需凭据或 --token）")

    # ---- 4/5/6. 克隆 → 文件完整性 / 数据合规 / 代码可运行 ----
    tmp = Path(tempfile.mkdtemp(prefix="topicE_verify_"))
    clone_dir = tmp / "clone"
    code, out = run_git(["clone", "--depth", "1", clone_url, str(clone_dir)], timeout=180)
    if code != 0:
        ev = f"git clone 失败：{mask(out.strip()[:200], token)}"
        for no, nm in [(4, "代码完整"), (5, "数据合规"), (6, "代码可正常运行")]:
            add(no, nm, "FAIL", ev + "（私有仓库请确认凭据或 --token）")
    else:
        missing = [f for f in REQUIRED_FILES if not (clone_dir / f).exists()]
        if missing:
            add(4, "代码完整", "FAIL", f"缺少 {len(missing)} 个关键文件：{', '.join(missing[:5])}")
        else:
            add(4, "代码完整", "PASS", f"{len(REQUIRED_FILES)} 个关键源码/文档文件全部存在")

        leaked = sorted((clone_dir / "01_数据" / "原始数据").glob("*.csv")) if (clone_dir / "01_数据" / "原始数据").exists() else []
        if leaked:
            add(5, "数据合规", "FAIL", f"公开仓库含 {len(leaked)} 个课程原始 CSV，违反课程合规要求")
        else:
            add(5, "数据合规", "PASS", "仓库不含 01_数据/原始数据/*.csv（源码-only，符合课程数据合规）")

        if args.no_run:
            add(6, "代码可正常运行", "SKIP", "使用 --no-run 跳过；请另行克隆后执行 run_all.py 验证")
        else:
            data_dir = Path(args.data_dir)
            have = [c for c in DATA_CSVS if (data_dir / c).exists()]
            if len(have) != 4:
                add(6, "代码可正常运行", "SKIP",
                    f"数据目录仅找到 {len(have)}/4 张 CSV（{data_dir}）；按 DATA_PLACEMENT.md 放齐后重跑")
            else:
                (clone_dir / "01_数据" / "原始数据").mkdir(parents=True, exist_ok=True)
                for c in DATA_CSVS:
                    shutil.copy2(data_dir / c, clone_dir / "01_数据" / "原始数据" / c)
                try:
                    p = subprocess.run(
                        [sys.executable, "02_分析/计算脚本或Notebook/run_all.py"],
                        cwd=str(clone_dir), capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=900,
                    )
                    log = (p.stdout or "") + (p.stderr or "")
                    ok_out = [f for f in RUN_OUTPUTS if (clone_dir / f).exists()]
                    if p.returncode == 0 and len(ok_out) == len(RUN_OUTPUTS):
                        add(6, "代码可正常运行", "PASS",
                            f"干净克隆 + 4 张 CSV → run_all.py 返回 0；{len(ok_out)} 类产物全部重新生成")
                    else:
                        tail = log.strip().splitlines()[-4:]
                        add(6, "代码可正常运行", "FAIL",
                            f"返回码 {p.returncode}；产物 {len(ok_out)}/{len(RUN_OUTPUTS)}；末尾输出：{' | '.join(tail)[:180]}")
                except subprocess.TimeoutExpired:
                    add(6, "代码可正常运行", "FAIL", "run_all.py 执行超过 15 分钟，已终止")

    # ---- 7. 链接与文档回填一致性 ----
    docs = []
    for rel in ["07_GitHub/仓库信息.md", "README.md"]:
        p = ROOT / rel
        docs.append((rel, p.read_text(encoding="utf-8") if p.exists() else ""))
    hit = [rel for rel, txt in docs if url.rstrip("/") in txt or (owner + "/" + name) in txt]
    stale = [rel for rel, txt in docs if "【未发布" in txt or "须由本人完成" in txt]
    if len(hit) == 2 and not stale:
        add(7, "链接与文档一致", "PASS", "仓库 URL 已回填 仓库信息.md 与 README.md，且无「未发布/待本人完成」占位")
    elif hit:
        add(7, "链接与文档一致", "WARN",
            f"已回填：{', '.join(hit)}；仍含旧占位：{', '.join(stale) or '无'}；请清理后重新打包")
    else:
        add(7, "链接与文档一致", "WARN",
            f"未在 仓库信息.md / README.md 中发现真实 URL；请把 {url} 回填后重新打包")

    # ---- 生成报告 ----
    n_pass = sum(1 for r in RESULTS if r["status"] == "PASS")
    n_fail = sum(1 for r in RESULTS if r["status"] == "FAIL")
    n_manual = sum(1 for r in RESULTS if r["status"] == "MANUAL")
    n_warn = sum(1 for r in RESULTS if r["status"] == "WARN")
    verdict = ("全部机器验证项通过" if n_fail == 0 and n_manual == 0 and n_warn == 0
               else ("存在失败项，需修复后重跑" if n_fail else "机器项通过，仍有人工/提示项待确认"))

    lines = [
        "# GitHub 发布验证记录（题目 E）",
        "",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 验证人：赵明滔（学号 202364078）",
        f"- 仓库 URL：{url}",
        f"- 凭据方式：{'PAT（--token / 环境变量）' if token else '本机 git 凭据 / 匿名访问'}",
        f"- 预期本地提交：`{EXPECTED_HEAD[:7]}`",
        f"- 验证命令：`python 07_GitHub/verify_github.py --url {url}" + (" --no-run" if args.no_run else "") + "`",
        "",
        "## 验证结果",
        "",
        "| # | 验证项 | 结果 | 证据 |",
        "| --- | --- | --- | --- |",
    ]
    for r in RESULTS:
        ev = r["evidence"].replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {r['no']} | {r['name']} | **{r['status']}** | {ev} |")
    lines += [
        "",
        f"**汇总**：PASS {n_pass} / FAIL {n_fail} / WARN {n_warn} / MANUAL {n_manual} / "
        f"SKIP {sum(1 for r in RESULTS if r['status']=='SKIP')} → {verdict}",
        "",
        "## 需人工留档的证据",
        "",
        "1. 浏览器打开仓库 URL 的页面截图（私有仓库须在已登录状态，右上角显示本人头像）。",
        "2. 账号登录凭证：`gh auth status` 输出截图，或网页登录后头像截图。",
        "3. 本记录文件与本页截图一并放入 `07_GitHub/`，作为「链接可访问、账号登录有效」的验收凭证。",
        "",
        "## 说明",
        "",
        "- `MANUAL` 表示该项无法由脚本代替（需本人账号的网页登录事实），必须补截图，不得直接写成「已验证」。",
        "- 私有仓库匿名访问 API 返回 404 属正常现象；请带 `--token` 或确保本机 git 凭据已保存后重跑。",
        "- 通过后再回填 `07_GitHub/仓库信息.md` 与根目录 `README.md`，重新打包即可完成一致性闭环。",
    ]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    shutil.rmtree(tmp, ignore_errors=True)   # 清理克隆用的临时目录
    print(f"\n验证记录已写入：{out_path}")
    print(f"汇总：PASS {n_pass} / FAIL {n_fail} / WARN {n_warn} / MANUAL {n_manual} → {verdict}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
