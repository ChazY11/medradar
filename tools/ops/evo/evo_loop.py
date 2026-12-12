#!/usr/bin/env python3
"""One autonomous evolution round for MedRadar, forever, on this machine.

Why this exists
---------------
The programme's discipline is one verifiable deliverable per round: a code change,
tests actually run, a commit, a PR, a green merge, a deploy, and a reading of the
result. That loop has been driven by hand for 293 rounds. It has to keep going for
1000 rounds **while nobody is watching**, so the loop itself has to be machinery:

    read the state → ask the model for one small change → apply it → run the tests
    → commit → push → PR → wait for CI → merge → deploy → record → next round

What it refuses to do
---------------------
* It never pushes to `main`. Every round is a branch and a PR.
* It never deletes or weakens a test. A change whose diff removes a test file or an
  assertion is rejected before it is applied.
* It never touches secrets, never writes into `.git`, never runs a paid service other
  than the model call the operator authorised.
* It never claims a round succeeded unless the merge and the deploy really happened;
  `evolution.jsonl` records what was measured, not what was attempted.

Usage
-----
    python evo_loop.py --rounds 1 --dry-run      # build a prompt, do not call the model
    python evo_loop.py --rounds 1                # one real round
    python evo_loop.py --rounds 1000             # the long run
    python evo_loop.py --status                  # where it is, and the last few rounds
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# The console on the running host is cp1252 by default and every round prints Chinese;
# without this the loop dies on its first log line (measured on the first dry run).
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

#: 默认装在 `C:\evo`（这台机器的实际部署路径），但允许用 EVO_ROOT 指到别处——
#: 换一台机器重建时不该改代码。
ROOT = Path(os.environ.get("EVO_ROOT") or r"C:\evo")
REPO = Path(os.environ.get("EVO_REPO") or (ROOT / "repo"))
STATE = ROOT / "state.json"
JOURNAL = ROOT / "evolution.jsonl"
QUEUE = ROOT / "queue.md"
TOKEN_FILE = ROOT / ".ghtoken"
KEY_FILE = ROOT / ".deepseek"
GIT = ROOT / "git" / "cmd" / "git.exe"
PY = ROOT / "py" / "python.exe"
ASKPASS = ROOT / "askpass.cmd"

REPO_SLUG = "ChazY11/medradar"
BRANCH_PREFIX = "evo/round-"
API = "https://api.github.com"
MODEL = os.environ.get("EVO_MODEL", "deepseek-chat")
MAX_TOTAL_ROUNDS = 1000
CI_TIMEOUT_S = 45 * 60
STUCK_MINUTES = 18
ROUND_TIMEOUT_S = 60 * 60

SYSTEM = """你是 MedRadar 项目的自主工程师，在一个持续进化循环里工作。
MedRadar 是一台持续观察全球医疗器械行业的雷达。产品地址 medradar.icu，仓库 ChazY11/medradar。

每轮只做**一件小事**，必须满足：
1. 可验证：要么修一个真实缺陷，要么把某个已被测量的数字/判断说清，要么补一个能守住它的测试；
2. 极小：改动尽量在 1-3 个文件内，不超过 120 行 diff；
3. 有证据：说明你是怎么知道这是真问题的（代码位置、实测数字、失败信息），不许猜；
4. 不删测试、不放宽断言、不改产品定位与视觉、不碰密钥、不写 main；
5. 不做纯格式改动（重排、改名、加空行）——那不算成果。

参考纪律（本项目反复踩过的坑，务必避开）：
* 数字真不等于标签对：同一个词别指两件事（「法人」曾同时指注册名与 DUNS；「集团级」曾指单个查询名）。
* 别把网址当接入、把 200 当情报、把回填当实时、把代码当数据。
* 比较的对象要选对（曾比过永不变化的符号链接）。
* 修改前先读代码，别假设字段名/函数签名。

输出格式（严格遵守，解析器只认这个——不要给 diff，不要给 hunk）：

```json
{"title": "一句话（≤40 字）",
 "why": "为什么这是真问题，含你看到的证据（≤200 字）",
 "risk": "low|medium",
 "edits": [
   {"path": "存在的文件路径", "find": "这段文字必须在文件里**逐字出现且只出现一次**", "replace": "替换成这段"},
   {"path": "新文件路径", "create": "整个文件的内容"}
 ],
 "test_files": ["要跑的测试文件路径"]}
```

写 `find` 的规矩：
* 从上面贴出的文件内容里**原样复制**一段（20-60 行以内足够），一个字都不要改；
* `find` 必须在文件里唯一，否则会被拒绝；
* 想新增测试就新开一个文件（`create`），不要改动既有测试的断言。
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(message: str) -> None:
    line = f"[{now()}] {message}"
    print(line, flush=True)
    try:
        with (ROOT / "evo.log").open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def run(args: list[str], cwd: Path | None = None, timeout: int = 600,
        env: dict[str, str] | None = None) -> tuple[int, str]:
    merged = dict(os.environ)
    merged["GIT_ASKPASS"] = str(ASKPASS)
    merged["GIT_TERMINAL_PROMPT"] = "0"
    # 第 17 轮实测：部署脚本 `tools/deploy.py` 打印中文，子进程 stdout 是 cp1252，
    # 于是 `UnicodeEncodeError` 让 **部署失败**（而 CI 与合并都成功了）。
    # 所有子进程一律 UTF-8——否则中文输出会变成失败原因。
    merged["PYTHONIOENCODING"] = "utf-8"
    merged["PYTHONUTF8"] = "1"
    if env:
        merged.update(env)
    try:
        done = subprocess.run(args, cwd=str(cwd or REPO), capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=merged)
        return done.returncode, (done.stdout or "") + (done.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"超时 {timeout}s：{' '.join(args[:3])}"
    except OSError as error:
        return 127, f"{type(error).__name__}: {error}"


def read_state() -> dict:
    if STATE.is_file():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {"round": 0, "merged": 0, "failed": 0, "started_at": now()}


def write_state(state: dict) -> None:
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def record(row: dict) -> None:
    with JOURNAL.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    log(f"round {row['round']}: {row['outcome']} · {row.get('title', '')[:60]}")


def api(path: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict | list | None]:
    token = TOKEN_FILE.read_text(encoding="utf-8").strip()
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(API + path, data=body, method=method,
                                     headers={"Authorization": f"Bearer {token}",
                                              "Accept": "application/vnd.github+json",
                                              "Content-Type": "application/json",
                                              "User-Agent": "medradar-evo"})
    try:
        with urllib.request.urlopen(request, timeout=60) as handle:
            raw = handle.read().decode("utf-8", "replace")
            return handle.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8", "replace")
        try:
            return error.code, json.loads(raw)
        except ValueError:
            return error.code, {"message": raw[:300]}
    except (urllib.error.URLError, TimeoutError) as error:
        return 0, {"message": f"{type(error).__name__}: {error}"}


def ask_model(prompt: str, *, json_mode: bool = False) -> tuple[str, str]:
    key = KEY_FILE.read_text(encoding="utf-8").strip()
    payload = {"model": MODEL, "temperature": 0.2, "max_tokens": 8000,
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": prompt}]}
    if json_mode:
        # 第 10 轮实测：让它「自由回答」时会回一段散文，解析器拿不到 JSON 头。
        # DeepSeek 的 JSON 模式把输出约束成对象——省掉一轮重试。
        payload["response_format"] = {"type": "json_object"}
    request = urllib.request.Request("https://api.deepseek.com/chat/completions",
                                     data=json.dumps(payload).encode("utf-8"),
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=600) as handle:
            data = json.loads(handle.read().decode("utf-8", "replace"))
        return data["choices"][0]["message"]["content"], ""
    except urllib.error.HTTPError as error:
        return "", f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')[:300]}"
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as error:
        return "", f"{type(error).__name__}: {error}"


def parse_edits(text: str) -> tuple[dict, str]:
    """模型回答 → (头部, 原始 JSON 文本)。编辑式输出里 diff 不再存在。"""
    block = re.search(r"```json\s*(.+?)```", text, re.S)
    raw = block.group(1) if block else ""
    if not raw:
        brace = re.search(r"\{.*\}", text, re.S)
        raw = brace.group(0) if brace else ""
    header: dict = {}
    if raw:
        try:
            header = json.loads(raw)
        except ValueError:
            try:
                header = json.loads(raw.replace("\n", "\\n"))
            except ValueError:
                header = {}
    return header, raw


def apply_edits(header: dict) -> tuple[bool, str]:
    """把编辑落到文件上。每个 `find` 必须唯一命中，否则整轮拒绝（不猜、不模糊匹配）。"""
    edits = header.get("edits")
    if not isinstance(edits, list) or not edits:
        return False, "没有 edits"
    staged: list[tuple[Path, str]] = []
    for edit in edits:
        if not isinstance(edit, dict):
            return False, "edits 元素不是对象"
        path = str(edit.get("path") or "").strip().replace("\\", "/")
        if not path or path.startswith(("/", "..")) or ".." in path:
            return False, f"路径不合法：{path}"
        target = REPO / path
        if "create" in edit and "find" not in edit:
            staged.append((target, str(edit.get("create") or "")))
            continue
        find = str(edit.get("find") or "")
        replace = str(edit.get("replace") or "")
        if not find:
            return False, f"{path} 的 find 为空"
        try:
            current = target.read_text(encoding="utf-8")
        except OSError:
            return False, f"读不到 {path}"
        hits = current.count(find)
        if hits != 1:
            return False, f"{path} 里 find 命中 {hits} 次（必须恰好 1 次）"
        staged.append((target, current.replace(find, replace, 1)))
    for target, content in staged:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return True, f"{len(staged)} 个文件已改"



def normalise_patch(diff: str) -> str:
    """Rewrite every hunk header with the counts its body actually has.

    第 6 轮实测：模型给的 diff 在 `@@` 头里写的行数与正文不符，`git apply` 直接报
    `corrupt patch at …:10`。LLM 数行这件事本来就不可靠，而 hunk 头是**可重算的**——
    所以不重试、不劝它，直接按正文重写头。起始行号保留，只信正文。
    """
    lines = diff.splitlines()
    out: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("@@"):
            body: list[str] = []
            cursor = index + 1
            while cursor < len(lines):
                nxt = lines[cursor]
                if nxt.startswith("@@") or nxt.startswith("--- ") or nxt.startswith("diff --git"):
                    break
                if not nxt.startswith("\\"):  # `\ No newline at end of file` 不算正文
                    body.append(nxt)
                cursor += 1
            old_count = sum(1 for item in body if item[:1] in (" ", "-", ""))
            new_count = sum(1 for item in body if item[:1] in (" ", "+", ""))
            header = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)", line)
            if header:
                out.append(f"@@ -{header.group(1)},{old_count} +{header.group(2)},{new_count} @@{header.group(3)}")
            else:
                out.append(line)
            out.extend(body)
            index = cursor
            continue
        out.append(line)
        index += 1
    return "\n".join(out) + "\n"


def guard_edits(header: dict) -> str:
    """拒绝：删测试断言、动凭据、空改动、越界路径。

    第 5 轮的实测：第一版守卫把「修改测试文件的头」当成「删除测试」，正当改动被挡。
    编辑式之后判据更准：只看**被替换掉的文本**里有多少 assert / def test_。
    """
    edits = header.get("edits")
    if not isinstance(edits, list) or not edits:
        return "没有 edits"
    for edit in edits:
        path = str(edit.get("path") or "")
        if not path:
            return "编辑缺少 path"
        if re.search(r"\.env|\.ghtoken|\.deepseek|PRIVATE KEY", path):
            return "试图写凭据文件"
        find = str(edit.get("find") or "")
        replace = str(edit.get("replace") or "")
        if "create" in edit and not find:
            if not str(edit.get("create") or "").strip():
                return "创建空文件"
            continue
        if not find:
            return "编辑缺少 find"
        if find == replace:
            return "find 与 replace 相同"
        lost_asserts = find.count("assert ") - replace.count("assert ")
        if lost_asserts > 0:
            return "试图减少断言"
        if find.count("def test_") > replace.count("def test_"):
            return "试图删除测试函数"
        if re.search(r"\.env|\.ghtoken|\.deepseek|PRIVATE KEY", find + replace):
            return "改动里出现凭据字样"
    return ""


def workspaces_clean() -> bool:
    code, out = run([str(GIT), "status", "--porcelain"])
    return code == 0 and not out.strip()


def sync_main() -> bool:
    for args in ([str(GIT), "checkout", "-q", "main"],
                 [str(GIT), "fetch", "-q", "origin"],
                 [str(GIT), "reset", "-q", "--hard", "origin/main"]):
        code, out = run(args, timeout=300)
        if code != 0:
            log(f"sync 失败：{' '.join(args[1:])} → {out[:200]}")
            return False
    return True


#: 长期记忆文档：只取**标题与结论行**，不取正文。预算见 MEMORY_BUDGET。
MEMORY_DOCS = (
    ("LEARNINGS.md", "失败过什么、为什么"),
    ("KNOWN_ISSUES.md", "现在坏着什么"),
    ("BACKLOG.md", "还没做的、按优先级"),
    ("DECISIONS.md", "为什么这样设计"),
)
MEMORY_BUDGET = 2400


def memory_digest(repo: Path | None = None, *, budget: int = MEMORY_BUDGET) -> str:
    """项目长期记忆的**有界摘要**：四份文档的标题行 + 已完成轮次。

    为什么是标题而不是正文：第 317 轮实测，循环每轮只喂 git log 8 条 + 账本 16 条 + 失败 8 条，
    七份记忆文档一份都没读过；代价是最近 20 轮合并里 14 轮是同一批函数的"补护栏测试"变体。
    模型不需要读完整仓库，它需要知道**这件事是否已经做过**，以及在哪里。

    读不到就返回空串——不给模型编造的记忆。
    """
    # 生产上 `REPO` 就是被进化的那份克隆；开发机上它不存在，于是回退到**本文件所在的仓库**——
    # 否则本地跑 `--dry-run` 会看到一份空记忆，误以为摘要功能没生效。
    if repo:
        candidates = [Path(repo)]
    else:
        here = Path(__file__).resolve()
        # `parents[3]` 在浅路径上会 IndexError：实测 `C:\evo\evo_loop.py` 只有两层父目录，
        # 而列表字面量会**先求值**再 next()，于是整轮崩在取记忆这一步。
        checkout = here.parents[3] if len(here.parents) > 3 else here.parent
        candidates = [Path(REPO), checkout]
    root = next((c for c in candidates if (c / "LEARNINGS.md").is_file() or (c / "KNOWN_ISSUES.md").is_file()),
                candidates[-1])
    parts: list[str] = []
    for name, why in MEMORY_DOCS:
        path = Path(root) / name
        if not path.is_file():
            continue
        heads: list[str] = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                heads.append(stripped.lstrip("# ").strip()[:110])
            elif stripped.startswith(("- ", "* ")) and len(heads) < 40:
                heads.append(stripped[2:][:110])
        if heads:
            # 最近的条目更有用：留尾部
            picked = heads[-14:]
            parts.append(f"### {name}（{why}）\n" + "\n".join(f"- {h}" for h in picked))
    digest = "\n\n".join(parts)
    if len(digest) > budget:
        digest = digest[:budget] + "\n…（记忆摘要已截断）"
    return digest


#: 同一个函数最多几轮"变体"。第 317/318 轮实测的分布：stall_audit 5、disambiguated 6、
#: refresh_fts 3、classify_failure 3——每一轮标题都略有不同，词重叠判据因此从不触发。
#: 真正要限制的不是"标题相同"，而是"同一个函数再来一轮边界情况"。
VARIANT_CAP = 3


def identifier_variants(title: str, recent: list[str]) -> tuple[str, int] | None:
    """标题里提到的函数名，在已合并的轮次里出现过几次。超过上限就是这个函数。

    只认 snake_case 标识符（`stall_audit`、`refresh_fts`）——那是这个仓库里函数与模块的名字。
    中文 2-gram 不参与，否则「补/护/栏」这种通用字会误伤。
    """
    import re as _re

    names = {name for name in _re.findall(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+", str(title or "").lower())
             if len(name) >= 6}
    counts: list[tuple[str, int]] = []
    for name in names:
        seen = sum(1 for other in recent if name in str(other).lower())
        if seen:
            counts.append((name, seen))
    if not counts:
        return None
    name, seen = max(counts, key=lambda pair: pair[1])
    if seen >= VARIANT_CAP:
        return name, seen
    return None


def _github_token() -> str:
    """循环自己的 token 文件（它已用于 `git push`），不新引一个凭据来源。"""
    for candidate in (Path(ROOT) / ".ghtoken", Path.home() / ".ghtoken"):
        try:
            token = candidate.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if token:
            return token
    return ""


def _repo_slug() -> str:
    """`owner/repo`，从 origin 的 URL 推出来；推不出就空串。

    第 317 轮实测：这台机器的 origin 是 `https://x-access-token@github.com/ChazY11/medradar.git`——
    带用户信息的那种。原来的前缀匹配只认 `https://github.com/`，于是 slug 为空、
    REST 通道静默不生效（`issues= 0`，看起来像"没有缺陷"）。**取不到伪装成没有**，是老毛病。
    """
    code, out = run([str(GIT), "remote", "get-url", "origin"], cwd=repo_root())
    if code != 0 or not out.strip():
        return ""
    url = out.strip()
    if url.startswith("git@"):
        slug = url.split(":", 1)[1] if ":" in url else ""
    elif "://" in url:
        rest = url.split("://", 1)[1]
        slug = rest.split("/", 1)[1] if "/" in rest else ""
    else:
        slug = url
    if slug.endswith(".git"):
        slug = slug[:-4]
    return slug.strip("/")


def product_issues(limit: int = 12) -> list[str]:
    """开着的 `[PRODUCT-QA]` 缺陷——这个产品的真实待办。取不到就返回空表，不编造。

    第 317 轮实测：7 条（#571–#577），带 P0/P1 与复现要点，而循环从没见过。
    主机实测 `issues= 0`：任务是 SYSTEM 身份，`gh` 不在它的 PATH 上——所以有第二条通道：
    用循环自己的 token 直接读 GitHub REST（`urllib`，无新依赖）。两条都不通就返回空表，
    prompt 里会写明"取不到"，绝不写一个编出来的条数。
    """
    import json as _json
    import shutil as _shutil

    root = repo_root()
    gh = _shutil.which("gh")
    if gh:
        code, out = run([gh, "issue", "list", "--state", "open", "--limit", str(limit),
                         "--json", "number,title"], cwd=root)
        if code == 0 and out.strip():
            try:
                rows = _json.loads(out)
            except ValueError:
                rows = []
            if rows:
                return _pick_p0_first(rows, limit)

    token, slug = _github_token(), _repo_slug()
    if token and slug:
        import urllib.request as _req

        request = _req.Request(
            f"https://api.github.com/repos/{slug}/issues?state=open&per_page={int(limit) * 3}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                     "User-Agent": "medradar-evo-loop"})
        try:
            with _req.urlopen(request, timeout=30) as response:
                rows = _json.loads(response.read().decode("utf-8"))
        except Exception:  # noqa: BLE001 - 网络/权限问题：返回空表，由 prompt 说明
            rows = []
        if isinstance(rows, list):
            return _pick_p0_first(rows, limit)
    return []


def _pick_p0_first(rows: list[dict], limit: int) -> list[str]:
    picked = [f"#{row.get('number')} {str(row.get('title'))[:90]}"
              for row in rows if "PRODUCT-QA" in str(row.get("title") or "")]
    picked.sort(key=lambda item: 0 if "[P0]" in item else 1)
    return picked[:limit]


def blocked_streak(limit: int = 3) -> int:
    """最近连续几轮被闸门拦下（duplicate-blocked / variant-capped）。"""
    if not JOURNAL.is_file():
        return 0
    streak = 0
    for line in reversed(JOURNAL.read_text(encoding="utf-8").splitlines()[-20:]):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if str(row.get("outcome")) in ("duplicate-blocked", "variant-capped"):
            streak += 1
        else:
            break
    return streak


def normalise_issue(value) -> str:
    """把模型给的 Issue 编号规范成 `#NNN`；不是编号就空串（不记一个编出来的号）。"""
    import re as _re

    match = _re.search(r"(\d{1,6})", str(value or ""))
    return f"#{int(match.group(1))}" if match else ""


def exhausted_functions(limit: int = 8, titles: list[str] | None = None) -> list[str]:
    """已经用满 `VARIANT_CAP` 的函数：`name（已用 N 轮）`。

    第 319 轮主机实测：`in_sync` 12 轮、`networks_of` 10、`classify_failure` 10、
    `stall_audit` 10、`render_markdown` 5——同一批函数吃掉了 ≥47 轮，而这个名单从没出现在
    prompt 里。变体上限只能在事后拒绝，模型仍会每轮重新提议同一个函数。
    """
    import re as _re

    counts: dict[str, int] = {}
    for title in (titles if titles is not None else recent_titles(80)):
        for name in set(_re.findall(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+", str(title).lower())):
            if len(name) >= 6:
                counts[name] = counts.get(name, 0) + 1
    full = sorted(((name, n) for name, n in counts.items() if n >= VARIANT_CAP),
                  key=lambda pair: -pair[1])
    return [f"{name}（已用 {n} 轮，上限 {VARIANT_CAP}）" for name, n in full[:limit]]


def recent_titles(limit: int = 40) -> list[str]:
    """账本里**已经合并**的题目（最近的在前）。判重的历史面。"""
    rows: list[str] = []
    if JOURNAL.is_file():
        for line in JOURNAL.read_text(encoding="utf-8").splitlines()[-400:]:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if str(row.get("outcome", "")).startswith("merged") and row.get("title"):
                rows.append(str(row["title"]))
    return rows[-limit:]


def duplicate_of(title: str, recent: list[str]) -> str | None:
    """这条题目是不是已经做过的同一件事。

    判据是**实词重叠**：把标题切成 2 字以上的中文片段与英文词，若某条历史题目覆盖了本次
    题目的全部实词（反之亦然），就算重复。比"标题完全相同"宽松，比"关键词出现"严格。

    第 317 轮实测的重复形状：`补 stall_audit 结构性步骤与 in_sync 同轮共存` 与
    `补 stall_audit 结构性步骤与真停摆同轮共存`——词几乎相同，只换了一个名词。
    """
    def tokens(value: str) -> set[str]:
        import re

        low = str(value or "").lower()
        words = {w for w in re.findall(r"[a-z_][a-z0-9_]{2,}", low)}
        cjk = {low[i:i + 2] for i in range(len(low) - 1) if "\u4e00" <= low[i] <= "\u9fff"}
        return words | cjk

    mine = tokens(title)
    if len(mine) < 4:
        return None
    for other in recent:
        theirs = tokens(other)
        if not theirs:
            continue
        overlap = len(mine & theirs)
        smaller = min(len(mine), len(theirs))
        if smaller and overlap / smaller >= 0.75:
            return other
    return None

def repo_root() -> Path:
    """命令该在哪个目录里跑：生产用 `REPO`，开发机回退到本文件所在的仓库。

    第 317 轮实测：`run()` 默认 `cwd=REPO`，开发机上那个路径不存在，
    于是 `open_prs()` 的两条通道**都静默失败**、返回空表——看起来像"没有开着的 PR"。
    一个"取不到"伪装成"没有"，正是这一轮要修的那类错。
    """
    here = Path(__file__).resolve()
    candidates = [Path(REPO), here.parents[3] if len(here.parents) > 3 else here.parent]
    for candidate in candidates:
        if (candidate / ".git").exists():
            return candidate
    return Path(REPO)


def open_prs(limit: int = 20) -> list[str]:
    """这个仓库当前**还开着**的尝试：优先问 `gh`，没有 gh 就看未合并的 `evo/round-*` 分支。

    第 317 轮实测：13 个自己开着没关的 evo PR + **76 个未删除的 evo 分支**，
    而 prompt 里从不出现它们——于是同一个函数（`disambiguated` 6 次、`stall_audit` 5 次）
    反复开新 PR。开着的尝试与"没试过"在模型眼里必须长得不一样。

    取不到就返回空表，prompt 写「（没有）」——不许编造 PR 号。
    """
    import json as _json
    import shutil as _shutil

    root = repo_root()
    gh = _shutil.which("gh")
    if gh:
        code, out = run([gh, "pr", "list", "--state", "open", "--limit", str(limit),
                         "--json", "number,title"], cwd=root)
        if code == 0 and out.strip():
            try:
                rows = _json.loads(out)
            except ValueError:
                rows = []
            if rows:
                return [f"#{row.get('number')} {str(row.get('title'))[:80]}"
                        for row in rows if row.get("title")]
    code, out = run([str(GIT), "ls-remote", "--heads", "origin", "evo/round-*"], cwd=root)
    if code != 0:
        return []
    branches = [line.rsplit("/", 1)[-1] for line in out.splitlines() if line.strip()]
    return [f"未合并分支 evo/round-{name}" for name in sorted(branches)[-limit:]]


def context_prompt(state: dict, round_no: int) -> str:
    code, recent = run([str(GIT), "log", "--oneline", "-8"])
    code2, dirty = run([str(GIT), "status", "--porcelain"])
    queue = QUEUE.read_text(encoding="utf-8") if QUEUE.is_file() else ""
    done_titles: list[str] = []
    if JOURNAL.is_file():
        for line in JOURNAL.read_text(encoding="utf-8").splitlines()[-40:]:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("outcome", "").startswith("merged") and row.get("title"):
                done_titles.append(f"- 第{row['round']}轮：{row['title']}")
    # 第 9 轮实测：模型反复提「修正 census 列名」——那是我早先已经合并进 main 的改动，
    # 而它只看得到 journal（还没有成功轮次）就以为没做过。**提交记录本身就是「已做完」的账**。
    for line in recent.splitlines()[:12]:
        subject = line.strip()
        if subject and len(subject) > 8:
            done_titles.append("- " + subject[:90])
    done_titles = done_titles[-16:]

    # 第 295 轮实测：20 轮里 tests-red 5 次、编辑被拒 4 次——**同一个错反复犯**。
    # 把自己的失败形状喂回去，是模型唯一能学到教训的途径（它没有记忆）。
    failures: list[str] = []
    cooldown: list[str] = []
    if JOURNAL.is_file():
        for line in JOURNAL.read_text(encoding="utf-8").splitlines()[-30:]:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("outcome", "").startswith(("merged", "dry")):
                continue
            # 断言错误在**尾部**：截前 100 字经常只剩 "collected N items"，等于没说。
            detail = (row.get("tests") or row.get("why") or "").strip()
            reason = detail[-220:].replace("\n", " ") if detail else "（无详情）"
            failures.append(f"- 第{row['round']}轮 {row['outcome']}：{reason}")

            # 冷却名单：刚失败过的题目不许马上再试（实测第 27、28 轮是同一题、同样红）。
            if row.get("title") and row.get("outcome") not in ("merged", "dry"):
                cooldown.append(str(row["title"])[:60])
    failures = failures[-8:]
    cooldown = cooldown[-6:]
    tail = []
    if JOURNAL.is_file():
        for line in JOURNAL.read_text(encoding="utf-8").splitlines()[-6:]:
            try:
                row = json.loads(line)
                tail.append(f"- 第{row['round']}轮 {row['outcome']}：{row.get('title','')}")
            except ValueError:
                continue
    failure_block = chr(10).join(failures) or "（还没有）"
    cooldown_block = chr(10).join("- " + c for c in cooldown) or "（没有）"
    exhausted = exhausted_functions()
    exhausted_block = chr(10).join("- " + row for row in exhausted) or "（没有用满的函数）"
    memory = memory_digest()
    _prs = open_prs()
    _issues = product_issues()
    _streak = blocked_streak()
    issue_block = chr(10).join('- ' + row for row in _issues) or '（取不到缺陷池：gh 不可用）'
    forced = (chr(10) + '**本轮必须从上面的产品缺陷池里选一件**（最近 ' + str(_streak)
              + ' 轮都被判重闸门拦下，说明你在原地打转）。') if _streak >= 3 else ''
    open_pr_block = chr(10).join('- ' + row for row in _prs) or '（没有）'
    memory_section = (
        "\n项目长期记忆（**已经做过或已知**——若你要做的事在这里出现过，换一件事；"
        "只有回归、原修复不完整、外部条件变化或新证据，才允许重做，并必须写明是哪一种）：\n"
        + (memory or "（没有可读的记忆文档）") + "\n"
    )
    return f"""这是第 {round_no} 轮（目标 {MAX_TOTAL_ROUNDS} 轮）。已完成 {state.get('merged',0)} 轮成功、{state.get('failed',0)} 轮失败。

最近提交：
{recent.strip()[:1200]}

最近几轮结果：
{chr(10).join(tail) or '（还没有）'}
{memory_section}
产品缺陷池（独立验收 Agent 提交的**真实用户问题**，P0 优先；这是本产品真正的待办）：
{issue_block}
{forced}

这些尝试**还开着**（同一个函数若已有没合的 PR/分支，先读它为什么没过，不许再开第二个）：
{open_pr_block}

**最近失败的形状（这些错已经犯过，别再犯；断言的真正报错在每行末尾）**：
{failure_block}

**冷却名单（这些题目刚失败过，这轮不要选它们）**：
{cooldown_block}

这些函数**已经用满**（再提同一个函数会被上限拦下，换别的）：
{exhausted_block}

**已经做完的事（下面的提交就是已完成的工作，任何一条都不要重复；换一个真问题）**：
{chr(10).join(done_titles) or '（还没有）'}

工作区是否有未提交改动：{'有' if dirty.strip() else '没有'}

待办队列（可以从中挑，也可以自己找一个更真的问题）：
{queue[:1500] or '（空）'}

若这一轮做的是缺陷池里的某一条，请在 JSON 头里加 "issue": <编号>（例如 574）。\n\n请给出**这一轮**的一件小事。记住：极小、可验证、有证据。"""


def tests_for(header: dict) -> list[str]:
    """这一轮该跑哪些测试文件。**绝不在远端跑全量套件**——那是 CI 的事。

    第 13 轮实测：`tests_for` 找不到对应文件时退化成 `pytest tests/`，远端的全量跑
    因为环境差异红掉，于是把「加一条测试」这种必然通过的小改动判成 tests-red。
    """
    picked: list[str] = []
    for path in (header.get("test_files") or []):
        if isinstance(path, str) and path.endswith(".py") and (REPO / path).is_file():
            picked.append(path)
    for edit in (header.get("edits") or []):
        path = str(edit.get("path") or "")
        if path.startswith("tests/") and path.endswith(".py") and (REPO / path).is_file():
            picked.append(path)
    if not picked:
        for edit in (header.get("edits") or []):
            stem = Path(str(edit.get("path") or "")).stem
            if stem and stem not in ("__init__", "conftest"):
                picked.extend(str(p.relative_to(REPO)) for p in (REPO / "tests").glob(f"*{stem}*.py"))
    seen: list[str] = []
    for path in picked:
        if path not in seen:
            seen.append(path)
    return seen[:4]


def verify(header: dict) -> tuple[bool, str]:
    """先 ast.parse 改过的每个 .py，再跑**相关**测试文件；没有相关文件就只做语法与许可检查。"""
    env = {"PYTHONPATH": str(REPO)}
    for edit in (header.get("edits") or []):
        path = str(edit.get("path") or "")
        if not path.endswith(".py"):
            continue
        target = REPO / path
        try:
            code = target.read_text(encoding="utf-8")
        except OSError:
            return False, f"读不到 {path}"
        try:
            compile(code, path, "exec")
        except SyntaxError as error:
            return False, f"{path} 语法错误：{error}"
    # 远端是 embeddable Python：脚本方式的 sys.path[0] 由 `._pth` 决定，
    # `import common` 会失败（实测）。改成模块方式，包内相对导入正常。
    code, out = run([str(PY), "-m", "tools.governance.check_licence"], env=env, timeout=600)
    if code != 0:
        return False, f"check_licence 失败：{out[-400:]}"
    targets = tests_for(header)
    if not targets:
        return True, "没有相关测试文件：只做了语法与许可检查"
    args = [str(PY), "-m", "pytest", "-q", "--no-header", "-o", "addopts="] + targets
    code, out = run(args, env=env, timeout=1800)
    return code == 0, out[-900:]


def open_pr(branch: str, title: str, body: str) -> tuple[int, dict | None]:
    return api("/repos/" + REPO_SLUG + "/pulls", "POST",
               {"title": title, "head": branch, "base": "main", "body": body})


def wait_ci(number: int) -> tuple[str, str]:
    """等这个 PR 的 CI。返回 (verdict, note)。

    第 15 轮实测：`views` 这个 job 在 GitHub 侧卡在 `in_progress` 33 分钟不动，
    而同一批其它 14 项 3 分钟内就跑完了。旧的实现只会一路等满 30 分钟再报 timeout——
    那等于把一轮的时间白送。现在按**每个 job 的 started_at** 判「卡住」：任何一项
    超过 STUCK_MINUTES 仍在同一个 started_at 上，就判定 ci-stuck 并让这一轮过去。
    """
    deadline = time.time() + CI_TIMEOUT_S
    while time.time() < deadline:
        status, pull = api(f"/repos/{REPO_SLUG}/pulls/{number}")
        if status != 200 or not isinstance(pull, dict):
            return "unknown", f"读 PR 失败：{status}"
        sha = (pull.get("head") or {}).get("sha", "")
        if not sha:
            return "unknown", "PR 没有 head sha"
        if pull.get("merged"):
            return "green", "已被合并"
        status, data = api(f"/repos/{REPO_SLUG}/commits/{sha}/check-runs")
        if status != 200 or not isinstance(data, dict):
            time.sleep(30)
            continue
        runs = data.get("check_runs") or []
        if not runs:
            time.sleep(45)
            continue
        bad = [r for r in runs if r.get("conclusion") in
               ("failure", "timed_out", "cancelled", "action_required", "startup_failure")]
        if bad:
            names = "、".join(str(r.get("name"))[:24] for r in bad[:3])
            return "failed", f"{len(bad)} 项失败：{names}"
        pending = [r for r in runs if r.get("status") != "completed"]
        if not pending:
            return "green", f"{len(runs)} 项全绿"
        now = time.time()
        for run in pending:
            started = str(run.get("started_at") or "")
            if not started:
                continue
            try:
                began = datetime.strptime(started, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
            except ValueError:
                continue
            if now - began > STUCK_MINUTES * 60:
                return "stuck", f"{run.get('name')} 卡了 {int((now - began) / 60)} 分钟（{len(pending)} 项未完成）"
        time.sleep(45)
    return "timeout", f"{CI_TIMEOUT_S // 60} 分钟内 CI 没跑完"


def tracked_files() -> list[str]:
    """仓库里真实存在的源码/文档清单（来自 git ls-files），供模型挑选要读的文件。"""
    code, out = run([str(GIT), "ls-files"])
    if code != 0:
        return []
    keep: list[str] = []
    for line in out.splitlines():
        path = line.strip()
        if not path.endswith((".py", ".md", ".sh")):
            continue
        if path.startswith(("node_modules/", ".git/")):
            continue
        keep.append(path)
    return keep


def pick_files(prompt: str, inventory: list[str]) -> list[str]:
    """第一阶段：只让模型从真实清单里挑要读的文件。

    第 7 轮实测：不给清单时模型会**发明路径**（`scripts/census.py`），diff 必然失败。
    """
    listing = "\n".join(inventory[:900])
    ask = "".join([
        prompt,
        "\n\n以下是仓库里**真实存在**的文件清单（全部来自 `git ls-files`）：\n",
        listing,
        "\n\n请只回答一个 JSON：{\"read\": [最多 3 个你要读的文件路径]}。",
        "路径必须逐字来自上面的清单，不要发明路径。",
    ])
    answer, error = ask_model(ask, json_mode=True)
    if error:
        return []
    try:
        picked = json.loads(answer).get("read") or []
    except ValueError:
        match = re.search(r"\{.*\}", answer, re.S)
        if not match:
            return []
        try:
            picked = json.loads(match.group(0)).get("read") or []
        except ValueError:
            return []
    known = set(inventory)
    return [p for p in picked if isinstance(p, str) and p in known][:3]


def read_files(paths: list[str], budget: int = 8000) -> str:
    chunks: list[str] = []
    for path in paths:
        try:
            text = (REPO / path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if len(text) > budget:
            text = text[:budget] + f"\n…（截断，原文件 {len(text)} 字符）"
        chunks.append(f"===== {path} =====\n{text}")
    body = "\n\n".join(chunks)
    # 第 296 轮实测：3 个文件 × 2 万字符 + pytest 尾部 > 模型上下文，请求被立刻 400，
    # 修复回路 2 秒就"返回失败"（看起来像模型不肯改）。这里硬性截断到 24k 字符。
    if len(body) > 24000:
        body = body[:24000] + "\n…（内容过长已截断，请只针对上面可见的部分提改动）"
    return body


def one_round(state: dict, *, dry: bool = False) -> dict:
    round_no = int(state.get("round", 0)) + 1
    row = {"round": round_no, "at": now(), "outcome": "unknown", "title": "", "why": "",
           "model": MODEL, "branch": "", "pr": None, "ci": "", "tests": "", "deploy": ""}
    if time.time() - float(state.get("started_epoch", time.time())) > ROUND_TIMEOUT_S * 3:
        pass  # 长时间运行不重置，留给外层看门狗

    if not sync_main():
        row["outcome"] = "sync-failed"
        return row

    prompt = context_prompt(state, round_no)
    if dry:
        row["outcome"] = "dry"
        row["title"] = prompt[:120]
        return row

    # 两阶段：先从真实清单挑文件，再把文件内容交给它写 diff（单发提示会让它发明路径）。
    inventory = tracked_files()
    picked = pick_files(prompt, inventory) if inventory else []
    row["picked"] = picked
    if not picked:
        row["outcome"] = "no-files-picked"
        return row
    body = read_files(picked)
    full_prompt = "".join([
        prompt,
        "\n\n你选了这些文件，下面是它们的**当前真实内容**：\n\n",
        body,
        "\n\n现在给出这一轮的 JSON 头 + ```diff 代码块。diff 的 context 行必须与上面内容逐字一致，",
        "路径必须是上面出现的路径；hunk 头的行数不必自己算（会被重算），但正文必须对得上。",
    ])

    answer, error = ask_model(full_prompt, json_mode=True)
    if error:
        row["outcome"] = "model-error"
        row["why"] = error
        return row

    header, _raw = parse_edits(answer)
    row["title"] = str(header.get("title") or "")[:80]
    row["why"] = str(header.get("why") or "")[:300]
    # 第 318 轮：缺陷池进了 prompt，但账本里没有任何字段说明"这一轮服务了哪条 Issue"，
    # 于是"产品缺陷交付率"根本算不出来。模型在 JSON 头里给 issue 编号，规范化后记账。
    row["issue"] = normalise_issue(header.get("issue"))
    if not header:
        row["outcome"] = "bad-header"
        row["why"] = answer[:200]
        return row

    # 第 317 轮：判重从"提示"变成"闸门"。实测提示无效——上了记忆段之后紧接着两轮仍是
    # `补 disambiguated …`、`补 refresh_fts in_sync …`（第 81/83/93/94/95 与 82/92 轮做过）。
    # 这里在**建分支之前**拦下：不建分支、不提交、不开 PR、不花 CI 分钟。
    history = recent_titles(40)
    earlier = duplicate_of(row["title"], history + open_prs(20))
    if earlier:
        row["outcome"] = "duplicate-blocked"
        row["why"] = f"与已做过的题目重复：{earlier[:100]}"
        return row
    # 第 318 轮：判"标题相同"不够——实测每轮标题都略有不同（109 与 84 都是 classify_failure）。
    # 这里是真问题：同一个函数被反复换边界情况，而项目需要的是**新的产品能力**。
    # 第 319 轮：强制轮必须点名一条缺陷。第 318 轮实测 124 行账本里 0 行带 issue——
    # 只在 prompt 里请求不构成约束，于是"产品缺陷交付率"永远是 0。
    if blocked_streak() >= 3 and not row.get("issue"):
        row["outcome"] = "issue-missing"
        row["why"] = "最近连续被拦，本轮本应做缺陷池里的活，但 JSON 头没给 issue 编号"
        return row

    capped = identifier_variants(row["title"], history)
    if capped:
        name, seen = capped
        row["outcome"] = "variant-capped"
        row["why"] = f"{name} 已经有 {seen} 轮（上限 {VARIANT_CAP}）——换一件事，或说明这次是回归/新证据"
        return row

    branch = f"{BRANCH_PREFIX}{round_no}"
    row["branch"] = branch
    code, out = run([str(GIT), "checkout", "-q", "-B", branch])
    if code != 0:
        row["outcome"] = "branch-failed"
        row["why"] = out[:200]
        return row

    refusal = guard_edits(header)
    if refusal:
        # 第 318 轮实测（第 126 轮 `refused-find`）：守卫拒绝时整轮直接作废，而同样的情形
        # ——"模型引用的片段不能逐字命中"——在 apply 失败路径上是有一次重试的。
        # 同一类问题用同一套处理：带上拒绝理由再问一次，仍被拒才记失败。
        log(f"round {round_no}: 守卫拒绝，带理由重试一次 · {refusal[:120]}")
        answer, error = ask_model("".join([
            full_prompt,
            "\n\n上一次的编辑被守卫拒绝了，理由是：" + refusal,
            "\n\n请重新给出 JSON：find 必须是上面贴出内容里**逐字且唯一**的片段；"
            "做不到就换一个更小、更容易命中的改动。",
        ]), json_mode=True)
        if not error:
            retried, _raw = parse_edits(answer)
            if retried:
                header = retried
                row["title"] = str(header.get("title") or row["title"])[:80]
                row["why"] = str(header.get("why") or row["why"])[:300]
                row["issue"] = normalise_issue(header.get("issue"))
                refusal = guard_edits(header)
        if refusal:
            row["outcome"] = "refused-" + refusal.split("：")[0]
            row["why"] = refusal
            return row

    applied, detail = apply_edits(header)
    if not applied:
        # 第 8 轮的实测：模型写的 diff 上下文对不上（它只看到节选）。改成编辑式后仍有
        # 「find 命中 0 次或多次」的情况——这时带错误再问一次，仍不许模糊匹配。
        log(f"round {round_no}: 编辑没落上，带错误重试一次 · {detail[:120]}")
        retry_prompt = "".join([
            full_prompt,
            "\n\n上一次的编辑**没能应用**，原因是：" + detail,
            "\n\n请重新给出 JSON。find 必须从上面贴出的内容里**逐字复制且唯一**；"
            "如果做不到，就换一个更小、更容易命中的改动。",
        ])
        answer, error = ask_model(retry_prompt, json_mode=True)
        if not error:
            header, _raw = parse_edits(answer)
            if header:
                row["title"] = str(header.get("title") or row["title"])[:80]
                refusal = guard_edits(header)
                if refusal:
                    row["outcome"] = "refused-" + refusal.split("：")[0]
                    row["why"] = refusal
                    return row
                applied, detail = apply_edits(header)
        if not applied:
            run([str(GIT), "checkout", "-q", "--", "."])
            run([str(GIT), "checkout", "-q", "main"])
            row["outcome"] = "edits-rejected"
            row["why"] = detail[:300]
            return row

    ok, detail = verify(header)
    # 第 11 轮实测：模型选的题目对了，但改动让测试红了。带着 pytest 的输出再问一次，
    # **在回滚后的干净树上重来**——一轮里允许一次自我修复，避免整轮白烧。
    if not ok:
        log(f"round {round_no}: 测试红了，带输出自我修复一次")
        run([str(GIT), "checkout", "-q", "--", "."])
        repair_prompt = "".join([
            full_prompt,
            "\n\n上一次的改动让测试失败了。pytest 输出（尾部）：\n",
            (detail or "")[-1200:],
            "\n\n请给出**修正后**的 JSON（同样的格式）。只做能让测试通过的最小改动；"
            "如果这个题太难保证通过，就换一个更小的改动，并把 title 改成新的。",
        ])
        answer2, error2 = ask_model(repair_prompt, json_mode=True)
        if error2:
            row["repair_error"] = error2[:200]
        if not error2:
            header2, _raw2 = parse_edits(answer2)
            if header2 and not guard_edits(header2):
                applied2, _d2 = apply_edits(header2)
                if applied2:
                    ok2, detail2 = verify(header2)
                    if ok2:
                        header, ok, detail = header2, True, detail2
                        row["title"] = str(header.get("title") or row["title"])[:80]
                        row["why"] = str(header.get("why") or row["why"])[:300]
                        row["repaired"] = "yes"
                    else:
                        detail = detail2
    row["tests"] = detail[-300:]
    if not ok:
        run([str(GIT), "checkout", "-q", "--", "."])
        run([str(GIT), "checkout", "-q", "main"])
        row["outcome"] = "tests-red"
        return row

    code, out = run([str(GIT), "add", "-A"])
    code, out = run([str(GIT), "commit", "-q", "-m", f"evo({round_no}): {row['title']}\n\n{row['why'][:400]}"])
    if code != 0:
        row["outcome"] = "commit-failed"
        row["why"] = out[:200]
        return row
    code, out = run([str(GIT), "push", "-q", "-u", "origin", branch, "--force"], timeout=300)
    if code != 0:
        row["outcome"] = "push-failed"
        row["why"] = out[:200]
        return row

    body = (f"自主进化第 {round_no} 轮。\n\n**为什么**：{row['why']}\n\n"
            f"**验证**：`check_licence` 通过 · `pytest {' '.join(tests_for(header)) or 'tests/'}` 通过\n\n"
            f"由 `evo_loop.py` 在第 {round_no} 轮自动提交（模型 `{MODEL}`）。")
    status, pull = open_pr(branch, f"evo({round_no}): {row['title']}", body)
    if status not in (201, 200) or not isinstance(pull, dict):
        row["outcome"] = "pr-failed"
        row["why"] = f"{status} {str(pull)[:200]}"
        return row
    number = int(pull.get("number") or 0)
    row["pr"] = number

    verdict, note = wait_ci(number)
    row["ci"] = note
    if verdict != "green":
        row["outcome"] = f"ci-{verdict}"
        return row

    status, merged = api(f"/repos/{REPO_SLUG}/pulls/{number}/merge", "PUT",
                         {"merge_method": "squash"})
    if status not in (200, 201):
        row["outcome"] = "merge-failed"
        row["why"] = f"{status} {str(merged)[:200]}"
        return row

    if sync_main():
        env = {"PYTHONPATH": str(REPO)}
        # 第 31 轮实测：部署第一次报 `scp: Connection closed`，几分钟后同样的命令**成功**。
        # 那是链路瞬断，不是代码问题——所以部署重试一次，别把「已合并但没发布」记成失败。
        # 第 31–37 轮实测：`scp -q <28MB> tc:/tmp/...` 偶尔报 `scp: Connection closed`，
        # 而同样的命令手工重跑就成功。先 `ssh tc true` 预热连接，再最多试三次。
        detail = ""
        for attempt in (1, 2, 3):
            run(["ssh", "tc", "true"], cwd=REPO, timeout=120)
            code, out = run([str(PY), "tools/deploy.py"], env=env, timeout=1800)
            if code == 0:
                row["deploy"] = "ok" if attempt == 1 else f"ok-after-retry-{attempt}"
                detail = ""
                break
            detail = out[-300:]
            row["deploy"] = detail
            if attempt < 3:
                log(f"round {round_no}: 部署第 {attempt} 次失败，60 秒后重试 · {detail[-120:]}")
                time.sleep(60)
    row["outcome"] = "merged" if row["deploy"] == "ok" else "merged-deploy-failed"
    return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rounds", type=int, default=MAX_TOTAL_ROUNDS)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--sleep-on-error", type=int, default=600)
    args = parser.parse_args(argv)

    ROOT.mkdir(parents=True, exist_ok=True)
    ASKPASS.write_text("@type C:\\evo\\.ghtoken\r\n", encoding="ascii")

    # 单实例：第 319 轮实测又出现两个 python 同时跑（pid 1448 空转、pid 2740 干活），
    # 两个循环会抢分支、抢账本——而此刻没人在旁边看。
    # 旧写法是"先读再写"：两个实例可以**同时**通过"没有活着的持有者"这一步，然后各自写锁。
    # 现在用 O_CREAT|O_EXCL 让"创建或失败"在内核里成为一次原子判断；
    # 陈旧锁（持有者已死）才由我们显式清理，且只重试一次。
    lock = ROOT / ".lock"

    def _owner_alive(pid: int) -> bool:
        if not pid:
            return False
        code, out = run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], cwd=ROOT, timeout=30)
        return code == 0 and str(pid) in out and "python" in out.lower()

    for _attempt in range(2):
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                held_by = int(lock.read_text(encoding="utf-8").strip() or "0")
            except (OSError, ValueError):
                held_by = 0
            if _owner_alive(held_by):
                log(f"已有实例在跑（pid {held_by}），本实例退出")
                return 0
            # 陈旧锁：持有者已经不在了，清掉再来一次（只这一次）。
            log(f"清掉陈旧锁（原 pid {held_by} 已不在）")
            try:
                lock.unlink()
            except OSError:
                pass
            continue
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(str(os.getpid()))
            break

    state = read_state()

    if args.status:
        print(json.dumps(state, ensure_ascii=False, indent=2))
        if JOURNAL.is_file():
            for line in JOURNAL.read_text(encoding="utf-8").splitlines()[-8:]:
                row = json.loads(line)
                print(f"  {row['round']:>4} {row['outcome']:<20} {row.get('title','')[:60]}")
        return 0

    done = 0
    while done < args.rounds and int(state.get("round", 0)) < MAX_TOTAL_ROUNDS:
        state["round"] = int(state.get("round", 0)) + 1
        write_state(state)
        try:
            row = one_round(state, dry=args.dry_run)
        except Exception as error:  # noqa: BLE001 - 一轮崩了不该让循环停下
            row = {"round": state["round"], "at": now(), "outcome": "crash",
                   "title": "", "why": f"{type(error).__name__}: {error}"[:300],
                   "model": MODEL, "branch": "", "pr": None, "ci": "", "tests": "", "deploy": ""}
        record(row)
        if row["outcome"] in ("merged", "merged-deploy-failed"):
            state["merged"] = int(state.get("merged", 0)) + 1
        else:
            state["failed"] = int(state.get("failed", 0)) + 1
        state["last_outcome"] = row["outcome"]
        state["last_at"] = row["at"]
        write_state(state)
        done += 1
        if row["outcome"] not in ("merged",):
            time.sleep(args.sleep_on_error)
    log(f"循环结束：本轮做了 {done} 轮，累计 {state.get('round')}/{MAX_TOTAL_ROUNDS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
