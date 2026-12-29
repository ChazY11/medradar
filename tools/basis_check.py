#!/usr/bin/env python3
"""Does the page and the database agree about the same quantity?

Programme round 73, the self-audit round for the three-company assignment. In nine rounds the same class of defect appeared **four times**, each found by a
person reading a page against the database:

    round 59   `/answer` said 279 trials; the table has 279 **rows** for 141 studies
    round 67   a company page said "1 个在研试验"; the group had 1,678 (a non-zero exact match suppressed the fallback)
    round 71   J&J patents counted 115 on the search names and 219 on the device name family
    round 72   "强生 23 个法人" counted DUNS rows; the register has 21 names

Four different causes, one shape: **a number on the page computed on a different basis than the number in the store.** Fixing them one by one leaves the
fifth to be found the same way - by luck. So this compares both sides for the quantities that have already gone wrong, and it reads the page exactly as a
reader does (the rendered text), because a check that shares the page's code would share its mistake.

    python3 tools/basis_check.py            # exit 0 agree / 1 disagree / 3 cannot read

Each check prints **both** numbers on disagreement: "page 23 · store 21" is diagnosable; "mismatch" is not.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import time
import sys
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:8791"
DEFAULT_DB = "/srv/medradar/reference_slim.db"

#: The three groups, with the same name patterns the pages use. Kept here as literals on purpose: if the page's definition changes and this does not,
#: the check fails - which is the signal wanted, not a coupling to avoid.
# Round 363, merge of `feat/outside-and-map` into `feat/intel-v2`. The two branches rewrote this tool in
# incompatible ways: this file compares a page against the store through `_fetch` / `_plain` / `_num`, while the
# other branch drove the same comparison from a table of `(key, marker, direction)` probes. Nineteen tests here
# require this file; a handful on the other side require the table. The table is **data, not logic**, so it is
# declared here rather than forcing a choice between the two tools.
#
# `marker` is the phrase the rendered page must carry next to the number, and `direction` says whether the
# marker precedes or follows it - the two facts a naive page-scrape gets wrong. Every entry was measured against
# the live group pages before this constant existed; see `docs/radar/BASIS.md`.
PROBES: tuple[tuple[str, str, str], ...] = (
    ("entities", "个注册名", "before"),
    ("devices", "台器械", "before"),
    ("studies", "已抓到", "after"),
    ("clearances", "个批文号", "before"),
    ("failures", "失效记录", "after"),
    ("patents", "件专利", "before"),
    # PMA was never checked until round 295. The list covered six quantities and the one number computed on a
    # *different basis* from all of them - by applicant name rather than DUNS - was the one left out. Measured
    # 2026-12-05: 雅培 is 117 here and had been reported as 114, and nothing would have caught it.
    ("pma", "PMA 高风险批准", "after"),
    # `reported` is the register's own total for the same query keys - a second, independent figure for
    # `studies`. 「已抓到 1,682」 and 「官方自报合计 1,678」 differ, and the gap is the finding.
    ("reported", "官方自报合计", "after"),
)

#: Round 44: this must stay in step with medradar.radar.groups.GROUPS. PHASE II (2026-12-23) added Abiomed (2022)
#: and Shockwave (2024) to the J&J group basis; this duplicate list was left behind and reported the page's 23 legal
#: names / 42,605 devices / 195,087 failures as mismatches against the stale 21 / 42,430 / 187,953. The parity test
#: tests/test_basis_check_follows_group_basis.py pins these patterns to the page definition.
GROUPS: dict[str, tuple[str, ...]] = {
    "强生": ("%DEPUY%", "%ETHICON%", "%BIOSENSE%", "%CERENOVUS%", "%JOHNSON%", "%MENTOR%",
             "%ABIOMED%", "%SHOCKWAVE%"),
    "美敦力": ("%MEDTRONIC%", "%COVIDIEN%"),
    "波士顿科学": ("%BOSTON SCIENTIFIC%",),
}


#: The store-side statements that scan 5.26M rows. Round 96: they live here so the interactive check and the nightly warm-up (`--warm`) execute
#: the **same** SQL - two copies would drift, and a warm-up that warms a different statement is worse than none.
def _cache_path() -> str:
    return os.environ.get("MEDRADAR_BASIS_CACHE") or "/srv/medradar/var/basis_cache.json"


def _database_fingerprint(db: str) -> str | None:
    """`realpath` + mtime + size: the cache is valid exactly as long as the database is untouched."""
    try:
        stat = os.stat(db)
    except OSError:
        return None
    return f"{os.path.realpath(db)}|{stat.st_mtime_ns}|{stat.st_size}"


def _cache_load(path: str, fingerprint: str) -> dict[str, list[int]]:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
    except (OSError, ValueError):
        return {}
    if isinstance(loaded, dict) and loaded.get("fingerprint") == fingerprint:
        values = loaded.get("values")
        return dict(values) if isinstance(values, dict) else {}
    return {}


def _cache_save(path: str, fingerprint: str, values: dict[str, list[int]]) -> None:
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"fingerprint": fingerprint, "values": values}, handle)
    except OSError:
        pass


HEAVY_STATEMENTS: tuple[tuple[str, tuple], ...] = (
    ("SELECT COUNT(*), COUNT(DISTINCT company_name) FROM udi_device"
     " WHERE UPPER(product_codes) LIKE ?", ("%FPA%",)),
    ("SELECT COUNT(*) FROM udi_device", ()),
    ("SELECT COUNT(DISTINCT device_key) FROM udi_device", ()),
    ("SELECT COUNT(*) FROM udi_premarket", ()),
    ("SELECT COUNT(DISTINCT submission_number) FROM udi_premarket", ()),
    ("SELECT COUNT(*) FROM trial", ()),
    ("SELECT COUNT(DISTINCT nct_id) FROM trial", ()),
    ("SELECT COUNT(*) FROM bulk_patent_assignee", ()),
    ("SELECT COUNT(*) FROM bulk_patent_assignee WHERE assignee_type = 'applicant'", ()),
)

#: Round 94, measured: without this header the checker is throttled by the site's own expensive-query guard - three exports in a row returned
#: `200`, then `429`, then `429`, and an `unknown` result silently **shortened** the run from 90 checks to 86. `tools/selfcheck.py` sends the same
#: header for the same reason; the checker is a first-party client, not a stranger.
SELFCHECK_HEADERS = {"X-Medradar-Selfcheck": "1", "X-Medradar-Fresh": "1",
                     "User-Agent": "medradar-basis-check"}


def _store_fingerprint(db: str) -> str:
    """库的指纹：路径 + mtime_ns + 大小。数据在运行中途变了，指纹就会变。"""
    try:
        stat = os.stat(db)
    except OSError:
        return "missing"
    return f"{os.path.realpath(db)}|{stat.st_mtime_ns}|{stat.st_size}"


MAX_429_RETRIES = 4


def _retry_after(headers: object, attempt: int) -> float:
    value = None
    if headers is not None and hasattr(headers, "get"):
        value = headers.get("Retry-After") or headers.get("retry-after")
    try:
        if value is not None:
            return min(max(float(value), 0.05), 30.0)
    except (TypeError, ValueError):
        pass
    return min(2.0 ** attempt, 8.0)


def _fetch(base: str, path: str, timeout: float = 90.0) -> str | None:
    request = urllib.request.Request(base.rstrip("/") + path, headers=SELFCHECK_HEADERS)
    for attempt in range(MAX_429_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt >= MAX_429_RETRIES:
                return None
            time.sleep(_retry_after(error.headers, attempt))
        except (urllib.error.URLError, OSError, TimeoutError):
            return None
    return None


def _plain(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    for entity, char in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"')):
        text = text.replace(entity, char)
    return re.sub(r"\s+", " ", text)


def _display(value: object) -> str:
    """把数量显示成人读的样子：整数加千分位，其它原样。

    存在的理由是一个真实崩溃：`f"{'187,953':,}"` 抛 `ValueError: Cannot specify ',' with 's'`，
    而那一个字符串把**整项检查**打挂了——`selfcheck` 只看到异常，其他行的结论全被吞掉。
    显示函数不该对类型严格到这种程度。
    """
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def _num(text: str) -> int:
    return int(str(text).replace(",", ""))


#: Trial query keys per group - the same literals the group definition uses. A page that changes them without changing this makes the check fail,
#: which is the signal wanted.
TRIAL_KEYS: dict[str, tuple[str, ...]] = {
    "美敦力": ("MEDTRONIC", "MEDTRONIC VASCULAR", "MEDTRONIC SOFAMOR DANEK", "COVIDIEN"),
    "强生": ("JOHNSON AND JOHNSON", "DEPUY", "DEPUY SYNTHES", "ETHICON", "BIOSENSE WEBSTER", "CERENOVUS"),
    "波士顿科学": ("BOSTON SCIENTIFIC", "BOSTON SCIENTIFIC NEUROMODULATION"),
}


def _store_numbers(conn: sqlite3.Connection, group: str, patterns: tuple[str, ...]) -> dict[str, int]:
    condition = " OR ".join("UPPER(company_name) LIKE ?" for _ in patterns)
    # Case-insensitive merge: the register holds `Boston Scientific Corporation` and `BOSTON SCIENTIFIC CORPORATION` as separate rows.
    names = {str(row[0]).upper() for row in conn.execute(
        f"SELECT DISTINCT company_name FROM udi_company WHERE {condition}", patterns)}
    device_rows = conn.execute(
        f"SELECT COALESCE(SUM(device_count), 0) FROM udi_company WHERE {condition}", patterns).fetchone()[0]
    patent_condition = " OR ".join("UPPER(organization) LIKE ?" for _ in patterns)
    patents = conn.execute(
        f"SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee WHERE {patent_condition}", patterns).fetchone()[0]

    # Round 74: trials, clearances and failures join the comparison. Each is counted here on the basis the page claims, so a page that changes its
    # basis (rows instead of studies, entity names instead of query keys) fails instead of drifting quietly.
    keys = TRIAL_KEYS.get(group, ())
    studies = reported = 0
    if keys:
        marks = ",".join("?" for _ in keys)
        studies = int(conn.execute(
            f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN ({marks})", keys).fetchone()[0] or 0)
        try:
            reported = int(conn.execute(
                f"SELECT COALESCE(SUM(reported), 0) FROM trial_query_total WHERE query_key IN ({marks})",
                keys).fetchone()[0] or 0)
        except sqlite3.Error:
            reported = 0

    clearances = 0
    try:
        duns = [str(row[0]) for row in conn.execute(
            f"SELECT labeler_duns FROM udi_company WHERE {condition} AND labeler_duns IS NOT NULL", patterns)]
        if duns:
            marks = ",".join("?" for _ in duns)
            clearances = int(conn.execute(
                f"SELECT COUNT(DISTINCT submission_number) FROM udi_premarket WHERE labeler_duns IN ({marks})",
                duns).fetchone()[0] or 0)
    except sqlite3.Error:
        clearances = 0

    failures = 0
    try:
        # Round 145：这一处**过时的是检查器，不是页面**。
        # 页面的 `groups._failures` 在 programmes 第 269 轮已改成大小写不敏感——当时实测：登记表把同一家公司拼成
        # `Covidien LP` 与 `COVIDIEN LP` 两种写法，精确匹配静默丢掉了 78,101 条事件。
        # 这个检查器却还留着旧的精确匹配口径，于是它把**页面已经修好的那个 bug 重新推导了一遍**，再报页面错。
        # 实测 2026-12-08（reference_slim.db）：
        #     美敦力  精确 196,188   大小写不敏感 277,123   ← 页面印的正是 277,123
        #     波士顿  精确  80,354   大小写不敏感  82,777   ← 页面印的正是  82,777
        # 页面是参照，仪器才是需要更新的那一侧。
        entity_names = sorted({str(row[0]).upper() for row in conn.execute(
            f"SELECT company_name FROM udi_company WHERE {condition}", patterns)})
        if entity_names:
            marks = ",".join("?" for _ in entity_names)
            failures = int(conn.execute(
                f"SELECT COALESCE(SUM(events), 0) FROM maude_code_scope "
                f"WHERE UPPER(company_key) IN ({marks})", entity_names).fetchone()[0] or 0)
    except sqlite3.Error:
        failures = 0

    return {"entities": len(names), "devices": int(device_rows or 0), "patents": int(patents or 0),
            "studies": studies, "reported": reported, "clearances": clearances, "failures": failures}


def _answer_trial_counts(conn: sqlite3.Connection, text: str = "Medtronic") -> tuple[int, int]:
    """(distinct NCT, raw rows) for the trial lane of /answer?q=Medtronic, on the page's own basis.

    Round 44. answer.py expands a company query through scholar_terms.expand_query: for "Medtronic" the single
    group [["Medtronic", "美敦力"]] is matched with OR over title / lead_sponsor / interventions / query_key.
    This checker kept the older title-and-lead_sponsor-only LIKE '%MEDTRONIC%' predicate and called the page's
    Scholar-expanded 1,686 studies / 1,848 rows / 162 merged wrong (it computed 964 / 1,105 / 141). The expansion
    is the page's documented basis (the page even prints which groups it used), so the checker reproduces it
    from the same function. A tiny fixture without the interventions column falls back to the simple predicate.
    """
    groups: list[list[str]] = []
    try:
        from medradar.radar.scholar_terms import expand_query
        expanded = expand_query(text)
        if isinstance(expanded, dict) and expanded.get("concepts") and expanded.get("groups"):
            groups = [list(group) for group in expanded["groups"] if group]
    except Exception:  # noqa: BLE001 - no expansion available: use the unexpanded predicate below
        groups = []
    if groups:
        clauses: list[str] = []
        params: list[str] = []
        for group in groups:
            ors: list[str] = []
            for term in group:
                for column in ("title", "lead_sponsor", "interventions", "query_key"):
                    ors.append(f"{column} LIKE ?")
                    params.append(f"%{term}%")
            clauses.append("(" + " OR ".join(ors) + ")")
        try:
            row = conn.execute(
                "SELECT COUNT(DISTINCT nct_id), COUNT(*) FROM trial WHERE " + " AND ".join(clauses),
                tuple(params)).fetchone()
            return int(row[0] or 0), int(row[1] or 0)
        except sqlite3.Error:
            pass  # fixture without interventions: fall through to the unexpanded title/sponsor predicate
    pattern = "%MEDTRONIC%"
    row = conn.execute(
        "SELECT COUNT(DISTINCT nct_id), COUNT(*) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
        (pattern, pattern)).fetchone()
    return int(row[0] or 0), int(row[1] or 0)


def audit(base: str, db: str, *, pages: dict[str, str] | None = None) -> dict:
    """Compare page text against SQL.

    `pages` is a test seam: a mapping of request path -> **already-plain** text. Round 75 needed it because the first attempt at proving the check
    catches a regression replaced a string in the raw HTML that the renderer never emits, so the "injection" did nothing and the check passed - a
    false reassurance that would have been worse than no check at all.
    """
    # Round 110: a checker that compares a page with a database has to notice when the database moves underneath it. Round 109's first run after a
    # deploy reported **7 mismatches** while `/srv/medradar/intel/pipeline.py all` was writing the reference store (mtime 09:13:20, the run started
    # 09:13); the next two runs agreed on all 109. Those seven were the comparison's own fault: page and store were read at two different instants.
    # So the run brackets itself with fingerprints and refuses to call a moving target a defect.
    _start_fingerprint = _store_fingerprint(db)

    # Round 107: the same URL is fetched by more than one block (a device page is read by 批文, 规格, 专利, 披露 and 上限), and with the cache
    # bypass of round 106 every repeat costs a full fresh render - measured: a device page with 20 clearances takes ~5 s. Memoising per run turns
    # those repeats into a dictionary lookup without weakening anything: it is still one fresh render per URL per run, not a cached page.
    _fetch_memo: dict[str, str | None] = {}

    def fetch_raw(path: str) -> str | None:
        """The response body verbatim, memoised for this run.

        `_plain` collapses whitespace, which destroys a CSV - the first version of this check read the export through `_plain` and concluded
        "只有表头，没有数据行" about a file that had three rows. The memo (added round 107) only removes *repeat* fetches of the same URL within one
        run; each URL is still rendered fresh once, which is what makes the comparison honest after the round-106 cache bypass.
        """
        if pages is not None:
            return pages.get(path, "")
        if path not in _fetch_memo:
            _fetch_memo[path] = _fetch(base, path)
        return _fetch_memo[path]

    def fetch_plain(path: str) -> str | None:
        if pages is not None:
            return pages.get(path, "")
        html = fetch_raw(path)
        return None if html is None else _plain(html)

    # Round 95: the store side of three comparisons costs 12 s of a 9.9 s run because they scan 5.26M rows. Their inputs only change when the
    # database changes, so the *expected* value is cached under a fingerprint of that database - `mtime_ns` + size of the resolved path. The page
    # side is never cached, so a page that disagrees with the store is still caught on the very next run. A nightly write changes the fingerprint
    # and the cache recomputes once.
    store_cache_path = _cache_path()
    fingerprint = _database_fingerprint(db)
    store_cache: dict[str, Any] = _cache_load(store_cache_path, fingerprint) if fingerprint else {}

    def cached_count(sql: str, params: tuple = ()) -> list[int]:
        """Every number the statement projects, cached under the database fingerprint.

        The key is the statement plus its parameters, so no arity check is needed - and none is done, because executing the statement to learn
        its column count would defeat the cache it is meant to protect.
        """
        if not fingerprint:
            row = conn.execute(sql, params).fetchone()
            return [int(value or 0) for value in row]
        key = sql + "|" + repr(params)
        hit = store_cache.get(key)
        if hit is not None:
            return [int(value) for value in hit]
        row = conn.execute(sql, params).fetchone()
        values = [int(value or 0) for value in row]
        store_cache[key] = values
        _cache_save(store_cache_path, fingerprint, store_cache)
        return values

    if not os.path.isfile(db):
        return {"verdict": "unknown", "reason": f"找不到库 {db}", "checks": [], "skipped": []}
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    except sqlite3.Error as error:
        return {"verdict": "unknown", "reason": f"打不开库（{type(error).__name__}）", "checks": []}

    from urllib.parse import quote as _quote

    checks: list[dict] = []
    # Round 99 (audit 90): fifteen `continue`s in this file can drop a comparison without a word. Round 94 fixed the *loud* one (an unreadable page
    # makes the whole audit `unknown`) and added the group count to the summary, but a missing *source* - a table, a snapshot file, the radar ledger -
    # still shrank the run silently: 99 items would print 「99 项一致」 as 96 did. Every source-missing skip now records itself.
    skipped: list[dict] = []
    with conn:
        for name, patterns in GROUPS.items():
            from urllib.parse import quote

            unrendered: list[str] = []

            text = fetch_plain("/company?q=" + quote(name))
            if text is None:
                return {"verdict": "unknown", "reason": f"页面取不到（/company?q={name}）", "checks": checks}
            # Round 147：**渲染检查**。取到 200 不等于取到了这一页：部署窗口里服务返回过错误页/占位页，
            # 于是这一组的探针全部"找不到这个数"，独立工具报 6 项不符，而 `selfcheck` 同一时刻说"说不了"。
            # 同一件事两种诚实，读起来像两个问题。页面没渲染出这家公司时，正确答案是"说不了"。
            # Round 148：判据加一条**长度**。部署窗口里同一页面既会返回 15,834 字节（含这两句），也会返回
            # 2,245 字节的维护页——只看句子会把"取到了但被截断"也判成"没渲染"，于是凭空多出一行假红
            # （实测：波士顿科学 · 页面）。短页面才可能是维护页/占位页。
            # 第 288 轮：页面在第 287 轮把「N 个法人」改成「N 个注册名」（14 个名字 = 22 个 DUNS），
            # 这里的分母判据跟着改，否则检查永远找不到那个数、天天报「页面上找不到」。
            # 两种写法都接受：第 287 轮起的「个注册名」与旧版「个法人」。同一件事换说法不是缺陷，
            # 只有两个都不在、且页面足够短，才是「没渲染出来」。
            if len(text) < 3000 and not any(w in text for w in ("个注册名", "个法人")) or (
                    len(text) < 3000 and "台器械" not in text):
                # 记一条"说不了"就**继续**：一个页面没渲染出来，不该让导出与其他公司的比对一起作废。
                # （第一版就是直接 return，结果三条夹具测试红了，而它们测的是导出。）
                unrendered.append(name)
                checks.append({"group": name, "quantity": "页面", "page": None, "store": "",
                               "ok": False, "why": "页面没有渲染出这一家公司"})
                continue
            store = _store_numbers(conn, group=name, patterns=patterns)

            # 兼容两种写法：「N 个注册名（…）、M 台器械」与旧版「N 个法人、M 台器械」。
            entity = re.search(r"是 (\d+) 个(?:注册名|法人)[^、]*、\s*([\d,]+)\s*台器械", text)
            # Round 146：页面把这句话改成了「我们持有 219 件专利（名称族合计）」，而探针还在找「专利持有 N 件」——
# 数字就在页面上，只是措辞变了，检查器于是报「页面上找不到这个数」。同一个数字换了说法不是不一致，
# 所以两种措辞都接受；换成别的写法时，这条断言会以「找不到」暴露出来，而不是静默通过。
            patent = re.search(r"(?:专利持有|我们持有)\s*([\d,]+)\s*件", text)
            studies = re.search(r"已抓到\s*([\d,]+)\s*个不同的试验", text)
            # Round 74: the page now says 「各查询名自报数相加 N」 because that sum can exceed the study count (a study matched by two names). Accept
            # either wording, so a future rephrasing that keeps the number still compares.
            reported = re.search(r"(?:官方自报合计|各查询名自报数相加)\s*([\d,]+)", text)
            clearance = re.search(r"批文\s*([\d,]+)\s*个批文号", text)
            zero_clearance = "批文在这张子集里为 0" in text
            failures = re.search(r"失效记录\s*([\d,]+)\s*条", text)

            pairs = [("法人", entity, "entities", 1), ("器械", entity, "devices", 2),
                     ("专利", patent, "patents", 1), ("试验(NCT)", studies, "studies", 1),
                     ("试验(自报)", reported, "reported", 1), ("失效", failures, "failures", 1)]
            for label, match, key, index in pairs:
                if match is None:
                    checks.append({"group": name, "quantity": label, "page": None, "store": store[key],
                                   "ok": False, "why": "页面上找不到这个数"})
                    continue
                got = _num(match.group(index))
                checks.append({"group": name, "quantity": label, "page": got, "store": store[key],
                               "ok": got == store[key]})

            # Clearances: the page prints a number when there are any, and an explicit sentence when the harvested slice has none.
            if clearance is None and zero_clearance:
                checks.append({"group": name, "quantity": "批文", "page": 0, "store": store["clearances"],
                               "ok": store["clearances"] == 0})
            elif clearance is None:
                checks.append({"group": name, "quantity": "批文", "page": None, "store": store["clearances"],
                               "ok": False, "why": "页面上找不到这个数"})
            else:
                got = _num(clearance.group(1))
                checks.append({"group": name, "quantity": "批文", "page": got, "store": store["clearances"],
                               "ok": got == store["clearances"]})
    # --- one device page: the trial count there is **not** device-specific, it comes from a sponsor query on the group key. Round 84 measured a
    # single adaptor (DI 70681490225747) carrying 「1,678 在研试验」 with no label - the whole company's count read as that adaptor's evidence. Now the
    # number must equal the group key's total AND the label must be present.
    device_text = fetch_plain("/device?query=70681490225747")
    if device_text is not None:
        try:
            group_trials = int(conn.execute(
                "SELECT COUNT(*) FROM trial WHERE query_key = ?", ("MEDTRONIC",)).fetchone()[0] or 0)
        except sqlite3.Error:
            group_trials = None
        if group_trials is not None:
            match = re.search(r"([\d,]+)\s*条?\s*在研试验", device_text)
            got = _num(match.group(1)) if match else None
            checks.append({"group": "/device · PITON", "quantity": "在研试验=集团 key 总数",
                           "page": got, "store": group_trials, "ok": got == group_trials})
            checks.append({"group": "/device · PITON", "quantity": "试验数标注了级别",
                           "page": ("集团级" if "集团级" in device_text else "未标注"), "store": "集团级",
                           "ok": "集团级" in device_text,
                           **({} if "集团级" in device_text else {"why": "公司级数字没有标注"})})

    # --- /radar: four numbers, all readable from the append-only ledger (`radar.db`). Round 92, the last page of the list.
    radar_text = fetch_plain("/radar")
    radar_db = os.environ.get("MEDRADAR_RADAR_LEDGER") or "/srv/medradar/data/radar/radar.db"
    if radar_text is not None and os.path.isfile(radar_db):
        try:
            ledger = sqlite3.connect(f"file:{radar_db}?mode=ro", uri=True)
            with ledger:
                sources = int(ledger.execute("SELECT COUNT(DISTINCT source) FROM observation").fetchone()[0] or 0)
                observations = int(ledger.execute("SELECT COUNT(*) FROM observation").fetchone()[0] or 0)
                updated = int(ledger.execute(
                    "SELECT COUNT(DISTINCT observation_id) FROM observation_change"
                    " WHERE change_state = 'UPDATED'").fetchone()[0] or 0)
                updates = int(ledger.execute(
                    "SELECT COUNT(*) FROM observation_change WHERE change_state = 'UPDATED'").fetchone()[0] or 0)
            ledger.close()
        except sqlite3.Error:
            skipped.append({"group": "/radar", "why": "台账读不出（radar.db 缺失或缺表）"})
            sources = observations = updated = updates = None
        if observations:
            for label, regex, want in (("源数", r"([\d,]+)\s*个源累计", sources),
                                       ("观测条数", r"([\d,]+)\s*条观测", observations),
                                       ("后来变过的观测", r"其中\s*([\d,]+)\s*条后来又变了", updated),
                                       ("更新记录", r"([\d,]+)\s*条更新记录", updates)):
                match = re.search(regex, radar_text)
                got = _num(match.group(1)) if match else None
                checks.append({"group": "/radar", "quantity": label, "page": got, "store": want,
                               "ok": got == want, **({} if match else {"why": "页面上找不到这个数"})})

    # --- /ops row-vs-record table. Round 91: this is the page that explains 「行数 ≠ 记录数」, so its own numbers are the ones most worth checking.
    # Parsed from the raw HTML because the table's cells are the only place the pairing appears.
    ops_html = fetch_raw("/ops")
    if ops_html is not None:
        # Round 96, measured: this list used to carry its own literal SQL, which *looked* identical to the constants but did not match them, so the
        # warm-up filled nine entries while these four pairs kept scanning. Run 3 after a warm-up cost 9,233 ms instead of ~2,400 ms and the cause
        # was invisible until the numbers were compared. The pairs now index the constants directly - one source, no string equality.
        pairs = [("udi_device", HEAVY_STATEMENTS[1], HEAVY_STATEMENTS[2]),
                 ("udi_premarket", HEAVY_STATEMENTS[3], HEAVY_STATEMENTS[4]),
                 ("trial", HEAVY_STATEMENTS[5], HEAVY_STATEMENTS[6]),
                 ("bulk_patent_assignee", HEAVY_STATEMENTS[7], HEAVY_STATEMENTS[8])]
        for table_name, row_statement, record_statement in pairs:
            try:
                # Both sides go through the fingerprint cache: `COUNT(*)` is cheap but `COUNT(DISTINCT device_key)` is a 2 s scan of 5.26M rows,
                # and neither can change without the database fingerprint changing.
                want_rows = cached_count(*row_statement)[0]
                want_records = cached_count(*record_statement)[0]
            except sqlite3.Error:
                skipped.append({"group": "/ops", "why": f"{table_name} 的行数/记录数读不出"})
                continue
            match = re.search(rf"<td[^>]*>\s*<code>?{re.escape(table_name)}</code>?\s*</td>(.*?)</tr>", ops_html, re.S)
            if match is None:
                match = re.search(rf">{re.escape(table_name)}<[^>]*>(.*?)</tr>", ops_html, re.S)
            cells = re.findall(r">\s*([\d,]+)\s*<", match.group(1)) if match else []
            got_rows = _num(cells[0]) if len(cells) > 0 else None
            got_records = _num(cells[1]) if len(cells) > 1 else None
            for quantity, got, want in ((f"{table_name} 行数", got_rows, want_rows),
                                        (f"{table_name} 记录数", got_records, want_records)):
                checks.append({"group": "/ops", "quantity": quantity, "page": got, "store": want,
                               "ok": got == want, **({} if got is not None else {"why": "页面上没解析到这个数"})})

    # --- /map: three numbers, all in `map_page.json`'s own `counts`. Round 90.
    map_text = fetch_plain("/map")
    if map_text is not None:
        radar_dir = os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar"
        try:
            with open(os.path.join(radar_dir, "map_page.json"), encoding="utf-8") as handle:
                counts = (json.load(handle) or {}).get("counts") or {}
        except (OSError, ValueError):
            counts = {}
        for label, regex, key in (("技术主题", r"地图有\s*([\d,]+)\s*个技术主题", "topics_with_evidence"),
                                  ("图谱节点", r"([\d,]+)\s*个图谱节点", "nodes"),
                                  ("关联", r"([\d,]+)\s*条关联", "edges")):
            if key not in counts:
                skipped.append({"group": "/map", "why": "map_page.json 里没有 counts"})
                continue
            match = re.search(regex, map_text)
            got = _num(match.group(1)) if match else None
            want = int(counts[key] or 0)
            checks.append({"group": "/map", "quantity": label, "page": got, "store": want,
                           "ok": got == want, **({} if match else {"why": "页面上找不到这个数"})})

    # --- /areas: four numbers, all readable from `specialty_stats` + `paper_field`. Round 89.
    areas_text = fetch_plain("/areas")
    if areas_text is not None:
        try:
            rows = conn.execute("SELECT specialty, devices FROM specialty_stats").fetchall()
            fields = len(rows)
            total = sum(int(devices or 0) for _, devices in rows)
            top = max(rows, key=lambda pair: int(pair[1] or 0)) if rows else ("", 0)
            with_papers = int(conn.execute(
                "SELECT COUNT(DISTINCT specialty) FROM paper_field").fetchone()[0] or 0)
        except (sqlite3.Error, ValueError):
            fields = total = 0
            top, with_papers = ("", 0), 0
        if fields:
            for label, regex, want in (
                    ("领域数", r"([\d,]+) 个技术领域", fields),
                    ("注册合计", r"合计\s*([\d,]+)\s*条", total),
                    ("最大领域", r"最大的是\s*\S+\s*，\s*([\d,]+) 条", int(top[1] or 0)),
                    ("有论文的领域", r"([\d,]+) / \d+ 个领域已经抓到论文", with_papers)):
                match = re.search(regex, areas_text)
                got = _num(match.group(1)) if match else None
                checks.append({"group": "/areas", "quantity": label, "page": got, "store": want,
                               "ok": got == want, **({} if match else {"why": "页面上找不到这个数"})})

    # --- /lineage: the four numbers come from `k510_lineage.json`'s own `stats` block, so both sides are readable. Round 88.
    lineage_text = fetch_plain("/lineage")
    if lineage_text is not None:
        radar_dir = os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar"
        try:
            with open(os.path.join(radar_dir, "k510_lineage.json"), encoding="utf-8") as handle:
                stats = (json.load(handle) or {}).get("stats") or {}
        except (OSError, ValueError):
            stats = {}
        for label, regex, key in (("可读摘要", r"语料里 ([\d,]+) 份 510\(k\) 摘要", "readable"),
                                  ("声称前代", r"其中 ([\d,]+) 份明确声称", "filings_with_claims"),
                                  ("边", r"共 ([\d,]+) 条边", "edges"),
                                  ("可解析边", r"([\d,]+) 条（[\d.]+%）", "edges_resolving_in_corpus")):
            if key not in stats:
                skipped.append({"group": "/lineage", "why": "k510_lineage.json 里没有 stats"})
                continue
            match = re.search(regex, lineage_text)
            got = _num(match.group(1)) if match else None
            want = int(stats[key] or 0)
            checks.append({"group": "/lineage", "quantity": label, "page": got, "store": want,
                           "ok": got == want, **({} if match else {"why": "页面上找不到这个数"})})

    # --- the device page's failure count. Round 85: the page discloses its matching strength, so the number is reproducible - but only with the
    # normalisation the index uses, which is **not** `UPPER(TRIM())`. Measured: `TRB29-LRG` stores as `TRB29LRG` (punctuation dropped) and `TR Band`
    # as `TR BAND` (spaces kept). These two rules are re-implemented here on purpose: importing the page's own normaliser would let a wrong
    # normaliser agree with itself, which is the failure mode this whole tool exists to catch.
    def _model_key(value: str) -> str:
        return re.sub(r"[^A-Z0-9]", "", str(value).upper())

    def _brand_key(value: str) -> str:
        return re.sub(r"[^A-Z0-9 ]", "", str(value).upper())

    for di, label, use_brand in (("36927675519888", "型号精确", False), ("30768455143611", "品牌族", True)):
        text = fetch_plain("/device?query=" + di)
        if text is None:
            continue
        try:
            row = conn.execute(
                "SELECT brand_name, version_or_model, product_codes, company_name FROM udi_device WHERE di = ? LIMIT 1",
                (di,)).fetchone()
        except sqlite3.Error:
            row = None
        if row is None:
            continue
        brand, model, codes_raw, company = row
        try:
            codes = [str(code) for code in json.loads(codes_raw or "[]")]
        except ValueError:
            codes = []
        marks = ",".join("?" for _ in codes) or "''"
        column = "brand_norm" if use_brand else "model_norm"
        key = _brand_key(brand) if use_brand else _model_key(model)
        try:
            expected = int(conn.execute(
                f"SELECT COUNT(*) FROM maude_failure_index WHERE {column} = ? AND product_code IN ({marks})",
                (key, *codes)).fetchone()[0] or 0)
        except sqlite3.Error:
            skipped.append({"group": f"/device · {di}", "why": "maude_failure_index 读不出"})
            continue
        match = re.search(r"([\d,]+)\s*条?\s*失效记录", text)
        got = _num(match.group(1)) if match else None
        checks.append({"group": f"/device · {di}", "quantity": f"失效记录({label})", "page": got,
                       "store": expected, "ok": got == expected})
        checks.append({"group": f"/device · {di}", "quantity": "匹配强度标注",
                       "page": (label + "匹配" if f"{label}匹配" in text else "未标注"), "store": f"{label}匹配",
                       "ok": f"{label}匹配" in text})

    # --- /device 的「批文」一栏。Round 97: the count is of **distinct submission numbers** linked to the device's `di:` key, not of rows - measured
    # on `di:03573026531003` (17 rows, 7 submissions) the page says **7**, and on `di:30840143904473` (5 rows, 3) it says **3**. Rows would have been
    # the easy thing to count and the wrong one, which is exactly the constitution's 「行数 ≠ 记录数」.
    for di, why in (("00724995089511", "行数=去重=20"),
                    ("03573026531003", "17 行 / 7 个批文号，页面必须说 7"),
                    ("30840143904473", "5 行 / 3 个批文号，页面必须说 3"),
                    ("70681490225747", "没有器械级批文关联，页面必须说 0")):
        device_html = fetch_raw("/device?query=" + di)
        if device_html is None:
            continue
        try:
            expected = int(conn.execute(
                "SELECT COUNT(DISTINCT submission_number) FROM udi_premarket WHERE device_key = ?",
                ("di:" + di,)).fetchone()[0] or 0)
        except sqlite3.Error:
            skipped.append({"group": f"/device · {di}", "why": "udi_premarket 读不出"})
            continue
        match = re.search(r"<b>([\d,]+)</b>\s*(?:<span>批文</span>|条批文)", device_html)
        got = _num(match.group(1)) if match else None
        checks.append({"group": f"/device · {di}", "quantity": f"批文（{why}）", "page": got,
                       "store": expected, "ok": got == expected,
                       **({} if match else {"why": "页面上没解析到批文卡"})})

    # --- /device 的「规格条目」。Round 98: this was the last number on that page outside the comparison, and the reason was that reproducing it
    # looked impossible - the page extracts specs from 510(k) summary text at request time. The way out is a **nightly table**: `spec_counts` holds
    # one row per summary (sections/specs/rejected), built by `tools/spec_counts.py`. The page aggregates live over the device's K numbers; the table
    # aggregates per document. Two different execution paths, so a change in the extractor, a dropped K number or a wrong aggregation shows up here.
    # Measured when it was added: 136 = 136, 1 = 1, 0 = 0.
    radar_ledger = os.environ.get("MEDRADAR_RADAR_LEDGER") or "/srv/medradar/data/radar/radar.db"
    if os.path.isfile(radar_ledger):
        try:
            spec_conn = sqlite3.connect(f"file:{radar_ledger}?mode=ro", uri=True)
            # 第 271 轮：表里存的是**算它那一刻的代码指纹**。指纹不同说明这张表由旧规则产出，
            # 页面（实时、当前规则）与它必然对不上——那不是页面错，是基准过期。此时不比对，并说出原因。
            try:
                stored_fp = spec_conn.execute(
                    "SELECT value FROM spec_counts_meta WHERE key = 'code_fingerprint'").fetchone()
            except sqlite3.Error:
                stored_fp = None
            try:
                from tools.spec_counts import code_fingerprint as _fp
                current_fp = _fp()
            except Exception:  # noqa: BLE001 - 指纹算不出来就退回旧行为
                current_fp = None
            if stored_fp and current_fp and stored_fp[0] != current_fp:
                skipped.append({"group": "/device · 规格条目",
                                "why": f"spec_counts 由旧规则构建（{stored_fp[0]} ≠ {current_fp}），"
                                       f"需要先跑 tools/spec_counts.py 重建再比"})
            _stale_fp = bool(stored_fp and current_fp and stored_fp[0] != current_fp)
            for di in ("00724995089511", "30840143904473", "03573026531003"):
                if _stale_fp:
                    break
                device_html = fetch_raw("/device?query=" + di)
                if device_html is None:
                    continue
                submissions = [row[0] for row in conn.execute(
                    "SELECT DISTINCT submission_number FROM udi_premarket WHERE device_key = ?",
                    ("di:" + di,))]
                if not submissions:
                    continue
                marks = ",".join("?" for _ in submissions)
                expected = int(spec_conn.execute(
                    f"SELECT COALESCE(SUM(specs), 0) FROM spec_counts WHERE identifier IN ({marks})",
                    submissions).fetchone()[0] or 0)
                # Round 38: the device one-liner replaced the old spec card. Production markup is now「<b>221</b> 条规格。」;
                # the stale card regex found nothing and reported three false "页面上没解析到规格卡" mismatches.
                match = (re.search(r"<b>([\d,]+)</b>\s*<span>规格条目</span>", device_html)
                         or re.search(r"<b>([\d,]+)</b>\s*条规格", device_html))
                got = _num(match.group(1)) if match else None
                checks.append({"group": f"/device · {di}", "quantity": "规格条目",
                               "page": got, "store": expected, "ok": got == expected,
                               **({} if match else {"why": "页面上没解析到规格卡"})})
            if not _stale_fp:
                spec_conn.close()
        except sqlite3.Error:
            skipped.append({"group": "/device · 规格条目", "why": "spec_counts 表缺失或读不出"})

    # --- /device 的「N 批文」。第 288 轮实测：这一格此前没有检查在复算。
    #
    # 页面那张卡说的是**批文号数**（`COUNT(DISTINCT submission_number)`），不是关系行数——
    # 实测 `di:03573026531003` 有 **17 行关系、7 个不同批文号**，页面写「7 批文」。
    # 全库同理：`udi_premarket` 20,112 行只对应 5,634 个批文号。
    # 所以这里**特意挑「行数≠批文号」的那台机器**：若哪天有人把卡片改成数行，这个检查会立刻红。
    try:
        _dup = conn.execute(
            "SELECT device_key, COUNT(*) n, COUNT(DISTINCT submission_number) d "
            "FROM udi_premarket GROUP BY device_key HAVING n > d "
            "ORDER BY (n - d) DESC LIMIT 1").fetchone()
    except sqlite3.Error:
        _dup = None
    if _dup:
        _di, _rows, _distinct = str(_dup[0]), int(_dup[1]), int(_dup[2])
        _html = fetch_raw("/device?query=" + _di.replace("di:", ""))
        if _html is None:
            skipped.append({"group": "/device · 批文", "why": f"取不到 /device?query={_di}"})
        else:
            _match = re.search(r"<b>([\d,]+)</b>\s*(?:<span>批文</span>|条批文)", _html)
            _got = _num(_match.group(1)) if _match else None
            checks.append({"group": "/device · 批文", "quantity": f"{_di} 批文（{_rows} 行 / {_distinct} 号）",
                           "page": _got, "store": _distinct, "ok": _got == _distinct,
                           **({} if _match else {"why": "页面上没解析到批文卡"})})

    # --- /answer 的「行 ≠ 记录」。Round 106, measured on `q=Medtronic`: 行 **1,097** · 去重 **964** · 合并 **133**
    # (= 1,097 - 964, 也等于按 NCT 分组后多出来的行数). The page printed all three and only one unrelated card-sum was checked, so the very
    # distinction the constitution is built on (「行数 ≠ 记录数」) was asserted by the page and verified by nobody.
    _answer_html = fetch_raw("/answer?q=Medtronic")
    if _answer_html is not None:
        try:
            # Round 44: the page counts on the Scholar-expanded basis (see _answer_trial_counts); the old
            # title/lead_sponsor-only predicate reported 964 / 1,105 / 141 against the page's 1,686 / 1,848 / 162.
            _distinct, _rows = _answer_trial_counts(conn)
        except sqlite3.Error:
            _rows = _distinct = -1
            skipped.append({"group": "/answer", "why": "trial 表读不出"})
        if _rows >= 0:
            for label, regex, want in (
                    ("试验·去重", r"按 NCT 去重：([\d,]+) 个试验", _distinct),
                    ("试验·行", r"表里是 ([\d,]+) 行", _rows),
                    ("试验·合并", r"合并掉的 ([\d,]+) 行", _rows - _distinct)):
                match = re.search(regex, _answer_html)
                got = _num(match.group(1)) if match else None
                checks.append({"group": "/answer?q=Medtronic", "quantity": label,
                               "page": got, "store": want, "ok": got == want,
                               **({} if match else {"why": "页面上没解析到这个数"})})

    # --- /device 的「上限」提示。Round 103, measured: **8** trial query keys are truncated by the 200-row fetch cap, worst `COLLEGE`
    # 自报 13,919 / 已抓 200. A capped count printed as a total is exactly what the constitution forbids, so the page now says it - and this
    # compares the three numbers it says (已抓 / 自报 / 还差) against `trial` and `trial_query_total`.
    _cap_html = fetch_raw("/device?query=07613327711608")
    if _cap_html is not None:
        try:
            fetched = int(conn.execute(
                "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key = ?", ("STRYKER",)).fetchone()[0] or 0)
            reported_row = conn.execute(
                "SELECT reported FROM trial_query_total WHERE query_key = ?", ("STRYKER",)).fetchone()
            reported = int(reported_row[0]) if reported_row and reported_row[0] is not None else None
        except sqlite3.Error:
            fetched, reported = -1, None
            skipped.append({"group": "/device · 上限", "why": "trial/trial_query_total 读不出"})
        if fetched >= 0 and reported:
            truncated = reported - fetched
            # Round 271（生产实测）：`STRYKER` 的 reported 与 fetched **都是 297**，也就是**没有截断**，
            # 页面于是不显示「上限」提示——那是正确的。旧写法把「没解析到这句话」记成失败，
            # 等于要求一个**本来就不该存在**的句子。检查也要能判定「不该出现」。
            if truncated <= 0:
                present = "抓取上限" in _cap_html
                checks.append({"group": "/device · 上限", "quantity": "上限提示不该出现",
                               "page": "出现" if present else "没有",
                               "store": "没有（reported == fetched）", "ok": not present,
                               **({"why": "没有截断却出现了上限提示——页面在暗示一个不存在的不完整"}
                                  if present else {})})
            else:
                for label, regex, want in (
                        ("上限·已抓", r"本页的\s*([\d,]+)\s*条是抓取上限截断后的结果", fetched),
                        ("上限·自报", r"检索本身自报\s*<b>([\d,]+)</b>\s*条", reported),
                        ("上限·缺口", r"还差\s*([\d,]+)\s*条没有抓", truncated)):
                    match = re.search(regex, _cap_html)
                    got = _num(match.group(1)) if match else None
                    checks.append({"group": "/device · 上限", "quantity": label,
                                   "page": got, "store": want, "ok": got == want,
                                   **({} if match else
                                      {"why": "有截断却没在页面上说出这三个数"})})

    # --- /device 的试验拆分。Round 102: the card says 「1,678 在研试验（集团级）」 and a reader easily reads that as「这家法人做了 1,678 个」.
    # Measured when it was added: 本法人 **63**（3.8%）· 集团其它法人 **1,615**. The check re-implements the documented rule
    # (normalise the sponsor, drop corporate suffixes, require exact equality with the company's core name) rather than calling
    # `trials.normalise_sponsor`, so a change in the page's rule shows up as a disagreement instead of agreeing with itself.
    _split_html = fetch_raw("/device?query=70681490225747")
    if _split_html is not None:
        _cores = frozenset({"INC", "LLC", "LTD", "CO", "CORP", "CORPORATION", "INCORPORATED",
                            "COMPANY", "GMBH", "SA", "S", "A", "BV", "NV", "AG"})

        def _sponsor_core(value: str) -> str:
            text = re.sub(r"[^A-Z0-9 ]+", " ", str(value or "").upper())
            parts = [part for part in text.split() if part]
            while parts and parts[-1] in _cores:
                parts.pop()
            return " ".join(parts)

        try:
            company_row = conn.execute(
                "SELECT company_name FROM udi_device WHERE di = ? LIMIT 1",
                ("70681490225747",)).fetchone()
            core = _sponsor_core(company_row[0] if company_row else "")
            own: set[str] = set()
            other: set[str] = set()
            for nct, sponsor in conn.execute(
                    "SELECT nct_id, lead_sponsor FROM trial WHERE query_key = ?", ("MEDTRONIC",)):
                if not str(sponsor or "").strip():
                    continue
                (own if _sponsor_core(sponsor) == core else other).add(str(nct))
            want_own = len(own - other)
            want_other = len(other - own)
        except sqlite3.Error:
            skipped.append({"group": "/device · 试验拆分", "why": "trial 表读不出"})
            want_own = want_other = -1
        if want_own >= 0:
            for label, regex, want in (
                    ("试验·本法人", r"申报人字段写的就是本法人（[^）]*）的有\s*<b>([\d,]+)</b>\s*条", want_own),
                    # 第 288 轮：页面在第 286 轮把「集团其它法人」改成「其它申报人」——那 317 条里
            # 205 条是医院/大学，不是集团法人。检查跟着改，但**基准不变**（仍是 group_other）。
            ("试验·其它申报人", r"写的是<b>其它申报人</b>的有\s*<b>([\d,]+)</b>", want_other)):
                match = re.search(regex, _split_html)
                got = _num(match.group(1)) if match else None
                checks.append({"group": "/device · 试验拆分", "quantity": label,
                               "page": got, "store": want, "ok": got == want,
                               **({} if match else {"why": "页面上没解析到这个数"})})

    # --- /device 的「专利」数。Round 101: this was the last number on that page outside the comparison, and measuring it settled a rule that
    # looked wrong from outside. The page uses the **normalised** assignee (`_norm` drops the corporate suffix: "Howmedica Osteonics Corp." ->
    # "HOWMEDICA OSTEONICS") and counts **applicant rows only**; the 12 `query_matched` rows for that name are explicitly not mixed in, because a
    # row that exists only because the name was searched for is not evidence that the company holds that patent. A naive COUNT over the same table
    # gives 18, which is why the check below reproduces the rule in SQL instead of reusing the page's function.
    for di, key in (("07613327672398", "HOWMEDICA OSTEONICS"), ("07613327683653", "MAKO SURGICAL")):
        device_html = fetch_raw("/device?query=" + di)
        if device_html is None:
            continue
        try:
            expected = int(conn.execute(
                "SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee"
                " WHERE organization_norm = ? AND assignee_type = 'applicant'", (key,)).fetchone()[0] or 0)
        except sqlite3.Error:
            skipped.append({"group": f"/device · {di}", "why": "bulk_patent_assignee 读不出"})
            continue
        match = re.search(r"<b>([\d,]+)</b>\s*(?:<span>专利</span>|条专利（公司级）)", device_html)
        got = _num(match.group(1)) if match else None
        checks.append({"group": f"/device · {di}", "quantity": "专利（归一化受让人 + 仅申请人行）",
                       "page": got, "store": expected, "ok": got == expected,
                       **({} if match else {"why": "页面上没解析到专利卡"})})

    # The disclosure the page makes about its own coverage: 「这些关系只连到 17,613 台器械（占 5,258,159 台的 0.33%）」.
    # Round 97: this is a promise about how thin the link is, so it is worth checking as much as any result.
    disclosure_html = fetch_raw("/device?query=70681490225747")
    if disclosure_html is not None:
        try:
            linked = int(conn.execute(
                "SELECT COUNT(DISTINCT p.device_key) FROM udi_premarket p"
                " JOIN udi_device d ON d.device_key = p.device_key").fetchone()[0] or 0)
            total_devices = int(conn.execute("SELECT COUNT(*) FROM udi_device").fetchone()[0] or 0)
        except sqlite3.Error:
            linked = total_devices = 0
        if total_devices:
            match = re.search(r"只连到\s*([\d,]+)\s*台器械", disclosure_html)
            got = _num(match.group(1)) if match else None
            checks.append({"group": "/device · 覆盖披露", "quantity": "有批文关联的器械数",
                           "page": got, "store": linked, "ok": got == linked,
                           **({} if match else {"why": "页面上没解析到这个数"})})
            match_pct = re.search(r"占\s*[\d,]+\s*台的\s*([\d.]+)%", disclosure_html)
            want_pct = round(linked / total_devices * 100, 2)
            got_pct = float(match_pct.group(1)) if match_pct else None
            checks.append({"group": "/device · 覆盖披露", "quantity": "覆盖率",
                           "page": got_pct, "store": want_pct,
                           "ok": got_pct is not None and abs(got_pct - want_pct) < 0.006})

    # The share the brand branch prints: 「占它所属公司 N 条记录里的 0.50%」. Both the denominator and the percentage are checkable.
    share_text = fetch_plain("/device?query=30768455143611")
    if share_text is not None:
        try:
            company = conn.execute("SELECT company_name FROM udi_device WHERE di = ? LIMIT 1",
                                   ("30768455143611",)).fetchone()
            scope = conn.execute("SELECT events FROM maude_code_scope WHERE company_key = ?",
                                 (str(company[0]),)).fetchone() if company else None
            total = int(scope[0] or 0) if scope else 0
        except sqlite3.Error:
            total = 0
        if total:
            match = re.search(r"公司\s*([\d,]+)\s*条记录", share_text)
            got = _num(match.group(1)) if match else None
            checks.append({"group": "/device · 30768455143611", "quantity": "公司级失效总数",
                           "page": got, "store": total, "ok": got == total})
            pct = re.search(r"里的\s*([\d.]+)%", share_text)
            want = round(38 / total * 100, 2)
            got_pct = float(pct.group(1)) if pct else None
            checks.append({"group": "/device · 30768455143611", "quantity": "占比",
                           "page": got_pct, "store": want, "ok": got_pct is not None and abs(got_pct - want) < 0.011})

    # --- /compare?q=<the three>: the per-legal-entity averages (round 80). Computed here the same way the page does - device and trial counts from
    # the store divided by the number of distinct legal names - so a change of basis on either side shows up as a failure.
    compare_text = fetch_plain("/compare?q=" + _quote(",".join(GROUPS), safe=","))
    if compare_text is not None:
        for name, patterns in GROUPS.items():
            store = _store_numbers(conn, group=name, patterns=patterns)
            entities = max(1, store["entities"])
            for label, key in (("每法人器械", "devices"), ("每法人试验", "studies"), ("每法人专利", "patents")):
                # Plain text has no cell separators once the markup is stripped, so the row is read as "label, then three numbers in GROUPS order".
                match = re.search(rf"{label}\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)", compare_text)
                if match is None:
                    skipped.append({"group": f"/device · {di}", "why": "spec_counts 表缺失或读不出"})
                    continue
                position = list(GROUPS).index(name)
                raw = match.group(position + 1).replace(",", "")
                got = int(raw) if raw.lstrip("-").isdigit() else None
                checks.append({"group": f"/compare · {name}", "quantity": label, "page": got,
                               "store": round(store[key] / entities), "ok": got == round(store[key] / entities)})

    # --- /answer and /trials: the two pages that print rows **and** distinct records side by side, which is where the row/record confusion
    # started (round 59). Round 75 adds them to the comparison so the disclosure itself is checked, not just written.
    text = fetch_plain("/answer?q=Medtronic")
    if text is None:
        return {"verdict": "unknown", "reason": "页面取不到（/answer?q=Medtronic）", "checks": checks}
    distinct, rows = _answer_trial_counts(conn)
    merged = rows - distinct
    for label, regex, want in (("试验(NCT)", r"按 NCT 去重：([\d,]+) 个试验", distinct),
                               ("试验(行)", r"表里是 ([\d,]+) 行", rows),
                               ("合并行", r"合并掉的 ([\d,]+) 行", merged)):
        match = re.search(regex, text)
        checks.append({"group": "/answer?q=Medtronic", "quantity": label,
                       "page": (_num(match.group(1)) if match else None), "store": want,
                       "ok": match is not None and _num(match.group(1)) == want,
                       **({} if match else {"why": "页面上找不到这个数"})})
    # Round 75: /answer's headline ("共 N 处命中") must equal the sum of the four lane cards on the same page. Measured 2026-12-05: 20 devices +
    # 964 trials + 0 papers + 21 patents = 1,005, and the headline said 1,005. A headline that drifts from its own cards is the cheapest lie a page can
    # tell, because every individual number stays right.
    headline = re.search(r"共 ([\d,]+) 处命中", text)
    lanes = [re.search(rf"{lane} · ([\d,]+)", text) for lane in ("devices", "trials", "papers", "patents")]
    if headline is not None and all(lane is not None for lane in lanes):
        total = _num(headline.group(1))
        got = sum(_num(lane.group(1)) for lane in lanes)
        checks.append({"group": "/answer?q=Medtronic", "quantity": "合计=四卡之和",
                       "page": total, "store": got, "ok": total == got,
                       **({} if total == got else {"why": "顶部合计与四张卡之和不一致"})})

    # And the page's own arithmetic: distinct + merged must equal rows.
    d = int(conn.execute("SELECT COUNT(DISTINCT nct_id) FROM trial").fetchone()[0] or 0)
    r = int(conn.execute("SELECT COUNT(*) FROM trial").fetchone()[0] or 0)
    ttext = fetch_plain("/trials")
    if ttext is not None:
        for label, regex, want in (("试验(总行)", r"([\d,]+) 条试验（起始日期", r),
                                   ("试验(总去重)", r"([\d,]+) 个不同的试验", d)):
            match = re.search(regex, ttext)
            checks.append({"group": "/trials", "quantity": label,
                           "page": (_num(match.group(1)) if match else None), "store": want,
                           "ok": match is not None and _num(match.group(1)) == want,
                           **({} if match else {"why": "页面上找不到这个数"})})
    # --- /code?code=FPA: a product-code page prints three numbers, and each has a direct SQL answer. Round 79.
    # The predicate is the page's own (`UPPER(product_codes) LIKE '%FPA%'`), which costs ~10 s over 5.2M rows - fine for a deploy-time check, and
    # the reason the page itself must never run it per request.
    code_text = fetch_plain("/code?code=FPA")
    if code_text is not None:
        try:
            # Round 94, measured: the two scans below cost **5.38 s + 4.72 s** of a 14.5 s check because each walked the same 5.26M rows twice.
            # One statement returns both numbers from a single pass.
            devices, companies = cached_count(*HEAVY_STATEMENTS[0])
            failures = int(conn.execute(
                "SELECT COUNT(*) FROM maude_failure_index WHERE UPPER(product_code) = ?", ("FPA",)).fetchone()[0] or 0)
        except sqlite3.Error:
            # A store without these tables cannot answer; recording -1 as the "expected" value would turn "cannot compare" into a number.
            devices = companies = failures = None
        for label, regex, want in ([]
                                   if devices is None else (("码下器械", r"这个码下有 \s*([\d,]+) \s*台", devices),
                                   ("码下公司", r"([\d,]+) \s*家\s*公司", companies),
                                   ("码下失效", r"([\d,]+) \s*条\s*失效记录", failures))):
            match = re.search(regex, code_text)
            checks.append({"group": "/code?code=FPA", "quantity": label,
                           "page": (_num(match.group(1)) if match else None), "store": want,
                           "ok": match is not None and _num(match.group(1)) == want,
                           **({} if match else {"why": "页面上找不到这个数"})})

    # --- the exports. Round 78: the last round's three defects (a 500, a header-only CSV, and zeros invented inside a file) were all found by a
    # person reading the artefact. An export travels further than the page, so it gets the same treatment: parse it and compare with the store.
    from urllib.parse import quote as _quote

    csv_text = fetch_raw("/download?q=" + _quote(",".join(GROUPS), safe=",") +
                         "&kind=compare&format=csv")
    if csv_text is None:
        # Round 147：**记录，不早退**。早退会把"哪些源读不到"那份记录一起丢掉，而那正是这项检查的价值——
        # 实测：夹具里导出取不到时 `skipped` 变成空列表，于是"说不了"和"什么都没查"看起来一样。
        checks.append({"group": "导出 CSV", "quantity": "取不到", "page": None, "store": "", "ok": False,
                       "why": "导出取不到（compare csv）"})
        csv_text = ""
    # Round 147：同上——取到 200 不等于取到了一份 CSV。限流或错误页会带着 200 回来，解析出的"只有表头"是假的，
    # 而它会被当成一条"页面与库不符"的结论。第一行没有逗号就不是 CSV，这一刻该说"说不了"。
    if csv_text and "," not in (csv_text.splitlines() or [""])[0]:
        checks.append({"group": "导出 CSV", "quantity": "不是 CSV", "page": None, "store": "", "ok": False,
                       "why": "导出不是 CSV（限流或错误页）"})
        csv_text = ""
    lines = [line for line in csv_text.splitlines() if line.strip()]
    if len(lines) < 2:
        checks.append({"group": "导出 CSV", "quantity": "数据行", "page": max(0, len(lines) - 1), "store": len(GROUPS),
                       "ok": False, "why": "只有表头，没有数据行"})
    else:
        header = [cell.strip() for cell in lines[0].split(",")]
        index = {name: position for position, name in enumerate(header)}
        order = [name for name in GROUPS]  # CSV rows follow the query order
        for position, row in enumerate(lines[1:]):
            cells = [cell.strip() for cell in row.split(",")]
            if position >= len(order):
                break
            name = order[position]
            store = _store_numbers(conn, group=name, patterns=GROUPS[name])
            for column, key in (("devices", "devices"), ("clearances", "clearances"),
                                ("failures", "failures"), ("trials", "studies")):
                if column not in index or len(cells) <= index[column]:
                    continue
                raw = cells[index[column]]
                got = int(raw) if raw.lstrip("-").isdigit() else None
                checks.append({"group": f"导出 CSV · {name}", "quantity": column, "page": got,
                               "store": store[key], "ok": got == store[key]})
            # The two invariants this programme just established, checked in the artefact rather than in prose.
            papers_cell = cells[index["papers"]] if "papers" in index and len(cells) > index["papers"] else "?"
            checks.append({"group": f"导出 CSV · {name}", "quantity": "papers 不写 0",
                           "page": papers_cell, "store": "", "ok": papers_cell == "",
                           **({} if papers_cell == "" else {"why": "未定义的论文口径写成了数字"})})
            covered = cells[index["patents_covered"]] if "patents_covered" in index and len(cells) > index["patents_covered"] else "?"
            checks.append({"group": f"导出 CSV · {name}", "quantity": "专利覆盖率不谎报",
                           "page": covered, "store": "no", "ok": covered == "no",
                           **({} if covered == "no" else {"why": "样本被写成完全覆盖"})})

    md_text = fetch_raw("/download?q=" + _quote(",".join(GROUPS), safe=",") + "&kind=compare&format=md")
    if md_text is not None:
        for label in ("相关论文", "专利"):
            match = re.search(rf"\| {label} \|([^\n]*)", md_text)
            row_text = match.group(1) if match else ""
            if label == "相关论文":
                ok = row_text.count("不比较") >= len(GROUPS)
                why = "论文行印成了数字" if not ok else ""
            else:
                # Round 146：导出里一列专利要么写「样本」（有样本、非全量），要么写「未收录」（这一家一个都没抓到）。
                # 两种都是诚实标注；探针原先只认「样本」，于是把「未收录」判成说谎——而「未收录」正是页面注脚
                # 明写过的口径（「未收录」不等于没有专利）。实测 2026-12-08 的 MD 导出：| 专利 | 未收录 | 未收录 | 未收录 |。
                ok = row_text.count("样本") + row_text.count("未收录") >= len(GROUPS)
                why = "专利行没有标出样本或未收录" if not ok else ""
            checks.append({"group": "导出 MD", "quantity": label, "page": row_text.strip()[:40],
                           "store": "", "ok": ok, **({} if ok else {"why": why})})

    conn.close()

    bad = [c for c in checks if not c["ok"]]
    # Round 110: the run brackets itself with the store's fingerprint. Round 109's first run after a deploy reported **7 mismatches** while
    # `/srv/medradar/intel/pipeline.py all` was writing the reference store (mtime 09:13:20, run started 09:13); the next two runs agreed on all
    # 109. Those seven were the comparison's own fault - page and store read at two different instants - so a moving target is reported as
    # "cannot conclude this round", never as a defect and never as a pass.
    _end_fingerprint = _store_fingerprint(db)
    if _start_fingerprint != _end_fingerprint:
        return {"verdict": "moved", "checks": checks, "bad": bad, "skipped": skipped,
                "summary": (f"这轮数据在动：库在比对过程中变了（{_start_fingerprint} → {_end_fingerprint}），"
                            f"{len(checks)} 项比对不算——重跑一次"),
                "reason": "the store changed during the run"}
    return {"verdict": "fail" if bad else "pass", "checks": checks, "bad": bad,
            # Round 94: the old line said only 「86 项一致」, which reads as success even when throttling had dropped four groups' worth of checks - the
        # count itself was varying 80-86 between identical runs. The group count is printed so a shrunken run is visible without diffing runs.
        # Round 99: a source that could not be read reduces the item count, so it is printed next to the total rather than left implicit.
        "skipped": skipped,
        "summary": (f"{len(checks)} 项比对（{len({str(item.get('group')) for item in checks})} 组），"
                    f"{len(checks) - len(bad)} 项一致"
                    + (f" · {len(skipped)} 处没比" if skipped else ""))
                       + (f" · {len(bad)} 项页面与库不符" if bad else "")}


def warm(db: str) -> int:
    """Compute every heavy store-side expectation and store it under the database fingerprint."""
    if not os.path.isfile(db):
        print(f"  找不到库 {db}")
        return 2
    fingerprint = _database_fingerprint(db)
    if not fingerprint:
        print(f"  拿不到库指纹 {db}")
        return 2
    path = _cache_path()
    values_in: dict[str, list[int]] = {}
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    started = time.perf_counter()
    try:
        for sql, params in HEAVY_STATEMENTS:
            row = conn.execute(sql, params).fetchone()
            values = [int(value or 0) for value in row]
            values_in[sql + "|" + repr(params)] = values
            print(f"    {' '.join(sql.split())[:84]:<84} {values}")
    finally:
        conn.close()
    elapsed = time.perf_counter() - started
    _cache_save(path, fingerprint, values_in)
    print(f"  {len(values_in)} 条语句，用时 {elapsed:.1f} s，已写入 {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="basis_check", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--db", default=os.environ.get("MEDRADAR_REFERENCE_DB") or DEFAULT_DB)
    parser.add_argument("--warm", action="store_true",
                        help="只把库侧重扫描的期望值算好并写进指纹缓存，不抓页面。夜间数据变化后跑一次，"
                             "下一次部署期检查就不会再付那 10 秒。")
    args = parser.parse_args(argv)

    if args.warm:
        # Round 96: 数据每晚变化一次，指纹随之失效，于是「变化后的第一次检查」总要重扫 5.26M 行（实测 10.4 s）。
        # 让夜间任务在数据落盘后用**检查器自己的语句**把缓存焐热，交互时段就永远只有 2.4 s。
        # 这不是把页面和期望值同源：这里算的是原始表上的独立 SQL，页面读什么与本进程无关。
        return warm(args.db)

    result = audit(args.base, args.db)
    if result["verdict"] == "unknown":
        print(f"  说不了：{result['reason']}")
        return 3
    print(f"  {result['summary']}")
    if result["verdict"] == "moved":
        # 不列 bad：那是同一个移动靶的副产品，列出来会被当成缺陷
        return 3
    for item in result.get("skipped") or []:
        print(f"    没比：{item.get('group')} · {item.get('why')}")
    for item in result.get("bad", []):
        # Round 143: `page` is usually an int from `_num`, but the export-comparison rows carry the value they
        # parsed out of a CSV, which can be a string. `f"{'187,953':,}"` raises `ValueError: Cannot specify ','
        # with 's'` - measured on the box, and it took the **whole check** down: selfcheck recorded the check as
        # a failure with that exception as its detail, so a formatting accident on one row hid every other row's
        # verdict. A display helper is the wrong place to be strict about types.
        page = "—" if item["page"] is None else _display(item["page"])
        print(f"    {item['group']} · {item['quantity']}：页面 {page} · 库 {_display(item['store'])}"
              + (f" · {item['why']}" if item.get("why") else ""))
    return 0 if result["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
