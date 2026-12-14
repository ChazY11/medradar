#!/usr/bin/env python3
"""Which patent sources can this host actually reach, and what does each one need?

Measured 2026-11-30 while trying to grow the patent line past 394 patents: `patents.google.com` answers **503 with
Google's "Sorry" page** (it blocks this datacentre), `ops.epo.org` answers 403 Fair Use without a key, the PatentsView
API redirects to its website (the API has required a key since 2025), and PATENTSCOPE returns its search form rather
than results because the query is a JSF POST. So the line is stuck at whatever one batch produced, and that is a
source problem, not a capacity problem.

    python3 tools/patent_sources.py                 # probe every candidate, print verdicts
    python3 tools/patent_sources.py --json
    python3 tools/patent_sources.py --only patentsview

Each verdict is one of `ok`, `needs-key`, `blocked`, `no-results`, `unreachable`. The difference matters: `needs-key`
is an operator action with a known fix, `blocked` is a source deciding it does not serve this host, and `no-results`
is a URL shape that does not carry the query - three different answers that would otherwise all look like "failed".
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")

#: (key, label, url, what a healthy answer looks like, what it needs)
CANDIDATES: tuple[tuple[str, str, str, str, str], ...] = (
    ("google", "Google Patents (xhr/query)", "https://patents.google.com/xhr/query?url=assignee%3Dmedtronic",
     "JSON with results.total_num_results", "nothing"),
    # Measured 2026-11-30: this hostname is NXDOMAIN from the resolver, from 1.1.1.1, from 8.8.8.8 and over DoH. So a
    # key would not have helped - the name does not resolve from here at all, which is a different problem from "no key".
    # 第 276 轮复核：`search.patentsview.org` 在 Cloudflare DoH 上是 **NXDOMAIN（status=3）**，
    # 也就是**这个网址已经不存在**，不是「本机 DNS 坏了」。现役主机是 `api.patentsview.org`
    # （DoH status=0，本机也解析得出），它需要 key——那是「操作员动作」，与「网址过期」是两件事。
    ("patentsview", "PatentsView API (api.patentsview.org)",
     "https://api.patentsview.org/patents/query?q=%7B%22assignee_organization%22:%22Medtronic%22%7D",
     "JSON with patents[]", "an API key"),
    ("patentsview-legacy", "PatentsView legacy api.patentsview.org",
     "https://api.patentsview.org/patents/query?q=%7B%22assignee_organization%22:%22Medtronic%22%7D&f=%5B%22patent_number%22%5D",
     "JSON with patents[]", "nothing (retired 2025)"),
    ("epo", "EPO OPS", "https://ops.epo.org/3.2/rest-services/published-data/search?q=pa%3Dmedtronic",
     "XML with ops:search-result", "an OAuth key"),
    ("patentscope", "WIPO PATENTSCOPE",
     "https://patentscope.wipo.int/search/en/result.jsf?query=PA:(medtronic)",
     "HTML listing patent numbers", "nothing (but a JSF POST form)"),
    ("espacenet", "Espacenet", "https://worldwide.espacenet.com/searchResults?query=pa%3Dmedtronic",
     "HTML listing results", "a session"),
    ("lens", "Lens.org", "https://www.lens.org/lens/api/search/patent", "JSON", "an API token"),
    # NODATA (no A record) rather than NXDOMAIN: the name exists, no address is published here.
    # 同上：`bulkdata.uspto.gov` 在 DoH 上是 NOERROR 但**没有 A 记录**，而 `data.uspto.gov`
    # 有（本机也解析得出）。探一个没有地址的名字，只会得到「我们这里不行」的假结论。
    ("uspto-bulk", "USPTO data.uspto.gov", "https://data.uspto.gov/", "HTML directory",
     "multi-GB files"),
)


def _classify_resolution(host: str, resolver=None) -> tuple[str, str]:
    """名字到底怎么了：`ok` / `gone`（NXDOMAIN，网址已不存在）/ `no-address`（名字在、没地址）/ `resolver-error`。

    第 276 轮实测：`search.patentsview.org` 在 Cloudflare DoH 上是 status=3（NXDOMAIN），
    本机也解析不出——**这个网址已经不存在**。而旧文案把 NXDOMAIN 与「本机 DNS 坏了」写成同一句
    「域名在本机解析不了」，读者会去修 DNS，而真实动作是**换网址**。
    """
    import socket

    resolve = resolver or socket.getaddrinfo
    try:
        answers = resolve(host, 443)
    except socket.gaierror as error:
        code = error.errno if getattr(error, "errno", None) is not None else error.args[0]
        if code in (socket.EAI_NONAME, -2, 8):      # NXDOMAIN / NODATA
            return "gone", "域名不存在（NXDOMAIN）——候选网址过期，要换网址"
        if code in (socket.EAI_AGAIN, -3):           # 临时解析失败
            return "resolver-error", "解析暂时失败（EAI_AGAIN）——稍后重试，不是网址问题"
        return "resolver-error", f"解析失败 errno={code}"
    except Exception as error:                       # noqa: BLE001 - 解析器的异常不该让工具崩
        return "resolver-error", f"解析异常 {type(error).__name__}"
    if not answers:
        return "no-address", "名字存在但没有地址（NODATA）"
    return "ok", ""


def _host_is_clean(url: str) -> bool:
    """#790：探测前先确认链接文字里的主机就是真实主机。

    `https://evil.com@api.patentsview.org/...` 的 hostname 是白名单主机，但读者点开落到 evil.com；
    反斜杠在部分浏览器里被当作路径分隔符，同理。这类伪装在 is_fda_source_url 里已判为不合格，
    专利探测侧此前完全没有校验，会把伪装链接的 200 当成「源可用」。
    """
    from urllib.parse import urlparse

    text = str(url or "")
    if any(ch in text for ch in ("\\", "\t", "\n", "\r", " ")):
        return False
    # 第 669 轮（#790）：全角字符（／．＠ 等）在部分浏览器里会被规范化为 ASCII 分隔符，
    # `https://api.patentsview.org／evil.com` 的 hostname 仍是白名单主机，但读者点开落到别处，
    # 与已修的反斜杠/空白/userinfo 伪装同类，必须判为不合格。
    if any(ord(ch) > 127 for ch in text):
        return False
    try:
        parsed = urlparse(text)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    return bool(parsed.hostname)


def probe(url: str, *, timeout: float = 25.0) -> dict[str, Any]:
    if not _host_is_clean(url):
        return {"status": 0, "bytes": 0, "text": "",
                "error": "伪装链接：主机名与链接文字不一致，拒绝探测", "url": url}
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/json, text/html;q=0.9"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(200_000)
            return {"status": response.status, "bytes": len(body),
                    "text": body[:4000].decode("utf-8", "replace")}
    except urllib.error.HTTPError as error:
        try:
            body = error.read(4000)
        except Exception:  # noqa: BLE001 - the status is enough
            body = b""
        return {"status": error.code, "bytes": len(body), "text": body.decode("utf-8", "replace")}
    except Exception as error:  # noqa: BLE001 - a probe records, it does not raise
        return {"status": 0, "bytes": 0, "text": "", "error": f"{type(error).__name__}: {error}",
                "url": url}


def verdict(key: str, result: dict[str, Any]) -> tuple[str, str]:
    """(verdict, reason) from one probe result. Never returns `ok` for a 200 that carries no data."""
    status = int(result.get("status") or 0)
    text = str(result.get("text") or "")
    lowered = text.lower()
    if status == 0:
        error = str(result.get("error") or "")
        # A name that does not resolve is its own verdict: no key or proxy fixes it, and calling it "unreachable" next
        # to a 403 hides the difference between "buy a key" and "this name does not exist here".
        if "Name or service not known" in error or "getaddrinfo" in error:
            # 第 276 轮：把「网址已不存在」与「本机 DNS 坏了」分开。前者要换网址，后者要修解析，
            # 而旧文案一律写成「本机解析不了」，读者会去修 DNS。
            host = ""
            try:
                host = urllib.parse.urlsplit(result.get("url") or "").hostname or ""
            except Exception:  # noqa: BLE001
                host = ""
            state, why = _classify_resolution(host) if host else ("gone", "解析不出，且拿不到主机名")
            if state == "gone":
                return "gone", why
            if state == "no-address":
                return "no-address", why
            return "no-dns", f"{why}（主机 {host or '未知'}）"
        return "unreachable", error[:110]
    if status in (401, 402, 403) or "fair use" in lowered or "x-api-key" in lowered:
        return "needs-key", f"HTTP {status}"
    if status == 503 or "sorry" in lowered[:400] or "unusual traffic" in lowered:
        return "blocked", f"HTTP {status} - 源拒绝这台主机"
    if status >= 400:
        return "unreachable", f"HTTP {status}"
    # A 200 is only `ok` when the body actually holds records.
    markers = {"google": "total_num_results", "patentsview": '"patents"', "patentsview-legacy": '"patents"',
               "epo": "search-result", "patentscope": "resultList", "espacenet": "resultList",
               "lens": '"data"', "uspto-bulk": "bulkdata"}
    marker = markers.get(key, "")
    if marker and marker.lower() not in lowered:
        return "no-results", "HTTP 200 但没有记录（可能是表单页或跳转页）"
    return "ok", "HTTP 200 且含记录标记"


def render_markdown(rows: list[dict[str, Any]], *, generated_at: str = "") -> str:
    """把探测结果渲染成一页可提交的 markdown（每次重跑都会覆盖它）。

    为什么要生成、而不是手写：第 276 轮查 E 网络时，`8 个源 0 个可用` 这个结论花了半小时
    （DoH 复核、本机解析、旧网址与新网址对比）。手写的文档会腐烂，而这一页只要重跑一次就更新，
    `generated_at` 写在页首，读者一眼看得出它有多新。
    """
    usable = [row["key"] for row in rows if row["verdict"] == "ok"]
    head = (
        "# E 网络（知识产权）能力现状\n\n"
        f"生成时间：{generated_at} · 由 `python tools/patent_sources.py --markdown` 生成，"
        "**不要手工编辑**（下次重跑会覆盖）。\n\n"
        f"本机实测：**{len(rows)} 个源，{len(usable)} 个可用**"
        + (f"（{'、'.join(usable)}）" if usable else "") + "。\n\n"
        "| 源 | 判定 | 需要 | 依据 |\n"
        "|---|---|---|---|\n"
    )
    lines = []
    for row in rows:
        label = str(row.get("label") or row.get("key") or "").replace("|", "\\|")
        reason = str(row.get("reason") or "").replace("|", "\\|").replace("\n", " ")
        needs = str(row.get("needs") or "").replace("|", "\\|")
        lines.append(f"| {label} | `{row.get('verdict')}` | {needs} | {reason} |")
    tail = (
        "\n## 判定的含义\n\n"
        "* `ok` —— 现在就能取数；\n"
        "* `needs-key` —— 缺凭据，是**操作员动作**，不是我们写错；\n"
        "* `blocked` —— 源主动拒绝这台主机（例如 Google 对数据中心 503）；\n"
        "* `gone` —— 域名已不存在（NXDOMAIN）：**候选网址过期，要换网址**；\n"
        "* `no-address` —— 名字存在但没有地址（NODATA）；\n"
        "* `no-results` —— HTTP 200 但拿不到记录（表单页/跳转页/已退役）；\n"
        "* `resolver-error` —— 本机解析暂时失败，稍后重试即可。\n"
    )
    return head + "\n".join(lines) + "\n" + tail


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--only", action="append", default=[], help="probe just these keys")
    parser.add_argument("--markdown", action="store_true", help="print a regenerable markdown page")
    parser.add_argument("--out", help="write the markdown page here (implies --markdown)")
    args = parser.parse_args()

    rows = []
    for key, label, url, healthy, needs in CANDIDATES:
        if args.only and key not in args.only:
            continue
        state, reason = verdict(key, probe(url))
        rows.append({"key": key, "label": label, "url": url, "verdict": state,
                     "reason": reason, "needs": needs, "expects": healthy})

    if args.markdown or args.out:
        import datetime as _dt
        page = render_markdown(rows, generated_at=_dt.datetime.now(_dt.timezone.utc)
                               .strftime("%Y-%m-%dT%H:%MZ"))
        if args.out:
            from pathlib import Path as _Path
            _Path(args.out).write_text(page, encoding="utf-8")
            print(f"  已写入 {args.out}（{len(rows)} 个源）")
        else:
            print(page)
        return 0 if any(r["verdict"] == "ok" for r in rows) else 1

    if args.json:
        print(json.dumps({"sources": rows,
                          "usable": [r["key"] for r in rows if r["verdict"] == "ok"]}, ensure_ascii=False, indent=2))
        return 0 if any(r["verdict"] == "ok" for r in rows) else 1

    print(f"  {'源':<26} {'判定':<12} {'需要':<26} 依据")
    for row in rows:
        print(f"  {row['label'][:26]:<26} {row['verdict']:<12} {row['needs'][:26]:<26} {row['reason'][:44]}")
    usable = [row["key"] for row in rows if row["verdict"] == "ok"]
    print(f"  {len(rows)} 个源，{len(usable)} 个现在可用{('：' + '、'.join(usable)) if usable else ''}")
    if not usable:
        print("  没有一个免凭据源可用：要么给一个 key（PatentsView 免费），要么接受专利线停在现状。")
    return 0 if usable else 1


if __name__ == "__main__":
    raise SystemExit(main())
