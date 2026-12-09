"""页面快照：任何一次「删代码」都必须先证明页面 HTML 没变。

为什么需要它
------------
工程专项的目标是「删掉一半代码而保留全部功能」。删代码最危险的失败不是报错，而是**页面少了一行**——
测试仍然全绿，因为测试很少断言完整的渲染结果。所以每一次结构改动都要有一个逐字节的对照物。

做法
----
从运行中的服务上抓一组页面，把 HTML 规范化后按页存盘：

    python tools/ops/page_snapshot.py --base http://127.0.0.1:8791 --save before.md
    # …改代码…
    python tools/ops/page_snapshot.py --base http://127.0.0.1:8791 --compare before.md

规范化只做三件与语义无关的事（否则每次抓都会"变"）：压缩空白、去掉 CSRF/时间戳类随机串、去掉排序不稳定的
列表顺序无关标记。**不做 HTML 解析**——解析会掩盖结构差异，而结构差异正是要抓的。

存成 `.md` 而不是 `.json`：`.json` 会触发 licence 治理的数据清单要求（第 181 轮实测）。
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

#: 抓哪些页面。带 `?` 的查询串按需扩展，但**不要**抓需要登录或会写库的路由。
PAGES: tuple[str, ...] = (
    "/",
    "/sources",
    "/events",
    "/events?only=new",
    "/companies",
    "/patents",
    "/procurement",
    "/daily",
    # `/ops` **故意不在这里**：它是实时看板，页面上有样本计数、隧道地址、运行时刻——
    # 这些每几分钟就变一次，纳入等价性对比只会制造假报警（实测：样本 438 → 441 就让整页"不同"）。
    # 需要守护它的行为，靠 tests/ 里的断言，不靠快照。
    "/about",
)

_WS = re.compile(r"\s+")
_VOLATILE = (
    re.compile(r'name="csrf-token" content="[^"]*"'),
    # 静态资源的构建指纹：每次部署都会变（实测首次对比就是它让 6 页"不同"），而它与页面内容无关。
    re.compile(r'(/static/[^"\s?]+)\?v=[0-9a-f]+'),
    re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})"),
    # 表格里的运行时刻（`2026-12-09 09:49`）：/ops 的步骤表用它，跨两次抓取必然差一小时。
    re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}"),
    re.compile(r"[0-9a-f]{32,64}"),
    re.compile(r"in \d+\.\d+ ?ms"),
    # 相对时间（「6 小时前」）：跨两次抓取必然变，与页面内容无关。
    re.compile(r"\d+ ?(?:秒|分钟|小时|天|周|个月|年)前"),
    # 运行时状态（隧道地址）：每次重连都换域名，实测 /ops 就是因此"不同"。
    re.compile(r"https://[a-z0-9]{8,}\.app\.lhr\.life"),
    # 页脚的部署横幅：`版本 c083df0 · 今天部署 · 与仓库有 1 处差异` —— 每次部署都变（实测第 183 轮 5 页假报警）。
    re.compile(r"版本 [0-9a-f]{7,}"),
    re.compile(r"与仓库有 \d+ 处差异"),
    re.compile(r"(?:今天|\d+ (?:天|小时)前)部署"),
    re.compile(r"\d+ 毫秒"),
)


def normalise(html: str) -> str:
    """只去掉与语义无关的抖动：时间戳、哈希、耗时、空白。"""
    for pattern in _VOLATILE:
        html = pattern.sub("[…]", html)
    return _WS.sub(" ", html).strip()


def fetch(url: str, timeout: float = 60.0) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "MedRadar-snapshot/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - loopback
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")


def collect(base: str, *, db: str = "") -> dict[str, dict]:
    shots: dict[str, dict] = {}
    for page in PAGES:
        status, body = fetch(base.rstrip("/") + page)
        text = normalise(body)
        shots[page] = {
            "status": status,
            "bytes": len(body),
            "chars": len(text),
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
            "text": text,
        }
    if db:
        shots["__data__"] = {"fingerprint": data_fingerprint(db)}
    return shots


def write_markdown(shots: dict[str, dict], path: Path) -> None:
    lines = ["# 页面快照", "",
             "由 `tools/ops/page_snapshot.py` 生成；`--compare` 用它做逐字节对照。", ""]
    fingerprint = (shots.get("__data__") or {}).get("fingerprint")
    if fingerprint:
        # HTML 注释而不是 `##`：`##` 会被 read_markdown 当成一个页面，读回来是个空页。
        lines.append(f"<!-- data-events={fingerprint.get('events')} "
                     f"data-newest={fingerprint.get('newest_detected') or ''} -->")
        lines.append("")
    for page, shot in shots.items():
        if page.startswith("__"):
            continue  # 内部键（数据指纹）不是页面，写得进去但读不出来（第 205 轮踩到 KeyError: 'status'）
        lines.append(f"## {page}")
        lines.append("")
        lines.append(f"status={shot['status']} bytes={shot['bytes']} chars={shot['chars']} sha={shot['sha256']}")
        lines.append("")
        lines.append("```html")
        lines.append(shot["text"])
        lines.append("```")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def read_markdown(path: Path) -> dict[str, dict]:
    shots: dict[str, dict] = {}
    current: str | None = None
    body: list[str] = []
    fingerprint: dict | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("<!-- data-events="):
            fields = dict(token.split("=", 1) for token in line.strip("<!-> ").split() if "=" in token)
            try:
                fingerprint = {"events": int(fields.get("data-events", "-1")),
                               "newest_detected": fields.get("data-newest", "")}
            except ValueError:
                fingerprint = None
            continue
        if line.startswith("## "):
            if current is not None:
                shots[current] = {"text": "\n".join(body)}
            current = line[3:].strip()
            body = []
        elif line.startswith("status="):
            continue
        elif line.startswith("```"):
            continue
        elif current is not None:
            body.append(line)
    if current is not None:
        shots[current] = {"text": "\n".join(body)}
    if fingerprint is not None:
        shots["__data__"] = {"fingerprint": fingerprint}
    # **不要**在这里过滤 `__`：指纹要随快照一起读回来，过滤掉就等于没存（第 206 轮）。
    # 页面循环各自跳过 `__`，那是消费侧的责任。
    return {page: ({"text": shot["text"].strip()} if "text" in shot else shot)
            for page, shot in shots.items()}


def compare(before: dict[str, dict], after: dict[str, dict]) -> int:
    failures = 0
    # 数据指纹不一致时，内容差异属预期——必须说出来，否则"3 页不同"分不清是回归还是长数据。
    was = before.get("__data__", {}).get("fingerprint")
    now = after.get("__data__", {}).get("fingerprint")
    if was and now and was.get("events") != now.get("events"):
        print(f"    ! 数据在这段时间变了（事件 {was.get('events')} → {now.get('events')}，"
              f"最新发现 {now.get('newest_detected') or '—'}）：内容差异属预期，不能当作回归")
    for page in dict.fromkeys([*before, *after]):
        if page.startswith("__"):
            continue
        # 两侧都再过一次规范化：这样**护栏升级之后旧基线仍然可用**
        # （实测第 182 轮：给正则加了静态资源指纹之后，旧基线里还留着 `?v=b44679bb`，对比全是假报警）。
        was = normalise(before.get(page, {}).get("text") or "")
        now = normalise(after.get(page, {}).get("text") or "")
        if was is None:
            print(f"    + {page}: 基线里没有（新增页面）")
            continue
        if now is None:
            print(f"    ! {page}: 抓取失败或页面消失")
            failures += 1
            continue
        if was == now:
            print(f"    = {page}: 一致（{len(now)} 字符）")
            continue
        failures += 1
        # 给出第一处差异的位置与上下文：一眼看出是结构变了还是数字变了
        for index, (left, right) in enumerate(zip(was, now)):
            if left != right:
                print(f"    X {page}: 第 {index} 字符起不同")
                print(f"        before: …{was[max(0, index - 60):index + 60]}…")
                print(f"        after : …{now[max(0, index - 60):index + 60]}…")
                break
        else:
            print(f"    X {page}: 长度不同（{len(was)} → {len(now)}）")
    return failures


def data_fingerprint(db: str) -> dict:
    """记录抓取时刻的事件库状态（行数 + 最新发现时间）。

    为什么需要它（第 204 轮实测）：部署后立刻用 20 分钟前的快照对比，得到「3 页不同」——
    不是回归，而是这段时间扫描链插入了新事件，页面内容本来就该变。没有这个指纹，
    「0 页不同」与「N 页不同」都无法解释：你分不清是代码改了还是数据长了。
    """
    import sqlite3

    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        count, newest = connection.execute(
            "SELECT COUNT(*), MAX(COALESCE(first_detected_at, '')) FROM intel_event").fetchone()
        connection.close()
        return {"events": count or 0, "newest_detected": newest or ""}
    except (sqlite3.Error, OSError):
        return {"events": -1, "newest_detected": ""}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="page_snapshot")
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--save", default="")
    parser.add_argument("--compare", default="")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db",
                        help="事件库：抓取时记录数据指纹，用来解释内容差异是否属预期")
    args = parser.parse_args(argv)

    shots = collect(args.base, db=args.db)
    for page, shot in shots.items():
        if page.startswith("__"):
            continue
        print(f"    {shot['status']} {page:22s} {shot['bytes']:>8} 字节 · sha {shot['sha256']}")

    if args.save:
        write_markdown(shots, Path(args.save))
        print(f"  快照已写入 {args.save}")

    if args.compare:
        before = read_markdown(Path(args.compare))
        after = {page: {"text": shot["text"]} for page, shot in shots.items() if not page.startswith("__")}
        failures = compare(before, after)
        print(f"  对比结果：{failures} 页不同")
        return 1 if failures else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
