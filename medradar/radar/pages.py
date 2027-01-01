"""The reader-facing pages.

Why server-rendered HTML
------------------------
The workbench SPA is a built React bundle with two routes - a monitoring feed and a technology map -
and no notion of a device. The most valuable thing this system knows is a device's whole public
life, and it had no page: it lived behind `/api/radar/device/view`, an API path that happened to
return HTML. Nobody finds that, and a page nobody can reach is not a feature.

Rebuilding the SPA would mean a Node toolchain and a build step in the deployment path. These pages
are rendered from the same service the API uses, need no build, and answer in one request - which is
also what the reader's question deserves: no spinner, no client-side state, works on a phone, works
with JavaScript disabled.

Design rules, learned from what went wrong
-----------------------------------------
1. The first screen asks one question and shows what the tool is for. The old entry point was a
   filter wall with eight facets and counts in the thousands, which told a reader nothing.
2. Every number carries its source, and every absence carries its reason. "No data" and "never
   collected" are different statements and must never look the same.
3. Order the sections by what an engineer asks, not by which table the data came from:
   approval and specifications, then field failures, then what is being tried, then what has been
   claimed, then what has been written.
4. Long primary text is collapsed but present: a reader decides what to open, and search engines and
   `curl` still see it.
"""

from __future__ import annotations

import datetime as _date_dt  # module-level: `_dt` below is a function-local alias and is not visible here
import threading

import os
from collections import OrderedDict
from urllib.parse import quote

import html
import json
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

# FastAPI resolves postponed annotations against module globals. `Request` used to be imported only
# inside pages_router(), so annotating a handler with it made /ops a 422 query-parameter error.
# Keep the real type available where the app runs; offline page tests can import without FastAPI.
try:
    from fastapi import Request as _FastApiRequest
except ImportError:  # pragma: no cover - exercised by the offline suite without the web stack
    _FastApiRequest = Any  # type: ignore[misc,assignment]

# The technology map is served from a written snapshot, not from a rendered-page cache: the live call walks
# 122k nodes and took over two minutes cold, so `tools/build_map.py` writes it and the nightly refreshes it.
# Two unused symbols lived here for months after that change (_MAP_CACHE, _MAP_TTL); audit 13 removed them, since
# a dead constant with the live value (300.0) is the kind of thing a later reader "fixes" in good faith.

from .theme import CSS as _BASE_CSS  # visual layer; SHOWCASE overrides appended below
from .showcase_theme import CSS as _SHOWCASE_CSS
from .showcase_pages import nav_html as _showcase_nav_html, home_hero as _showcase_home_hero, directory_body as _showcase_directory_body, discover_body as _showcase_discover_body, not_found_body as _showcase_not_found_body
CSS = _BASE_CSS + chr(10) + _SHOWCASE_CSS
from .map_svg import render_technology_map  # the map picture is drawn from the same payload, not a second query


#: Round 392, 20-round page-performance block.
#:
#: Measured 2026-12-07: the stylesheet is **16,175 bytes** and it was inlined into **every** page:

#:     /         30,119 bytes total, 14,870 of them this style block (49%)
#:     /daily    36,710
#:     /voices   25,854
#:     /intel    17,091
#:
#: So a reader opening five pages downloaded and re-parsed the same 16 KB five times, and no amount of browser cache
#: could help, because an inline `<style>` has no URL to cache. Minifying it would save 15% (2,425 bytes) and would
#: delete the seventeen comment blocks that say **why** each rule exists - the same reason this repository writes
#: measurements into its code. Extracting it to one cacheable URL saves **100% of it on every page after the first**,
#: and keeps the comments.
#:
#: The route below serves it with a one-year `immutable` cache header and a `?v=` token derived from the CSS itself, so
#: a change to the stylesheet changes the URL and no reader is ever served a stale sheet.
CSS_URL = "/static/app.css"


def _css_url() -> str:
    """`/static/app.css?v=<8 hex>` - the token changes when the bytes change, and only then."""
    import hashlib
    digest = hashlib.sha256(CSS.encode("utf-8")).hexdigest()[:8]
    return f"{CSS_URL}?v={digest}"


#: Kept as a name because other modules and tests read it; it now emits a `<link>` instead of a `<style>`.
def _css_tag() -> str:
    return f'<link rel="stylesheet" href="{_css_url()}">'


import re

from .gaps import GAP_TEXT
from .people import looks_like_organisation, split_officials  # the officials column mixes the two
from .person_svg import ROLE_LABEL, render_person_graph  # one person's trials, server-rendered
from .voice import share as voice_share  # a derived figure, computed rather than typed
from .voice import ratio as voice_ratio  # a multiple, computed from two counts
from .voice import say as voice_say  # a sentence that only uses the facts it was given
from .voice import stray_numbers  # a sentence may only use the numbers it was built from
from . import quiet


#: Round 549b. **`esc` escapes the characters, not the scheme.**
#:
#: Measured against the real renderer: a source whose `url` was `javascript:alert(3)` produced
#:
#:     <a href="javascript:alert(3)" rel="noopener">危险链接</a>
#:
#: `html.escape` turns `"` into `&quot;` and leaves `javascript:` untouched, because it is a perfectly good string.
#: A reader who clicks that row runs whatever the URL says. Titles and summaries were already safe - both were
#: confirmed escaped to `&lt;script&gt;` / `&lt;img` - so the link was the one hole left in that payload.
#:
#: The threat is a poisoned feed: every URL this site prints comes from SEC, FDA, ClinicalTrials or an outlet's RSS,
#: and a `url` field is as attacker-controlled as any other field in a feed. Allowing a scheme list rather than
#: escaping the string is the only version of this that holds.
#:
#: Absolute `http`/`https`, protocol-relative `//`, and site-relative `/...` are what this site actually emits.
#: Anything else — `javascript:`, `data:`, `vbscript:`, a bare `file:` — returns `#`, so the row still renders, still
#: says what it says, and cannot run anything.
def safe_href(value: Any) -> str:
    """An href that is safe to put inside `href="..."`, or `#` when the scheme is not one we emit."""
    raw = str(value or "").strip()
    if not raw:
        return "#"
    lowered = raw[:24].lower().lstrip()
    if lowered.startswith(("http://", "https://", "//", "/")):
        return esc(raw)
    # A scheme, but not one of ours. Anything before the first `:` that is not a path separator is a scheme.
    return "#"


def _slug(text: str) -> str:
    """A filename fragment: readable, no shell or header metacharacters."""
    cleaned = "".join(ch if (ch.isalnum() or ch in "-_") else "-" for ch in str(text or ""))
    return (cleaned.strip("-")[:60] or "query").lower()


def _failure_kind_text(item: Mapping[str, Any]) -> str:
    """「该等」还是「该查」——读者看一行就该知道，而不是去读采集器。

    第 284 轮实测：`europepmc` 的 24 次失败原文是 `TransientHttpError: 503`（上游关门），
    而页面与自检都把它写成「这个源坏了」。两句话指向两个完全不同的动作。
    """
    from .source_health import FAILURE_KIND_LABEL

    kind = str(item.get("failure_kind") or "").strip()
    if not kind or kind == "unknown":
        return ""
    label = FAILURE_KIND_LABEL.get(kind, "")
    # 第 285 轮：再补一句「所以哪块是旧的」。读者要的是这个，不是「失败 39 次」。
    networks = [str(name) for name in (item.get("networks") or []) if str(name).strip()]
    if networks:
        label += f"；受影响的网络：{'、'.join(networks)}——那里的数是历史值"
    return label


def gap_note(code: str, *, extra: str = "", where: str = "") -> str:
    """A named absence, and - when it is our backlog rather than a finding - a next step.

    Round 71. Audit 26 asked which of these sentences are conclusions and which are our own debt. A debt that leaves the
    reader with nothing to do is a dead end; `GAP_ACTIONS` gives each one a link, with `{where}` substituted by the entity
    the page is about (company name, product code, …) so the link lands on an answer rather than on a menu.
    """
    from .gaps import GAP_ACTIONS

    text = GAP_TEXT.get(code, code)
    action = ""
    label_href = GAP_ACTIONS.get(code)
    if label_href:
        label, href = label_href
        target = href.replace("{where}", quote(str(where or ""))) if "{where}" in href else href
        action = f' <a class="small" href="{esc(target)}">{esc(label)}</a>'
    return (f'<div class="gap" data-gap-code="{esc(code)}"><b>没有数据，原因：</b>{esc(text)} '
            f'{extra}{action}</div>')


def not_found_page(path: str = "/") -> str:
    """SHOWCASE-001: a branded 404 with search and real navigation (status remains 404)."""
    return layout(title="页面未找到 · MedRadar", body=_showcase_not_found_body(path), active="")


def layout(*, title: str, body: str, active: str = "", meta: str = "", scripts: str = "") -> str:
    """`meta` carries machine-readable counts into <head>, so a checker can compare numbers instead of prose.

    Round 43 put `<meta name="medradar-count">` in the body of the trials view; this lifts it to a proper place in <head>
    for every page that has a count worth checking.

    Round 547 adds `scripts`: a page that needs a behaviour the browser can do better than a round trip passes its own
    inline module here. It is empty by default, so every other page stays byte-identical and script-free — measured
    before this change, `https://medradar.icu/` loaded **0 external scripts and 0 inline scripts**, and that stays true
    everywhere the behaviour is not needed.
    """
    _meta_desc = f"MedRadar 医疗器械技术情报 · {title}：FDA 510(k)、UDI、MAUDE、临床试验与公开文献的结构化检索与判读。"
    if 'property="og:title"' not in meta:
        meta += f'<meta property="og:title" content="{esc(title)}">'
        meta += f'<meta property="og:description" content="{esc(_meta_desc)}">'
        meta += '<meta property="og:type" content="website">'
        meta += '<meta property="og:site_name" content="MedRadar">'
        meta += '<meta name="twitter:card" content="summary">'
        meta += f'<meta name="twitter:title" content="{esc(title)}">'
        meta += f'<meta name="twitter:description" content="{esc(_meta_desc)}">'
    if 'name="description"' not in meta:
        _desc = f"MedRadar 医疗器械技术情报 · {title}：FDA 510(k)、UDI、MAUDE、临床试验与公开文献的结构化检索与判读。"
        meta += f'<meta name="description" content="{esc(_desc)}">'
    def link(path: str, label: str, key: str) -> str:
        cls = ' class="on" aria-current="page"' if key == active else ""
        return f'<a href="{esc(path)}"{cls}>{esc(label)}</a>'

    _html = (
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">'
        '<link rel="apple-touch-icon" href="/favicon.svg">'
        f"<title>{esc(title)}</title>{meta}{_css_tag()}</head><body>"
        '<a class="skip" href="#content">跳到正文</a>'
        # Round 385, 20-round page-performance block. Measured 2026-12-07: the nav carried **twelve** links in one
        # row, and the mobile rule was `overflow-x:auto; flex-wrap:nowrap` - so at 390 px every target was about
        # **32 px wide**, under the 44 px a thumb needs, and nine of the twelve sat off-screen behind a scrollbar
        # nobody knew was there. That is the 「最顶部的那些太密集」 the founder described.
        #
        # The first three are the intelligence surfaces - the ones the acceptance criterion depends on - and they
        # stay visible. The rest go behind `<details>`: **no JavaScript**, works with the keyboard, and a browser that
        # has not run a byte of script still collapses and expands it.
        '<header><div class="wrap">'
        '<a class="brand" href="/"><i class="mark"></i>MedRadar<span>Medical Device Intelligence</span></a>'
        + _showcase_nav_html(active) +
        '</div></header>'
        f'<main class="wrap" id="content">{body}</main>'
        '<footer><div class="wrap">'
        '<div class="brand" style="margin-bottom:10px;font-size:15px"><i class="mark"></i>MedRadar<span>Medical Device Intelligence · 医疗器械技术情报平台</span></div>'
        "数据来自 FDA 公开文件（UDI、510(k)、MAUDE、临床试验）与公开文献。"
        "每条结论都标了出处；没有数据的部分会说明为什么没有，而不是留空。"
        + (f'<div class="small muted" style="margin-top:6px">{esc(_build_footer())}</div>'
           if _build_footer() else "")
        + "</div></footer>"
        + (f"<script>{scripts}</script>" if scripts.strip() else "")
        + "</body></html>"
    )
    try:
        from .flagship_pages import inject_flagship_content_links
        _html = inject_flagship_content_links(_html)
    except Exception:
        pass
    return _html


_BUILD_FOOTER: dict[str, Any] = {"text": "", "at": 0.0}


def _build_footer() -> str:
    """The version line, read once a minute rather than on every page.

    A reader comparing a screenshot with a colleague needs the build in the page; before this the only way to get it
    was ssh. Reading two small files per render would be fine, but the scheduler rewrites one of them nightly and a
    one-minute cache keeps the footer from being the reason a page is slow.
    """
    now = time.time()
    if now - float(_BUILD_FOOTER.get("at") or 0) < 60:
        return str(_BUILD_FOOTER.get("text") or "")
    try:
        from .build_info import footer_text, read

        text = footer_text(read())
    except Exception as error:  # noqa: BLE001 - a footer must never break a page
        quiet.note("_build_footer@1", error)
        text = ""
    _BUILD_FOOTER.update({"text": text, "at": now})
    return text


def _landing_literature(store: Any) -> dict[str, Any]:
    """Newest papers across tracked fields, plus how many fields the lane has reached.

    Wrapped: the landing page must render even when the literature tables do not exist yet.
    """
    if store is None:
        return {}
    try:
        from .paper_passes import QUERIES, by_specialty, recent_any

        from .paper_passes import recent_publications

        held = by_specialty(store)
        held_error = str(held.get("_error") or "")
        held = {key: value for key, value in held.items() if not str(key).startswith("_")}
        # The strip shows eight; the answer to "how much more is there" is the same window /radar shows, so the
        # reader is sent to the page that has it rather than left to guess the strip is everything.
        window = recent_publications(store, days=14, per_field=1, max_fields=1)
        return {
            "recent_papers": recent_any(store, limit=8),
            "fields_with_papers": len(held),
            "fields_total": len(QUERIES),
            "recent_total": int(window.get("total") or 0),
            "recent_days": int(window.get("days") or 14),
            "recent_until": str(window.get("until") or ""),
            "literature_error": held_error,
        }
    except Exception as error:  # noqa: BLE001 - the reason is the payload
        quiet.note("_landing_literature@218", error)
        # Returning {} made the strip vanish with no explanation; the page cannot tell "no literature"
        # from "the table is unreadable" either (tools/live_breakage.py, paper_field.specialty).
        return {"literature_error": str(error) or type(error).__name__}


def _stored_counts(store: Any) -> dict[str, Any] | None:
    try:
        from .store_stats import read

        return read(store)
    except Exception as error:  # noqa: BLE001 - fall back to counting live
        quiet.note("_stored_counts@229", error)
        return None


def _relative_age(stored: Mapping[str, Any]) -> str | None:
    """A human age for the materialised counts, or None when the stamp is unreadable."""
    from datetime import datetime, timezone

    at = stored.get("updated_at")
    if not at:
        return None
    try:
        stamp = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except ValueError as error:
        quiet.note("_relative_age@242", error)
        return None
    seconds = max(0.0, (datetime.now(timezone.utc) - stamp).total_seconds())
    if seconds < 3600:
        return f"{int(seconds // 60)} 分钟前"
    if seconds < 86400:
        return f"{int(seconds // 3600)} 小时前"
    return f"{int(seconds // 86400)} 天前"


def _landing_verdict(stats: Mapping[str, Any]) -> str:
    """The front page's answer, stated first and carrying its own numbers.

    `verdict_sweep.py` counts `.verdict` blocks: **15 of 16 pages had one and the homepage did
    not**. It was not short of numbers - they sat in a row of stat cards below the search box, so a
    reader had to scroll past the form to find out what the site holds. The same figures stated
    first is the difference between a form and an answer.

    A value that could not be read arrives here as None and renders as an em dash through `n()`,
    never as zero - the strip below already refuses to print "失效记录 0" about a corpus holding
    348,742 of them, and the first sentence must not be the one place that slips.
    """
    shown = [(label, value) for label, value in stats.items() if value is not None][:4]
    if not shown:
        return ""
    parts = "、".join(f'<b>{n(value)}</b> {esc(label)}' for label, value in shown)
    sentence = ('这个库现在有 ' + parts +
                '；输入一个 K 号、DI、DUNS、型号、品牌或公司名，一次查完它的批文、现场失效、'
                '在研试验、专利与相关论文——全部来自本地数据，不联网。')
    # The first constrained-generation site on the site: every number in that sentence has to be one
    # of the counts it was built from, and `voice` is the same guard a generated sentence would face.
    # `n()` formats with grouping, and `voice.allowed_numbers` admits the grouped form, so a passing
    # sentence stays passing; the check exists to catch a template edited to say "合计 5,000 条" out
    # of habit, which reads like a fact and is not one.
    stray = stray_numbers(sentence, {label: value for label, value in shown})
    if stray:
        plain = "、".join(esc(label) for label, _ in shown)
        return (f'<p class="verdict">这个库现在有 {plain} '
                f'（数字读不出来，见下方的表）。</p>')
    return f'<p class="verdict">{sentence}</p>'


def _landing_freshness() -> str:
    """The first sentence a reader meets: what this page holds, and which day it is from.

    Round 386, 20-round page-performance block. The founder's complaint was 「打开不是最新的情报」 - and measured
    2026-12-07 the page was 3,491 characters whose newest item was published 2026-12-04, with **nothing at all from
    12-07**. The staleness note existed but arrived 470 characters in, below a curated deep record; a reader who
    left after the first screen never learned that the page was yesterday's.

    So the fact comes first, in one line, before any card. It names the newest day on disk, today's date, and the
    weekday - because on a Sunday the sources are silent and that is a different sentence from a failed run.
    """
    import datetime as _dt

    from . import daily as _daily

    try:
        dates = _daily.available_dates()
    except Exception:  # noqa: BLE001 - a missing directory is a stated gap, never a broken front page
        dates = []
    today = _dt.date.today()
    # The string form indexed to a single 「周」 for Monday - the day name needs a list.
    weekday = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")[today.weekday()]
    if not dates:
        return ('<div class="gap"><b>还没有任何一天的简报。</b>'
                '盘上没有任何一份文件，所以这不是「行业没事发生」，是「我们还没有采集过」。</div>')
    newest = dates[0]
    if newest == today.isoformat():
        # Round 551b. **Measured at 390px: this banner was 73px, two lines, and the card heading below it already
        # said which day it was about.** 「今天是 2026-12-09（周三），下面的简报就是今天的。」 wrapped after 「今天
        # 的。」 and cost a fifth of the first screen before the reader saw anything.
        #
        # The facts worth keeping are the date and the weekday — a Sunday reads differently from a failed run, which
        # is why the weekday was there. Both fit on one line when the sentence stops explaining itself.
        return (f'<p class="verdict">今天是 <b>{esc(today.isoformat())}</b>（{esc(weekday)}）· 这一天的简报。</p>')
    gap = (today - _dt.date.fromisoformat(newest)).days
    # Round 595. **Every reader between midnight and 04:30 was told 「采集没跑」, and the nightly had not run yet.**
    #
    # Measured 2026-12-10 at 00:31 on production:
    #
    #     今天是 2026-12-10（周四），但最新的一份简报是 2026-12-09 的——差 1 天。…这个差距是采集没跑，
    #     不是行业停摆，页面上分不清是哪一种，所以只报事实。
    #
    # `medradar-preprint.timer` fires at 04:31. So for four and a half hours every night the page accused the
    # collection of not running, while the sentence right next to it claimed to be reporting only facts. The gap
    # of one day is the normal state of this product for most of the clock, not a fault.
    #
    # What is worth saying at 00:31 is when today's brief arrives. What is worth saying after the timer's hour is
    # that it did not. The two are different sentences and only the second is a fault.
    import datetime as _dtt

    now = _dtt.datetime.now()
    opens_at = _dtt.time(4, 30)
    if gap == 1 and now.time() < opens_at:
        return (f'<p class="verdict">今天是 <b>{esc(today.isoformat())}</b>（{esc(weekday)}），'
                f'今天的简报 <b>04:30 之后</b>生成——现在是 {now:%H:%M}，'
                f'下面先显示 {esc(newest)} 那一天。每一天自己都标了发布日期。</p>')
    return (f'<p class="verdict"><b>今天是 {esc(today.isoformat())}（{esc(weekday)}），'
            f'但最新的一份简报是 {esc(newest)} 的——差 {gap} 天。</b>'
            '下面的内容不是今天的新事；每一天自己都标了发布日期。'
            '这个差距是采集没跑，不是行业停摆，页面上分不清是哪一种，所以只报事实。</p>')


def _landing_important(items: list[dict], payload: dict) -> list[dict]:
    """The rows _important_note should count on the front page.

    Round 495. **The front page filtered repeats out and then reported the filtered count as the total.** Measured
    2026-12-08: / said 「6 条标了 4 分及以上的重要变化，其中 6 条是新的」 while /daily said 「11 条…其中 6 条是新的」
    and ?only=important listed 11. Both pages were internally consistent - / builds items without repeats - but
    the sentence read as though only six important items existed.

    _important_note already knows how to say this: give it the rows the reader can see plus the number it folded
    away, and it prints 「今天新出现的」 and names the folded ones. So the repeats at 4/5 are counted from the full
    payload and passed as the folded number.
    """
    from . import daily as _daily

    threshold = _daily._IMPORTANT_AT
    # Round 538. **Round 536 handed this function rows that already contain the repeats, and it counted them twice.**
    #
    # Measured 2026-12-09 on the live front page: 「**4** 条标了 4 分及以上」 while the payload held **2** items at 4/5.
    # Both 4/5 rows are repeats, 536 made them candidates for the visible list, and this function then appended the
    # same two again — so the sentence said four.
    #
    # The repeats are still needed here, because `_important_note` has to know what was folded away. What it must not
    # do is count a row that is in the visible list as folded. Identity is the event id, which is stable per row.
    seen_ids = {str(row.get("event_id") or "") for row in items}
    repeats = [row for row in (payload.get("items") or [])
               if row.get("repeat_of") and _daily._score(row) >= threshold
               and str(row.get("event_id") or "") not in seen_ids]
    return list(items) + repeats


def _landing_daily(limit: int = 5) -> str:
    """The day's headlines on the front page.

    Founder acceptance criterion: 「打开 MedRadar，不进行任何搜索，就能够了解昨天全球医疗器械行业发生了哪些重要变化」.
    Measured 2026-12-06: the landing page carried one deep record and a search box and **none of the day's twelve
    items** - a reader who opened `/` learned about one deal and had to find `/daily` to learn that three FDA
    approvals, two trials and a Medicare change had also been published.

    Returns an empty string when there is no brief, so a day the collector has not run does not grow an empty card.
    """
    from . import daily as _daily

    dates = _daily.available_dates()
    if not dates:
        return ""
    payload = _daily.load(dates[0])
    if not payload:
        return ""
    # Round 536. **The most important change of the week was below the fold because it repeated.**
    #
    # Measured 2026-12-09: the front page's four rows were one 2/5 funding round and three 2-3/5 trial registrations,
    # while the same payload carried **two 4/5 items** — 「Boston Scientific offloads peripheral embolization coils
    # ahead of Penumbra buy」 and 「Boston Scientific wins FDA approval for IVL catheter to challenge J&J」 — both marked
    # repeat_of and therefore excluded from items before the sort. The criterion is 「了解昨天…发生了哪些重要变化」,
    # not 「今天新增了什么」; a 4/5 repeat is a more important change than a 1/5 fresh trial, and the row already says
    # 「这不是今天的新事——首次出现在 12-08」 so the reader cannot mistake it for new.
    #
    # So repeats are candidates now, and the order is the founder's ranking rule unchanged — kind first, importance
    # inside a kind — with freshness as the tiebreaker that decides between two rows of the same kind and score.
    items = list(payload.get("items") or [])
    # Founder ranking rule: 「优先呈现大型并购、关键技术授权、新型医疗器械审批、重大临床结果和重要监管变化」 -
    # an **ordered** list, so kind decides first and the model's importance breaks ties inside a kind. Measured
    # 2026-12-06: sorting by importance first put two 4/5 approvals above a 3/5 merger, which inverts the rule.
    items.sort(key=lambda item: (_daily.KIND_ORDER.get(str(item.get("kind")), 9),
                                 -_daily._score(item),
                                 1 if item.get("repeat_of") else 0))
    shown = items[:limit]
    if not shown:
        return ""
    counts = payload.get("counts") or {}
    # Round 441. Once per page, not once per row: the history reads up to seven brief files.
    _history = _daily._recent_history(dates[0])
    #: Round 567. One set per page, so the second row for the same company points at the first instead of repeating
    #: six paragraphs. `/daily` has had this since round 470 and the front page never did — measured 2026-12-09: two
    #: Boston Scientific rows, both carrying DUNS 021717889, 11,596 台器械, the kindred-entity sentence, 540 trials
    #: and 1,466 recalls. The set now lives inside `_archive_block`, the one function both pages call.
    _shown_duns: set[str] = set()
    rows = []
    for item in shown:
        kind = str(item.get("kind") or "other")
        score = item.get("importance")
        weight = f'<span class="small muted">重要性 {esc(score)}/5</span> · ' if isinstance(score, int) else ""
        source = (item.get("sources") or [{}])[0]
        # Round 378. The front page carried the title, the summary and the score, and **not** the analysis - but the
        # founder's reader is the one who opens `/` with ten minutes, not the one who navigates to `/daily`. The
        # judgement is the part that makes a list readable in ten minutes, so it travels with the headline.
        # Round 442b. One block, shared with /daily - the second copy went missing four times.
        judgement = _daily._judgement_block(item)
        # Round 441. **The same two lines `/daily` prints, from the same two functions.**
        #
        # Round 440 added the history sentence to `/daily` only, and round 434 did the same with the company cluster:
        # one rule, two row builders, second copy quietly missing. Measured after 440 deployed: 「这家企业在前」
        # appeared 3 times on `/daily` and 0 times on `/`. This page is where the founder's reader actually is.
        stage = _daily._deal_stage(item)
        if stage:
            judgement += f'<br><span class="small"><b>交割状态</b>：{esc(stage)}</span>'
        recent = _daily._recent_line(item, _history or {})
        if recent:
            judgement += recent
        # Round 444. **The archive reading, on the page the founder's reader actually opens.**
        #
        # Fifth time the second copy went missing (433, 434, 440, 442, this one): the 540-trial line was on `/daily`
        # and nowhere on `/`. `_archive_block` is a fresh single source, and a test compares it against what `_item`
        # renders so the two cannot drift without failing.
        archive = _daily._archive_block(item, _shown_duns)
        # Round 435. The anchor `_important_note` links to must exist on THIS page too - it renders
        # `items[:limit]`, so a position beyond five has no target here (and `_important_note` is told how many).
        _anchor = str(item.get("event_id") or "")[:10]
        _open = (f'<li id="e{esc(_anchor)}" class="intel-front-item">' if _anchor
                 else '<li class="intel-front-item">')
        rows.append(
            _open
            + f'<p class="daily-kind">{esc(_daily.KIND_LABEL.get(kind, kind))}</p>'
            f'<b>{esc(item.get("title"))}</b>'
            + (f'<br><span class="small">{esc(item.get("summary"))}</span>' if item.get("summary") else "")
            + judgement
            + archive
            + f'<br><span class="small muted">{weight}'
              f'<a href="{safe_href(source.get("url"))}" rel="noopener noreferrer nofollow" target="_blank">原文</a></span>'
              '</li>')
    more = ""
    if int(counts.get("items") or 0) > len(shown):
        # Round 471b. **Build the URL into a variable first.** The link audit reads `href="…{esc(…)}…"` as a literal
        # route and reports `/daily/{esc(dates[0])}` as one that does not exist - the same defect its own comments
        # record at lines 429 and 546, and the same fix.
        _day_url = f"/daily/{esc(dates[0])}"
        # Round 514. **The route a quiet day needs was the one the front page did not offer.**
        #
        # Measured 2026-12-09: 35 items, of which **33 were repeats**, so the front page's four rows were mostly
        # yesterday's and the line under them offered 「只看重要变化」 and 「读全文」 — 3 and 25 screens. The route
        # that answers 「what is actually new today」 is `?only=new`, built in round 503, and it was **not linked from
        # here at all**. A reader with ten minutes had to guess the parameter or read 25 screens.
        fresh_count = sum(1 for row in (payload.get("items") or []) if not row.get("repeat_of"))
        fresh_link = ""
        if fresh_count and fresh_count < int(counts.get("items") or 0):
            fresh_link = f' · <a href="{_day_url}?only=new">只看今天新的 {n(fresh_count)} 条</a>'
        more = (f'<p class="small muted">这一天一共 <b>{n(counts.get("items"))}</b> 条，'
                f'这里放前 {len(shown)} 条。'
                f'<a href="{_day_url}?only=important">只看重要变化</a>'
                + fresh_link +
                f' · <a href="{_day_url}">读全文</a></p>')
    backfill = ""
    if payload.get("backfilled"):
        backfill = ('<p class="small"><b>这一份是补录</b>——内容来自采集当天的源快照，'
                    '不是那一天发布的。逐类说明在日报页上。</p>')
    # `tools/link_audit.py` reads this file as **text**, so a route written inline inside an f-string
    # registers as a literal target and is reported as `no-route` - the same false positive the intel page
    # hit with `/intel/{esc(event.get(`. Building the URL into a variable first keeps the audit's reading
    # and the render's reading the same.
    day_url = '/daily/' + esc(dates[0])
    # Round 517. **The heading was a constant and the date beside it was not.**
    #
    # Measured 2026-12-09 on the live front page, three sentences in a row: 「今天是 2026-12-09，下面的简报就是今天的」
    # then 「昨天发生了什么 · 每日情报」 then 「2026-12-09 这一天：35 条」. Today, yesterday, today. The heading was
    # written when the brief was always the previous day's; a brief generated on its own date is not about yesterday,
    # and a reader is told two different things about the same block.
    #
    # The relative word now comes from the date. A scheduled 07:03 run on day D produces D's file, so it says 今天; a
    # file for an earlier day says how many days back; anything that cannot be compared says the date itself.
    try:
        from datetime import date as _date

        _brief_day = _date.fromisoformat(str(dates[0]))
        _gap = (_date.today() - _brief_day).days
    except Exception:  # noqa: BLE001 - an unparseable date gets the plain wording
        _gap = None
    if _gap == 0:
        _heading = "这一天发生了什么 · 每日情报"
    elif _gap == 1:
        _heading = "昨天发生了什么 · 每日情报"
    elif _gap is not None and _gap > 1:
        _heading = f"{_gap} 天前的这一天 · 每日情报"
    else:
        _heading = f"{esc(dates[0])} · 每日情报"
    # Round 551. **The front page still put 133 characters of explanation in front of the first item.**
    #
    # Round 546 folded `/daily`'s prose and left this page alone — and this is the page the founder's reader opens
    # first. Measured at 390x844 on the live site: header 120px, date line 100px, card heading 60px, **prose 240px**,
    # so the first news row started below the fold on a phone. The same measurement on `/daily` after 546 put its
    # first row at 418px.
    #
    # Same split here: one line of counts outside the disclosure, the sentences inside it. Nothing is deleted —
    # 「4 条标了 4 分及以上」, 「不是没事发生」 and the cold-lane clause are all still printed, one tap away, and the
    # two warnings (backfill, stale newest file) stay outside because they change what the reader is looking at.
    _count_line = (
        '<p class="dayline">'
        f'<b>{n(counts.get("items"))}</b> 条 · '
        f'<b>{n(sum(1 for _i in items if _daily._score(_i) >= _daily._IMPORTANT_AT))}</b> 条重要 · '
        f'<b>{n(len(payload.get("sources") or []))}</b> 路来源'
        '</p>')
    _prose = (
        f'<p class="small muted">这里不需要你输入任何关键词。<b>{esc(dates[0])}</b> 这一天：'
        f'{n(counts.get("items"))} 条，其中 {n(counts.get("linked_to_register"))} 条能挂到已建档的企业上'
        # Round 433. The count of important items travels with the count of items, on the page with the least room.
        # Measured 2026-12-08: six items at 4/5, three of them unreported, at positions 1, 15 and 23 - behind a dozen
        # routine clearances, because kind-first is the founder's ordering rule and it is not being changed.
        f'{_daily._important_note(_landing_important(items, payload), shown=limit, date=dates[0], has_tracking=True)}'
        '。</p>'
        # Round 421. The same sentence `/daily` carries since round 420, on the page the founder's reader actually
        # opens first. Measured 2026-12-07: the front page said 「36 条，其中 16 条能挂到已建档的企业上」 while the
        # openFDA 510(k) lane had published nothing for fourteen days, and nothing on `/` said so.
        + _daily._quiet_note(items, dates[0], _daily.cold_lane_notes(payload, dates[0]))
        # Round 434. When two important items come from one company, the pair is a story and the list hides it.
        + _daily._company_cluster_note([item for item in (payload.get("items") or [])])
    )
    return (
        f'<section class="card"><h2>{_heading}</h2>'
        + _count_line
        + backfill
        + _daily._staleness_banner(dates[0])
        + _daily._editor_notes(_prose)
        # Round 437. **The verdict says three things matter; this page carries one of them.**
        #
        # Measured 2026-12-08: the three new items at 4/5 sat at positions **1, 15 and 23** of 35, and this page
        # renders `items[:5]`. So a reader who opens `/`, reads the verdict 「3 条标了 4 分及以上的重要变化」 and
        # stops - which is what a ten-minute reader does - learns that two of them exist and never sees them. Telling
        # someone the number of a thing you are not showing them is the same defect round 435 fixed for links.
        #
        # So the ones beyond the cut travel as headlines: title, the judgement, and a link to the full row. No card,
        # no summary, so the page stays small; they are here to be read, not to repeat the list.
        #
        # Round 576. **The block was above the list it says it comes after.**
        #
        # Measured 2026-12-09 at 1440×900 (viewport 798px): the section card began at y=158 and the five main rows at
        # **y=1046**. Between them sat `_beyond_the_cut` — 678px tall, seven fully rendered rows — whose own opening
        # sentence reads 「下面这几条也够得上重要变化，**但排在前面几条之后**，所以没放在上面那几条里」. It said it came after
        # and it appeared before, and it pushed every one of the five rows the reader is here for below the fold.
        # A page whose first screen carries only the second-tier items is the same failure as not showing them.
        #
        # So it moves below the list. The reader now meets the five ranked rows first, then the note that names the
        # others, then the links. Same content, same sentence, correct order.
        + '<ol class="daily-list" style="list-style:none;padding:0">' + "".join(rows) + '</ol>'
        + _daily._beyond_the_cut(items, shown=limit)
        + more
        + f'<p class="small"><a href="{day_url}">这一天的全部 →</a>'
          ' · <a href="/daily">往期 →</a></p></section>'
    )


def _landing_tracking(days: int = 5, limit: int = 4) -> str:
    """Companies that show up in several briefs in a row, and what changed each time.

    Round 508, founder instruction: 「首页行业之声换成别的吧，说实话这方面真的没有什么信息…深度报告也换一下」. Both blocks
    were replaced by this one.

    **Why this is information and they were not.** `行业里的声音` was authors' own blogs — measured 2026-12-09, the
    five items were opinion pieces with no event in them, and the founder's own words were that it carries no
    information. `深度报告` was the desk's hand-written record: **one** report, generated 2026-12-06, three days stale,
    so a reader opening the front page met an apology for staleness above the news.

    **What this shows instead** is the one thing the brief structurally cannot: a single day's brief says a company
    moved today; it cannot say the company has moved every day this week. Measured 2026-12-09 across the five briefs on
    disk — ABBOTT appeared in **8** rows over 5 days, BOSTON SCIENTIFIC **6**, BLUE BELT **4**, MICROBOT **3**. A company
    that recurs is a story; a company that appears once is an event, and the brief already tells that one.

    Every row is built from the briefs on disk - nothing is scored, ranked by judgement, or written by a model here.
    The counts are what the files contain, and the block says which days it read.
    """
    try:
        # Round 508b. **The slice and the total are different variables, so the lint can tell them apart.** It flagged
        # dates as「在第 N 行被切…随后被当总数用」, which was a false positive here (the block only ever reads the
        # sliced list) and correct as a caution: use a name that says which one it is.
        from . import daily as _daily

        all_dates = _daily.available_dates()
        read_dates = all_dates[:days]
    except Exception:  # noqa: BLE001 - no briefs on disk means no block
        return ""
    if len(read_dates) < 2:
        return ""
    seen: dict[str, dict[str, object]] = {}
    for date in read_dates:
        try:
            payload = _daily.load(date) or {}
        except Exception:  # noqa: BLE001 - one unreadable brief must not hide the others
            continue
        for row in payload.get("items") or []:
            name = str(row.get("entity_name") or "").strip()
            if not name:
                continue
            entry = seen.setdefault(name, {"days": {}, "count": 0, "duns": str(row.get("entity_duns") or "")})
            entry["count"] = int(entry["count"]) + 1
            day_map = entry["days"]
            assert isinstance(day_map, dict)
            day_map.setdefault(date, []).append(row)
    recurring = [(name, data) for name, data in seen.items() if len(data["days"]) >= 2]
    if not recurring:
        return ('<section class="card"><h2>这几天一直在变的公司</h2>'
                f'<p class="small muted">读了 {esc("、".join(read_dates))} 这 {len(read_dates)} 份简报，'
                '没有一家公司在两天以上出现过。一天里出现一次是新闻，连着出现才是走势。</p></section>')
    recurring.sort(key=lambda kv: (-len(kv[1]["days"]), -int(kv[1]["count"]), str(kv[0])))

    def _shape(row: Mapping[str, Any]) -> str:
        """A key that is the same for the same event carried on different days.

        Round 510. **Three days of one headline is not a trajectory.** Measured 2026-12-09 in the block shipped the
        round before: ABBOTT read 「5 天里出现 8 次」 and printed
        「12-05 雅培新一代左心耳封堵器获FDA批准 / 12-06 雅培新一代左心耳封堵器获FDA批准 / 12-07 …获 FDA 批准」 — one
        approval, three rows, because the feeds keep carrying it. The count was true and the reading was wrong.

        So rows are grouped by what they say, not by which day said it. The whitespace and space variants
        (「获FDA批准」 vs 「获 FDA 批准」) are the same event and collapse together.
        """
        # Round 510c. **Group by the source's headline, not by the model's Chinese summary.**
        #
        # Measured 2026-12-09 with summary as the key: the same Medicare coverage decision printed three times as
        # 「Medicare CGM覆盖扩展不及预期」 / 「CGM的Medicare覆盖扩围窄于预期」 / 「CGM 联邦医保覆盖扩容窄于预期」, and
        # Boston Scientific's IVL approval split into two groups the same way. The model writes a fresh summary each
        # day, so the summary cannot be an event's identity.
        #
        # The title is the outlet's own words and does not move: 「Boston Scientific wins FDA approval for IVL catheter
        # to challenge J&J」 is byte-identical on 12-06, 12-07, 12-08 and 12-09. Grouping on it collapsed both
        # duplicates when measured.
        text = str(row.get("title") or row.get("summary") or "")
        return "".join(ch for ch in text.lower() if not ch.isspace())[:60]

    rows = []
    for name, data in recurring[:limit]:
        day_map = data["days"]
        assert isinstance(day_map, dict)
        span = len(day_map)
        # One entry per distinct event, carrying every day it ran: an approval that stayed on the feed for three days
        # is one thing that happened, and the block's job is to show the shape of the week, not the feed's churn.
        events: dict[str, dict[str, Any]] = {}
        for date in sorted(day_map):
            for row in day_map[date]:
                key = _shape(row)
                slot = events.setdefault(key, {"days": [], "row": row, "count": 0})
                slot["count"] = int(slot["count"]) + 1
                days_list = slot["days"]
                assert isinstance(days_list, list)
                if date not in days_list:
                    days_list.append(date)
        ordered = sorted(events.values(), key=lambda slot: (-len(slot["days"]), -int(slot["count"])))
        pieces: list[str] = []
        for slot in ordered[:4]:
            row = slot["row"]
            assert isinstance(row, Mapping)
            days_list = slot["days"]
            assert isinstance(days_list, list)
            text = str(row.get("summary") or row.get("title") or "")
            mark = "、".join(str(d)[5:] for d in days_list)
            # Round 580. **The outer sentence counts events and the inner one counted rows, in the same block.**
            #
            # Measured 2026-12-09, read on the front page:
            #
            #     ABBOTT · 5 天里 2 件事
            #     12-05、12-06、12-07、12-08、12-09  Medicare CGM覆盖扩展不及预期  等 5 条
            #     12-05、12-06、12-07                雅培新一代左心耳封堵器获FDA批准  等 3 条
            #
            # The block says two events; the two lines say five and three. A reader doing the arithmetic gets eight,
            # and 「等 5 条」 reads as 「four more besides this one」 when it means 「this same headline ran five times」.
            # `mark` already lists every date the event appeared on, so the count added nothing except the wrong
            # impression — the same mistake Round 510b fixed one level up (「5 次」 was the row count).
            #
            # What is worth saying is the case `mark` cannot show: more rows than days, i.e. the same event filed
            # twice on one day.
            _dupes = int(slot["count"]) - len(days_list)
            extra = f'（其中 {_dupes} 条是同一天的第二条）' if _dupes > 0 else ""
            # Round 508b. `tools/link_audit.py` reads this file as text, so a route written inline inside an f-string
            # registers as the literal `/daily/{esc(date)}` and is reported as one that does not exist - the same trap
            # the file records at lines 429 and 546. Build it into a variable first.
            first_day = str(days_list[0]) if days_list else ""
            day_url = '/daily/' + esc(first_day)
            pieces.append(f'<li><span class="muted small">{esc(mark)}</span> '
                          f'<a class="track-hit" href="{day_url}">{esc(text[:60])}</a>{esc(extra)}</li>')
        rows.append(
            '<li style="margin:8px 0">'
            f'<a class="track-hit" href="/company?q={esc(quote(name))}"><b>{esc(name)}</b></a> '
            # Round 510b. **「5 次」 was the row count, and a reader wants the event count.** One approval on the feed for
            # three days is one thing; saying it appeared 5 times invites reading churn as activity.
            f'<span class="muted">· {span} 天里 {n(len(events))} 件事</span>'
            f'<ul style="margin:4px 0 0 16px">{"".join(pieces)}</ul></li>')
    return ('<section class="card"><h2>这几天一直在变的公司</h2>'
            f'<p class="small muted">读的是 {esc("、".join(read_dates))} 这 {len(read_dates)} 份简报里挂到已建档企业的条目。'
            '一天里出现一次是新闻，连着几天出现才是走势——单日简报看不出来这件事。</p>'
            f'<ul style="list-style:none;padding:0;margin:0">{"".join(rows)}</ul>'
            '<p class="small muted">点公司名看它在注册表里的器械与召回读数；点日期看那一天的简报原文。</p>'
            '</section>')


def _landing_lead() -> str:
    """Whichever of the two blocks is about the newer day goes first.

    Round 456. **An earlier round fixed this order the other way, and its reason expired.**
    `tests/test_the_front_page_says_which_day_it_is.py::test_the_order_was_not_changed` records that decision: 「The
    deep record still leads: the reorder cost 17 tests and bought a third of a screen.」 At the time the report was
    generated the same day, so leading with it was right.

    Measured 2026-12-08 it was **two days old**, and since round 450 that block opens with
    「这不是今天写的——最后一份记录是 2026-12-06（2 天前）」. A page whose purpose is 「不用搜索就能了解昨天发生了什么」
    was opening with an apology for staleness above the news.

    So the order is a rule, not a constant: the block about the newer day leads. A fresh deep report still goes
    first, which is what the earlier round wanted; a stale one yields to the brief, which is what this one needs.
    """
    # Round 508, founder instruction: 「深度报告也换一下」. The desk's record was **one** report generated 2026-12-06 and
    # three days stale on 2026-12-09; its own block opened by apologising for that above the news. The `/intel` route
    # keeps working for the report that exists - it is simply no longer advertised on the front page in place of
    # something that moves. The brief leads, and the tracking block follows it.
    return _landing_daily() + _landing_tracking()


def _intel_generated_day() -> str:
    """The date the desk's record file was generated, or ``""`` when it cannot be read.

    Round 456b. **Reuse the reader that already knows the two locations.** My first version guessed at
    `data/radar/intel.json`, which does not exist - `intel.load_events` looks in
    `<package>/radar/intel/events.json` first (the committed record) and at an operator override second, and documents
    why in its own docstring. It returned `''` on the live box, which would have silently left the brief leading for
    a reason that had nothing to do with freshness.
    """
    try:
        from . import intel as _intel

        _events, generated_at = _intel.load_events()
        return str(generated_at or "")[:10]
    except Exception:  # noqa: BLE001 - an unreadable record means no comparison
        return ""


def _landing_intel(limit: int = 3) -> str:
    """**NOT ON ANY READER PATH SINCE ROUND 508. Nothing calls this.**

    Round 519 checked, on the lesson of round 518: a block removed from one call site is not removed, and an empty
    return looks exactly like a deletion. Measured 2026-12-09, `grep _landing_intel` across `medradar/radar/*.py` returns
    **this definition and nothing else** — unlike `_voices_block`, which still had a live caller in `page()` that only
    looked dead because the 05:10 file was missing. So this one is genuinely unreferenced.

    It is kept because it is the record of what the front page used to lead with, and because `/intel` still answers:
    the nav's 「深度报道」 goes there, and the one report in it (Boston Scientific's two divestitures, 2026-12-06) is
    real work with SEC citations. What the founder removed in round 508 — 「深度报告也换一下」 — was its **place on the
    front page**, three days stale above the news, not the report.

    **Do not re-wire this without reading that instruction.** The replacement is `_landing_tracking`, which is built
    from the briefs on disk and cannot go stale the way a hand-written record does.

    ---

    What the desk holds, as the first thing on the front page.

    Founder directive 002: the front door used to be a search box, so 「it required the reader to already know what
    they were looking for」. This block answers 「今天发生了什么」 without a query, and the order of the whole page
    changed with it - see where `landing` puts it.

    **Two cases, and they are different.** With records it lists them. With none it says 「这一栏现在是空的」 and
    names the file it reads, because an empty desk and a quiet news day are not the same fact and a reader cannot
    tell them apart from silence.
    """
    from . import intel as _intel

    try:
        events, generated = _intel.load_events()
    except Exception:  # noqa: BLE001 - a broken record file must not take the front page down
        events, generated = [], ""
    head = ('<section class="card intel-front"><h2>情报台 · 打开就能看的那几条</h2>')
    if not events:
        return (head
                + '<p>这一栏现在是空的——<b>因为还没有可发布的记录，不是「今天没有新情报」</b>。'
                '两者的区别很重要：一个是我们没写，一个是我们看了没发现。</p>'
                '<p class="small muted">记录文件：<code>medradar/radar/intel/events.json</code>。</p>'
                '</section>')
    cards = []
    for event in events[:limit]:
        counts = event.get("status_summary") or {}
        # Built before the f-string on purpose: `tools/link_audit.py` reads `pages.py` as text, and a href written as
        # `/intel/{esc(event.get("id"))}` parses to the literal `/intel/{esc(event.get(` and is reported as a route
        # that does not exist. As a bare placeholder it resolves to the `/intel/` prefix, which is the route.
        event_url = f'/intel/{esc(event.get("id"))}'
        cards.append(
            '<article class="intel-front-item">'
            f'<h3><a href="{event_url}">{esc(event.get("headline"))}</a></h3>'
            f'<p>{esc(event.get("one_line"))}</p>'
            f'<p class="small muted">首次读到 {esc(event.get("discovered_at"))}'
            f' · 已完成交割 {n(counts.get("completed") or 0)}'
            f' · 已签约未交割 {n(counts.get("signed_not_closed") or 0)}'
            f' · 仅公告 {n(counts.get("announced_only") or 0)}</p>'
            '</article>')
    tail = ('<p class="small muted">每条事实都能点到一手来源；每条判断都标了它是判断。'
            '记录文件生成于 ' + esc(generated) + '。'
            f' <a href="/intel">全部情报 →</a></p>'
            if generated else f' <a href="/intel">全部情报 →</a></p>')
    return head + '<p class="small muted">这一块不需要你输入任何关键词。</p>' + "".join(cards) + tail + '</section>'


def _recent_age_note(recent: Sequence[Mapping[str, Any]]) -> str:
    """How stale the newest paper is, when that is worth saying.

    `recent` is ordered newest-first, so the first row sets the number. Anything published today or yesterday says
    nothing -- that is what the heading already claims. An unparseable date says nothing either: an unknown age is
    not evidence of an old one, the same rule the daily ordering uses.
    """
    if not recent:
        return ""
    import datetime as dt

    newest = str(recent[0].get("published_at") or "")[:10]
    if not newest:
        return ""
    try:
        published = dt.date.fromisoformat(newest)
    except ValueError:
        return ""
    from .watermark import utc_today

    try:
        today = dt.date.fromisoformat(str(utc_today())[:10])
    except ValueError:
        return ""
    age = (today - published).days
    if age <= 1:
        return ""
    return ("<br><b>\u6700\u65b0\u4e00\u6279\u7684\u53d1\u8868\u65e5\u671f\u662f "
            + esc(newest) + "\uff0c\u8ddd\u4eca " + str(age) + " \u5929\u3002</b>"
            "\u8bba\u6587\u8f66\u9053\u4e00\u76f4\u5728\u8dd1\uff0c\u4f46\u5f00\u653e\u83b7\u53d6"
            "\u5168\u6587\u6bd4\u6b63\u5f0f\u53d1\u8868\u665a\u51e0\u4e2a\u6708\u5165\u5e93\uff0c"
            "\u6240\u4ee5\u5e93\u91cc\u5b58\u8fdb\u6765\u7684\u591a\u662f\u51e0\u4e2a\u6708\u524d"
            "\u7684\u6587\u7ae0\u2014\u2014\u8fd9\u4e0d\u662f\u91c7\u96c6\u505c\u4e86\u3002")


def landing(*, stats: Mapping[str, Any], examples: Sequence[tuple[str, str]],
            counts_at: str | None = None, data: Mapping[str, Any] | None = None) -> str:
    """The front door. It used to describe the product; the newest publications are now on it.

    A reader arriving here had no way to see that anything is being tracked - the numbers said what the
    deployment holds, not that it moves. The strip below is the newest papers across every field we
    track, and the line under it says how many fields that is out of how many exist.
    """
    data = data or {}
    recent = data.get("recent_papers") or []
    fields_held = int(data.get("fields_with_papers") or 0)
    fields_total = int(data.get("fields_total") or 0)
    cards = "".join(
        f'<div class="stat"><b>{n(value)}</b><span>{esc(label)}</span></div>'
        for label, value in stats.items())
    # A card that could not be counted shows an em dash; say it once, under the row, instead of leaving the
    # reader to read "—" as "zero".
    # Outside the "there are papers" branch on purpose: when the table is unreadable the strip disappears
    # entirely, and a note inside it would disappear with it (measured: / went 12933 -> 10072 B).
    literature_note = ""
    if str(data.get("literature_error") or ""):
        literature_note = ('<div class="gap"><b>论文与领域的关联表读不出来。</b>'
                           f'原因是 {esc(str(data.get("literature_error"))[:70])}，'
                           '所以下面「最近发表」这一块是空的——不是最近没有新论文。</div>')
    _blank = [label for label, value in stats.items() if value is None]
    counts_note = (f'<p class="small muted">上面 {len(_blank)} 项暂时读不出来（显示为 —）：'
                   f'{esc("、".join(_blank))}。这是"没读到"，不是"是 0"。</p>') if _blank else ""
    # Round 705. **Six numbers side by side, from six different tables, with nothing saying so.**
    #
    # Measured 2026-12-10 with `tools/read_page.py --stats` on `/`:
    #
    #     5,258,159 设备注册 · 40,731 批文语料 · 348,742 失效记录 ·
    #        10,258 在研试验 ·    991 专利   ·   5,862 论文索引
    #
    # They come from six independent sources — the UDI register, the 510(k) sidecars, the MAUDE index, the
    # ClinicalTrials import, `bulk_patent`, `papers_index` — and not one of them is a subset of another. A row of
    # numbers side by side is read as one dataset (round 704, `/daily`'s `8+46=54`); here the misreading is
    # worse, because 「5,258,159 设备」 next to 「40,731 批文」 invites 「only 0.8 % have an approval?」 — which is
    # true and is exactly the 0.33 % coverage fact `/device` already states in its own zero notes.
    #
    # One sentence, under the row, before the reader does that division:
    _scope_note = ('<p class="small muted">这六个数字来自<b>六张不同的表</b>（注册表、510(k) 语料、MAUDE、'
                   'ClinicalTrials、专利库、论文索引），<b>互不包含、不能相除</b>。'
                   '尤其是「设备注册」与「批文语料」：只有 <b>0.33%</b> 的注册设备带得到批文关联，'
                   '所以两者之比不是覆盖率，是注册表本身的性质。</p>') if len(stats) >= 2 else ""
    # A cached number is a claim about the past; say when it was taken.
    stamp = (f'<p class="small muted" style="margin:6px 0 0">库存计数更新于 {esc(counts_at)}，'
             f'不是每一次请求都重算。</p>' if counts_at else "")
    chips = "".join(
        f'<a href="/device?query={esc(q)}">{esc(q)}<span class="muted"> · {esc(what)}</span></a>'
        for q, what in examples)
    if recent:
        rows = "".join(
            f'<tr><td class="muted small">{esc(str(item.get("published_at") or ""))}</td>'
            f'<td><a href="/paper?id={esc(str(item.get("paper_id")))}">'
            f'{esc(str(item.get("title") or "")[:96])}</a></td>'
            f'<td class="muted small"><a href="/area?name='
            f'{esc(str(item.get("specialty") or ""))}">{esc(str(item.get("specialty") or ""))}</a>'
            f'</td></tr>'
            for item in recent)
        if fields_total and fields_held >= fields_total:
            # The tail of this sentence used to promise a queue that no longer exists: "还没抓的排在
            # 这里" next to "20 / 20" reads as a contradiction, and the reader is told to click a link
            # that has nothing to show.
            scope = (f'{fields_total} 个技术领域全部抓过；此后按"最久未跑优先"轮转刷新，'
                     f'<a href="/areas?sort=papers">按已抓论文数看各领域</a>。')

        elif fields_total:
            scope = (f'文献线已覆盖 {fields_held} / {fields_total} 个技术领域，'
                     f'<a href="/areas?sort=pending">还没抓的排在这里</a>。')
        else:
            scope = ""
        # How many more there are, and where. The strip shows eight; /radar carries the per-field view of the
        # same window, and a reader who wants more should not have to find it in the navigation bar.
        window = int(data.get("recent_total") or 0)
        days = int(data.get("recent_days") or 14)
        until = str(data.get("recent_until") or "")
        more = ""
        if window > len(recent):
            more = (f'<br>近 {n(days)} 天我们一共抓到 {n(window)} 篇'
                    f'{"（截至 " + esc(until) + "）" if until else ""}，'
                    f'<a href="/radar">按领域分组看全部</a>；导出在实时雷达页。')
        recent_block = (
            '<h2>最近发表</h2>'
            f'<p class="muted small">所跟踪领域里发表日期最新的 {n(len(recent))} 篇。'
            f'这是"我们手上的论文里最新的"，不是全部新论文；出版日期在未来的期刊预填记录已排除。'
            # Round 530, closing the display half of K-63. **The reader was told which fields, not what those fields
            # return.** Measured 2026-12-09: of the eight newest, six had nothing to do with devices —
            # 「Cultivating rumen methanogens…」 (Microbiology), 「Fuelling the calcium pumps in pancreatic diseases」
            # (Clinical Toxicology), two Medical Genetics papers. Checked, the specialty list is right: all twenty
            # fields ARE the twenty device queries, and Microbiology is 「culture medium OR microbial identification
            # device」 — a literal PubMed search that also matches a paper merely mentioning culture medium.
            #
            # Tightening the queries changes what the lane collects, which is a sourcing decision for the founder. What
            # the page owes a reader meanwhile is to say the queries are literal: an IVD/实验室医学 field will return
            # papers about the technique, not only about the instrument.
            + _recent_age_note(recent)
            + '这些领域是用器械相关检索词查 PubMed 得到的——'
            '体外诊断与检验医学那几路（微生物、临床化学、血液学、病理、毒理、遗传）'
            '是「培养基」「鉴定仪」「测序试剂」这类词，'
            '所以里面会出现只提到方法、不涉及某台器械的论文。'
            f'{scope}{more}</p>'
            f'<div class="card"><table><thead><tr><th>发表日期</th><th>标题</th>'
            f'<th>领域</th></tr></thead><tbody>{rows}</tbody></table></div>')
    else:
        recent_block = ""
    # Round 280. The ten group hubs existed and nothing linked to them. Measured on the live landing page
    # 2026-12-05: **zero of the ten names appeared**, and no `href` pointed at a group - so the only way in
    # was to guess that 「强生」 in the company box resolves to a group rather than to a legal entity. That is
    # the round-70 dead end one level up: the page was reachable and nothing said so.
    #
    # The link goes through `/company?q=<key>` because that is the route that already resolves a group name
    # (round 66: a `/group` route never registered on the live app).
    try:
        from . import groups as _landing_groups

        _group_chips = "".join(
            f'<a class="chip" href="/company?q={quote(group.key)}">{esc(group.label)}</a>'
            for group in _landing_groups.GROUPS)
        top_ten = ('<h2 id="top-ten">前十大美国医械</h2>'
                   '<div class="card"><p class="muted small">这十家各自是一页集团页：法人按器械数、'
                   '510(k) 与 PMA 批文、失效记录、专利、在研试验，每一项都带能点开的原始记录。'
                   '集团页按<b>名称族</b>聚合，不是法定集团。</p>'
                   f'<p class="examples">{_group_chips}</p></div>')
    except Exception:  # noqa: BLE001 - a landing page without this block is one block fewer
        top_ten = ""
    body = f"""
{_showcase_home_hero(examples)}
{_landing_freshness()}
        {_landing_lead()}
<section class="hero">
<h2>查一台器械，看完它整个公开生命</h2>
{_landing_verdict(stats)}
<!-- Round 201: the lede used to sit *below* the form, so the first thing a reader met was an input box with no statement of what it
     answers. One sentence first, then one box. -->
<p class="lede">输入 K 号、DI、DUNS、型号、品牌或公司名。批文正文、厂家自己写的规格、现场失效、在研试验、专利与相关论文，
一次查完——全部来自本地数据，不联网、不等待。</p>
<!-- One box first: the site can tell a paper id from a field name from a device identifier, so the reader does
     not have to choose a form before asking. -->
<form class="search" method="get" action="/search" style="margin-bottom:14px">
  <input type="search" name="q" placeholder="一个框查全部：K 号 / DI / DUNS / 型号 / 品牌 / 公司 / PMC 编号 / DOI / 技术领域"
         aria-label="搜索">
  <button type="submit">查</button>
  <button type="submit" name="all" value="1" style="margin-left:6px">四条线一起看</button>
</form>
<p class="muted small" style="margin-top:-6px">「查」按内容分流到最相关的一页；「四条线一起看」把器械、试验、论文、专利
四路结果并排放在一页（<a href="/answer?q=Biomet">例子</a>）。分流规则写在 <a href="/sources">数据覆盖</a> 的说明里。</p>
<div class="examples">试试：{chips}</div>
</section>
<!-- Round 64: these two boxes were competing with the one box above for the same job, and the page opened with three
     inputs. They are still here - a reader who wants one lane exactly should not have to learn the routing - but folded
     away, so the first thing on the page is one field. -->
<details class="second" style="margin:12px 0">
  <summary class="hint">或者只查一条线（器械编号/型号，或论文编号反查产品）</summary>
  <form class="search" method="get" action="/device" style="margin-top:8px">
    <input type="search" name="query" placeholder="例如 X1209255、K213506、830350380、Medtronic"
           aria-label="器械查询">
    <button type="submit">查器械</button>
  </form>
  <p class="hint">手上是一篇论文，想知道做这东西的是谁？</p>
  <form class="search" method="get" action="/paper">
    <input type="search" name="id" placeholder="论文编号，例如 PMC12568234" aria-label="论文编号">
    <button type="submit">反查产品</button>
  </form>
  <p class="hint">也有 <a href="/compare?q=Medtronic,Bauerfeind">公司对比</a> 与
  <a href="/map">科技地图</a>。</p>
</details>
<div class="grid">{cards}</div>
{_scope_note}
{counts_note}
{literature_note}
{top_ten}
{stamp}
{recent_block}
<h2>这个工具能回答什么</h2>
<div class="card"><h4>1 · 这台器械凭什么上市</h4>
<p class="muted small">批文号、510(k) 摘要正文、产品码，以及厂家在文件里自己写下的尺寸、压力、温度等规格——
并标出哪些数值因为物理上不可能被丢弃。</p></div>
<div class="card"><h4>2 · 它在真实世界里出过什么事</h4>
<p class="muted small">MAUDE 失效记录，按失效类型计数，并标明匹配强度：型号精确匹配，还是较弱的品牌族匹配。</p></div>
<div class="card"><h4>3 · 同行正在往哪里走</h4>
<p class="muted small">在研临床试验（申办方、状态、入组人数）与相关论文；集团级匹配会明确标注，不冒充这台设备的证据。</p></div>
<div class="card"><h4>4 · 谁在占这块地</h4>
<p class="muted small">受让人的专利、专利族规模与最近公开，用于判断这条技术路线是否已经被围住。</p></div>
<div class="card"><h4>5 · 哪里还没有答案</h4>
<p class="muted small">每个空缺都会写出原因代码，例如 <code>patent_bulk_tables_absent</code>——
"没有数据"和"查过确实没有"是两件事，绝不混为一谈。</p></div>
"""
    return layout(title="MedRadar · Medical Device Intelligence · 医疗器械技术情报平台", body=body, active="home")


def _chip(text: str, *, strong: bool = False) -> str:
    cls = "chip k" if strong else "chip"
    return f'<span class="{cls}">{esc(text)}</span>'


def _looks_chinese(text: str) -> bool:
    from .aliases import has_cjk

    return has_cjk(text)


_ALIAS_REWRITE_REASONS = frozenset({"拼音匹配", "拼写近似匹配"})


def _alias_rewrite_allowed(query: str, reason: str, *, allow_exact_english: bool = False) -> bool:
    """May an alias lookup silently choose the record to open?

    A contained English brand ("Mindray" inside "Mindray DS USA") is a search
    suggestion, not authority to merge two legal entities.  P0 CUA-003 on
    2026-12-29: the latter was rewritten to Shenzhen Mindray and then described
    as a Chinese name.  Contained English stays in lookup() for display, but
    only CJK input, pinyin/spelling recovery and (for unified search) an exact
    English alias may choose the destination.  Unrecognised English legal names
    keep their own query text.
    """
    if _looks_chinese(query):
        return True
    if reason in _ALIAS_REWRITE_REASONS:
        return True
    return allow_exact_english and reason == "英文名精确匹配"


def _alias_note(chinese: str, english: str) -> str:
    """One line explaining that the query was translated, and that the table is not part of the register.

    Round 192, measured: 「美敦力」 used to land on /device, print a hint and wait for a second click. The alias table already held the mapping,
    so `/search` now resolves it - and the destination says why the page is about a different word.
    """
    if not chinese or not english:
        return ""
    if _looks_chinese(chinese):
        return (f'<p class="small muted">你输入的是中文名「{esc(str(chinese)[:40])}」，'
                f'注册表按英文法定名 <b>{esc(str(english)[:60])}</b> 查——'
                '中文名对照只是方便输入，不是注册表内容，页面上所有数字都是那条英文记录的。</p>')
    return (f'<p class="small muted">你输入的「{esc(str(chinese)[:40])}」是英文别名或拼音近似，'
            f'注册表按英文法定名 <b>{esc(str(english)[:60])}</b> 查——'
            '别名对照只是检索辅助，不是注册表内容，页面上所有数字都是那条英文记录的。</p>')


def _cjk_hint(query: str, *, action: str) -> str:
    """What to say when a Chinese name found nothing.

    Measured in the browser: 「美敦力」 answered "这个标识不在设备注册表里", which reads as "we have never
    heard of Medtronic". The register stores English legal names as filed with the FDA, so a Chinese
    name cannot match - that is the reason, and the page should give the reader a way forward instead
    of blaming the identifier.
    """
    from .aliases import lookup

    hits = lookup(query)
    if hits:
        first = hits[0]
        links = "、".join(
            f'<a href="{action}?q={esc(quote(item["search_as"]))}">{esc(item["search_as"])}</a>'
            for item in hits[:3])
        return (f'<div class="gap"><b>「{esc(first["chinese"])}」在注册表里是英文法定名称。</b>'
                f'FDA 登记的是厂商申报的英文名，中文名不会命中。试试：{links}'
                f'<span class="muted small">（中文名对照只是方便输入，不是注册表内容）</span></div>')
    return ('<div class="gap"><b>注册表用的是英文法定名称。</b>'
            '设备与公司都按 FDA 登记的名称存，所以中文名（如「美敦力」）不会命中。'
            '请试用厂商的英文名，或从 <a href="/areas">技术领域</a> 进入。</div>')


def _identifier_chips(ref: Any) -> str:
    parts = []
    if ref.di:
        # Round 231: a DI is what AccessGUDID keys on - one page per device, readable by a person.
        # This is the call site the loose `udi_di` bound is safe at: the field is known to be a DI.
        parts.append('<span class="chip">DI ' + _first_party_link('udi_di', ref.di) + '</span>')
    if ref.labeler_duns:
        parts.append(_chip(f"DUNS {ref.labeler_duns}"))
    for code in (ref.product_codes or [])[:4]:
        parts.append(_chip(f"产品码 {code}"))
    if ref.gmdn_name:
        parts.append(_chip(str(ref.gmdn_name)[:48]))
    return "".join(parts)


from .questions import ledger_html, question_rows  # noqa: E402 - circular-safe: questions imports nothing


def _matched_by_label(value: str | None) -> str:
    """How this device was found, in words a reader can act on.

    Round 667. matched_by used to be one of eleven raw identifiers (rand_name, di, labeler_duns, …) printed
    as-is. _brand_fts now appends the string that actually matched when it had to degrade one: MICRA AV becomes
    MICRA inside the index, then re-ranks back to Micra AV2 using the word the reader typed. That ref otherwise
    looks identical to a direct hit, and the two mean different things — **a direct hit says the registry knows this
    name; a degraded hit says we narrowed a family with the words in the query.** They deserve different words.
    """
    text = str(value or "").strip()
    if not text:
        return "—"
    if text.startswith("brand_name:"):
        used = text.split(":", 1)[1]
        return f"品牌（按「{used}」收窄——你输入的名字比注册表长）"
    return {
        # Round 668b. **「精确」 was a lie one commit old.** `_brand_fts` is an FTS5 trigram `MATCH`, i.e. a
        # substring test: `MICRA` finds `Micra™ VR2`, `Micra™ AV2` and `Micra™` alike. Calling that 「精确」
        # would be a new false claim in the very column that exists to stop false claims. The three wordings
        # correspond to the three code paths, in increasing strength:
        #
        #   brand_name        子串命中（FTS trigram，`MICRA` → `Micra™ VR2`）
        #   brand_name_prefix 半开区间前缀（`>= x AND < y`，注册名以输入开头）
        #   brand_name:<s>    前缀降级后又按丢掉的词重排（`MICRA AV` → `MICRA` → `Micra™ AV2`）
        "brand_name": "品牌名（包含这段文字）",
        "brand_name_prefix": "品牌名（注册名以它开头）",
        "company_name_prefix": "公司名（注册名以它开头）",
        "version_or_model": "型号", "catalog_number": "目录号",
        "company_name": "公司名", "labeler_duns": "DUNS", "di": "DI",
        "submission_number": "批文号", "cdrh_docs_summary": "CDRH 文档摘要",
    }.get(text, text)


def _text_side_by_side(mine: Mapping[str, str], theirs: Mapping[str, str],
                       parent: str) -> str:
    """Same-named sections from two generations, side by side, **excerpted and never summarised**.

    Round 733. The parameter diff says which numbers moved; it cannot say when the wording changed while the
    numbers did not — and for most clearances the wording is the only change there is. So the two texts are put
    next to each other and the reader compares.

    Three deliberate limits:

    * **excerpt only.** The first 320 characters of each side, because a full summary pair is thousands of
      characters and this sits inside §1. 「完整原文」 is one click away via each card's original PDF.
    * **identical sections are stated, not hidden.** A section whose text did not change is one row that says
      so — omitting it would make 「four sections compared」 look like 「everything changed」.
    * **no diff highlighting and no summary.** Marking which words changed is a judgement about salience, and
      the product has no basis for it. The reader sees two paragraphs; that is the deliverable.
    """
    if not mine or not theirs:
        return ""
    rows = []
    unchanged = 0
    for name in sorted(set(mine) & set(theirs)):
        a = " ".join(str(mine.get(name) or "").split())
        b = " ".join(str(theirs.get(name) or "").split())
        if not a or not b:
            continue
        if a == b:
            unchanged += 1
            continue
        rows.append(
            f'<tr><td class="nw"><code>{esc(name)}</code></td>'
            f'<td class="small">{esc(b[:320])}{"…" if len(b) > 320 else ""}</td>'
            f'<td class="small">{esc(a[:320])}{"…" if len(a) > 320 else ""}</td></tr>')
        if len(rows) >= 6:
            break
    if not rows and not unchanged:
        return ""
    head = ('<div class="small muted" style="margin-top:10px">同名字段的正文并排</div>'
            f'<p class="muted small">与 <b>{esc(parent)}</b> 的正文里<b>同名</b>的段落，各取前 320 字符并排。'
            '<b>这是摘录并排，不是我们总结的变化</b>——没有高亮差异、没有一句话结论，'
            '因为「哪句更重要」是判断，产品没有依据替读者做。完整原文见两张批文卡片上的原件 PDF。</p>')
    table = (f'<table><thead><tr><th>段</th><th>上一代 {esc(parent)}</th><th>这一代</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table>' if rows else "")
    note = (f'<p class="muted small">另有 <b>{unchanged}</b> 个同名段落的正文<b>完全相同</b>。</p>'
            if unchanged else "")
    return head + table + note


def _k_label(k_number: str, *, limit: int = 44) -> str:
    """`K123456` plus what the decision page says it is, when it says anything.

    Round 738. Measured 2026-12-10: the lineage blocks printed bare K numbers — 「声称前代 K052560、K100221」 —
    while `fda_510k_page` holds the device name and applicant for 44 of them (133 as the background run
    progresses). A K number identifies nothing to a reader; a device name identifies everything.

    Truncation is deliberate: some decision-page names list every model number (`REPLACE HA COATED IMPLANT,
    MODELS 35102, 35132, …`), and a lineage line is not the place for a 12-model list. The full name is on the
    device page's own §1 block for clearances that have one.
    """
    code = str(k_number or "").strip().upper()
    if not code:
        return ""
    # Round 269 (measured on /device?query=K213506): the lineage blocks printed **bare** K numbers —
    # 「声称前代 4 个：K150060、K172100…」— the audit counted 14 of them on that one page.
    # A reader who sees a K number must be able to open it; `/device?query=K…` is that record.
    link = f'<a href="/device?query={esc(code)}"><code>{esc(code)}</code></a>'
    record = _decision_page_record(code)
    if not record:
        return link
    name = str(record.get("device_name") or "").strip()
    applicant = str(record.get("applicant") or "").strip()
    if not name:
        return link
    shown = name if len(name) <= limit else name[:limit].rstrip() + "…"
    tail = f' · {esc(applicant[:26])}' if applicant else ""
    return f'{link} <span class="small">{esc(shown)}{tail}</span>'


def _stated_trial_block(k_number: str, summary: Any) -> str:
    """The trials the clearance text itself names — the strongest link in this product, and the rarest.

    Round 742. Measured 2026-12-10 over all 51,572 sidecars: **56 clearances (0.1 %) state an NCT number** in
    their own text, 74 distinct NCTs, and **4 of those trials are in our `trial` table**. That is a tiny
    coverage and the best evidence grade there is: no keyword match, no company-level approximation, no
    inference — the document says which trial it ran.

    Rendered as one line, not a section, because four devices do not justify a section. When the corpus grows
    the same line appears on more pages without another change.
    """
    import re as _re

    sections = getattr(summary, "sections", None) or {}
    if not sections:
        return ""
    body = " ".join(str(value or "") for value in sections.values())
    ncts = sorted(set(_re.findall(r"NCT\d{8}", body)))[:6]
    if not ncts:
        return ""
    import os as _os

    path = _os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        import sqlite3 as _sqlite3

        connection = _sqlite3.connect(path, timeout=30)
        try:
            placeholders = ",".join("?" for _ in ncts)
            rows = connection.execute(
                f"SELECT nct_id, title, lead_sponsor, status FROM trial WHERE nct_id IN ({placeholders})",
                ncts).fetchall()
        finally:
            connection.close()
    except Exception:  # noqa: BLE001
        rows = []
    found = {row[0]: row for row in rows}
    items = []
    for nct in ncts:
        row = found.get(nct)
        if row:
            title = str(row[1] or "")[:90]
            sponsor = str(row[2] or "")
            status = str(row[3] or "")
            items.append(f'<li><b>{esc(nct)}</b> 「{esc(title)}」'
                         f'<span class="muted small"> · {esc(sponsor)} · {esc(status)}</span></li>')
        else:
            items.append(f'<li><b>{esc(nct)}</b>'
                         f'<span class="muted small"> · 这个号我们库里没有对应试验</span></li>')
    return ('<div class="small">'
            '<b>这份批文正文自己写下的试验号</b>'
            '<span class="muted small">（批文自述，不是我们匹配的）</span>'
            f'<ul class="official">{"".join(items)}</ul></div>')


def _decision_page_record(k_number: str) -> dict[str, str] | None:
    """The decision-page row for this clearance, or None. Same table and same reader as the block above."""
    import os as _os

    key = str(k_number or "").strip().upper()
    if not key:
        return None
    path = _os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        import sqlite3 as _sqlite3

        connection = _sqlite3.connect(path, timeout=30)
        try:
            row = connection.execute(
                "SELECT device_name, applicant, product_code, regulation, summary_type, nct_numbers"
                " FROM fda_510k_page WHERE k_number = ?", (key,)).fetchone()
        finally:
            connection.close()
    except Exception:  # noqa: BLE001
        return None
    if not row:
        return None
    keys = ("device_name", "applicant", "product_code", "regulation", "summary_type", "nct_numbers")
    return {name: str(value or "") for name, value in zip(keys, row)}


def _decision_page_block(k_number: str) -> str:
    """Identity facts from the FDA decision page, for filings whose PDF carries no text.

    Round 736. Measured 2026-12-10: **1,123 corpus PDFs have no content stream at all** (round 729), and OCR on
    that cohort returns empty (round 729 again). The decision page is not empty — `pmn.cfm?ID=K081917` states
    the device name, applicant, product code, summary type and any NCT numbers, and a 100-sample measurement put
    the hit rate at 33 % (round 731).

    The source is named on the page because it is **not** the clearance PDF: a reader must not think these
    fields came from the document whose text we could not read. It also does not answer any parameter question —
    identity only.
    """
    import os as _os

    key = str(k_number or "").strip().upper()
    if not key:
        return ""
    path = _os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        import sqlite3 as _sqlite3

        connection = _sqlite3.connect(path, timeout=30)
        try:
            row = connection.execute(
                "SELECT device_name, applicant, product_code, regulation, summary_type, nct_numbers"
                " FROM fda_510k_page WHERE k_number = ?", (key,)).fetchone()
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - an absent table must not cost the card
        return ""
    if not row:
        return ""
    name, applicant, code, regulation, summary_type, ncts = row
    cells = [
        ("器械名", name),
        ("申请人", applicant),
        ("产品码", code),
        ("法规号", regulation),
        ("摘要类型", summary_type),
        ("临床试验", ncts),
    ]
    body = "".join(
        f'<tr><td class="nw muted small">{esc(label)}</td><td class="small">{esc(str(value or "—"))}</td></tr>'
        for label, value in cells)
    return ('<h3 id="s1-decision-page">FDA 决定页（不是批文 PDF）</h3>'
            '<p class="muted small">这份批文的 PDF <b>没有可读文字层</b>，所以上面那些原文段落拿不到。'
            '下面这些字段来自 <b>FDA 的 510(k) 决定页</b>——<b>不是从批文里抽的</b>，'
            '所以它只回答「这台器械是什么、谁做的、走哪条法规、有没有登记临床试验」，'
            '<b>不回答任何技术参数</b>。</p>'
            f'<table><tbody>{body}</tbody></table>')


def _generation_diff_block(number: str, summary: Any) -> str:
    """What changed between this clearance and the predecessor it names — or which of three gaps applies.

    Measured 2026-12-10: of 4,000 lineage edges, **256 have both documents on disk** and 46 yield parameters
    on both sides. So the common case is not 「nothing changed」, it is 「we do not hold one of the two texts」,
    and the block must say that instead of leaving an empty table.
    """
    import os as _os

    key = str(number or "").strip().upper()
    if not key or not getattr(summary, "sections", None):
        return ""
    path = _os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        from . import lineage
        from .documents import split_sections  # noqa: F401  (kept for parity with the corpus reader)
        from .specs import specs_from_sections

        connection = lineage.connect(path)
        try:
            parents = lineage.predecessors(connection, key)
        finally:
            connection.close()
    except Exception:  # noqa: BLE001
        return ""
    if not parents:
        return ""

    # 第 321 轮（PRODUCT-QA #574，P0）。实测两个来源混在一起被打成「声称前代」：
    #   corpus510k  3,967 行——有章节、有句子，读者能逐字核；
    #   nightly_json 50,551 行——来自 openFDA 索引，**section 是 'nightly'、evidence 全是空**。
    # 独立验收 Agent 报的 K213799 就是后者：它列出的 K043103 在正文里出现在接口语境，不是前代主张。
    # 一个没有句子可核的关联，不是一个"声称"。所以这里按来源分开，并把无证据的那些**降级表述**。
    claimed = [row for row in parents if str(row.get("source") or "") == "corpus510k"]
    indexed = [row for row in parents if str(row.get("source") or "") != "corpus510k"]

    here = specs_from_sections(key, summary.sections).to_dict()
    mine = int(here.get("count") or 0)
    cards = []
    # Round 731b. **`parents[:2]` hid the one predecessor whose text we hold.** Measured on `K100244`:
    # its three parents are K052560, K080512 and K100221, listed in that order; only K100221's sidecar is on
    # disk, so the only pair that could produce a diff was the one the slice removed.
    for row in claimed[:4]:
        parent = str(row.get("predicate_k") or "")
        evidence = str(row.get("evidence") or "").strip()
        cards.append(
            f'<li><b>{_k_label(parent)}</b>'
            + (f'<br><span class="muted small">「{esc(evidence[:140])}」</span>' if evidence else "")
            + "</li>")
    if claimed:
        lead = ('<p class="muted small">上一代取自这份批文正文自己写下的前代（每条附原文句子，可核对）：'
                + "".join(f"<ul class=\"official\">{c}</ul>" for c in cards))
    elif indexed:
        # 正文没点名前代，但索引里有：**这两件事不能混成一句**。
        lead = ('<p class="muted small">这份批文的正文里<b>没有</b>点名前代器械；'
                '下面这些是 openFDA 索引里与它关联的批文，<b>未在正文中逐字确认</b>，'
                '我们不把它们当作"它声称的前代"。')
    else:
        lead = '<p class="muted small">这份批文没有留下前代记录。'
    head = ('<h3 id="s1-diff">与上一代相比的技术变化</h3>'
            + lead
            + "这一栏只在<b>两代的正文都在我们手上</b>时才能给出参数差异——"
            "「没变化」与「我们没有它的正文」是两件事，下面按情况说。</p>")
    if mine == 0:
        return head + ('<p class="muted small"><b>这一代自己的正文里没有可比的带单位数值</b>，'
                       '所以两代无法按量对齐。不是「没有变化」。</p>')

    # Round 732. **The block explained the gap but never computed anything.** Measured after round 731: the
    # function `lineage.generation_diff` was written and unit-tested, and no page called it — so the sentence
    # 「本页只能确认这一代写了什么」 was true of the code, not of the data. Round 731's record called this
    # 「未验证」; the accurate word was 「未实现」.
    #
    # The predecessor's sidecar is read through `device_view._sidecar`, which already exists — not a new reader
    # (round 705's lesson: I rebuilt a table that already existed and was 13× thinner).
    corpus = _os.environ.get("MEDRADAR_CORPUS") or "/srv/medradar/intel/corpus510k"
    diff_rows: list[str] = []
    compared: list[str] = []
    their_total = 0
    their_sections: dict[str, str] = {}
    compared_parent = ""
    try:
        from . import lineage as _lineage
        from .device_view import _sidecar
        from .specs import specs_from_sections

        for row in parents[:4]:
            parent = str(row.get("predicate_k") or "")
            document = _sidecar(corpus, parent)
            if not document:
                continue
            theirs = specs_from_sections(parent, document.get("sections") or {}).to_dict()
            other = int(theirs.get("count") or 0)
            if not other:
                continue
            compared.append(parent)
            their_total += other
            if not their_sections:
                their_sections = document.get("sections") or {}
                compared_parent = parent
            delta = _lineage.generation_diff(theirs.get("by_quantity") or {},
                                             here.get("by_quantity") or {})
            for kind, label in (("changed", "变了"), ("new", "本代新增"), ("gone", "本代没有")):
                for item in delta.get(kind) or []:
                    diff_rows.append(
                        f'<tr><td class="nw">{esc(label)}</td>'
                        f'<td class="nw"><code>{esc(str(item.get("quantity")))}</code></td>'
                        f'<td class="small">{esc(str(item.get("value")))}</td></tr>')
    except Exception:  # noqa: BLE001 - a missing corpus must not cost the section
        compared, diff_rows = [], []

    if compared and diff_rows:
        return head + (
            f'<p class="muted small">与 <b>{"、".join(esc(c) for c in compared)}</b> 逐项对比'
            f'（这一代 {n(mine)} 条，上一代 {n(their_total)} 条）。'
            '「变了」是同一个量在两边都有但取值不同；「本代新增」是上一代没有这个量；'
            '「本代没有」是上一代有这个量而这一代没有。<b>这不是性能优劣的判断。</b></p>'
            '<table><thead><tr><th>类别</th><th>量</th><th>值</th></tr></thead>'
            f'<tbody>{"".join(diff_rows[:24])}</tbody></table>'
            + _text_side_by_side(getattr(summary, "sections", None) or {}, their_sections,
                                 compared_parent))
    if compared:
        return head + (f'<p class="muted small">读过 <b>{"、".join(esc(c) for c in compared)}</b> 的正文，'
                       '两代的带单位数值在「量」上没有可对齐的差别——'
                       '<b>这仍不等于「没有变化」</b>：两代可能改的是定性描述而不是参数。</p>')
    return head + ('<p class="muted small">这一代有 <b>'
                   f'{n(mine)}</b> 条参数；上面这些前代的正文不在已归档的侧车语料里，'
                   '所以差异算不出来。<b>本页只能确认这一代写了什么，不能确认变了什么——'
                   '这是「我们没有它的正文」，不是「没有变化」。</b></p>')


def _successors_block(k_number: str) -> str:
    """Which later clearances claim this one as their predecessor — the route, not the device.

    Round 722. The reverse direction was already queryable (`k510_lineage.predicate_k`) and the lineage
    hint mentioned it in passing, but only when the subject also had a predecessor of its own. A clearance
    that is itself a route's origin — `K211202` is claimed by eight later clearances — had no block at all.

    Coverage is stated because the negative is not absolute: `k510_lineage` describes 26,185 subjects from
    the nightly pass plus 2,556 from the sidecar corpus. 「没有后来者」 therefore means 「在没有这 26,185 份
    之外的正文里也没找到」 is unknown, and the block says which.
    """
    import os as _os

    key = str(k_number or "").strip().upper()
    if not key:
        return ""
    path = _os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        from . import lineage

        connection = lineage.connect(path)
        try:
            rows = lineage.successors(connection, key)
            total = int(lineage.coverage(connection).get("subjects") or 0)
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - a missing table must not cost the section
        return ""

    head = '<h3 id="s1-successors">这份批文后来被谁当作前代</h3>'
    scope = (f'<p class="muted small">这一栏查的是<b>反向</b>：谁在自己的等同性主张里引用了 '
             f'<code>{esc(key)}</code>。表里现在有 <b>{n(total)}</b> 份批文的正文——'
             '所以「没有」的意思是<b>在这 26,185 份之外也没找到是不能保证的</b>，不是「没人用过它」。</p>')
    if not rows:
        return (head + scope
                + '<p class="muted small">这 <b>26,185</b> 份里没有一份引用它作为前代。</p>')

    items = []
    for row in rows[:12]:
        subject = str(row.get("subject_k") or "")
        evidence = str(row.get("evidence") or "").strip()
        link = f'<a href="/device?query={esc(subject)}">{_k_label(subject)}</a>'
        quoted = (f'<br><span class="muted small">「{esc(evidence[:150])}」</span>'
                  if evidence else
                  '<span class="muted small">（夜间链，无原文句）</span>')
        items.append(f"<li>{link}{quoted}</li>")
    more = (f'<p class="muted small">另有 {len(rows) - 12} 份未列出。</p>'
            if len(rows) > 12 else "")
    return (head + scope
            + f'<p class="small"><b>{n(len(rows))}</b> 份批文把它当作前代：</p>'
            + f'<ul class="official">{"".join(items)}</ul>' + more)


def _ledger_lineage_state(k_number: str) -> tuple[str, str]:
    """The 17-question ledger's lineage row: (state, note), from `k510_lineage`, never asserted blind.

    Round 721. Three states, matching the card: edges / read-and-silent / never read. Returns ("", "") when
    the table cannot be opened, so the caller falls back to the older wording instead of inventing one.
    """
    import os as _os

    key = str(k_number or "").strip().upper()
    if not key:
        return ("", "")
    path = _os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        from . import lineage

        connection = lineage.connect(path)
        try:
            parents = lineage.predecessors(connection, key)
            children = lineage.successors(connection, key)
            scan = lineage.scanned(connection, key)
        finally:
            connection.close()
    except Exception:  # noqa: BLE001
        return ("", "")
    # 第 321 轮（#574）。这里原先把 `len(parents)` 一律写成「声称前代 N 个」，而 parents 里
    # 50,551 条来自 openFDA 索引（section='nightly'，无句子可核）。一个没有句子可核的关联，
    # 不是一份"声称"。分开算：claimed 才叫声称，indexed 只叫索引关联。
    claimed = [r for r in parents if str(r.get("source") or "") == "corpus510k"]
    indexed = [r for r in parents if str(r.get("source") or "") != "corpus510k"]
    if claimed or indexed or children:
        bits = []
        if claimed:
            _first_predicate = str(claimed[0].get("predicate_k") or "").strip().upper()
            _first_link = (f'<a href="/device?query={esc(_first_predicate)}">'
                           f'<code>{esc(_first_predicate)}</code></a>' if _first_predicate else "")
            bits.append(f"声称前代 {len(claimed)} 个（{_first_link} 等）")
        elif indexed:
            bits.append(f"正文没有点名前代；索引里有 {len(indexed)} 份关联批文，未在正文中逐字确认")
        if children:
            bits.append(f"{len(children)} 份批文把它当作前代")
        return ("有", "；".join(bits))
    if scan:
        return ("我们没取到",
                f"读过这份正文的 {int(scan.get('predicate_sections') or 0)} 个前代段落，没有可用的前代编号"
                "——正文写的是产品名而不是 K 号；不是「它没有前代」")
    return ("我们没取到",
            "这张表还没读到这一份——正文不在已归档的侧车语料里；不是「它没有声称前代」")


def _lineage_hint(number: str) -> str:
    """This clearance's place in a lineage — with the three states kept apart.

    Rounds 20 and 720. The lane existed but read `k510_lineage.json` and, on a miss, printed

        血缘：这份批文没有声称前代，也没有别的批文声称它是前代。

    That sentence is a **negative claim made without a query that could support it**: the table held
    3,967 edges from the sidecar corpus while the nightly pass holds 53,504, and `K263827` — whose own text
    says `510k# K262165` — matched neither. Absence of a row has three possible causes and only one of
    them is 「it claimed nothing」:

    1. edges exist                       → show them, with the sentence where we have one
    2. `k510_lineage_scan` has the row   → we read this text; it named no usable predecessor
    3. neither                           → we have not read this document at all, and the page says so
    """
    import os as _os

    key = str(number or "").strip().upper()
    if not key:
        return ""
    path = _os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        from . import lineage

        connection = lineage.connect(path)
        try:
            parents = lineage.predecessors(connection, key)
            children = lineage.successors(connection, key)
            scan = lineage.scanned(connection, key)
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - an unreadable table must not cost the card
        return ""

    link = f'<a href="/lineage?q={esc(quote(key))}">在器械血缘里细看</a>'

    claimed = [r for r in parents if str(r.get("source") or "") == "corpus510k"]
    indexed = [r for r in parents if str(r.get("source") or "") != "corpus510k"]
    if claimed or indexed or children:
        bits = []
        if claimed:
            shown = []
            for row in claimed[:4]:
                _predicate = str(row.get("predicate_k") or "").strip().upper()
                # Round 269: 前代/后继 里的 K 号必须能点开，否则读者看见号却到不了记录。
                code = (f'<a href="/device?query={esc(_predicate)}"><code>{esc(_predicate)}</code></a>'
                        if _predicate else "")
                source = str(row.get("source") or "")
                shown.append(code + ("" if row.get("evidence") else
                                     f'<span class="muted small">（{esc(source)}，无原文句）</span>'))
            more = f' 等 {len(claimed)} 个' if len(claimed) > 4 else ""
            bits.append(f'声称前代 {len(claimed)} 个：{"、".join(shown)}{more}')
        elif indexed:
            bits.append(f'正文没有点名前代；索引里有 {len(indexed)} 份关联批文，未在正文中逐字确认')
        if children:
            bits.append(f'有 {len(children)} 份批文把它当作前代'
                        f'（如 <a href="/device?query={esc(str(children[0].get("subject_k")))}">'
                        f'<code>{esc(str(children[0].get("subject_k")))}</code></a>）')
        evidence = next((row.get("evidence") for row in parents if row.get("evidence")), "")
        quoted = (f'<br><span class="muted small">原文：「{esc(evidence[:180])}」</span>'
                  if evidence else "")
        return (f'<p class="small muted">血缘：{"；".join(bits)}。{link}'
                f'（申请人对 FDA 的等同性主张，不等于所有权。）{quoted}</p>')

    if scan:
        return (f'<p class="small muted">血缘：我们读过这份正文的 '
                f'<b>{int(scan.get("predicate_sections") or 0)}</b> 个前代段落，'
                f'<b>没有可用的前代编号</b>——正文没写，或写的是产品名而不是 K 号。'
                f'这不是「它没有前代」，是「这份文件里没有可抽的编号」。{link}</p>')

    return ('<p class="small muted">血缘：<b>这张表还没读到这一份</b>——'
            '它的正文不在已归档的 51,320 份 510(k) 侧车语料里，所以前代链查不出来。'
            '<b>这不等于「它没有声称前代」</b>，是我们还没有它的正文。'
            f'{link}</p>')


#: Process-level cache of `pdf_link_check`, refreshed every ten minutes. One read per page render would
#: put a 5,000-row scan behind every clearance card; zero reads would make the tool pointless.
_PDF_LINK_CACHE: dict[str, Any] = {"at": 0.0, "index": {}}


def _pdf_link_record(k_number: str) -> dict[str, Any] | None:
    """The recorded probe for this K number, or None when nobody has asked the host yet."""
    import os as _os
    import time as _time

    value = str(k_number or "").strip().upper()
    if not value:
        return None
    now = _time.time()
    if now - float(_PDF_LINK_CACHE.get("at") or 0.0) > 600:
        path = (_os.environ.get("MEDRADAR_REFERENCE_DB")
                or "/srv/medradar/reference_slim.db")
        try:
            from . import fda_documents

            connection = fda_documents.connect(path)
            try:
                _PDF_LINK_CACHE["index"] = fda_documents.link_index(connection)
            finally:
                connection.close()
        except Exception:  # noqa: BLE001 - an unreadable cache must not cost the page
            _PDF_LINK_CACHE["index"] = {}
        _PDF_LINK_CACHE["at"] = now
    return (_PDF_LINK_CACHE.get("index") or {}).get(value)


def _section_coverage_note(summary: Any) -> str:
    """Say how much of the document the section table actually covers.

    Round 719. **The 章节构成 table read like an outline of the whole document and covered 57 % of it.**
    Measured 2026-12-10 on the sidecars: `K263827` has 16,974 characters and seven sections summing to
    9,655 — **7,319 characters (43 %) sit outside every heading**, because `split_sections()` keeps only
    text under headings it recognised. `K100037` covers 96 %; the share varies by document.

    Two honest options existed: invent offsets by summing section lengths — which would put a reader at the
    wrong place in the PDF and is exactly the substitution this project forbids — or state what the table
    covers. This is the second. A reader who wants the missing 43 % can open the file, which the card links.
    """
    sections = getattr(summary, "sections", None) or {}
    total = int(getattr(summary, "text_chars", 0) or 0)
    if not sections or total <= 0:
        return ""
    covered = sum(len(value) for value in sections.values())
    share = covered / total if total else 0.0
    if share >= 0.98:
        return ('<p class="muted small">这张表覆盖全文 '
                f'{covered:,} / {total:,} 字符（{share:.0%}）。</p>')
    return ('<p class="muted small">这张表<b>只覆盖全文的一部分</b>：'
            f'{covered:,} / {total:,} 字符（<b>{share:.0%}</b>）。'
            f'剩下 <b>{total - covered:,}</b> 字符在标题之外（前言、表格、页脚），'
            '分段器只保留它认得的标题下面的正文——<b>那些内容没有丢，只是没有段名</b>，'
            '在原件 PDF 里都能读到。</p>')


def _original_pdf_link(k_number: Any, *, label: str = "原件 PDF") -> str:
    """Link to the FDA file this page's text was extracted from, **and say whether it was checked**.

    Round 717 shipped the link. Round 718 adds the answer to 「点之前它到底在不在」, because a 24-sample
    measured on the same day resolved only 91 % of the time: one link in eleven was dead, and the reader
    discovered that by clicking. `tools/verify_pdf_urls.py` records the real status per K number, and
    this function renders four distinct states — never collapsing them into one blue link:

    | recorded | rendered |
    | --- | --- |
    | 200 and a PDF | 原件 PDF · 已核 N KB |
    | 404 / 410 | 原件不在 FDA 公开目录（已查，HTTP 404）— **no link at all** |
    | other code | 原件核验失败（HTTP n，不等于不存在）— no link |
    | 0 or absent | 原件 PDF（未核验）— link stays, but labelled |

    `http_status = 0` means the request failed (DNS, timeout, TLS). That is not a 404 and must never be
    rendered as 「不存在」: 「查不到就说查不到并说清卡在哪」 cuts both ways.
    """
    value = str(k_number or "").strip().upper()
    if not value.startswith("K"):
        return ""
    try:
        from .documents import derive_510k_pdf_url

        url = derive_510k_pdf_url(value)
    except Exception:  # noqa: BLE001
        return ""
    if not url:
        return ""

    record = _pdf_link_record(value)
    status = int(record.get("http_status") or 0) if record else None

    if status in (404, 410):
        return ('<span class="muted small">原件不在 FDA 公开目录'
                f'（已查，HTTP {status}）</span>')
    if status is not None and status != 200:
        detail = f"HTTP {status}" if status else "请求失败（不是 404）"
        return f'<span class="muted small">原件核验失败（{detail}）</span>'

    if status == 200:
        size = record.get("content_bytes") if record else None
        tail = (f' · 已核 {int(size) // 1024} KB' if size else " · 已核")
        return (f'<a class="pdf-link" href="{esc(url)}" rel="noreferrer noopener" target="_blank"'
                f' title="FDA 公开文件，已核验可打开">{esc(label)}</a>'
                f'<span class="muted small">{tail}</span>')

    return (f'<a class="pdf-link" href="{esc(url)}" rel="noreferrer noopener" target="_blank"'
            f' title="按 K 号推导的地址，尚未核验">{esc(label)}（未核验）</a>')


def _rejected_block(specs: Any) -> str:
    """The values this extractor threw away, why, and what the count does not cover.

    Round 727. The page printed 「丢弃 7 条物理上不可能的数值」 and nothing else, so a reader could not see
    which seven, nor check whether the rule that removed them was right.

    Round 360. **The two filters that are NOT counted (clinical statistics, boilerplate) used to be a bare
    `continue`.** K262971 lost three real device volumes that way (2/10/6 mL in a BD Vacutainer wording
    that mentioned patients) and nobody could see it from the page: rejected=0. They are now counted and
    listed separately (`excluded_statistics_boilerplate` / `excluded_examples`), never mixed into
    `rejected_implausible`, so the 「因不可能而丢弃」 count keeps its meaning.
    """
    specs = specs or {}
    examples = specs.get("rejected_examples") or []
    excluded = specs.get("excluded_examples") or []
    excluded_n = int(specs.get("excluded_statistics_boilerplate") or 0)
    unreadable = specs.get("unreadable_examples") or []
    unreadable_n = int(specs.get("excluded_unreadable") or 0)
    note = ('<p class="muted small">这个数字<b>只覆盖两类</b>：物理上不可能的数值，以及没有限定语的裸百分比。'
            '<b>样板文（页码、OMB 声明）、临床统计与乱码/编码损坏条款被排除时不计入此数</b>，单独计数并列在下面'
            '——所以它是「因不可能而丢弃」的条数，不是「所有被排除」的条数。</p>')
    parts: list[str] = [note]
    head = '<table><thead><tr><th>值</th><th>为什么</th><th>原句</th></tr></thead><tbody>%s</tbody></table>'
    if examples:
        rows = "".join(
            f'<tr><td class="nw"><code>{esc(str(item.get("value")))} {esc(str(item.get("unit")))}</code></td>'
            f'<td class="small">{esc(str(item.get("why")))}</td>'
            f'<td class="small muted">{esc(str(item.get("sentence")))[:180]}</td></tr>'
            for item in examples[:8])
        parts.append('<div class="small muted">被丢掉的数值（逐条）</div>' + (head % rows))
    if excluded_n or excluded:
        erows = "".join(
            f'<tr><td class="nw"><code>{esc(str(item.get("value")))} {esc(str(item.get("unit")))}</code></td>'
            f'<td class="small">{esc(str(item.get("why")))}</td>'
            f'<td class="small muted">{esc(str(item.get("sentence")))[:180]}</td></tr>'
            for item in excluded[:8])
        parts.append(f'<div class="small muted">因临床统计 / 样板文被排除：<b>{excluded_n}</b> 条'
                     f'（样例 {min(len(excluded), 8)} 条）</div>' + (head % erows if erows else ""))
    if unreadable_n or unreadable:
        urows = "".join(
            f'<tr><td class="nw"><code>{esc(str(item.get("value")))} {esc(str(item.get("unit")))}</code></td>'
            f'<td class="small">{esc(str(item.get("why")))}</td>'
            f'<td class="small muted">{esc(str(item.get("sentence")))[:180]}</td></tr>'
            for item in unreadable[:8])
        parts.append(f'<div class="small muted">因原句乱码 / 编码损坏被排除：<b>{unreadable_n}</b> 条'
                     f'（样例 {min(len(unreadable), 8)} 条；这些不是已确认的规格）</div>'
                     + (head % urows if urows else ""))
    return "".join(parts)


def _clearance_block(number: str, summary: Any, specs: Mapping[str, Any] | None,
                     materials: Mapping[str, Any] | None = None) -> str:
    if summary is None:
        return ""
    if summary.gap:
        # Round 611b. **The date belongs on the gap branch too, and that is the branch most readers hit.**
        #
        # Measured 2026-12-10 on `/device?query=K101791`: the first version of this round added the decision date
        # only to the fully-split card at the bottom of this function, so this page — a 20,077-character summary
        # whose headings our splitter could not find, i.e. exactly the page that has the least to offer — showed
        # just the bare number. 「We could not split this」 must not also mean 「we know nothing about it」: the
        # index knows the approval date, the FDA device name and the applicant regardless of what the splitter did.
        head = esc(number)
        extras = [f'批准 {esc(summary.decision_date)}'] if getattr(summary, 'decision_date', None) else []
        if getattr(summary, 'index_device_name', None):
            extras.append(esc(summary.index_device_name))
        if getattr(summary, 'index_applicant', None):
            extras.append(esc(summary.index_applicant))
        # Round 652. FDA's decision code and how long the review took, both from the same index that supplied
        # the approval date. `SN` (substantially **not** equivalent) is the most useful row on the page for a
        # competitor study: it says this route was tried and refused. Measured 2026-12-10 over 129,462 rows:
        # SESE 126,486 · SN 991 · SESK 499 · DENG 495 · SESU 434 · SEKD 252 · ST 226 · SESD 34 · SESP 30 · PT 14.
        #
        # Appended **after** `extras` is assigned above — the first version put this above the assignment and the
        # list was rebuilt, silently dropping both values.
        _codes = {"SESE": "实质等同", "SESK": "实质等同（特殊控制）", "SESU": "实质等同（器械未在美国上市）",
                  "SEKD": "实质等同（器械已销毁）", "SESD": "实质等同（器械已停产）", "SESP": "实质等同（儿科）",
                  "SN": "实质不等（被拒）", "DENG": "不批准", "ST": "转 PMA", "PT": "暂批"}
        _code = str(getattr(summary, "decision_code", "") or "").strip().upper()
        if _code:
            extras.append(f'<b>{esc(_codes.get(_code, _code))}</b>')
        _recv = str(getattr(summary, "date_received", "") or "")[:10]
        _dec = str(getattr(summary, "decision_date", "") or "")[:10]
        if _recv and _dec:
            try:
                _days = (_date_dt.date.fromisoformat(_dec) - _date_dt.date.fromisoformat(_recv)).days
            except ValueError:
                _days = None
            if _days is not None and _days >= 0:
                extras.append(f'受理 {esc(_recv)}（{_days} 天）')
        tail = f' <span class="muted small">· {" · ".join(extras)}</span>' if extras else ''
        # Round 717b. **The gap branch is the one most readers hit, and it was the branch without the
        # link.** Its own comment above says the date belongs here too; the origin file belongs here for
        # the same reason: 「we could not split this」 must not also mean 「you cannot check it」.
        return (f'<div class="card"><h4>{head}{tail} {_original_pdf_link(number)}</h4>'
                + gap_note(summary.gap) + _decision_page_block(number) + _stated_trial_block(number, summary) + "</div>")
    sections = summary.sections or {}
    rows = "".join(
        f'<tr><td class="num">{n(len(text))}</td><td>{esc(name)}</td></tr>'
        for name, text in sections.items())
    details = "".join(
        f"<details><summary>{esc(name)} · {n(len(text))} 字符</summary>"
        f"<pre>{esc(text)}</pre></details>"
        for name, text in list(sections.items())[:8])
    spec_html = ""
    # Round 661. Question 7 — 材料与工艺 — quoted, not tabulated. A summary says 「fabricated from efrofilcon A,
    # which in the dry state may be machined and polished」; turning that into 「材料 = efrofilcon A」 would be a
    # BOM claim the document does not make, and 「含硅」 from 「silicone hydrogel」 looks like a field value.
    # So each row is the manufacturer's own clause plus the term that matched. 11,379 of 45,929 summaries have
    # one (24 %); the rest stay silent and the page says nothing rather than guessing from the device category.
    materials_html = ""
    # Round 726. **Component words, computed here from the sections this card already holds.**
    #
    # `materials.py` gained `components_from_sections` (same shape, same table, different vocabulary) rather
    # than a new module: a reader comparing 「材料」 and 「部件」 should not meet two layouts. It is computed
    # inline so the timeline needs no new field — the sections are already on `summary`.
    components_html = ""
    try:
        if getattr(summary, "sections", None):
            from .materials import components_from_sections

            found = components_from_sections(number, summary.sections)
            if found.mentions:
                rows = "".join(
                    f'<tr><td class="nw"><code>{esc(str(m.term))}</code></td>'
                    f'<td class="muted small">{esc(str(m.section))}</td>'
                    f'<td class="small">{esc(str(m.sentence))}</td></tr>'
                    for m in found.mentions[:12])
                components_html = (
                    '<div class="small muted" id="s1-components">关键部件（原文里出现的词）</div>'
                    '<p class="muted small">下面是摘要里<b>确实出现过</b>的部件词，每个词配它所在的原句。'
                    '<b>这不是物料清单（BOM）</b>：公开摘要不列 BOM，两个词在同句出现不代表它们属于同一装配，'
                    '出现在前代对比里的词也可能指前代而不是这台。词是我们用来定位的，句子是厂家的。</p>'
                    '<table><thead><tr><th>词</th><th>段</th><th>原句</th></tr></thead>'
                    f'<tbody>{rows}</tbody></table>')
    except Exception:  # noqa: BLE001 - a component word must never cost the card
        components_html = ""
    if materials:
        mentions = materials.get("mentions") or []
        mats = [m for m in mentions if m.get("kind") == "material"]
        procs = [m for m in mentions if m.get("kind") == "process"]
        if mentions:
            def _mention_rows(items):
                return "".join(
                    f'<tr><td class="nw"><code>{esc(str(m.get("term")))}</code></td>'
                    f'<td class="small">{esc(str(m.get("sentence")))}</td></tr>'
                    for m in items[:10])
            mats_rows = _mention_rows(mats)
            proc_rows = _mention_rows(procs)
            materials_html = (
                '<div class="small muted" id="s1-materials">材料与工艺（原文摘录）</div>'
                '<p class="muted small">下面是厂家在摘要里自己写的句子，'
                '<b>「词」那一列是我们用来定位它的</b>，不是我们归纳出的成分表。'
                '公开摘要不写内部设计、BOM 或工艺参数，看到什么就引什么。</p>'
                + (f'<table><thead><tr><th>词</th><th>原句</th></tr></thead><tbody>{mats_rows}</tbody></table>'
                   if mats_rows else '')
                + (f'<div class="small muted">加工方式</div>'
                   f'<table><thead><tr><th>词</th><th>原句</th></tr></thead><tbody>{proc_rows}</tbody></table>'
                   if proc_rows else ''))
    if specs:
        by_qty = specs.get("by_quantity") or {}
        if by_qty:
            # Round 724. **Grouped by 量 already, but the grouping hid most of the data.**
            #
            # Measured 2026-12-10 on `K231029`: 337 extracted parameters, five quantities, and the page showed
            # six values per quantity across eight quantities — five numbers on screen. `by_quantity` was
            # itself capped at 20 per group in `specs.py`, so 282 values never reached any renderer.
            #
            # Now every quantity is listed with its real count and its share, values up to 12 per group, and
            # the remainder is stated. Each value keeps its own source sentence in a `title`, because a number
            # without the clause it came from cannot be checked (round 720's lesson in the lineage table).
            total = int(specs.get("count") or 0)
            # Round 725. **Split the total by where each value came from, because they are not the same thing.**
            #
            # `K231029` measured 2026-12-10: 337 values, of which concentration 189 and time 133 both came from
            # `intended_use` — dosing instructions. Only the values from `device_description` /
            # `performance_data` / `bench_testing` describe the device. Adding the two kinds into one number
            # under one heading is 同类参数包装成目标参数, so the heading states both counts.
            # Round 725b. **indications is a mixed section and must not be classified automatically.**
            #
            # Measured after the first deploy: K203293 reported 「器械规格 0 条 / 用法与剂量 6 条」 because its
            # length values came from indications, which the first version counted as usage. But indications
            # also states device geometry ("vessels 2-10 mm"). Only intended_use unambiguously means dosing, so
            # only it is separated; anything else is counted as specification and the reader can see its section.
            _USAGE_SECTIONS = ("intended_use",)
            spec_n = sum(1 for items in by_qty.values() for item in items
                         if str(item.get("section") or "") not in _USAGE_SECTIONS)
            usage_n = total - spec_n
            # 第 352 轮（创始人指令 CONVERGENCE-001 §五.C）：**每条值必须能看出值、单位、
            # 章节和原文句**——原来 12 条值只有悬停 title 里才有原文，且看不出这条来自哪一节。
            def _spec_item(item: dict[str, Any]) -> str:
                _sec = str(item.get("section") or "")
                _sent = str(item.get("sentence") or "")
                _val = esc(str(item.get("value") or "") + " " + str(item.get("unit") or ""))
                # 第 354 轮（Dot #571）：数值在章节正文里的字符位置（0 起）。页面「原文」区把章节全文
                # 放在 <pre> 里，读者能据此直接找到那一处，而不只是靠段名在 PDF 里搜。
                _off = item.get("offset")
                _pos = (f' <span class="muted small">· {esc(_sec)} 正文第 {int(_off)} 字符</span>'
                        if isinstance(_off, int) else "")
                # 第 355 轮（Dot #571）：原文里紧跟数值的型号代码（同句出现，不是已确认适用）。
                _hint = str(item.get("catalog_hint") or "")
                _hint_html = (f' <span class="muted small" title="原文中紧挨着这个数值出现的型号代码，按原文次序，不是已确认的适用性结论">· 紧邻型号 {esc(_hint)}</span>'
                              if _hint else "")
                return (f'<li><b>{_val}</b>'
                        + (f' <code class="small">{esc(_sec)}</code>' if _sec else "")
                        + _pos
                        + (f'<br><span class="small">{esc(_sent)}</span>' if _sent else "")
                        + _hint_html
                        + '</li>')
            
            rows = []
            for quantity, items in sorted(by_qty.items(), key=lambda kv: -len(kv[1])):
                shown = items[:12]
                values = ('<ul class="spec-list" style="margin:0;padding-left:1.2em">'
                          + "".join(_spec_item(i) for i in shown) + '</ul>')
                rest = ""
                if len(items) > len(shown):
                    # 第 352 轮：原来只写「另有 N 条」没有入口；这里把剩下的放进 <details>，
                    # 最多展开到 60 条（数据层每组最多 600 条，页面不一次全铺）。
                    rest = ('<details><summary class="muted small">另有 %d 条</summary>'
                            '<ul class="spec-list" style="margin:0;padding-left:1.2em">%s</ul></details>'
                            % (len(items) - len(shown),
                               "".join(_spec_item(i) for i in items[12:60])))
                share = f"{len(items) / total:.0%}" if total else ""
                rows.append(
                    f'<tr><td class="nw">{esc(quantity)}</td>'
                    f'<td class="num">{n(len(items))}</td>'
                    f'<td class="muted small">{share}</td>'
                    f'<td>{values}{rest}</td></tr>')
            spec_rows = "".join(rows)
            sections = [str(s) for s in (specs.get("document_sections") or [])]
            where = ("　提取自：" + "、".join(f"<code>{esc(s)}</code>" for s in sections)
                     if sections else "")
            # Round 724b. **337 values, and 94 % of them are dosing concentrations from intended_use.**
            #
            # Measured 2026-12-10 on K231029: concentration 189 (56 %) + time 133 (39 %), both taken from
            # intended_use, which describes how the product is used — "25 mg/mL for 240 min" is an
            # instruction, not a device specification. Presenting the total under 「厂家自己写的规格」 would be
            # the same substitution the founder forbids (同类参数包装成目标参数), so the block says where the
            # numbers came from and what that section means.
            if "intended_use" in sections:
                where += ('<br><b>注意</b>：其中来自 <code>intended_use</code> 的数值是<b>用法与剂量</b>'
                          '（如「25 mg/mL，240 分钟」），<b>不是器械本身的规格</b>；'
                          '只有来自 <code>device_description</code> / <code>performance_data</code> 的才是。'
                          '两者不能相加当作「技术参数数量」。')
            spec_html = (
                '<h3 id="s1-specs">厂家自己写的规格</h3>'
                '<p class="muted small">从 510(k) 正文提取，不是第三方测得。'
                f'本次提取 <b>{n(total)}</b> 条，其中<b>器械规格 {n(spec_n)} 条</b>'
                f'、<b>用法与剂量 {n(usage_n)} 条</b>，'
                f'丢弃 <b>{n(specs.get("rejected_implausible"))}</b> 条物理上不可能的数值。'
                f'按<b>量</b>归组，每组给出条数与占比；鼠标停在数值上可以看到它的原文句。{where}</p>'
                '<table><thead><tr><th>量</th><th>条数</th><th>占比</th><th>数值（至多 12 条）</th></tr></thead>'
                f"<tbody>{spec_rows}</tbody></table>"
                + _rejected_block(specs))
        elif int(specs.get("excluded_unreadable") or 0):
            spec_html = (
                '<h3 id="s1-specs">技术参数核查</h3>'
                '<p class="muted small">本次提取<b>没有</b>保留可展示为已确认规格的参数。'
                '下面列出被扣留的数字命中和原因；<b>这些不是已确认的规格</b>，'
                '也不代表厂家没有写明技术参数。</p>'
                + _rejected_block(specs))
    return f"""
<div class="card">
  <h4>{esc(number)} <span class="muted small">· {esc(summary.text_source or '文本')}
  · {n(summary.text_chars)} 字符{
    f' · 批准 {esc(summary.decision_date)}' if getattr(summary, 'decision_date', None) else ''
  }{_decision_note(summary)}</span>
  {_original_pdf_link(number)}</h4>
  {_lineage_hint(number)}
  {_stated_trial_block(number, summary)}
  {_shifted_text_note(summary)}
  <div class="small muted">章节构成</div>
  <table><thead><tr><th>字符</th><th>章节</th></tr></thead><tbody>{rows}</tbody></table>
  {_section_coverage_note(summary)}
  {spec_html}
  {materials_html}
  {components_html}
  <h3 id="s1-text">原文</h3>
  {_original_pdf_link(number, label="原件 PDF（按段名在这一份里搜）")}
  <p class="muted small">下面每段是<b>厂家原文摘录</b>，不是我们的转述。分段器不保存字符偏移，
  所以这里<b>不给区间</b>——用段名在打开的 PDF 里搜。上方 A 级段落给了精确区间，因为它读的是
  存了偏移的那张表（<code>fda_document_section</code>）。</p>
  {details or '<p class="muted small">没有可读章节。</p>'}
</div>"""


def _decision_note(summary: Any) -> str:
    """Round 652. FDA's decision code and the receipt-to-decision interval, for the fully-split card.

    The gap branch got these first; a device whose summary *did* split is the common case, so leaving them out of
    this branch would have shown the two most decision-relevant facts only on the pages that failed to parse.

    `SN` (substantially **not** equivalent) is the most useful row for a competitor study — it says the route was
    tried and refused. Measured 2026-12-10 over the 129,462-row index: SESE 126,486 · SN 991 · SESK 499 ·
    DENG 495 · SESU 434 · SEKD 252 · ST 226 · SESD 34 · SESP 30 · PT 14.
    """
    codes = {"SESE": "实质等同", "SESK": "实质等同（特殊控制）", "SESU": "实质等同（器械未在美国上市）",
             "SEKD": "实质等同（器械已销毁）", "SESD": "实质等同（器械已停产）", "SESP": "实质等同（儿科）",
             "SN": "实质不等（被拒）", "DENG": "不批准", "ST": "转 PMA", "PT": "暂批"}
    parts: list[str] = []
    code = str(getattr(summary, "decision_code", "") or "").strip().upper()
    if code:
        parts.append(f'<b>{esc(codes.get(code, code))}</b>')
    received = str(getattr(summary, "date_received", "") or "")[:10]
    decided = str(getattr(summary, "decision_date", "") or "")[:10]
    if received and decided:
        try:
            days = (_date_dt.date.fromisoformat(decided) - _date_dt.date.fromisoformat(received)).days
        except ValueError:
            days = None
        if days is not None and days >= 0:
            parts.append(f'受理 {esc(received)}（{days} 天）')
    return ("".join(f' · {part}' for part in parts))


def _shifted_text_note(summary: Any) -> str:
    """Round 626. 这段正文是从错乱的字体编码里恢复出来的，而数字恢复不了。

    Measured 2026-12-10 on 510k_summary_K263827.txt: after the FDA cover letter every letter was shifted by
    exactly +29 in ASCII (6+29=S, W+29=	), which is reversible — the device description came back
    intact. **The digits did not**: they were drawn with a different font whose mapping is lost rather than
    shifted, so Mississauga, Ontario L4W5P6 reads Mississauga Ontario LW.

    A reader who is not told will read that as the manufacturer's typo, or worse, as a real address. The
    sentence names what came back and what did not, and points at the archived original.
    """
    if not getattr(summary, "text_was_shifted", False):
        return ""
    return ('<p class="small muted">这段正文是从错乱的字体编码里恢复出来的：字母、空格和标点回来了，'
            '<b>数字没有</b>——这些文件里数字用的是另一套字体，映射是丢失而不是移位。'
            '所以下面原文里的 <code>CFR Part</code> 后面本该有编号、邮编只剩字母。'
            '需要准确数值时，请对照归档的原件。</p>')


def _specialty_zh(specialty: str) -> str:
    """FDA 的医学专科英文名 → 中文名，找不到返回空串。

    2026-12-14。读者反馈「第一页一上来全英文」：外壳是中文，但**内容全是英文原文**，其中「Orthopedic」
    「Cardiovascular」这类分类词是**可以不改原文就补上中文的**——它们是固定的枚举，不是任意文本。
    反向用 `aliases.SPECIALTY_ALIASES`（那张表本来就是 中文→英文），不新增一份数据。
    """
    try:
        from .aliases import SPECIALTY_ALIASES

        wanted = str(specialty or "").strip().lower()
        if not wanted:
            return ""
        for chinese, english in SPECIALTY_ALIASES:
            if str(english or "").strip().lower() == wanted:
                return str(chinese or "")
    except Exception:  # noqa: BLE001 - a missing table is not a reason to fail the page
        return ""
    return ""


def _area_name_html(name: str) -> str:
    """专科名 → 「骨科（Orthopedic）」；查不到中文就原样。2026-12-14：`/areas` 的表与判决句此前全是英文。"""
    text = str(name or "")
    zh = _specialty_zh(text)
    return f"{esc(zh)}（{esc(text)}）" if zh else esc(text)


def _area_line(timeline: Any) -> str:
    """One sentence saying what kind of device this is, in FDA's own classification.

    Every other section describes what happened to the device. This one says what it is, which a
    reader needs first and which the page did not have.
    """
    areas = getattr(timeline, "areas", None) or {}
    if not areas:
        return ""
    parts = []
    seen: set[str] = set()
    for code, meta in areas.items():
        specialty = str(meta.get("medical_specialty") or "").strip() or "未分类"
        name = str(meta.get("device_name") or "").strip()
        regulation = str(meta.get("regulation_number") or "").strip()
        detail = " · ".join(piece for piece in (name, ("21 CFR " + regulation) if regulation else "")
                            if piece)
        zh = _specialty_zh(specialty)
        shown = f'{esc(zh)}（{esc(specialty)}）' if zh else esc(specialty)
        label = f'<a href="/area?name={esc(specialty)}">{shown}</a>'
        if name:
            label += f'<span class="muted small"> · {esc(detail)}</span>'
        if specialty in seen:
            label += f'<span class="muted small">（{esc(code)}）</span>'
        seen.add(specialty)
        parts.append(f'<li>{label}</li>')
    return ('<p class="small"><b>器械类别（FDA 产品码分类）：</b></p>'
            f'<ul class="small" style="margin:4px 0 0 18px">{"".join(parts)}</ul>')


def _patent_card(history: Any) -> str:
    """One card per patent source. Round 617: there are two, and the reader needs both numbers.

    Before this the European answer was attached to the US answer as a `european` field and nothing rendered
    it, so `Alcon Inc.` showed 「N 件 · 受让人」and its single European publication stayed invisible. A card
    per source keeps the counts apart: a number that adds a granted US patent to a European application
    describes neither.
    """
    if getattr(history, "method", "") == "epo_publication_server":
        whose = f'申请人「{esc(history.organization)}」'
        head = f'{n(history.patents)} 件 · {whose}'
        note = "欧洲公开"
    else:
        whose = f'受让人「{esc(history.organization)}」'
        head = f'{n(history.patents)} 件 · {whose}'
        note = ""
    rows = "".join(
        f'<tr><td>{esc(item.get("patent_date") or "—")}</td>'
        f'<td>{_first_party_link("patent", item.get("patent_id") or "")}</td>'
        f'<td>{esc((item.get("title") or "")[:90])}</td></tr>'
        for item in (history.recent or [])[:8])
    tag = f'<span class="muted small">· {esc(note)}</span> ' if note else ""
    return (f'<div class="card"><h4>{tag}{head}</h4>'
            '<table><thead><tr><th>公开日</th><th>公开号</th><th>标题</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


def _patent_tier_line() -> str:
    """Round 729. **State which level of evidence a patent list actually is, before any count.**

    Measured 2026-12-10 (kept in `docs/radar/DELIVERY_20.md`):

    | level | what it is | size | verdict |
    | --- | --- | --- | --- |
    | C1 company assignee | the patent's assignee is this device's maker | 271 assignees / 991 patents | possible, but it says 「this company holds these」, **not** 「they cover this device」 |
    | C2 title text hit | a product name inside a patent title | 151 candidates, all extraction debris (`s and`, `or system`) | impossible: `bulk_patent` has titles only, no abstracts |
    | D practised by the product | the patent is used in this device | 0 | unprovable from public data — 「无法证实」, not 「没有」 |

    A bare 「N 件专利」 lets the reader assume D. This line sits in front of the count so the number cannot be
    read as the stronger claim.
    """
    return ('<b>级别</b>：C1 <b>公司级受让人匹配</b>——这些专利属于这家公司，'
            '<b>不说明它们覆盖这台器械</b>。'
            '专利标题里出现产品名的那一档（C2）我们的语料做不到（只有标题、无摘要）；'
            '「专利实际应用于这台产品」（D）在公开资料里<b>无法证实</b>——'
            '这是「无法证实」，不是「没有」。')


def _patent_source_line(patents: Any) -> str:
    """Where the patent count came from. Round 616: two sources now, and they mean different things.

    Measured 2026-12-10. `bulk_patent` is a US registry sample keyed by the assignee string on a granted
    patent — 991 rows, title only. The EPO Publication Server rows are publications keyed by the applicant
    **as printed**, with IPC, claim count and figure count, and they include applications (A1) as well as
    grants (B1). 「12 件专利」 means something different in each case, and an unlabelled count lets the
    reader assume the stronger meaning.
    """
    if getattr(patents, "method", "") == "epo_publication_server":
        return ("来源：欧洲专利公布服务器（EPO Publication Server），按公布文本上的申请人匹配。"
                "含申请公布（A1）与授权（B1）两类，所以「已公开」不等于「已授权」。")
    # Round 617. When both sources answered there are two cards below, and a single-source line would describe
    # only one of them. Say so instead of naming the US table and leaving the European card unexplained.
    european = getattr(patents, "european", None)
    if european and getattr(european, "patents", 0):
        return ("来源：两处。美国专利库按受让人匹配（第一张卡）；"
                "欧洲专利公布服务器按公布文本上的申请人匹配（第二张卡，"
                "含申请公布 A1 与授权 B1，所以「已公开」不等于「已授权」）。"
                "两张卡的数字不可相加——一个是美国授权，一个是欧洲公开。")
    # Round 662. **Question 11 — 「是否有证据证明专利实际应用于它」 — has no data source, and the page must
    # say so instead of letting a count answer a different question.**
    #
    # Measured 2026-12-10: the `bulk_patent` table holds 991 rows with columns `patent_id / title / patent_date /
    # patent_type` — **no abstract**, so the strongest available link is a brand name inside a title. Searching
    # the nine brand names this corpus actually tracks (`WATCHMAN`, `MICRA`, `FARAPULSE`, `MITRACLIP`,
    # `AMPLATZER`, `POLARX`, `AZURION`, `LINQ`, `FREESTYLE LIBRE`) against those 991 titles returns **0**. The
    # reason is coverage, not absence: the sample is orthopaedic (MEDTRONIC SOFAMOR DANEK 126, Biomet 120,
    # DEPUY SPINE 104, … 331 orgs, all spine/joint titles).
    #
    # And even with a larger library the question would not be answerable: whether a patent is *practised* by a
    # product is internal information. What a reader can be given is 「this company holds patents in this
    # direction」 — which is C-level at best, and must be labelled as such.
    # Round 663. **「9 件」 is a sample, and the page never said so.**
    #
    # Measured 2026-12-10 against `patent_query_total` in `reference_slim.db`:
    #
    #     GLOBUS MEDICAL, INC.           reported=125,048  fetched=80
    #     MEDTRONIC, INC.                reported=125,048  fetched=80
    #     MEDTRONIC SOFAMOR DANEK, INC.  reported=124,172  fetched=80
    #     DEPUY SPINE, LLC               reported=124,922  fetched=80
    #     Boston Scientific              reported=125,037  fetched=10   ← the 「9 件」 on this page
    #
    # Round 664 gave `PatentHistory` the two numbers, so the sentence can now state the ratio itself instead of
    # pointing elsewhere. What it must **not** say is 「这家公司有 125,037 件专利」: `reported` is how many records
    # the source returns for this **search name**, and a name match collects subsidiaries, spelling variants and
    # unrelated companies that happen to share it. Calling that a portfolio size would be one more number about
    # the wrong subject.
    _reported = getattr(patents, "reported", None)
    _fetched = getattr(patents, "fetched", None)
    if _reported and _fetched is not None:
        return (f"来源：专利数据库按受让人匹配。<b>这是抽样，不是这个受让人的全部专利</b>——"
                f"源对这个检索名返回 {_reported:,} 条记录，我们取回了 {_fetched:,} 条；"
                f"下面列的是取回部分里最近的几件。"
                "<span class=\"muted\">那 "
                f"{_reported:,} 是<b>按名字命中的记录数</b>（子公司、拼写变体、同名他司都在里面），"
                "不是这家公司在全球持有的专利总数。</span>")
    return ("来源：专利数据库按受让人匹配。"
            "<b>这是抽样，不是这个受让人的全部专利</b>——"
            "抓取按每晚固定预算推进，每家只取了最近的一批；"
            "实际取回多少、源报告多少，在 <a href='/ops'>运维状态的「专利抓取」</a> 里。")


def _maude_coverage_note(state: Mapping[str, Any]) -> str:
    """The one sentence, from data the company lookup already read. See _maude_coverage_line."""
    return _coverage_sentence(state)


def _maude_coverage_line(store: Any) -> str:
    """How much of the reachable register the failure counts cover, in one sentence."""
    if store is None:
        return ""
    try:
        from .failure_index import coverage

        state = coverage(store)
    except Exception as error:  # noqa: BLE001 - no sentence is better than a wrong one
        quiet.note("_maude_coverage_line@1", error)
        return ""
    return _coverage_sentence(state)


def _rising_terms_block(trends: Mapping[str, Mapping[str, Any]], *, trends_gap: str = "",
                        rising: Mapping[str, Sequence[Mapping[str, Any]]] | None = None) -> str:
    """One line per field that has both a rising term and enough sample to talk about it.

    The field table can be sorted by rise, but that answers "which field" - an engineer scanning for a direction
    wants the words themselves, across fields, with the sample size beside each so a thin one is visible as thin.
    """
    if not trends and not rising:
        # Only when neither source has anything: the materialised top-5 table can answer even if `field_trend`
        # is missing, and returning here first made the richer branch dead code.
        return ('<p class="small muted">上升词表还没有生成，所以这里没有一句话——不是这些领域没有在变。</p>'
                if trends_gap else "")
    # Preferred source: the materialised top-5-per-field table. Each row then carries up to three words, which is
    # what the field page shows; `field_trend` alone can only offer one per field.
    if rising:
        rich = []
        for specialty, items in rising.items():
            usable = [item for item in items if str(item.get("term") or "").strip()]
            if not usable:
                continue
            total = int(usable[0].get("recent_total") or 0)
            rich.append((specialty, usable, total))
        ranked_rich = [entry for entry in rich if entry[2] >= RISING_MIN_RECENT]
        thin_rich = [entry for entry in rich if entry[2] < RISING_MIN_RECENT]
        ranked_rich.sort(key=lambda entry: -max(float(item.get("lift") or 0) for item in entry[1]))
        if ranked_rich:
            items_html = []
            for specialty, usable, total in ranked_rich[:6]:
                words = "；".join(
                    f'<b>{esc(str(item.get("term")))}</b> '
                    f'<span class="muted small">{n(item.get("recent"))}/{n(item.get("recent_total"))} 篇 · '
                    f'之前一年 {n(item.get("baseline"))}/{n(item.get("baseline_total"))} · '
                    f'涨 {float(item.get("lift") or 0):.1f} 倍</span>'
                    for item in usable[:3])
                items_html.append(
                    f'<li><a href="/area?name={quote(specialty)}">{esc(specialty)}</a> {words}</li>')
            thin_line = ""
            if thin_rich:
                thin_rich.sort(key=lambda entry: -entry[2])
                names = "、".join(f"{esc(entry[0])}（近 90 天 {n(entry[2])} 篇）"
                                  for entry in thin_rich[:6])
                thin_line = (f'<p class="small muted">样本不足 {RISING_MIN_RECENT} 篇、不参与排名的领域：'
                             f'{names}——样本小的时候涨幅容易被一两篇论文拉高。</p>')
            stamps = sorted({str(item.get("computed_at") or "")[:10]
                             for items in rising.values() for item in items} - {""})
            age_line = (f'<p class="small muted">这个词表算于 {esc(stamps[-1])}'
                        '（夜间任务重建；不是这次的实时结果）。</p>') if stamps else ""
            return ('<div class="card"><h4>最近在长什么</h4>'
                    '<p class="small muted">每个领域最多三个上升词，口径与领域页同一份表：'
                    '<b>近 90 天</b>对比<b>之前一年</b>的词频占比。涨幅是<b>词频变化</b>，不是价值判断——'
                    '两个绝对数都写在每一条后面。</p><ul class="small" style="margin:6px 0 0 18px">'
                    + "".join(items_html) + "</ul>" + thin_line + age_line + "</div>")

    rows = []
    for specialty, entry in trends.items():
        term = str(entry.get("term") or "").strip()
        recent = int(entry.get("recent") or 0)
        total = int(entry.get("recent_total") or 0)
        # The baseline is what makes the lift readable: 1 paper to 17 is a 14.5x rise and a thin one, and a
        # reader who sees only the multiplier cannot tell that from 40 papers to 580.
        baseline = int(entry.get("baseline") or 0)
        baseline_total = int(entry.get("baseline_total") or 0)
        lift = float(entry.get("lift") or 0)
        if not term:
            continue
        rows.append((specialty, term, recent, total, lift, baseline, baseline_total))
    if not rows:
        return ""
    # Two groups, kept apart: fields whose sample clears the threshold are ranked; the rest are listed as
    # unranked rather than dropped, because "we cannot rank it" is not "nothing is happening".
    ranked = [row for row in rows if row[3] >= RISING_MIN_RECENT]
    thin = [row for row in rows if row[3] < RISING_MIN_RECENT]
    ranked.sort(key=lambda row: (-row[4], -row[2]))
    cells = "".join(
        f'<li><b>{esc(term)}</b> · <a href="/area?name={quote(specialty)}">{esc(specialty)}</a>'
        f'<span class="muted small"> 近 90 天 {n(recent)}/{n(total)} 篇 · '
        f'之前一年 {n(baseline)}/{n(baseline_total)} 篇 · 涨 {lift:.1f} 倍</span></li>'
        for specialty, term, recent, total, lift, baseline, baseline_total in ranked[:6])
    thin_line = ""
    if thin:
        thin.sort(key=lambda row: -row[2])
        names = "、".join(f"{esc(row[0])}（近 90 天 {n(row[3])} 篇）" for row in thin[:6])
        thin_line = (f'<p class="small muted">样本不足 {RISING_MIN_RECENT} 篇、不参与排名的领域：'
                     f'{names}——样本小的时候涨幅容易被一两篇论文拉高。</p>')
    if not cells:
        return ('<p class="small muted">没有一个领域的近期样本达到 '
                f'{RISING_MIN_RECENT} 篇，所以这一轮没有可排的上升词。</p>' + thin_line)
    return ('<div class="card"><h4>最近在长什么</h4>'
            '<p class="small muted">每个领域取上升最快的一个索引词，口径与领域页同一份表：'
            '<b>近 90 天</b>对比<b>之前一年</b>的词频占比。涨幅是<b>词频变化</b>，不是价值判断——'
            '两个绝对数都写在后面，点领域名看完整判读。</p><ul class="small" style="margin:6px 0 0 18px">'
            + cells + "</ul>" + thin_line + "</div>")


def _deploy_block(state: Mapping[str, Any]) -> str:
    """Version, release age and the last recorded consistency check.

    The three facts answer "what am I looking at, and does it match its own sources" without a shell. Anything the
    files do not say is written as unknown rather than filled in.
    """
    if not state:
        return ""
    sha = str(state.get("sha") or "")
    short = str(state.get("short") or "")
    age = state.get("age_seconds")
    drift = state.get("drift")
    age_text = "—"
    if age is not None:
        days = float(age) / 86400
        age_text = f"{days:.0f} 天前" if days >= 1 else "今天"
    parts = []
    if short:
        parts.append(f"正在跑的是 <code>{esc(short)}</code>"
                     + (f"（{esc(str(state.get('release') or ''))}，部署于{age_text}）" if state.get("release") else ""))
    facts: list[str] = []
    if drift is None:
        facts.append("没有记录到与仓库的一致性检查")
    elif int(drift) == 0:
        facts.append("部署文件与仓库一致")
    else:
        facts.append(f"<b>与仓库有 {int(drift)} 处差异</b>——下次重建会丢掉这些改动")
    report = state.get("selfcheck") or {}
    if isinstance(report, dict) and report.get("total"):
        total, failed = int(report.get("total") or 0), int(report.get("failed") or 0)
        skipped = int(report.get("skipped") or 0)
        if failed == 0:
            facts.append(f"自检 {total} 项全部通过"
                         + (f"（{skipped} 项跳过）" if skipped else ""))
        else:
            names = "、".join(str(name) for name in (report.get("failed_names") or [])[:3])
            facts.append(f"<b>自检有 {failed} 项失败</b>"
                         + (f"：{esc(names)}" if names else ""))
    checked_at = str(state.get("checked_at") or "")
    timing = state.get("check_before_release")
    if timing is True:
        # A later deploy does not inherit the previous build's verdict. Keep the recorded facts visible, but
        # attach them to the earlier check instead of combining them with the currently running commit.
        when = f"（上次检查 {esc(checked_at[:16])}，早于当前部署）" if checked_at else "（已有记录早于当前部署）"
        parts.append("还没有本次部署后的检查记录" + when
                     + ("：当时" + "；当时".join(facts) if facts else ""))
    elif timing is False:
        parts.extend(facts)
        if checked_at:
            parts.append(f"检查时间 {esc(checked_at[:16])}")
    elif checked_at:
        parts.append("无法核对检查记录与当前部署的先后，不能确认它属于当前版本：记录显示"
                     + "；".join(facts)
                     + f"；检查时间 {esc(checked_at[:16])}")
    elif facts and facts != ["没有记录到与仓库的一致性检查"]:
        parts.append("记录未带可核对的检查时间，不能确认属于当前版本：记录显示" + "；".join(facts))
    else:
        parts.append("还没有记录到与仓库的一致性检查")
    if state.get("unknown"):
        parts.append(esc(str(state["unknown"])))
    body = "；".join(parts) + "。"
    return ('<h2 id="deploy">部署版本</h2><p class="small muted">'
            + body
            + "这个数字来自 <code>DEPLOYED_SHA</code>，不是猜的。</p>")


def _patent_daily_block(series: Sequence[Mapping[str, Any]]) -> str:
    """The patent probe's last few nights.

    One number could not tell "the source opened" from "the job stopped running"; a row per day can, and the distinction
    is the whole reason the probe exists.
    """
    if not series:
        return ""
    rows = "".join(
        f'<tr><td>{esc(str(item.get("day")))}</td><td class="num">{n(item.get("attempts"))}</td>'
        f'<td class="num">{n(item.get("failed"))}</td><td class="num">{n(item.get("ok"))}</td></tr>'
        for item in series)
    total_ok = sum(int(item.get("ok") or 0) for item in series)
    note = ("最近有成功的抓取——源对这台机器重新开放了，可以扩量。"
            if total_ok else "这些天没有一次成功：源仍在拒绝这台机器，扩大批次没有意义。")
    return ('<h2 id="patent-days">专利抓取：近几天</h2>'
            '<p class="small muted">夜间会试一小批（3 家、遇 2 次连续失败即停），所以"源恢复了"不需要人记得去试。</p>'
            '<div class="card"><table><thead><tr><th>日期</th><th>尝试</th><th>失败</th><th>成功</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>'
            f'<p class="small muted">{esc(note)}</p>')


def _lineage_data() -> dict[str, Any]:
    """The 510(k) lineage file, cached. 3.8 MB of edges; parsed once and reused for the TTL.

    Built by tools/k510_lineage.py. The chain is the applicant's own claim of equivalence to an earlier clearance - not
    ownership, not novelty - and the page says so next to every hop.
    """
    import json as _json
    from pathlib import Path as _Path

    # Round 1 of this segment made exactly this mistake and round 15 made it again: `lineage_page` is a module-level
    # function, so `service` is not in scope and the router's service object cannot be reached from here. The cache
    # directory comes from the environment instead.
    from .paper_abstract import default_radar_dir

    path = _Path(default_radar_dir()) / "k510_lineage.json"
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return {}
    cache = _lineage_data.cache  # type: ignore[attr-defined]
    if cache.get("mtime") == stamp:
        return cache["data"]
    try:
        data = _json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        quiet.note("_lineage_data@read", error)
        return {}
    data = data if isinstance(data, dict) else {}
    _lineage_data.cache = {"mtime": stamp, "data": data}  # type: ignore[attr-defined]
    return data


_lineage_data.cache = {"mtime": None, "data": {}}  # type: ignore[attr-defined]


def _corpus_has_summary(k_number: str) -> bool | None:
    """Do we actually hold this clearance's summary? `None` = we cannot tell (no corpus mounted).

    Round 83: /lineage?q=ZZZZZZ answered 「这份摘要没有声称任何前代器械」 about a clearance whose summary we do not have.
    The three kinds of nothing have to stay apart: not read (this), read and empty (no_claimed_predecessor), not it
    (no_such_k_number).
    """
    import os
    from pathlib import Path as _P

    value = str(k_number or "").strip().upper()
    if not re.fullmatch(r"K\d{6}", value):
        return False
    root = _P(os.environ.get("MEDRADAR_CORPUS_DIR") or "/srv/medradar/intel/corpus510k")
    if not root.is_dir():
        return None
    return (root / f"510k_summary_{value}.json").is_file()


def lineage_page(q: str = "") -> str:
    """Which clearance claims which earlier one - and which ones keep coming back as a lineage's origin."""
    data = _lineage_data()
    stats = (data.get("stats") or {}) if data else {}
    edges = (data.get("edges") or {}) if data else {}
    if not edges:
        return layout(title="器械血缘 · MedRadar",
                      body=(_crumbs([("首页", "/"), ("器械血缘", "")]) + "<h1>器械血缘</h1>"
                            + gap_note("lineage_not_built",
                                       extra='<br><span class="muted small">生成：tools/k510_lineage.py --write</span>')
                            + '<p class="small muted"><a href="/sources">← 数据覆盖</a></p>'),
                      active="sources")

    query = str(q or "").strip().upper()
    parents_of = edges.get(query) or [] if query else []
    children_of = sorted(child for child, parents in edges.items()
                         if any(item.get("parent") == query for item in parents)) if query else []

    # A generated artefact has an age. Saying how old it is, and saying so loudly when it is stale, is the difference
    # between "the corpus says X" and "the corpus said X when we last looked".
    built = str(data.get("built_at") or "")
    age_note = ""
    if built:
        try:
            from datetime import datetime as _dt, timezone as _tz

            stamp = _dt.strptime(built, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_tz.utc)
            hours = (_dt.now(_tz.utc) - stamp).total_seconds() / 3600.0
            stale = hours > 48
            age_note = (f'<p class="small {"muted" if not stale else ""}" '
                        f'style="color:var(--{"muted" if not stale else "bad"})">'
                        f'这条数据生成于 {esc(built[:16].replace("T", " "))} UTC'
                        f'（{hours:.0f} 小时前）'
                        + ("——已经超过两天没更新，夜间任务可能没跑；数字反映的是旧语料。" if stale
                           else "；夜间每次重建。")
                        + '</p>')
        except ValueError:
            age_note = f'<p class="small muted">生成时间读不出来：{esc(built)}</p>'
    head = (_crumbs([("首页", "/"), ("器械血缘", "")]) + f'<h1>器械血缘</h1>'
            + age_note
            + f'<p class="verdict">语料里 {n(stats.get("readable"))} 份 510(k) 摘要，'
            f'其中 <b>{n(stats.get("filings_with_claims"))}</b> 份明确声称了前代器械，共 '
            f'<b>{n(stats.get("edges"))}</b> 条边；<b>{n(stats.get("edges_resolving_in_corpus"))} 条'
            f'（{stats.get("resolution_percent")}%）</b>能连到语料里的另一份摘要，其余指向 2000 年之前、'
            '本语料没有收录的批文——<b>那条链到此为止，不是没有前代</b>。</p>'
            # Round 343 (audit 12/20). **The headline said every edge is an equivalence claim; 85% are not.**
            # `stats["methods"]` holds the split and the page never printed it. Measured on
            # `k510_lineage.json` 2026-12-06 by counting every `method` field across the 25,580 edge lists:
            #
            #     substantial_equivalence    7,886   (14.7%)   confidence: 7,457 high + 429 medium
            #     mention                   45,618   (85.3%)   confidence: low, every one
            #
            # The per-chain view already distinguishes them - `mark` maps high/medium/low to 「等同性章节」/
            # 「等同性章节（未见惯用语）」/「正文提及（弱）」 - so the detail was honest and only the sentence above it
            # overstated. A reader who read the lede and left was told 53,504 equivalence claims when 7,886 are.
            + (lambda se, me: (
                f'<p class="muted small">其中 <b>{n(se)}</b> 条（{100 * se / (se + me):.0f}%）来自'
                f'<b>等同性章节</b>——那才是申请人向 FDA 声明「与某个前代实质等同」的地方；'
                f'另外 <b>{n(me)}</b> 条（{100 * me / (se + me):.0f}%）只是<b>正文里提到了</b>一个 K 号，'
                f'可能是在讲测试方法、也可能在讲另一个产品，<b>不是等同性主张</b>。'
                f'逐条链路那里每条都标了是哪种。</p>'
                if (se or me) else ""))(
                    int((stats.get("methods") or {}).get("substantial_equivalence") or 0),
                    int((stats.get("methods") or {}).get("mention") or 0))
            + '<p class="muted small">这是<b>申请人对 FDA 的等同性主张</b>：同一件事，加了这些改动。'
            '它不等于所有权，也不等于新颖性——两家公司可以声称同一个前代。</p>')
    form = ('<form class="card" method="get" action="/lineage">'
            '<label>按 K 号查一份批文的前代与后继：'
            '<input name="q" value="' + esc(query) + '" placeholder="K213440" size="14"></label> '
            '<button type="submit">查血缘</button></form>')

    def chain_rows(node: str, seen: frozenset[str], depth: int = 0) -> list[str]:
        if depth > 6 or node in seen:
            return []
        rows = []
        for item in edges.get(node) or []:
            parent = str(item.get("parent"))
            confidence = str(item.get("confidence") or "")
            mark = {"high": "等同性章节", "medium": "等同性章节（未见惯用语）", "low": "正文提及（弱）"}.get(confidence, confidence)
            rows.append(f'<li>{"&nbsp;" * (depth * 4)}→ '
                        f'<a href="/device?q={quote(parent)}"><code>{esc(parent)}</code></a>'
                        f'<span class="muted small"> · {esc(mark)}</span></li>')
            rows.extend(chain_rows(parent, seen | {node}, depth + 1))
        return rows

    result = ""
    if query:
        parts = [f'<h2>{esc(query)}</h2>']
        if parents_of:
            parts.append(f'<div class="card"><h4>它声称的前代（{len(parents_of)}）</h4><ul>'
                         + "".join(chain_rows(query, frozenset())) + "</ul></div>")
        else:
            # Round 83: three different nothings, three different sentences.
            present = _corpus_has_summary(query)
            if present is False and not re.fullmatch(r"K\d{6}", query):
                parts.append('<div class="card">' + gap_note("no_such_k_number") + '</div>')
            elif present is False:
                parts.append('<div class="card">' + gap_note("summary_not_in_corpus") + '</div>')
            elif present is None:
                parts.append('<div class="card">' + gap_note("no_claimed_predecessor")
                             + '<br><span class="muted small">（另外：这台机器上没挂语料目录，'
                               '所以「没读到」与「没有前代」在这里分不开。）</span></div>')
            else:
                parts.append('<div class="card">' + gap_note("no_claimed_predecessor") + '</div>')
        if children_of:
            shown = children_of[:40]
            parts.append(f'<div class="card"><h4>声称它是前代的批文（{len(children_of)}）</h4>'
                         + '<p class="small">' + "、".join(
                             f'<a href="/device?q={quote(c)}"><code>{esc(c)}</code></a>' for c in shown)
                         + (f' 等 {len(children_of)} 份' if len(children_of) > len(shown) else '') + '</p></div>')
        else:
            parts.append('<div class="card">' + gap_note("no_claiming_successor") + '</div>')
        result = "".join(parts)

    # Deepest lineages in the corpus: the product families that iterate hardest.
    deepest: list[tuple[int, str]] = []
    def depth_of(node: str, seen: frozenset[str] = frozenset()) -> int:
        if node in seen:
            return 0
        best = 0
        for item in edges.get(node) or []:
            best = max(best, 1 + depth_of(str(item.get("parent")), seen | {node}))
        return best
    for child in list(edges)[:6000]:
        deepest.append((depth_of(child), child))
    deepest.sort(reverse=True)
    top = [(d, c) for d, c in deepest if d >= 2][:15]
    # Round 227: the audit found 16 bare K numbers on this page - the longest-chain table listed them as
    # `<code>K133630</code>`, so a reader could see which submissions have the deepest pedigrees and could
    # not open one. The form's own example (`K213440` in the sentence above) is prose and stays text.
    lines = "".join(f'<tr><td>{_first_party_link("clearance", c)}</td>'
                    f'<td class="num">{d}</td></tr>' for d, c in top)
    table = ('<div class="card"><h4>链路最长的 15 份（在已检查的前 6000 份里）</h4>'
             '<table><thead><tr><th>批文</th><th>链深</th></tr></thead>'
             f'<tbody>{lines}</tbody></table>'
             '<p class="small muted">链深 = 往前能追几代。深链通常是一个产品线在持续迭代。</p></div>'
             if top else "")
    return layout(title="器械血缘 · MedRadar",
                  body=(head + form + result + table
                        + _source_line("data/radar/k510_lineage.json")
                        + '<p class="small muted"><a href="/sources">← 数据覆盖</a></p>'),
                  active="sources")


def _first_ok_stats(radar_dir: Any = None) -> dict[str, Any]:
    """Sample count, median/min/max wait, and how many probes the newest address needed.

    Extracted in round 152 so the summary sentence and the readiness banner read one computation - the banner telling a reader 「先别发」
    must be based on the same median the sentence quotes above it.
    """
    try:
        from .paper_abstract import default_radar_dir

        base = Path(str(radar_dir)) if radar_dir not in (None, "", ".") else default_radar_dir()
        log = Path(base) / "entry_first_ok.jsonl"
        if not log.is_file():
            return {"samples": 0, "median": None, "min": None, "max": None,
                    "attempts": 0, "failures": 0, "has_log": False}
        import json as _json

        parsed: list[dict[str, Any]] = []
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = _json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                parsed.append(row)
        waits = sorted(float(row["seconds"]) for row in parsed if row.get("seconds") is not None)
        last_url = str((parsed[-1] or {}).get("url") or "") if parsed else ""
        attempts = sum(1 for row in parsed if str(row.get("url") or "") == last_url)
        failures = sum(1 for row in parsed
                       if str(row.get("url") or "") == last_url and row.get("ok") is False)
        return {"samples": len(waits),
                "median": waits[len(waits) // 2] if waits else None,
                "min": waits[0] if waits else None, "max": waits[-1] if waits else None,
                "attempts": attempts, "failures": failures, "has_log": True}
    except Exception:  # noqa: BLE001 - the block renders without it
        return {"samples": 0, "median": None, "min": None, "max": None,
                "attempts": 0, "failures": 0, "has_log": False}


def _entry_readiness_note() -> str:
    """A banner when the current address is probably still in its silent window.

    Round 152. Round 151 measured that the wait is about a third of an address's life - a fact, but not advice. If the newest address
    has been up for less than the measured median wait, a reader sending that link right now is sending one that probably does not
    answer yet. The threshold is the measured median, not a guess, and with no samples the banner does not appear at all.
    """
    stats = _first_ok_stats()
    median = stats.get("median")
    age = _relay_age(_tunnel_rows())
    if not median or not age.get("available"):
        return ""
    age_seconds = float(age.get("age_minutes") or 0) * 60.0
    if age_seconds >= float(median):
        return ""
    left = float(median) - age_seconds
    return ('<div class="card" style="border-left:4px solid #b45309">'
            f'<p class="small"><b>这个地址刚换过，可能还没通。</b>它启用才 {age_seconds:.0f} 秒，'
            f'而这类地址中位要 <b>{float(median):.0f} 秒</b>才应答（样本 {n(int(stats.get("samples") or 0))} 个）——'
            f'大约还要 <b>{left:.0f} 秒</b>。在那之前，别把它发给别人，也别当成故障。</p></div>')


def _first_ok_summary(radar_dir: Any = None) -> str:
    """Time from an address being issued to it first answering, from the rows round 150 started writing."""
    try:
        from .paper_abstract import default_radar_dir

        base = Path(str(radar_dir)) if radar_dir not in (None, "", ".") else default_radar_dir()
        log = Path(base) / "entry_first_ok.jsonl"
        if not log.is_file():
            return ('<p class="small muted"><b>「地址启用后多久首次可用」现在有记录了</b>'
                    '（探测每两分钟跑一次，只在成功时写一行）；这个部署还没有样本。</p>')
        rows = []
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = __import__("json").loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get("seconds") is not None:
                rows.append(float(row["seconds"]))
        if not rows:
            return '<p class="small muted">探测在跑，但还没有一次成功记录——地址可能一直没应答。</p>'
        stats = _first_ok_stats(radar_dir)
        if not stats.get("median"):
            return '<p class="small muted">探测在跑，但还没有一次成功记录——地址可能一直没应答。</p>'
        median = float(stats["median"])
        tried = (f'（这一条地址探测了 {n(int(stats["attempts"]))} 次才应答，'
                 f'其中 {n(int(stats["failures"]))} 次未成功）' if stats.get("attempts") else "")
        return (f'<p class="small"><b>地址启用后首次可用</b>：中位 {median:.0f} 秒'
                f'（最短 {float(stats["min"]):.0f} 秒，最长 {float(stats["max"]):.0f} 秒，'
                f'样本 {n(int(stats["samples"]))} 个）{tried}。'
                f'样本少于 10 个时这只是那几次的样子，不是分布。</p>')
    except Exception:  # noqa: BLE001 - the block renders without it
        return ""


def _entry_lifetime_block(history: Sequence[Mapping[str, Any]] | None) -> str:
    """How long these relay addresses actually live - the distribution, not just the median.

    Round 149. The entry block quotes a median lifetime and, since round 131, three individual addresses. A median hides the shape: if a
    quarter of the addresses die in under five minutes, the reader's experience is that shape, not the middle.

    What this deliberately does **not** print: 「地址启用后多久首次可用」. Nothing records when a new address first answered - the history
    file is written when the URL changes, and the probe file records an operator's check, not the issuing moment. A number here would be
    invented, so the block says so instead.
    """
    rows = [dict(row) for row in (history or []) if isinstance(row, Mapping)]
    if len(rows) < 3:
        return ""
    import time as _time

    def _epoch(stamp: Any) -> float:
        text = str(stamp or "").strip().replace("Z", "+00:00")
        try:
            return float(__import__("datetime").datetime.fromisoformat(text).timestamp())
        except Exception:  # noqa: BLE001
            return 0.0

    starts = [_epoch(row.get("at")) for row in rows]
    starts = [value for value in starts if value > 0]
    if len(starts) < 3:
        return ""
    lives = sorted((starts[i + 1] - starts[i]) / 60.0 for i in range(len(starts) - 1))
    median = lives[len(lives) // 2]
    shortest = lives[0]
    longest = lives[-1]
    short = sum(1 for value in lives if value < 5)
    share = int(round(short * 100 / len(lives)))
    tail = (f'其中 <b>{n(short)} 个（{share}%）活不到 5 分钟</b>——读者遇到的是这个形状，不是中位数。'
            if short else '没有活不到 5 分钟的地址。')
    # Round 151: the wait is only meaningful against the lifetime. Computed from the same two files, so both move together.
    from .paper_abstract import default_radar_dir

    try:
        first_rows = [float(__import__("json").loads(line)["seconds"])
                      for line in (Path(str(default_radar_dir())) / "entry_first_ok.jsonl")
                      .read_text(encoding="utf-8").splitlines()
                      if line.strip() and __import__("json").loads(line).get("seconds") is not None]
    except Exception:  # noqa: BLE001 - the comparison is optional
        first_rows = []
    if first_rows and median:
        wait = sorted(first_rows)[len(first_rows) // 2] / 60.0
        tail += (f'<br>把这个和中位寿命放在一起看：等待 {wait:.0f} 分钟 = 寿命的 '
                 f'<b>{int(round(wait * 100 / median))}%</b>——这段时间里链接是「已知会变、但还没通」。')
    # Round 150: the number round 149 said did not exist now has a producer (`tools/entry_first_ok.py`, run by a timer). It reports its
    # own sample size, because a median over two addresses is not the same claim as one over forty.
    first = _first_ok_summary()
    return ('<details><summary class="small"><b>这些地址到底活多久</b>（共 ' + n(len(lives)) + ' 次更换）</summary>'
            f'<p class="small">中位 {median:.0f} 分钟 · 最短 {shortest:.0f} 分钟 · 最长 {longest:.0f} 分钟。{tail}</p>'
            f'{first}</details>')


def _relay_age(history: Sequence[Mapping[str, Any]] | None, *, now: float | None = None) -> dict[str, Any]:
    """How long the current address has been alive, against how long these addresses usually live.

    Round 128. The entry block says 「过去 39 次重连，中位存活 20 分钟」 - a statistic about the past, not about the link in the
    reader's hands. This turns it into the reader's own question: *this* address has been up for N minutes, and the median is M.

    The current address's start is the last row of the history file: the tunnel script appends a row when it writes a new public
    URL, and that is exactly when the previous one stopped working.
    """
    rows = [dict(row) for row in (history or []) if isinstance(row, Mapping)]
    if not rows:
        return {"available": False, "reason": "没有地址历史，算不出这个链接活了多久"}
    import time as _time

    def _epoch(stamp: Any) -> float:
        text = str(stamp or "").strip().replace("Z", "+00:00")
        for parser in (lambda: __import__("datetime").datetime.fromisoformat(text).timestamp(),
                       lambda: _time.mktime(_time.strptime(text[:19], "%Y-%m-%dT%H:%M:%S"))):
            try:
                return float(parser())
            except Exception:  # noqa: BLE001
                continue
        return 0.0

    starts = [_epoch(row.get("at")) for row in rows]
    starts = [value for value in starts if value > 0]
    if not starts:
        return {"available": False, "reason": "地址历史里的时间戳都读不出来"}
    current_start = max(starts)
    ages = sorted((starts[index + 1] - starts[index]) / 60.0
                  for index in range(len(starts) - 1) if starts[index + 1] > starts[index])
    median = ages[len(ages) // 2] if ages else 0.0
    age = max(0.0, ((now if now is not None else _time.time()) - current_start) / 60.0)
    return {"available": True, "reason": "", "age_minutes": age, "median_minutes": median,
            "samples": len(ages), "overdue": bool(median and age > median)}


def _relay_age_line(state: Mapping[str, Any] | None) -> str:
    data = dict(state or {})
    if not data.get("available"):
        return ""
    age = float(data.get("age_minutes") or 0)
    median = float(data.get("median_minutes") or 0)
    samples = int(data.get("samples") or 0)
    if not median:
        return (f'<p class="small muted">当前这个地址已经活了 <b>{age:.0f} 分钟</b>；'
                '还没有两次重连的间隔可以比较，所以说不准它还能用多久。</p>')
    tone = "warn" if data.get("overdue") else "muted"
    tail = ('<b>已经超过中位存活时间——下一次重连随时会到，这个链接随时可能失效。</b>' if data.get("overdue")
            else '还没到中位存活时间，但这是概率，不是保证。')
    return (f'<p class="small {tone}">当前这个地址已经活了 <b>{age:.0f} 分钟</b>，'
            f'过去 {n(samples)} 次重连的中位间隔是 {median:.0f} 分钟。{tail}</p>')


def _address_history_block(history: Sequence[Mapping[str, Any]] | None, *, limit: int = 3,
                           now: float | None = None) -> str:
    """The last few addresses, how long each lived, and what to do when the one in hand dies.

    Round 131. The entry block says 「过去 39 次重连，中位存活 20 分钟」 and, since round 128, how long the current one has been up. What
    was missing is the record itself: three addresses with their own lifetimes, so 「地址会轮换」 is checkable rather than asserted -
    and one sentence telling a reader where to find the new address once theirs stops answering.
    """
    rows = [dict(row) for row in (history or []) if isinstance(row, Mapping)]
    if not rows:
        return ""
    import time as _time

    def _epoch(stamp: Any) -> float:
        text = str(stamp or "").strip().replace("Z", "+00:00")
        try:
            return float(__import__("datetime").datetime.fromisoformat(text).timestamp())
        except Exception:  # noqa: BLE001
            return 0.0

    clock = now if now is not None else _time.time()
    starts = [_epoch(row.get("at")) for row in rows]
    cells = ""
    for index in range(max(0, len(rows) - limit), len(rows)):
        start = starts[index]
        if start <= 0:
            continue
        end = starts[index + 1] if index + 1 < len(starts) and starts[index + 1] > start else clock
        lived = (end - start) / 60.0
        current = index == len(rows) - 1
        mark = '<b>现在这个</b>' if current else ''
        cells += (f'<tr><td class="small">{esc(str(rows[index].get("at") or "")[:16].replace("T", " "))}</td>'
                  f'<td class="num">{lived:.0f} 分钟</td><td class="small">{mark}</td></tr>')
    if not cells:
        return ""
    return ('<details><summary class="small"><b>最近三个地址，各自活了多久</b></summary>'
            '<table><thead><tr><th>启用时间</th><th>存活</th><th></th></tr></thead>'
            f'<tbody>{cells}</tbody></table></details>'
            '<p class="small muted">这个链接断了之后，地址会换成新的——不是同一个地址重连。'
            '要最新地址，看本页顶部那行（它每次渲染都读当前地址），或者直接问维护者要。'
            '这也是为什么这里不算「稳定入口」：稳定入口的做法在下面的「还差一步放行」里。</p>')


def _tunnel_rows(limit: int = 200) -> list[dict[str, str]]:
    """The address history, newest last. Read straight from the file the tunnel script appends to."""
    from .paper_abstract import default_radar_dir

    path = Path(default_radar_dir()) / "public_url_history.tsv"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rows: list[dict[str, str]] = []
    for line in lines[-limit:]:
        stamp, _, url = line.partition("\t")
        if stamp and url:
            rows.append({"at": stamp, "url": url.strip()})
    return rows


def _tunnel_block(history: Sequence[Mapping[str, Any]] | None = None) -> str:
    """How long the public address survives, and what that means for sharing it.

    Measured 2026-11-30: 40 distinct addresses in ten hours, dominant interval exactly 20 minutes - the free relay's
    session TTL, not our reconnect. The page used to print the current address as though it were a link one could send
    someone; it is not, and saying so is more useful than the address alone.
    """
    from datetime import datetime as _dt, timezone as _tz

    rows = list(history or [])
    if not rows:
        return ""
    stamps = []
    for row in rows:
        try:
            stamps.append((_dt.fromisoformat(str(row.get("at"))), str(row.get("url"))))
        except (TypeError, ValueError):
            continue
    if not stamps:
        return ""
    stamps.sort(key=lambda item: item[0])
    gaps = [round((b[0] - a[0]).total_seconds() / 60, 1) for a, b in zip(stamps, stamps[1:])]
    median = sorted(gaps)[len(gaps) // 2] if gaps else None
    current = stamps[-1][1]
    age = round((_dt.now(_tz.utc).astimezone() - stamps[-1][0]).total_seconds() / 60)
    parts = [f'<b>中国可达的入口：</b><code>{esc(current)}</code>（已存活 {n(age)} 分钟）']
    if median is not None:
        parts.append(f"过去 {n(len(stamps) - 1)} 次重连里，地址中位存活 <b>{median:.0f} 分钟</b>"
                     f"（最短 {min(gaps):.0f}、最长 {max(gaps):.0f}）——这是免费中转的会话上限，"
                     "不是我们重连得差。")
        parts.append("<b>所以这个地址不能当成\u300c发给别人的链接\u300d</b>："
                     "对方二十分钟内再看就打不开了。要一个能长期引用的入口，需要 443 放行或一个域名"
                     "（见 docs/radar/PUBLIC_ACCESS.md）。")
    # Round 707. **This is the relay, and it was headed with the same h2 as the address readers use.**
    #
    # Measured 2026-12-10 on `/ops`: two consecutive `<h2>公网入口</h2>`. The first (this function) is the free-tier
    # relay whose address rotates every ~20 minutes — the block that says 「不能当成发给别人的链接」. The second
    # is `_domain_block()`, the stable `https://medradar.icu`. Same heading, and the **fallback comes first**,
    # so a reader scanning the outline meets 「公网入口」 twice and reads the rotating one as the entrance.
    #
    # Round 706 demoted `tunnel_block`, which was a third copy — the one that renders when the domain is not
    # ready. This is the one that was actually first on the page.
    return ('<h3>隧道入口（免费档，地址会轮换）</h3>'
            f'<p class="small muted">{" ".join(parts)}</p>'
            + _source_line("data/radar/public_url_history.tsv"))


def _ops_history_summary(days: int = 7) -> dict[str, Any]:
    """Read the nightly snapshots. Absent history is a stated gap, never an empty week."""
    from .paper_abstract import default_radar_dir
    from .ops_history import load, summarise

    try:
        return summarise(load(default_radar_dir(), days=days))
    except Exception:  # noqa: BLE001 - the page renders without the trend
        return {}


def _access_ask_block() -> str:
    """The one operator action that would make the entry stable - and what it would and would not change.

    Round 32, the counterpart to round 31's patent card. Measured on this host 2026-11-30: caddy 2.11.4 installed but
    disabled, the app bound to 127.0.0.1:8791 only, the iptables chain carrying no 80/443 rules at all, and both ports
    timing out from outside. So the gate is the Lighthouse console firewall, and no amount of local work moves it.

    Stated with its cost: without a domain there is no certificate, so the entry would be plain HTTP and the alpha
    password would cross the network in clear text. That is a real trade-off, not a footnote to bury.
    """
    return ('<div class="card"><p><b>想要一个不会每 20 分钟换一次的地址，需要你做一次点击。</b></p>'
            '<ol class="small">'
            '<li>腾讯云轻量控制台 → 这台实例 → <b>防火墙</b> → 添加规则：'
            '<code>TCP:80</code> 与 <code>TCP:443</code>，来源 <code>0.0.0.0/0</code>。'
            '本机已经实测过：iptables 里没有这两条端口的规则，公网访问超时——挡在控制台，不在系统里。</li>'
            '<li>放行后说一声，我这边一条命令接上反向代理：'
            '<code>install -m 644 deploy/ops/Caddyfile.radar /etc/caddy/Caddyfile</code> 然后 '
            '<code>systemctl enable --now caddy</code>。Caddy 2.11.4 已经装好，只差启用。</li>'
            '<li>验证：从外部 <code>curl -I http://170.106.142.49/</code> 应当先看到 '
            '<b>401</b>（没有口令），带口令是 <b>200</b>——和本机一致。</li>'
            '</ol>'
            '<p class="small muted"><b>要说清的代价：</b>没有域名就没有证书。只放行端口的话，入口是 <b>明文 HTTP</b>，'
            '口令会在公网明路上走。有域名指向这台机器就能自动签证书、自动续期，那才是真正可长期引用的入口。'
            '两件事都不改变现状的其余部分：口令门禁、只读约束、导出审计全部照旧——Caddy 只做转发，'
            '连 <code>Authorization</code> 头都原样带过去。</p></div>')


def _history_block(history: Mapping[str, Any] | None) -> str:
    """The last few nights as a trend: pass rate, step tally, and the nights that are missing.

    A week average over the nights that ran is not "the last week" - the holes are counted and named, because a week with
    three missing nights and four clean ones is not a clean week.
    """
    if not history or not history.get("available"):
        return ""
    nights = int(history.get("nights") or 0)
    holes = history.get("holes") or []
    failed = int(history.get("selfcheck_failed") or 0)
    total = int(history.get("selfcheck_total") or 0)
    steps_ok = int(history.get("steps_ok") or 0)
    steps_total = int(history.get("steps_total") or 0)
    tone = "var(--bad)" if (holes or failed) else "var(--muted)"
    line = (f'<b>{n(nights)} 晚</b>（{esc(str(history.get("first")))} → '
            f'{esc(str(history.get("last")))}）· 自检失败 '
            f'<b>{n(failed)}</b>/{n(total)} 项次 · 夜间步骤 ok {n(steps_ok)}/{n(steps_total)}')
    if holes:
        shown = "、".join(esc(str(day)) for day in holes[:6])
        line += (f'<br><span style="color:var(--bad)">缺 {n(len(holes))} 晚：{shown}</span>'
                 '<span class="small muted">（今天不算在内——今晚的快照要等夜间跑完）</span>')
    ages = history.get("mean_age_hours") or {}
    if ages:
        line += '<br><span class="small muted">平均年龄：' + "、".join(
            f"{esc(str(name))} {value:g}h" for name, value in list(ages.items())[:8]) + "</span>"
    # Capability counters, with their deltas. A counter that has not moved is the useful signal; a single night gets no
    # delta at all, because "Δ0" would read as a measurement rather than as the absence of one.
    caps = history.get("capabilities") or {}
    labels = {"patent_applicant_rows": "专利申请人记录", "patent_assignees": "受让人",
              "trials_total": "试验", "trials_active": "在研试验",
              "lineage_edges": "血缘边", "lineage_filings": "声称前代的批文",
              "abstracts_with_text": "摘要", "abstracts_absent": "源方无摘要"}
    if caps:
        bits = []
        for key, item in caps.items():
            name = labels.get(key, key)
            now = int(item.get("now") or 0)
            if now < 0:
                # -1 means the counter could not be read. Printing 0 here would turn an unknown into an absence, which
                # is the one thing this project keeps having to fix.
                bits.append(f'{name} <span style="color:var(--bad)">测不到</span>')
                continue
            delta = item.get("delta")
            if delta is None:
                bits.append(f"{name} {n(now)}")
            elif int(delta) == 0:
                bits.append(f'{name} {n(now)} <span class="muted">（持平）</span>')
            else:
                colour = "var(--accent)" if int(delta) > 0 else "var(--bad)"
                bits.append(f'{name} {n(now)} <span style="color:{colour}">'
                            f'{"+" if int(delta) > 0 else ""}{int(delta)}</span>')
        line += '<br><span class="small">能力计数：' + "、".join(bits) + "</span>"
    commits = int(history.get("commits") or 0)
    if commits > 1:
        line += f'<br><span class="small muted">这段里部署过 {n(commits)} 个不同提交</span>'
    return (f'<h2 id="nights">最近几晚（运维快照）</h2><p class="small" style="color:{tone}">{line}</p>'
            + _source_line("data/radar/ops_history.jsonl"))


def _paper_original_target(paper_id: str) -> tuple[str, str, str] | None:
    """Return (label, url, source_name) for a real paper identifier; never invent a link."""
    pid = str(paper_id or "").strip()
    if not pid:
        return None
    up = pid.upper()
    if re.fullmatch(r"PMC\d+", up):
        return ("查看论文原文（PMC） ↗", "https://pmc.ncbi.nlm.nih.gov/articles/" + up + "/", "PMC")
    if re.fullmatch(r"\d{6,9}", pid):
        return ("查看 PubMed 原文 ↗", "https://pubmed.ncbi.nlm.nih.gov/" + pid + "/", "PubMed")
    if re.fullmatch(r"10\.\d{4,9}/\S+", pid):
        from urllib.parse import quote as _quote
        return ("查看 DOI 原文 ↗", "https://doi.org/" + _quote(pid, safe="/()"), "DOI")
    return None


def _paper_primary_evidence(paper_id: str) -> str:
    target = _paper_original_target(paper_id)
    if not target:
        return ""
    label, url, source_name = target
    return ('<div class="paper-primary-evidence" style="margin:12px 0">'
            f'<a class="paper-primary-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer"'
            f' aria-label="打开论文原始资料：{esc(source_name)}"'
            ' style="display:inline-flex;align-items:center;min-height:44px;padding:8px 12px;'
            'border:1px solid #1a5fb4;border-radius:6px;font-weight:700;text-decoration:none">'
            f'{esc(label)}</a>'
            f' <span class="small muted">原始文献来源：{esc(source_name)} · 打开原始论文页面</span></div>')


def _degraded_paper_block(paper_id: str) -> str:
    """When the only text we hold is a cache entry, say which level it is before showing it.

    Round 185, clause (2). `/preprints` stated the split in aggregate (「333 条已降级为摘要… 118 条是 PMC 节选」) but a reader arriving at one
    paper could not tell whether they were reading a full text, an author abstract or a first-paragraph excerpt - the page said nothing at all.
    The cache entry carries `level` and `source` for exactly this, and every one of the 333 records has it.

    Returns "" when there is no cache entry, so a paper with a real record renders as before.
    """
    try:
        from .paper_abstract import default_radar_dir, load

        cache = load(default_radar_dir())
    except Exception:  # noqa: BLE001 - no cache, nothing to say
        return ""
    entry = cache.get(str(paper_id)) or {}
    if not entry:
        return ""
    level = str(entry.get("level") or "层级未标注")
    source = str(entry.get("source") or "")
    chars = int(entry.get("chars") or 0)
    fetched = str(entry.get("fetched_at") or "")[:10]
    body = str(entry.get("abstract") or "").strip()
    text_html = (f'<div class="card"><p class="small muted">下面的文字是缓存里的原文，未经改写，共 {n(chars)} 字。</p>'
                 f'<p>{esc(body[:4000])}</p></div>') if body else \
        '<p class="small muted">缓存里这条没有可用正文——那是抓取失败，不是「源方没有」。</p>'
    return (
        f'<div class="card" style="border-left:4px solid var(--accent)">'
        f'<p><b>你读到的是：{esc(level)}</b></p>'
        f'<p class="small muted">来源 {esc(source)} · {n(chars)} 字 · 取自 {esc(fetched)}。'
        '这不是全文：没有方法、结果数字与图表，引用前请核对原文。'
        '完整口径（哪些是作者摘要、哪些是 PMC 正文节选、哪些源方本来就没有）写在 '
        '<a href="/preprints">只有元数据的论文</a>。</p></div>'
        f'{_paper_primary_evidence(paper_id)}'
        f'{text_html}')


#: 四条检索线（devices / trials / papers / patents）的英文 key → 中文名。
#: 2026-12-14：结果页此前整页显示裸 key —— 「devices · 1 条」「在「devices」页看全部」。
#: 英文 key 在 URL（/device?query=…）与导出里用，所以中文标签为主、原 key 留在链接目标里。
LANE_NAME_ZH = {"devices": "器械与公司", "trials": "临床试验", "papers": "论文", "patents": "专利"}


def _answer_verdict(result: Mapping[str, Any], summary: Mapping[str, Any]) -> str:
    """One sentence over the four lanes, plus what the query turned out to look like.

    Round 184. `/answer` was reached by topic words after round 183 (`medical` → here instead of a company page) and it opened with 「4 / 4 条线
    给出了数字」 - which is a statement about the page, not about the query. A reader still had to read four cards to learn what happened.

    The sentence states the largest lane with its unit, the total across lanes, and what class of thing the query behaved like - because that
    decides what to do next. Every claim carries the number it came from.
    """
    query = str(result.get("query") or "")
    lanes = list(result.get("lanes") or [])
    answered = [lane for lane in lanes if lane.get("total") not in (None, "") and int(lane["total"] or 0) > 0]
    total = sum(int(lane.get("total") or 0) for lane in answered)
    units = {"devices": "家公司/品牌", "trials": "条试验", "papers": "篇论文", "patents": "条专利"}

    def lane_key(lane: Mapping[str, Any]) -> str:
        # The cards title themselves with `lane["key"]`; the first version looked for "name"/"lane"/"label" and printed 「2,235 条、203 条」
        # with no names at all.
        return str(lane.get("key") or "")

    def lane_label(lane: Mapping[str, Any]) -> str:
        key = str(lane.get("key") or "")
        return LANE_NAME_ZH.get(key) or str(lane.get("label") or key)
    if not answered:
        return (f'<p class="verdict">四条线都没有命中「{esc(query)}」。'
                '这不等于库里没有——每条线只查它自己那一列（公司名、试验标题、论文标题、专利申请人），'
                '写法不同就会漏。下面的卡片写着每条线各自查了什么。</p>')
    # An identifier answers in a different unit than a name: 「K213506」 matched a submission, not a company. Saying 「1 家公司/品牌」 about a
    # clearance number is the kind of small lie that makes a page feel wrong without anyone being able to say why.
    import re as _re

    looks_like_id = bool(_re.fullmatch(r"(K|DEN|PMA)?\d{5,}", str(query).strip().upper() or ""))
    if looks_like_id:
        units = {"devices": "处编号命中", "trials": "条试验", "papers": "篇论文", "patents": "条专利"}
    biggest = max(answered, key=lambda lane: int(lane.get("total") or 0))
    parts = "、".join(f'{esc(lane_label(lane))} {n(int(lane.get("total") or 0))} {units.get(lane_key(lane), "条")}'
                      for lane in answered)
    # What the query looks like, decided by the size of the device lane: it searches company and brand names.
    device_lane = next((lane for lane in lanes if lane_key(lane) == "devices"), None)
    device_total = int((device_lane or {}).get("total") or 0)
    shape = ""
    if device_total > FAMILY_LIMIT:
        shape = (f' 其中 {n(device_total)} 家公司的名字里含这个词，所以它更像<b>领域词</b>——'
                 '想要按方向看，去 <a href="/areas">技术领域</a>；这里给的是逐条命中。')
    elif looks_like_id:
        shape = ' 这是一个编号，命中的是<b>批文或器械</b>，不是公司名——下面那张卡片里点进去就是器械档案。'
    elif 0 < device_total <= 1:
        shape = ' 只有一家公司/品牌的名字能对上，更像一个具体产品。'
    return (f'<p class="verdict">「{esc(query)}」在四条线上共 {n(total)} 处命中：{parts}。'
            f'最大的一条是 {esc(lane_label(biggest))}（{n(int(biggest.get("total") or 0))} '
            f'{units.get(lane_key(biggest), "条")}）。{shape}</p>')


def name_of(lane: Mapping[str, Any]) -> str:
    return str(lane.get("label") or lane.get("name") or lane.get("lane") or "")


def answer_page(result: Mapping[str, Any], *, alias_from: str = "") -> str:
    """One query, four lanes, on one page - with each lane's coverage stated next to its count.

    Round 63. Measured against the live site: the one box answered a query by redirecting to one lane, so "what does this
    site know about X" took four tries. Each card here is one lane's own answer, and a zero is explained rather than left
    looking like an absence.
    """
    from .answer import totals

    query = str(result.get("query") or "")
    if not result.get("available"):
        return layout(title="检索 · MedRadar",
                      body='<h1>检索</h1><p class="gap">没有输入查询词。</p>'
                           '<p><a href="/">回到首页</a></p>', active="")
    summary = totals(result)
    verdict_html = _answer_verdict(result, summary)
    cards = []
    for lane in result.get("lanes") or []:
        total = lane.get("total")
        if total is None:
            head = '<span class="muted">读不出来</span>'
        elif int(total) == 0:
            head = '<b>0 条</b> <span class="muted">（这条线里没有命中）</span>'
        else:
            head = f'<b>{n(int(total))}</b> 条'
        # 2026-12-14：结果行此前只是纯文本，读者看到公司名要复制出来再搜一次。有 `href` 的行现在直接可点
        # （器械线的行带 /company?q=… 或 /device?q=…；其它线暂时没有 href，照旧是纯文本）。
        def _row_html(row: Mapping[str, Any]) -> str:
            title = esc(str(row.get("title") or ""))
            href = str(row.get("href") or "")
            head = f'<a href="{esc(href)}">{title}</a>' if href else title
            extra = f'<span class="muted"> · {esc(str(row.get("extra") or ""))}</span>'
            return f'<li>{head}{extra}</li>'

        rows = "".join(_row_html(row) for row in (lane.get("rows") or []))
        listing = f'<ul class="small">{rows}</ul>' if rows else ""
        more = (f'<p class="small"><a href="{esc(str(lane.get("href") or ""))}">'
                f'在「{esc(LANE_NAME_ZH.get(str(lane.get("key") or ""), str(lane.get("key") or "")))}」页看全部 →</a></p>'
                if lane.get("href") else "")
        note = f'<p class="small muted">{esc(str(lane["note"]))}</p>' if lane.get("note") else ""
        cards.append(
            f'<div class="card"><h3>{esc(LANE_NAME_ZH.get(str(lane.get("key") or ""), str(lane.get("key") or "")))} · {head}</h3>'
            f'<p class="small muted">查的是{lane["searched"]}（来源：{lane["source"]}）</p>'
            f'{listing}{note}{more}</div>')
    if alias_from:
        try:
            from .aliases import CATEGORY_ALIASES as _cats_size

            _size = len(_cats_size)
        except Exception:  # noqa: BLE001
            _size = 0
        verdict_html = (
            f'<p class="small muted">你输入的是中文类别词「{esc(str(alias_from)[:30])}」，'
            f'这里按英文 <b>{esc(query)}</b> 查四路。中文类别对照是<b>手写的 {_size} 条</b>，不是词典——'
            '表外的词仍会落到「注册表是英文名」那一页，不会瞎猜。</p>') + verdict_html
    body = (_crumbs([("首页", "/"), ("检索", "")])
                + f'<h1>「{esc(query)}」在四条线上</h1>'
            f'{verdict_html}'
            # 2026-12-14：从「一个数字」到「下一步」。卡片里的行现在可点（公司/试验/论文），
            # 这里用一句话说清楚点了会去哪里 —— 读者不用自己猜每条线下该干什么。
            '<p class="small muted">接下来：点行里的标题 —— 公司 → 公司档案、试验 → 试验条目、论文 → 论文页；'
            '或点卡片底部的「看全部 →」进那一条线的完整列表。</p>'
            f'<p class="small muted">四条线各自独立回答，不合并、不排序、不相加：'
            f'{n(summary["answered"])} / {n(summary["lanes"])} 条线给出了数字。'
            '一条线为 0 不代表「没有」，先看那张卡片下面写的来源与覆盖。</p>'
            f'{"".join(cards)}'
            '<p class="small"><a href="/">换个词</a></p>')
    return layout(title=f"{query} · 检索 · MedRadar", body=body, active="")


def _excluded_block(radar_dir: Any) -> str:
    """`/ops` 上的「被挡掉的是哪些代码族」：把范围从一个数字变成能看见的东西。

    2026-12-14。上一块的「在范围 10 条 / 范围外 165 条」说明**有多少**被挡，说明不了**被挡的是什么**——
    而后者才决定要不要扩：近 30 天被挡最多的是几类耗材代码，同时里面也有影像与放疗（核磁、造影）这类核心设备。
    读者看到代码和样本标题才能判断，一个总数不能。

    只读，无上游请求；账本缺失时返回空串。
    """
    import json
    import os
    import sqlite3
    from collections import Counter
    from datetime import date, timedelta

    root = str(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    since = (date.today() - timedelta(days=30)).isoformat()
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=20)
        try:
            rows = connection.execute(
                "SELECT o.title, a.features, a.reasons FROM observation o"
                " JOIN admission_current a ON a.observation_id = o.observation_id"
                " WHERE o.source = 'openfda_recall' AND a.decision = 'EXCLUDED'"
                " AND o.published_at >= ?", (since,)).fetchall()
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return ""
    if not rows:
        return ""
    counts: Counter = Counter()
    samples: dict[str, str] = {}
    reasons: dict[str, str] = {}
    for title, features, reason in rows:
        code = ""
        try:
            parsed = json.loads(str(features or "{}"))
            screen = parsed.get("recall_screen") or {}
            code = str(screen.get("code") or "").strip()
        except ValueError:
            code = ""
        code = code or "(无代码)"
        counts[code] += 1
        if code not in samples:
            samples[code] = str(title or "").splitlines()[0][:64]
            # 被挡的理由 —— 这是「为什么没出现在雷达上」的直接答案，之前只在库里，谁也看不见。
            try:
                parsed_reason = json.loads(str(reason or "[]"))
                text = " ; ".join(str(item) for item in parsed_reason) if isinstance(parsed_reason, list) else str(parsed_reason)
            except ValueError:
                text = str(reason or "")
            reasons[code] = " ".join(text.split())[:96]
    top = counts.most_common(8)
    total_codes = len(counts)
    once = sum(1 for value in counts.values() if value == 1)
    items = "".join(
        f'<li><code>{esc(code)}</code> {n(count)} 条'
        f'<span class="muted small"> · {esc(samples.get(code, ""))}</span>'
        + (f'<br><span class="muted small">被挡理由：{esc(reasons.get(code, ""))}</span>'
           if reasons.get(code) else "")
        + '</li>'
        for code, count in top)
    return (
        '<div class="card"><h4>被挡掉的是哪些代码族（近 30 天召回）</h4>'
        f'<p class="small">共 {n(len(rows))} 条被挡，落在 <b>{n(total_codes)}</b> 个产品代码上，'
        f'其中 <b>{n(once)}</b> 个代码只出现一次（长尾）。频次最高的：</p>'
        f'<ul class="small" style="margin:4px 0 0 18px">{items}</ul>'
        '<p class="small muted">被挡最多的是耗材类代码；同时影像与放疗也在其中（例如核磁、血管造影）。'
        '要不要扩范围是产品决定，代价与开关见上一块——这里只把「被挡的是什么」摆出来，一个总数判断不了。</p>'
        '</div>')


def _event_keys(evidence: str, title: str, source: str) -> tuple[str | None, str | None]:
    """事件的编号，按**它自己来源的写法**取 —— 只认 FDA 的 K/P/Z 会漏掉大半。

    2026-12-14 的实测：只用一个 `[PKZ]\\d` 正则时，342 条安全事件里 209 条「编号读不出」；按来源分别处理之后
    只剩 11 条。MAUDE 的 `mdr_report_key` 是 8 位纯数字，BfArM 的号在 URL 的 `54286-26_kundeninfo` 里，
    gov.uk 与 Health Canada 用路径末段。**一个正则套六个来源**才是原来的缺陷。
    """
    import json
    import re

    text = f"{evidence or ''} {title or ''}"
    # 2026-12-14：**先看 URL 指哪条线。** 一条 openfda_recall 的证据（recall.json?search=product_res_number:Z-0316-2027）
    # 的引文里同时带着 mdr_report_key（51243983），按原顺序先取到了 mdr → 观测表里只有 recall:Z-0316-2027，
    # 于是这条被算成「对不上」。事件说自己来自哪条线，就该按那条线的号去配。
    if source == "openfda_recall" or "product_res_number" in text:
        match = re.search(r"product_res_number[:=]\s*([A-Za-z]-\d{4}-\d{4})", text)
        if match:
            return "fda", match.group(1).upper()
    if source == "openfda_maude" or "mdr_report_key" in text:
        match = re.search(r"mdr_report_key[:=]\s*(\d{6,10})", text)
        if match:
            return "mdr", match.group(1)
    if "bfarm" in source:
        match = re.search(r"/(\d{4,6}-\d{1,3})_kundeninfo", evidence or "", re.I)
        if match:
            return "bfarm", match.group(1)
    match = re.search(r"\b([PKZ]-?\d{4,7}(?:-\d{4})?)\b", text)
    if match:
        return "fda", match.group(1).upper()
    try:
        rows = json.loads(evidence or "[]")
        url = str((rows[0] or {}).get("url") or "") if rows else ""
    except ValueError:
        url = ""
    if url and (source.startswith("mhra") or "gov.uk" in url or "recalls-rappels" in url):
        slug = url.split("#")[-1] if "#" in url else url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
        if slug:
            return "slug", slug
    return None, None


def _observation_ids(value: str, head: str) -> list[str]:
    """一个事件编号在 `observation.source_record_id` 里可能的写法。

    2026-12-14。第一版只加了 `mdr:` 与 `bfarm:` 前缀，`K`/`P`/`Z` 都按裸编号查——于是 **recall 与 510(k) 全部对不上**，
    页面显示「能对上 25 条」而工具算的是 183。两个数打架，读者只会信更小的那个，然后认为系统是坏的。
    观测里的写法是 `510k:K260712` / `pma:P970004` / `recall:Z-0637-2027`。
    """
    key = (value or "").strip()
    if not key:
        return []
    if head == "mdr":
        return ["mdr:" + key, key]
    if head == "bfarm":
        return ["bfarm:" + key, key]
    prefix = {"K": "510k:", "P": "pma:", "Z": "recall:"}.get(key[:1].upper(), "")
    return [prefix + key, key] if prefix else [key]


def _plain_url(value: str) -> str:
    """URL 去掉 fragment 与 query —— gov.uk 把锚点写进 source_url，锚点后面的部分不是地址本身。"""
    return str(value or "").split("#")[0].split("?")[0].rstrip("/")


def _evidence_urls(evidence: str) -> list[str]:
    """事件证据里的 URL 列表（去 fragment/query）。ID 对不上时，URL 是唯一能连上观测的东西。"""
    import json
    import re

    out: list[str] = []
    try:
        rows = json.loads(evidence or "[]")
    except ValueError:
        rows = []
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, dict):
                url = _plain_url(str(row.get("url") or ""))
                if url:
                    out.append(url)
    if not out:
        match = re.search(r'"url":\s*"([^"]+)"', evidence or "")
        if match:
            cleaned = _plain_url(match.group(1))
            if cleaned:
                out.append(cleaned)
    return list(dict.fromkeys(out))


def _backing_block(radar_dir: Any) -> str:
    """`/ops` 上的「证据对账」：每条结论背后有没有一条能复核的观测。

    2026-12-14。这个区分此前只在 `tools/ops/event_observation_pairing.py` 里：342 条安全事件中 183 条能对上底层
    观测、159 条对不上；而「对不上」有三种完全不同的原因（范围外 / 证据里没有编号 / 编号写法不同），
    修法相反。页面给出前两个数，第三种要调上游 API 才能判，所以只说清楚去跑哪个工具。

    只读、缺库返回空串——`/ops` 是运维页，缺一块不等于整页 500。
    """
    import os
    import sqlite3

    root = str(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=20)
        try:
            events = connection.execute(
                "SELECT evidence_json, title, source_id FROM intel_event WHERE event_type = 'safety_event'"
            ).fetchall()
            if not events:
                return ""
            wanted: set[str] = set()
            keys: list[tuple[str, str] | None] = []
            url_pool: list[str] = []
            urls_per_event: list[list[str]] = []
            for evidence, title, source in events:
                head, value = _event_keys(str(evidence or ""), str(title or ""), str(source or ""))
                if head and value:
                    wanted.update(_observation_ids(value, head))
                    keys.append((head, value))
                else:
                    keys.append(None)
                found_urls = _evidence_urls(str(evidence or ""))
                urls_per_event.append(found_urls)
                url_pool.extend(found_urls)
            found: set[str] = set()
            if wanted:
                placeholders = ",".join("?" for _ in wanted)
                for (record,) in connection.execute(
                        f"SELECT source_record_id FROM observation WHERE source_record_id IN ({placeholders})",
                        tuple(wanted)):
                    found.add(str(record))
            # 2026-12-14 — **ID 对不上的那 56 条，观测其实就在库里，只是编号不透明。**
            #
            # 实测：MHRA 存的是 `41397028`，FDA 预警存的是 UUID，Health Canada 存的是 `NID:82214`——事件这一端
            # 拿到的是 URL，两边没有共同的编号。但 `observation.source_url` 与事件的 evidence URL 是同一个地址，
            # 而用编号配对时这 56 条会被算成「对不上」，读者据此以为这些结论没有底层证据。
            # 所以 ID 落空时再按 URL 配一次（去掉 fragment 与 query，gov.uk 的锚点存在 source_url 里）。
            url_found: set[str] = set()
            # Every unique evidence URL gets a chance to pair.  An earlier
            # `[:200]` guard silently dropped two MHRA alerts on 2026-12-30
            # (202 unique bases at the time), undercounting the page by two.
            # Batch instead of truncating: 128 bases * two predicates = 256
            # bound parameters per query, below legacy SQLite's 999 limit.
            pool = list(dict.fromkeys(url_pool))
            if pool:
                try:
                    for start in range(0, len(pool), 128):
                        chunk = pool[start:start + 128]
                        conditions = " OR ".join(["source_url = ?", "source_url LIKE ?"] * len(chunk))
                        params: list[Any] = []
                        for candidate in chunk:
                            params.extend([candidate, candidate + "#%"])
                        for (record,) in connection.execute(
                                f"SELECT source_url FROM observation WHERE {conditions}", tuple(params)):
                            url_found.add(_plain_url(str(record)))
                except sqlite3.Error:
                    # 账本里没有 source_url 这一列时，URL 配对不可用 —— 退回到只看编号，而不是让整块消失。
                    url_found = set()
            paired = 0
            paired_flags: list[bool] = []
            unpaired_by_source: dict[str, int] = {}
            for index, item in enumerate(keys):
                by_id = bool(item) and any(candidate in found for candidate in _observation_ids(item[1], item[0]))
                by_url = any(candidate in url_found for candidate in urls_per_event[index])
                if by_id or by_url:
                    paired += 1
                    paired_flags.append(True)
                else:
                    paired_flags.append(False)
                    source_name = str(events[index][2] or "未知来源")
                    unpaired_by_source[source_name] = unpaired_by_source.get(source_name, 0) + 1
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return ""
    total = len(events)
    # 2026-12-14：「其中证据里没有编号」说的是**对不上的那些里**，不是全部事件里 —— 11 条没编号的事件靠 URL 已经配上了，
    # 把它们算进「对不上 0 条（其中没有编号 11 条）」自相矛盾。只数真正没配上且没编号的。
    unkeyed = sum(1 for index, item in enumerate(keys) if item is None and not paired_flags[index])
    unpaired = total - paired
    top_unpaired = sorted(unpaired_by_source.items(), key=lambda kv: -kv[1])[:3]
    breakdown = "、".join(f"{esc(name)} {n(count)} 条" for name, count in top_unpaired)
    return (
        '<div class="card"><h4>证据对账：每条结论背后有没有观测</h4>'
        f'<p class="small">安全事件 <b>{n(total)}</b> 条 · 能对上底层观测 <b>{n(paired)}</b> 条 · '
        f'对不上 {n(unpaired)} 条（其中证据里没有编号 {n(unkeyed)} 条）。</p>'
        + (f'<p class="small muted">对不上的按来源：{breakdown}。</p>' if breakdown else '')
        + '<p class="small muted">编号按**各个来源自己的写法**取：MAUDE 的 8 位 <code>mdr_report_key</code>、'
        'BfArM 的 Kundeninfo 号、gov.uk 与 Health Canada 的路径末段、FDA 的 K/P/Z 号。'
        '只认 K/P/Z 会把大半事件误判成「没有编号」。'
        '</p>'
        '<p class="small muted">配对走两条路：**编号精确匹配**（<code>510k:K…</code> / <code>pma:P…</code> / '
        '<code>recall:Z…</code> / <code>mdr:…</code> / <code>bfarm:…</code>），编号落空时再按 '
        '<code>source_url</code> 匹配。第二条是必须的：MHRA 存的是 <code>41397028</code>、FDA 预警存 UUID、'
        'Health Canada 存 <code>NID:82214</code>——观测的编号不透明，事件这一端只有 URL，两边没有共同编号。'
        '只按编号配对时那 56 条会被算成「对不上」（实测 157 条；加上 URL 配对之后 213 条）。</p>'
        '<p class="small muted">剩下的多数是 <b>采集缺口</b>，不是键空间问题：MAUDE 事件引用的 MDR 号在观测表里'
        '按编号和 URL 都查不到。这类要补采集，改判定规则改不出来。</p>'
        '<p class="small muted">「对不上」有三种原因，修法相反：<b>产品代码不在监控范围</b>（范围问题）、'
        '<b>证据里没有编号</b>（抽取问题）、<b>编号写法不同</b>（键空间问题）。'
        '要判定是哪一种，跑 <code>python tools/ops/scope_audit.py</code> 与 '
        '<code>python tools/ops/event_observation_pairing.py</code>——它们会调上游取 product_code，页面此处不做。</p>'
        '</div>')


def _scope_block(radar_dir: Any) -> str:
    """`/ops` 上的「召回范围」：现在监控多宽、最近 30 天因此挡掉了多少。

    2026-12-14。这个数字一直只存在于 `tools/ops/scope_switch.py` 和我的测量记录里，页面上看不到 —— 于是「为什么
    某条召回没出现在雷达上」这个问题，读者只能猜。工具测过：近 30 天在范围 10 条、范围外 211 条。

    刻意只读：**扩范围是产品决定**，页面给出现状、代价和开关名字，不提供一键改。写操作需要重启服务才生效，
    一个页内按钮会让你以为点完就生效了。
    """
    import os
    import sqlite3
    from datetime import date, timedelta

    root = str(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    since = (date.today() - timedelta(days=30)).isoformat()
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=20)
        try:
            inside, outside = connection.execute(
                "SELECT sum(CASE WHEN a.decision != 'EXCLUDED' THEN 1 ELSE 0 END),"
                "       sum(CASE WHEN a.decision = 'EXCLUDED' THEN 1 ELSE 0 END)"
                " FROM observation o JOIN admission_current a ON a.observation_id = o.observation_id"
                " WHERE o.source = 'openfda_recall' AND o.published_at >= ?", (since,)).fetchone()
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return ""
    if inside is None and outside is None:
        return ""
    inside = int(inside or 0)
    outside = int(outside or 0)
    switch = os.environ.get("MEDRADAR_RECALL_SCOPE_CLASSES")
    state = (f'已打开：{esc(switch)}' if switch else '未打开（只用 29 个产品代码）')
    return (
        '<div class="card"><h4>召回范围：现在监控多宽</h4>'
        f'<p class="small">近 30 天（自 {esc(since)}）召回：<b>在范围 {n(inside)} 条</b> · '
        f'范围外 {n(outside)} 条。</p>'
        '<p class="small muted">采集按 FDA 的 <b>product_code</b> 白名单走，事件层不按这个白名单过滤，'
        '所以「某条召回没出现在雷达上」通常是范围问题，不是采集失败——'
        '范围外的产品代码族（例如影像、放疗）里也有磁共振与血管造影这类核心设备。</p>'
        f'<p class="small">开关：<code>MEDRADAR_RECALL_SCOPE_CLASSES</code> · 当前 {state}。</p>'
        '<p class="small muted">打开前先量代价：<code>python tools/ops/scope_switch.py</code> 会同时打出'
        '「开关关」与「按当前设置」两种视图下的条数差。改环境变量需要重启服务才生效，'
        '所以这里不给按钮——一个点完其实没生效的按钮，比没有按钮更糟。</p>'
        '</div>')


_DECISION_ZH = {"FEED": "进事件流", "REVIEW": "进复核队列", "EXCLUDED": "被挡"}
_TIER_ZH = {"HIGH_RELEVANCE": "高相关", "LOW_RELEVANCE": "低相关",
            "IRRELEVANT": "不相关", "NEEDS_REVIEW": "待复核", "UNKNOWN": "未知"}


def _admission_block(radar_dir: Any) -> str:
    """`/ops` 上的「准入判定」：多少条观测进了事件流 / 留复核 / 被挡，被挡的原因是哪些。

    2026-12-14。`admission_current` 是已经算好的能力（每条观测一个 decision + tier + reasons），
    但 `/ops` 之前只展示了「召回范围」（product_code 白名单）—— 准入判定在页面上一个词都找不到。
    读者只能看到事件流里有东西，看不到「被挡住的是什么、为什么」。

    只读；账本缺失或表不存在时返回空串（不改变页面其余部分）。
    """
    import json
    import os
    import sqlite3
    from collections import Counter

    root = str(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=15)
        try:
            rows = connection.execute(
                "SELECT decision, tier, COUNT(*) FROM admission_current GROUP BY 1, 2").fetchall()
            reasons_rows = connection.execute(
                "SELECT reasons FROM admission_current WHERE decision = 'EXCLUDED'").fetchall()
            version = connection.execute(
                "SELECT MAX(admission_version) FROM admission_current").fetchone()[0]
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return ""
    if not rows:
        return ""
    by_decision: dict[str, int] = {}
    by_tier: dict[str, int] = {}
    for decision, tier, count in rows:
        by_decision[str(decision or "")] = by_decision.get(str(decision or ""), 0) + int(count or 0)
        by_tier[str(tier or "")] = by_tier.get(str(tier or ""), 0) + int(count or 0)
    total = sum(by_decision.values())
    head = " · ".join(
        f"{_DECISION_ZH.get(name, name)}（{name}） {n(by_decision.get(name, 0))}"
        for name in ("FEED", "REVIEW", "EXCLUDED") if name in by_decision)
    tiers = " · ".join(
        f"{_TIER_ZH.get(name, name)}（{name}） {n(count)}"
        for name, count in sorted(by_tier.items(), key=lambda kv: -kv[1]))
    reasons: Counter[str] = Counter()
    for (raw,) in reasons_rows:
        try:
            items = json.loads(raw or "[]")
        except ValueError:
            items = []
        if isinstance(items, list):
            for item in items:
                text = str(item or "").strip()
                if text:
                    reasons[text] += 1
    top = "".join(
        f'<li>{esc(text)} —— {n(count)} 条</li>' for text, count in reasons.most_common(5))
    return (
        '<div class="card"><h4>准入判定：什么进了事件流，什么被挡</h4>'
        f'<p class="small">已判定 <b>{n(total)}</b> 条观测'
        + (f'（判定版本 {esc(str(version))}）' if version not in (None, "") else "")
        + f'：{head}。</p>'
        f'<p class="small muted">按档位：{tiers}。</p>'
        + (f'<p class="small">被挡的原因（观测条数前 5）：</p>'
           f'<ul class="small">{top}</ul>' if top else '')
        + '<p class="small muted">被挡不等于不存在 —— 它们仍在库里，只是不进事件流。'
          '口径：每条观测一个 decision + tier + reasons（<code>admission_current</code>）。</p>'
          '</div>')


def _stable_domain_ready(radar_dir: Any = None) -> bool:
    """True when domain_preflight recorded the stable HTTPS entry as ready."""
    from .paper_abstract import default_radar_dir
    try:
        base = Path(str(radar_dir or default_radar_dir()))
        state = json.loads((base / "domain_state.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - missing state means not proven ready
        return False
    return bool(isinstance(state, dict) and state.get("ready"))


def _access_health_block(radar_dir: Any) -> str:
    """One line at the top of /ops: is today's entry worth handing to anyone?

    Round 58. The measurement lived in a document, so a reader had to remember 39 changes / 18.8 minutes and apply it
    themselves. It is a property of today's entry, and the page can state it.
    """
    from .access_health import verdict

    if _stable_domain_ready(radar_dir):
        return ('<p class="small" style="color:#166534"><b>当前公开入口：</b>'
                '<a href="https://medradar.icu/">https://medradar.icu/</a>（稳定地址，匿名 HTTPS 只读）。'
                '下方动态隧道只作历史/备用记录，不是当前入口。</p>')
    try:
        data = verdict(radar_dir)
    except Exception:  # noqa: BLE001 - a missing history is not a reason to fail the page
        return ""
    if data.get("citable") is None:
        return (f'<p class="small muted">入口可引用性：{esc(str(data.get("reason")))}'
                '（没有换址记录，所以这一项不给结论）</p>')
    if data["citable"]:
        return (f'<p class="small" style="color:#166534"><b>入口可引用：</b>{esc(data["reason"])}。</p>')
    return (f'<p class="small" style="color:#b45309"><b>入口今天不可引用：</b>{esc(data["reason"])}。'
            '要一个能长期发出去的地址，只有三条路（域名 / 放行 443 / 固定子域），见下方「想要一个不会每 20 分钟换一次的地址」。</p>')


#: 夜间账本的计数器 key → 中文。2026-12-14 实测 nightly.jsonl 里出现过的 key 与次数：
#: st 22 · requests 22 · blocked 22 · net 12 · errors 12 · stored 11 · indexed 11 · papers 11 · swept 11 ·
#: pending 11 · companies 11 · restricted 10 · with_abstract 9 · records 9 · retryable 9 · recovered 9 ·
#: missed 9 · gap 2。`st` 的含义不确定，**不猜**（没有中文标签就原样显示）。
DELTA_KEY_ZH = {
    "papers": "论文",
    "indexed": "已建索引",
    "stored": "已存",
    "restricted": "受限",
    "swept": "已扫描",
    "pending": "待处理",
    "net": "净增",
    "errors": "出错",
    "requests": "请求数",
    "blocked": "被挡",
    "companies": "公司数",
    "with_abstract": "有摘要",
    "records": "记录数",
    "retryable": "可重试",
    "recovered": "已恢复",
    "missed": "未命中",
    "gap": "缺口",
}


def _delta_cells(row: Mapping[str, Any]) -> str:
    """One step's numbers, judged by `delta_view.classify` and then worded for the page.

    Round 59: `/ops` and `/sources` each decided for themselves what a zero change meant. Two renderers of one rule is how
    the bucket list drifted in round 35, so the decision moved to `delta_view` and only the wording differs here.
    """
    from .delta_view import classify

    # Round 659b. **A step's count can be a decimal, and `n()` truncates it.**
    #
    # `n()` renders `f"{int(value):,}"` — right for row counts, wrong for `free_gb 7.68`, which came out as `7`.
    # Global `n()` stays as it is (471 call sites, nearly all of them integers); this table formats its own.
    # The decimal case only became visible after the nightly's `num()` stopped eating the point, so a reader
    # watching the ledger would have seen `768` → `7` and had no way to tell that 7.68 was the truth.
    def _step_number(value: Any) -> str:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return n(value)
        if number.is_integer():
            return n(int(number))
        return f"{number:,.2f}".rstrip("0").rstrip(".")

    parts = []
    for item in classify(row.get("counts"), row.get("change")):
        key, value = item["key"], item["value"]
        # 2026-12-14：计数器的键是夜间账本里的英文名（net / errors / requests / blocked / stored / restricted /
        # swept / pending / indexed / papers / companies / with_abstract / records / retryable / recovered / missed）。
        # 之前直接印「net 0 持平 · errors 2 持平」。中文标签在前、key 原样保留（/ops 与导出的 JSON 用同一个 key）。
        _zh = DELTA_KEY_ZH.get(str(key))
        key_label = f"{_zh}（{esc(str(key))}）" if _zh else esc(str(key))
        if item["kind"] == "flat":
            parts.append(f'{key_label} {_step_number(value)} <span class="muted">持平</span>')
        elif item["kind"] == "moved" and item["delta"] is not None:
            sign = "+" if item["delta"] > 0 else "\u2212"
            parts.append(f'{key_label} {_step_number(value)} '
                         f'<span class="muted">{sign}{_step_number(abs(item["delta"]))}</span>')
        elif item["kind"] == "uncomparable":
            parts.append(f'{key_label} {_step_number(value)} <span class="muted">无上次可比</span>')
        else:
            parts.append(f'{key_label} —')
    return " · ".join(parts)


def _night_deltas(night: Mapping[str, Any]) -> str:
    """Which steps moved last night, and which reported ok without producing anything.

    Round 46. The ledger used to carry a tick per step, so a lane that stored nothing for six nights looked exactly like a
    working one. A step whose counts did not change is reported as 持平, not as healthy - the page cannot tell "no new data
    at the source" from "the source stopped moving", and saying 持平 is more honest than showing a tick.
    """
    rows = night.get("deltas") or []
    if not rows:
        return ""
    html_rows = []
    for row in rows:
        html_rows.append(f'<tr><td><code>{esc(str(row["step"]))}</code></td>'
                         f'<td class="small">{_delta_cells(row)}</td></tr>')
    compared = rows[0].get("compared_with") or ""
    return ('<h3>每一步产出了什么</h3>'
            # Round 659. **One order-of-magnitude jump needs a note, or it reads as an incident.**
            #
            # `disk preflight` reported `free_gb 768` until 2026-12-10, because the nightly's `num()` shell helper
            # used `tr -dc '0-9'` and deleted the decimal point (`7.68` → `768`, `+4.29` → `+429`). The fix is in
            # `deploy/preprint_nightly.sh`, but the ledger keeps history: the next night writes `7.68`, and the
            # 「相对上次的变化」 column will show a drop of about 760 GB on a 59 GB disk with no explanation — the
            # reader's reasonable conclusion is that something ate the disk.
            '<table><thead><tr><th>步骤</th><th>本次计数与相对上次的变化</th></tr></thead>'
            f'<tbody>{"".join(html_rows)}</tbody></table>'
            f'<p class="small muted">对比上一次运行{f"（{esc(str(compared))}" + "）" if compared else ""}。'
            '「持平」意味着这一步跑了但数量没变——可能是源没有新数据，也可能是源已经不动了；'
            '这一页区分不了这两者，但把「持平」写出来比显示一个勾要诚实。</p>'
            '<p class="small muted"><b>2026-12-10 之前带小数的计数是错的。</b>'
            '夜间脚本里的取数函数用 <code>tr -dc \'0-9\'</code> 去掉小数点，'
            '<code>7.68</code> 被记成 <code>768</code>、<code>+4.29</code> 记成 <code>+429</code>，'
            '所以那一栏的「相对上次变化」会在修复后出现一次约 100 倍的跳变。'
            '那不是磁盘出事了，是那一格以前多印了两位数字。整数计数（行数、篇数）不受影响。</p>')


def _night_summary(night: Mapping[str, Any]) -> str:
    """One line at the top of /ops: did the night run, how long ago, and how many steps went wrong.

    The detail table already existed at the bottom of the page; answering "is the machinery alive" required scrolling
    through four other blocks and counting rows. A maintainer's first question deserves the first line - and the answer
    has to be a verdict, not a table.
    """
    if not night:
        return ""
    if not night.get("available"):
        return ('<div class="card"><p><b>夜间任务：</b>还没有任何记录。'
                '第一次记录会在下一个 04:20 之后出现。</p></div>')

    from datetime import datetime as _dt, timezone as _tz

    run = str(night.get("run") or "")
    steps = list(night.get("steps") or [])
    # Count from the loader's full list, not from the window: measured 2026-11-30, a run with one failed step outside the
    # last-20 window reported 「全部步骤 ok · 非 ok 0」 because every count here was derived from the slice.
    warns = [str(name) for name in (night.get("failed") or [])]
    if not warns:
        warns = [str(step.get("step")) for step in steps if not step.get("ok")]
    hours = None
    try:
        # The loader used to hand over "2026-11-29 20:31:01" (space) while this parsed with %H:%M:%S after a literal
        # "T": the age silently became "时间读不出来". Accept both, because both have existed in this file's history.
        stamp = _dt.strptime(run[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=_tz.utc)
        hours = (_dt.now(_tz.utc) - stamp).total_seconds() / 3600.0
    except ValueError:
        pass

    # Three states, and the difference between them matters: not run, ran with warnings, ran clean.
    if night.get("interrupted"):
        verdict, tone = "被中断（账本里没有 done）", "bad"
    elif hours is not None and hours > 26:
        verdict, tone = f"已经 {hours:.0f} 小时没有新的运行", "bad"
    elif warns:
        verdict, tone = f"跑完了，但 {len(warns)} 步不是 ok", "warn"
    else:
        verdict, tone = "跑完了，全部步骤 ok", "ok"

    age = f"{hours:.0f} 小时前" if hours is not None else "时间读不出来"
    total = int(night.get("total_steps") or len(steps))
    steps_label = (f'显示最近 {n(len(steps))} 步，共 {n(total)} 步' if night.get("truncated")
                   else f'{n(total)} 步')
    detail = (f'开始于 {esc(run[:16].replace("T", " "))} UTC（{age}）· '
              f'{steps_label} · 非 ok {n(len(warns))}')
    if warns:
        shown = "、".join(esc(name) for name in warns[:6])
        detail += f'<br><span class="small muted">不是 ok 的步骤：{shown}'
        detail += f" 等 {len(warns)} 步" if len(warns) > 6 else ""
        detail += "</span>"
    colour = {"ok": "var(--muted)", "warn": "var(--warn)", "bad": "var(--bad)"}.get(tone, "var(--muted)")
    return (f'<div class="card"><p><b>夜间任务：</b>'
            f'<span style="color:{colour}">{esc(verdict)}</span><br>'
            f'<span class="small muted">{detail}</span></p></div>')


#: Round 473. The one store every module-level page shares. A connection opened per request cannot be made
#: while a writer holds the file, which is what took /trials down for 42,430 retries.

def _reference_store():
    """The reference store for module-level page functions, **opened once per process**.

    `_store()` inside `pages_router` closes over `service`; a module-level page function cannot call it. Rounds 15, 20 and
    21 each shipped a page that assumed otherwise, and each time the test passed because it monkeypatched a name that does
    not exist at module scope. This reads the same environment variable the deployment sets.

    Round 473. **A new connection per request is what took `/trials` down.** Measured 2026-12-08 18:34-18:44:
    `/trials` answered **500 five times out of five** in 0.51 s each at load 0.50, while `/areas`, `/sources`, `/voices`
    and `/` read the same store and answered **200 in 0.05 s**. The difference is here: those pages hold the store the
    service opened at startup, and the four call sites that use this function opened a **fresh** `UdiReference` on every
    request.

    `reference.py`'s own comment at line 264 records the whole mechanism from a production failure in round 45: 「the
    store was written while the service held it open, and from 20:59:40 every page that needed a **new** connection
    failed with `sqlite3.OperationalError: unable to open database file`」, and 「A restart cleared it」. Measured this
    round: `medradar-intel-pipeline.service` had been writing for **31 minutes** and the retry trail beside that comment
    held **42,430** entries, the counter past 226. So it was not the schema version (3 = 3), not permissions, not disk
    (11 GB free) and not a lock held by the web process (no `.db` descriptor open) - it was the writer, and only the
    pages that had to *open* the file felt it.

    So the connection is opened once and reused, which is what every healthy neighbour already does.
    """
    import os as _os
    from pathlib import Path as _Path

    # Round 477b. **Reverted to one connection per call.** Caching it made two threads share one `sqlite3`
    # connection and the worker went `status=11/SEGV`. The cache is not the fix until it is thread-local.
    from .reference import UdiReference

    path = _Path(_os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db")
    if not path.is_file():
        return None
    try:
        return UdiReference(str(path))
    except Exception:  # noqa: BLE001 - a store that will not open is a gap, not a crash
        return None


def _header_safe(value: str) -> str:
    """Percent-encode a header value: HTTP headers are latin-1, and a Chinese direction name raised
    UnicodeEncodeError inside the ASGI layer - every scoped export returned 500 (measured 2026-11-30)."""
    from urllib.parse import quote

    return quote(str(value), safe="")


def trials_page(limit: int = 50, direction: str = "", query: str = "", scope: str = "",
                 condition: str = "") -> str:
    """Who is developing what right now - from the trial registry, not from patents.

    Audit 21 asked for a third substitute lane that is code-only and is actually about invention. Device trials answer
    the question directly: 267 recruiting and 182 active-not-recruiting rows here, each naming a sponsor and often the
    device it tests.

    What this is not: **not all device trials.** The table was filled by searching 30 company names (measured
    2026-11-30), so a company nobody searched for is absent - and absence here is "we did not look", not "no trials".
    The page says so before the table, because that distinction is the whole reason this project keeps the number and
    the denominator together.
    """
    store = _reference_store()
    if store is None:
        return layout(title="在研试验 · MedRadar",
                      body=("<h1>在研试验</h1>" + gap_note("device_index_absent")), active="sources")
    try:
        def count(sql: str, params: tuple = ()) -> int:
            return int(store.conn.execute(sql, params).fetchone()[0] or 0)

        total = count("SELECT COUNT(*) FROM trial")
        active = count("SELECT COUNT(*) FROM trial WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')")
        keys = count("SELECT COUNT(DISTINCT query_key) FROM trial")
        span = store.conn.execute("SELECT MIN(start_date), MAX(start_date) FROM trial").fetchone()
        # Round 32: the two denominators the conclusion sentence needs - who the rows belong to, and how many names the table was filled from.
        # Named `_count` on purpose: the page later assigns `sponsors` to the table rows, and my first version called the verdict after that,
        # which formatted a list as an int (`TypeError: unsupported format string passed to list.__format__`) and 500'd the page.
        sponsor_count = count("SELECT COUNT(DISTINCT lead_sponsor) FROM trial")
        study_count = count("SELECT COUNT(DISTINCT nct_id) FROM trial")
        try:
            searched = count("SELECT COUNT(DISTINCT query_key) FROM trial")
        except Exception:  # noqa: BLE001 - an older table without query_key still renders the rest
            searched = 0
        by_status = store.conn.execute(
            "SELECT status, COUNT(*) FROM trial GROUP BY 1 ORDER BY 2 DESC LIMIT 8").fetchall()
        # Direction filter, applied in SQL only when the label is a known bucket - an unknown label must not silently
        # return everything, which would look like "this direction has N trials" when it has none.
        from .trial_buckets import BUCKETS as _BUCKETS

        requested = str(direction or "").strip()
        # An unknown label must not silently show everything: that reads as "this direction has all of them". It gets a
        # stated gap instead, and the full list stays reachable below it.
        unknown_direction = bool(requested) and requested not in _BUCKETS
        chosen = "" if unknown_direction else requested
        # Round 189: `trial` holds one row per (query_key, trial), so the same study appears once per search that found it - measured on
        # the live page: 50 NCT numbers listed, 49 distinct. The list is deduped by nct_id here (MAX() picks a value, it does not invent
        # one) and the count that was collapsed is kept, because a silently shorter list is indistinguishable from a smaller register.
        # Round 682. **Probe for the column instead of assuming it.**
        #
        # Round 681 tried to add the indication to this SELECT and failed six times: five hand-written
        # CREATE TABLE trial statements live in tests/test_radar_intel_sources.py, each an independent copy, and a
        # schema change has to reach all five or the query dies with "no such column" on whichever fixture ran
        # next. That is a test-infrastructure defect, not a product one, and fixing it is a separate job.
        #
        # What a reader needs is the filter, not the column name in a SELECT list. When the column exists (it does
        # on production — 7,879 of 12,294 rows since rounds 679–680) the query selects it and the page can filter
        # and show it. When a store lacks it, the whole indication lane is omitted and the page says why, which is
        # the same rule every other optional table here already follows.
        try:
            _trial_cols = {str(r[1]) for r in store.conn.execute("PRAGMA table_info(trial)").fetchall()}
        except Exception:  # noqa: BLE001 - no trial table at all: the page's own gap note covers it
            _trial_cols = set()
        _has_cond = "condition" in _trial_cols
        _cond_select = ", MAX(condition)" if _has_cond else ""
        active_rows = store.conn.execute(
            "SELECT MAX(lead_sponsor), MAX(title), MAX(start_date), MAX(status), MAX(phase), MAX(enrollment),"
            " MAX(countries), nct_id, MAX(interventions)" + _cond_select +
            " FROM trial WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')"
            " GROUP BY nct_id ORDER BY MAX(COALESCE(start_date, '')) DESC", ()).fetchall()
        if not _has_cond:
            active_rows = [tuple(row) + (None,) for row in active_rows]
        # Round 682. The condition filter. Substring, because the registry writes lists
        # ("Sudden Cardiac Death; Arrhythmia; Heart Failure") and an exact match would miss every study naming the
        # term second in its cell.
        _cond_want = str(condition or "").strip() if _has_cond else ""
        if _cond_want:
            _needle = _cond_want.casefold()
            active_rows = [row for row in active_rows if _needle in str(row[9] or "").casefold()]
        _rows_before_scope = len(active_rows)
        if scope == "attributable":
            # Round 196: 950 of 2,656 studies were matched only by a generic search term (COLLEGE, ORTHO, SMITH...) and belong to no company.
            # This view keeps only the studies that at least one **company-name** term matched.
            from .trials import GENERIC_QUERY_KEYS as _generic

            _keys = tuple(sorted(_generic))
            _marks = ",".join("?" * len(_keys))
            try:
                keep = {row[0] for row in store.conn.execute(
                    f"SELECT nct_id FROM trial WHERE query_key NOT IN ({_marks}) GROUP BY nct_id", _keys)}
                active_rows = [row for row in active_rows if str(row[7]) in keep]
            except Exception as error:  # noqa: BLE001 - the unfiltered list stays
                quiet.note("trials_scope@1663", error)
            _scope_kept = len(active_rows)   # before the display limit, so the note counts the population
        try:
            dupes_collapsed = int(store.conn.execute(
                "SELECT COUNT(*) - COUNT(DISTINCT nct_id) FROM trial "
                "WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')").fetchone()[0] or 0)
        except Exception as error:  # noqa: BLE001 - the list still renders
            quiet.note("trials_dedupe@1660", error)
            dupes_collapsed = 0
        if chosen:
            from .trial_buckets import buckets_for as _buckets_for

            active_rows = [row for row in active_rows if chosen in _buckets_for(row[8] or "")]
        # Round 80, audit 27: every link this site emitted for "go look up this company's trials" was `/trials?q=<name>`,
        # and this route never accepted `q` - so the link landed on the unfiltered list and silently ignored the name.
        # An action that goes nowhere is worse than no action: it looks like help.
        wanted = " ".join(str(query or "").split())
        before_name = len(active_rows)
        if wanted:
            needle = wanted.casefold()
            active_rows = [row for row in active_rows
                           if needle in str(row[2] or "").casefold()
                           or needle in str(row[1] or "").casefold()]
        matched = len(active_rows)
        # The count before the display cap. Round 40's population check caught this live: the 非器械 direction holds 55,
        # and the page said 「50 条」 because that is where the table stopped - a truncated view labelled as the total,
        # which is the defect this project keeps finding.
        matched_n = len(active_rows)
        active_rows = active_rows[:int(limit)]
        sponsors = store.conn.execute(
            "SELECT lead_sponsor, COUNT(*) FROM trial WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')"
            " GROUP BY 1 ORDER BY 2 DESC LIMIT 12").fetchall()
    finally:
        store.close()

    if not total:
        return layout(title="在研试验 · MedRadar",
                      body=("<h1>在研试验</h1>" + gap_note("trials_table_absent")), active="sources")

    # 2026-12-14：`/trials` 的「状态分布」之前印的是 ClinicalTrials 的裸枚举
    # （COMPLETED 7,793、TERMINATED 1,298、…）。中文标签在前、英文原代码保留（导出与 API 用同一个代码）。
    status_line = "、".join(
        (f"{TRIAL_STATUS_ZH.get(str(name), str(name))}（{esc(str(name))}） {n(value)}"
         if str(name) in TRIAL_STATUS_ZH else f"{esc(str(name))} {n(value)}")
        for name, value in by_status)
    chosen_label = str(direction or "").strip()
    narrowed = ""
    if unknown_direction:
        narrowed = (f'<p class="gap">没有「{esc(chosen_label)}」这个方向：'
                    f'方向表是固定的一组关键词分类（见下方列表），所以这里不会把它当成"全部"。</p>')
    elif chosen_label:
        shown_n = len(active_rows)
        capped = (f'，下表显示前 {n(shown_n)} 条' if matched_n > shown_n else "")
        # A machine-readable count, so a checker never has to parse the sentence below it. Measured 2026-11-30: the
        # population check read the prose, and a copy edit would have turned it silently into "unknown".
        capped = (f"，下表显示前 {n(shown_n)} 条" if matched_n > shown_n else "")
        narrowed = (
            f'<p class="small"><b>只看方向：{esc(chosen_label)}</b> · '
            f"{n(matched_n)} 条在研试验{capped}（关键词分类，不是官方产品码）· "
            f'<a href="/trials">看全部方向</a><br>'
            "导出这个方向："
            f'<a href="/download?kind=trials&amp;dir={esc(chosen_label)}&amp;format=md">Markdown</a> · '
            f'<a href="/download?kind=trials&amp;dir={esc(chosen_label)}&amp;format=csv">CSV</a> · '
            f'<a href="/download?kind=trials&amp;dir={esc(chosen_label)}&amp;format=json">JSON</a></p>'
        )

    # Round 80: after the direction chain, deliberately. Put before it, this `if` broke the
    # `if unknown_direction … elif chosen_label` chain and a bad direction silently lost its message. The first version was a bare `if` between `if unknown_direction`
    # and `elif chosen_label`, so it broke that chain and a bad direction silently lost its message.
    if wanted:
        shown_now = len(active_rows)
        narrowed += (f'<p class="small">按名称「{esc(wanted)}」在 {n(before_name)} 条在研试验里筛到 '
                     f'<b>{n(matched)}</b> 条'
                     + (f'，下表显示前 {n(shown_now)} 条' if matched > shown_now else '')
                     + '。这是按名称包含匹配，不是法定主体归属；没筛到不等于这家没有试验——'
                     '试验库是按 30 个公司名检索来的。</p>')
    if scope == "attributable":
        narrowed = (f'<p class="small"><b>只看能归属的：</b>'
                    f'从 {n(_rows_before_scope)} 条在研试验里留下 <b>{n(_scope_kept)}</b> 条，'
                    '条件是这个试验至少被一个<b>公司名</b>检索词命中过——泛词命中的那些不在这里。'
                    '<a href="/trials">看全部</a></p>') + narrowed
    # Round 553. **Third page, same defect: the explanation stood in front of the content.**
    #
    # Measured at 390x844 on the live `/trials`: the first screen was 130px of stats card, 20px of breadcrumbs, 40px of
    # heading, then **~400px of three explanatory paragraphs** — coverage scope, status distribution, attribution. The
    # first trial row began around 590px, so a reader on a phone met no trial at all on the screen where they arrived.
    # The page is **14.1 screens** long.
    #
    # `/daily` (round 546) and `/` (round 551) got this split already. Same rule here: keep the one sentence that says
    # what the page is, fold the three that say how it was built. Nothing is dropped — 「这不是全部器械试验」, the
    # deduplication note and the status counts are all still printed, one tap away, and they are the sentences a
    # sceptical reader opens first anyway.
    from . import daily as _daily

    lede_line = (f'<p class="lede">临床试验登记库里，正在招募或进行中的器械试验。'
                 f'这是"研发方向"最直接的证据：比专利早、比批文早，而且写着谁在做。</p>')
    method_blocks = (
        f'<p class="small muted"><b>覆盖口径：</b>这些是<b>按 {n(keys)} 个公司名检索</b>得到的 '
        f'{n(total)} 条试验（起始日期 {esc(str(span[0] or "?"))} 至 {esc(str(span[1] or "?"))}），'
        f'其中 <b>{n(active)}</b> 条仍在招募或进行中。'
        '<b>这不是全部器械试验</b>——没搜过的公司不在里面，这里的"没有"只代表"没查过"。'
        + (f'<br>下表已按试验号去重：库里同一个试验会因被多条检索命中而存多行，'
           f'这一屏合并了 <b>{n(dupes_collapsed)}</b> 行重复——所以条数会少于库里的行数，那是同一个试验，不是漏了。'
           if dupes_collapsed > 0 else '')
        + '</p>'
        f'<p class="small muted">状态分布：{status_line}</p>'
        + _trial_coverage_line(store)
        + _trial_attribution_line(store)
    )
    head = (narrowed + _crumbs([("首页", "/"), ("在研试验", "")])
            + '<h1>谁此刻在做什么</h1>'
            + lede_line
            + _daily._editor_notes(method_blocks))

    # Two more cuts, both with their rule printed: a keyword bucket is free-text matching, not an official product code,
    # and the share it does not classify is stated rather than dropped.
    # Round 35: the rule moved to `trial_buckets` because the measurement script kept its own copy and the two drifted
    # immediately (one dropped `ct `, measured 222 unclassified while the page said 184). One rule, one home.
    from .trial_buckets import summary as bucket_summary

    try:
        stats = bucket_summary(store.conn)
    except Exception:  # noqa: BLE001 - the rest of the page stands without this cut
        stats = {}
    bucket_counts = list((stats.get("counts") or {}).items())
    unknown = int(stats.get("residual") or 0)
    active_total = int(stats.get("active") or 0)
    naming_nothing = int(stats.get("naming_nothing") or 0)
    top_residual = list(stats.get("residual_words") or [])
    # A direction's count says nothing about whether it is heating up: the share started recently is what makes
    # "hottest" a claim about now rather than about all time.
    shares = stats.get("recent_share") or {}
    since = stats.get("recent_since_year")
    top_sponsors = stats.get("top_sponsors") or {}

    def _sponsor_cell(label: str) -> str:
        names = top_sponsors.get(label) or []
        if not names:
            return "—"
        return "、".join(f'{esc(str(name))} <span class="muted">{n(count)}</span>'
                         for name, count in names)

    bucket_rows = "".join(
        f'<tr><td><a href="/trials?dir={esc(label)}">{esc(label)}</a></td><td class="num">{n(value)}</td>'
        f'<td class="num">{("%.0f%%" % shares[label]) if shares.get(label) is not None else "—"}</td>'
        f'<td class="small">{_sponsor_cell(label)}</td></tr>'
        for label, value in bucket_counts)
    if unknown:
        share = f"（{stats['residual_share']:.0f}%）" if stats else ""
        # The ceiling, in numbers: rows that name no device at all can never be classified by adding words, and brand
        # names (Surpass, Novocart, Persona) are unbounded - so the residual will not go to zero, and saying so is part
        # of the answer rather than a caveat on it.
        nothing = (f'其中 <b>{n(naming_nothing)}</b> 条的 interventions 里根本没有可识别的器械或术式名词，'
                   "补词再补也覆盖不到；" if naming_nothing else "")
        residual_line = (f'没有被任何关键词命中的还有 <b>{n(unknown)}</b> 条{share}——'
                         + nothing
                         + "其余多为品牌名（Surpass、Novocart、Persona 之类），品牌名是开集，补不完。"
                         "所以这个残差不会归零，这是方法的界，不是数据的缺陷。")
    else:
        residual_line = f'<b>全部 {n(active_total)} 条</b>都被至少一个方向命中。'
    dated_note = (f'<p class="small muted">「近两年开始」按开始年份 ≥ {since} 计（本机日期）。'
                  f'{n(int(stats.get("dated") or 0))} 条有开始日期，' 
                  f'{n(active_total - int(stats.get("dated") or 0))} 条没有——'
                  '没有日期的不计入占比，所以占比的分母是有日期的那部分。'
                  '申办方按登记库里的字符串原样统计——同一集团可能以多个名字出现，所以那是「谁登记了这些试验」，'
                  '不是「几家公司在做」。</p>'
                  if since else "")
    residual_words_line = (
        '<p class="small muted">未分类里出现最多的词（下一轮补词表就照这个补）：'
        + "、".join(f"{esc(word)} {n(count)}" for word, count in top_residual) + "</p>"
        if top_residual else "")
    # Rendered whenever there are active trials at all: if nothing matched, that is exactly what a reader needs to see -
    # dropping the block would hide both the residual and the words that would fix the list (measured: a corpus with one
    # unmatched trial silently lost the whole section).
    table_html = (('<table><thead><tr><th>方向</th><th>在研试验</th><th>近两年开始</th><th>谁在做（在研最多 2 家）</th></tr></thead>'
                   f'<tbody>{bucket_rows}</tbody></table>') if bucket_rows
                  else '<p class="small">没有一条被上面这张词表命中——下面列出未分类里最多的词，'
                       '下次补词表就照它补。</p>')
    buckets = (
        '<div class="card"><h4>按技术方向（关键词分类，不是官方产品码）</h4>'
        + table_html
        + '<p class="small muted">分类规则是 <code>interventions</code> 自由文本里的关键词（膝/髋/脊柱/肩肘/足踝/齿科/'
        '机器人·导航/影像/心血管/创伤/创面/关节部件/非器械）。'
        '<b>一条试验可能命中多个方向</b>，所以各项相加不等于总数。'
        + residual_line
        + '表能分类的只有这么多，这是关键词法的上限，不是数据的上限。</p>'
        + dated_note
        + residual_words_line
        + '</div>') if active_total else ""

    by_year: dict[str, int] = {}
    # The start-date cut needs the raw rows; the bucket cut took its own copy inside trial_buckets.
    try:
        start_rows = store.conn.execute(
            "SELECT start_date FROM trial WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')").fetchall()
    except Exception:  # noqa: BLE001
        start_rows = []
    for (start,) in start_rows:
        year = str(start or "")[:4]
        if year.isdigit():
            by_year[year] = by_year.get(year, 0) + 1
    year_rows = "".join(f'<tr><td>{esc(year)}</td><td class="num">{n(by_year[year])}</td></tr>'
                        for year in sorted(by_year)[-8:])
    years = ('<div class="card"><h4>在研试验按开始年份</h4>'
             f'<table><thead><tr><th>开始年</th><th>在研</th></tr></thead><tbody>{year_rows}</tbody></table>'
             '<p class="small muted">最近几年的活跃试验最多，通常意味着这些是还在做的项目；'
             '早年开始却仍在招募的，往往是长周期随访研究。</p></div>' if year_rows else "")

    sponsor_rows = "".join(f'<tr><td>{esc(str(name))}</td><td class="num">{n(value)}</td></tr>'
                           for name, value in sponsors)
    sponsor_table = ('<div class="card"><h4>活跃试验最多的申办方</h4>'
                     '<table><thead><tr><th>申办方</th><th>在研</th></tr></thead>'
                     f'<tbody>{sponsor_rows}</tbody></table></div>' if sponsors else "")

    def phase_label(raw: Any) -> str:
        text = str(raw or "").strip()
        if not text or text == "NA":
            return "未分期"
        return text.replace("PHASE", "Phase ").replace("EARLY_", "早期 ")

    rows = "".join(
        f'<tr><td class="nw">{esc(str(start or ""))}</td>'
        f'<td>{esc(str(sponsor or ""))}<br><span class="small muted">{esc(str(title or "")[:90])}</span></td>'
        f'<td class="nw small">{esc(phase_label(phase))}</td>'
        f'<td class="num small">{esc(str(enrollment or ""))}</td>'
        f'<td class="small muted">{esc(str(countries or "")[:26])}</td>'
        # Round 682. The indication column, present only when the store has the field. A blank cell is the
        # trial's own omission (round 680 measured it against three other fields), so it renders as a dash.
        + (f'<td class="small muted">{esc(str(_cond or "—")[:40])}</td>' if _has_cond else "")
        + f'<td class="small muted">{_first_party_link("trial", nct)}</td></tr>'
        for sponsor, title, start, status, phase, enrollment, countries, nct, _iv, _cond in active_rows)
    # Round 682. `?condition=` narrows the list; the sentence says what it matched and what it does not claim.
    _cond_line = ""
    if _cond_want:
        _cond_line = (f'<p class="small"><b>只看适应症含「{esc(_cond_want)}」的：</b>'
                      f'筛到 <b>{n(len(active_rows))}</b> 条在研试验 · '
                      '<a href="/trials">看全部</a><br>'
                      '<span class="muted">这是<b>按文字包含</b>匹配 ClinicalTrials.gov 的 condition 字段，'
                      '不是医学分类。中文病名与英文病名在这个字段里是两串不同的字符，'
                      '所以这里只做字面匹配——用英文病名能搜到更多。</span></p>')
    table = ('<div class="card"><h4>最近开招/进行中的试验（前 ' + n(len(active_rows)) + ' 条）</h4>'
             '<table><thead><tr><th>起始</th><th>申办方 / 标题</th><th>分期</th><th>入组</th>'
             f'<th>国家</th>'
             + ('<th>适应症</th>' if _has_cond else "")
             + f'<th>登记号</th></tr></thead><tbody>{rows}</tbody></table></div>'
             if rows else "")
    page_meta = ""
    if chosen_label:
        page_meta = (f'<meta name="medradar-direction" content="{esc(chosen_label)}">'
                     f'<meta name="medradar-count" content="{matched_n}">')
    verdict = _trials_verdict(total, active, study_count, sponsor_count, span, searched)
    return layout(title="在研试验 · MedRadar", meta=page_meta,
                  body=(verdict + head + _cond_line + sponsor_table + buckets + years + table
                        + _source_line("reference_slim.db 的 trial 表（ClinicalTrials.gov 检索结果）")
                        + '<p class="small muted"><a href="/sources">← 数据覆盖</a></p>'),
                  active="sources")




def ops_page(*, data: Mapping[str, Any], build: Mapping[str, Any] | None = None,
             inventory: Sequence[Mapping[str, Any]] | None = None,
             night: Mapping[str, Any] | None = None,
             probe: Mapping[str, Any] | None = None,
             patent_days: Sequence[Mapping[str, Any]] | None = None,
             patent_nights: Sequence[Mapping[str, Any]] | None = None,
             patent_weeks: Mapping[str, Any] | None = None,
             tunnel_history: Sequence[Mapping[str, Any]] | None = None,
             radar_dir: Any = None,
             history: Mapping[str, Any] | None = None,
             precomputed: Sequence[Mapping[str, Any]] | None = None,
             count_units: str = "",
             outside_html: str | None = None) -> str:
    """The state a maintainer needs, kept off the page a reader uses.

    `/sources` answers "what does this tool know, and what does it not" for a reader. Everything about whether the
    machinery is healthy - materialised tables, the page-level self-check, the nightly steps, the deployed commit -
    moved here in round 197: eight blocks on one page meant the operator record sat in the middle of the coverage
    report, and both were harder to read for it.
    """
    materialised = data.get("materialised") or []
    stamp = (f'<p class="small muted">库存计数更新于 {esc(str(data.get("updated_at"))[:16])}。</p>'
             if data.get("updated_at") else "")
    _stable_ready = _stable_domain_ready(radar_dir)
    _tunnel_html = _tunnel_block(tunnel_history or [])
    _entry_html = _entry_block(radar_dir=radar_dir)
    _legacy_entry = ((_tunnel_html + _entry_html) if not _stable_ready else
                     '<details class="card"><summary>历史/备用动态隧道记录（不是当前入口）</summary>'
                     + _tunnel_html + _entry_html + '</details>')
    _entry_ask = "" if _stable_ready else _access_ask_block()
    body = f"""
<h1>运维状态</h1>
{_ops_index()}
{_ops_verdict(night or {}, probe or {}, build or {})}
{_access_health_block(radar_dir)}
{_night_summary(night or {})}
{_night_deltas(night or {})}
{_legacy_entry}
{_scope_block(radar_dir)}
{_admission_block(radar_dir)}
{_excluded_block(radar_dir)}
{_backing_block(radar_dir)}
{_domain_block(radar_dir)}
{_patent_nights_block(patent_nights)}
{_patent_weeks_block(patent_weeks)}
{_patent_window_block(radar_dir)}
{_patent_group_block()}
{_export_size_block(radar_dir)}
{_claims_block()}
{_health_summary_block(patent_nights, patent_weeks)}
{_last_green_block(radar_dir)}
{_honesty_handover_block()}
{_selfcheck_map_block()}
{_selfcheck_history_block(radar_dir)}
{_precomputed_block(precomputed or [])}
{_entry_ask}
<p class="lede">这台机器现在怎么样：部署的是哪个提交、自检过没过、物化表新不新、夜间任务做了什么。
读者要看「这个工具知道什么」，在 <a href="/sources">数据覆盖</a>。</p>
{_deploy_block(build or {})}
{_source_line("/srv/medradar/radar/DEPLOYED_SHA", "data/radar/deploy_state.json")}
{stamp}
{_materialised_block(materialised)}
{_source_line("reference_slim.db 的 materialised_at / <表名>")}
{_probe_block(probe)}
{_outside_block() if outside_html is None else outside_html}
{_source_line("tools/store_probe.py 的最近一次运行（release 内的 probe 摘要）")}
{_inventory_block(inventory or [])}
{_source_line("对每份数据的 stat()，不打开任何文件")}
{_night_block(night or {})}
{_source_line("data/radar/nightly.jsonl")}
{_patent_daily_block(patent_days or [])}
{_history_block(history or {})}
{_source_line("reference_slim.db 的 patent_fetch_attempt")}
<h2>自检怎么跑</h2>
<div class="card"><p class="muted small">
一条命令跑完**全部自检项**（数量会随工具增加而变，所以这里不写死）：<code>python3 &lt;release&gt;/tools/selfcheck.py</code>。失败那行旁边写着它意味着什么；
工作机上没有 live 路径的那几项报 <b>skip 并写明原因</b>，不报成失败。
</p></div>
"""
    # Round 198: rows-vs-records sits above the tables it describes, not in a footnote.
    #
    # Round 708. **But it was placed above the page's own `<h1>`.** Measured 2026-12-10 with
    # `read_page.py --heads` on `/ops`: the outline opened with
    #
    #     h2  计数口径：行数 ≠ 记录数       1443 chars
    #     h1  运维状态                     729 chars
    #
    # — a section heading before the page title it belongs to. The intent (「above the tables it describes」) is
    # right and is kept: the block still precedes every table. What it must not precede is the title, which is
    # what the browser's outline, a screen reader's heading list, and `--heads` all read first. Inserting right
    # after `<h1>` satisfies both: title, then the caveat, then the tables.
    if count_units:
        _h1_end = body.find("</h1>")
        body = (body[:_h1_end + 5] + count_units + body[_h1_end + 5:]
                if _h1_end >= 0 else count_units + body)
    # Round 91: the page a reader trusts most had no trail back. It is the one that explains 「行数 ≠ 记录数」, so its own numbers are now checked
    # too - see the ops-table block in tools/basis_check.py.
    return layout(title="运维状态 · MedRadar",
                  body=_crumbs([("首页", "/"), ("数据覆盖", "/sources"), ("运维状态", "")]) + body,
                  active="sources")


def _night_block(night: Mapping[str, Any]) -> str:
    """How the last nightly run went, step by step.

    Extracted from /sources in round 197 so the operator record lives on /ops. A run that never reached
    `done` was interrupted, and printing only "共 N 步" would present half an attempt as the night's work.
    """
    if night.get("available"):
        night_rows = "".join(
            f'<tr><td>{esc(str(step.get("step")))}</td>'
            f'<td>{"✓" if step.get("ok") else "✗"}</td>'
            f'<td class="muted small" data-census="derived">{esc(str(step.get("note") or ""))}</td>'
            f'<td class="muted small">{esc(str(step.get("at") or ""))}</td></tr>'
            for step in (night.get("steps") or []))
        # A run that never reached `done` was interrupted, and printing only "共 N 步" would present a
        # half-finished attempt as the night's work.
        # A rehearsal is real evidence but it is not the night's work, and the two looked identical.
        dry_note = (
            '<p class="gap"><b>这次是手动试跑</b>：不是定时任务执行的结果，'
            '用途是验证链路本身。它跑出的数字是真的，但不代表这一夜做了什么。</p>'
            if night.get("dry") else "")
        interrupted_note = (
            '<p class="gap"><b>这次运行没有跑完</b>：账本里没有 done 这一步，'
            '说明它被中断了（手动结束、超时或机器重启）。下面是它中断前做完的部分。</p>'
            if night.get("interrupted") else "")
        night_block = ('<h2 id="night">最近一次夜间任务</h2>'
                       f'<p class="muted small">开始于 {esc(str(night.get("run")))}，'
                       f'共 {n(night.get("count"))} 步。每一步都故意吞掉自己的失败——'
                       '抓不到源是正常的一夜，不是故障——所以这里列出每一步到底做了什么。</p>'
                       + dry_note + interrupted_note +
                       '<div class="card"><table><thead><tr><th>步骤</th><th>结果</th>'
                       f'<th>产出</th><th>时间</th></tr></thead><tbody>{night_rows}</tbody></table></div>')
    elif night:
        night_block = ('<h2 id="night">最近一次夜间任务</h2>'
                       '<p class="muted small">还没有记录过夜间任务。'
                       '第一次记录会在下一个 04:20 之后出现。</p>')
    else:
        night_block = ""
    return night_block



def _inventory_block(rows: Sequence[Mapping[str, Any]]) -> str:
    """Every dataset this deployment holds, with its age, in one table.

    Each page prints the age of what it shows; this is the only place that shows whether anything has *stopped*.
    A missing path says so rather than rendering a zero-byte row, and an absent column stays absent.
    """
    if not rows:
        return ""
    def _age(seconds: Any) -> str:
        if seconds is None:
            return "—"
        value = float(seconds)
        if value < 3600:
            return f"{value / 60:.0f} 分钟前"
        if value < 86400:
            return f"{value / 3600:.1f} 小时前"
        return f"{value / 86400:.1f} 天前"

    body_rows = []
    for row in rows:
        if not row.get("present"):
            body_rows.append(
                f'<tr><td>{esc(str(row.get("label")))}</td><td class="num">—</td>'
                f'<td class="num">—</td><td class="num">—</td>'
                f'<td class="muted small">文件不在（{esc(str(row.get("path")))}）</td></tr>')
            continue
        size = row.get("bytes")
        if size:
            size_text = f"{int(size) / (1024 * 1024):.1f} MB"
        elif row.get("files") is not None:
            # 第 293 轮实测：`data_inventory._walk` 按**文档后缀**过滤后计数（`_DOC_SUFFIXES`），
            # 而这一列写「个文件」。510(k) 语料每份存正文＋边车，文件数≠文档数。
            size_text = (f'≥{n(row.get("files"))} 个文档（只数到这里）' if row.get("files_capped")
                     else f'{n(row.get("files"))} 个文档')
        stale = row.get("stale")
        expected = row.get("expected_hours")
        # Say how often it is *supposed* to change. A bare age cannot be judged without it: 30 hours is fine for the
        # 510(k) archive and alarming for a file the nightly rebuilds.
        expected_note = (f'<br><span class="small muted">预期每 {int(expected)} 小时更新</span>'
                         if expected else '')
        flag = ' <span class="small" style="color:var(--bad)">已超过两倍预期</span>' if stale else ""
        body_rows.append(
            f'<tr><td>{esc(str(row.get("label")))}{flag}</td>'
            f'<td class="num" data-census="derived">{esc(size_text)}</td>'
            f'<td class="num" data-census="derived">{_age(row.get("age_seconds"))}{expected_note}</td>'
            f'<td class="muted small">{esc(str(row.get("purpose")))}</td></tr>')
    stale = [row for row in rows if row.get("present") and row.get("stale")]
    missing = [row for row in rows if not row.get("present")]
    note = ""
    if stale:
        # Per-dataset cycles: a static archive may sit for weeks, a nightly snapshot must not. A blanket window was wrong
        # in both directions and is now stated as a rule rather than restated as a number.
        note = ('<p class="small muted">标着「已超过两倍预期」的，是比它自己的更新周期慢了一倍以上的数据——'
                '每份数据的预期周期不同（批文语料是静态档案，快照每夜重建），判据跟着每一行走。'
                '慢成这样通常是夜间任务失败了，不代表数据本身有错。</p>')
    elif missing:
        note = ('<p class="small muted">有的路径不在：那份数据没有生成，或者不在这台机器上。'
                '这不是「没有数据」，是「没有那份文件」。</p>')
    return ('<h2 id="store">数据库存</h2>'
            '<p class="muted small">每份数据的体积、文档数与最后更新。只读 stat，不打开数据库，'
            '所以这张表不会锁住任何东西。</p>'
            '<div class="card"><table><thead><tr><th>数据</th><th>体积 / 文档数</th>'
            '<th>最后更新</th><th>回答什么</th></tr></thead><tbody>'
            + "".join(body_rows) + "</tbody></table></div>" + note)


def _patent_routes_note(lane: Mapping[str, Any]) -> str:
    """The three ways out, side by side, sorted by how fast each closes the gap.

    Round 57. The block listed three routes in prose, so a reader had to hold three costs in their head and guess the order.
    Two of the numbers are measured (depth: 174 records / 35 s / burst-limited; offline: the import path was drilled end to
    end in round 56) and one is not (EPO has never been run here), so that one says 「未实测」 instead of a plausible guess.
    """
    gap = lane.get("gap") or {}
    try:
        need = int(gap.get("need_records") or 0)
        deep = int(gap.get("deep_records") or 0)
        # Round 119: `2` here was the nightly budget, which is now `NIGHTLY_COMPANIES`. Both places said 2 and both were
        # planned around by a reader; one constant, so the sentence and the batch cannot disagree.
        per_night = NIGHTLY_COMPANIES * deep if deep else 0
    except (TypeError, ValueError):
        need, deep, per_night = 0, 0, 0
    if not need:
        return ""
    nights = int(need / per_night) + 1 if per_night else 0
    rows = [
        # (顺序, 路径, 需要什么, 成本, 预期增量, 现在的状态)
        ("1", "离线 bulk 导入",
         "一份 <code>g_patent.tsv.zip</code> + <code>g_assignee_disambiguated.tsv.zip</code>",
         "一次性导入，无网络、无限流",
         f"全量历史，远超 {n(need)} 条缺口",
         "导入路径已离线验证（见上）；等文件"),
        ("2", "Google Patents 深挖",
         "无（不需要凭据）",
         f"约 {n(deep)} 条/家、35 秒/家；一晚 {n(NIGHTLY_COMPANIES)} 家（约 {n(per_night)} 条）",
         f"补齐缺口约需 {n(int(need / deep) + 1) if deep else 0} 家，即约 {n(nights)} 晚".replace("0 晚", "—"),
         "可跑，但有突发上限（26 次请求后 503）"),
        ("3", "EPO OPS",
         "EPO OPS 开发者应用的客户端凭据（由站点管理员配置）",
         "配额内的正式接口",
         "未实测（本机没有凭据，从未跑过）",
         "等凭据"),
    ]
    body = "".join(
        f'<tr><td>{n(order)}</td><td>{esc(name)}</td><td class="small">{need_txt}</td>'
        f'<td class="small">{esc(cost)}</td><td class="small">{esc(gain)}</td>'
        f'<td class="small">{esc(state)}</td></tr>'
        for order, name, need_txt, cost, gain, state in rows)
    return ('<h4>三条路，按「离目标多快」排</h4>'
            '<table><thead><tr><th>#</th><th>路径</th><th>需要什么</th><th>成本</th>'
            '<th>预期增量</th><th>现在的状态</th></tr></thead>'
            f'<tbody>{body}</tbody></table>'
            '<p class="small muted">第 1 条最快也最省事：不需要凭据、不受限流，缺的只是一份文件。'
            '第 3 条从来没有在这台机器上跑过，所以它写「未实测」而不是给它一个好看的数字——'
            '有凭据之后再量，那时它可能排到第一。</p>')


def _patent_lane_block(lane: Mapping[str, Any]) -> str:
    """The patent lane: three populations, kept apart, and the measured reason it is thin.

    394 patents / 365 applicant records / 681 search hits is not one number, it is three - and only the middle one is
    evidence about who filed. Round 2 of the second 200: the lane has been stuck for months and the page said "还在补",
    which reads like work in progress rather than a source that refuses this host. The reason is measured by
    candidate patent-source records, so it can be stated as fact instead of explained away.
    """
    if not lane or lane.get("rows") is None:
        return ""
    rows = int(lane.get("rows") or 0)
    attributed = lane.get("attributed")
    organizations = lane.get("organizations")
    applicant_rows = lane.get("applicant_rows")
    matched_rows = lane.get("query_matched_rows")
    labelers, share = lane.get("labelers"), lane.get("share")
    attempted, failed = int(lane.get("attempted") or 0), int(lane.get("failed") or 0)
    when = str(lane.get("attempted_at") or "")[:16]

    # Round 89: machine-readable counts, so a checker can re-derive each of the three populations with its own SQL and
    # compare. Three numbers about one lane, printed next to each other, are exactly where a page drifts from its data.
    marks = [f'<meta name="medradar-count" content="{n(rows)}" data-kind="patent-rows">']
    if applicant_rows is not None:
        marks.append(f'<meta name="medradar-count" content="{n(applicant_rows)}" data-kind="patent-applicant">')
    if matched_rows is not None:
        marks.append(f'<meta name="medradar-count" content="{n(matched_rows)}" data-kind="patent-query-matched">')
    if organizations is not None:
        # 197 is *all* organizations in the table; 179 is the applicant-only subset. The page prints both (and their
        # difference, which is the organization count of the search-hit batch), so both carry a marker with a name that
        # says which is which - round 89's first audit run compared the applicant SQL against the all-organizations label
        # and reported a mismatch that was in the checker, not the page.
        marks.append(f'<meta name="medradar-count" content="{n(organizations)}" data-kind="patent-organizations-all">')
    if attributed is not None:
        marks.append(f'<meta name="medradar-count" content="{n(attributed)}" data-kind="patent-organizations">')

    counts = f"{n(rows)} 件专利"
    if applicant_rows is not None:
        counts += f" · <b>{n(applicant_rows)} 条申请人记录</b>"
    if matched_rows is not None and matched_rows:
        counts += (f' · <span class="muted">{n(matched_rows)} 条检索命中</span>'
                   '（文本搜到的，申请人字段写的不是它，<b>不计入</b>）')
    coverage = (f"；受让人 <b>{n(attributed)}</b> / {n(labelers)} 个 labeler = "
                f"<b>{share:.1f}%</b>" if labelers and share else "")
    bits = [f"<b>专利线：</b>{counts}{coverage}。"
            # Units matter here: 681 is rows, 37 is organizations. The matched subset is the same data counted two
            # ways, and the earlier wording ("同一件事的两种数法") implied the two numbers should agree.
            + (f"检索命中那批记录按组织去重是 {n(int(organizations) - int(attributed))} 个组织"
               f"（{n(matched_rows or 0)} 是行数、{n(int(organizations) - int(attributed))} 是组织数，"
               "不要相加也不要比较）。" if organizations and attributed
               and int(organizations) > int(attributed) else "")]

    cooling_count = int(lane.get("cooling_count") or 0)
    if cooling_count:
        until = str(lane.get("cooling_until") or "")[:16].replace("T", " ")
        bits.append(f"<b>冷却中：</b>{n(cooling_count)} 家刚被拒过，暂时不重试"
                    + (f"，最早 {esc(until)} 之后可以再试" if until else "")
                    + "。冷却按失败次数退避：第 1 次 30 分钟、第 2 次 2 小时、第 3 次起 12 小时"
                      "（实测 503 约 25 分钟内会恢复，所以首次不该等半天）；"
                      "中间成功过一次就重新从 30 分钟算起。"
                      "这些时长是从抓取记录本身推出来的，不是另记一份——"
                      "同一批名字反复撞同一面墙，等于把预算扔进同一个错误里。")
    if attempted:
        refused = "整批被源拒绝" if lane.get("refused") else f"其中 {n(failed)} 家被源拒绝"
        bits.append(f"最近一次抓取：{when}，试了 {n(attempted)} 家，{refused}——"
                    "被拒的那几家不是「没有专利」，是没抓到。")

    failures = lane.get("last_failures") or []
    if failures:
        named = "；".join(
            f"{esc(str(item.get('assignee')))}"
            + (f"（HTTP {int(item.get('http_status'))}）" if int(item.get("http_status") or 0) else "")
            for item in failures[:3])
        more = f" 等 {len(failures)} 家" if len(failures) > 3 else ""
        counts = lane.get("failure_counts") or {}
        repeat = (f"，累计 {n(int(counts.get('failed_attempts') or 0))} 次失败、"
                  f"涉及 {n(int(counts.get('failed_assignees') or 0))} 家公司"
                  if counts else "")
        bits.append(f"<b>被拒的是哪几家：</b>{named}{more}{repeat}——"
                    "同一批名字反复失败，说明是源的问题，不是名字写错了。")

    # Round 51, acting on audit 24's third question: a target nobody can act on is not a target. These are the numbers
    # behind it - measured from the tables, with the search-hit population kept out of the arithmetic. Measured
    # 2026-11-30: applicant 365 records across 129 organizations (2.83 each), query_matched 606 records across 27.
    try:
        gap = lane.get("gap") or {}
        need_records = int(gap.get("need_records") or 0)
        need_orgs = int(gap.get("need_orgs") or 0)
        per_org = float(gap.get("per_org") or 0)
        capped = int(gap.get("capped_orgs") or 0)
        cap = int(gap.get("cap") or 0)
        # Round 77: what one night actually yields, measured with the window open (2 companies x 12 pages = +89), so the
        # page can say how many nights are left instead of only how many records.
        nights_net = int(gap.get("nightly_net") or 0)
        nights_left = int(gap.get("nights_left") or 0)
        nights_real = int(gap.get("nights_real") or 0)
        nights_gaining = int(gap.get("nights_gaining") or 0)
        nights_total = int(gap.get("nights_total_net") or 0)
        # Round 84: the rate must come from the ledger. Before this, the page printed 「一晚净增 89 条」 from a run I typed
        # by hand; the ledger's 22 recorded nights all say 0, so the honest sentence is about them.
        if nights_gaining and nights_net:
            bits.append(f"<b>按账本实测：</b>最近 {n(nights_real)} 晚里有 <b>{n(nights_gaining)}</b> 晚窗口是开着的，"
                        f"合计 +{n(nights_total)} 条、平均 <b>{n(nights_net)}</b> 条/晚；"
                        f"补齐 {n(need_records)} 条还差约 <b>{n(nights_left)} 个这样的夜晚</b>。"
                        "窗口关着的晚上是 0，账本里连着记过八次。")
        elif nights_real:
            # Round 97: the budget makes "net per request" the honest unit; showing the requests beside the zero explains
            # whether the lane is slow or shut.
            req = int(gap.get("requests") or 0)
            blocked = int(gap.get("blocked") or 0)
            if req:
                bits.append(f"<b>预算用掉多少：</b>近 {n(nights_real)} 晚共 {n(req)} 次请求，其中被源挡回 {n(blocked)} 次——"
                            f"每请求净增 {n(nights_total)}/{n(req)} = <b>0</b> 条。")
            bits.append(f"<b>账本里还没有过净增：</b>最近 {n(nights_real)} 晚的专利步骤合计 "
                        f"<b>{n(nights_total)}</b> 条——这条线一次都没跑出过净增，所以这里不给「还需几晚」的估算。"
                        "（今天手工跑出过 +89 条，但那不是账本记的，不能当产能。）")
        if need_records > 0 and per_org > 0:
            deep = int(gap.get("deep_records") or 0)
            deep_seconds = int(gap.get("deep_seconds") or 0)
            deep_route = ""
            # Round 88: the gap in companies is the binding constraint, and it converts to nights. Measured 2026-12-01:
            # 533 records / 179 assignees / 2.98 per company, so 3,000 records needs 829 more companies and 500 assignees
            # needs 321 - the larger number is the door. At the nightly budget of 2 companies that is 414 nights, which is
            # the sentence a reader needs before believing a target is reachable.
            # The same expression the sentence below uses (`int(need_records / per_org)`), because 828 next to 827 is
            # exactly the two-numbers-for-one-thing defect this project keeps removing.
            companies_needed = max(int(need_records / per_org) if per_org else 0, need_orgs)
            # Round 119: this said "每晚 2 家" and divided by a literal 2, while round 97 had already raised the nightly to
            # `--top-companies 3`. The number a reader was told to plan around (413 nights, 14 months) was therefore wrong by a
            # third. It now divides by the budget the script actually uses, and a test pins the two together.
            nightly_companies = -(-companies_needed // max(1, NIGHTLY_COMPANIES))
            if companies_needed:
                bits.append(f"<b>折算成夜晚：</b>按现有密度补齐两个目标里较大的那个，还要再抓 "
                            f"<b>{n(companies_needed)}</b> 家；夜间预算每晚 {n(NIGHTLY_COMPANIES)} 家，就是 "
                            f"<b>{n(nightly_companies)} 晚</b>（约 {nightly_companies / 30:.0f} 个月）。"
                            "这条算术不是估值——它就是现在这条源的速度上限。")
            if deep and need_records:
                # Measured 2026-11-30 on a database copy: 4 pages = 40 rows, 18 pages = 174 rows for one company, 35 s.
                # So the cheapest route is depth, not breadth - and the page should say which is cheaper.
                deep_route = (f" 另一条路是深挖已有的公司：实测把单家翻到 18 页可得 {n(deep)} 条、约 "
                              f"{n(deep_seconds)} 秒一家，那么补齐记录只需深挖约 "
                              f"<b>{n(int(need_records / deep) + 1)}</b> 家。"
                              " 但这条路有闸门：同一天实测 26 次翻页请求成功后，源开始对本机回 503，"
                              "连之前成功的名字也一样，且持续超过 25 分钟——所以深挖只能按降温节奏做，"
                              "一晚几家、拉开间隔，不能一口气补完。")
            bits.append(
                f"<b>离目标还差多少：</b>还差 {n(need_records)} 条申请人记录、{n(need_orgs)} 个受让人。"
                f"按现在的密度（每家 {per_org:.2f} 条），补齐记录要再检索约 "
                f"<b>{n(int(need_records / per_org))}</b> 家，补齐受让人要再检索约 "
                f"<b>{n(need_orgs)}</b> 家——两个数不一样，取大的那个才是真的门槛。"
                + deep_route
                + (f" 另有 {n(capped)} 家已经撞到单次检索的 {n(cap)} 条上限，"
                   "它们身上还有没抓到的东西。" if capped and cap else ""))
    except (TypeError, ValueError):
        pass

    # Round 31, acting on audit 22's first question: the block said "还在补" for months, which reads as work in progress.
    # It is not - it is blocked, and the unblocking is one operator action. Saying so is the honest presentation, and it
    # comes before the explanation, because a reader deciding what to do needs the ask first.
    ask = ('<div class="card"><p><b>这条卡住了，需要你做一件事。</b>'
           '代码这边已经做完：八个候选专利源逐条实测，'
           '全部被拒或在解析层面不通，专利申请人记录因此停在 '
           f'{n(applicant_rows or 0)} 条。任选一条路走通，覆盖就会开始增长：</p>'
           '<ol class="small">'
           '<li><b>EPO OPS 的 OAuth key</b>（最接近可用）：在其开发者门户注册应用，取得客户端凭据（consumer key / secret），'
           '并由站点管理员配置到部署环境。'
           '该域名从这里可解析、有免费档，目前只缺凭据。</li>'
           '<li><b>换一台能访问 patents.google.com 的机器</b>跑一次抓取，把结果库带回：'
           '被拒的是这个机房的出口，不是代码。</li>'
           '<li><b>一份离线专利数据</b>（USPTO ODP bulk：<code>g_patent.tsv.zip</code> + '
           '<code>g_assignee_disambiguated.tsv.zip</code>）——这条已经离线验证过：用两份最小样例跑通导入，'
           '专利与申请人落进同一套表、重复导入不产生重复行、读取端能直接回答。'
           '要注意的格式事实：文件是 <b>TSV 不是 CSV</b>，申请人表必须有 <code>assignee_id</code> 列，'
           '而 <code>assignee_type</code> 存的是 ODP 的数字码（1 = 申请人、2 = 受让人）。'
           '挂上真实导出就能吃，缺的只是数据本身。</li>'
           '</ol>'
           '<p class="small muted">上面两条要人来做。但 2026-11-30 的复测发现还有第三条、而且不用等人：'
           'patents.google.com 这次能通了，单家翻到 18 页拿到 174 条（35 秒）——把夜间任务的页数加深就能涨，'
           '代码已经改过并会在今晚生效。「365」之前不是进度慢，是抓得浅。</p></div>')
    # Round 52 correction: this paragraph used to say patents.google.com answers 503 to this host. Measured again on
    # 2026-11-30 it answered normally - 174 rows for one company in 35 seconds - so the sentence is now wrong and would
    # have kept sending people to work around a block that is not there. What is actually small is the crawl depth.
    bits.append("<b>为什么只有这么点：</b>不是源全封了，是我们抓得浅。"
                "2026-11-30 复测：patents.google.com 这次正常响应，单家翻到 18 页拿到 174 条、35 秒；"
                "而夜间任务过去只翻 2 页（约 20 条/家），所以库里的数字小。"
                "PatentsView 的域名仍在这里解析不出来；EPO OPS 可解析、有免费档，仍缺 OAuth key——"
                 "它才是长期可持续的源。八个候选专利源逐个实测的结论已归档，便于后续复核——换一台机器跑一遍就知道结论变没变。")
    return ''.join(marks) + (ask + '<p class="small muted">' + " ".join(bits) + "</p>"
            + _patent_routes_note(lane))


def _code_windows_note(shape: Mapping[str, Any]) -> str:
    """Say whether the two code windows agree, because a reader cannot check it.

    `code_leader` builds from the clearance-bearing census and the failure sweep walks the same census, so the
    failure codes should be a subset of the leader codes. Measured 2026-11-29: 838 of 946, intersection 838,
    nothing outside. If a future run breaks that, this line says so instead of leaving two tables quietly
    disagreeing.
    """
    leader = shape.get("leader_codes")
    swept = shape.get("swept_codes")
    outside = shape.get("swept_outside_leader")
    if outside is None or leader is None:
        return ""
    if outside == 0:
        return (f'<p class="small muted">两张表用的是同一批码：「同一产品码下还有谁」覆盖 {n(leader)} 个，'
                f'失效索引扫过的 {n(swept)} 个全部落在其中（差的 {n(int(leader) - int(swept or 0))} 个'
                '是查过没有记录的那批）。</p>')
    return ('<p class="small muted"><b>两张表的码对不上：</b>'
            f'失效索引里有 {n(outside)} 个产品码不在「同一产品码下还有谁」的 {n(leader)} 个里。'
            '两张表都按「有批文设备上的码」建立，正常情况下不该出现这种差异。</p>')


def _coverage_sentence(state: Mapping[str, Any]) -> str:
    """Two populations, not one: what the sweep can reach, and what it found.

    The register holds 5,229 codes; only 946 sit on a device with a clearance, and those are the ones a MAUDE
    sweep can reach. Reporting 838/5,229 as "coverage" would present finished work as an 84% gap - which is what
    round 170 did for one commit.
    """
    if not state:
        return ""
    if state.get("error"):
        return ('<p class="small muted">失效索引的覆盖范围读不出来（'
                f'{esc(str(state.get("error"))[:60])}），下面的失效数字可能只是部分。</p>')
    with_rows, checked = state.get("with_rows"), state.get("checked")
    empty, sweepable, register = state.get("empty"), state.get("sweepable"), state.get("register")
    if not with_rows and not checked:
        return ('<p class="small muted">失效索引还是空的——所以这里没有失效数字，'
                '不是这些设备没有上报。</p>')
    reached = (f'可扫的 {n(sweepable)} 个产品码（出现在有批文设备上的那些）已经全部查过'
               if sweepable and checked and checked >= sweepable
               else f'已查过 {n(checked)} 个产品码')
    found = f'其中 {n(with_rows)} 个有记录'
    if empty:
        found += f'、{n(empty)} 个查过为空（这是查过的结论，不是空白）'
    tail = "。"
    if register and sweepable and register > sweepable:
        tail = (f'；注册表里另有 {n(register - sweepable)} 个产品码没有出现在任何有批文设备上，'
                '失效索引够不到它们——不是没扫。')
    return (f'<p class="small muted"><b>{reached}，{found}{tail}</b></p>')


def _same_name_family_block(query: str, others: Sequence[Mapping[str, Any]]) -> str:
    """The other legal entities the same string matches, when the page resolved to one of them.

    "Medtronic" resolves to MEDTRONIC SOFAMOR DANEK, INC. and every number on the page belongs to that entity.
    The other five are a different company in FDA's own terms - they file their own 510(k)s and appear under
    their own DUNS - so the page must not let the reader read one entity's totals as the group's.
    """
    if not others:
        return ""
    def _entry(item: Mapping[str, Any]) -> str:
        name = str(item.get("name") or "")
        duns = str(item.get("duns") or "")
        if duns:
            # Same name, different DUNS - and this branch used to say "link by DUNS" while writing the
            # same `?q=<name>` as the other one, so the reader who clicked `MEDTRONIC, INC.` ran the
            # matcher again and landed back on `MEDTRONIC SOFAMOR DANEK` (round 217). A DUNS is the
            # identity FDA issues; the name is a label two entities can share.
            head = f'<a href="/company?duns={quote(duns)}">{esc(name)}</a>'
        else:
            head = f'<a href="/company?q={quote(name)}">{esc(name)}</a>'
        tail = f' · DUNS {esc(duns)}' if duns else ""
        return (f'<li>{head}<span class="muted small"> {n(item.get("devices"))} 台{tail}</span></li>')

    rows = "".join(_entry(item) for item in others[:8])
    same_name = any(str(item.get("duns") or "") for item in others)
    headline = ("在注册表里是同一个名字下的多个 DUNS。" if same_name
                else "在注册表里匹配到不止一家法人。")
    return ('<div class="gap"><b>「' + esc(str(query)) + '」' + headline + '</b>'
            '这一页的数字全部属于上面这一家；按 FDA 的口径它们是各自独立的公司，各自报批、各自持有 DUNS，'
            '不能相加当集团总数。另外还可匹配：<ul class="small" style="margin:6px 0 0 18px">'
            + rows + '</ul></div>')


def _company_alternatives_line(query: str, names: Sequence[str]) -> str:
    """When the typed name is a prefix of several registered companies, say so and point at the aggregate.

    Measured 2026-11-29: "Medtronic" from the one box landed on INFINITY™ Occipitocervical Upper Thoracic
    System - one product out of 45,433 devices across five legal entities. The device answer is not wrong; it is
    just not what was asked, and there was no way forward from it.
    """
    if len(names) < 2:
        return ""
    shown = "、".join(esc(name) for name in names[:4])
    more = f' 等 {len(names)} 家' if len(names) > 4 else f' 共 {len(names)} 家'
    return ('<p class="small muted">' + esc(query.strip()) + f' 在注册表里对应 {shown}{more}法人，'
            '这一页是其中一台设备。'
            f'<a href="/company?q={esc(quote(query.strip()))}">看这家公司的全部设备 →</a></p>')


def _field_topics_line(timeline: Any, store: Any = None) -> str:
    """What the device's field is talking about, so one product leads to the research around it.

    The terms are the field's own papers' words, filtered for structural vocabulary; the sentence says
    so, because a term list read as a technology verdict is exactly the overstatement to avoid.
    """
    topics = getattr(timeline, "field_topics", None) or []
    specialty = str(getattr(timeline, "field_specialty", "") or "")
    if not topics or not specialty:
        return ""
    # Same unit and same rule as the field page: coverage over repetition, and the cross-field filter
    # stated. This line kept showing hit counts after round 87 changed the field page, so the same word
    # carried two different numbers on two pages.
    chips = "".join(
        f'<span class="chip" title="{n(item.get("count"))} 次命中">{esc(str(item.get("term")))}'
        f'<span class="muted small"> {n(item.get("papers"))}/{n(item.get("held"))} 篇</span></span>'
        for item in topics)
    # What is rising in that field, from the table the night builds. A device page is where an engineer
    # stands when asking "what is moving in this area", and the answer lived one click away on the field page.
    trend = ""
    rows: dict[str, Any] = {}
    try:
        from .paper_passes import field_trends, field_trends_status

        rows = (field_trends(store) if store is not None else {}) or {}
        entry = rows.get(specialty) or {}
    except Exception as error:  # noqa: BLE001 - no table, no line
        quiet.note("_field_topics_line@519", error)
        entry = {}
    if entry.get("term"):
        text = _trend_text({**dict(entry), "specialty": specialty})
        if text:
            trend = f'<p class="small">这个领域最近上升的词：{text}</p>'
    elif not rows:
        # An empty table and an unreadable one both produced no line, so a broken schema quietly removed the
        # sentence (tools/live_breakage.py, field_trend.recent_total). Say which it is.
        state = {}
        try:
            from .paper_passes import field_trends_status as _status

            state = _status(store) if store is not None else {}
        except Exception as error:  # noqa: BLE001 - no status, no line
            quiet.note("_field_topics_line@533", error)
            state = {}
        if state.get("present") and not state.get("readable"):
            reason = esc(str(state.get("error") or "")[:70])
            trend = (f'<p class="small muted">这个领域最近上升的词读不出来（{reason}）'
                     '——不是没有上升的词。</p>')
    return (f'<p class="small" style="margin:10px 0 0">'
            f'<b>{esc(specialty)}</b> 这个领域的文献在谈什么'
            f'（<a href="/area?name={esc(specialty)}">看该领域</a>）'
            f'<span class="muted small"> · 论文里出现的词，不是技术判断；'
            '虚词与在 10 个以上领域都出现的通用词已去掉。数字是「出现在多少篇里」</span></p>'
            f'<div class="chips">{chips}</div>'
            + trend)


_EVENT_KIND_ZH = {"malfunction": "故障", "injury": "伤害", "death": "死亡", "other": "其他"}


def _event_kind_zh(title: str) -> str:
    """MAUDE 事件标题末尾的 `（Malfunction）` 给一个中文标签 —— 英文原样保留。

    2026-12-14。`/device` 上新展开的那三条标题全英文，读者第一眼看不懂
    「Malfunction / Injury / Death」是什么事。这三四个词是固定枚举（FDA 的 event_type），
    所以能补中文；原文不动：那是可检索的证词（搜 Malfunction 要能搜到）。
    """
    import re

    match = re.search(r"[（(]\s*(Malfunction|Injury|Death|Other)\s*[）)]", str(title or ""), re.I)
    return _EVENT_KIND_ZH.get(match.group(1).lower(), "") if match else ""


def _brand_variants(name: str) -> set[str]:
    """品牌名的比较键：整名 / 前两个词 / 第一个长词（≥5 字符）。

    2026-12-14 实测（107 个 MAUDE 品牌名对 UDI 的 brand_name）：
      完全相同 41 · 只有前缀对得上 45 · 一条都对不上 21。
    所以只比「完全相等」会漏掉四成；太短的首词又不参与（「MED」「BD」开头的会把半张表拉进来）。
    只用于**同一家公司两个来源之间的连接**，命中后会显示事件标题供人核对，不当作器械级结论。
    """
    text = " ".join(str(name or "").split()).lower()
    if not text:
        return set()
    # 去掉两端标点（MAUDE 里有「BD Pyxis¿ MedStation¿ ES」这种）
    pieces = [piece.strip("¿?.,;:()[]") for piece in text.replace("(", " ").replace(")", " ").split()]
    pieces = [piece for piece in pieces if piece]
    variants = {text, " ".join(pieces)}
    if len(pieces) >= 2:
        variants.add(" ".join(pieces[:2]))
    if pieces and len(pieces[0]) >= 5:
        variants.add(pieces[0])
    return {value for value in variants if len(value) >= 5}


def _safety_events_in_ledger(brand: str, company: str = "",
                              product_codes: Sequence[str] = (),
                              *, with_records: bool = False) -> tuple[int, list[Any]]:
    """雷达流（intel_event）里与这台器械相关的安全事件：**(条数, 前 3 条标题)** —— 只读、失败返回 (0, [])。

    2026-12-14。`/device` 的「有没有安全信号」一直只穿参考库的失效索引；补进账本的那些事件之前只能在
    公司名/品牌名对上的时候出现（`/device?q=Medtronic` → 24 条），**单台器械匹配不到**。

    现在三条路一起查（按事件编号去 join 观测，再读该观测的 payload）：
      1. 事件标题里的公司名 / 品牌名（原有，≥6 字符）；
      2. MAUDE 事件引用的 MDR 号 → 观测 payload 的 `brand_name` 与这台器械的品牌名**完全相同**；
      3. 召回事件引用的 recall 号 → 观测 payload 的 `product_code` 在这台器械的产品码里，**并且**
         payload 的厂商/公司字段命中本公司的 distinctive token（或完整名）。产品码是全类别（MHX 有上千种
         患者监护仪），单凭同码会把竞争对手的召回算到这台器械头上。
    第 2、3 条是**器械级**的：同一家公司下别的器械不算进来；别的公司的同码器械更不算。
    """
    import os
    import sqlite3

    candidates = [" ".join(str(value or "").split()) for value in (brand, company)]
    # 公司名常带逗号后缀（「Medtronic, Inc.」「Respironics, Inc.」），标题里写的是「Medtronic · …」。
    # 只用全名会一条都匹配不上 —— 取第一个逗号前那段再试一次。
    candidates += [" ".join(str(company or "").split(",")[0].split())]
    # 还要试**第一个词**：事件标题写「Medtronic · …」，公司名却是「MEDTRONIC SOFAMOR DANEK」。
    # 只有当第一个词本身够长（≥6）时才用，两个词的短名不猜。
    # PHASE III (Round 13, real Chrome on /device?query=K250854): first_word for "Shenzhen Comen Medical Instruments
    # Co.,Ltd" was "Shenzhen", which matched every BfArM title merely naming Shenzhen ("Shenzhen Mindray ...") and
    # showed a competitor's notices as this device's safety events. Use the distinctive company token (COMEN,
    # MINDRAY, ...) - the same rule as the PMA applicant fix - and never a city / legal-form / generic word.
    distinctive = _pma_distinctive_token(company)
    if len(distinctive) >= 4:
        candidates.append(distinctive)
    candidates = [value for value in dict.fromkeys(candidates) if len(value) >= 6]
    org_tokens = [value.lower() for value in candidates if value]
    if distinctive:
        org_tokens.append(distinctive.lower())

    import json
    import os
    import sqlite3

    conditions: list[str] = []
    if not candidates and len(" ".join(str(brand or "").split())) < 6 and not product_codes:
        return 0, []
    device_brand = " ".join(str(brand or "").split()).lower()
    device_variants = _brand_variants(device_brand)
    codes = {str(code).strip().upper() for code in (product_codes or ()) if str(code).strip()}
    root = str(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=15)
        try:
            # 2026-12-14：**先在 Python 里拼，不用相关子查询。** 第一版写成 `EXISTS (… AND
            # o.source_record_id = 'mdr:' || json_extract(intel_event.extra_json, …))` —— 相关子查询的
            # 连接键是表达式，走不了索引：342 条事件 × 87,396 条观测 = 3000 万行，设备页直接超时 120 秒。
            # 现在：一次取事件（342 行）→ 一次按编号取观测（走索引）→ 一次取 payload → 在内存里判。
            # CUA-007 (2026-12-29): keep event identity so the device page can link each safety item
            # to its full event record. Older minimal test ledgers may lack event_id/source_id; detect columns
            # rather than failing the whole safety line on schema variance.
            available = {str(row[1]) for row in connection.execute("PRAGMA table_info(intel_event)")}
            columns = ["title", "extra_json", "first_detected_at"]
            for optional in ("event_id", "source_id"):
                if optional in available:
                    columns.append(optional)
            events = connection.execute(
                "SELECT " + ", ".join(columns) + " FROM intel_event"
                " WHERE event_type = 'safety_event'").fetchall()
            wanted: set[str] = set()
            parsed_events: list[dict[str, str]] = []
            for row in events:
                title = str(row[0] or "")
                extra = row[1]
                detected = str(row[2] or "")
                extra_index = 3
                event_id = ""
                source_id = ""
                if "event_id" in columns:
                    event_id = str(row[extra_index] or "")
                    extra_index += 1
                if "source_id" in columns:
                    source_id = str(row[extra_index] or "")
                keys: list[str] = []
                identifier = ""
                try:
                    data = json.loads(extra or "{}")
                except ValueError:
                    data = {}
                if isinstance(data, dict):
                    mdr = str(data.get("mdr_report_key") or "").strip()
                    if mdr:
                        keys.append("mdr:" + mdr)
                    recall = str(data.get("recall_number") or "").strip()
                    if recall:
                        keys.append("recall:" + recall)
                        identifier = recall
                wanted.update(keys)
                parsed_events.append({"title": title, "keys": keys, "detected": detected,
                                      "event_id": event_id, "source_id": source_id, "identifier": identifier})
            payload_by_id: dict[str, str] = {}
            if wanted:
                placeholders = ",".join("?" for _ in wanted)
                id_by_record: dict[str, str] = {}
                for record, observation_id in connection.execute(
                        f"SELECT source_record_id, observation_id FROM observation"
                        f" WHERE source_record_id IN ({placeholders})", tuple(wanted)):
                    id_by_record[str(record)] = str(observation_id)
                ids = list(set(id_by_record.values()))
                if ids:
                    ip = ",".join("?" for _ in ids)
                    for observation_id, payload in connection.execute(
                            f"SELECT observation_id, payload FROM observation_version"
                            f" WHERE observation_id IN ({ip})", tuple(ids)):
                        payload_by_id[str(observation_id)] = str(payload or "")
                key_to_obs = id_by_record
            else:
                key_to_obs = {}

            matched: list[dict[str, str]] = []
            lowered_candidates = [value.lower() for value in candidates]
            for event_row in parsed_events:
                title = event_row["title"]
                keys = event_row["keys"]
                hit = any(value in title.lower() for value in lowered_candidates)
                if not hit and device_brand:
                    for key in keys:
                        payload = payload_by_id.get(key_to_obs.get(key, ""), "")
                        if not payload:
                            continue
                        try:
                            parsed = json.loads(payload)
                        except ValueError:
                            continue
                        brand_in = str(parsed.get("brand_name") or "").strip().lower()
                        if brand_in and brand_in == device_brand:
                            hit = True
                            break
                        # 2026-12-14：**两地写法常不一致。** 实测 107 个 MAUDE 品牌名里只有 41 个与 UDI
                        # 完全相同；再 45 个只有前缀对得上（「640G Insulin Pump MMT-1712K」 vs
                        # 「640G Insulin Pump」）。所以比「归一化后的整名 + 前两个词 + 第一个长词」，
                        # 太短的首词（<5）不参与，避免「MED」这类开头的品牌把半张表都拉进来。
                        if brand_in and (_brand_variants(brand_in) & device_variants):
                            hit = True
                            break
                if not hit and codes:
                    for key in keys:
                        payload = payload_by_id.get(key_to_obs.get(key, ""), "")
                        if not payload:
                            continue
                        try:
                            parsed = json.loads(payload)
                        except ValueError:
                            continue
                        code = str(parsed.get("product_code") or "").strip().upper()
                        if not (code and code in codes):
                            continue
                        # A product code is a category, not this device. Production 2026-12-29: Comen's K250854
                        # page listed Advanced Instrumentations' (another firm) MHX patient-monitor recall and
                        # BfArM notices for Shenzhen Mindray. Require the payload's own firm fields to name this
                        # company before a same-code event can count. A payload with no firm field cannot prove
                        # company identity and is not counted on this path.
                        org = " ".join(str(parsed.get(key) or "") for key in (
                            "recalling_firm", "manufacturer", "manufacturer_name", "company", "company_name",
                            "firm", "applicant", "marketed_by", "establishment_name", "responsible_party")).lower()
                        if org and any(tok in org for tok in org_tokens):
                            hit = True
                            break
                if hit:
                    display = " ".join(title.split())
                    if len(display) > 180:
                        display = display[:177] + "…"
                    matched.append({"event_id": event_row["event_id"], "title": display,
                                    "detected": event_row["detected"], "source_id": event_row["source_id"],
                                    "identifier": event_row["identifier"]})
            matched.sort(key=lambda row: (row["detected"], row["title"]), reverse=True)
            if with_records:
                return len(matched), matched[:3]
            return len(matched), [row["title"] for row in matched[:3]]
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return 0, []


def _device_one_liner(head: Any, timeline: Any = None, *, failures: Any = None, trials: Any = None,
                      papers: Any = None, patents: Any = None, spec_count: int = 0) -> str:
    """`/device` 顶上的三问三答 —— 获批了吗 / 有安全信号吗 / 有研究吗。

    2026-12-14。反馈是「像数据库，不像网站」：页面顶部是一排 stat 卡片和一张「答了哪几条」的表，读者要自己拼。
    三个问题只用下面各节已经算出、且已标明口径的数字，不引入新判断。

    口径照抄那几张卡片：**公司级/品牌族这类限定词不能丢** —— 一个不带限定的「5 在研试验」会被读成「这台器械有 5 个」。
    """
    _flagship_doc = getattr(timeline, "flagship", None)
    if isinstance(_flagship_doc, dict) and _flagship_doc.get("status") == "resolved":
        try:
            from .flagship_evidence import render_flagship_summary as _render_flagship_summary
            _flagship_line = _render_flagship_summary(_flagship_doc)
            if _flagship_line:
                return _flagship_line
        except Exception:  # noqa: BLE001
            pass
    clearances = 0
    dates: list[str] = []
    try:
        summary_map = dict(getattr(timeline, "clearances", None) or {})
        clearances = len(summary_map)
        dates = sorted(
            value for value in (str(getattr(item, "decision_date", "") or "")[:10]
                                for item in summary_map.values()) if value)
    except Exception:  # noqa: BLE001
        clearances, dates = 0, []

    # 2026-12-14：三个读者问题，不是一串数字。页面下面已有 stat 卡片与「答了哪几条」的表，
    # 但读者打开一台器械最想知道的三件事要自己拼 —— 一句「公开记录里：1 条批文；0 条规格；…」仍然是一串数。
    approved = (f"<b>{n(clearances)}</b> 条批文"
                + (f"，最近批准 <b>{esc(dates[-1])}</b>" if dates else "")
                + f"，<b>{n(spec_count)}</b> 条规格")

    failures_count = int(getattr(failures, "events", 0) or 0)
    failures_note = "品牌族匹配" if getattr(failures, "method", "") == "brand_exact" else ""
    safety = (f"<b>{n(failures_count)}</b> 条失效记录" + (f"（{esc(failures_note)}）" if failures_note else "")
              if failures_count else "没有匹配到失效记录（按型号与品牌查过；索引没匹配到不等于没有不良事件）")
    # 2026-12-14：这一句只穿了参考库的失效索引，**没穿雷达流的安全事件**。两处口径不同：
    # 失效索引按型号/品牌回填（reference_slim.db 的 maude_failure_index），安全事件是 intel_event。
    # 上一轮补进账本的 128 条观测只进了后者 —— 读者在设备页看不到，就会读成「这台没有安全信号」。
    # CUA-007 (2026-12-29): keep the safety list visible by default, make every item a link to its
    # full event record, and point the "all events" link at a filtered event-library query - not bare /daily.
    ledger_total, ledger_events = _safety_events_in_ledger(
        str(getattr(head, "brand_name", "") or ""), str(getattr(head, "company_name", "") or ""),
        tuple(getattr(head, "product_codes", None) or ()), with_records=True)
    if ledger_total:
        safety += f"；<b>雷达流里另有 {n(ledger_total)} 条</b>相关安全事件"
        if ledger_events:
            parts: list[str] = []
            for event_row in ledger_events:
                title = str(event_row.get("title") or "")
                label = _event_kind_zh(title)
                suffix = f' <span class="muted small">{esc(label)}</span>' if label else ""
                event_id = str(event_row.get("event_id") or "").strip()
                if event_id:
                    event_href = "/event-library/" + quote(event_id, safe="")
                    shown = f'<a href="{esc(event_href)}">{esc(title)}</a>'
                else:
                    shown = esc(title)
                identifier = str(event_row.get("identifier") or "").strip()
                id_note = f' <span class="small muted">编号 {esc(identifier)}</span>' if identifier else ""
                parts.append(f"<li>{shown}{suffix}{id_note}</li>")
            items = "".join(parts)
            filter_token = (str(getattr(head, "brand_name", "") or "").strip()
                            or str(getattr(head, "company_name", "") or "").strip().split(",")[0].strip())
            if filter_token:
                filter_href = "/event-library?q=" + quote(filter_token, safe="")
                filter_label = f"在完整事件库查看「{esc(filter_token)}」相关事件 →"
            else:
                filter_href, filter_label = "/event-library", "在完整事件库查看 →"
            safety += (f'<ul class="small device-safety-list" style="margin:4px 0 2px 18px">{items}</ul>'
                       f'<p class="small" style="margin:2px 0"><a href="{esc(filter_href)}">{filter_label}</a>'
                       ' <span class="muted">· 按检测时间排的前几条</span></p>')
        else:
            safety += ' <a href="/event-library">到完整事件库查看</a>'

    trials_count = int(getattr(trials, "trials", 0) or 0)
    trial_note = {"sponsor_group": "集团级", "sponsor_query": "公司级"}.get(
        str(getattr(trials, "method", "") or ""), "")
    papers_count = int(getattr(papers, "papers", 0) or 0)
    # 2026-12-14：专利并进这一行 —— 下面的 stat 卡片铺的也是这六个数，页面上出现两遍就是重复
    # （读者开始把页面当数据库的原因）。卡片删掉，六个计数只在三问里说一次。
    patents_count = int(getattr(patents, "patents", 0) or 0)
    patent_note = ""
    if patents_count:
        patent_note = "公司级"
        if getattr(patents, "method", "") == "epo_publication_server":
            patent_note += " · 欧洲公开"
        elif getattr(patents, "variants", None):
            patent_note += " · 含其他写法"
    research = (f"<b>{n(trials_count)}</b> 条在研试验" + (f"（{esc(trial_note)}）" if trial_note else "")
                + f"，<b>{n(papers_count)}</b> 篇论文"
                + ("（公司级）" if getattr(papers, "level", "") == "company" else "")
                + f"，<b>{n(patents_count)}</b> 条专利"
                + (f"（{esc(patent_note)}）" if patent_note else ""))
    return ('<ul class="small" style="margin:8px 0 2px 18px">'
            f'<li><b>获批了吗？</b> {approved}。</li>'
            f'<li><b>有安全信号吗？</b> {safety}。</li>'
            f'<li><b>有研究吗？</b> {research}。</li>'
            '</ul>')


def _device_crumbs(head: Any) -> str:

    """The device page's trail: brand › product code › company › home.

    Round 179: the page offered 「← 重新查询」, which empties the search box. A reader who came from a product code or a company page had no
    way back to it without retyping the name.
    """
    company = str(getattr(head, "company_name", "") or "").strip()
    # `product_codes` arrives as a repr of a list - "['NKB', 'KWP']" - so a plain split on commas produced 「产品码 ['NKB」 on the live page.
    # Strip the brackets and quotes first; a repr is not a list.
    raw_codes = str(getattr(head, "product_codes", "") or "")
    for junk in ("[", "]", "'", '"'):
        raw_codes = raw_codes.replace(junk, " ")
    codes = [part.strip() for part in raw_codes.replace(";", ",").split(",") if part.strip()]
    code = codes[0] if codes else ""
    trail: list[tuple[str, str]] = [("首页", "/")]
    if company:
        trail.append((company, f"/company?q={esc(quote(company))}"))
    if code:
        trail.append((f"产品码 {code}", f"/code?code={esc(code)}"))
    trail.append((str(getattr(head, "brand_name", "") or "这台器械"), ""))
    # Round 669. **The header must carry the match strength too, not just the table of siblings.**
    #
    # Round 667-668 taught the 「同批匹配到的其他 N 台」 table to say whether a row was a substring hit, a prefix
    # hit, or a family narrowed by the words the reader typed. Measured 2026-12-10 on `/device?query=MICRA AV`: the
    # breadcrumb read `首页 › MEDTRONIC, INC. › 产品码 PNJ › Micra™ AV2` with nothing about how it got there — and
    # that is the device the reader is actually looking at. The sibling table was honest while the headline was
    # silent, which is the wrong way round.
    #
    # Only printed when the match was weaker than exact, so the common case stays clean.
    _matched = str(getattr(head, "matched_by", "") or "")
    if _matched.startswith("brand_name:") or _matched in {"brand_name", "brand_name_prefix"}:
        # Round 669b. The breadcrumb is a trail, not a paragraph. `_matched_by_label` returns a full sentence
        # (`品牌（按「MICRA」收窄——你输入的名字比注册表长）`) and wrapping that in the crumb's own parentheses
        # produced `Micra™ AV2（品牌（按「MICRA」收窄——…））` — two sets of brackets and a clause in the middle
        # of a navigation element. A short form says the same thing in the space a crumb has.
        if _matched.startswith("brand_name:"):
            _short = f'按「{_matched.split(":", 1)[1]}」收窄'
        elif _matched == "brand_name_prefix":
            _short = "注册名以它开头"
        else:
            _short = "包含匹配"
        trail[-1] = (f'{trail[-1][0]} · {_short}', "")
    return _crumbs(trail)


def _device_verdict(head: Any, failures: Any, store: Any) -> str:
    """One sentence at the top of a device page, with the baseline it is compared against.

    Round 174. The page carried six numbers and no conclusion; a reader had to know the corpus to know whether 「87 条失效」 was a lot. A
    number without a denominator is not information. This compares the device's own count with its company's total and states the event mix,
    and when there is nothing to compare it says that instead of implying safety.

    Every branch names its own limit: a model/brand match is weaker than a device identity, and an empty index is not an absence of events.
    """
    events = getattr(failures, "events", None)
    method = str(getattr(failures, "method", "") or "")
    company = str(getattr(head, "company_name", "") or "").strip()
    strength = {"model_exact": "型号精确匹配", "brand_exact": "品牌族匹配"}.get(method, "匹配方式未标注")
    if events is None:
        return ('<p class="verdict">这台器械的失效索引读不出来——<b>「读不到」不等于「没有」</b>，'
                '先别把这页当成安全结论。</p>')
    if not events:
        return ('<p class="verdict">按<b>型号与品牌都没有匹配到失效记录</b>。这只能说索引里没有可匹配的记录，'
                '不能说这台器械没有不良事件——MAUDE 是按产品码与型号/品牌归档的，写作方式不同就会漏。</p>')
    total = 0
    mix = ""
    try:
        row = store.conn.execute(
            "SELECT events, by_event FROM maude_code_scope WHERE UPPER(company_key) = UPPER(?) LIMIT 1",
            (company,)).fetchone() if store is not None else None
        if row:
            total = int(row[0] or 0)
            import json as _json

            by_event = _json.loads(row[1]) if row[1] else {}
            parts = [(name, int(count)) for name, count in by_event.items()
                     if name in ("Death", "Injury", "Malfunction") and int(count or 0) > 0]
            if parts:
                parts.sort(key=lambda item: -item[1])
                mix = "本公司这些记录里 " + " · ".join(f"{name} {count:,}" for name, count in parts) + "；"
    except Exception:  # noqa: BLE001 - the sentence renders without the comparison
        total = 0
    if total:
        share = events * 100.0 / total
        return (f'<p class="verdict">这台器械有 <b>{events:,} 条</b>失效记录（{strength}），'
                f'占它所属公司 {total:,} 条记录里的 <b>{share:.2f}%</b>。{mix}'
                '「占多少」不等于「多危险」：同一公司卖出的器械数量没有分母，这里只给比例，不下判断。</p>')
    return (f'<p class="verdict">这台器械有 <b>{events:,} 条</b>失效记录（{strength}）。'
            '本公司在失效索引里没有可比的合计，所以这里只给绝对数，不给比例——没有分母的百分比是假的。</p>')


def _person_data(store: Any, name: str) -> dict[str, Any]:
    """One expert's registered trials, and whether the name is a person at all.

    The name column is free text, so a query for "Johnson & Johnson Pharmaceutical Research &
    Development, L.L.C." is a legitimate query with an illegitimate premise. `is_organisation` says
    which it is, and the page renders differently rather than pretending: measured 2026-12-05, 46%
    of the busiest twenty "people" in this table are organisations.
    """
    out: dict[str, Any] = {"found": False, "name": name, "trials": [], "sponsors": [],
                           "roles": [], "is_organisation": None, "gap": None}
    try:
        has = store.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='trial_official'").fetchone()
    except Exception as error:  # noqa: BLE001 - an unreadable schema is a stated gap
        quiet.note("_person_data@schema", error)
        out["gap"] = "officials_table_unreadable"
        return out
    if not has:
        out["gap"] = "officials_not_imported"
        return out
    try:
        rows = store.conn.execute(
            "SELECT o.nct_id, o.role, o.affiliation, t.title, t.lead_sponsor, t.status,"
            " t.phase, t.start_date"
            " FROM trial_official o LEFT JOIN trial t ON t.nct_id = o.nct_id"
            " WHERE o.person = ?"
            " ORDER BY COALESCE(t.start_date,'') DESC, o.nct_id LIMIT 60", (name,)).fetchall()
    except Exception as error:  # noqa: BLE001
        quiet.note("_person_data@rows", error)
        out["gap"] = "officials_table_unreadable"
        return out

    trials = [
        {"nct_id": str(row[0] or ""), "role": str(row[1] or ""),
         "affiliation": str(row[2] or ""), "title": str(row[3] or ""),
         "sponsor": str(row[4] or ""), "status": str(row[5] or ""),
         "phase": str(row[6] or ""), "start_date": str(row[7] or "")}
        for row in rows]
    out["trials"] = trials
    out["found"] = bool(trials)
    out["sponsors"] = list(dict.fromkeys(t["sponsor"] for t in trials if t["sponsor"]))
    out["roles"] = list(dict.fromkeys(t["role"] for t in trials if t["role"]))
    if not trials:
        out["gap"] = "no_trial_names_this_person"
        return out
    # The verdict about the name itself. Passed the sponsor so a self-sponsored investigator is not
    # mistaken for a department (see people.py for the two bugs that rule had).
    sponsor = next((t["sponsor"] for t in trials if t["sponsor"]), None)
    out["is_organisation"] = looks_like_organisation(name, sponsor)
    return out


def person_page(data: Mapping[str, Any]) -> str:
    """One expert: the picture, then the table it was drawn from.

    The picture is server-rendered SVG with no JavaScript, and every node is a link - so the page
    prints, works with scripts off, and can be walked with the keyboard. `PRODUCT_VISION.md` asks
    for exactly that and a force-directed canvas would satisfy none of it.
    """
    name = str(data.get("name") or "")
    trials = data.get("trials") or []
    if not trials:
        return layout(
            title="专家 · MedRadar",
            body=gap_note(str(data.get("gap") or "no_trial_names_this_person"), where=name),
            active="person")

    sponsors = data.get("sponsors") or []
    roles = data.get("roles") or []
    role_text = "、".join(ROLE_LABEL.get(role, role) for role in roles) or "未标注角色"
    org_reason = data.get("is_organisation")

    if org_reason:
        # Do not draw the graph: a picture is an assertion, and this name is not a person.
        head = (
            f'<h1>{esc(name)}</h1>'
            f'<p class="verdict">这个「人」其实是一个机构名——{esc(org_reason)}。'
            f'登记系统把申办方的部门填进了「研究负责人」的名字栏，'
            f'所以这里不是一位专家，而是 {n(len(trials))} 条试验把同一个机构填进了人名列。</p>'
            f'<p class="muted small">这些试验仍然列在下面，因为记录本身是真实的；'
            f'只是不能把机构读成专家。<a href="/company?q={esc(quote(name))}">'
            f'按公司查这个名字 →</a></p>')
        picture = ""
    else:
        head = (
            f'<h1>{esc(name)}</h1>'
            f'<p class="verdict">{esc(name)} 在登记系统里出现在 {n(len(trials))} 个试验中，'
            f'涉及 {n(len(sponsors))} 个申办方，角色是{esc(role_text)}。'
            f'下面每一条线都对应一个试验号，可以点进去看原文。</p>'
            f'<p class="muted small">这只是一条记录关系：试验的登记原文把这个名字写在了'
            f'「研究负责人」栏。它不表示雇佣、代言或影响力——'
            f'本页不把登记读成它没说的话。</p>')
        picture = f'<div class="card">{render_person_graph(name, trials)}</div>'

    rows = "".join(
        f'<tr><td><a href="/trials?q={esc(quote(t.get("nct_id") or ""))}">'
        f'{esc(t.get("nct_id") or "")}</a></td>'
        f'<td>{esc((t.get("title") or "")[:78])}</td>'
        f'<td>{esc(ROLE_LABEL.get(t.get("role") or "", t.get("role") or "—"))}</td>'
        f'<td class="small">{esc((t.get("sponsor") or "—")[:34])}</td>'
        f'<td class="small muted">{esc((t.get("start_date") or "")[:10])}</td></tr>'
        for t in trials)

    body = (
        f'{head}'
        f'<h2>这个名字与试验、申办方</h2>{picture}'
        f'<div class="card"><table><thead><tr><th>试验号</th><th>标题</th>'
        f'<th>角色</th><th>申办方</th><th>开始</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></div>'
        f'<p class="muted small">来源：ClinicalTrials.gov 的 <code>overallOfficials</code> 字段，'
        f'按试验号存了原始出处。名字是登记原文，没有做拼写归一。</p>')
    return layout(title=f"{name} · 专家 · MedRadar", body=body, active="person")


def _company_recent_trials(store: Any, company: str, *, limit: int = 5) -> str:
    """Open-if-needed wrapper around `_company_recent_trials_inner`, closing what it opened.

    Round 16, found by measuring file descriptors instead of reading code: **`/company` leaked ~14 descriptors per request** (measured on the
    live process: 297 -> 338 after three requests, never falling). The inner function opened a reference store when the caller passed `None`
    and returned down any of half a dozen paths without closing it. Those long-lived read connections are also why the nightly's writers starved
    with `database is locked`: in rollback-journal mode a reader blocks a writer, so a few hundred leaked readers make every night fragile.
    """
    if store is not None:
        return _company_recent_trials_inner(store, company, limit=limit)
    opened = _reference_store()
    if opened is None:
        return ""
    try:
        return _company_recent_trials_inner(opened, company, limit=limit)
    finally:
        opened.close()


def _company_recent_trials_inner(store: Any, company: str, *, limit: int = 5) -> str:
    """The company's most recently started trials, with the dates that make 「最近」 checkable.

    Round 176. The company page answered "how many trials" and never "what is it doing now". Every other number there is a total with no
    time in it, so a reader cannot tell a company that stopped filing in 2019 from one that filed last month.

    What this cannot do, and says: **approvals carry no date**. `udi_premarket` holds submission_number / supplement_number / device_key /
    labeler_duns and nothing else, so 「最近的批文」 is not answerable from this store. A trial list is, because `trial.start_date` exists for
    2,947 of 2,967 rows.
    """
    if not company:
        return ""
    if store is None:
        # `_store()` is a closure inside `pages_router`; a module-level page function cannot reach it. `_reference_store()` is the
        # module-level door to the same store - this is written down at its definition, and I walked into it anyway.
        try:
            store = _reference_store()
        except Exception as error:  # noqa: BLE001 - no store, no block
            quiet.note("_company_recent_trials@1201", error)
            return ""
    try:
        # Round 176, second pass: trials file the sponsor as a business unit, not as the registered labeler - measured
        # 「Medtronic France SAS」, 「Medtronic - MITG」, 「Medtronic Surgical Technologies」, 「Medtronic MiniMed, Inc.」. A prefix match on
        # the full registered name matched none of them, and the block said "no records" about a company with 185 trials. The match now
        # uses the **first word** of the registered name (the shortest thing two different legal names of one group share) and says so.
        token = company.split()[0] if company.split() else company
        rows = store.conn.execute(
            # `GROUP BY nct_id`: the trial table holds one row per (query_key, trial), so the same study appears once per query that found
            # it - measured on Zimmer, the same PMCF study was listed twice. MAX() picks a value rather than inventing one.
            "SELECT MAX(title), MAX(status), MAX(phase), MAX(start_date), nct_id, MAX(lead_sponsor) FROM trial "
            "WHERE UPPER(lead_sponsor) LIKE UPPER(?) || '%' AND COALESCE(start_date,'') <> '' "
            "GROUP BY nct_id ORDER BY MAX(start_date) DESC LIMIT ?", (token, int(limit))).fetchall()
    except Exception as error:  # noqa: BLE001 - the block renders without it
        quiet.note("_company_recent_trials@1200", error)
        return ""
    if not rows:
        return ('<h3 id="recent-trials">最近在做什么</h3>'
                f'<p class="small muted">按申办方名字查这条 <code>{esc(company)}</code>，试验库里没有带开始日期的记录。'
                '试验按<b>申办方法人</b>归档，同一集团常用不同法人申报（子公司、旧名），所以「没有」指的是这个写法没有。</p>')
    body = "".join(
        f'<tr><td>{esc(str(start)[:10])}</td><td>{esc(str(title or "")[:90])}</td>'
        f'<td class="small muted">{esc(str(phase or "—"))} · {esc(str(status or "—"))}</td>'
        f'<td class="small muted">{esc(str(sponsor or ""))}</td>'
        # Round 201: `nct_id` was unpacked from the query and then never written into the row, so
        # the table listed trials a reader could not look up. Every row now carries its registration
        # number, linked to ClinicalTrials.gov - the one place the record is first-hand.
        f'<td class="small">{_first_party_link("trial", nct_id)}</td></tr>'
        for title, status, phase, start, nct_id, sponsor in rows)
    return ('<h3 id="recent-trials">最近在做什么（按试验开始日期排）</h3>'
            '<div class="card"><table><thead><tr><th>开始</th><th>试验</th><th>阶段 · 状态</th>'
            '<th>申办方（登记写法）</th><th>NCT</th>'
            f'</tr></thead><tbody>{body}</tbody></table></div>'
            '<p class="muted small">批文没有日期字段（<code>udi_premarket</code> 只有编号与器械键），所以「最近的批文」做不出来'
            '——不是没批文，是这份表没记时间。试验有开始日期，所以它排得出来。'
            f'匹配用的是名字的第一个词「{esc(company.split()[0] if company.split() else company)}」，'
            '因为试验按<b>业务单元</b>登记申办方（「Medtronic France SAS」「Medtronic - MITG」），全名永远配不上；'
            '代价是同名不同集团的公司会混进来，所以每一行都把登记写法列出来给你自己判断。</p>')


def _code_verdict(rows: Mapping[str, Any], code: str) -> str:
    """One sentence answering "so what" for a product code.

    Round 7 of the programme. `/code?code=NKB` opened with three bare numbers (295,439 器械 · 144 公司 · 4,106 失效记录) and a snapshot note;
    nothing said whether that is a concentrated field or a scattered one, and nothing said how strong the failure match is. A reader who
    clicked through from a company page needs both in one line.

    Every clause carries its denominator or its caveat: the device count is registration rows (a device with several codes is counted under
    each), the failure count is matched at **product-code level** - the weakest of the three matches the site uses - and a substring over-count
    is disclosed when a longer code shares the prefix.
    """
    devices = int(rows.get("devices") or 0)
    companies = int(rows.get("companies") or 0)
    failures = int(rows.get("failures") or 0)
    leaders = list(rows.get("leaders") or [])
    if not devices:
        return ""

    parts = [f'<b>{code}</b> 这个码下有 <b>{n(devices)} 台</b>注册器械、<b>{n(companies)} 家</b>公司']

    if leaders and devices < 200:
        # Measured on /code?code=MVV: 18 devices across 7 companies, largest 1 (5.6%) — saying 「没有谁过半，这是个分散的码」 about eighteen
        # registrations dresses a trivial population up as a market structure. Below 200 the honest sentence is that the sample is too small.
        parts.append('；这个码整体规模很小（不到 200 台），谈集中度没有意义')
    elif leaders:
        top_name, top_devices = leaders[0][0], int(leaders[0][1] or 0)
        share = top_devices * 100.0 / devices if devices else 0.0
        if share >= 40.0:
            parts.append(f'，其中 <b>{esc(str(top_name))}</b> 一家注册了 {n(top_devices)} 台（{share:.1f}%）——'
                         '这个码集中在一家手里')
        else:
            parts.append(f'，最大的一家 <b>{esc(str(top_name))}</b> 只有 {n(top_devices)} 台（{share:.1f}%）——'
                         '没有谁过半，这是个分散的码')

    if failures:
        parts.append(f'；MAUDE 里有 <b>{n(failures)} 条</b>失效记录与这个码相关，'
                     '但这是<b>产品码级</b>匹配（最弱的一档：同码不同型号、不同厂家都算进来），'
                     '不是这台器械本身的失效数')
    else:
        parts.append('；本库里没有与这个码相关的失效记录——这是"没关联到"，不是"没有不良事件发生过"')

    if rows.get("longer_codes"):
        parts.append(f'；器械数是<b>上限</b>，因为分类库里还有更长的码以 {esc(code)} 开头')

    return '<p class="verdict">' + "".join(parts) + '。</p>'


def code_page(code: str, store: Any = None, from_category: str = "") -> str:
    """One FDA product code: what it is, how many devices sit under it, who registers them, and what failed.

    Round 177, from the operator's note that the jumps are not good. Measured with a crawler over six pages: **every product-code link on the
    company page went to `/device?query=FSM` and landed on 「没有找到」** - 10 of 54 links from the Medtronic page, 25 of 116 from the
    Orthopedic page. The code was never a device query; the link was the defect.

    A product code is the FDA's own analytic unit (21 CFR class, specialty, regulation number), so it deserves a page rather than being
    pushed through a device search that cannot answer it.
    """
    want = " ".join(str(code or "").split()).upper()[:8]
    if not want:
        return ""
    closed = store is None
    if store is None:
        try:
            store = _reference_store()
        except Exception as error:  # noqa: BLE001
            quiet.note("code_page@1300", error)
            return ""
    rows: dict[str, Any] = {}
    read_error = ""
    try:
        row = store.conn.execute(
            "SELECT device_name, medical_specialty, regulation_number, device_class FROM product_code_class "
            "WHERE UPPER(product_code) = ? LIMIT 1", (want,)).fetchone()
        if row:
            rows["name"], rows["specialty"], rows["regulation"], rows["class"] = (
                str(row[0] or ""), str(row[1] or ""), str(row[2] or ""), str(row[3] or ""))
        # `product_codes` stores a JSON-ish list - `["NKB", "HWE"]` - so `LIKE '%NKB%'` is a **substring** match. Measured 2026-12-02: it
        # matches the token count exactly (295,439 either way, because no code begins with NKB), but that is luck. The honest, cheap guard:
        # a token-exact count needs four REPLACEs over 5,258,159 rows and timed the page out at 90 s - so the substring count stays, and a
        # lookup in `product_code_class` (5,181 rows, instant) reports when a **longer** code shares the prefix, because then the number
        # below is over-counted and the page must say so rather than look precise.
        # Round 180: three full scans of 5,258,159 rows made this page take **26 s**. `tools/build_code_stats.py` pre-aggregates the same
        # numbers once (53 s, 5,229 codes, nightly), so the page reads one row. The live scan stays as a fallback for the case where the
        # table has not been built yet - and the page says which one answered, because a stale snapshot and a live count are different
        # claims.
        like = f"%{want}%"
        rows["from_stats"] = False
        try:
            stat = store.conn.execute(
                "SELECT devices, companies, brands_json, built_at FROM code_stats WHERE UPPER(code) = ? LIMIT 1",
                (want,)).fetchone()
        except Exception:  # noqa: BLE001 - no table yet
            stat = None
        if stat is not None:
            rows["devices"] = int(stat[0] or 0)
            rows["companies"] = int(stat[1] or 0)
            # Round 676. Each row is now (brand, devices, company). The third element is None for snapshots
            # built before this round — the page then shows the brand without an owner rather than inventing one.
            rows["brands"] = [(str(item.get("brand") or ""), int(item.get("devices") or 0),
                               (str(item.get("company")) if item.get("company") else None))
                              for item in json.loads(stat[2] or "[]")]
            rows["built_at"] = str(stat[3] or "")
            rows["from_stats"] = True
        else:
            rows["devices"] = int(store.conn.execute(
                "SELECT count(*) FROM udi_device WHERE UPPER(product_codes) LIKE ?", (like,)).fetchone()[0] or 0)
            rows["companies"] = int(store.conn.execute(
                "SELECT count(DISTINCT company_name) FROM udi_device WHERE UPPER(product_codes) LIKE ?",
                (like,)).fetchone()[0] or 0)
            # Fallback path (no snapshot): the company column is already in this table, so ask for it. The
            # dominant owner per brand is the one this grouping returns first only because the query groups by
            # both columns and orders by count — so take the first row per brand below rather than the max.
            rows["brands"] = [(r[0], r[1], r[2]) for r in store.conn.execute(
                "SELECT brand_name, count(*) AS n, company_name FROM udi_device "
                "WHERE UPPER(product_codes) LIKE ? "
                "AND brand_name IS NOT NULL AND UPPER(TRIM(brand_name)) NOT IN "
                "('NA', 'N/A', 'N.A.', '', '-', 'NONE', 'UNKNOWN', 'NULL') "
                "GROUP BY brand_name, company_name ORDER BY n DESC LIMIT 40", (like,)).fetchall()]
        # Round 677. **The same regulation number, under different device names — the only form
        # 「不同技术路线」 takes in public data.**
        #
        # Measured 2026-12-10: 722 of 1,966 regulation numbers carry more than one device_name (36 %). Most of
        # that is subdivision inside one category (878.4800, orthopaedic implants, has 102 names). But some pairs
        # name genuinely different principles, and the sharpest is 870.3610:
        #
        #     DXY  Implantable Pacemaker Pulse-Generator
        #     PNJ  Leadless Pacemaker
        #
        # Wired versus leadless. A reader studying Micra is looking at exactly this fork, and nothing on the page
        # said the other branch existed.
        #
        # **This block does not claim the two are different technologies.** Deciding which sibling names are a
        # different route and which are spelling variants is a judgement the register cannot make, and the
        # discipline forbids dressing a keyword difference as a technical one. It lists the siblings with their
        # names and codes, and says who decides.
        rows["sibling_codes"] = []
        try:
            _reg = store.conn.execute(
                "SELECT regulation_number FROM product_code_class WHERE UPPER(product_code) = ? LIMIT 1",
                (want,)).fetchone()
            if _reg and _reg[0]:
                rows["regulation"] = rows.get("regulation") or str(_reg[0])
                rows["sibling_codes"] = [
                    (str(r[0]), str(r[1] or ""), str(r[2] or ""))
                    for r in store.conn.execute(
                        "SELECT product_code, device_name, device_class FROM product_code_class "
                        "WHERE regulation_number = ? AND UPPER(product_code) <> ? "
                        "ORDER BY product_code LIMIT 20", (_reg[0], want)).fetchall()]
        except Exception:  # noqa: BLE001 - no classification table means no siblings, not a broken page
            rows["sibling_codes"] = []
        rows["longer_codes"] = [
            str(r[0]) for r in store.conn.execute(
                "SELECT product_code FROM product_code_class WHERE UPPER(product_code) LIKE ? "
                "AND UPPER(product_code) <> ? LIMIT 8", (like, want)).fetchall()]
        # Round 180: a second copy of the brand query sat here. It overwrote the pre-aggregated list and cost 9 s per view -
        # the page stayed slow with `code_stats` in place, and the timings are what found it.
        rows["failures"] = int(store.conn.execute(
            "SELECT count(*) FROM maude_failure_index WHERE UPPER(product_code) = ?", (want,)).fetchone()[0] or 0)
        rows["leaders"] = store.conn.execute(
            "SELECT company_name, devices FROM code_leader WHERE UPPER(code) = ? ORDER BY rank LIMIT 10",
            (want,)).fetchall()
    except Exception as error:  # noqa: BLE001 - the page renders with what it has
        quiet.note("code_page@1310", error)
        # PHASE III round 51: remember WHY rows is empty. A broken store used to fall into the "no such code /
        # snapshot missed it" paragraph below, i.e. a failed read was reported as a claim about the FDA register.
        read_error = f"{type(error).__name__}: {str(error)[:120]}"
    try:
        if closed:
            store.close()
    except Exception:  # noqa: BLE001
        pass

    if not rows.get("devices") and not rows.get("name"):
        if read_error:
            return ('<div class="gap"><b>产品码读不出来。</b>读库失败：'
                    f'<code>{esc(read_error)}</code>。这不是「码写错了」或「快照没抓到这个码」，'
                    '而是当前读不到参考库；请稍后重试，若持续出现请报告这条错误。</div>')
        return (f'<p class="small muted">产品码 <code>{esc(want)}</code> 在分类库里没有记录，'
                '按这个码也数不到注册器械——要么码写错了，要么这份快照没抓到这个码。</p>')
    leaders = "".join(
        f'<tr><td>{n(rank)}</td><td><a href="/company?q={esc(quote(str(name)))}">{esc(str(name))}</a></td>'
        f'<td class="num">{n(int(devices or 0))}</td></tr>'
        for rank, (name, devices) in enumerate(rows.get("leaders") or [], 1))
    specialty = str(rows.get("specialty") or "")
    # Round 123：这里原来是**嵌套 f-string**——
    #     f'<tbody>{"".join(f"<tr>…{…}</tr>" for …)}'
    # 也就是外层 f-string 的表达式里又写了同引号的 f-string。这在 Python 3.12（PEP 701）合法，在 3.10/3.11 是
    # `SyntaxError: unterminated string literal`——CI 的 py3.10 job 就是这么红的。拆成变量，语法回到 3.10 可解析。
    # Round 676. Each row may carry a company (3-tuple) or not (2-tuple, from a snapshot built before this
    # round). The owner column is rendered only when at least one row has one — an empty column across ten rows
    # would imply the register holds no company for any of them, which is a different and false statement.
    _brand_items = rows.get("brands") or []
    _has_owner = any(len(item) >= 3 and item[2] for item in _brand_items)
    brand_rows = "".join(
        (f"<tr><td><a href=/device?query={esc(str(item[0]))}>{esc(str(item[0]))}</a></td>"
         f"<td class=num>{n(int(item[1] or 0))}</td>"
         + (f"<td class=small>{esc(str(item[2]))}</td>" if _has_owner else "")
         + "</tr>")
        for item in _brand_items)
    # 第 328 轮（创始人：「我想搜一个产品类目」）。搜「吻合器」时 FDA 记成两个码：
    # GAG（外科吻合器 318 台）与 GDW（可植入钉 934 台）。只展示一个码又不说明，读者会以为
    # 「吻合器只有三百多台」。这段把「我按什么理解了你」写进页面，并给出另一个码的入口。
    banner_html = ""
    if from_category:
        try:
            from .aliases import lookup_product_codes as _codes_of

            _hits = _codes_of(from_category)
        except Exception as error:  # noqa: BLE001 - no bridge is one banner fewer, not a failure
            quiet.note("code_page@banner", error)
            _hits = []
        _spans: list[tuple[str, str, int | None]] = []
        for _hit in _hits:
            for _one in _hit["codes"]:  # type: ignore[union-attr]
                _devices: int | None = None
                try:
                    _stat = store.conn.execute(
                        "SELECT devices FROM code_stats WHERE UPPER(code) = ? LIMIT 1",
                        (str(_one).upper(),)).fetchone()
                    if _stat:
                        _devices = int(_stat[0] or 0)
                except Exception as error:  # noqa: BLE001 - a missing snapshot is fewer numbers
                    quiet.note("code_page@banner_stat", error)
                _spans.append((str(_one).upper(), str(_hit["label"]), _devices))
        if len(_spans) > 1:
            _parts = []
            for _code, _label, _devices in _spans:
                _count = f"{_devices:,} 台器械" if _devices is not None else "器械数未统计"
                if _code == want:
                    _parts.append(f"<b>{esc(_code)}</b>（{esc(_label)} · {esc(_count)}）· 当前页")
                else:
                    _parts.append(f'<a href="/code?code={quote(_code)}">{esc(_code)}</a>'
                                  f"（{esc(_label)} · {esc(_count)}）")
            banner_html = (
                '<div class="notice" style="margin:0 0 12px">'
                f"你搜的是「{esc(from_category)}」，FDA 把它记成 {len(_spans)} 个产品码："
                + "　".join(_parts)
                + "。本页只讲一个码——另一个码里的器械不是不存在，只是没在这一页。"
                "</div>"
            )
    crumbs = _crumbs([("首页", "/"), ("技术领域", "/areas")]
                     + ([(specialty, f"/area?name={esc(specialty)}")] if specialty else [])
                     + [(f"产品码 {want}", "")])
    return (
        banner_html +
        crumbs +
        # Round 229: this page explains what a product code means, and the definition itself lives in
        # FDA's classification database. The heading named the code without a way to reach it.
        f'<h1>产品码 {_first_party_link("product_code", want)}</h1>'
        f'<p class="lede">{esc(rows.get("name") or "（分类库无此码）")}'
        f'{" · " + esc(rows["specialty"]) if rows.get("specialty") else ""}'
        f'{" · 21 CFR " + esc(rows["regulation"]) if rows.get("regulation") else ""}'
        f'{" · Class " + esc(rows["class"]) if rows.get("class") else ""}</p>'
        + _code_verdict(rows, want) +
        '<div class="grid" style="margin-top:12px">'
        f'<div class="card"><div class="num">{n(rows.get("devices") or 0)}</div><div class="small muted">注册器械</div></div>'
        f'<div class="card"><div class="num">{n(rows.get("companies") or 0)}</div><div class="small muted">公司</div></div>'
        f'<div class="card"><div class="num">{n(rows.get("failures") or 0)}</div><div class="small muted">失效记录</div></div>'
        '</div>'
        '<p class="small muted">器械数按注册条目计，一台设备带多个产品码时会在各码下分别计入——这是「注册了多少」，不是销量、不是市场份额。</p>'
        + (f'<p class="small muted">⚠ 这个数字按<b>子串</b>统计：分类库里还有更长的码以 <code>{esc(want)}</code> 开头'
           f'（{"、".join(esc(c) for c in rows["longer_codes"])}），所以上面的器械数把那些也算进来了——它是上限，不是精确值。'
           '精确值要逐行解析产品码，5,258,159 行会把这一页拖到超时。</p>'
           if rows.get("longer_codes") else "")
        + (f'<p class="small muted">这份数字是<b>预聚合快照</b>，建于 {esc(str(rows.get("built_at") or "")[:16].replace("T", " "))}'
           '（夜间重建）。它不是每次请求现算的：现算要扫 5,258,159 行、26 秒，快照读一行、0.2 秒。'
           '所以它可能比最新一批注册数据晚一晚——晚多少，上面这个时间就是答案。</p>'
           if rows.get("from_stats") else
           '<p class="small muted">⚠ 这份数字是<b>现算</b>的（预聚合表还没建），所以是这一页慢的原因（约 26 秒）。'
           '夜间任务会建表，之后这一页读一行就够。</p>')
        + (f'<h2>这个码下注册最多的公司</h2><div class="card"><table><thead><tr><th>#</th><th>公司</th><th>设备数</th>'
           f'</tr></thead><tbody>{leaders}</tbody></table></div>' if leaders else "")
        + (f'<h2>这个码下注册最多的品牌</h2><div class="card"><table><thead><tr><th>品牌</th><th>设备数</th>'
           f'{"<th>公司</th>" if _has_owner else ""}</tr></thead>'
           f'<tbody>{brand_rows}'
           f'</tbody></table></div><p class="small muted">点品牌进器械档案。品牌名是注册表的写法，'
           '写作 NA / N/A 的那些行没有品牌名，已排除。</p>' if rows.get("brands") else "")
        + (f'<h2>同一个法规号下的其他器械名</h2>'
           f'<p class="small muted">21 CFR {esc(str(rows.get("regulation") or ""))} 这一条法规下，FDA 还分了'
           f'{n(len(rows["sibling_codes"]))} 个别的器械名。'
           '<b>「器械名不同」不等于「技术路线不同」</b>——有的是细分，有的是换个说法。'
           '哪几个是真正的路线分叉，需要懂这个领域的人判断；这一页只把同一条法规下的名字列全。</p>'
           '<div class="card"><table><thead><tr><th>产品码</th><th>FDA 的器械名</th><th>分级</th></tr></thead>'
           f'<tbody>{"".join(chr(60) + "tr" + chr(62) + "<td>" + _first_party_link("product_code", c) + "</td>" + "<td class=small>" + esc(nm) + "</td>" + "<td class=small>" + esc("Class " + cl if cl else "—") + "</td></tr>" for c, nm, cl in rows["sibling_codes"])}</tbody>'
           f'</table></div>' if rows.get("sibling_codes") else "")
    )


#: 表格空值的统一写法。原来是 f-string 里带转义引号的表达式（3.12 允许，3.10/3.11 语法错误）。
EMPTY_DASH = "<span class='muted'>—</span>"


def soon_tag(year: object, this_year: object) -> str:
    """「当年未满」小标。同样从 f-string 表达式里抽出来，避免反斜杠出现在表达式内（round 123）。"""
    return '<span class="muted small"> · 当年未满</span>' if str(year) == this_year else ""


def own_tag(company_name: object, own: str = "") -> str:
    """「本公司」小标：把名字与当前页主体比较。抽成函数是因为它原先写成 f-string 里的带转义表达式，
    Python 3.12 允许 f-string 表达式里出现反斜杠，3.10/3.11 直接语法错误（round 123，CI py3.10 job 红）。"""
    if not own:
        return ""
    return ('<span class="muted small"> 本公司</span>'
            if str(company_name or "").strip().casefold() == own else "")


def _crumbs(items: list[tuple[str, str]]) -> str:
    """A trail back up, one level per hop.

    Round 179. Measured on the deep pages: `/code?code=FSM` and `/device?query=…` carried only the top nav and 「← 重新查询」 - the second
    one goes back to an empty search box, so a reader who arrived from a specialty page cannot return to it. A breadcrumb that names the
    parent is the difference between "I can explore" and "I have to retype the name".

    Each item is (label, href); an empty href renders as plain text (the current page).
    """
    if not items:
        return ""
    parts = []
    for label, href in items:
        text = esc(str(label))
        parts.append(f'<a href="{esc(href)}">{text}</a>' if href else f"<span>{text}</span>")
    return '<p class="crumbs small muted">' + " › ".join(parts) + "</p>"


def _unknown_summary_block(*, clearances, failures, trials, patents, papers) -> str:
    """#16. 一页之内把「还不知道的」汇总出来，而不是让读者在五节里各找一遍。

    Measured 2026-12-10 on /device?query=K263827: the page has five sections and every one of them can end in a
    gap reason code — only_generic_words_in_this_name in 相关论文, 
o_failure_in_swept_window in 现场失效, and so
    on. A reader who wants to know what this page does **not** know has to walk all five and read the fine print in
    each. That is the one question the founder's list puts last (#16 「哪些技术信息仍未知」) and the one the page
    answered worst: you could only find out by reading everything.

    This block is a **summary of stated gaps only**. It never infers an unknown from silence: a source with no gap
    and no rows is already described by its own section, and inventing a reason for it here would be a claim this
    function cannot support.
    """
    items: list[tuple[str, str]] = []

    # The clearance text: one entry per K number, because a device can have several and they fail differently.
    for number, summary in (clearances or {}).items():
        gap = getattr(summary, "gap", None)
        if gap:
            items.append((f"批文 {number} 的正文", str(gap)))

    for label, history in (("故障与召回", failures), ("在研试验", trials),
                           ("专利", patents), ("论文", papers)):
        gap = getattr(history, "gap", None) if history is not None else None
        if gap:
            items.append((label, str(gap)))

    if not items:
        return ('<h2>哪些信息仍未知</h2>'
                '<div class="card"><p class="small">这一页的五节都有内容，没有一项因为读不到而空着。'
                '这不等于全部已知——公开资料里没有的东西，我们也不会出现在任何一节里。</p></div>')

    rows = "".join(
        f'<tr><td>{esc(where)}</td><td class="small">{gap_note(code)}</td></tr>'
        for where, code in items)
    return ('<h2>哪些信息仍未知</h2>'
            '<div class="card"><p class="small muted">下面是这一页<b>因为读不到而没有内容</b>的部分，'
            '每一条都带原因码。汇总只收各节自己已经声明的空缺，不从沉默推断。</p>'
            f'<table><thead><tr><th>哪一节</th><th>为什么空着</th></tr></thead><tbody>{rows}</tbody></table></div>')


def _code_peers_block(peers: Mapping[str, Sequence[Mapping[str, Any]]], head: Any,
                      gap: str = "") -> str:
    """Who else registers under this device's product codes, and how big they are.

    The page already said how many devices sit behind the code ("DZE 321 台"); this says who they belong to,
    which is the question a reader evaluating one product actually asks. Read from the table the night builds -
    the grouping is 12.4 s on the production store.
    """
    codes = [str(code) for code in (getattr(head, "product_codes", None) or [])]
    shown = [(code, list(peers.get(code) or [])) for code in codes]
    shown = [(code, rows) for code, rows in shown if rows]
    if not shown:
        # A table that exists and cannot be read is not "no peers"; tools/store_probe.py found this path
        # returning {} for both.
        if gap:
            return ('<h3>同一产品码下还有谁</h3>'
                    '<div class="gap"><b>这张表暂时读不出来。</b>'
                    '「每个产品码下注册最多的公司」由夜间任务重算，'
                    f'当前按页面的列读不出来（{esc(gap[:70])}），所以这里没有内容——'
                    '不是这个产品码下没有别的公司。</div>')
        # Readable and empty is a different fact, and it used to render as nothing at all: a device under a
        # product code with no clearance-linked devices lost both this block and 同类规模 without a word
        # (measured 2026-11-29 on EBH: 1,305 registered devices, 0 of them linked to a 510(k)).
        if codes:
            listed = "、".join(esc(code) for code in codes[:3])
            return ('<h3>同一产品码下还有谁</h3>'
                    '<div class="gap"><b>这个产品码下没有可比的对象。</b>'
                    f'{listed} 在注册表里有设备，但其中没有一台关联到 510(k) 批文，'
                    '所以「每个码下注册最多的公司」和「同类规模」都算不出来——'
                    '这两项只统计已关联批文的设备，与章节 1 口径相同。'
                    '这不等于这个码下只有本公司。</div>')
        return ""
    own = str(getattr(head, "company_name", "") or "").strip().casefold()
    blocks = []
    for code, rows in shown:
        cells = "".join(
            f'<tr><td class="num">{n(item.get("rank"))}</td>'
            f'<td><a href="/company?q={esc(quote(str(item.get("company_name"))))}">'
            f'{esc(str(item.get("company_name"))[:52])}</a>'
            f'{own_tag(item.get("company_name"), own)}</td>'
            f'<td class="num">{n(item.get("devices"))}</td></tr>'
            for item in rows)
        stamp = str((rows[0] or {}).get("computed_at") or "")
        blocks.append(
            f'<div class="card"><h4>产品码 {esc(code)} 下注册最多的公司'
            f'<span class="muted small"> 算于 {esc(stamp or "未知")}</span></h4>'
            f'<table><thead><tr><th>#</th><th>公司</th><th>设备数</th></tr></thead>'
            f'<tbody>{cells}</tbody></table></div>')
    return ('<h3>同一产品码下还有谁</h3>'
            '<p class="muted small">按注册设备数排前几位。这是"注册了什么"，不是销量、不是市场份额；'
            '同一台设备带多个产品码时会在各码下分别计入。</p>'
            + "".join(blocks))


def _suggestion_block(names: Sequence[str]) -> str:
    """Registered brand names that contain what was typed.

    A miss used to end at "not in the register" while the register held three spellings one letter away
    (Clydesdal -> CLYDESDALE PTC™ Spinal System, Clydesdale, Clydesdale™ Spinal System). These are the
    register's own strings, so clicking one always answers.
    """
    if not names:
        return ""
    links = "".join(
        f'<li><a href="/device?query={esc(name)}">{esc(name)}</a></li>' for name in names[:5])
    return ('<div class="gap"><b>注册表里有这些相近的品牌名：</b>'
            f'<ul class="small">{links}</ul>'
            '<span class="muted small">按名称包含匹配，不是拼写纠正——点一个直接查。</span></div>')


def _device_id_shape(text: str) -> str:
    """Which register identifier this string looks like, if any.

    The miss page said "这个标识不在设备注册表里" for every input - for a K number that genuinely is not in the
    register, and for "zzzzq", which is not an identifier at all. Those are different statements: one is about
    coverage, the other about what the box accepts.
    """
    import re

    token = text.strip()
    if re.fullmatch(r"[Kk]\d{6}", token):
        return "K 号"
    if re.fullmatch(r"\d{9}", token):
        return "DUNS"
    if re.fullmatch(r"\d{14}", token):
        return "DI"
    if re.fullmatch(r"[A-Za-z]{3}", token):
        return "产品码"
    return ""


def _research_hits_for_device(ledger: str, query: str, refs: Sequence[Any]) -> int:
    """这台设备有多少份研究记录：读者输入的 query 与 refs 的标识都当 needle，按 report_id 去重。

    2026-12-14 第 52 轮：K 号批文页的 refs 是 UDI 器械（device_key 里没有这个 K 号），
    `/device?q=K263333` 的「研究记录」此前只在导航里出现，而 `/research?q=K263333` 有 1 份。
    """
    from . import research_pages as _rp

    needles: list[str] = []
    wanted = str(query or "").strip()
    if wanted:
        needles.append(wanted)
    for ref in list(refs or [])[:6]:
        ident = str(getattr(ref, "device_key", "") or "").split(":")[-1]
        if ident and ident not in needles:
            needles.append(ident)
    seen: set = set()
    for needle in needles:
        for row in (_rp.reports(ledger, limit=200, needle=needle) or []):
            seen.add(row.get("report_id"))
    return len(seen)


def _device_needs_disambiguation(refs: Any, query: str) -> bool:
    """A model name shared by different brands/companies must be chosen, not silently first-row picked."""
    if len(refs) <= 1 or any(ch.isdigit() for ch in str(query or "")):
        return False
    if not all(str(getattr(ref, "matched_by", "") or "").startswith("version_or_model") for ref in refs):
        return False
    brands = {str(getattr(ref, "brand_name", "") or "").strip().lower() for ref in refs if getattr(ref, "brand_name", None)}
    companies = {str(getattr(ref, "company_name", "") or "").strip().lower() for ref in refs if getattr(ref, "company_name", None)}
    return len(brands) > 1 and len(companies) > 1


def _device_choice_page(refs: Any, query: str) -> str:
    cards = []
    for ref in list(refs)[:10]:
        brand = str(getattr(ref, "brand_name", "") or "未命名器械")
        company = str(getattr(ref, "company_name", "") or "企业未登记")
        model = str(getattr(ref, "version_or_model", "") or getattr(ref, "catalog_number", "") or "")
        purpose = str(getattr(ref, "gmdn_name", "") or "")
        key = str(getattr(ref, "device_key", "") or "")
        di = key[3:] if key.startswith("di:") else ""
        target = "/device?query=" + quote(di or brand)
        cards.append(
            '<li style="margin:12px 0;padding:12px 0;border-top:1px solid var(--line)">'
            f'<a href="{esc(target)}"><b>{esc(brand)}</b></a>'
            f'<div class="small">企业：{esc(company)}</div>'
            f'<div class="small">型号：{esc(model or "未登记")} · 用途：{esc(purpose or "未登记")}</div>'
            '</li>')
    body = (f'<h1>「{esc(str(query))}」有多个同名器械</h1>'
            '<p class="lede">型号名相同，但企业、器械类别或用途不同；请先选择要查看的器械。'
            '以下候选都来自 FDA UDI 注册表，未默认选择其中任何一台。</p>'
            '<ul class="feed" style="list-style:none;padding:0">' + "".join(cards) + '</ul>'
            '<p class="small muted">也可以改用企业名、DI、K 号或更完整的型号名检索。'
            f'<a href="/answer?q={quote(str(query))}">四条线一起查 →</a></p>')
    return layout(title=f"{query} · 多个器械候选 · MedRadar", body=body, active="device")


def device_dossier(timeline: Any, *, query: str, store: Any = None,
                   substituted_from: str = "", suggestions: Sequence[str] = (),
                   routed_from: str = "", code_peers: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
                   code_peers_gap: str = "", company_alternatives: Sequence[str] = (),
                   alias_from: str = "") -> str:
    refs = timeline.refs
    _flagship = None
    _flagship_html = ""
    _flagship_summary = ""
    _render_flagship_html = None
    _render_flagship_summary = None
    try:
        from .flagship_evidence import (
            resolve_flagship as _resolve_flagship,
            render_flagship_html as _render_flagship_html,
            render_flagship_summary as _render_flagship_summary,
        )
        _flagship = _resolve_flagship(query, refs=refs)
        try:
            timeline.flagship = _flagship
        except Exception:  # noqa: BLE001
            pass
        _flagship_html = _render_flagship_html(_flagship) if _flagship else ""
        _flagship_summary = _render_flagship_summary(_flagship) if _flagship else ""
    except Exception:  # noqa: BLE001 - old page must still work without flagship data
        _flagship = None
    if _device_needs_disambiguation(refs, query):
        _choice = _device_choice_page(refs, query)
        if _flagship and _render_flagship_html:
            try:
                _compact = _render_flagship_html(_flagship, compact=True)
                if _compact:
                    _choice = _choice.replace("</body>", _compact + "</body>")
            except Exception:  # noqa: BLE001
                pass
        return _choice
    if not refs:
        shape = _device_id_shape(query)
        # Two different misses. An identifier-shaped string that is absent is a coverage statement; anything
        # else was never an identifier, and "not in the register" would be a claim about nothing.
        # 2026-12-14 — 这段话原来以「「X」不像 K 号、DI、DUNS 或产品码」开头：把一次没查到说成**输入不合格式**，
        # 把责任推给读者。真实的失败原因是「这四个名字空间里都没有」，而读者能做的下一步有三条：换成英文类别词、
        # 换成公司名、或直接查编号。文案改成先说我们查了什么，再给下一步，不再评判输入。
        shape_note = (f'<div class="gap"><b>「{esc(query)}」看起来是「{esc(shape)}」，但注册表里没有这个号码。</b>'
                      '注册表是 FDA 公开文件的镜像，没有这个号码意味着我们这边没有，'
                      '不代表 FDA 从未发出过它——只说明它不在本次镜像里。</div>'
                      if shape else
                      f'<div class="gap"><b>没查到「{esc(query)}」。</b>'
                      '已经按型号、品牌、公司名和产品码四条路都查过，都没有匹配。'
                      '下一步可以试：换一个更常见的说法（例如把「血糖仪」换成「血糖监测」）、'
                      '输入英文注册名、或者直接给编号（K 号 / DI / DUNS）。</div>')
        # ENG-248 实测：`?query=FARAPULSE` 只说「没有找到」，而库里躺着 10 条标题级研究——
        # UDI 里没有这个品牌名（器械按 FARAWAVE/FARADRIVE 注册）。
        # 「注册表没有这个名字」不等于「我们没有关于它的证据」，所以先把它有的摆出来。
        brand_evidence = _official_and_direct_html(timeline)
        # 2026-12-14 第 42 轮：`/device?q=K260372` 与 `?q=K260417` 说「没有数据」，
        # 可 `/research?q=K260372` 有 1 份记录（按提交号算）。注册表里没有这个号码 ≠ 没有研究记录。
        _research_hits = 0
        try:
            from . import research_pages as _rp

            _ledger_path = os.path.join(
                str(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar"), "radar.db")
            _research_hits = int(_rp.count(_ledger_path, needle=str(query or "").strip()) or 0)
        except Exception:  # noqa: BLE001 - 读不到账本不改变这一页的结论
            _research_hits = 0
        research_hint = (
            f'<p class="small">不过研究记录里有 <b>{n(_research_hits)}</b> 份以「{esc(str(query))}」为提交号的记录——'
            f'<a href="/research?q={esc(quote(str(query).strip()))}">看这几份研究记录 →</a></p>'
            if _research_hits else "")

        body = (f'<h1>没有找到「{esc(query)}」</h1>'
                '<p class="lede">可以输入 K 号、DI、DUNS、型号、品牌或公司名。</p>'
                + shape_note
                # A Chinese name cannot match an English legal name, and saying only "not in the
                # register" leaves the reader thinking the product has never heard of the company.
                + (_cjk_hint(query, action="/device") if _looks_chinese(query) else "")
                # Every gap this search recorded, not just "not in the register". A name scan that hit
                # its time budget means the answer is "we stopped looking", which is a different claim
                # from "it is not there" - and the hardcoded code below used to hide exactly that.
                + "".join(gap_note(code) for code in dict.fromkeys(
                    code for code in (timeline.gaps or []) if code != "device_not_in_udi_register"))
                + (('<p class="small muted">这一页是「一个框查全部」按内容判断后送来的：'
                    '它看起来不像论文编号，也不是技术领域名，所以走了器械查询。</p>')
                   if routed_from == "search" else "")
                + _suggestion_block(suggestions)
                + gap_note("device_not_in_udi_register")
                + research_hint
                + '<form class="search" method="get" action="/search">'
                  '<input type="search" name="q" value="" aria-label="查询">'
                  '<button type="submit">再查一次</button></form>'
                + '<p class="small muted">例如：'
                  '<a href="/device?query=X1209255">X1209255</a> · '
                  '<a href="/device?query=K213506">K213506</a> · '
                  '<a href="/device?query=Medtronic">Medtronic</a></p>'
                + _flagship_html + brand_evidence)
        return layout(title="没有找到 · MedRadar", body=body, active="device")

    head = refs[0]
    first_key = head.device_key
    # 第 345 轮。**精确 K 号的主语是批文，不是它下面登记的某一台器械。**
    # 实测 2026-12-14：/device?q=K160176 标题是「Tri-Staple 2.0」（SIGRADXT，loading unit，
    # 一个钉仓/耗材），而这份 510(k) 正文写着 `Signia Stapler`。
    _identity = getattr(timeline, "clearance_identity", None) or {}
    subject_name = str(_identity.get("device_name") or "") or (head.brand_name or query)
    subject_note = ""
    if str(_identity.get("device_name") or "") and str(_identity.get("identifier") or ""):
        subject_note = (f'<p class="small muted">批文 '
                        f'<code>{esc(str(_identity.get("identifier")))}</code>'
                        f' 的器械名；下面列的是这份批文下登记的器械</p>')
    papers = (timeline.papers or {}).get(first_key)
    trials = (timeline.trials or {}).get(first_key)
    patents = (timeline.patents or {}).get(first_key)
    failures = (timeline.failures or {}).get(first_key)
    spec_count = sum(int((b or {}).get("count") or 0) for b in (timeline.specs or {}).values())
    unreadable_spec_count = sum(
        int((b or {}).get("excluded_unreadable") or 0) for b in (timeline.specs or {}).values())

    # The summary must not say more than the sections below it. Measured on X1209255: the cards read
    # "200 在研试验" and "2 相关论文" while the sections said 按集团名匹配 and 公司级匹配（不等于这台设备）.
    # A reader skimming the top takes those numbers as facts about this device, which is exactly the
    # overstatement the rest of the page refuses to make.
    def card(value: Any, label: str, note: str = "") -> str:
        # A qualifier on a zero is noise: "0 失效记录 · 品牌族匹配" describes a match that returned
        # nothing, and the reader learns nothing from which method found nothing.
        qualifier = f'<i>{esc(note)}</i>' if note and n(value) != "0" else ""
        return (f'<div class="stat"><b>{n(value)}</b><span>{esc(label)}</span>'
                f'{qualifier}</div>')

    failure_note = ("品牌族匹配" if getattr(failures, "method", "") == "brand_exact" else "")
    # Round 84: trials are never device-specific here - they come from a sponsor query. Every non-zero count therefore gets a label:
    # 「集团级」 when the key was a group token, 「公司级」 when it was the full company name. An unlabelled 1,678 on one adaptor's page read
    # as that adaptor's trials.
    _trial_method = getattr(trials, "method", "")
    trial_note = {"sponsor_group": "集团级", "sponsor_query": "公司级"}.get(_trial_method, "")
    paper_note = ("公司级" if getattr(papers, "level", "") == "company" else "")
    # Round 616. **A patent count with no source label is a claim about the wrong subject.**
    #
    # There are now two patent sources and they answer different questions: `bulk_patent` is a US registry
    # sample keyed by assignee string, while the European Publication Server rows are publications keyed by
    # the applicant **as printed**. A reader who sees 「12 专利」 must know which of the two it is, because
    #「12 件美国授权」and「12 件欧洲公开」are not the same claim about a company's position.
    # Round 700. **The card said 「9 专利」 with no qualifier, while §4 and the ledger both said 公司级.**
    #
    # Measured 2026-12-10, the six cards on `/device?query=K263827`:
    #
    #     1 批文 · 0 规格条目 · 0 失效记录 · 855 在研试验 公司级 · 9 专利 · 0 相关论文
    #
    # `855 在研试验` carries 「公司级」 because trials come from a sponsor query; `9 专利` carries nothing even
    # though its rows are assignee-level, which the ledger row and §4 both state. A reader skimming the top takes
    # 9 as a fact about this device — the same overstatement this file's own comment (round 84, on trials)
    # forbids. The patent lane now says which lane it is; the source label (`欧洲公开`, `含其他写法`) appends
    # rather than replaces, because those answer a different question.
    _patent_method = getattr(patents, "method", "") if patents else ""
    _patent_scope = "公司级" if getattr(patents, "patents", 0) else ""
    if _patent_method == "epo_publication_server":
        patent_note = " · ".join(x for x in (_patent_scope, "欧洲公开") if x)
    elif _patent_method:
        patent_note = " · ".join(
            x for x in (_patent_scope,
                        "含其他写法" if (patents and getattr(patents, "variants", None)) else "") if x)
    else:
        patent_note = _patent_scope

    summary_cards = ""
    # 2026-12-14：这六张卡片与上面的三问三答说的是同一批数（批文 / 规格 / 失效 / 在研试验 / 论文 / 专利）。
    # 页面把同一件事说两遍，读者就开始把它当数据库 ——— 卡片的活已经由三问接走，这里不再渲染。
    # Round 173, from actual use. Measured: a reader searching 「Medtronic」 landed on INFINITY™ Occipitocervical … and saw
    # 「0 批文 · 0 规格条目 · 0 失效记录」 with no explanation, while 5,258,159 devices and 20,112 approval rows sat in the same
    # database. Only 17,613 devices (0.33%) carry an approval link, so a bare zero is the **normal** case and reading it as
    # "this device is undocumented" is the wrong conclusion. Every zero now says which zero it is.
    zero_notes: list[str] = []
    if not len(timeline.clearances):
        zero_notes.append(
            # Round 198: 「20,112 条批文」 was a row count, not a clearance count - measured, `udi_premarket` holds 20,112
            # (device × submission) rows across only **5,634 distinct submission numbers**. Calling the rows 「批文」 overstated clearances by
            # 3.6×, which is the same 「rows as records」 error the trial table had.
            "批文 0：这台器械在 <code>udi_premarket</code> 里没有关联的 510(k)。全库的批文表存了 20,112 行"
            "「器械×批文」关系，只对应 <b>5,634 个不同的批文号</b>，而这些关系只连到 17,613 台器械"
            "（占 5,258,159 台的 0.33%），所以这是<b>注册表没把批文连过来</b>，不是「它没有批文」。"
            f'同一家公司名下还有 <a href="/company?q={esc(quote(getattr(head, "company_name", "")))}">批文可查</a>。')
    if not spec_count:
        # Round 670. **This sentence contradicted the card directly above it.**
        #
        # Measured 2026-12-10 on `/device?query=K263827`: the card read 「1 批文」 and this note read 「这台器械没有
        # 关联批文，所以没有可读的摘要」. Both were printed from the same page. `clearances` had one entry (the
        # summary we do hold) while `spec_count` was zero, and the note explained the zero with a cause that was
        # false for this device — it has a clearance, the splitter just found nothing measurable in it.
        #
        # The two causes are different and now say so: no clearance at all (the chain is broken upstream) versus
        # a clearance whose text yields no value (the chain arrives, the extractor reads nothing).
        if not len(timeline.clearances):
            zero_notes.append(
                "规格 0：规格是从 510(k) 摘要正文里读出来的（40,731 份语料）；"
                "这台器械没有关联批文，所以没有可读的摘要——"
                "<b>这一栏为 0 不等于厂家没写规格</b>，是这条链断了。")
        elif unreadable_spec_count:
            zero_notes.append(
                f"规格 0：本次提取的 <b>{n(unreadable_spec_count)}</b> 条数字命中来自乱码或编码损坏的原句，"
                "已全部扣留，不计作已确认规格——<b>这一栏为 0 不等于厂家没写规格</b>。")
        else:
            zero_notes.append(
                "规格 0：这台器械<b>有</b>批文，摘要正文也读到了，但从里面没有抽出可量化的参数"
                "（功率、频率、尺寸、压力等）——<b>这一栏为 0 不等于厂家没写规格</b>，"
                "是这份摘要里没有带单位的数值，或者数值在未被分段的那部分正文里。")
    # Round 103, measured on the trial table: **8** query keys are truncated by the 200-row fetch cap, and the worst is `COLLEGE` with
    # 自报 13,919 / 已抓 200. The device page printed such a count as if it were the total. The constitution says the cap must be stated
    # (「试验 200 上限 vs 自报 1,679」), so when the search itself reported more than we fetched, the page says so.
    trial_cap_note = ""
    if getattr(trials, "capped", False):
        _reported = getattr(trials, "reported", None)
        trial_cap_note = (
            f'<p class="small" style="color:var(--bad)"><b>这是一个上限，不是全部：</b>'
            f'本页的 {n(getattr(trials, "trials", 0))} 条是抓取上限截断后的结果，'
            + (f'检索本身自报 <b>{n(_reported)}</b> 条，还差 {n(int(_reported) - int(getattr(trials, "trials", 0) or 0))} 条没有抓。'
               if _reported else '检索自报的总数没有记录。')
            + '</p>')

    # Round 102: 「集团级 1,678」对读器械页的人是个陷阱——他很可能读成「这家法人做了 1,678 个试验」。
    # 实测这台器械：本法人 63（3.8%）· 集团其它法人 1,615。规则写在 trials.normalise_sponsor：
    # 申报人归一化后与本法人核心名**完全相等**才算本法人，带任何限定词都算集团其它法人。
    trial_split_note = ""
    _own = int(getattr(trials, "own", 0) or 0)
    _other = int(getattr(trials, "group_other", 0) or 0)
    _academic = int(getattr(trials, "other_academic", 0) or 0)
    _samples = [str(x) for x in (getattr(trials, "academic_samples", None) or [])][:3]
    _keys = int(getattr(trials, "group_keys", 0) or 0)
    _union = int(getattr(trials, "group_union", 0) or 0)
    _total_trials = int(getattr(trials, "trials", 0) or 0)
    if _total_trials and (_own or _other):
        _share = _own / _total_trials * 100
        trial_split_note = (
            f'<p class="small muted">这 {n(_total_trials)} 条里，申报人字段写的就是本法人'
            f'（{esc(str(getattr(trials, "sponsor", "") or ""))}）的有 <b>{n(_own)}</b> 条（{_share:.1f}%），'
            f'写的是<b>其它申报人</b>的有 <b>{n(_other)}</b> 条'
            + (f'（其中 <b>{n(_academic)}</b> 条来自医院/大学等机构'
               + (f'，例如 {esc("、".join(_samples))}' if _samples else '')
               + '）' if _academic else '')
            + '——「集团级」只意味着这些是<b>按公司名检索出来的试验</b>，'
            '不等于集团法人拥有；其它申报人里既有子公司，也有医院、大学与个人研究者。'
            # 第 289 轮实测：`PITON™ TRI-ADAPTOR` 卡片写「1,678（集团级）」，而这是**一个查询名**的数；
            # 同集团四个查询名并集是 1,682。读者把「集团级」读成全集团，差的那 4 个就悄悄丢了。
            + ((f' 另外，这 {n(_total_trials)} 条只是查询名 '
                f'<code>{esc(str(getattr(trials, "query_key", "") or getattr(trials, "sponsor", "") or ""))}</code> 一个口径；'
                f'本集团共 <b>{_keys}</b> 个查询名，名称族并集是 <b>{n(_union)}</b> 个不同的试验。')
               if _keys > 1 and _union and _union != _total_trials else '')
            + '</p>')

    # Round 678. **The trials table has no condition field, and a reader looking for competitors by indication
    # would assume it does.**
    #
    # Measured 2026-12-10: `trial` has `query_key / nct_id / lead_sponsor / title / status / phase / study_type /
    # start_date / completion_date / enrollment / interventions / countries` — **no `condition`**, which
    # ClinicalTrials.gov does publish and our collector never asked for. What the titles carry is the device, not
    # the indication:
    #
    #     NCT02536118  Micra Transcatheter Pacing System Post-Approval Registry
    #     NCT04253184  Micra AV Transcatheter Pacing System Post-Approval Registry
    #
    # So 「which competitors run trials in the same indication」 cannot be answered from this table. Writing it
    # down matters because the number 855 invites exactly that question: a reader who wants the cross-route
    # competitor set (leadless versus wired) needs indication overlap, and we would otherwise let them believe the
    # page had it.
    if _total_trials:
        # Round 699. **This sentence was written in round 678, when it was true, and the field arrived in 679.**
        #
        # The page kept saying 「这张试验表没有适应症字段」 for twenty rounds after `condition` was added to the
        # trial table and backfilled (7,879 of 12,294 rows). A reader following the page's own advice — that the
        # cross-route competitor question 「答不了」 — would not look for the filter that `?condition=` now
        # provides. Stale text is worse than missing text: it actively closes a door that has since opened.
        #
        # What is still true is narrower: the column exists and is 64 % populated, and the 36 % blank is the
        # trial's own omission (measured in round 680 against three other fields). And this table shows only the
        # device's sponsor's trials, so indication overlap still needs the `/trials?condition=` filter.
        _cond_have = int(getattr(trials, "condition_have", 0) or 0)
        _cond_blank = int(getattr(trials, "condition_blank", 0) or 0)
        if _cond_have or _cond_blank:
            trial_split_note += (
                f'<p class="small muted">这张试验表的<b>适应症</b>一列来自 ClinicalTrials.gov 的 '
                f'<code>condition</code>：这 {n(_cond_have + _cond_blank)} 条里 {n(_cond_have)} 条有值、'
                f'{n(_cond_blank)} 条没有（没填是试验自己的省略，不是我们丢的）。'
                '要问「谁在同一个适应症上做试验」，用 '
                '<a href="/trials?condition=…">按适应症筛在研试验</a>——'
                '下面这张表只列这个申办方的试验，覆盖不到别家。</p>')
        else:
            trial_split_note += (
                '<p class="small muted">这张试验表<b>没有适应症字段</b>（采集时没有取 ClinicalTrials.gov 的 '
                '<code>condition</code>），标题写的是器械名而不是病种。所以「谁在同一个适应症上做试验」'
                '这一栏答不了——<b>不是没有这样的试验，是我们没有这个字段</b>。</p>')

    if not getattr(patents, "patents", 0):
        # Round 100: 批文 and 规格 already explained their zero in this block; 专利 did not, and `card()` deliberately hides a zero note, so the reason existed only sixty lines further down in §4.
        #
        # Round 671. **Three of the four gap codes fell through to the one sentence that blames the company.**
        #
        # `device_view` defines four codes; this dictionary matched one exactly and one by a spelling that does
        # not exist:
        #
        #     GAP_NO_PATENT_MATCH    = "no_patent_for_this_assignee"     → matched
        #     GAP_NO_PATENT_SOURCE   = "patent_bulk_tables_absent"      → dict said "patent_tables_absent" ✗
        #     GAP_PATENT_NOT_FETCHED = "patent_assignee_not_fetched"    → absent ✗
        #     GAP_PATENT_CREDENTIAL  = "patent_source_needs_credential" → absent ✗
        #
        # All three landed on 「专利表里没有这个受让人的记录」 — a statement about the company, printed for three
        # conditions that are all statements about **us**: the tables were never imported, we never searched this
        # name, or the source needs a credential this deployment does not have. 「我们没搜」 written as 「它没有」
        # is exactly the substitution the evidence discipline forbids.
        _gap = str(getattr(patents, "gap", "") or "")
        zero_notes.append(
            {
                "no_patent_for_this_assignee":
                    "专利 0：这个公司名我们搜过，专利库按受让人没有命中。"
                    "<b>这不是它没有专利</b>——是这次检索没有返回。",
                "patent_bulk_tables_absent":
                    "专利 0：专利表没有导入，所以这一栏<b>不知道</b>，不是「没有」。",
                "patent_assignee_not_fetched":
                    "专利 0：<b>这个公司名我们还没有搜过</b>，所以这一栏是空的——"
                    "空的不是它的专利，是我们的检索。",
                "patent_source_needs_credential":
                    "专利 0：这条来源需要凭据才能查，这个部署里没有配置，所以这一栏<b>不知道</b>。",
            }.get(_gap, "专利 0：专利表里没有这个受让人的记录。"))

    zero_notes_html = "".join(f'<p class="small muted">{item}</p>' for item in zero_notes)

    others = ""
    if len(refs) > 1:
        rows = "".join(
            f'<tr><td>{esc(ref.brand_name or "—")}</td>'
            f'<td>{esc(ref.version_or_model or "—")}</td>'
            f'<td class="muted small">{_first_party_link("udi_di", ref.di) or "—"}</td>'
            f'<td class="muted small">{esc(_matched_by_label(ref.matched_by))}</td></tr>'
            for ref in refs[:20])
        others = (f'<h2>同批匹配到的其他 {n(len(refs) - 1)} 台</h2>'
                  '<div class="card"><table><thead><tr><th>品牌</th><th>型号</th>'
                  f'<th>DI</th><th>匹配方式</th></tr></thead><tbody>{rows}</tbody></table></div>')

    clearance_html = "".join(
        _clearance_block(number, summary, (timeline.specs or {}).get(number),
                         (timeline.materials or {}).get(number))
        for number, summary in timeline.clearances.items()) or gap_note(
        "no_clearance_linked_to_this_device")

    if failures and getattr(failures, "total", 0):
        label = {"model_exact": "型号精确匹配", "brand_exact": "品牌族匹配（较弱）"}.get(
            getattr(failures, "method", ""), getattr(failures, "method", ""))
        by_type = "".join(
            f'<tr><td>{esc(name)}</td><td class="num">{n(count)}</td></tr>'
            for name, count in sorted((failures.by_type or {}).items(), key=lambda kv: -kv[1]))
        failure_html = (f'<div class="card"><h4>{n(failures.total)} 条 · {esc(label)}</h4>'
                        f'<table><tbody>{by_type}</tbody></table></div>')
    else:
        # Round 69: a brand-string miss is not evidence of absence. Measured on POWEReam (codes NKB+HWE): the gap said
        # 「已扫过的窗口里没有这台设备的失效记录」 while those codes hold 4,302 events. The number now sits next to the gap,
        # labelled as scope so nobody reads it as this device's history.
        scope = getattr(failures, "code_scope", None) or {}
        scope_events = scope.get("events")
        scope_html = ""
        if isinstance(scope_events, int) and scope_events > 0:
            by_type = scope.get("by_type") or {}
            parts = " · ".join(f'{label} {n(int(by_type.get(key) or 0))}'
                               for key, label in (("Malfunction", "故障"), ("Injury", "伤害"), ("Death", "死亡"))
                               if int(by_type.get(key) or 0))
            codes = "、".join(esc(str(code)) for code in (scope.get("codes") or [])[:4])
            scope_html = (
                f'<p class="small">但<b>同品码</b>（{codes}）在索引里有 <b>{n(scope_events)}</b> 条事件'
                + (f'（{parts}）' if parts else "")
                + '。<b>这不是这台设备的记录</b>：一个产品码由多家厂商共用，上面那个空是"品牌/型号没匹配到"，'
                  '不是"这类器械没人报过"。要查它本人，只能按型号或序列号去找原始报告。</p>')
        elif scope_events == 0:
            scope_html = ('<p class="small muted">同品码在这个索引里也没有事件——'
                          '这个码的窗口确实扫过且为空，不是我们没查。</p>')
        failure_html = (gap_note(getattr(failures, "gap", "") or "no_failure_in_swept_window")
                        + (f'<div class="card">{scope_html}</div>' if scope_html else ""))

    if trials and getattr(trials, "trials", 0):
        level = "集团级（不等于这台设备）" if getattr(trials, "method", "") == "sponsor_group" else "精确"
        rows = "".join(
            f'<tr><td>{esc((item.get("start_date") or "—")[:10])}</td>'
            # Round 212: measured on the box, `/trials?q=medtronic` held **16 NCT numbers and zero
            # links** - the largest unlinked identifier surface left on the site. Same helper the
            # company page uses.
            f'<td>{_first_party_link("trial", item.get("nct_id") or "")}</td>'
            f'<td>{esc((item.get("title") or "")[:88])}</td>'
            f'<td class="muted small">{esc(item.get("status") or "")}</td>'
            # Round 680. The indication, which ClinicalTrials.gov publishes and the parser only started
            # reading this round. A blank renders as `—` and the sentence below the table explains why 35 % of
            # rows have none: measured, those rows are complete by every other measure, so the blank is the
            # trial's own omission rather than a fetch we cut short.
            f'<td class="muted small">{esc((item.get("condition") or "—")[:52])}</td>'
            f'<td class="num">{n(item.get("enrollment") or 0)}</td></tr>'
            for item in (trials.recent or [])[:8])
        shown = len(trials.recent or [])
        cut = (f"，此处显示前 {n(shown)} 项" if int(trials.trials) > shown else "")
        _cond_have = int(getattr(trials, "condition_have", 0) or 0)
        _cond_blank = int(getattr(trials, "condition_blank", 0) or 0)
        _cond_note = ""
        if _cond_have or _cond_blank:
            _cond_total = _cond_have + _cond_blank
            _cond_note = (
                f'<p class="small muted">「适应症」一列：这 {n(_cond_total)} 条试验里 {n(_cond_have)} 条填了、'
                f'{n(_cond_blank)} 条没填。'
                # The distinction that matters: an empty cell here is the trial's silence, not our loss.
                '没填的那些<b>不是我们没取到</b>——按其它字段看它们是完整记录（有干预名、有入组数、有国家），'
                '是试验自己没填 ClinicalTrials.gov 的 <code>condition</code>。</p>'
                if _cond_blank else
                f'<p class="small muted">「适应症」一列来自 ClinicalTrials.gov 的 <code>condition</code>；'
                f'这 {n(_cond_total)} 条全部有值。</p>')
        trial_html = (f'<div class="card"><h4>{n(trials.trials)} 项 · 申办方'
                      f'「{esc(trials.sponsor)}」· {esc(level)}{cut}</h4>'
                      '<table><thead><tr><th>起始</th><th>NCT</th><th>标题</th>'
                      f'<th>状态</th><th>适应症</th><th>入组</th></tr></thead><tbody>{rows}</tbody></table>'
                      f'{_cond_note}</div>')
    else:
        trial_code = getattr(trials, "gap", "") or "no_trial_for_this_sponsor"
        # Name the denominator when the gap is about our coverage rather than the company's activity.
        trial_extra = ""
        if trial_code == "trial_sponsor_not_searched" and getattr(trials, "searched_names", 0):
            trial_extra = ('<br><span class="muted small">试验库目前是按 '
                           f'{n(getattr(trials, "searched_names"))} 个公司名抓的</span>')
        trial_html = gap_note(trial_code, extra=trial_extra,
                              where=str(getattr(trials, "sponsor", "") or getattr(trials, "organization", "") or ""))

    if patents and getattr(patents, "patents", 0):
        # Round 616. **「受让人」is the wrong word for a European publication.** A US `bulk_patent` row is
        # keyed by the assignee recorded against a granted patent; an EPO row is keyed by the applicant
        # **as printed on the publication**, which for an application is not the same relationship and for
        # a grant is the proprietor. Naming the wrong one tells the reader the count means something it
        # does not.
        patent_html = _patent_card(patents)
    else:
        patent_html = gap_note(getattr(patents, "gap", "") or "patent_bulk_tables_absent",
                               where=str(getattr(refs[0], "company_name", "") or "") if refs else "")

    # Round 618. **「我们查过这个名字，EPO 上没有」and「EPO 上有一个名字相近的申请人」are different facts.**
    #
    # Measured 2026-12-10: `/device?query=K263827` (FARADRIVE+, Boston Scientific) showed no European row at all,
    # because the UDI register says `Boston Scientific Corporation` and the EPO publication prints
    # `Boston Scientific Scimed, Inc.`. The reader could not tell 「this company publishes nothing in Europe」
    # from 「we looked up the wrong string」. The names are listed as a **name coincidence only** — we have no
    # evidence of a corporate relationship, so calling it a subsidiary would be an inference sold as a fact.
    #
    # `european` has to be bound before the near misses are read: they live on the European history whenever
    # the US table produced the answer, and reading `patents.near_misses` alone found nothing on that page.
    european = getattr(patents, "european", None) if patents else None
    _misses = [str(x) for x in (getattr(patents, "near_misses", None) or []) if x]
    if not _misses and european is not None:
        _misses = [str(x) for x in (getattr(european, "near_misses", None) or []) if x]
    if _misses:
        patent_html += ('<div class="card"><h4>EPO 上另有名字相近的申请人，我们没有合并</h4>'
                        '<p class="muted small">这些名字的开头与我们会查的公司名相同，'
                        '但我们<b>没有证据</b>证明它们与这家公司是同一法人（可能是子公司、前身，'
                        '也可能是无关企业）。所以它们的专利不计入上面的数字。'
                        '如果其中一个是你要找的，请直接搜那个名字。</p>'
                        '<ul>' + "".join(f'<li>{esc(name)}</li>' for name in _misses[:8]) + '</ul></div>')

    # Round 617. **The European answer is a second card, not a fallback.** Measured 2026-12-10: `Alcon Inc.`
    # had one European publication in the ledger while the page showed only the US table's figure. The two
    # counts answer 「几件美国授权」and 「哪些欧洲公开」; whichever one the US table produced, the reader is owed
    # the other as well.
    if european and getattr(european, "patents", 0) and getattr(european, "method", "") == "epo_publication_server":
        patent_html += _patent_card(european)

    # Round 642. **#9: 「直接研究这台设备」和「解释它的基础原理」是两种主张，页面必须分开。**
    #
    # `PaperHistory.direct` 的注释从 ENG-238 起就写着「与 recent（全文提及）是两种主张，页面分开显示，不合并
    # 成「N 篇」」——**而页面从来没读过这个字段**。所以一个读者看到「3 篇 · 设备名匹配」时，无法知道那是三篇
    # 论文的**标题里**出现了这个设备名（直接研究），还是三篇正文顺带提了一句（背景）。
    #
    # 这两件事对一个要研究竞品的工程师用处完全不同：前者要读，后者只说明这个领域有人在做。
    #
    # 标题级匹配是 `paper_device_link.match_level='title'`，是 A/B 级证据；全文提及是 C 级。分开列，各自说清。
    direct_rows = ""
    _direct = list(getattr(papers, "direct", None) or []) if papers else []
    if _direct:
        direct_cells = "".join(
            f'<tr><td>{esc((item.get("year") or "—")[:10])}</td>'
            f'<td>{_paper_link(item.get("paper_id") or "")}</td>'
            f'<td>{esc((item.get("title") or "")[:90])}</td></tr>'
            for item in _direct[:8])
        direct_rows = (
            f'<div class="card"><h4>{n(len(_direct))} 篇标题直接提到这台设备</h4>'
            '<p class="muted small">匹配方式：论文<b>标题</b>里出现品牌名或型号——这类论文大概率就是在研究它。'
            '与下面「正文提及」的数字不可相加，两者口径不同。</p>'
            '<table><thead><tr><th>年份</th><th>编号</th><th>标题</th></tr></thead>'
            f'<tbody>{direct_cells}</tbody></table></div>')

    if papers and getattr(papers, "papers", 0):
        # Round 687. **「设备名匹配」 reads as 「we matched this device」, and it is a substring hit in full text.**
        #
        # Measured 2026-12-10 on `/device?query=K111958` (TETRIC EVOCERAM BULK FILL, a resin composite): the card
        # said 「1 篇 · 设备名匹配」 and the paper was *Linear and Angular Deviations of Complete-Arch Digital
        # Implant Impressions* — a dental impression study that happens to mention the brand name in its body.
        # Nothing about it studies this product. The sentence above the table already said 「提到名称不等于研究
        # 这台设备」, but the **number and its label** are what a reader scans, and 「设备名匹配」 implies a match
        # to the device rather than to a string.
        #
        # The title-level lane (`papers.direct`) is the one that means 「studies it」; it is rendered separately
        # above and says so. This lane is full-text mention, which is C-grade evidence at best — so it is labelled
        # by what it is.
        level = ("正文提到品牌名（不是标题级）"
                 if getattr(papers, "level", "") == "device"
                 else "公司级匹配（不等于这台设备）")
        rows = "".join(
            f'<tr><td>{esc((item.get("year") or "—")[:10])}</td>'
            # Round 211: `_degraded_source_url` already knew how to turn a PMC id or a DOI into a
        # resolvable URL; this table just never asked. Papers are cited as evidence, so an
        # identifier a reader cannot open is the one thing this column must not be.
        f'<td>{_paper_link(item.get("paper_id") or "")}</td>'
            f'<td>{esc((item.get("title") or "")[:90])}</td></tr>'
            for item in (papers.recent or [])[:8])
        terms = "、".join(esc(t) for t in (papers.terms or [])[:5])
        paper_html = (f'<div class="card"><h4>{n(papers.papers)} 篇 · {esc(level)}</h4>'
                      f'<p class="muted small">命中词：{terms}</p>'
                      '<table><thead><tr><th>年份</th><th>编号</th><th>标题</th></tr></thead>'
                      f'<tbody>{rows}</tbody></table></div>')
    else:
        paper_html = gap_note(getattr(papers, "gap", "") or "no_paper_mentions_this_device",
                              where=str(getattr(refs[0], "brand_name", "") or "") if refs else "")

    # How big is the same-product-code shelf? DZE holds 321 devices in the cleared-device census, which
    # is the context a reader wants before treating one registration as the category.
    shelf = ""
    try:
        from .code_census import product_code_census

        # The codes come off the matched device reference and the census off the store the route
        # already holds; the timeline carries neither, so both are passed in rather than guessed at.
        codes = [str(c) for c in (getattr(refs[0], "product_codes", None) or [])][:3]
        census = product_code_census(store) if (codes and store is not None) else {}
        rows = "".join(
            f'<span class="chip">{esc(code)}<span class="muted small"> '
            f'{n(census.get(code) or 0)} 台</span></span>'
            for code in codes if census.get(code))
        if rows:
            # Round 675. **「同类规模 1 台」 was the count of clearance-linked devices, and the reader had no way
            # to reach the other 186.**
            #
            # Measured 2026-12-10 on `/device?query=K263827` (product code DRA): this line said 「DRA 1 台」, while
            # `/code?code=DRA` — built from `code_stats` over the whole register — says 187 devices, 13 companies,
            # and lists the ten brands that share the code (`AuST Steerable Sheath 103`, `Livewire™ 39`,
            # `Magellan™ 12`, `FlexCath Advance™ 6`, …). Those are the competitor set the reader is looking for.
            #
            # The two numbers answer different questions and both are honest: this one counts only devices with a
            # clearance link (0.33 % of the register), `/code` counts every registered device. Printing one without
            # a way to the other leaves the reader believing the category has one device in it.
            _first_code = next((c for c in codes if census.get(c)), "")
            _link = (f' <a href="/code?code={esc(_first_code)}">{esc(_first_code)} 这个码下的完整名单</a>'
                     if _first_code else "")
            shelf = (
                '<p class="small muted" style="margin-top:8px">同类规模：这些产品码下已关联 510(k) 批文的'
                f'设备台数 —— {rows}。'
                '<b>只统计带批文的设备</b>（全库 0.33%），不等于整个注册表的全部同类产品；'
                f'整个码下的注册台数、公司与品牌名单在{_link}。</p>')
    except Exception as error:  # noqa: BLE001 - a census that fails is a line fewer, not a broken page
        quiet.note("device_dossier@795", error)
        shelf = ""

    # The substitution is printed, not hidden: a reader who typed 美敦力 must see that the page is about
    # Medtronic, and that the Chinese name is a convenience, not register content.
    substitution_note = (
        f'<p class="small muted">「{esc(query)}」按英文法定名称「{esc(substituted_from)}」查询'
        '<span class="muted">（中文名对照只是方便输入，不是注册表内容）</span></p>'
        if substituted_from else "")

    gaps = "".join(gap_note(code) for code in dict.fromkeys(timeline.gaps or []))

    # Round 685. The 17-question ledger, built from the objects this page already holds. It opens no query
    # of its own; `questions.py` only counts what the sections produced.
    # Round 721b. The ledger's lineage row must use the same three states the card does, or the page
    # contradicts itself: measured 2026-12-10, `K263827`'s card said 「这张表还没读到这一份」 while this
    # table still said 「这份批文没有声称前代」.
    _lineage_state, _lineage_note = _ledger_lineage_state(
        (next(iter(timeline.clearances), "") or ""))
    _successors_html = _successors_block((next(iter(timeline.clearances), "") or ""))
    _generation_diff_html = _generation_diff_block(
        (next(iter(timeline.clearances), "") or ""),
        next(iter(timeline.clearances.values()), None))
    _question_ledger = ledger_html(question_rows(
        timeline, failures, trials, patents, papers,
        lineage_state=_lineage_state, lineage_note=_lineage_note,
        decision_page=_decision_page_record((next(iter(timeline.clearances), "") or ""))))
    if _flagship_summary:
        zero_notes_html = ""
        _question_ledger = ""
    _legacy_scope_note = ('<p class="small muted">注：以下旧 510(k)/UDI 索引段落未包含上方旗舰档案；旧索引计数仅代表旧登记链。</p>'
                          if _flagship_summary else "")
    body = f"""
{_device_crumbs(head)}
<h1>{esc(subject_name)}</h1>
{subject_note}
{substitution_note}
<p class="lede"><a href="/company?q={esc(quote(head.company_name or ''))}">{esc(head.company_name or "厂商未知")}</a>
{('· 型号 ' + esc(head.version_or_model)) if head.version_or_model else ''}</p>
<div class="chips">{_identifier_chips(head)}</div>
{_device_one_liner(head, timeline, failures=failures, trials=trials, papers=papers, patents=patents,
                   spec_count=spec_count)}
{_flagship_html}
{_company_alternatives_line(query, company_alternatives)}
{_area_line(timeline)}
<!-- The device's own record first. Before this, 批文/规格/失效 sat at line 20 of the rendered text, below the
     field's word-frequency chips and a competitor leaderboard - a reader arriving with a K number had to scroll
     past two sections about other things to learn whether this device is cleared. -->
{_device_verdict(head, failures, store)}
{_question_ledger}
{zero_notes_html}
{shelf}

{_device_evidence_timeline(timeline, store)}
{_official_and_direct_html(timeline)}
<h2 id="s1">1 · 批文与规格</h2>
{_legacy_scope_note}
<p class="small muted">导出：<a href="/download?kind=device&format=md&q={esc(quote(str(query)))}">Markdown</a>
 · <a href="/download?kind=device&format=csv&q={esc(quote(str(query)))}">CSV</a>
 · <a href="/download?kind=device&format=json&q={esc(quote(str(query)))}">JSON</a>
 —— 每个空缺都带原因码，可直接发给同事核对。</p>
<p class="muted small">来源：FDA 510(k) 数据库与已归档的摘要正文。<b>规格是厂家在文件里自己写的</b>，
不是第三方测得，引用前请对照原件——每张批文卡片上的<b>原件 PDF</b> 直接打开 FDA 的公开文件。</p>
<p class="muted small">链接按 K 号推导（<code>cdrh_docs/pdf&lt;两位年&gt;/K&lt;编号&gt;.pdf</code>，年前缀<b>不补零</b>），
并且<b>逐个问过 FDA 那台主机</b>：能打开就标「已核」，打不开就写「不在公开目录」而不给链接。
按年代分层实测（每层随机 12 个）：<b>2002 年及以后 100% 可打开</b>，<b>1990 年代 0%</b>——
不是链接规则错了，是那一代文件 FDA 从未上网。摘要正文按<b>字符区间</b>标注，我们<b>不存页码</b>，所以不写页码。</p>
{clearance_html}
{_generation_diff_html}
{_successors_html}

<h2 id="s2">2 · 现场失效</h2>
<p class="muted small">来源：MAUDE 失效记录。匹配强度决定这条数字有多可信。</p>
{_maude_coverage_line(store)}
{failure_html}

<h2 id="s3">3 · 在研试验</h2>
<p class="muted small">来源：ClinicalTrials.gov。这是"正在做什么"，不是"做成了什么"。</p>
{trial_split_note}
{trial_cap_note}
{trial_html}

<h2 id="s4">4 · 专利</h2>
<p class="muted small">{_patent_tier_line()}</p>
<p class="muted small">{_patent_source_line(patents)}</p>
{patent_html}
<p class="muted small"><b>这些专利与这台器械的关系，只有公司级。</b>
按受让人匹配说明的是「这家公司在某个技术方向持有专利」，
<b>不是</b>「这些专利用在了这台器械上」。后者属于内部设计信息，
公开资料里没有，我们不会从公司、产品类别或附图去推。</p>

<h2 id="s5">5 · 相关论文</h2>
<p class="muted small">来源：已归档全文。提到名称不等于研究这台设备。</p>
{direct_rows}
{paper_html}

{_unknown_summary_block(clearances=timeline.clearances, failures=failures,
                        trials=trials, patents=patents, papers=papers)}
{gaps}

<!-- Round 6 (programme): these two blocks are about the field and the code, not about this device, and they used to sit above the
     device's own record - measured on /device?query=K213506, the field word-cloud started at character 409 and 「1 · 批文与规格」 at 1008, so a
     reader holding a K number read about somebody else's literature before learning what approved this device. -->
<h2>背景：这个领域和这个产品码</h2>
<p class="muted small">这一节是<b>背景</b>，不是这台器械的证据。两块内容：
<b>这个领域的文献在谈什么</b>（论文里出现的词，不是技术判断），
与<b>同一产品码下还有谁</b>（注册设备最多的公司）。判断这台器械请看上面五节。</p>
{_field_topics_line(timeline, store)}
{_code_peers_block(code_peers or {}, head, code_peers_gap)}



{others}
"""
    if alias_from:
        # Round 192: the search box translated a Chinese name; the destination says so at the top, where it cannot be missed.
        body = _alias_note(alias_from, str(query or "")) + body
    # 2026-12-14 — **the research records were unreachable from here.** `/research` holds 402 records; a reader on a
    # device page had no idea any existed (measured: 「研究记录」 四个字在这页根本不出现). One link, with the count
    # that is actually true for this device — a bare link would promise records we may not have.
    try:
        from . import research_pages as _rp

        _ledger = os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar"
        _ledger = os.path.join(str(_ledger), "radar.db")
        _hits = 0
        # 2026-12-14 第 52 轮：K 号批文页的 refs 是 UDI 器械，device_key 里没有这个 K 号 ——
        # /device?q=K263333 页面的「研究记录」只出现在导航里，而 /research?q=K263333 有 1 份。
        # 所以把读者输入的 query 也当一次 needle，按 report_id 去重计数。
        _q = str(query or "").strip()
        _hits = _research_hits_for_device(_ledger, _q, refs)
        if _hits:
            body += ('<p class="small">这台设备有 <b>' + n(_hits) + '</b> 份公开研究记录——'
                     '每条由一条发现的监管事件触发，九节各自标明有没有证据。'
                     '<a href="/research?q=' + esc(quote(_q or str(getattr(head, "device_key", "") or "").split(":")[-1]))
                     + '">看这台设备的研究记录</a></p>')
    except Exception:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        pass
    return layout(title=f"{subject_name} · MedRadar", body=body, active="device")


#: Which nightly step produces which source, so the coverage page can show what each lane last delivered instead of only
#: describing it. Names are the ledger's step names.
#: How many consecutive identical runs count as a stall. Stated on the page, because a threshold nobody can see is a rumour.
STALL_NIGHTS = 3

SOURCE_STEPS = {
    "preprints": "预印本正文抓取",
    "papers:index": "论文索引",
    "map": "科技地图",
    "counts": "全库计数",
    "failure sweep": "失效记录扫描",
}


def _source_output_block(night: Mapping[str, Any]) -> str:
    """The last thing each data lane actually produced, and whether it moved.

    Round 47. The coverage page described every source and said nothing about whether any of them was still delivering.
    The nightly ledger knows - it now records counts per step - so the answer belongs here, next to the description.
    """
    rows = night.get("deltas") or []
    if not rows:
        return ""
    keys = {key: label for key, label in SOURCE_STEPS.items()}
    html_rows = []
    for row in rows:
        step = str(row.get("step") or "")
        label = keys.get(step)
        if step.startswith("papers:") and not label:
            label = f"论文抓取（{step.split(':', 1)[1]}）"
        elif step.startswith("patents:"):
            label = "专利抓取"
        if not label:
            continue
        # A stall is a claim with a rule, not a hunch: the last N runs carried identical counts for this step.
        streak = int(row.get("streak") or 0)
        stall = (f'<br><span class="small" style="color:#b45309">连续 {streak} 晚无新增'
                 f'（判据：最近 {streak} 次运行这一步的计数完全相同）</span>' if streak >= STALL_NIGHTS else "")
        html_rows.append(f'<tr><td>{esc(label)}</td><td class="small">{_delta_cells(row)}{stall}</td></tr>')
    if not html_rows:
        return ""
    return ('<h2>每条数据源最近一次的产出</h2>'
            '<table><thead><tr><th>数据源</th><th>最近一次运行</th></tr></thead>'
            f'<tbody>{"".join(html_rows)}</tbody></table>'
            '<p class="small muted">数字来自夜间账本，对比的是再上一次运行。'
            '「持平」说明这一趟跑了但没有新增——可能是源没有新内容，也可能是源不再产出，这一页区分不了。'
            '没有出现在这张表里的源，说明它今晚没有记下计数（而不是它没有运行）。</p>')


def _bodyless_totals(data: Any, abstracts: Mapping[str, Any], *, rows: Sequence[Mapping[str, Any]] | None = None) -> dict[str, int]:
    """total / downgraded / absent / notices - computed once, used by both the summary block and the clause panel."""
    from .paper_abstract import lookup as _lookup, notice_kind

    items = rows
    if items is None:
        items = list((data or {}).get("rows") or [])
    total = len(items)
    downgraded = absent = notices = excerpts = 0
    for item in items:
        entry = _lookup(abstracts, identifier=str(item.get("identifier") or ""), doi=str(item.get("doi") or ""))
        if entry and str(entry.get("abstract") or "").strip():
            downgraded += 1
            # Round 159: an excerpt from open full text is a real downgrade and a different one - it answers "what is this paper
            # about" without pretending to be the authors' abstract.
            if entry.get("excerpt"):
                # Round 159: an excerpt is body text, and body text mentions retractions ("this trial was withdrawn…") without being
                # one. Scanning it pushed the notice count 9 → 18 on the live corpus - nine false positives in one run.
                excerpts += 1
            elif notice_kind(entry.get("abstract")):
                notices += 1
            continue
        from .paper_abstract import lookup_absent

        if lookup_absent(abstracts, identifier=str(item.get("identifier") or ""),
                         doi=str(item.get("doi") or "")):
            absent += 1
    return {"total": total, "downgraded": downgraded, "absent": absent,
            "notices": notices, "excerpts": excerpts,
            "unseen": max(0, total - downgraded - absent)}




def _bodyless_summary_counts() -> dict[str, Any]:
    """The counts the clause panel needs, from the same loader the summary block uses."""
    try:
        from .paper_abstract import default_radar_dir, load as abstract_load
        from .preprint_meta import payload as bodyless_payload

        data = bodyless_payload()
        abstracts = abstract_load(default_radar_dir())
        return _bodyless_totals(data, abstracts)
    except Exception:  # noqa: BLE001 - the panel renders without the papers cell
        return {}


def _health_summary_block(nights: Sequence[Mapping[str, Any]] | None = None,
                          weeks: Mapping[str, Any] | None = None) -> str:
    """Seven numbers from the last seven rounds, each with what it means and where it comes from.

    Round 153. Rounds 146-152 each added a measurement: lifetime distribution, first-available wait, the wait as a share of the lifetime,
    the rotation banner, the weekly table, plan-versus-actual, and the real yield. They live in different sections; nobody reads seven
    sections to find out whether the system is healthy. Every row names its source, so a disagreement can be traced instead of argued.
    """
    rows: list[tuple[str, str, str, str]] = []   # (what, number, meaning, source)

    age = _relay_age(_tunnel_rows())
    if age.get("available"):
        rows.append(("地址存活（中位）", f'{float(age.get("median_minutes") or 0):.0f} 分钟',
                     "二十来分钟就换一次，所以最新地址要先去 /ops 拿", "public_url_history.tsv"))

    stats = _first_ok_stats()
    if stats.get("median"):
        rows.append(("地址首次可用（中位）", f'{float(stats["median"]):.0f} 秒',
                     "换过之后要等这么久才通，期间不是故障", "entry_first_ok.jsonl"))

    if stats.get("median") and age.get("available") and float(age.get("median_minutes") or 0) > 0:
        share = float(stats["median"]) / 60.0 * 100 / float(age["median_minutes"])
        rows.append(("等待占寿命", f'{int(round(share))}%',
                     "这个比例越高，链接的可用时间越短", "同上两份文件"))

    ledger = list(nights or [])
    streak, since = _zero_streak(ledger)
    if streak:
        rows.append(("连续零净增", f"{n(streak)} 夜",
                     f"自 {since} 起没有带回新的申请人记录", "nightly.jsonl"))

    recorded = [night for night in ledger if night.get("has_budget")]
    if recorded:
        last = recorded[-1]
        rows.append(("最近一夜请求 / 上限", f'{n(int(last.get("requests") or 0))} 次',
                     f'上限 {n(NIGHTLY_MAX_REQUESTS)} 次；被挡 {n(int(last.get("blocked") or 0))} 次',
                     "nightly.jsonl（patents_budget 行）"))
    else:
        rows.append(("最近一夜请求 / 上限", "—",
                     f"还没有一夜记下请求数（上限 {n(NIGHTLY_MAX_REQUESTS)} 次）",
                     "nightly.jsonl"))

    week_rows = list((weeks or {}).get("weeks") or [])
    if week_rows:
        latest = week_rows[-1]
        rows.append((f'{latest.get("week")} 有净增的夜', f'{n(int(latest.get("gaining") or 0))} / '
                                                       f'{n(int(latest.get("real") or 0))}',
                     "分母是有记录的真实夜，演练不算", "nightly.jsonl（按 ISO 周分组）"))

    counts = _bodyless_summary_counts()
    if counts.get("total"):
        share = int(round(int(counts["downgraded"]) * 100 / int(counts["total"])))
        rows.append(("论文降级率", f"{share}%",
                     f'其中 {n(int(counts.get("notices") or 0))} 条其实是撤稿/撤版声明',
                     "bodyless.json + paper_abstracts.json"))

    if not rows:
        return ""
    body = "".join(f'<tr><td>{esc(what)}</td><td class="num">{num}</td>'
                   f'<td class="small">{esc(meaning)}</td>'
                   f'<td class="small muted">{esc(source)}</td></tr>'
                   for what, num, meaning, source in rows)
    return ('<h2 id="health">七个结论，各一个数，各一个来源</h2>'
            '<p class="muted small">每一行都能追到文件。若这里的说法与下面的明细不一致，以下面的明细为准——'
            '两边读的是同一批文件，不一致本身就是缺陷。</p>'
            '<div class="card"><table><thead><tr><th>看什么</th><th>数</th><th>这意味着什么</th>'
            f'<th>来源</th></tr></thead><tbody>{body}</tbody></table></div>')


def _patent_weeks_block(weeks: Mapping[str, Any] | None = None) -> str:
    """The patent lane by week: how many nights ran, how many gained, what was spent.

    Round 148. Nine nightly rows answer 「what happened that night」 and nobody can be read together to answer 「is this route working this
    week」. One row per ISO week makes the comparison possible - including the weeks where nothing gained, which is the point.
    """
    data = dict(weeks or {})
    if not data.get("available"):
        return ""
    cells = ""
    for row in data.get("weeks") or []:
        gained = int(row.get("gaining") or 0)
        mark = f'<b>{n(gained)}</b>' if gained else ("0" if int(row.get("real") or 0) else "—")
        avg = row.get("avg_requests")
        avg_text = "—" if avg is None else f'{avg:g}'
        share = row.get("blocked_share")
        share_text = "—" if share is None else f'{n(int(share))}%'
        cells += (f'<tr><td class="small">{esc(str(row.get("week") or ""))}</td>'
                  f'<td class="num">{n(int(row.get("nights") or 0))}</td>'
                  f'<td class="num">{mark}</td>'
                  f'<td class="num">{avg_text}</td>'
                  f'<td class="num">{share_text}</td></tr>')
    rows = data.get("weeks") or []
    observed = [row for row in rows if int(row.get("real") or 0)]
    tail = ""
    if observed and not any(int(row.get("gaining") or 0) for row in observed):
        tail = ('<p class="small">这几周没有任何一夜有净增——不是某一夜运气不好，'
                '是这条按公司名抓取的路径在这些周里一直没带回新的申请人记录。</p>')
    elif observed:
        best = max(observed, key=lambda row: int(row.get("gaining") or 0))
        tail = f'<p class="small">有净增的周里，{esc(str(best.get("week") or ""))} 最好（{n(int(best.get("gaining") or 0))} 夜）。</p>'
    return ('<h2 id="patent-weeks">按周看：这条路还在工作吗</h2>'
            '<p class="muted small">「平均请求」与「被挡比例」只统计<b>记了预算</b>的夜晚——'
            '没有记的时代显示 —，不是 0。</p>'
            '<div class="card"><table><thead><tr><th>周</th><th>专利夜</th><th>有净增</th>'
            '<th>平均请求</th><th>被挡比例</th></tr></thead>'
            f'<tbody>{cells}</tbody></table></div>' + tail)


def _zero_streak(nights: Sequence[Mapping[str, Any]]) -> tuple[int, str]:
    """How many real nights in a row gained nothing, and when the run of them started.

    Round 147. 「9 夜运行，0 夜有净增」 says nothing about *when* - a lane that gained five nights ago and nothing since is in a
    different state from one that has never gained. Counted backwards from the newest night, skipping rehearsals, and stopping at the
    first night that gained.
    """
    streak = 0
    since = ""
    for night in reversed(list(nights or [])):
        if night.get("dry"):
            continue
        if int(night.get("net") or 0) > 0:
            break
        streak += 1
        since = str(night.get("run") or "")[:10]
    return streak, since


def _clause_progress(lane: Mapping[str, Any], bodyless: Mapping[str, Any]) -> str:
    """The three clauses of the brief as one panel: where each stands, and what would close it.

    Round 145. Each clause has its own section, and reading all three meant scrolling and doing arithmetic. Same numbers, one row, every
    cell linking to the section that supports it - and the last column names the specific missing thing rather than a percentage.
    """
    gap = dict(lane.get("gap") or {})
    have_records = int(lane.get("applicant_rows") or gap.get("have_records") or 0)
    # The lane's key is `patent_assignees` (coverage.py), and the attributed count is what the gap is measured against. Reading
    # "assignees" yielded 0 and the panel printed 「0 / 321 家」 on the live page - the anchor was right, the key was guessed.
    have_orgs = int(lane.get("patent_assignees") or lane.get("assignees") or 0)
    need_records = int(gap.get("need_records") or 0)
    need_orgs = int(gap.get("need_orgs") or 0)

    def share(have: int, target: int) -> str:
        return f'（{int(round(have * 100 / target))}%）' if target > 0 else ""

    rows: list[str] = []
    if have_records or need_records:
        rows.append(
            f'<tr><td>条款 1 · 专利覆盖</td>'
            f'<td class="num">{n(have_records)} / {n(have_records + need_records)} 条'
            f'{share(have_records, have_records + need_records)}</td>'
            f'<td class="num">{n(have_orgs)} / {n(have_orgs + need_orgs)} 家'
            f'{share(have_orgs, have_orgs + need_orgs)}</td>'
            f'<td class="small">还差 {n(need_records)} 条申请人记录、{n(need_orgs)} 个受让人；'
            # Round 158: the per-night table is rendered on /ops, not here, so a bare `#patent-nights` was a link to nowhere - the
            # second dead anchor found in this panel (the first was `#bodyless`, which no page had at all).
            f'<a href="/ops#patent-nights">按晚记录</a> · <a href="#patent-queue">排队</a></td></tr>')
    total = int(bodyless.get("total") or 0)
    downgraded = int(bodyless.get("downgraded") or 0)
    if total:
        rows.append(
            f'<tr><td>条款 2 · 论文降级</td>'
            f'<td class="num">{n(downgraded)} / {n(total)} 条{share(downgraded, total)}</td>'
            f'<td class="num">{n(int(bodyless.get("notices") or 0))} 条声明'
            + (f' · {n(int(bodyless["excerpts"]))} 条节选' if bodyless.get("excerpts") else "") + '</td>'
            + (f'<td class="small">其余 {n(int(bodyless.get("absent") or 0))} 条源方本来没有摘要；'
               f'<a href="#bodyless">清单与抽检</a></td></tr>'
               if int(bodyless.get("absent") or 0) else
               f'<td class="small">没有一条停在「什么都没有」；'
               f'<a href="#bodyless">清单与抽检</a></td></tr>'))
    # Round 188: this row was hardcoded to 「中继 / 未达成」 and kept saying it for twenty-two rounds after medradar.icu went live with a
    # Let's Encrypt certificate. A page that reports a finished clause as unfinished is not being cautious, it is being wrong about the one
    # thing a reader can check in five seconds. The row now reads the measured state that `tools/domain_preflight.py` writes.
    try:
        from .paper_abstract import default_radar_dir as _radar_dir

        _state = json.loads((Path(str(_radar_dir())) / "domain_state.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - no measurement, say so rather than guess
        _state = {}
    if _state.get("ready"):
        # Round 544. **A claim with no one keeping it true.**
        #
        # Measured 2026-12-09: `domain_state.json` was last written **2026-12-01T22:34:30Z**, eight days earlier, and
        # nothing refreshes it. The two-minute `medradar-entry-probe.timer` runs `entry_first_ok.py`, which records when
        # a relay URL first answers — a different file and a different question. Only a manual `domain_preflight.py`
        # writes this one.
        #
        # So 「已达成」 rested on a measurement that would keep saying yes after the entry went down. The certificate
        # runs to 2027-03-01 and Caddy renews it, so the claim was true when checked — the defect is that the page could
        # not tell a fresh measurement from a week-old one. The stamp is printed either way; what was missing is the
        # reader being told when it has stopped being maintained.
        _checked = str(_state.get("checked_at") or "")
        _age_days: int | None = None
        try:
            from datetime import datetime as _dt, timezone as _tz

            _when = _dt.fromisoformat(_checked.replace("Z", "+00:00"))
            _age_days = (_dt.now(_tz.utc) - _when).days
        except Exception:  # noqa: BLE001 - an unparseable stamp is reported as such
            _age_days = None
        if _age_days is None:
            _fresh = '这条测量的时间读不出来，所以它现在是否仍成立，我们不知道。'
        elif _age_days >= 3:
            _fresh = (f'⚠ 这是 <b>{_age_days} 天前</b>的测量，没有定时任务在刷新它——'
                      '入口今天是否仍是这样，本站没有实测。')
        else:
            _fresh = ''
        rows.append(
            '<tr><td>条款 3 · 公网入口</td>'
            f'<td class="num">{esc(str(_state.get("domain") or "medradar.icu"))}</td>'
            '<td class="num">已达成</td>'
            f'<td class="small">HTTPS 实测 443 通、匿名 401 转公开只读；测量于 '
            f'{esc(_checked[:16].replace("T", " "))}，'
            f'<a href="/ops">逐条实测</a>{("<br>" + _fresh) if _fresh else ""}</td></tr>')
    else:
        rows.append(
            '<tr><td>条款 3 · 公网入口</td>'
            '<td class="num">中继</td><td class="num">未达成</td>'
            f'<td class="small">域名测量未通过：{esc(str(_state.get("verdict") or "还没有测过"))}；'
            '逐条实测与命令在 <a href="/ops">运维状态</a></td></tr>')
    # Round 146: what the measured rate says about the first clause. A percentage on its own invites "and how long is that?" - the
    # honest answer is a per-night figure from the ledger, and when every recorded night gained nothing the honest answer is that no
    # estimate exists yet, not an optimistic extrapolation from a rate that has never been observed.
    pace = ""
    try:
        from .nightly import patent_nights as _nights

        ledger = _nights(None)
        real = int(ledger.get("real_nights") or 0)
        gaining = int(ledger.get("with_gain") or 0)
        per_night = ledger.get("average_of_gaining")
        step = max(1, int(round((have_records + need_records) * 0.01)))   # records per percentage point
        if not real:
            pace = '实测速率：还没有带预算的夜晚，给不出「涨一个百分点要多久」。'
        elif not gaining or not per_night:
            streak, since = _zero_streak(ledger.get("nights") or [])
            tail = (f'<b>连续 {n(streak)} 夜净增为 0</b>（自 {esc(since)} 起）' if streak >= 2
                    else f'{n(real)} 夜运行、<b>0 夜有净增</b>')
            pace = (f'实测速率：{tail}——当前速率是 0，'
                    f'涨 1 个百分点（约 {n(step)} 条）没有可用的时间估计；'
                    '要先让源把窗口打开，再谈速率。'
                    f'按已有记录，这条按公司名抓取的路径本周<b>没有带回新的申请人记录</b>。')
        else:
            nights = int(round(step / float(per_night))) + 1
            pace = (f'实测速率：{n(gaining)} 夜有净增，平均每夜 {per_night:.1f} 条——'
                    f'按这个速率涨 1 个百分点（约 {n(step)} 条）要 {n(nights)} 夜。')
    except Exception:  # noqa: BLE001 - the panel renders without the ledger
        pace = ""
    payload = f'<p class="small">{pace}</p>' if pace else ""
    return ('<h2 id="clauses">三条条款，现在到哪了</h2>'
            + payload
            + '<p class="muted small">这个项目承诺补齐三个短板。一行一条，'
            '最右一列「还差什么」——不是百分比，是具体缺的那件事。'
            '<span class="muted">（窄屏上表格会堆叠，那一列会移到每条下面，标签不变。）</span></p>'
            '<div class="card"><table><thead>'
            '<tr><th>条款</th><th>主指标</th><th>次指标</th><th>还差什么</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


TRIAL_STATUS_ZH = {
    "RECRUITING": "招募中",
    "ACTIVE_NOT_RECRUITING": "进行中（不再招募）",
    "NOT_YET_RECRUITING": "尚未招募",
    "ENROLLING_BY_INVITATION": "邀请制招募",
    "COMPLETED": "已完成",
    "TERMINATED": "已终止",
    "WITHDRAWN": "已撤回",
    "SUSPENDED": "已暂停",
    "UNKNOWN": "状态未知",
}

BODYLESS_STATUS_ZH = {
    "rate_limited_block": "被限流",
    "failed": "抓取失败",
    "empty_record": "空记录",
    "access_restricted": "访问受限",
    "no_fulltext": "无全文",
    "no_abstract_at_source": "源方无摘要",
}


def _bodyless_summary_block() -> str:
    """The papers we know about and cannot read, with the downgrade counted - and a link to the list itself.

    Round 78, clause (2). The list page already states each record's reason and labels an abstract as 「摘要级（非全文）」,
    but /sources - the page whose job is to say what this deployment holds - showed only the cache file's size. A reader
    could not learn that 291 records exist or that 24 of them have been degraded to something usable.
    """
    try:
        from .paper_abstract import default_radar_dir, load as abstract_load
        from .preprint_meta import payload as bodyless_payload

        data = bodyless_payload()
        abstracts = abstract_load(default_radar_dir())
        # Exposed for the round-145 clause panel: it needs the same counts, and a second parser for them would be the round-144
        # mistake again.
        totals = _bodyless_totals(data, abstracts)
        globals()["_LAST_BODYLESS"] = totals
    except Exception as error:  # noqa: BLE001 - the page renders without this block
        return f'<p class="small muted">无正文记录清单读不出来（{type(error).__name__}）。</p>'
    total = int(data.get("total") or 0)
    if not total:
        # No cache on this deployment is a fact to state, not a paragraph to delete: the list page still exists and a
        # reader who has heard about it should be able to reach it. (Measured on a workstation: empty here, 291 on the box.)
        return ('<p class="small muted">这台部署还没有「知道存在、但拿不到正文」的清单'
                '（夜间任务会扫一次）。<a href="/preprints">清单页</a></p>')
    by_status = dict(data.get("by_status") or {})
    # Round 78: the first version counted `len(abstracts)`, i.e. every cached entry, and printed 「291 条已经降级为摘要」
    # next to 「0 条源方本来就没有摘要」 - while the list page said 24 and 26. The cache holds **both** positive abstracts
    # and negative "the source has none" markers, so the two counts must be asked for separately, per row.
    from .paper_abstract import lookup as abstract_lookup
    from .paper_abstract import lookup_absent as absent_lookup

    degraded = 0
    absent = 0
    rechecked = 0
    rechecked_at = ""
    for row in (data.get("rows") or []):
        ident = str(row.get("identifier") or "")
        doi = str(row.get("doi") or "")
        if abstract_lookup(abstracts, identifier=ident, doi=doi):
            degraded += 1
        elif absent_lookup(abstracts, identifier=ident, doi=doi):
            absent += 1
            # Round 79: an absence is a dated claim. The tool re-asks on a schedule; this counts how many statements on
            # this page have actually been re-examined, so "源方没有" is not an eternal assertion.
            marker = absent_lookup(abstracts, identifier=ident, doi=doi) or {}
            if marker.get("rechecked_at"):
                rechecked += 1
                rechecked_at = max(rechecked_at, str(marker.get("rechecked_at"))[:10])
    # 2026-12-14：生产 bodyless.json 的 by_status 是 {'failed': 86, 'empty_record': 65,
    # 'rate_limited_block': 317} —— 之前直接印裸代码（「rate_limited_block 317 · failed 86」）。
    # 中文标签在前、英文原代码保留（/preprints 与导出的 CSV 用同一个代码，读者要能对上）。
    parts = " · ".join(
        (f"{BODYLESS_STATUS_ZH.get(str(k), str(k))}（{esc(str(k))}） {n(int(v))}"
         if str(k) in BODYLESS_STATUS_ZH else f"{esc(str(k))} {n(int(v))}")
        for k, v in sorted(by_status.items(), key=lambda kv: -int(kv[1] or 0)))
    # Round 158: this block is what `#bodyless` points at, and until now no page carried that id - the clause panel linked to nothing.
    note_excerpt = ""
    if (totals or {}).get("excerpts"):
        note_excerpt = (f'其中 {n(int(totals["excerpts"]))} 条是<b>开放全文节选</b>（不是作者摘要）——'
                        '那些记录在任何索引里都没有摘要，但 PMC 有开放全文，取开头几段比什么都不给有用。')
    # Round 159: the absence count reached zero after the Crossref/PMC backfill, so the heading had to stop saying 「拿不到正文」 -
    # a title that outlives its own fact is the same mistake as a number without a source, one level up.
    if absent:
        heading = f'知道存在、但拿不到正文：{n(total)} 条'
        lead = (f'其中 <b>{n(degraded)} 条已经降级为摘要</b>（作者摘要，页面标为「摘要级」，不是全文）；'
                f'{n(absent)} 条源方本来就没有摘要——查过，不是我们没取到。')
    else:
        heading = f'有记录、已给出可读内容：{n(total)} 条'
        abstracts_only = max(0, degraded - int(totals.get("excerpts") or 0))
        lead = (f'<b>全部 {n(total)} 条都有可读内容</b>：其中 {n(abstracts_only)} 条是作者摘要'
                f'（标为「摘要级」，不是全文），{n(int(totals.get("excerpts") or 0))} 条是开放全文节选。'
                '没有一条停在「什么都没有」。')
    return (f'<div class="card" id="bodyless"><h4>{heading}</h4>'
            f'<p class="small">{lead}'
            f'其余保持原状态：{parts or "（没有分类）"}。</p>'
            + (f'<p class="small">{note_excerpt}</p>' if note_excerpt else "") +
            '<p class="small muted">每一条都能追到出处，这不是失败清单，是「知道它存在、但读不到的清单」。'
            '<a href="/preprints">看清单（逐条带状态与降级层级）→</a></p></div>')


def _domain_block(radar_dir: Any = None) -> str:
    """medradar.icu: what is done, and the two console actions that are not.

    Round 166. The domain is registered and its nameservers are set, which is the part that costs money; the part that makes it reachable
    is two console clicks nobody can do from here. Stating that as state - rather than "we now have a domain" - is the difference between
    progress and a claim.
    """
    import json as _json
    from pathlib import Path as _P

    try:
        from .paper_abstract import default_radar_dir

        base = Path(str(radar_dir)) if radar_dir not in (None, "", ".") else default_radar_dir()
        state = _json.loads((_P(base) / "domain_state.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - the block renders without it
        return ""
    if not isinstance(state, dict):
        return ""
    domain = str(state.get("domain") or "medradar.icu")
    ready = bool(state.get("ready"))
    dns_ok = bool(state.get("dns_points_here"))
    steps = "".join(f'<li>{esc(str(item.get("where")))}：{esc(str(item.get("what")))}</li>'
                    for item in state.get("steps") or [])
    # Round 589b. **One sentence served both states, so it contradicted whichever one it was in.**
    #
    # Measured 2026-12-09 with `ready: true` in `domain_state.json`:
    #
    #     稳定地址：medradar.icu 已就绪 ——域名指向本机，443 在监听。
    #     中继仍然可用，但它每二十分钟换一次地址——域名上线后这一条才算补上。
    #
    # 「已就绪」 and 「域名上线后这一条才算补上」 in the same paragraph. The clause was written when
    # `ready` was always false, and it stayed after the flag started being true.
    tail = ("中继仍然可用，但每二十分钟换一次地址——它现在是备用入口，不是入口。"
            if ready else
            "中继仍然可用，但它每二十分钟换一次地址——域名上线后这一条才算补上。")
    return ('<h3 id="domain">稳定地址：' + esc(domain) + '</h3>'
            f'<p class="small">'
            f'{"<b>已就绪</b>——域名指向本机，443 在监听。" if ready else ""}'
            f'{"<b>" + esc(domain) + " 还没有指向本机</b>（当前解析：" + esc("、".join(state.get("addresses") or []) or "无 A 记录") + "）；" if not dns_ok else ""}'
            f'{"443 未监听。" if not state.get("listening_443") else ""}'
            f'{tail}</p>'
            + (f'<p class="small muted">还差两步，都在控制台里：</p><ol class="small muted">{steps}</ol>' if not ready else "")
            + f'<p class="muted small">检查时间 {esc(str(state.get("checked_at") or "")[:16].replace("T", " "))}；'
              '检查器是 <code>tools/domain_preflight.py</code>，它量的是解析与本机监听，不是「应该快了」。</p>')


def _outside_state(state: Mapping[str, Any],
                   age_minutes: float | None) -> tuple[dict[str, Any], str]:
    """The beacon body reduced to the four facts a monitor needs, plus the state name.

    Split out of `_outside_verdict` because two callers want the same judgement in two forms: the
    page wants a sentence, and a monitor wants a name it can branch on without parsing Chinese. The
    names are the whole vocabulary - `answering`, `failing`, `stale`, `unmeasured` - and the first
    three are not degrees of one another:

    * `stale` is not `failing`. The observer going quiet and the site going down look identical in
      the numbers, so they get different names and neither is inferred from the other.
    * `unmeasured` is not `answering`. No reading at all is the absence of a verdict.
    """
    routes = state.get("routes") or {}
    readable = [item for item in routes.values() if isinstance(item, Mapping)]
    total = len(readable)
    ok = sum(1 for item in readable
             if isinstance(item.get("status"), int) and 200 <= item["status"] < 400)
    streak = int(state.get("streak") or 0)
    minutes = int(round(age_minutes)) if age_minutes is not None else None

    if not state:
        name = "unmeasured"
    elif minutes is None or (age_minutes is not None and age_minutes > 20):
        name = "stale"
    elif streak > 0 or ok < total:
        name = "failing"
    else:
        name = "answering"

    facts = {"total": total, "ok": ok, "streak": streak, "minutes": minutes}
    return facts, name


def _outside_issues(state: Mapping[str, Any], limit: int = 8) -> list[str]:
    """The observer's bounded, escaped-later failure details (old beacons simply have none)."""
    raw = state.get("issues")
    if not isinstance(raw, (list, tuple)):
        return []
    out: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            continue
        text = item.strip()
        if not text:
            continue
        out.append(text[:240])
        if len(out) >= limit:
            break
    return out


def _outside_sentence(state: Mapping[str, Any],
                      age_minutes: float | None) -> tuple[str, bool, str, dict[str, Any]]:
    """The same judgement the page prints, as plain text a monitor can read.

    Returns `(sentence, passed, state_name, facts)`. The page wraps the sentence in markup; the API
    returns it as data. Both go through `voice.say`, so neither can print a figure the beacon body
    does not contain - which matters more here than on a template, because the body was written by a
    remote process.
    """
    facts, state_name = _outside_state(state, age_minutes)
    total = facts["total"]
    ok = facts["ok"]
    streak = facts["streak"]
    minutes = facts["minutes"]

    if state_name == "unmeasured":
        return "还没有站外读数，这一栏只能说不知道。", True, state_name, facts
    if state_name == "stale":
        template = ("站外读数停在 {minutes} 分钟前——观测点自己停了，"
                    "这不等于站点挂了，也不等于它正常。")
    elif streak > 0 and total > 0 and ok == total:
        # Reachability and quality are separate facts. Four healthy route responses with a
        # non-zero streak mean a soft gate (for example warm latency) failed, not that 4/4 failed.
        template = "站外看：{total} 条路由本次都可达，但观测点已连续 {streak} 次记录到未达标项。"
    elif streak > 0 and total == 0:
        template = "站外看：这一轮没有读到路由结果，观测点已连续 {streak} 次记录到未达标项。"
    elif streak > 0:
        template = "站外看：{total} 条路由里只有 {ok} 条通过，已经连续 {streak} 次没通过。"
    elif ok == total:
        template = "站外看：{total} 条路由全部通过，最近一条读数在 {minutes} 分钟前。"
    else:
        template = "站外看：{total} 条路由里有 {ok} 条通过，最近一条读数在 {minutes} 分钟前。"

    sentence, passed = voice_say(template, facts,
                                 fallback="站外读数已收到，但这句话里的数字对不上现场。")
    return sentence, passed, state_name, facts


def _outside_verdict(state: Mapping[str, Any], age_minutes: float | None) -> str:
    """One sentence saying whether the site is answering, from the only place that can see it.

    The block below shows the readings; this says what they mean. The judgement and the wording live
    in `_outside_sentence`, because the API wants the same sentence as data rather than markup.
    """
    sentence, passed, state_name, _facts = _outside_sentence(state, age_minutes)
    failing = str(state.get("failing") or "")
    where = f'（{esc(failing)}）' if failing and state_name == "failing" else ""
    return f'<p class="small"><b>{esc(sentence)}</b>{where}</p>'

#: Placeholder cached inside the expensive /ops base page. The small, per-request outside
#: observation is injected after the cache lookup, so a new beacon refreshes at once without
#: forcing coverage/selfcheck/nightly/inventory blocks to be recomputed for every beacon.
OPS_OUTSIDE_SLOT = "<!--MEDRADAR_OUTSIDE_OBSERVATION-->"
#: Outside probes can start up to345s apart (5min + Accuracy30 + Random15). The guarded warm
#: observes/refreshes the base after each beacon. 360s keeps that refreshed copy alive until the
#: next probe while warm/selfcheck explicitly refresh it, so its operator data ages at most one cycle.
# A 9min warm cadence (+2min timer accuracy and pass distribution across two workers) outlives a
# 360 s cache: measured 2027-01-02 03:06, both workers' ops:base had expired before the next warm
# could run, so official cold/warm probes paid ~10.6/11.1 s rebuilds.  Fifteen minutes covers the
# cadence; the live outside-probe block is inserted outside this cache and never ages here.
OPS_BASE_TTL = 900.0


def _outside_probe_path(radar_dir: Any = None) -> Path | None:
    """The beacon file, resolved identically for the reader and the per-request injector."""
    base = str(radar_dir or "").strip()
    if base in ("", "."):
        base = str(os.environ.get("MEDRADAR_RADAR_DIR") or "").strip()
    root = Path(base) if base and base != "." else None
    return root / "outside_probe.json" if root is not None else None


def _outside_block(radar_dir: Any = None) -> str:
    """What the observer outside this box last measured, and whether the reading is still current.

    The site cannot test its own availability - a connect to its own public IP takes the loopback path
    - so `tools/entry_audit.py` records an operator-side verdict into `entry_probe.json`. That is a
    one-off check. This block is the continuous one: the second box probes `/` and `/ops` every five
    minutes over the internet and POSTs the result to `/api/outside-beacon`, which stores it beside
    the ledger.

    Two things it must not do: claim the numbers are ours (they are the observer's), and report a
    stale reading as a live one. Measured cadence is 5 minutes, so a reading older than 20 minutes
    means the observer stopped, and the block says that instead of showing yesterday's latency.
    """
    import json as _json
    from datetime import datetime as _dt
    from datetime import timezone as _tz

    path = _outside_probe_path(radar_dir)
    state: dict = {}
    if path is not None:
        try:
            state = _json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
    if not state:
        return ('<p class="small muted">还没有站外持续观测。第二台机器每 5 分钟探测一次 '
                '<code>/</code> 与 <code>/ops</code>，把结果 POST 到 '
                '<code>/api/outside-beacon</code>；这条通路没通之前，本页只能说"不知道"。</p>')

    received = str(state.get("received_at") or "")
    age_minutes = None
    if received:
        try:
            moment = _dt.strptime(received, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_tz.utc)
            age_minutes = (_dt.now(_tz.utc) - moment).total_seconds() / 60.0
        except ValueError:
            age_minutes = None
    stale = age_minutes is not None and age_minutes > 20
    observer = str(state.get("observer") or "站外观测点")

    # The sentence first, then the detail behind it. `_outside_verdict` runs through `voice.say`, so
    # every figure in it is one the beacon's own body contains.
    verdict = _outside_verdict(state, age_minutes)
    when = (f'（{esc(observer)}，看到的时间 '
            f'{esc(received[:16].replace("T", " "))} UTC）') if received else f'（{esc(observer)}）'
    head = verdict + f'<p class="small muted">站外观测{when}</p>' if not stale else (
        verdict + f'<p class="small muted">站外观测{when}——读数超过 20 分钟没更新</p>')

    routes = state.get("routes") or {}
    rows = []
    for name, item in routes.items():
        if not isinstance(item, Mapping):
            continue
        status = item.get("status")
        last = item.get("last_ms")
        median = item.get("median_ms")
        ok = isinstance(status, int) and 200 <= status < 400
        mark = "ok" if ok else "FAIL"
        rows.append(
            f'<tr><td>{esc(str(name))}</td>'
            f'<td class="small">{esc(str(status) if status is not None else "—")}</td>'
            f'<td class="small muted">'
            f'{("&lt; " if mark == "ok" else "")}{esc(str(last) if last is not None else "—")} ms</td>'
            f'<td class="small muted">{esc(str(median) if median is not None else "—")} ms</td>'
            f'<td class="small">{esc(mark)}</td></tr>')
    table = (
        '<div class="card"><table><thead><tr><th>路由</th><th>状态</th>'
        '<th>最近</th><th>中位</th><th></th></tr></thead><tbody>'
        + "".join(rows) + '</tbody></table></div>' if rows else "")

    streak = state.get("streak")
    failing = state.get("failing")
    verdict = ""
    if isinstance(streak, int) and streak > 0:
        verdict = (f'<p class="small"><b>连续失败 {streak} 次</b>'
                   f'{("（" + esc(str(failing)) + "）") if failing else ""}——'
                   f'观测点已经会写 ALERT 文件，但还没有推送渠道。</p>')
    issues = _outside_issues(state)
    if issues:
        verdict += ('<p class="small">最近一轮未达标项：</p><ul class="small">'
                    + "".join(f'<li>{esc(item)}</li>' for item in issues) + '</ul>')
    return head + verdict + table


def _fill_ops_outside(body: str, radar_dir: Any = None) -> str:
    """Put the current outside reading into the cached base page, only once."""
    return body.replace(OPS_OUTSIDE_SLOT, _outside_block(radar_dir), 1)


def _entry_block(probe: Any = None, radar_dir: Any = None) -> str:
    """Where the stable public entry stands, as a state rather than a wish.

    Round 85, clause (3). The site has been reachable only through a free relay whose hostname rotates. That fact was
    scattered across /ops in one sentence about a firewall rule. What a reader or an operator needs is: what the current
    entry is, how often it has changed, whether the two ports that would fix it are open **measured from outside**, and
    the exact step that follows the moment they are.

    A host cannot test its own inbound ports (a connect to its own public IP takes the loopback path), so the measurement
    comes from `tools/entry_audit.py` running on the operator's side and recording its vantage and time. Without those two
    fields this block would be repeating a rumour.
    """
    from pathlib import Path as _P

    import json as _json

    rows: list[str] = []
    state = dict(probe or {})
    if not state:
        # `service.paths` has no `radar` attribute (measured: `getattr(..., "radar", None)` is None), so the caller passes
        # None and the block would always claim "no record". Fall back to the same environment variable the nightly uses.
        import os as _os

        base = str(radar_dir or "").strip()
        if base in ("", "."):
            base = str(_os.environ.get("MEDRADAR_RADAR_DIR") or "").strip()
        root = _P(base) if base and base != "." else None
        # Only the recorded file in the radar directory: a page that also reads `out/` from whatever directory the
        # process happens to run in will pick up a developer's scratch file and present it as a measurement.
        if root is not None:
            try:
                state = _json.loads((root / "entry_probe.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                state = {}
    if state:
        open_ports = ", ".join(str(p) for p in (state.get("stable_reachable") or []))
        when = str(state.get("at") or "")[:16].replace("T", " ")
        vantage = str(state.get("vantage") or "未声明")
        verdict = ("<b>可行</b>：%s 是通的，可以接稳定入口" % open_ports) if open_ports else (
            "<b>还不可行</b>：80 与 443 都不通——挡在实例防火墙，不在系统里")
        rows.append(f'<p class="small">站外实测（{esc(vantage)}，{esc(when)} UTC）：{verdict}</p>')
        detail = " · ".join(
            f"{item.get('port')} {'通' if item.get('open') else '不通'}"
            for item in (state.get("ports") or []))
        if detail:
            rows.append(f'<p class="small muted">{esc(detail)}</p>')
    else:
        rows.append('<p class="small muted">没有站外实测记录——这台机器测不了自己的入站端口，'
                    '所以这里不猜。跑 <code>tools/entry_audit.py --write</code> 并把它拷过来。</p>')

    # Round 104: the block names the console action and the exact command, and says plainly that this page does not probe -
    # a host that connects to its own public address takes the loopback path and would report an open port whether or not the
    # firewall is open. The measurement lives in the recorded probe above; the action lives in one script.
    steps = "".join(f'<li><code>{esc(step)}</code></li>' for step in (
        "python tools/entry_promote.py --apply        # 前置条件不成立就拒绝，不碰服务器",
        "sudo install -m 644 <release>/deploy/ops/Caddyfile.radar /etc/caddy/Caddyfile",
        "sudo systemctl enable --now caddy",
    ))

    try:
        from .paper_abstract import default_radar_dir as _radar_dir2

        _entry = json.loads((Path(str(_radar_dir2())) / "domain_state.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        _entry = {}
    if _entry.get("ready"):
        head = ('<h2>公网入口</h2>'
                f'<p class="small">读者用的是一个不换的地址：<b>https://{esc(str(_entry.get("domain") or "medradar.icu"))}</b>'
                '（Let\'s Encrypt 证书，自动续期）。中继仍在跑，但已不是入口——它的地址每二十分钟换一次，'
                '只作为备用。</p>')
        tail = ('<p class="small muted">这一行不是「计划」，是实测：域名解析指向本机、443 在监听、'
                '无凭据访问得到页面。测量脚本是 <code>tools/domain_preflight.py</code>，'
                '最近一次写得的结果就在这页上方。</p>')
    else:
        head = ('<h2>公网入口</h2>'
                '<p class="small">现在读者用的是免费档中继：<b>地址会轮换</b>，重连期间会短暂 502。'
                '这不是"偶尔抽风"，是这一档的固有行为。</p>')
        tail = ('<div class="gap"><b>要一个不换的地址，还差一步放行：</b>'
                '腾讯云轻量控制台 → 这台实例 → 防火墙 → 添加规则：<b>TCP 80 与 TCP 443</b>，来源 0.0.0.0/0。'
                f'<br>放行之后按顺序跑：<ol class="small">{steps}</ol>'
                '<p class="small muted">这个页面<b>不自己探测端口</b>：服务器连自己的公网 IP 会走回环，'
                '防火墙关着也会"成功"。上面那行站外实测才是证据，它由操作者那侧记录、带时间和观测点。</p>'
                # Round 128: the reader's own question - how long will *this* link last.
                + _entry_readiness_note()
                + '</div>')
    # The measurement history stays visible in both branches: whether the address is stable or rotating, "when was it last checked" is
    # the reader's question, and the relay's lifetime numbers are still true for the fallback.
    return (head + "".join(rows) + tail
            + _relay_age_line(_relay_age(_tunnel_rows()))
            + _address_history_block(_tunnel_rows())
            + _entry_lifetime_block(_tunnel_rows()))


def _entry_note(history: Sequence[Mapping[str, Any]] | None = None) -> str:
    """One line for a reader: this link expires, and here is the measured lifetime.

    Round 86. The rotation numbers lived on /ops, where only a maintainer looks. The person who forwards the URL to a
    colleague is the one who needs to know it will be dead in twenty minutes - measured on this box: 39 reconnects, median
    lifetime 20 minutes.
    """
    from datetime import datetime as _dt

    rows = list(history or [])
    stamps = []
    for row in rows:
        try:
            stamps.append(_dt.fromisoformat(str(row.get("at"))))
        except (TypeError, ValueError):
            continue
    # Round 188: this line told every reader 「公网入口：免费档中继，地址会轮换」 long after medradar.icu was the entry. It is the first
    # sentence on the coverage page, so being wrong here is worse than being vague elsewhere: it tells people not to quote an address that
    # is in fact stable.
    try:
        from .paper_abstract import default_radar_dir as _rd

        _dom = json.loads((Path(str(_rd())) / "domain_state.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - no measurement, fall back to the relay wording
        _dom = {}
    if _dom.get("ready"):
        # Round 544b. **The warning above and this sentence contradicted each other.**
        #
        # Round 544 added 「⚠ 这是 N 天前的测量，没有定时任务在刷新它」 to 条款 3, and the paragraph right below it still
        # said 「可以直接发给同事」. Measured on the live page straight after the deploy: both lines, three lines apart.
        # A reader cannot act on 「send it to a colleague」 and 「nobody has checked this in a week」 at the same time.
        #
        # So the invitation is conditional on the same measurement being recent. The address itself is worth printing
        # either way; what is withdrawn is the assurance.
        _checked = str(_dom.get("checked_at") or "")
        _stale = True
        try:
            from datetime import datetime as _dt, timezone as _tz

            _stale = (_dt.now(_tz.utc) - _dt.fromisoformat(_checked.replace("Z", "+00:00"))).days >= 3
        except Exception:  # noqa: BLE001 - unreadable stamp is treated as stale
            _stale = True
        _aside = ('（最后一次实测是 ' + esc(_checked[:10]) + '，此后没有刷新——发出去之前先点一下确认它还在。）'
                  if _stale else '（稳定地址，证书自动续期）——可以直接发给同事。')
        return (f'<p class="small muted">公网入口：<b>https://{esc(str(_dom.get("domain") or "medradar.icu"))}</b>'
                + _aside
                + '免费档中继仍在跑，但只作备用。<a href="/ops">入口状态 →</a></p>')
    if not stamps:
        return ('<p class="small muted">公网入口：免费档中继，地址会轮换——'
                '不要把它当成可长期引用的链接。<a href="/ops">入口状态 →</a></p>')
    stamps.sort()
    gaps = [round((b - a).total_seconds() / 60, 1) for a, b in zip(stamps, stamps[1:])]
    median = sorted(gaps)[len(gaps) // 2] if gaps else None
    life = f"，中位存活 <b>{median:.0f} 分钟</b>" if median else ""
    return (f'<p class="small muted">公网入口：免费档中继，过去 <b>{n(len(stamps) - 1)}</b> 次重连{life}——'
            '<b>这个链接二十来分钟后再打可能就失效了</b>，别当成发给别人的长期地址。'
            '<a href="/ops">要稳定地址卡在哪一步 →</a></p>')


def _night_status_line(night: Mapping[str, Any]) -> str:
    """One line above the artifact ages: did the last night finish, and if not, where did it stop?

    Round 10 (self-audit). `/sources` marks an artifact 「已超过两倍预期」 when its age passes twice its update period, which reads as "slow".
    Measured on 2026-12-03: the paper-abstract cache was 2.0 days old because the **nightly run was killed at the 1-hour unit timeout**, step
    10 of 10 (`aborted`, status 143) - and the page did not say so anywhere near the ages. "Slow" and "broken" are different claims and the
    reader was given the wrong one.
    """
    if not night.get("available"):
        return ""
    if not night.get("interrupted"):
        return ('<p class="small muted">最近一夜跑完了'
                f'（{esc(str(night.get("run") or ""))}），下面每个产物的年龄都来自那一次。</p>')
    steps = [str(step.get("step")) for step in (night.get("steps") or [])]
    where = steps[-2] if len(steps) >= 2 else (steps[0] if steps else "未知步骤")
    detail = ""
    for step in (night.get("steps") or []):
        if str(step.get("step")) == "aborted":
            detail = str(step.get("note") or "")
            break
    return ('<p class="gap"><b>最近一夜没有跑完。</b>'
            f'运行 {esc(str(night.get("run") or ""))} 停在「{esc(where)}」之后'
            + (f'（{esc(detail[:80])}）' if detail else '')
            + '——所以下面标着「已超过两倍预期」的产物<b>不是因为慢，是因为那次运行被中断了</b>，'
            '要等下一夜跑完才会更新。</p>')


def _group_timeline_block(data: Mapping[str, Any]) -> str:
    """Studies started per year for the group - the "what is it doing now" the hub was missing.

    Round 69. Every year is a count of **distinct NCT ids** whose `start_date` falls in it; future years are planned starts and the caption says so.
    A bar chart would be prettier and would also let a reader miss that the last two years are plans, so the years are printed as a row of numbers.
    """
    timeline = list(data.get("timeline") or [])
    if not timeline:
        # Round 363. This used to return a card whose only content was 「说不了：试验表里没有可用的起始日期」.
        # An empty section that exists only to say it has nothing is not a reading - it pushes the sections
        # that do have something further down and teaches the reader to skip card headings. The absence is
        # already stated once, in the trial block above, where the counts and their denominators live.
        return ""
    cells = "".join(
        f'<div class="stat"><b>{n(item["trials"])}</b><span>{esc(str(item["year"]))} 年</span></div>'
        for item in timeline)
    # Round 69: the first version led with the newest year in the table, which is 2027 - a **planned** start. A reader asks "what is it doing now",
    # so the sentence leads with the current year (or the newest year that is not in the future) and the strip still shows the planned ones.
    from datetime import date as _date

    this_year = _date.today().year
    actual = [item for item in timeline if int(str(item["year"])) <= this_year]
    lead = actual[0] if actual else timeline[-1]
    planned = [item for item in timeline if int(str(item["year"])) > this_year]
    planned_note = (f'；另有 {len(planned)} 个年份是<b>计划</b>起始（'
                    + "、".join(f'{esc(str(i["year"]))} 年 {n(i["trials"])} 个' for i in planned) + '）'
                    if planned else "")
    return ('<section class="card"><h2 id="g-trials">近几年起始的试验</h2>'
            f'<p>按试验的<b>起始日期</b>分年（同一年内按 NCT 去重）：<b>{esc(str(lead["year"]))}</b> 年有 '
            f'<b>{n(lead["trials"])}</b> 个{planned_note}。</p>'
            f'<div class="stats">{cells}</div>'
            '<p class="small muted">起始日期晚于今天的年份是<b>计划起始</b>，不是已经发生的试验；'
            '起始日期缺失的试验不计入这张表（试验表里 7,285/7,356 行有日期）。</p>'
            '</section>')

def _group_patent_block(data: Mapping[str, Any]) -> str:
    """Patents: what we hold, beside what the source said exists.

    Round 71. `Boston Scientific` reports **125,037** patents and we hold **52** - 0.04%. A small number without its denominator cannot be read: it
    looks the same whether the company owns few patents or we harvested few. Each search name therefore carries `自报 / 落库`.
    """
    patents = data.get("patents") or {}
    held = int(patents.get("held") or 0)
    queries = list(patents.get("queries") or [])
    if not queries and not held:
        # Round 373. This said 「这台机器上没有专利表」 for **every** group, and the table is there:
        # `bulk_patent_assignee` holds 2,260 rows over 980 patents, and `_patents` returns
        # `{"held": 0, "sample": 980}` for 雅培 - the table exists and has no row whose `organization`
        # matches that group's name family. 「This company has no matching row」 and 「this machine has no
        # table」 are different facts with different next actions, and only one of them is true here.
        sample = int(patents.get("sample") or 0)
        if sample:
            return ('<section class="card"><h2 id="g-patents">专利</h2>'
                    f'<p class="muted">库里有 <b>{n(sample)}</b> 件专利，但<b>没有一件的受让人</b>'
                    '匹配这个集团的名字族。这是<b>覆盖面</b>的问题，机器并不缺表。</p>'
                    '<p class="small muted">受让人是专利局登记的机构名，与 FDA 的法人名不是同一套写法；'
                    '名字族没命中的集团，这一栏就给不出数。</p></section>')
        return ('<section class="card"><h2>专利</h2>'
                '<p class="muted">说不了：这台机器上没有专利表。</p></section>')

    with_denominator = [q for q in queries if q.get("reported")]
    reported_total = sum(int(q["reported"]) for q in with_denominator)
    missing = [q["name"] for q in queries if not q.get("reported")]

    if with_denominator:
        share = (held / reported_total * 100) if reported_total else 0.0
        lead = (f'我们持有 <b>{n(held)}</b> 件专利（名称族合计）；同名检索在源上自报 '
                f'<b>{n(reported_total)}</b> 件——我们是其中的 <b>{share:.2f}%</b>，这是样本，不是全集。')
    else:
        lead = (f'我们持有 <b>{n(held)}</b> 件专利（名称族合计）。'
                '源上的自报总数还没记下来（抓取刚被限流），所以这里给不出比例。')

    # Round 81: a denominator is a statement about a moment. The source has been answering 503 for four rounds, so each row now carries the date the
    # number was recorded - "0.02%" without a date reads as "today's value", and it is not.
    def _as_of(raw: Any) -> str:
        text = str(raw or "")
        return text[:10] if len(text) >= 10 else ""

    rows = "".join(
        f'<tr><td><code>{esc(str(q["name"]))}</code></td>'
        f'<td class="num">{n(q.get("reported") or 0) if q.get("reported") else "—"}</td>'
        f'<td class="num">{n(q.get("fetched") or 0)}</td>'
        f'<td class="small muted">{esc(_as_of(q.get("at"))) if q.get("at") else "尚未记下"}</td></tr>'
        for q in queries)
    if missing:
        missing_note = (f'<p class="small muted">{len(missing)} 个查询名还没有分母（'
                        + "、".join(esc(m) for m in missing[:4]) + '）——源最近对这些名字返回 503，冷却后再抓。'
                        '每次检索只取 1–2 页（每页 10 条），不是不限量。'
                        '另外：源对这台机器已经连续返回 503，缺的分母要等它恢复或换通路。</p>')
    else:
        missing_note = '<p class="small muted">每次检索只取 1–2 页（每页 10 条），不是不限量。</p>'
    return ('<section class="card"><h2>专利</h2>'
            f'<p>{lead}</p>'
            f'<table class="grid"><thead><tr><th>检索名</th><th>源上自报</th><th>已落库</th><th>自报数记于</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>'
            + (('<p class="small muted">最近几件：</p><ul class="small">'
                 + "".join(f'<li>{esc(str(item["date"]))} · {_first_party_link("patent", str(item.get("patent_id") or ""))} · '
                           f'{esc(str(item["title"])[:90])}</li>' for item in (patents.get("latest") or []))
                 + '</ul>') if patents.get("latest") else "")
            + f'{missing_note}</section>')

def _group_clearance_block(data: Mapping[str, Any]) -> str:
    """Clearances and failures for a group, with the coverage of the table that holds the clearances.

    Round 68. `udi_premarket` is a **partial** harvest - 20,112 rows / 5,634 submission numbers / 1,704 of 12,537 labelers. Boston Scientific has
    12,862 devices and **0** rows in it, which is a fact about the harvest and not about the company: printed bare, "0" reads as "no clearances".
    """
    coverage = data.get("clearance_coverage") or {}
    clearances = int(data.get("clearances") or 0)
    failures = data.get("failures") or {}
    events = int(failures.get("total") or 0)
    if not coverage.get("available"):
        return ('<section class="card"><h2 id="g-clearances">批文与失效</h2>'
                '<p class="muted">说不了：这台机器上没有批文表或失效表。</p></section>')

    if clearances:
        clearance_line = (f'批文 <b>{n(clearances)}</b> 个批文号（法人合计）')
    else:
        clearance_line = ('批文 <b>0</b> 个批文号——<b>是没采到，不是没有</b>：这张表只覆盖 '
                          f'{n(coverage.get("covered") or 0)}/{n(coverage.get("labelers") or 0)} 家法人')
    failure_line = (f'失效记录 <b>{n(events)}</b> 条（按物化表里这家法人算过的产品码合计）'
                    if events else '失效记录：这张表里没有这几家法人算过的产品码')
    return ('<section class="card"><h2>批文与失效</h2>'
            f'<p>{clearance_line}；{failure_line}。</p>'
            f'<p class="small muted">批文子集：全库 {n(coverage.get("rows") or 0)} 行 / '
            f'{n(coverage.get("submissions") or 0)} 个批文号，覆盖 {n(coverage.get("covered") or 0)} 家法人'
            f'（注册表共 {n(coverage.get("labelers") or 0)} 家）。不在这张子集里的公司会被读成 0——所以这一行必须跟着数字走。</p>'
            '</section>')

def group_page(*, data: Mapping[str, Any]) -> str:
    """One group: its legal entities, and its trial coverage by search name - two different bases, labelled as such."""
    group = data.get("group")
    label = getattr(group, "label", "") or "集团"
    english = getattr(group, "english", "") or ""
    entities = data.get("entities") or []
    queries = data.get("queries") or []
    note = getattr(group, "note", "") or ""
    ir_url = getattr(group, "ir_url", "") or ""

    if not data.get("available"):
        return layout(title=f"{label} · MedRadar", active="company",
                      body=(f'<h1>{esc(label)}</h1>'
                            + gap_note("company_not_in_register")
                            + '<p class="small muted"><a href="/">← 回到查询</a></p>'))

    # Round 225: five of the ten groups have no trial query key at all (K-32), and the sentence read
    # 「试验按 0 个查询名检索，已抓到 0 个」 - a statement about the register, made when the truth is a
    # statement about us. "We never searched" and "there are none" must not share a shape.
    #
    # Round 296 corrected the cause. Those five groups **do** have keys configured - 碧迪 4, 雅培 2,
    # 西门子医疗 2, 百特 2, GE 医疗 2, twelve in all - and not one of them has ever been harvested, so
    # 「还没有配置试验检索名」 was itself false. Three states now, and they do not share wording:
    #
    #     no keys at all          we do not know what to search for
    #     keys, none harvested    we know, and have not           (12 keys across 5 groups, 2026-12-05)
    #     keys, some harvested    the table, with 未搜过 on the missing rows
    _unsearched = [item for item in queries if item.get("searched") is False]
    no_query_note = ""
    if not queries:
        no_query_note = ('<p class="small muted"><b>这家还没有配置试验检索名</b>——所以下面的「0 个试验」'
                         '的意思是<b>我们没查过</b>，不是「它没有在研试验」。'
                         '试验按申办方名字检索，而登记时用的名字和法人名往往不同，'
                         '没有配置检索名就抓不到。</p>')
    # 第 287 轮实测（美敦力）：`_entities` 按**大写名**合并，14 个名字合计 22 个 DUNS；
    # 页面原来只写「14 个法人」，而 `/company` 另一处又用「法人」指 DUNS。两个数都写，并说明合并规则。
    _duns = int(data.get("duns_count") or 0)
    _name_note = (f"（按注册名合并：{_duns} 个 DUNS 归在这 {len(entities)} 个名字下）"
                  if _duns and _duns != len(entities) else "")
    verdict = (f"{esc(label)}（{esc(english)}）在 FDA 注册表里是 <b>{len(entities)}</b> 个注册名"
               f"{_name_note}、<b>{n(data.get('devices') or 0)}</b> 台器械；"
               f"试验按 <b>{len(queries)}</b> 个查询名检索，已抓到 <b>{n(data.get('studies') or 0)}</b> 个不同的试验"
               f"（官方自报合计 {n(data.get('reported') or 0)}，其中 {int(data.get('complete_keys') or 0)} 个查询名已抓满）。")
    if _unsearched:
        _names = "、".join(f'<code>{esc(str(item["key"]))}</code>' for item in _unsearched[:5])
        verdict += (f'<br><b>其中 {len(_unsearched)} 个查询名我们从来没搜过</b>（{_names}'
                    f'{"…" if len(_unsearched) > 5 else ""}）——它们在库里没有分母，'
                    f'所以「已抓到 0」是<b>我们没问</b>，不是源上为 0。')
    entity_rows = "".join(
        f'<tr><td><a href="/company?q={quote(str(item["name"]))}">{esc(str(item["name"])[:60])}</a></td>'
        f'<td class="num">{n(item["devices"])}</td></tr>' for item in entities)
    def _trial_sample(item: Mapping[str, Any]) -> str:
        """Two or three NCT ids, each linked, each with its status.

        Round 273: a count of 1,678 is not checkable; three NCT ids are. The status travels with the id
        because the newest studies by start date are `NOT_YET_RECRUITING` with 2027 dates - a bare NCT
        under a heading 「已抓试验」 reads as something that has happened.
        """
        recent = item.get("recent") or []
        if not recent:
            return "—"
        key = str(item.get("key") or "").upper()
        parts = []
        for row in recent:
            status = esc(str(row.get("status") or ""))
            sponsor = str(row.get("sponsor") or "")
            # Round 292. Measured 2026-12-05: **3,944 of 7,356 trial rows (54%)** have a `lead_sponsor` that
            # does not contain the query key, because our search matches the sponsor field *and*
            # collaborators *and* intervention names. The newest row for three of the groups is such a
            # record - 美敦力's is 「Luciano A. Sposato」 with Medtronic as a *collaborator*, 波士顿科学's is
            # 「Leipzig Heart Science」, 史赛克's is 「The Cleveland Clinic」. A reader clicking the sample met a
            # stranger's name and had no way to know the match was legitimate; the column was in the table
            # the whole time (`trial.lead_sponsor`) and the page never printed it.
            mismatch = bool(sponsor and key and key not in sponsor.upper())
            note = ""
            if mismatch:
                note = (f'<span class="small muted"> 申办方 {esc(sponsor[:34])}，'
                        f'按 <code>{esc(key)}</code> 命中（合作方或器械名），不是它自己发起</span>')
            parts.append(f'{_first_party_link("trial", row.get("nct") or "")}'
                         f'<span class="small muted"> {esc(str(row.get("date") or ""))}'
                         f'{" · " + status if status else ""}</span>'
                         f'{note}')
        return "<br>".join(parts)

    # Round 281. Two gaps in this page's exits, both measured on the rendered HTML: the breadcrumb pointed
    # at `/` rather than at the list the reader came from, and there was **no link to the other nine** - so
    # moving from 美敦力 to 强生 meant going back to the landing page and finding the card again. Ten pages
    # that each link home are ten dead ends arranged in a star; ten pages that link each other are a set.
    _siblings = ""
    try:
        from . import groups as _sib

        _others = "".join(
            f'<a class="chip" href="/company?q={quote(g.key)}">{esc(g.label)}</a>'
            for g in _sib.GROUPS if g.key != getattr(group, "key", None))
        if _others:
            _siblings = ('<p class="small muted">同一个十家里的另外九家：'
                         f'<span class="examples">{_others}</span></p>')
    except Exception:  # noqa: BLE001 - a page one row of chips short must still render
        _siblings = ""
    breadcrumb = (f'<p class="small muted"><a href="/">查询</a> › '
                  f'<a href="/#top-ten">前十大美国医械</a> › {esc(label)}</p>')

    def _completeness(item: Mapping[str, Any]) -> str:
        """「已抓满」/「还差 N」/「官方未自报」 - three states, and the third is not a failure."""
        if item.get("complete"):
            return "已抓满"
        reported = int(item.get("reported") or 0)
        if not reported:
            return "官方未自报"
        return f"还差 {n(max(0, reported - int(item.get('fetched') or 0)))}"

    query_rows = "".join(
        # Round 296. A key that was never harvested now keeps its row and says so, instead of vanishing and
        # leaving the card to claim the group had no keys at all. The two cells that would otherwise read
        # 「0」 - studies and the source's own total - both show 未搜过, because the source never answered.
        (f'<tr><td><code>{esc(str(item["key"]))}</code></td>'
         f'<td class="num muted" colspan="2">未搜过</td>'
         f'<td class="small muted" colspan="2">这个检索名在我们的采集里没有分母——'
         f'是我们没问过，不是源上为 0</td></tr>'
         if item.get("searched") is False else
         f'<tr><td><code>{esc(str(item["key"]))}</code></td>'
         f'<td class="num">{n(item["studies"])}</td>'
         f'<td class="num">{n(item["reported"])}</td>'
         f'<td>{_completeness(item)}</td>'
         f'<td class="small">{_trial_sample(item)}</td></tr>')
        for item in queries)
    # Round 256. The hub answers "how much does this group have"; the question a reader actually asks is
    # "what is it doing now". `groups._timeline` computes it and was checked against the deployed page
    # (Medtronic 2026 -> 55 both ways). **A future year is a planned start, not a study that happened** -
    # the date range runs to 2028-07 - so the note names those years instead of letting a count of 4 read
    # as activity.
    _timeline = list(data.get("timeline") or [])
    _this_year = int(str(__import__("datetime").datetime.now(__import__("datetime").timezone.utc).year))
    timeline_html = ""
    if _timeline:
        def _is_planned(item: Mapping[str, Any]) -> bool:
            year = str(item.get("year") or "")
            return year.isdigit() and int(year) > _this_year

        cells = "".join(
            f'<div class="stat"><b>{n(int(item.get("trials") or 0))}</b>'
            f'<span>{esc(str(item.get("year")))}{"（计划）" if _is_planned(item) else ""} 年</span></div>'
            for item in _timeline)
        planned_years = [str(item.get("year")) for item in _timeline if _is_planned(item)]
        planned_note = (f'；另有 <b>{len(planned_years)}</b> 个年份是<b>计划</b>起始（'
                        + "、".join(f"{esc(y)} 年" for y in planned_years) + '）' if planned_years else "")
        # Round 256. `_timeline` is ordered newest first, so its head is the *planned* year and the
        # sentence read 「2027 年有 4 个」 - leading with the smallest number and the one that has not
        # happened. The lead is the newest year that has actually started; planned years go in the note,
        # where the reader is told what they are.
        _happened = [item for item in _timeline if not _is_planned(item)]
        _lead = _happened[0] if _happened else _timeline[0]
        timeline_html = (
            '<section class="card"><h2>近几年起始的试验</h2>'
            f'<p>按试验的<b>起始日期</b>分年（同一年内按 NCT 去重）：<b>{esc(str(_lead.get("year")))}</b> '
            f'年有 <b>{n(int(_lead.get("trials") or 0))}</b> 个{planned_note}。</p>'
            f'<div class="stats">{cells}</div>'
            '<p class="small muted">起始日期晚于今天的年份是<b>计划起始</b>，不是已经发生的试验；'
            '起始日期缺失的试验不计入这张表。</p></section>')
    # Round 272. `summary()` returns fourteen keys and this page rendered nine of them; the four it did not
    # were `clearances`, `clearance_coverage`, `failures` and `patents`. The data was finished and the
    # reader could not see it - which for a hub whose job is 「可核查」 is the same as not having it.
    #
    # The two counts that come from a **slice** carry their slice, because 「0」 in either one means 「not in
    # the part we harvested」, not 「the company has none」:
    #   clearances  1,704 of 12,537 labelers are covered by udi_premarket (measured 2026-12-05)
    #   failures    matched case-insensitively since round 270 - the exact-name join dropped 40% of events
    _coverage = data.get("clearance_coverage") or {}
    _coverage_note = ""
    if _coverage.get("available"):
        _coverage_note = (f'批文只覆盖了注册表里 <b>{n(int(_coverage.get("covered") or 0))}</b> / '
                          f'{n(int(_coverage.get("labelers") or 0))} 家法人'
                          f'（{n(int(_coverage.get("rows") or 0))} 行 / '
                          f'{n(int(_coverage.get("submissions") or 0))} 个批文号）——'
                          f'所以这里的 0 读作「不在我们抓到的这一片里」，不是「没有批文」。')
    _failures_total = int((data.get("failures") or {}).get("total") or 0)
    # Round 340 (audit 9/20). The paragraph below used to quote seven typed figures; three of them no longer
    # matched the store. `summary()` now carries the rows it cites.
    _failure_rows = [row for row in (data.get("failure_rows") or []) if row.get("devices")]
    # The spread the paragraph quotes, from the same rows - so it cannot drift from the per-device figures
    # printed beside it.
    _rates = [row["per_device"] for row in _failure_rows if row.get("per_device") is not None]
    _spread = (max(_rates) / min(_rates)) if len(_rates) > 1 and min(_rates) > 0 else None
    # Round 274. 「批文 268 个」 was one number doing two jobs: all 268 are **K** numbers from
    # `udi_premarket`, and 「批文」 reads as 510(k) plus PMA. Measured 2026-12-05, Medtronic's PMA half is
    # **99 distinct numbers** (12,971 rows, because an approval is amended under one number). The two are
    # named separately now, each with its own sample, because a reader comparing 268 with a competitor's
    # 99 needs to know which is which.
    _pma = data.get("pma") or {}
    _pma_sample = "".join(
        f'{_first_party_link("pma", item.get("pma_number") or "")}'
        f'<span class="small muted"> {esc(str(item.get("date") or ""))}</span><br>'
        for item in (_pma.get("latest") or []))
    # Round 275. `udi_premarket` covers 1,704 of 12,537 labelers, and Boston Scientific's six DUNS are all
    # outside it: measured 2026-12-05 every one returns 0 there while the group holds **83** PMA numbers. So
    # a 0 in the 510(k) half is a fact about the slice, and saying it in a footnote at the bottom of the card
    # is not the same as saying it where the 0 appears.
    _clearance_count = int(data.get("clearances") or 0)
    _clearance_gap = ""
    if _clearance_count == 0:
        _clearance_gap = ('这家的法人不在我们抓到的那 1,704 家里，'
                          '<b>不是它没有 510(k)</b>。')
    _k_sample = " ".join(
        _first_party_link("clearance", item.get("submission_number") or "")
        for item in (data.get("clearance_sample") or []))
    counts_html = (
        '<section class="card"><h2>批文与失效</h2>'
        f'<p><b>510(k)</b> 批文 <b>{n(_clearance_count)}</b> 个批文号（法人去重合计）'
        + (f'——{_clearance_gap}' if _clearance_gap else '；')
        + (f'<b>510(k)</b> 样本（可点开）：{_k_sample}；' if _k_sample else "")
        + (f'<b>PMA</b> 高风险批准 <b>{n(int(_pma.get("numbers") or 0))}</b> 个批文号'
           f'（按申请人名称匹配）；' if _pma.get("available") else
           '高风险批准表读不到，<b>PMA 这一半是空的</b>——那是我们的进度，不是它没有；')
        + f'失效记录 <b>{n(_failures_total)}</b> 条（按物化表里这些法人的记录合计）。</p>'
        # Round 276. The count has no sample and the reader is told why, in the same breath: the source
        # hands out `mdr_report_key`, our two MAUDE tables keep five columns and neither is the key. Saying
        # "we cannot open one" beats leaving a number that looks like the others.
        + ('<p class="small muted">失效这条<b>点不开单条记录</b>：源上每条都带 '
           '<code>mdr_report_key</code>，但我们的 <code>maude_code_scope</code> 只存了按公司汇总的数，'
           '没留这个键——<b>这是采集的缺口，不是源没有</b>。补齐之后这里会有样本。</p>'
           if _failures_total else "")
        # Round 295. Two things about the clearance pair that the layout invited a reader to get wrong, and
        # the numbers behind both were measurable:
        #
        #   1. 「个批文号」 is a count of ORIGINAL numbers, and each sits on many rows because a PMA is
        #      amended repeatedly. Measured 2026-12-05 from `pma_approval` directly: 57,478 rows for 1,733
        #      numbers (33.2 rows each), and the ten groups are far denser - 美敦力 102 numbers on
        #      **12,995 rows (127.4 each)**, 波士顿科学 83 on 6,813 (82.1).
        #   2. The two halves are computed on **different bases and are not additive**: 510(k) by
        #      `udi_premarket.labeler_duns` (a legal entity), PMA by `pma_approval.applicant` (a name
        #      pattern). They are also different regulatory programmes - a product goes through one or the
        #      other - so 268 + 102 is not "370 clearances".
        + ('<p class="small muted"><b>这两半不能相加。</b>510(k) 按 <code>labeler_duns</code>（法人）匹配，'
           'PMA 按申请人名匹配；而且它们是<b>两个不同的上市通道</b>，一台器械走其中一个。'
           '所以「268 + 102」不是「370 个批文」。另外<b>「个批文号」是原始批文号，不是记录数</b>——'
           '每个号会被反复补充，我们表里 57,478 行只对应 1,733 个号（平均 33.2 行/号），'
           '十家里最密的那个号有 127 行。要看某个号的全部补充件，点开它的 FDA 原文。</p>'
           if (_clearance_count or _pma.get("numbers")) else "")
        # Round 293. The company page has said this since before this branch existed; the group page - where
        # the numbers sit side by side and a reader will compare them - did not. Measured on the production
        # store 2026-12-05, the top rows of `maude_code_scope` beside what the same companies register:
        #
        #     MEDLINE INDUSTRIES, INC.   100,489 failures    252,243 devices    0.40 per device
        #     CARDINAL HEALTH 200, LLC    57,390 failures    383,755 devices    0.15 per device
        #     MEDTRONIC, INC.             59,695 failures     29,841 devices    2.00 per device
        #
        # A 13-fold spread that tracks how much a company registers (a distributor lists everything it
        # ships - MEDLINE is 8.5x Medtronic's catalogue) rather than how often its devices fail. That is
        # what 「不是故障率」 means concretely, and it is why this number is not a safety ranking.
        + (f'<p class="small muted"><b>这不是故障率，也不能用来比谁更安全。</b>'
           f'MAUDE 的品牌字段是上报人手写的自由文本，上报是自愿的——数字大小取决于有多少人在报、'
           f'登记了多少台，不是失效倾向。量过：我们表里失效最多的三行是 '
           + '、'.join(
               f'<code>{esc(str(row.get("name") or "")[:40])}</code>'
               f'（{n(int(row.get("events") or 0))} 条 / {n(int(row.get("devices") or 0))} 台'
               + (f' = {row["per_device"]:.2f} 条/台' if row.get("per_device") is not None else '')
               + '）'
               for row in _failure_rows)
           + (f'——<b>{_spread:.1f} 倍的跨度</b>' if _spread else '')
           + '说明这个数反映的是登记口径和上报习惯，不是失效倾向。'
           '分销商把经手的一切都登记了，所以它能排在最前面而不说明它的器械更容易失效。'
           '要判断一台设备，看设备档案里按产品码统计的那一份。</p>'
           if _failures_total else "")
        + (f'<p class="small muted">PMA 样本（可点开）：{_pma_sample}</p>' if _pma_sample else "")
        + (f'<p class="small muted">{_coverage_note}</p>' if _coverage_note else "")
        + '</section>')

    # And the patents, whose newest few are the one place on this page where a reader can open an original
    # document: `patent_id` goes to patents.google.com through the same helper the rest of the site uses.
    _patents = data.get("patents") or {}
    _sample = int(_patents.get("sample") or 0)
    _held = int(_patents.get("held") or 0)
    # Round 333 (audit 1/20). `已落库` was printing `0` for search names that `patent_query_total` has **no row
    # for at all** - measured 2026-12-05, that table holds two rows in total, both Boston Scientific. So six of
    # the ten groups showed 「已落库 0」 beside their search names while the group total above said 178, 219, 157,
    # 20 and 19. 「没有这一行」 and 「抓了 0 条」 are different facts and only one of them is a count.
    #
    # **A nonzero `fetched` is itself proof the row existed**, so the dash only appears when both `known` is
    # falsy *and* nothing was fetched. Without that fallback a caller passing a payload without `known` - which
    # an older shape does - would see 「未检索过」 beside a number it had just been given.
    def _landed(item: Mapping[str, Any]) -> str:
        count = int(item.get("fetched") or 0)
        if item.get("known") or count:
            return n(count)
        return "— 未检索过"

    _denominators = "".join(
        f'<tr><td><code>{esc(str(item.get("name")))}</code></td>'
        f'<td class="num">{n(int(item.get("reported") or 0)) if item.get("reported") else "—"}</td>'
        f'<td class="num">{_landed(item)}</td>'
        f'<td class="small muted">{esc(str(item.get("at") or "")[:10]) or "—"}</td></tr>'
        for item in (_patents.get("queries") or []))
    _latest = "".join(
        f'<li>{esc(str(item.get("date") or "—"))[:10]} · '
        f'{_first_party_link("patent", item.get("patent_id") or "")} · '
        f'{esc((item.get("title") or "")[:80])}</li>'
        for item in (_patents.get("latest") or []))
    patent_html = (
        '<section class="card"><h2>专利</h2>'
        # `sample` is why this sentence can exist: 980 patents from 327 assignees is the whole of what we
        # hold, so a group at 0 is absent from 980 rather than patent-free.
        f'<p>我们持有 <b>{n(_held)}</b> 件专利（名称族合计，在库里 <b>{n(_sample)}</b> 件这个样本之内）。'
        + ('<b>这个是 0，意思是「不在这 980 件里」，不是「这家没有专利」。</b>' if _held == 0 and _sample else "")
        + '</p>'
        # Round 294. 「在这个样本之内」 says how big the sample is and nothing about what is in it - and what
        # is in it decides who can appear at all. Measured on the production store 2026-12-05:
        #
        #     980 patents, 327 assignees, patent_date 2005-08-25 .. 2026-09-09
        #     662 of 980 (**68%**) sit under an assignee whose NAME contains SPINE, ORTHO, SYNTHES,
        #       BIOMET or SOFAMOR - DePuy Spine 104, Sofamor Danek 120, Orthofix 81, Choice Spine 80,
        #       Orthopediatrics 80, Globus Medical 40 ...
        #     the six largest assignees alone are 498 of 980 (51%)
        #
        # So this is a **spine and orthopaedics sample**. A group at 0 is usually a group that does not sell
        # spine implants - 雅培 / 西门子医疗 / GE 医疗 are all 0 here and none of them competes in that
        # segment. Without the segment named, 「0 of 980」 reads as 「no patents」.
        + ('<p class="small muted">这 980 件不是全行业的随机样本，而是<b>脊柱与骨科</b>那一块：'
           '<b>662 件（68%）</b>的受让人名字里就带 <code>SPINE</code>、<code>ORTHO</code>、'
           '<code>SYNTHES</code>、<code>BIOMET</code> 或 <code>SOFAMOR</code>，最大的六个受让人'
           '（Biomet 120 · Sofamor Danek 120 · DePuy Spine 104 · Orthofix 81 · Choice Spine 80 · '
           'Orthopediatrics 80）就占了 <b>498 件（51%）</b>。所以这里的数回答的是'
           '「在这个领域有多少」，不是「这家有多少专利」——一个 0 通常意味着这家不做脊柱植入物，'
           '不意味着它没有专利。</p>' if _sample else "")
        + (f'<table class="grid"><thead><tr><th>检索名</th><th>源上自报</th><th>已落库</th>'
           f'<th>这个数是哪天为真的</th></tr></thead>'
           f'<tbody>{_denominators}</tbody></table>'
           if _denominators else "")
        # Round 334 (audit 2/20). **Three groups hold patents and show no table at all.** Measured 2026-12-05:
        # `PATENT_NAMES` is defined for three groups and empty for seven; of those seven, 捷迈邦美 holds **157**,
        # 史赛克 **20** and 百特 **19**. So the page printed 「我们持有 157 件专利」 and then nothing - no
        # denominator, no note, not even a dash. An absent table is worse than a zero in it, because a zero is a
        # number a reader can question and an absent table is silence.
        + (f'<p class="small muted">这张分组表这一页没有：这个集团的检索名还没有定义，'
           f'所以<b>「{n(_held)} 件」没有分母可对</b>。上一条的数按名称族在专利库里匹配，'
           f'它是真的，只是拆不开。这不是「抓了 0 条」。</p>'
           if _held and not _denominators else "")
        + (f'<p class="small muted">最近几件：</p><ul class="small">{_latest}</ul>' if _latest else "")
        # Round 334. The closing note only makes sense when there is a table to read it under; on the three groups
        # with no search names, the note above already explained the absence and this one would describe a table
        # that is not there.
        + ('<p class="small muted">源上自报是空的地方，是我们没拿到分母（源站对这个地址返回 503），'
           '不是它没报。<b>「— 未检索过」是这张表里从来没有过这个检索名的记录</b>——'
           '不是抓了 0 条。上面「持有」那一栏是另一个量：按名称族在专利库里匹配到的行，'
           '两者口径不同，不要相减。</p>' if _denominators else '')
        + '</section>')

    return layout(
        title=f"{label} · MedRadar", active="company",
        body=(breadcrumb
              + f'<h1>{esc(label)}</h1>'
              f'<p class="lede">{verdict}</p>'
              + (f'<p class="small muted">{esc(note)}</p>' if note else "")
              + _group_timeline_block(data)
              + _group_patent_block(data)
              + _group_clearance_block(data)
              # Round 703. **Three headings above this point repeat three below it.**
              #
              # Measured 2026-12-10 with `tools/read_page.py --heads` on `/company?q=Medtronic`, nine h2 in order:
              #
              #     近几年起始的试验 · 专利 · 批文与失效 · 法人（按器械数） · 批文与失效 · 专利 ·
              #     试验（按查询名） · 近几年起始的试验
              #
              # The same three names appear twice, once above this heading and once below, with nothing but
              # 「法人（按器械数）」 between them. A reader scrolling hits 「专利」 twice and concludes the page
              # rendered a section twice — or that one of them is stale. What actually changes is the **unit**:
              # above, the whole name family counted once (集团级); below, one legal entity at a time.
              #
              # Naming the split is cheaper and more honest than renaming six headings: it says the unit out loud
              # once, at the point where it changes, and leaves both halves' titles short.
              + '<section class="card"><h2>法人（按器械数）</h2>'
              '<p class="small muted"><b>这一节是两组内容的分界。</b>上面三节（近几年起始的试验、专利、批文与失效）'
              '按<b>整个名称族</b>合计一次；从这一节往下，同样的三个名字按<b>单个法人</b>分别给数——'
              '<b>标题相同、口径不同</b>，所以它们不是重复的两段，是同一件事在两种单位下的数。</p>'
              '<p class="small muted">FDA 按法人登记：每家各自报批、各自持有 DUNS。这里列的是<b>名称族</b>聚合，'
              '不是法定集团——相加出来的总数只在这张表的语境里成立。</p>'
              f'<table class="grid"><thead><tr><th>法人</th><th>器械</th><th>批文号</th><th>失效</th></tr></thead>'
              f'<tbody>{entity_rows}</tbody></table>'
              '</section>'
              + counts_html
              + patent_html
              + '<section class="card"><h2>试验（按查询名）</h2>'
              '<p class="small muted">试验的申办方写的是「Medtronic」这种名字，从不是「MEDTRONIC SOFAMOR DANEK, INC.」。'
              '所以试验只能按<b>检索时用的公司名</b>归组，不能按法人归组——按法人算，真正报器械的那几家会是 0，读起来像「没有研究」。</p>'
              # Round 292. The 54% is the number that makes the column above readable as a definition. Measured
              # 2026-12-05: 3,944 of 7,356 rows have a `lead_sponsor` that does not contain the query key,
              # because the register's search matches the sponsor field **and collaborators and intervention
              # names**. Saying so once, here, is what stops 「已抓试验」 being read as 「它自己发起的试验」.
              '<p class="small muted">检索命中不限于申办方：<b>7,356 行里 3,944 行（54%）的申办方并不含检索名</b>，'
              '命中的是合作方或器械名。所以「已抓试验」是<b>这个名字出现过的试验</b>，不是「它自己发起的研究」；'
              '样本里每一条都标了实际申办方，不属于它的会写明。</p>'
              + (f'<table class="grid"><thead><tr><th>查询名</th><th>已抓试验</th>'
                 f'<th>官方自报</th><th>完整度</th><th>样本试验（可点开）</th></tr></thead>'
                 f'<tbody>{query_rows}</tbody></table>'
                 if query_rows else no_query_note)
              + '</section>'
              + timeline_html
              # Round 278. The company's own investor-relations page - the only source on this page that is
              # not a government register, and the one the brief named. Each of the ten URLs was probed
              # rather than built from the company name: `investors.gehealthcare.com` and
              # `investors.baxter.com` do not resolve at all, so a constructed host would have shipped dead.
              # Measured 2026-12-05, eight return 200 and two (GE HealthCare 403, Stryker 429) resolve but
              # block a script - both fine in a browser, and the note says so instead of pretending.
              + (f'<p class="small muted">公司自己的一手材料：'
                 f'<a href="{esc(ir_url)}" rel="noopener noreferrer" target="_blank" '
                 f'title="在原始来源打开">投资者关系页 →</a>'
                 f'<span class="small"> {esc(str(data.get("ir_host") or ""))}</span>'
                 f'</p>' if ir_url else "")
              + _siblings
              + '<p class="small muted"><a href="/">← 回到查询</a></p>'))

def _ai_enrichment_note() -> str:
    """富化是否启用——必须出现在「数据覆盖」页上（ENG-256）。

    实测背景：这台机器没有本地 Qwen3-0.6B，`ai/worker.py` 报 `state: "unavailable"` 且拒绝下载。
    在 255 轮之前，8 万条观测因此被搬进一个没人消费的队列，而页面上**一个字都没有**——
    运营者只能读代码才知道富化没开。这条注释就是补上这句话。
    """
    try:
        from medradar.radar.ai.worker import default_model_path
        ready = default_model_path() is not None
    except Exception:
        ready = False
    if ready:
        return ""
    return ('<div class="gap"><b>AI 富化未启用：本机没有本地模型。</b> '
            '不会自动下载，也不会调用付费服务。情报发现与事件发布不受影响——'
            '观测记录会保留为已发布状态，不会进入无人处理的队列。'
            '如需启用，请联系站点管理员配置可用的本地模型目录。</div>')


def sources_page(*, meta: Mapping[str, Any], coverage: Mapping[str, Any] | None = None,
                 night: Mapping[str, Any] | None = None,
                 endpoints: Sequence[Mapping[str, Any]] | None = None,
                 inventory: Sequence[Mapping[str, Any]] | None = None,
                 build: Mapping[str, Any] | None = None,
                 tunnel: Mapping[str, Any] | None = None,
                 patent_pending: Mapping[str, Any] | None = None,
                 patent_attempts: Mapping[str, Any] | None = None,
                 matched_rows: Mapping[str, Any] | None = None) -> str:
    """What this deployment holds, how wide each set reaches, and what is still missing.

    Rewritten after the first audit found the page printing raw JSON, an empty source table, and a
    paper count that disagreed with the landing page by five - on the one page whose job is to state
    the truth about coverage.
    """
    data = coverage or {}
    datasets = data.get("datasets") or []
    shape = data.get("shape") or {}
    gaps = data.get("gaps") or []
    # The nightly steps all swallow their own failures, on purpose. This is where a reader can see that
    # "no new papers" meant "the step returned 503" rather than "nothing was published".
    night_block = _night_block(data.get("nightly") or {})
    # Round 86: a reader deserves to know that the link they were given expires. The rotation numbers were on /ops only.
    # The rows come from the same file /ops reads; the `tunnel` argument this page receives carries no rows, so asking it
    # produced the generic line ("address rotates") while the measured lifetime sat on disk.
    entry_note = _entry_note(_tunnel_rows())

    # The public address rotates, and during a reconnect the relay answers 502. Saying so here turns an
    # unexplained error into a known event with a timestamp.
    tunnel_state = dict(tunnel or {})
    # Two endpoints were live while the page showed one. Each is listed with the network it was verified from,
    # because "the site is up" means different things to a reader in Shanghai and a reader in Munich.
    extra_endpoints = [item for item in (endpoints or []) if item.get("available")]
    if tunnel_state.get("available"):
        rotations = int(tunnel_state.get("rotations") or 0)
        history_rows = "".join(
            f'<tr><td class="small">{esc(str(item.get("at") or ""))}</td>'
            f'<td class="small"><code>{esc(str(item.get("url") or ""))}</code></td></tr>'
            for item in (tunnel_state.get("history") or []))
        tunnel_block = (
            # Round 589. **Two pages disagreed about the front door, and the one readers open was the wrong one.**
            #
            # Measured 2026-12-09: `/ops` renders `_domain_block()` and says 「稳定地址：medradar.icu——已就绪」,
            # because `domain_state.json` carries `ready: true` with 80 and 443 listening. This page never read
            # that file, so it opened with 「当前地址：https://3ed9f601cf416a.app.lhr.life」 and two paragraphs
            # about how the relay rotates every twenty minutes. Both addresses answer, but measured over the same
            # minute the relay took **7.93 s** and the domain **0.052 s** — the page was handing the slow one to
            # the reader as the address, and burying the fast one behind a maintainer-only route.
            #
            # The domain block goes first and keeps its own 「稳定地址」 heading; the relay stays below it, because
            # it is a real fallback and the rotation numbers are still true for it.
            _domain_block()
            # Round 706. **Two consecutive `<h2>公网入口` on the same page.**
            #
            # Measured 2026-12-10 with `read_page.py --heads` on `/ops`: `_domain_block()` ends with a
            # `<h2>公网入口</h2>` (the address readers use), and this block opened with the same heading one line
            # later (the relay behind it). Read in order the page says 「公网入口」 twice with nothing between
            # them, which looks like a duplicated section — and the second one is the **fallback**, which is the
            # opposite of what the heading implies.
            + '<h3>隧道入口（备用）</h3>'
            f'<p class="small">当前地址：<code>{esc(str(tunnel_state.get("url")))}</code></p>'
            '<p class="muted small">隧道是<b>出站</b> ssh 连接（localhost.run 免费档），'
            '中继在自己的域名上终结 TLS 再转发到本机 8791。免费档会周期性换子域，'
            '换的瞬间中继对旧地址回 502——看起来像站点挂了，其实是在重连。'
            f'最近记录到 {n(rotations)} 次地址变更，下面是最新的几次；'
            '重连后自动恢复，不需要人工干预。</p>'
            + ("".join(
                f'<p class="small">另一条入口（<b>{esc(str(item.get("label")))}</b>）：'
                f'<code>{esc(str(item.get("url")))}</code> —— {esc(str(item.get("reach")))}；'
                f'{esc(str(item.get("note")))}</p>'
                for item in extra_endpoints if item.get("key") != "localhost_run"))
            + (f'<div class="card"><table><thead><tr><th>时间</th><th>新地址</th></tr></thead>'
               f'<tbody>{history_rows}</tbody></table></div>' if history_rows else
               '<p class="muted small">还没有记录到地址变更。</p>'))
    elif tunnel:
        tunnel_block = ('<h3>隧道入口（备用）</h3>'
                        + gap_note("public_url_absent"))
    else:
        tunnel_block = ""

    def row(label: str, value: Any, note: str = "") -> str:
        return (f'<tr><td>{esc(label)}</td><td class="num">{n(value)}</td>'
                f'<td class="muted small">{esc(note)}</td></tr>')

    def data_row(item: Mapping[str, Any]) -> str:
        # Sentences, joined with a space. Joining with ； produced "无法检索。；按发表日期：" - two
        # complete sentences with a semicolon between them, which reads as a typo.
        pieces = [str(item.get(k) or "").strip() for k in ("note", "beside", "years")]
        note = " ".join(piece for piece in pieces if piece)
        return row(str(item["label"]), item["count"], note)

    dataset_rows = "".join(data_row(item) for item in datasets)
    # The shape of each set matters more than its size: 348k records over how many codes, how many
    # models? A big table with narrow coverage is a small answer.
    shape_rows = "".join([
        # Two numbers, because they answer two questions: how many codes were checked, and how many
        # of those produced a record. Showing one under the other's label is how this page claimed
        # 838 of 5,229 forever.
        row("已检查的产品码", shape.get("failure_codes_checked"),
            f"其中 {n(shape.get('failure_codes_empty'))} 个查了没有可连接的失效记录" if
            shape.get("failure_codes_empty") else "扫过的都算，含空结果"),
        row("有失效记录的产品码", shape.get("failure_codes"), "注册表里的产品码见下方缺口"),
        row("失效记录涉及的型号", shape.get("failure_models"), "型号归一后去重"),
        row("失效记录涉及的品牌", shape.get("failure_brands"), ""),
        row("试验涉及的申办方", shape.get("trial_sponsors"), "按申办方名称去重"),
        row("专利涉及的受让人", shape.get("patent_assignees"), "只算申请人字段真实的记录"),
        row("产品码分类的专科数", shape.get("specialties"), ""),
        row("注册表里的产品码", shape.get("register_codes"), ""),
    ])
    windows_note = _code_windows_note(shape or {})
    gap_items = "".join(
        f'<li><b>{esc(item.get("title"))}</b>——{esc(item.get("detail"))}</li>' for item in gaps)

    sources = meta.get("sources") or []
    health = data.get("health") or {}
    health_rows = health.get("sources") or []

    _STATUS_ZH = {"OK": "正常", "WARN": "注意", "STALE": "数据滞后", "FAILED": "失败",
                  "BLOCKED_BY_ACCESS_POLICY": "已暂停（来源拒绝自动访问）", "DISABLED": "已停用"}

    def _status_chip(status: str) -> str:
        label = _STATUS_ZH.get(status, status)
        colour = {"OK": "var(--accent)", "WARN": "var(--warn)", "STALE": "var(--warn)"}.get(status, "var(--bad)")
        return f'<span style="color:{colour};font-weight:600">{esc(label)}</span>'

    def _reason_text(value: Any) -> str:
        """The failure reason, keeping the part that explains it.

        A flat 70-character cut removed exactly the sentence that made a failure diagnosable (measured
        2026-11-28: the body carried "Search service is temporarily unavailable"). The URL goes first,
        then the body is kept whole up to a longer limit.
        """
        text = str(value or "")
        if "| body:" in text:
            head, _, body = text.partition("| body:")
            text = f"{head.strip()} · {body.strip()}"
        return text[:160]

    def _watermark_cell(item: Mapping[str, Any]) -> str:
        """How current the data is, in the source's own clock.

        A failure counter only grows - it never resets until a run succeeds - so "1,143 次" reads as
        "broken right now" long after the endpoint has recovered (measured 2026-11-28: europepmc showed
        1,143 while the identical query answered 200 from this host). The watermark is the number that
        answers the reader's real question: how far has this source reached?
        """
        stamp = str(item.get("watermark") or "")[:10]
        if stamp:
            return f'<td class="num small">{esc(stamp)}</td>'
        return '<td class="num muted small">—</td>'

    from .source_health import failure_counter_label

    health_table = "".join(
        f'<tr><td>{esc(item.get("source_id"))}</td><td>{_status_chip(str(item.get("status")))}</td>'
        + ('<td class="num" title="连续失败次数（来自来源运行记录）">'
           + failure_counter_label(item))
        + (f'<span class="muted small"> 最近一次 {esc(str(item.get("last_failure_at"))[:16])}</span>'
           if item.get("last_failure_at") and int(item.get("consecutive_failures") or 0) else "")
        + f'</td>'
        f'<td class="num">{esc(str(item.get("hours_since_success") or "—")[:6])}</td>'
        f'<td>{esc(str(item.get("last_success") or "从未成功")[:19])}</td>'
        + _watermark_cell(item)
        + f'<td class="muted small">{esc(_failure_kind_text(item))}'
        + (f' · 按 Retry-After 延迟到 {esc(str(item.get("deferred_until"))[:19])} 再试'
           if item.get("deferred_until") else '')
        + (f' · {esc(_reason_text(item.get("reason")))}' if item.get("reason") else "")
        + '</td></tr>'
        for item in health_rows)
    # The banner is the whole point: a frozen graph that looks alive is the failure mode here.
    if health.get("stale"):
        banner = (f'<div class="gap" style="border-color:var(--bad)">'
                  f'<b>图谱数据已停止更新：最新观测在 {esc(str(health.get("stale_hours")))} 小时前。</b>'
                  f'科技地图与实时雷达展示的是历史快照，不是当前状态。'
                  f'下面「雷达源」一栏列出了每个源最后成功的时间与失败原因。</div>')
    elif health.get("available"):
        banner = ""
    else:
        banner = ('<div class="gap"><b>读不到雷达源状态。</b>'
                  f'台账打不开（{esc(str(health.get("reason") or "原因未记录"))}），'
                  f'所以无法判断图谱数据是否新鲜。</div>')
    health_block = (f'<div class="card"><p class="small muted">宽表可左右滑动/横向滚动查看全部列。</p>'
                    f'<div class="table-scroll" role="region" aria-label="雷达源健康表，可横向滚动" tabindex="0" '
                    f'style="max-width:100%;overflow-x:auto;overscroll-behavior-inline:contain">'
                    f'<table><thead><tr><th>源</th><th>状态</th>'
                    f'<th>连续失败</th><th>距上次成功(h)</th><th>最后成功</th><th>数据到</th><th>原因</th>'
                    f'</tr></thead><tbody>{health_table}</tbody></table></div></div>'
                    if health_table else gap_note("radar_health_unavailable"))

    source_rows = "".join(
        f'<tr><td>{esc(item.get("display_name") or item.get("source_id"))}</td>'
        f'<td>{esc(item.get("kind") or "")}</td>'
        f'<td class="num">{esc(item.get("cadence_hours") or "—")}</td>'
        f'<td>{"启用" if item.get("enabled") else "停用"}</td>'
        f'<td class="muted small">{esc(item.get("licence") or "—")}</td></tr>'
        for item in sources)
    # An empty table with headers and no rows looks like a rendering bug; say why instead - but only
    # when the health table above has not already listed the real sources.
    sources_block = (f'<div class="card"><table><thead><tr><th>来源</th><th>类型</th><th>周期(h)</th>'
                     f'<th>状态</th><th>许可</th></tr></thead><tbody>{source_rows}</tbody>'
                     f'</table></div>' if source_rows else
                     ("" if health_rows else gap_note("radar_sources_absent")))

    stamp = (f'<p class="small muted">库存计数更新于 {esc(str(data.get("updated_at"))[:16])}，'
             f'与首页同一份，所以两边不会互相矛盾。</p>'
             if data.get("updated_at") else
             ('<p class="small muted">库存计数读不出来（' + esc(str(data.get("counts_error") or "")[:70])
              + '），本次为实时统计——数字仍是对的，只是慢。</p>'
              if data.get("counts_error") else
              '<p class="small muted">库存计数还没有物化，本次为实时统计。</p>'))

    ops_link = ('<p class="small muted">维护者要的状态——物化表、页面自检、夜间任务、部署版本——'
                '都在 <a href="/ops">运维状态</a> 这一页，不占这里的版面。</p>')

    body = f"""
<h1>数据覆盖</h1>
<p class="lede">这个工具知道什么、不知道什么，以及每个"不知道"的原因。下面的数字读自库，
与首页用的是同一份物化计数。</p>
{_sources_verdict(data.get("shape") or {}, _bodyless_summary_counts() or {}, data.get("nightly") or {})}
{banner}
{_conclusion_block((data.get("shape") or {}).get("patent_lane") or {}, patent_pending, patent_attempts, matched_rows)}
{_clause_progress({**((data.get("shape") or {}).get("patent_lane") or {}),
                       "patent_assignees": (data.get("shape") or {}).get("patent_assignees")},
                      _bodyless_summary_counts())}
{entry_note}
{stamp}
{ops_link}
{_night_status_line(data.get("nightly") or {})}
<h2>各数据集规模</h2>
<p class="small muted">另外：语料里有一批「知道它存在、但拿不到正文」的记录——
数量、三类原因、以及其中多少条已经降级为摘要，都写在下面这一块里。</p>
{_bodyless_summary_block()}
<div class="card"><table><thead><tr><th>数据集</th><th>规模</th><th>说明</th></tr></thead>
<tbody>{dataset_rows}</tbody></table></div>
<h2>各数据集覆盖到的范围</h2>
<p class="muted small">规模大不等于覆盖全——34 万条失效记录只覆盖了部分产品码，
这个区别在结果页会以不同的缺口字样体现。</p>
<div class="card"><table><thead><tr><th>维度</th><th>数量</th><th>说明</th></tr></thead>
<tbody>{shape_rows}</tbody></table></div>
{_inventory_block(inventory or [])}
{_patent_lane_block((data.get("shape") or {}).get("patent_lane") or {})}
{_patent_pending_block(patent_pending)}
{_matched_rows_html(matched_rows)}
{_patent_attempts_html(patent_attempts, need_records=int(((data.get("shape") or {}).get("patent_lane") or {}).get("gap", {}).get("need_records") or 0))}
{windows_note}
<h2>还没做到的</h2>
<div class="card"><ul class="small">{gap_items}</ul></div>
{tunnel_block}
<h2>雷达源</h2>
<p class="muted small">每个源的最近一次成功、连续失败次数、<b>数据抓到哪一天</b>与失败原因。状态读自来源运行记录。
连续失败次数只增不减，直到有一次成功才归零——它说明"这个源最近不好用"，不等于"现在坏了"；
判断新鲜度看「数据到」那一列。</p>
{health_block}
{sources_block}
<h2>明确不做的事</h2>
<div class="card"><p class="muted small">
· 不把"没有数据"写成"没有"——两者在结果页用不同的字样，且都带原因。<br>
· 不猜测匹配：型号精确匹配与品牌族匹配分开标注。<br>
· 不冒充集团证据：子公司/集团的匹配会注明"集团级"。<br>
· 不编造规格：物理上不可能的数值直接丢弃并计数。<br>
· 不把"我们没抓"写成"它没有"：专利与失效都区分这两种情况。<br>
· 一个框怎么分流：论文编号（PMC…／8 位以内数字／DOI）进论文页；中文领域名与注册表里的英文领域名
进领域页；其余进器械查询（它会解析品牌、公司名与 DUNS）。判断只依据字符串形状，不代表内容一定存在。
<br>
· 对不可能靠重试成功的源不再反复打：openalex 需要凭据（401）、draeger 拒绝自动访问（403），
两者都已注明不可重试，调度器改为最多每 24 小时试一次，而不是每 5 分钟写一条失败。
</p></div>
"""
    body = _ai_enrichment_note() + body
    return layout(title="数据覆盖 · MedRadar", body=_crumbs([("首页", "/"), ("数据覆盖", "")]) + body + _source_output_block(night or {}), active="sources")


def _snapshot_age_line(snapshot_at: str) -> str:
    """When the map snapshot was written, and whether that is long enough to distrust it.

    The page answered from a file and never said how old it was: a nightly that stopped running would leave the
    map frozen at its last good state with nothing on screen to say so (audit 16, question 3 - /map was the one
    page never put through a breakage run, and its failure mode was not a broken table but a stale file).
    """
    if not snapshot_at:
        return ""
    phrase, stale = _age_phrase(snapshot_at)
    if not phrase:
        return ""
    mark = ('<b class="muted">已过期</b>——夜间任务可能没有在跑，' if stale else "")
    return (f'<p class="small muted">快照生成于 {esc(str(snapshot_at)[:16].replace("T", " "))}'
            f'（{esc(phrase)}）。{mark}页面数字来自这一次生成，不是每次请求重算。</p>')


_MAP_CONFIRM_ZH = {"CONFIRMED": "已确认（公司自报）", "TOPIC_RELATED": "主题相关（文本规则关联）", "CANDIDATE": "候选关联（待核实）"}
_MAP_SOURCE_ZH = {"openfda_maude": "FDA MAUDE 失效报告", "openfda_recall": "FDA 召回记录",
                  "openfda_device": "FDA 设备注册", "openalex": "OpenAlex 文献", "pubmed": "PubMed 文献",
                  "crossref": "Crossref 文献"}
_MAP_RECORD_ZH = {"regulatory_record": "监管记录", "publication": "研究论文", "document": "文档资料"}


def _map_label(mapping: Mapping[str, str], value: Any, fallback: str = "公开来源") -> str:
    code = str(value or "").strip()
    if not code:
        return ""
    if code in mapping:
        return mapping[code]
    if code.endswith("_official"):
        return "厂商官方资料"
    return fallback


def map_page(*, payload: Mapping[str, Any], snapshot_at: str = "") -> str:
    """The technology map, browsable: which company is working on which topic, and what says so.

    The API answers this as JSON with per-evidence nodes; a reader needs the opposite order - the
    topic first, then who is in it, then the citation they can open. Confirmation level is printed
    next to every claim because TOPIC_RELATED is a weaker statement than CONFIRMED and the two must
    not look alike.
    """
    topics = payload.get("topics") or []
    counts = payload.get("counts") or {}
    cards = []
    for topic in topics:
        companies = topic.get("companies") or []
        rows = []
        for company in companies:
            evidence = company.get("evidence") or []
            cites = "".join(
                f'<li><a href="{esc(item.get("source_url") or "#")}" rel="noopener" target="_blank">'
                f'{esc((item.get("title") or "（无标题）")[:96])}</a>'
                f'<span class="muted small"> · {esc(_map_label(_MAP_SOURCE_ZH, item.get("source")))}'
                f' · {esc(_map_label(_MAP_CONFIRM_ZH, item.get("confirmation"), "其他关联"))}</span></li>'
                for item in evidence[:2])
            rows.append(
                f'<tr><td class="nw"><a href="/device?query={esc(company.get("display_name") or "")}">'
                f'{esc(company.get("label_zh") or company.get("display_name"))}</a></td>'
                f'<td class="num">{n(company.get("evidence_total"))}</td>'
                f'<td><ul style="margin:0;padding-left:18px">{cites or "<li class=muted>暂无公开证据</li>"}</ul></td></tr>')
        codes = "".join(_chip(f"产品码 {c}") for c in (topic.get("product_codes") or [])[:6])
        cards.append(f"""
<div class="card">
  <h4><a href="/topic?id={esc(topic.get("topic_id") or "")}">{esc(topic.get("label_zh") or topic.get("label_en"))}</a>
      <span class="muted small">· {esc(topic.get("label_en") or "")}</span></h4>
  <p class="muted small">{esc(topic.get("description") or "")}</p>
  <div class="chips">{codes}</div>
  <table style="margin-top:10px"><thead><tr><th>公司</th><th>证据</th><th>最近的公开出处</th></tr></thead>
  <tbody>{''.join(rows) or '<tr><td colspan=3 class=muted>这个主题下还没有证据</td></tr>'}</tbody></table>
</div>""")

    # The picture is drawn from this payload alone. Asking the graph a second time for the same
    # numbers would let the drawing disagree with the sentence above it, which is the defect the
    # product exists to avoid - so an empty payload draws nothing rather than a half-filled map.
    diagram = render_technology_map(topics, payload.get("topic_links"))
    picture = (f'<div class="tech-map-wrap">{diagram}</div>'
               f'<p class="small muted">图的读法：圆面积按「引用该主题的不同记录数」画，'
               f'线粗是两个主题的共现次数，颜色是技术族。'
               f'每个主题都能点进去看出处；这张图不排序公司、不画趋势。</p>') if diagram else ""
    # Round 344 (audit 13/20). **The page told the reader not to confuse TOPIC_RELATED with CONFIRMED, then
    # showed only TOPIC_RELATED.** Measured on `data/radar/map_page.json` 2026-12-06: 135 evidence rows across 48
    # company-topic entries, **every one of them TOPIC_RELATED** - not a display bug, a real absence. Exactly **1**
    # of those 48 carries a reported capability (`Philips` / `ai_clinical_decision_support`, caps = 1), so 1 of 16
    # topics has anything that could be CONFIRMED.
    #
    # The graph behind it holds **57,490 CONFIRMED edges of 144,498 (39.8%)**, so the distinction is real and this
    # page simply has none of the strong kind to show. `classify.py` explains why: 「hit on a regulatory record
    # stays TOPIC_RELATED: a clearance is not an algorithm」. That is a good rule, it is nowhere on the page, and
    # its absence left the warning abstract - a reader is told two things differ without being told that only one
    # of them is here.
    _caps = sum(int(item.get("reported_capabilities_total") or 0)
                for topic in topics for item in (topic.get("companies") or []))
    _entries = sum(len(topic.get("companies") or []) for topic in topics)
    _with_caps = sum(1 for topic in topics for item in (topic.get("companies") or [])
                     if int(item.get("reported_capabilities_total") or 0) > 0)
    # Round 554b. **Same sentence, same facts, 118px to ~60px.**
    #
    # `ux-audit.mjs` after the fold still measured `/map firstContent = 969` against a 900px limit, and the two blocks
    # left above the map are both warnings that must stay visible: the snapshot is three days old, and this one says
    # what the confidence labels mean. Neither can move into a disclosure — a reader who skips them reads
    # `TOPIC_RELATED` as if it were verified.
    #
    # What can change is how many lines they take. The old text repeated 「CONFIRMED」 three times and spent a clause
    # explaining why a clearance mentioning a topic is not evidence of the capability; the same three facts fit in
    # two sentences. No number and no caveat is removed.
    # 2026-12-14：两个确认级别在这页只印英文（CONFIRMED / TOPIC_RELATED）。中文标签补上，原文保留
    # —— 导出里用的是同一个代码。
    _confirmation_note = (
        f'<p class="small muted"><b>这一页现在还没有一条「已确认（公司自报）」证据。</b>'
        f'{n(_entries)} 个条目里，只有 {n(_with_caps)} 家报了 {n(_caps)} 项<b>公司自报能力</b>——'
        f'只有那一种能走到「已确认（公司自报）」。其余是「主题相关（文本规则关联）」：'
        f'批文里出现这个主题的词，不等于这台设备有这个能力。'
        f'要让这里出现「已确认（公司自报）」，需要公司自己声称，不是多抓批文。</p>'
        if _entries else "")



    # Round 554. **The fourth page with the same shape, found this time by a tool rather than by looking.**
    #
    # `tools/ux-audit.mjs` at 390x844 reported `/map firstContent = 1154` — the first topic row sat **310px below the
    # fold** — with 635 characters of prose above it. The breakdown: crumbs 19 + h1 29 + snapshot age 58 + export links
    # 39 + verdict **145** + the no-CONFIRMED note 118 + time semantics 58, then 434px of the map container's own
    # heading before the first row.
    #
    # Two of those are warnings a reader must act on and stay exactly where they are: the snapshot is three days old,
    # and 「这一页现在一条 CONFIRMED 都没有」 says what the confidence labels mean. The other two — the counts and the
    # time-semantics statement — are about the page rather than about the industry, so they fold, with the counts kept
    # on one line outside because they are the fastest way to know the size of the thing.
    from . import daily as _daily

    _map_line = (f'<p class="dayline"><b>{n(len(topics))}</b> 个技术主题 · '
                 f'<b>{n(counts.get("nodes"))}</b> 个图谱节点 · '
                 f'<b>{n(counts.get("edges"))}</b> 条关联</p>')
    _map_notes = (
        '<p class="verdict">这份地图有 '
        f'<b>{n(len(topics))} 个技术主题</b>、<b>{n(counts.get("nodes"))} 个图谱节点</b>、'
        f'<b>{n(counts.get("edges"))} 条关联</b>；每一条"某公司在做某主题"都挂着出处，可以点开核对。'
        '标着「主题相关（文本规则关联）」的是<b>按文本规则关联</b>的，比「已确认（公司自报）」弱——'
        '不要把两者当成一件事。</p>'
        + '<p class="small muted">导出：'
          '<a href="/download?kind=map&format=md">Markdown</a>'
          ' · <a href="/download?kind=map&format=csv">CSV</a>'
          ' · <a href="/download?kind=map&format=json">JSON</a>'
          ' —— 每一条都带确认级别，可以直接发给同事核对。</p>'
        + f'<p class="small muted">时间语义：{esc((payload.get("time_semantics") or {}).get("statement_zh") or "")}</p>'
    )

    body = f"""
<h1>科技地图：谁在做哪一块</h1>
{_snapshot_age_line(snapshot_at)}
{_map_line}
{_confirmation_note}
<div class="reading">{_daily._editor_notes(_map_notes)}</div>
{picture}
{''.join(cards) or gap_note("no_topic_evidence")}
"""
    # Round 90: 「›」 appeared 0 times on /map. The page already states its snapshot time, its confidence levels and its time semantics; the one thing
    # missing was a way back up.
    return layout(title="科技地图 · MedRadar",
                  body=_crumbs([("首页", "/"), ("科技地图", "")]) + body, active="map")


def topic_page(*, payload: Mapping[str, Any], topic_id: str,
               data: Mapping[str, Any] | None = None) -> str:
    """One technology topic, with every company in it and the citations behind each claim.

    The topic page answered "who is in this space" and stopped there. A reader looking at a technology
    direction also wants to know what is being published about it, so the page now carries the papers
    whose indexed terms match the topic's own words - a lead, labelled as one.
    """
    data = data or {}
    topics = payload.get("topics") or []
    topic = next((t for t in topics if str(t.get("topic_id")) == topic_id), None)
    if topic is None:
        return layout(
            title="科技地图 · MedRadar",
            body=(f'<h1>没有这个技术主题：{esc(topic_id)}</h1>'
                  + gap_note("no_topic_evidence")
                  + '<p class="small muted"><a href="/map">← 回到科技地图</a></p>'),
            active="map")

    blocks = []
    for company in (topic.get("companies") or []):
        evidence = company.get("evidence") or []
        items = "".join(
            f'<li><a href="{esc(item.get("source_url") or "#")}" rel="noopener" target="_blank">'
            f'{esc((item.get("title") or "（无标题）")[:110])}</a>'
            f'<div class="muted small">{esc(_map_label(_MAP_SOURCE_ZH, item.get("source")))}'
            f' · {esc(_map_label(_MAP_CONFIRM_ZH, item.get("confirmation"), "其他关联"))}'
            f' · {esc(_map_label(_MAP_RECORD_ZH, item.get("record_type"), "资料"))}'
            f'{(" · " + esc(str(item.get("valid_from"))[:10])) if item.get("valid_from") else ""}'
            f"</div></li>"
            for item in evidence)
        total = company.get("evidence_total")
        shown = len(evidence)
        note = ("" if total is None or shown >= int(total)
                else f'<p class="muted small">显示 {shown} / 共 {n(total)} 条，'
                     f'其余在实时雷达里按需展开。</p>')
        name = company.get("display_name") or ""
        blocks.append(f"""
<div class="card">
  <h4><a href="/company?q={esc(quote(name))}">{esc(company.get("label_zh") or name)}</a>
      <span class="muted small">· 共 {n(total)} 条证据</span></h4>
  <ul style="margin:8px 0 0;padding-left:18px">{items or "<li class=muted>暂无公开证据</li>"}</ul>
  {note}
</div>""")

    papers = data.get("papers") or []
    terms = data.get("terms") or []
    if papers:
        rows = "".join(
            f'<tr><td class="muted small">{esc(str(item.get("published_at") or ""))}</td>'
            f'<td><a href="/paper?id={esc(str(item.get("paper_id")))}">'
            f'{esc(str(item.get("title") or "")[:100])}</a>'
            f'<div class="muted small">{esc(str(item.get("journal") or "")[:70])}</div></td></tr>'
            for item in papers)
        literature_block = (
            '<h2>这个方向最近发表的</h2>'
            f'<p class="muted small">用这个主题自己的词（{esc("、".join(terms[:6]))}）'
            f'在已归档论文里检索，命中的最新 {n(len(papers))} 篇。'
            '命中只说明论文里出现了这些词，<b>不等于</b>这篇论文研究的是这个主题。</p>'
            f'<div class="card"><table><thead><tr><th>发表日期</th><th>标题</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
    elif terms:
        # Terms existed but nothing matched. Measured on the live map: 3 of 16 topics have hits, so this
        # is the common case and it has to explain itself - a missing block is indistinguishable from a
        # feature that was never built.
        literature_block = (
            '<h2>这个方向最近发表的</h2>'
            f'<p class="muted small">用这个主题自己的词（{esc("、".join(terms[:6]))}）检索已归档论文，'
            '没有命中。语料是器械注册相关的开放全文，监护与软件类主题覆盖得少；'
            '<b>没有命中不等于没有研究</b>。</p>')
    elif "terms" in data:
        literature_block = (
            '<h2>这个方向最近发表的</h2>'
            '<p class="muted small">这个主题的词在论文语料里都太常见（属于通用词），'
            '无法用它们定位具体论文。</p>')
    else:
        # Nothing was computed. Saying "the words are too common" here would be an invented reason -
        # the reader would be told why, and the why would be false.
        literature_block = ""

    body = f"""
<p class="small muted"><a href="/map">← 科技地图</a></p>
<h1>{esc(topic.get("label_zh") or topic.get("label_en"))}</h1>
<p class="lede">{esc(topic.get("label_en") or "")}</p>
<p class="muted">{esc(topic.get("description") or "")}</p>
<div class="chips">{''.join(_chip(f"产品码 {c}") for c in (topic.get("product_codes") or [])[:8])}</div>
<h2>谁在这块</h2>
<p class="muted small">每条都挂着公开出处，可直接点开核对。
「主题相关（文本规则关联）」是按文本规则关联的，比「已确认（公司自报）」弱。</p>
{''.join(blocks) or gap_note("no_topic_evidence")}
{literature_block}
"""
    return layout(title=f"{topic.get('label_zh') or topic_id} · MedRadar", body=body, active="map")


#: Below this many papers in the recent window, a rising term is noise rather than a direction. The field
#: page already says so in its own block; the one-line versions must say it too, because they are where the
#: number appears without the block around it. Measured 2026-11-28: Orthopedic has 40 recent papers and its
#: top term is "centrifuge 3/40" - which then appeared as the headline on every Orthopedic company page.
from .paper_passes import TREND_MIN_PAPERS as _TREND_MIN_PAPERS  # noqa: E402 - module constant reused
from .text_utils import esc, n  # noqa: F401 - re-export：外部按旧路径导入仍然可用

TREND_SMALL_WINDOW = _TREND_MIN_PAPERS  # one source: paper_passes.TREND_MIN_PAPERS

#: A field needs at least this many recent papers before its top term is quoted in the cross-field list.
#:
#: Not a second constant: it *is* `paper_passes.TREND_MIN_PAPERS`, the threshold `trend_rank` and the trend sort
#: already use. Two numbers that happen to be 60 would drift apart the day one of them changed, and the block
#: would then rank fields that the field page refuses to rank.
RISING_MIN_RECENT = _TREND_MIN_PAPERS

# `/sources` is a read-only coverage report (cold ~3.4 s, warm ~2 ms).  The live warm timer is
# OnUnitActiveSec=9min with AccuracySec=2min, so its next refresh can be ~11min away and only reaches
# both workers after the outside probe that releases it.  A 420 s TTL expired before that next warm
# on 2027-01-02 03:06 and the probe paid a 3.1 s render.  Keep this page and the ops base below for the
# full cadence with margin; dynamic outside readings on /ops are still injected fresh on every request.
SOURCES_PAGE_TTL = 900.0
#: How long a rendered page is reused. Every page uses the scheduler's own cycle, because no answer can change
#: between two cycles - audit 13 counted the same 300.0 written at nine call sites, which is the audit-12 defect
#: (a policy value typed many times) one round later.
PAGE_TTL = 300.0
# Daily briefs change at most a few times a day and are large to render (cold 1-4 s measured);
# cache them longer while the cache key carries the brief file mtime stamp (new/changed brief => new key).
DAILY_PAGE_TTL = 1800.0

#: Round 449. Set inside create_app; the start-up warm-up calls them so the masthead cache is not empty
#: when the first reader arrives.
_store_for_warmup = None
_counts_for_warmup = None

#: Round 445. How long a clean masthead reading is reused. See `_counts`: the `papers` query alone is 2.07 s over
#: 1,786,476 rows behind a covering index, and the first request after a restart paid 6.57 s for it.
_COUNTS_TTL = 600.0
_COUNTS_CACHE: tuple[float, dict[str, int]] | None = None


def _newest_brief_stamp() -> str:
    """Identity of the newest brief on disk, for cache keys that must notice a new one at once.

    Round 431. A time-based TTL says "this render is fresh enough for five minutes"; it cannot say "the content
    behind it changed". Measured 2026-12-08: the daily wrote `2026-12-08.json` at 07:04:24 and the homepage still
    reported 「2026-12-08 这一天的简报还没有生成」 at 07:05:43, because `"home"` was cached for 300 s regardless.

    Returns the newest brief's `(name, mtime)` as a short string, or `"none"` when there is no brief at all - the
    empty case must be its own key, not a shared one, or the first brief ever written would be invisible.
    """
    try:
        from . import daily as _daily

        dates = _daily.available_dates()
        if not dates:
            return "none"
        path = _daily.daily_dir() / f"{dates[0]}.json"
        return f"{dates[0]}:{int(path.stat().st_mtime)}"
    except Exception:  # noqa: BLE001 - an unreadable directory means no key, and no key means no cache hit
        return "none"




def _daily_brief_stamp(date: str | None = None) -> str:
    """mtime identity for one daily brief (or the newest brief when date is empty/latest).

    Used in /daily cache keys so a newly written or rewritten brief is visible at once,
    while an unchanged brief can stay cached longer than the generic PAGE_TTL.
    """
    try:
        from . import daily as _daily

        if date and date != "latest":
            path = _daily.daily_dir() / f"{date}.json"
            if not path.is_file():
                return f"{date}:missing"
            return f"{date}:{int(path.stat().st_mtime)}"
        return _newest_brief_stamp()
    except Exception:  # noqa: BLE001 - unreadable daily dir means no reusable key
        return "none"


def _trend_text(trend: Mapping[str, Any]) -> str:
    """The share, the multiple, the date and - when the window is small - the warning. One implementation.

    The device page, the company page and the export all render the same row; three copies of this sentence is
    how two pages end up disagreeing about one number.
    """
    term = str(trend.get("term") or "")
    if not term:
        return ""
    recent = int(trend.get("recent") or 0)
    total = int(trend.get("recent_total") or 0)
    share = f'{recent}/{total} 篇' if total else f'{recent} 篇'
    lift = trend.get("lift")
    stamp = str(trend.get("computed_at") or "未知")
    text = (f'<a href="/area?name={esc(str(trend.get("specialty") or ""))}">{esc(term)}</a>'
            f'<span class="muted small"> {esc(share)} · {esc(str(lift))}× · 算于 {esc(stamp)}')
    if total and total < TREND_SMALL_WINDOW:
        text += f' · <b>样本偏小</b>（该领域近 90 天只有 {total} 篇，倍数容易被个别论文拉高）'
    return text + ' · 词频不是技术判断</span>'


def _age_phrase(stamp: str, *, now: str | None = None) -> tuple[str, bool]:
    """How long ago a materialised table was rebuilt, and whether that is long enough to call stale.

    A timestamp alone does not tell a reader whether it is fine or two days old - and a nightly step that has
    been failing silently shows up here first. The threshold is 48 h: the nightly runs every 24, so missing one
    night is normal after a deploy, two is a signal.
    """
    from datetime import datetime, timezone

    text = str(stamp or "").strip()
    if not text:
        return "", False
    moment: datetime | None = None
    for pattern in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            moment = datetime.strptime(text[:len("2026-11-28T09:28:00")], pattern)
            break
        except ValueError:
            # Exception as control flow: the first patterns are expected to fail on a date-only stamp. Not
            # counted - the counter's first live run reported 4 "swallowed" errors here for a code path that
            # works, which is what naive exception counting gets you.
            continue
    if moment is None:
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as error:
            quiet.note("_age_phrase@1289", error)
            return "", False
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    reference = datetime.fromisoformat(now) if now else datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    seconds = (reference - moment).total_seconds()
    if seconds < 0:
        return "刚刚", False
    minutes = seconds / 60
    if minutes < 90:
        return f"{int(minutes)} 分钟前", False
    hours = minutes / 60
    if hours < 48:
        return f"{int(hours)} 小时前", False
    return f"{int(hours // 24)} 天前", True


def _stale_mark(stamp: Any) -> str:
    """Say when the numbers on this page have run past two nights.

    Measured 2026-11-29: `specialty_stats` was three days old, because no nightly step rebuilt it - the page
    printed the timestamp and nothing else, which reads as "recent enough".
    """
    phrase, stale = _age_phrase(str(stamp or ""))
    if not phrase:
        return ""
    return (f'<b style="color:var(--{"bad" if stale else "muted"})">'
            f'{" · 已过期（" + esc(phrase) + "）" if stale else "（" + esc(phrase) + "）"}</b>')


def _age_cell(stamp: Any) -> str:
    """The age beside the timestamp, marked when it has run past two nights."""
    phrase, stale = _age_phrase(str(stamp or ""))
    if not phrase:
        return ""
    return (f'<br><span class="small" style="color:var(--{"bad" if stale else "muted"})">'
            f'{"已过期 · " if stale else ""}{esc(phrase)}</span>')


def _first_party_url(kind: str, identifier: str) -> str:
    """Where a first-hand record actually lives, for the identifiers this project holds.

    Round 201, measured on the box 2026-12-05. `/company?q=medtronic` answered 200 with 19,117 bytes
    and real numbers - 14 legal entities, 98,258 devices, 1,764 trials, 270 approval numbers, 178
    patents - and **zero external links**. Every `href` on the page was site navigation, and the
    identifier columns (`K…`, `P…`, `NCT…`, patent ids) were rendered as plain text. The page footer
    says 「每条结论都标了出处」, which was true of the bar for `_degraded_source_url` and false of
    everything else.

    Four shapes, and one of them is not like the others: **a PMA number is not one record.** Measured
    through openFDA 2026-12-05, `pma_number:"P790017"` returns **87** results - the number identifies
    an approval the FDA keeps amending. So the link goes to the number's page, where every supplement
    is listed, and the text around it should not imply "one approval". A 510(k) number, by contrast,
    is unique: `k_number:"K203456"` returns 1.

    Returns "" for anything unrecognised, so a caller can fall back to plain text rather than emit
    `href="#"` - a link that goes nowhere is worse than no link, because it looks checked.
    """
    text = str(identifier or "").strip()
    if not text:
        return ""
    upper = text.upper()
    if kind == "trial" and upper.startswith("NCT") and upper[3:].isdigit():
        return "https://clinicaltrials.gov/study/" + upper
    if kind == "patent":
        # Google Patents is the readable copy for both US and foreign grants; measured 503 against
        # this host on 2026-12-05 (rate limiting, not a wrong URL), so it is linked and not probed.
        return "https://patents.google.com/patent/" + text
    # Round 316. `PMC\d{6,9}` - **the same bound the audit uses**, so the two cannot drift apart. The first
    # version accepted any digit count and happily built a URL for `PMC1`, which is not an id; a linker looser
    # than the guard that checks it is how a page ends up with links to pages that do not exist.
    if kind == "pmcid" and upper.startswith("PMC") and upper[3:].isdigit() and 6 <= len(upper[3:]) <= 9:
        # Round 316. The seventh shape, and the one round 315's audit found unguarded: `/preprints` links
        # seventy PMC ids (from elsewhere) while `/company?q=abbott` printed five as plain text and
        # `/device?query=K213506` two more - on the deployed side *and* on the branch.
        #
        # Measured on the box 2026-12-05: `pmc.ncbi.nlm.nih.gov/articles/PMC10356446/` answers **200** and
        # redirects to itself over `:443`; the body is a reCAPTCHA interstitial from this host, so the page
        # cannot be read here. Same position as `patents.google.com` (503) and `accessdata.fda.gov` (anti-bot
        # countdown) - **the right page for a person, unprobeable for a bot.** NCBI's own `/pmc/articles/PMC…`
        # form redirects to this host, so the canonical one is used directly.
        return "https://pmc.ncbi.nlm.nih.gov/articles/" + upper + "/"
    if kind == "doi":
        # A DOI is already the canonical identifier; `doi.org` is its resolver. Measured 2026-12-05:
        # `doi.org/10.1155/2021/2192913` redirected to `hindawi.com/journals/jhe/2021/2192913/` before the
        # publisher answered 403 to this host - resolution works, the publisher blocks the bot.
        #
        # Prefer `pmcid` where both exist: a PMC id points at open full text, a DOI at whatever the publisher
        # allows.
        return "https://doi.org/" + text
    if kind == "pma" and upper[:1] in ("P", "N") and upper[1:].isdigit():
        return ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=" + upper)
    if kind == "clearance" and upper.startswith("K") and upper[1:].isdigit():
        return ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=" + upper)
    if kind == "product_code" and upper.isalpha() and len(upper) == 3:
        # Round 229. A product code's definition, class and regulation live in FDA's classification
        # database - measured through openFDA 2026-12-05: NGY is "Cannula, Trocar, Ophthalmic" class 1,
        # FPA is "Set, Administration, Intravascular" class 2.
        #
        # **Exactly three letters, measured rather than assumed**: `product_code_class` holds 5,181
        # codes, every one of them 3 characters, none containing a digit. A looser rule (`2 <= len <= 5`)
        # looked reasonable and would have turned two-letter strings on a device page into links to a
        # classification page that has nothing to do with them.
        #
        # The accessdata page answers this host with its anti-bot countdown (400), like the PMA and
        # 510(k) pages - it is the right page for a person, which is who the link is for.
        return ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPCD/classification.cfm?ID="
                + upper)
    if kind == "udi_di" and upper.isalnum() and 10 <= len(upper) <= 20:
        # Round 231. AccessGUDID answers one DI at a time and is readable by a person - measured
        # 2026-12-05, `/devices/07615208305968` returned 200 and 50 KB titled
        # "AccessGUDID - DEVICE: Resin Teeth / DCL / PE (07615208305968)".
        #
        # **The bound is loose, and safe only because of where it is called.** Measured on the register:
        # 5,258,159 DIs, of which 4,724,332 are 14 characters (GS1) - but 10 to 17 all occur, and
        # **609,156 of them, 11.6%, contain a non-digit** because HIBCC and ICCBBA issue alphanumeric
        # DIs. A `len == 14 and isdigit()` rule would silently skip one DI in nine. A shape this loose
        # must never be applied to arbitrary text, so this branch exists for the one call site that
        # already knows the string is a DI, and the caller carries that responsibility.
        return "https://accessgudid.nlm.nih.gov/devices/" + upper
    if kind == "mdr" and upper.isdigit():
        # Round 276. The fifth shape, and the one that does not exist in our data yet. Measured 2026-12-05:
        # openFDA's `device/event.json` returns `mdr_report_key` and `report_number` (`'10'` for the first
        # record), and MAUDE's detail page keys on that number - but **neither `maude_failure_index` nor
        # `maude_code_scope` holds a report key**: their columns are
        # `product_code, model_norm, brand_norm, event_type, date_received` and
        # `company_key, codes, events, by_event, swept_codes, computed_at`. So the page can count a
        # company's failure events and cannot open one, and that is a gap in our harvest rather than a
        # property of the source.
        #
        # This branch exists so the fix has somewhere to land: when a harvest keeps the key, the sample
        # renders itself. It is `isdigit()` because MAUDE's key is numeric - a report *number* like
        # `MW5001234` is a different field and would need its own search, not this URL.
        return ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?mdrfoi__id="
                + upper)
    return ""


def _paper_link(identifier: str) -> str:
    """A paper id as a link when it is a PMC id or a DOI, plain text otherwise.

    Papers reach these tables through `paper_term` and `paper_meta`, whose keys are sometimes a DOI and
    sometimes a cache key like `biorxiv_10.64898_2026.11.05.764175`. `_degraded_source_url` already
    resolves both shapes plus PMC ids; a key it does not recognise stays text rather than becoming a
    dead link.
    """
    label = esc(str(identifier or ""))
    url = _degraded_source_url(str(identifier or ""))
    if not url:
        return label
    return (f'<a href="{esc(url)}" rel="noopener noreferrer" target="_blank"'
            f' title="在原始来源打开">{label}</a>')


def _first_party_link(kind: str, identifier: str, *, extra: str = "") -> str:
    """The identifier as a link to its source, or as plain text when the shape is unknown."""
    label = esc(str(identifier or ""))
    url = _first_party_url(kind, identifier)
    if not url:
        return label
    return (f'<a href="{esc(url)}" rel="noopener noreferrer" target="_blank"'
            f' title="在原始来源打开">{label}</a>{extra}')


def _degraded_source_url(identifier: str) -> str:
    """Where a downgraded record's identifier actually points. Empty when the shape is unknown.

    Round 191. Audit 34 left one item open: the 333 listed records carry no titles, because they are **the records the index does not hold** -
    measured, 0 of 333 cache keys appear in `paper_meta` or `paper_term` (the cache keys are preprint DOIs like
    `biorxiv_10.64898_2026.11.05.764175`, the index holds `PMC…`). So a title cannot be joined, but the identifier itself is resolvable, and a
    list of dead strings is much less useful than a list of links.
    """
    text = str(identifier or "").strip()
    if not text:
        return ""
    # Round 316. **One owner for the PMC shape.** This function has resolved `PMC…` since round 191, and round
    # 316 added the same shape to `_first_party_url`. Measured: this one had no length bound and would build a
    # URL for `PMC1`, while the new one required 6-9 digits to match the audit's `PMC\d{6,9}`. Two definitions
    # of one thing drift (round 262), so the bound lives in one place and this one delegates.
    pmcid = _first_party_url("pmcid", text)
    if pmcid:
        return pmcid
    # `<server>_<doi with '/' written as '_'>` - only the first underscore after the server is the DOI slash.
    for server in ("biorxiv", "medrxiv"):
        prefix = server + "_"
        if text.lower().startswith(prefix):
            return _first_party_url("doi", text[len(prefix):].replace("_", "/", 1))
    if text.startswith("10."):
        return _first_party_url("doi", text.replace("_", "/", 1))
    return ""


def _degraded_index_block(*, per_group: int = 40) -> str:
    """Every record we hold only as a downgraded text, grouped by level, each one a link.

    Round 186. `/preprints` reported the split as five numbers (333 picked up, 215 abstracts, 118 excerpts, 18 notices, 0 absent) and never listed
    a single record, so 「哪些是节选、哪些是摘要」 was a claim about a set the reader could not inspect. The cache holds 333 entries with `level`,
    `source`, `chars` and `fetched_at`; listing them costs one JSON read.

    Each group states how many it holds and how many are shown - a truncated list that says nothing about the cut is the shape this project keeps
    having to fix.
    """
    try:
        from .paper_abstract import default_radar_dir, load

        cache = load(default_radar_dir())
    except Exception:  # noqa: BLE001 - no cache, no block
        return ""
    if not cache:
        return ""
    groups: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for identifier, entry in cache.items():
        level = str((entry or {}).get("level") or "层级未标注")
        groups.setdefault(level, []).append((str(identifier), entry or {}))
    if not groups:
        return ""
    blocks = []
    for level, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        items.sort(key=lambda pair: str(pair[1].get("fetched_at") or ""), reverse=True)
        visible = items[:per_group]          # a slice; every count below names the total separately
        body = "".join(
            f'<tr><td><a href="/paper?id={esc(identifier)}">{esc(identifier[:56])}</a>'
            + (f' <a class="small muted" href="{esc(_degraded_source_url(identifier))}"'
               ' rel="noreferrer noopener" target="_blank">出处 ↗</a>'
               if _degraded_source_url(identifier) else '') + '</td>'
            # Round 104: 字数是抓取时测出来的，重抓即变——按标记跳过，而不是靠句子正则追。
            f'<td class="num" data-census="derived">{n(int((entry or {}).get("chars") or 0))}</td>'
            f'<td class="small muted">{esc(str((entry or {}).get("source") or ""))}</td>'
            f'<td class="small muted">{esc(str((entry or {}).get("fetched_at") or "")[:10])}</td></tr>'
            for identifier, entry in visible)
        cut = ('' if len(items) <= per_group else
               f'<p class="small muted">这一级共 {n(len(items))} 条，上面列的是最近取的 {n(len(visible))} 条——'
               '按取用时间倒序，不是全部。</p>')
        blocks.append(
            f'<h3>{esc(level)} · {n(len(items))} 条</h3>'
            '<div class="card"><table><thead><tr><th>编号</th><th>字数</th><th>来源</th><th>取用日期</th>'
            f'</tr></thead><tbody>{body}</tbody></table></div>{cut}')
    return ('<h2 id="degraded-index">按层级逐条看：这 333 条到底是什么</h2>'
            '<p class="small muted">上面是数，这里是名单。点编号进单篇，那一页会先说明它是哪一级；'
            '「出处 ↗」直接打开源方页面（PMC 文章页或 DOI 解析）。</p>'
            '<p class="small muted">为什么没有标题：这 333 条正是<b>索引里没有收录的那些</b>，'
            '索引里没有它们的条目，所以也 join 不到标题——实测 333 个编号在论文索引里 0 个能对上。'
            '编号是源方自己的写法（<code>PMC…</code> 或预印本的 DOI 变形），照它去源站查，标题就在那里。</p>'
            '<p class="small muted">可达性实测（2026-12-02）：PMC 直链返回 200；DOI 解析在本机返回 403——'
            '那是预印本服务器挡脚本抓取，用浏览器打开通常正常。链接照原样给出，不代抓、不缓存。</p>'
            + "".join(blocks))


def _trial_attribution_line(store: Any) -> str:
    """How many stored studies cannot be attributed to a company, and why.

    Round 196. `GENERIC_QUERY_KEYS` lists the search terms that are not company names (COLLEGE, ORTHO, SMITH, SURGICAL, SPINAL...). Measured
    2026-12-02: 950 of 2,656 studies are matched **only** by such a term. Counting them as a company's pipeline would be wrong; dropping them
    silently would lose 35% of the corpus without saying so. The page does neither.
    """
    from .trials import GENERIC_QUERY_KEYS

    keys = tuple(sorted(GENERIC_QUERY_KEYS))
    marks = ",".join("?" * len(keys))
    try:
        only_generic = int(store.conn.execute(
            f"SELECT COUNT(*) FROM (SELECT nct_id FROM trial GROUP BY nct_id "
            f"HAVING SUM(CASE WHEN query_key NOT IN ({marks}) THEN 1 ELSE 0 END) = 0)", keys).fetchone()[0] or 0)
        total = int(store.conn.execute("SELECT COUNT(DISTINCT nct_id) FROM trial").fetchone()[0] or 0)
    except Exception:  # noqa: BLE001 - no table, no claim
        return ""
    if not total or not only_generic:
        return ""
    share = only_generic * 100.0 / total
    # The share is computed; the sentence used to say 「少掉三成」 next to it, which was true when the
    # corpus was 2,656 studies and 35% of them were generic-only. Measured 2026-12-05 on the store: 835
    # of 6,737 = 12.4%. A hard-coded fraction beside a live one is the kind of drift that survives
    # review because the number in front of it is right.
    return (f'<p class="small"><b>归属：</b>其中 <b>{n(only_generic)} 条（{share:.1f}%）只被「泛词」命中</b>'
            f'（{esc("、".join(keys[:5]))} 这类不是公司名的检索词），'
            '它们归不到某一家公司——把这些算进任何一家的管线都是错的，'
            f'删掉又会不声不响地少掉 {share:.1f}% 的语料。'
            f'下面可以只看<b>能归属</b>的试验：<a href="/trials?scope=attributable">只看能归属的</a>'
            f' · <a href="/trials">看全部</a>。</p>')


def _trial_coverage_line(store: Any) -> str:
    """How much of the registry's own answer we actually hold, per search term.

    Round 195. The trials page has said 「没搜过的公司不在里面，这里的"没有"只代表"没查过"」 since it was written - true, and unquantified.
    `trial_query_total` (round 194) holds the registry's `totalCount` per search term, so the same sentence can carry numbers:

        measured 2026-12-02: 30 terms · registry reports 19,303 · we store 2,656 distinct studies · 11 terms hit the 200-row cap

    Returns "" when the table has never been filled, because a coverage claim with no measurement behind it is the thing this line exists to
    stop.
    """
    try:
        row = store.conn.execute(
            "SELECT COUNT(*), SUM(reported), SUM(fetched), "
            "SUM(CASE WHEN reported > fetched THEN 1 ELSE 0 END) FROM trial_query_total").fetchone()
    except Exception:  # noqa: BLE001 - older database
        return ""
    if not row or not int(row[0] or 0):
        return ""
    terms = int(row[0] or 0)
    reported = int(row[1] or 0)
    capped = int(row[3] or 0)
    try:
        distinct = int(store.conn.execute("SELECT COUNT(DISTINCT nct_id) FROM trial").fetchone()[0] or 0)
    except Exception:  # noqa: BLE001
        distinct = 0
    if not reported or not distinct:
        return ""
    share = distinct * 100.0 / reported
    capped_note = (f'，其中 <b>{n(capped)} 个词撞到抓取上限</b>（每个词最多存 200 条）——'
                   '所以缺的不只是「没搜过的公司」，还有「搜过但没抓全的」' if capped else "")
    return (f'<p class="small"><b>覆盖到哪一步：</b>按 {n(terms)} 个公司名检索，'
            f'登记库对同样的词<b>自报 {n(reported)} 条</b>，我们存了 <b>{n(distinct)} 个不同的试验</b>'
            f'（{share:.1f}%）{capped_note}。这两句话合起来才是这一页的口径：'
            '比例低不是因为筛选，是因为按词分页抓取每一次都有上限。</p>')


def _count_units_block(store: Any) -> str:
    """Rows versus records, for the tables where the two differ.

    Round 198. Two "rows printed as records" defects were found by hand in two rounds (trials: 2,967 rows / 2,656 studies, round 189; approvals:
    20,112 rows / 5,634 submissions, round 198). Each took a measurement to notice, and nothing on the site made the distinction visible. This
    block measures it on the box and prints both numbers with the difference, so the next table that grows a link column shows up here instead
    of on a page that quotes it.

    Only tables whose key column is stable are listed; `maude_failure_index` has no report key in this corpus, so it is listed as rows-only with
    the reason rather than a made-up distinct count.
    """
    pairs = (
        ("udi_device", "SELECT COUNT(*) FROM udi_device", "SELECT COUNT(DISTINCT device_key) FROM udi_device", "器械行", "器械（按 device_key）"),
        ("udi_premarket", "SELECT COUNT(*) FROM udi_premarket",
         "SELECT COUNT(DISTINCT submission_number) FROM udi_premarket", "器械×批文关系", "不同的批文号"),
        ("trial", "SELECT COUNT(*) FROM trial", "SELECT COUNT(DISTINCT nct_id) FROM trial", "检索命中行", "不同的试验（NCT）"),
        ("bulk_patent_assignee", "SELECT COUNT(*) FROM bulk_patent_assignee",
         "SELECT COUNT(*) FROM bulk_patent_assignee WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'",
         "受让人行", "其中真正的申请人记录"),
    )
    # Round 2: `udi_device`'s distinct count is materialised by the nightly job (`store_stats`), so read it instead of scanning 5.2M rows on
    # every cold render - that scan alone was most of the 32.5 s first hit. Any other table still measures live, because its numbers are small.
    from . import store_stats as _store_stats

    try:
        materialised = _store_stats.peek(store).get("counts") or {}
    except Exception:  # noqa: BLE001 - fall back to live measurement
        materialised = {}
    rows = []
    for table, rows_sql, records_sql, rows_label, records_label in pairs:
        try:
            a = int(store.conn.execute(rows_sql).fetchone()[0] or 0)
            b = int(store.conn.execute(records_sql).fetchone()[0] or 0)
            if table == "udi_device" and str(materialised.get("device_keys") or "").isdigit():
                b = int(materialised["device_keys"])
        except Exception:  # noqa: BLE001 - an absent table is skipped, not zeroed
            continue
        gap = a - b
        # Round 198: the gap is not always "link rows". In `bulk_patent_assignee` the extra rows are **search hits**, which are a different
        # claim from an applicant record - calling them "关联行" would blur the one distinction that page exists to keep.
        why = {
            "udi_premarket": "同一批文连到多台器械，所以多出来的是关联行",
            "trial": "同一试验被多条检索命中，所以多出来的是重复命中",
            "bulk_patent_assignee": "多出来的是<b>检索命中</b>，不是申请人记录",
        }.get(table, "多出来的是同一记录的关联行")
        note = (f'<b>差 {n(gap)}</b>：{why}' if gap > 0 else '一致')
        rows.append(f'<tr><td>{esc(table)}</td><td class="num">{n(a)}</td>'
                    f'<td class="num">{n(b)}</td><td class="small">{esc(rows_label)} / {esc(records_label)} · {note}</td></tr>')
    if not rows:
        return ""
    return ('<h2 id="count-units">计数口径：行数 ≠ 记录数</h2>'
            '<p class="small muted">同一张表里，一行常常是「一条记录的关联」，不是一条记录本身。'
            '两个真实缺陷都是这么来的（试验表 2,967 行 / 2,656 个试验；批文表 20,112 行 / 5,634 个批文号），'
            '所以这里把两张数都列出来——只报一个数的时候，读者无从判断它是哪一个。</p>'
            '<div class="card"><table><thead><tr><th>表</th><th>行数</th><th>记录数</th><th>口径</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            '<p class="small muted"><code>maude_failure_index</code> 只有 348,742 行、没有报告编号列，'
            '所以这里不给它编一个"记录数"——它是按产品码扫过的索引行，不是全部 MAUDE 报告。</p>')


def _bodyless_crumbs() -> str:
    """Round 86: `/preprints` and `/paper` were the last two pages with no trail back.

    Measured: a reader who lands on 「只有元数据的论文」 from a search gets the top nav and nothing saying which list this is part of; the single-record
    `/paper` page has no way to the list it came from either. `/sources` is the parent that explains why a record has no body.
    """
    return _crumbs([("首页", "/"), ("数据覆盖", "/sources"), ("只有元数据的论文", "")])


def _bodyless_page(payload: Mapping[str, Any], *, all_rows: Sequence[Mapping[str, Any]] | None = None) -> str:
    """The papers the corpus knows about and cannot read - listed, with the reason for each.

    This is the honest form of a gap: 131 records with no body is not "nothing to report", it is a list with
    names in it. Most carry only a status; the ones harvested since round 148 carry the title and date too.
    """
    data = dict(payload or {})
    if not data.get("available"):
        return layout(
            title="只有元数据的论文 · MedRadar",
            body=(_crumbs([("首页", "/"), ("数据覆盖", "/sources"), ("只有元数据的论文", "")])
                  + "<h1>只有元数据的论文</h1>"
                  + gap_note("corpus_absent")
                  + '<p class="small muted"><a href="/sources">← 数据覆盖</a></p>'),
            active="sources")
    rows = list(data.get("rows") or [])
    by_status = dict(data.get("by_status") or {})
    total = int(data.get("total") or 0)
    export_line = ('<p class="small muted">导出：<a href="/download?kind=preprints&format=md">Markdown</a>'
                   ' · <a href="/download?kind=preprints&format=csv">CSV</a>'
                   ' · <a href="/download?kind=preprints&format=json">JSON</a>'
                   ' —— 全量列出（不受这一页的显示条数限制），每条带状态与含义。</p>')
    shown = int(data.get("shown") or len(rows))
    # An abstract is a downgrade, not the paper. Where one exists the row says so, in its own column, and the text is
    # behind a details element so the list stays scannable; where none exists the original reason stands unchanged.
    from .paper_abstract import (default_radar_dir, load as abstract_load, lookup as abstract_lookup,
                                 lookup_absent as absent_lookup)
    # Round 95: each row gets a next step, so a reader can tell "retried tonight" from "never".
    from .preprint_meta import next_step as _next_step

    try:
        abstracts = abstract_load(default_radar_dir())
    except Exception as error:  # noqa: BLE001 - the list renders without the downgrade
        quiet.note("_bodyless_page@abstracts", error)
        abstracts = {}
    cells = []
    downgraded = 0
    excerpt_only = 0
    source_counts: dict[str, int] = {}
    notice_count = 0
    # Round 78: the route slices the rows to `limit` before rendering, so counting inside this loop produced 「其中 24 条已经
    # 降级为摘要」 - a statistic about the 50 rows on screen, presented as one about all 291 (the page's own total). Count
    # over the full scan; the rows below are still the slice.
    counted = list(all_rows) if all_rows is not None else rows
    rechecked = 0
    rechecked_at = ""
    for item in counted:
        entry_full = abstract_lookup(abstracts, identifier=str(item.get("identifier") or ""),
                                     doi=str(item.get("doi") or ""))
        if entry_full:
            # Round 14, closing K-10. This counted **any** entry as 「降级为摘要」, including the 118 that carry only an excerpt of open full
            # text. The page then said 「333 条已降级为摘要（作者摘要）」 and, two lines below, 「摘要来源：pmc-excerpt 118」 - it contradicted
            # itself, and `tools/audit_evidence.py` measured 215 by subtracting the excerpts. An excerpt answers "what is this about" without
            # being the authors' abstract, so it gets its own number and its own sentence.
            if entry_full.get("excerpt"):
                excerpt_only += 1
                _src = str(entry_full.get("source") or "unknown")
                source_counts[_src] = source_counts.get(_src, 0) + 1
                continue
            downgraded += 1
            # Round 107: which source the abstract came from. 「173 条已降级」 hides that some came from the preprint
            # server and some from a fallback index - different provenance, different odds the text is complete.
            # Round 130: a notice is not an abstract. Counted separately inside the downgraded total, so neither
            # number is hidden.
            from .paper_abstract import notice_kind as _notice_kind

            # Round 14: an excerpt is body text, and body text mentions retractions without being one. The page said 「18 条其实是撤稿」
            # while `_bodyless_totals` - the same page's other counter - said 9; the nine extras came from scanning excerpt text for
            # "withdrawn"/"retracted". Excerpts are counted separately now and never scanned for notices.
            if not entry_full.get("excerpt") and _notice_kind(entry_full.get("abstract")):
                notice_count += 1
            _src = str(entry_full.get("source") or "unknown")
            source_counts[_src] = source_counts.get(_src, 0) + 1
            continue
        marker = absent_lookup(abstracts, identifier=str(item.get("identifier") or ""),
                               doi=str(item.get("doi") or "")) or {}
        if marker.get("rechecked_at"):
            rechecked += 1
            rechecked_at = max(rechecked_at, str(marker.get("rechecked_at"))[:10])
    for item in rows:
        title = str(item.get("title") or "")
        ident = str(item.get("identifier") or "")
        label = esc(title[:110]) if title else f'<span class="muted">{esc(ident[:110])}</span>'
        when = str(item.get("published") or "")
        status = str(item.get("status") or "")
        entry = abstract_lookup(abstracts, identifier=ident, doi=str(item.get("doi") or ""))
        absent = None      # bound in both branches: the row render asks for it either way (round 95)
        if entry:
            # No counter here: the totals are accumulated over `counted` above, and incrementing in both places doubled them.
            text = str(entry.get("abstract") or "")
            level = str(entry.get("level") or "摘要级（降级）")
            extra = (f'<details><summary>读摘要（{n(len(text))} 字符）</summary>'
                     f'<p class="small">{esc(text[:1600])}</p>'
                     f'<p class="muted small">{esc(level)}；来源 {esc(str(entry.get("source")))}。' 
                     '正文仍然拿不到，这不是全文。</p></details>')
        else:
            absent = absent_lookup(abstracts, identifier=ident, doi=str(item.get("doi") or ""))
            if absent:
                extra = (f'<span class="muted small">源方没有摘要：'
                         f'{esc(str(absent.get("absent_reason") or "已查，源方无摘要"))}'
                         f'（{esc(str(absent.get("fetched_at") or "")[:10])} 查过）</span>')
            else:
                extra = '<span class="muted small">还没有查过摘要</span>'
        # The status column used to print the raw code (`rate_limited_block`) with no gloss, while the export carried a
        # meaning table. A reader should not have to open a CSV to learn what the code means.
        from .export import BODYLESS_MEANING

        gloss = BODYLESS_MEANING.get(status, "")
        status_cell = (f'<span class="muted small" title="{esc(gloss)}">{esc(status)}</span>'
                       + (f'<br><span class="muted small">{esc(gloss)}</span>' if gloss else ""))
        # Round 95: the next step, from one table shared with the exports.
        step_label, step_note = _next_step(status, has_abstract=bool(entry), absent=bool(absent))
        cells.append(f'<tr><td>{label}{extra}</td><td class="nw">{esc(when)}</td>'
                     f'<td class="small">{status_cell}</td>'
                     f'<td class="small" title="{esc(step_note)}"><b>{esc(step_label)}</b></td></tr>')
    breakdown = "、".join(
        (f"{BODYLESS_STATUS_ZH[str(key)]}（{esc(str(key))}） {n(value)}"
         if str(key) in BODYLESS_STATUS_ZH else f"{esc(str(key))} {n(value)}")
        for key, value in sorted(by_status.items()))
    scanned = int(data.get("scanned") or 0)
    if scanned == 0:
        return layout(
            title="只有元数据的论文 · MedRadar",
            body=(_crumbs([("首页", "/"), ("数据覆盖", "/sources"), ("只有元数据的论文", "")])
                  + "<h1>只有元数据的论文</h1>"
                  + gap_note("papers_corpus_empty",
                             extra=f'<br><span class="muted small">目录：{esc(str(data.get("corpus")))}</span>')
                  + '<p class="small muted"><a href="/sources">← 数据覆盖</a></p>'),
            active="sources")
    absent_count = 0
    for item in counted:
        if abstract_lookup(abstracts, identifier=str(item.get("identifier") or ""),
                           doi=str(item.get("doi") or "")):
            continue
        if absent_lookup(abstracts, identifier=str(item.get("identifier") or ""),
                         doi=str(item.get("doi") or "")):
            absent_count += 1
    # Round 78: `rows` is the page slice, the two counters are the whole list, so this printed 「-241 条还没有查过」.
    # Round 14: excerpts left `downgraded`, so they must leave it in this subtraction too - otherwise the 118 rows we *did* look at reappear as
    # 「还没有查过」 (measured: 130 instead of 12 when only the counter moved).
    unseen = max(0, len(counted) - downgraded - excerpt_only - absent_count)
    # Round 114: 「32 条还没有查过」 was a number with no list behind it. These are the records the next nights will ask about,
    # so the page shows the identifiers - a reader can check one of them by hand, and a number that cannot be checked is a
    # number to be taken on faith.
    unseen_rows: list[dict[str, Any]] = []
    for item in counted:
        ident = str(item.get("identifier") or "")
        if not ident:
            continue
        if abstract_lookup(abstracts, identifier=ident, doi=str(item.get("doi") or "")):
            continue
        if absent_lookup(abstracts, identifier=ident, doi=str(item.get("doi") or "")):
            continue
        unseen_rows.append(item)
    try:
        schedule = _retry_schedule(counted, abstracts)
    except Exception:  # noqa: BLE001 - the page renders without the schedule
        schedule = {}
    level_line = ""
    recheck_rows = _recheck_history(None)   # falls back to default_radar_dir(), same as the cache reads above
    if downgraded or absent_count:
        # Round 122: the four sentences come from `bodyless_text`, which `tools/preprints_audit.py` also reads. Changing the
        # wording here used to make the checker answer 「说不了」 with nothing to warn anybody; now both sides move together.
        from .bodyless_text import render as render_sentence

        level_line = ('<p class="small muted">'
                      + render_sentence("downgraded", downgraded=downgraded)
                      # Round 130: the notices clause belongs to the downgraded total, not inside the absent
                      # parenthetical - placed there it read as "9 of the 118 absences are notices", which is false.
                      + (f'；其中 {n(notice_count)} 条其实是撤稿或撤版声明——不是摘要' if notice_count else "")
                      # Round 14: the excerpt population is a different level of downgrade. Saying it with its own number is what stops the
                      # page from claiming 333 author abstracts while listing 118 pmc-excerpt sources underneath.
                      + (f'；另有 <b>{n(excerpt_only)} 条</b>只有开放全文的<b>节选</b>，没有作者摘要——'
                         '节选能回答「这篇在讲什么」，但它不是摘要' if excerpt_only else "")
                      + "；" + render_sentence("absent", absent=absent_count)
                      + (f'；其中 {n(rechecked)} 条在 {esc(rechecked_at)} 复核过，仍未取到' if rechecked else "")
                      + "）"
                      # Round 125: rendered even at zero. Hiding 「0 条还没有查过」 made the sentence disappear, which made
                      # `preprints_audit` answer 「说不了」 exactly when the state was best - all four numbers readable. A zero
                      # that is stated is also more useful than a sentence that is absent.
                      + "；" + render_sentence("unseen", unseen=unseen) + "。"
                          # Round 107: which source supplied each abstract. Two records can both be "downgraded" and still be
                          # different: one from the preprint server itself, one from a fallback index that may carry less text.
                          + (f'<br>摘要来源：{esc("、".join(f"{k} {n(v)}" for k, v in sorted(source_counts.items(), key=lambda kv: -kv[1])))}'
                             if source_counts else '')
                          # Round 111: 「会重试」 becomes a schedule, with the numbers the nightly actually passes.
                          + (f'<br><b>下一夜的排期：</b>没有摘要、也没有「源方没有」标记的有 '
                             f'{n(int(schedule["queued"]))} 条，其中 <b>{n(int(schedule["will_try"]))}</b> 条会尝试'
                             f'（上限 {n(int(schedule["limit"]))}）；另有 {n(int(schedule["recheck_candidates"]))} 条旧标记到了复核期，'
                             f'会复核 <b>{n(int(schedule["will_recheck"]))}</b> 条（每轮 {n(int(schedule["recheck"]))} 条、'
                             f'标记满 {n(int(schedule["age_days"]))} 天）；还有 {n(int(schedule["waiting_for_age_gate"]))} 条'
                             '标记还没到复核期，这一夜不会再打扰源。'
                             if schedule else '')
                         # Round 114: the list itself, capped at ten - enough to check by hand, short enough to read.
                         + (('<br><b>还没有查过的，前 %d 条：</b>' % min(10, len(unseen_rows))
                             + '；'.join(
                                 f'{_paper_link(str(row.get("identifier") or ""))}（{esc(str(row.get("status") or "?"))}）'
                                 for row in unseen_rows[:10])
                             + (f'；另有 {n(len(unseen_rows) - 10)} 条没列出' if len(unseen_rows) > 10 else ''))
                            if unseen_rows else '')
                          + '</p>')
    # Round 125: the absences are an assertion with a date, so the date and the last test are printed with them.
    level_line += _recheck_line(recheck_rows, absent_count)
    level_line += _abstract_samples_block(counted, abstracts)
    # Round 122: the last of the four sentences, also from the shared template.
    from .bodyless_text import render as render_sentence

    # Round 11: this is the page's answer - "345 records exist that we know of but cannot read" - and it was set in `small muted` like a
    # footnote, while `/code`, `/company` and `/areas` present their answer in the shared `.verdict` component. Same content, same component.
    head = (f'<p class="verdict">{render_sentence("total", total=total)}'
            f'（{breakdown}）。'
            '这些不是失败清单：每条都能追到出处，只是正文被源方限流或拒绝，'
            '或该记录本身只有前置信息。较新的记录带有标题与日期，更早的只有标识符——'
            '补标题需要重新抓取，而那正是被挡住的那一步。</p>')
    legend = ""
    if by_status:
        from .export import BODYLESS_MEANING as _MEANING

        items = "".join(
            f'<li><code>{esc(code)}</code> × {n(count)} —— {esc(_MEANING.get(code, "（没有写含义）"))}</li>'
            for code, count in sorted(by_status.items(), key=lambda kv: -kv[1]))
        legend = f'<div class="card"><h4>这些状态是什么意思</h4><ul class="small">{items}</ul></div>'
    table = ('<div class="card"><table><thead><tr><th>标题（或标识符）</th><th>日期</th><th>状态</th><th>下一步</th>'
             f'</tr></thead><tbody>{"".join(cells)}</tbody></table></div>' if cells else "")
    more = (f'<p class="small muted">显示前 {n(shown)} 条，共 {n(total)} 条。</p>'
            if shown < total else "")
    # Round 328. **The trail back was a link at the bottom of the page, not a breadcrumb above it.**
    # Measured on this line: `_bodyless_page` carried `layout(` three times and `_crumbs` none, so a reader who
    # landed here from a search met an `<h1>` with no way up until the last line of a 130-record list. The
    # unavailable branch had a manual 「← 数据覆盖」; the populated one had only that bottom link.
    #
    # Found by reading the other line, which repaired it as round 86 (`_bodyless_crumbs`). Both lines had the
    # defect and only one had the fix - which is the argument for reading their diff, not just their file list.
    crumbs = _crumbs([("首页", "/"), ("数据覆盖", "/sources"), ("只有元数据的论文", "")])
    return layout(title="只有元数据的论文 · MedRadar",
                  body=(crumbs + '<h1>只有元数据的论文</h1>' + head + level_line + legend + table + more
                        + _degraded_index_block()
                        + export_line
                        + '<p class="small muted"><a href="/sources">← 数据覆盖</a></p>'),
                  active="sources")


def _probe_block(report: Mapping[str, Any] | None) -> str:
    """The last run of tools/store_probe.py: do the pages still say why their content is missing?

    The tool breaks one column per materialised table and asks each reader-facing path what it does with the
    failure. A page-level path that loses content and says nothing is the defect audits 13 and 14 found by hand,
    one table at a time; the nightly runs it from now on.
    """
    data = dict(report or {})
    if not data.get("at"):
        return ""
    silent = list(data.get("page_level_silent") or [])
    dirty = list(data.get("page_level_dirty") or [])
    checked = int(data.get("page_level_checked") or 0)
    if dirty:
        return ('<h2>页面静默降级自检</h2>'
                '<div class="gap"><b>有读取路径在建表。</b>'
                f'最近一次自检（{esc(str(data.get("at")))}）里，'
                f'{n(len(dirty))} 条页面级路径在只读时创建了表：'
                f'{esc("、".join(str(item) for item in dirty)[:180])}。'
                '这会把"表被删了"悄悄修成"0 条"，所以算失败。</div>')
    if silent:
        return ('<h2>页面静默降级自检</h2>'
                '<div class="gap"><b>有页面在数据读不出来时不会说明原因。</b>'
                f'最近一次自检（{esc(str(data.get("at")))}）里，'
                f'{n(len(silent))} / {n(checked)} 条页面级路径静默返回空：'
                f'{esc("、".join(str(item) for item in silent)[:180])}。</div>')
    if not checked:
        return ""
    # The history line: a green run must not erase the memory of a red one, so the record is append-only and
    # this is where the last failure is named.
    history = [dict(item) for item in (data.get("history") or []) if isinstance(item, Mapping)]
    past_failures = [item for item in history if item.get("page_level_silent")]
    last_failure = past_failures[-1] if past_failures else {}
    record = ""
    if last_failure:
        record = (f'最近一次出现静默是 {esc(str(last_failure.get("at")))}'
                  f'（{esc("、".join(str(x) for x in (last_failure.get("page_level_silent") or []))[:120])}）。')
    elif history:
        record = f'最近 {n(len(history))} 次自检都没有出现静默。'
    return ('<h2>页面静默降级自检</h2>'
            f'<p class="muted small">最近一次自检（{esc(str(data.get("at")))}）：'
            f'{n(checked)} 条页面级路径在表结构被弄坏后都给出了原因，没有一条静默返回空。'
            f'{record}'
            '这项自检每晚跑一次（<code>tools/store_probe.py</code>）。</p>')


def _source_line(*paths: str) -> str:
    """Where a block's numbers came from, printed under it.

    /ops exists so a maintainer does not have to ssh in; that is only useful if the page also says which file or table
    each number was read from - otherwise the reader has to trust the page instead of checking it.
    """
    if not paths:
        return ""
    listed = "、".join(f"<code>{esc(path)}</code>" for path in paths)
    return f'<p class="small muted">读自 {listed}</p>'


def _materialised_block(statuses: Sequence[Mapping[str, Any]]) -> str:
    """Which materialised tables a page depends on are absent, stale or unreadable.

    Every one of these reads is wrapped in `except Exception` so a page degrades instead of failing - which
    used to make "broken" and "empty" the same thing. This block is where the difference is visible.
    """
    rows = list(statuses or [])
    if not rows:
        return ""
    bad = [item for item in rows if item.get("present") and not item.get("readable")]
    missing = [item for item in rows if not item.get("present")]
    if bad:
        lead = ('<div class="gap"><b>有物化表读不出来。</b>这些表的读取都被宽泛地捕获了，'
                '所以页面会安静地少一块内容，而不是报错——下面是具体是哪张、为什么。'
                '这是"空还是坏"里"坏"的那一半。</div>')
    elif missing:
        lead = ('<div class="gap"><b>有物化表还没建。</b>页面会显示"从未算过"之类，'
                '这是"没算"而不是"算出来是空"。</div>')
    else:
        lead = ""
    body_rows = "".join(
        f'<tr><td>{esc(str(item.get("table")))}</td>'
        f'<td class="muted small">{esc(str(item.get("what") or ""))}</td>'
        f'<td>{("—" if item.get("present") else "缺")}</td>'
        f'<td>{"✓" if item.get("readable") else "✗"}</td>'
        f'<td class="num">{n(item.get("rows"))}</td>'
        f'<td class="muted small">{esc(str(item.get("stamp") or "")[:16])}'
        f'{_age_cell(item.get("stamp"))}</td>'
        f'<td class="muted small">{esc(str(item.get("error") or ""))[:70]}</td></tr>'
        for item in rows)
    return ('<h2>物化表状态</h2>'
            '<p class="muted small">这些表由夜间任务重算，页面直接读它们。'
            '「缺」= 还没建；「读不出」= 表在，但按页面的列读不出来（通常是结构变了）。</p>'
            + lead
            + '<div class="card"><table><thead><tr><th>表</th><th>谁在用</th><th>存在</th>'
              '<th>可读</th><th>行数</th><th>重算于</th><th>原因</th></tr></thead>'
              f'<tbody>{body_rows}</tbody></table></div>')


def _leader_cell(leader: Mapping[str, Any] | None) -> str:
    """The biggest registrant under one code - or a dash when the leader table has not been built."""
    entry = dict(leader or {})
    name = str(entry.get("company_name") or "")
    if not name:
        return '<span class="muted">—</span>'
    return (f'<a href="/company?q={esc(quote(name))}">{esc(name[:38])}</a>'
            f'<span class="muted small"> {n(entry.get("devices"))}</span>')


def _field_codes_block(codes: Mapping[str, Any], specialty: str,
                       failures: Mapping[str, Any] | None = None,
                       order: str = "devices",
                       leader_gap: str = "") -> str:
    """Which product codes make up this field - the register's own structure, not our summary of it.

    The page printed "产品码 295" and nothing else. Codes are what a regulatory reader works in: they file,
    search and talk in them.
    """
    items = list(codes.get("codes") or [])
    total = int(codes.get("total") or 0)
    if not items:
        return ""
    # A reader hunting safety problems wants the codes ranked by reports, not by size. The two orders answer
    # different questions, so both are offered and the table says which one is active.
    reports = {str(item.get("code")): int(item.get("reports") or 0)
               for item in ((failures or {}).get("by_code") or [])}
    if order == "reports":
        items.sort(key=lambda item: (-reports.get(str(item.get("product_code")), 0),
                                     -(item.get("devices") or 0)))
    tab = (lambda key, label: f'<a class="tab{" on" if key == order else ""}" '
                              f'href="/area?name={quote(specialty)}&amp;codes={key}">{esc(label)}</a>')
    rows = "".join(
        f'<tr><td><a href="/device?query={esc(item["product_code"])}">'
        f'{esc(item["product_code"])}</a></td>'
        f'<td>{esc(str(item.get("device_name") or "")[:64])}</td>'
        f'<td class="muted small">{esc(str(item.get("regulation_number") or ""))}</td>'
        f'<td class="num">{n(item.get("devices")) if item.get("devices") is not None else "—"}</td>'
        f'<td class="num">{n(reports.get(str(item.get("product_code")), 0)) if reports else "—"}</td>'
        f'<td>{_leader_cell(item.get("leader"))}</td></tr>'
        for item in items)
    more = (f'，按注册设备数排序列出前 {n(len(items))} 个，共 {n(total)} 个'
            if total > len(items) else f'，共 {n(total)} 个')
    return ('<h2>这个领域由哪些产品码组成</h2>'
            f'<p class="small">{tab("devices", "按设备数")} {tab("reports", "按失效报告数")}</p>'
            + (f'<p class="small muted">「该码下注册最多」这一列读不出来（{esc(str(leader_gap)[:70])}）'
               '——不是每个码下没有公司。</p>' if leader_gap else "")
            + f'<details><summary>展开 {esc(specialty)} 的产品码{more}</summary>'
            '<p class="small muted">产品码来自 FDA 分类库。设备数与「该码下注册最多」都只统计'
            '<b>已关联 510(k) 批文</b>的注册条目（不是全部注册），两边口径相同——'
            '所以头名不会大于码下的总数。'
            '一台设备带多个产品码时会在各码下分别计入。点产品码直接查该码下的设备。'
            '设备数为「—」表示这次没能统计（不是没有设备）。</p>'
            '<table><thead><tr><th>产品码</th><th>分类名</th><th>法规号</th><th>设备数</th>'
            '<th>失效报告</th><th>该码下注册最多</th></tr>'
            f'</thead><tbody>{rows}</tbody></table></details>')


def _company_rank_block(ranks: Mapping[str, Mapping[str, Any]], codes_total: int) -> str:
    """Where this company sits inside its own product codes - the other side of the leader board.

    A dossier said how many devices it registered in total; this says whether it is the biggest registrant in
    the categories it competes in. The table keeps the top five per code, so an absent code means "not in the
    top five", and the note says that rather than implying it registers nothing there.
    """
    rows = dict(ranks or {})
    if not rows:
        return ""
    cells = "".join(
        f'<tr><td><a href="/code?code={esc(code)}">{esc(code)}</a></td>'
        f'<td class="num">{n(item.get("rank"))}</td>'
        f'<td class="num">{n(item.get("devices"))}</td></tr>'
        for code, item in sorted(rows.items(), key=lambda pair: (pair[1].get("rank") or 99, pair[0])))
    stamp = str(next(iter(rows.values())).get("computed_at") or "")
    covered = len(rows)
    more = (f'这家公司有 {n(codes_total)} 个产品码，其中 {n(covered)} 个进了前 5 名'
            if codes_total > covered else f'这家公司的 {n(covered)} 个产品码都进了前 5 名')
    return ('<h2>它在这些产品码里的名次</h2>'
            f'<p class="muted small">{more}；其余产品码不在前 5 名里，'
            '<b>不等于它没有注册</b>。按注册设备数排，同一台设备带多个产品码时各码分别计入。'
            f'{("算于 " + esc(stamp)) if stamp else ""}</p>'
            f'<div class="card"><table><thead><tr><th>产品码</th><th>名次</th><th>该码下设备数</th>'
            f'</tr></thead><tbody>{cells}</tbody></table></div>')


def _company_trend_line(specialty: str, trend: Mapping[str, Any]) -> str:
    """What is rising in the field this company registers most in.

    A company dossier says how much it registered; this says what is moving around it, from the same
    materialised row the field page and /areas read. One number, one source, one date.
    """
    text = _trend_text({**dict(trend), "specialty": specialty})
    if not text:
        return ""
    return f'<p class="small">这个领域最近上升的词：{text}</p>'


def _wrong_box_hint(text: str) -> str:
    """If this string belongs in another box, say which one and link it.

    Measured 2026-11-28: /company?q=K213506 answered "在设备注册表里按公司名匹配...设备注册表里没有匹配到这家
    公司", which is true and useless - a K number is a device, and the site has a page for that.
    """
    shape = _device_id_shape(text)
    if not shape:
        return ""
    return (f'<div class="gap"><b>「{esc(text)}」看起来是「{esc(shape)}」，不是公司名。</b>'
            f'器械标识符请在器械查询里用：'
            f'<a href="/device?query={quote(text)}">按「{esc(shape)}」查这台设备</a>。</div>')


def _news_mentions_for(name: str, ledger: Any = None) -> dict[str, Any]:
    """How many brief items name this company, and the newest three headlines.

    Round 622. **「没有这家公司」is a true statement about the device register and a false one about us.**

    Measured 2026-12-10: `/company?q=歸創通橋` answered 「没有这家公司」with `company_not_in_register`, while
    `/daily` carried two items about that issuer — including an `importance=4/5` acquisition notice. The
    register genuinely does not hold it (it files in Hong Kong; we read the US UDI register), but a reader who
    arrives from the brief has just been told the company does not exist in a product that had told them about
    it that morning.

    The count and the headlines come from `intel_event.entities_json`, matched on the entity **name** rather
    than the headline, because a headline mentions many things and only one of them is the subject. Returns an
    empty dict when the ledger cannot be read — the missing sentence is better than a wrong number.
    """
    cleaned = str(name or "").strip()
    if len(cleaned) < 2:
        return {}
    if ledger is None:
        try:
            from .paths import radar_paths

            ledger = radar_paths().ledger
        except Exception:  # noqa: BLE001 - a missing path is a deployment fact
            return {}
    import sqlite3

    try:
        connection = sqlite3.connect(f"file:{ledger}?mode=ro", uri=True, timeout=5)
    except sqlite3.Error:
        return {}
    try:
        rows = list(connection.execute(
            """SELECT title, event_date, source_id, importance, event_type, entities_json
               FROM intel_event
               WHERE entities_json LIKE ?
               ORDER BY event_date DESC LIMIT 60""",
            (f'%"name": "{cleaned}"%',)))
    except sqlite3.Error:
        return {}
    finally:
        connection.close()

    if not rows:
        return {}
    # Round 623. **`event_id` is immutable, and rows written by an older formula are still in the table.**
    #
    # Measured 2026-12-10: `ev_03b9f24d…` and `ev_1d1ab39c…` recompute under the current
    # `sha256(type|date|parties)` to `ev_83189c61…` and `ev_4a6f39fa…` — two pairs of the same announcement,
    # stored twice because the hash basis changed between collection runs. `/company?q=歸創通橋` therefore
    # printed 「6 条」 for four announcements and listed the same headline twice. A count a reader can see is a
    # count they will check.
    #
    # The rows are not rewritten: `event_id` is the ledger's identity and moving it would break every reference
    # that already points at it. Collapsing happens at read time, keyed on (type, date, subject entity) — the
    # same three components the id is built from.
    kept = []
    seen: set[str] = set()
    for row in rows:
        try:
            entities = json.loads(row[5] or "[]")
        except ValueError:
            entities = []
        name = next((str(e.get("name") or "") for e in entities
                     if str(e.get("role")) == "subject"), "")
        # **Only fold when there is a subject to key on.** Measured 2026-12-10 on the live ledger:
        # `regulatory_approval|2026-11-10|` held eight rows with no subject entity, and folding on
        # `type|date|` alone would have reported eight different products as one event. A collapse rule that
        # invents sameness is worse than the duplicates it fixes, because it silently under-counts a day.
        key = f"{row[4]}|{row[1]}|{name}" if name else f"__row__{len(kept)}"
        if key in seen:
            continue
        seen.add(key)
        kept.append(row)

    dates = [str(r[1] or "")[:10] for r in kept if str(r[1] or "").strip()]
    # The ledger stores the collector's technical key (`hkex_news`, `openfda_maude`); the page says
    # 「港交所披露易」. `daily.py` already owns that mapping — reuse it rather than growing a second one that
    # would drift the first time a source is renamed.
    try:
        from .daily import SOURCE_LABEL_BY_KEY

        labels = SOURCE_LABEL_BY_KEY
    except Exception:  # noqa: BLE001 - a label is a nicety, the count is the point
        labels = {}

    def _label(key: str) -> str:
        text = str(key or "")
        for candidate in (text, text.split("_")[0]):
            if candidate in labels:
                return str(labels[candidate])
        return text

    return {
        "_name": cleaned,
        "count": len(kept),
        "duplicates_collapsed": len(rows) - len(kept),
        "recent": [{"title": str(r[0] or "")[:110], "date": str(r[1] or "")[:10],
                    "source": _label(str(r[2] or ""))} for r in kept[:3]],
        "newest": max(dates) if dates else "",
    }


def _mentions_block(mentions: Mapping[str, Any] | None) -> str:
    """「这个注册表没有它，但我们的简报提到过它」—— the sentence that separates two different facts.

    Round 622. A reader reaches `/company?q=X` from a brief row about X. If the register does not hold X, the
    page used to end at 「没有这家公司」, which turns our coverage boundary into a claim about the world. Naming
    the count and the newest headlines is not a consolation prize: it tells the reader where the name came
    from and that the company is real enough to have been reported on.
    """
    if not mentions or not mentions.get("count"):
        return ""
    rows = "".join(
        f'<li><span class="muted small">{esc(item.get("date") or "日期未知")} · '
        f'{esc(item.get("source") or "")}</span> {esc(item.get("title") or "")}</li>'
        for item in (mentions.get("recent") or [])[:3])
    newest = str(mentions.get("newest") or "")
    return ('<div class="card"><h4>但我们的每日情报提到过这个名字</h4>'
            f'<p class="small">库里有 <b>{n(mentions.get("count"))}</b> 条简报的实体匹配到'
            f'「{esc(str(mentions.get("_name") or ""))}」'
            + (f'，最近一条 {esc(newest)}' if newest else '')
            + (f'（另合并了 {n(mentions.get("duplicates_collapsed"))} 条重复采集）'
               if mentions.get("duplicates_collapsed") else '')
            + '。这说明它是一家真实存在的公司，只是不在我们读的这张美国 UDI 注册表里'
            '（港交所、欧盟等地的发行人不在其中）。</p>'
            f'<ul class="small">{rows}</ul>'
            '<p class="small muted">上面的行来自每日简报，不是器械档案——'
            '要看它在美国登记了什么，需要它的英文法定名称。</p></div>')


def company_page(*, data: Mapping[str, Any], suggestions: Sequence[str] = (), alias_from: str = "") -> str:
    """One company: how much it has registered, filed, failed, is trialling, owns, and publishes."""
    name = data.get("company_name") or data.get("query") or ""
    if not data.get("found"):
        # `name` is the Chinese query when nothing matched, so the hint speaks about that string.
        missing = str(data.get("query") or name)
        return layout(
            title="没有这家公司 · MedRadar",
            body=(f'<h1>没有找到「{esc(missing)}」</h1>'
                  '<p class="lede">在设备注册表里按公司名匹配（先精确、后包含）。</p>'
                  + (_cjk_hint(missing, action="/company") if _looks_chinese(missing) else "")
                  # A device identifier typed into the company box belongs in the device box; the site knows
                  # the shape and can say so instead of "no company by that name".
                  + _wrong_box_hint(missing)
                  + gap_note("company_not_in_register")
                  + _mentions_block(_news_mentions_for(missing, data.get("_ledger")))
                  + _suggestion_block(suggestions)
                  + '<p class="small muted"><a href="/">← 回到查询</a></p>'),
            active="company")

    codes = data.get("product_codes") or []

    def _card(value: Any, label: str, note: str = "") -> str:
        qualifier = f'<i>{esc(note)}</i>' if note and n(value) != "0" else ""
        return (f'<div class="stat"><b>{n(value)}</b><span>{esc(label)}</span>'
                f'{qualifier}</div>')

    # Same rule as the dossier: a company page whose top row says 200 trials must say 集团级 there,
    # not only in the section three screens down.
    # A card whose source table could not be read shows an em dash; say which one and why, once, under the row.
    unreadable = [dict(item) for item in (data.get("counts_unreadable") or [])]
    counts_note = ""
    if unreadable:
        detail = "；".join(f'{esc(str(item.get("sql")))}：{esc(str(item.get("error"))[:60])}'
                          for item in unreadable[:3])
        counts_note = ('<div class="gap"><b>上面有几个数字读不出来（显示为 —）。</b>'
                       f'这些计数直接查表失败，是"读不到"而不是"是 0"：{detail}</div>')

    stats_note = ('''<p class="small muted"><b>「0 批文」的意思是我们没有关联上来，不是它没有批文。</b>
批文是按厂商 DUNS 从 510(k) 表里关联到设备的；这家公司名下没有一条这样的关联。
我们手上没有独立的 510(k) 申请人索引可以交叉核对，所以这两种情况在这里分不开——只能说明。</p>''') if data.get("clearances_unlinked") else ""
    stats = "".join([
        _card(data.get("devices"), "注册设备"),
        _card(data.get("clearances"), "批文"),
        _card(data.get("failures"), "失效记录",
              # Round 246: the count covers at most 200 product codes; when the list was cut the number
              # is a floor, and the card has to say so instead of printing it as a total.
              "至少（只算了前 200 个产品码）" if data.get("failures_capped") else ""),
        _card(data.get("trials"), "在研试验",
              "集团级" if data.get("trial_method") == "group" else ""),
        _card(data.get("patents"), "专利",
              "含其他写法" if data.get("patent_variants") else ""),
        _card(data.get("papers"), "相关论文", "公司级" if data.get("papers") else ""),
    ]) + counts_note + stats_note

    # Round 176: `company_page` has no store in scope - passing None lets the helper open its own, which is what the log told me
    # (`NameError: name 'store' is not defined`, page returned 500 until fixed).
    recent_trials_html = _company_recent_trials(None, str(name))
    brands = data.get("brands") or []
    brand_rows = "".join(
        f'<tr><td><a href="/device?query={esc(item["brand"])}">{esc(item["brand"])}</a></td>'
        f'<td class="num">{n(item["devices"])}</td></tr>'
        for item in brands)
    junk_devices = int(data.get("brands_junk_devices") or 0)
    junk_note = (f'<p class="muted small">另有 {n(junk_devices)} 台器械在注册表里<b>没有品牌名</b>'
                 '（写作 NA / N/A / N.A.），不计入上面的品牌榜——把它们当成品牌排进去，'
                 '会把「没有名字」显示成一个产品。</p>' if junk_devices else "")
    brand_html = ((f'<div class="card"><table><thead><tr><th>品牌</th><th>设备数</th></tr></thead>'
                   f'<tbody>{brand_rows}</tbody></table></div>' + junk_note)
                  if brands else gap_note("no_brand_for_this_company"))

    topics = data.get("topics") or []
    topic_html = "".join(
        f'<div class="card"><h4><a href="/topic?id={esc(t["topic_id"])}">'
        f'{esc(t.get("label_zh") or t.get("topic_id"))}</a>'
        f' <span class="muted small">· 本公司在其中有 {n(t.get("evidence_total"))} 条证据</span></h4>'
        f'<p class="muted small">{esc(t.get("description") or "")}</p></div>'
        for t in topics) or gap_note(data.get("topic_gap") or "no_topic_evidence")

    specialties = data.get("specialties") or []
    examples = data.get("specialty_examples") or {}
    area_rows = "".join(
        f'<tr><td>{esc(item["specialty"])}</td>'
        f'<td class="num">{n(item["codes"])}</td>'
        f'<td class="muted small">{esc("；".join(examples.get(item["specialty"], []))[:110])}</td></tr>'
        for item in specialties)
    used, total = data.get("area_codes_used"), data.get("area_codes_total")
    area_note = ""
    if used is not None and total and used < total:
        # Say which slice the percentages are over, rather than implying the full set.
        area_note = (f'<p class="muted small">按该公司最常见的 {n(used)} 个产品码统计'
                     f'（共 {n(total)} 个），所以这是分布，不是完整清单。</p>')
    area_html = ((f'<div class="card">{area_note}<table><thead><tr><th>技术领域</th>'
                  f'<th>产品码数</th><th>代表性分类</th></tr></thead><tbody>{area_rows}</tbody>'
                  f'</table></div>') if area_rows
                 else gap_note(data.get("area_gap") or "no_classified_product_code"))

    trial_rows = "".join(
        f'<tr><td>{esc((item.get("start_date") or "—")[:10])}</td>'
        f'<td>{_first_party_link("trial", item.get("nct_id") or "")}</td>'
        f'<td>{esc((item.get("title") or "")[:80])}</td>'
        f'<td class="num">{n(item.get("enrollment") or 0)}</td></tr>'
        for item in (data.get("trial_recent") or [])[:8])
    trial_note = ""
    if trial_rows and data.get("trial_method") == "group":
        trial_note = (f'<p class="muted small">按集团名「{esc(data.get("trial_sponsor") or "")}」'
                      f'匹配，不是这个法人实体的精确统计。</p>')
    trial_html = (f'<div class="card">{trial_note}<table><thead><tr><th>起始</th><th>NCT</th>'
                  f'<th>标题</th><th>入组</th></tr></thead><tbody>{trial_rows}</tbody></table></div>'
                  if trial_rows else gap_note(data.get("trial_gap") or "no_trial_for_this_sponsor", where=str(name)))

    official_rows = "".join(
        f'<tr><td><a href="/trials?q={esc(quote(item.get("nct_id") or ""))}">'
        f'{esc(item.get("nct_id") or "")}</a></td>'
        f'<td><a href="/person?q={esc(quote(item.get("person") or ""))}">{esc(item.get("person") or "")}</a></td>'
        f'<td class="small muted">{esc((item.get("role") or "").replace("_", " ").lower())}</td>'
        f'<td class="small muted">{esc(item.get("affiliation") or "—")}</td></tr>'
        for item in (data.get("officials") or [])[:12])
    official_html = (
        f'<div class="card"><p class="muted small">试验登记里写明的负责人（'
        f'<code>overallOfficials</code>）。每一行都能点回那个 NCT 核对原文；'
        f'这<b>只说明此人在该试验里被登记为负责人</b>，不说明雇佣、推荐或影响力。</p>'
        f'<table><thead><tr><th>试验</th><th>负责人</th><th>角色</th><th>单位</th></tr></thead>'
        f'<tbody>{official_rows}</tbody></table></div>'
        if official_rows
        else gap_note(data.get("official_gap") or "officials_not_imported", where=str(name)))

    _k510_rows = data.get("k510_recent") or []
    if _k510_rows:
        _k510_tr = "".join(
            f'<tr><td><a href="/answer?q={quote(str(k.get("k_number") or ""))}">{esc(str(k.get("k_number") or ""))}</a></td>'
            f'<td>{esc(str(k.get("device_name") or "")[:80])}</td>'
            f'<td>{esc(str(k.get("decision_date") or "")[:10])}</td>'
            f'<td>{esc(str(k.get("product_code") or ""))}</td></tr>'
            for k in _k510_rows if isinstance(k, dict))
        _k510_block = (
            '<h3 id="s1c">1c · 510(k) 批文（雷达 FDA 观测库）</h3>'
            f'<p class="muted small">来源：radar.db 的 openFDA 510(k) 观测，按<b>申请人名称规范化后完全一致</b>匹配本公司名'
            f'（共 {int(data.get("k510_count") or len(_k510_rows))} 件，列出最近 {len(_k510_rows)} 件；批文号可点开查详情）。</p>'
            '<div class="card"><table><thead><tr><th>K 号</th><th>器械</th><th>批准日</th><th>产品码</th></tr></thead>'
            '<tbody>' + _k510_tr + '</tbody></table></div>')
    else:
        _k510_block = ""
    _pma = data.get("pma") or {}
    pma_share_note = ""
    if _pma.get("share") is not None and _pma.get("library_total"):
        # A derived figure stated as derived. 22.6% is 12,971 / 57,478 and appears in no row,
        # so the sentence says what it is a share of; it makes no claim about rank, because this
        # page does not know what other companies hold.
        pma_share_note = (f'<p class="small">全库 <b>{n(_pma["library_total"])}</b> 个 PMA 号里，'
                          f'这家占 <b>{_pma["share"]}%</b>。</p>')

    pma_rows = "".join(
        # Round 211: the table listed eight approval numbers as plain text. A PMA number is not
        # one record - openFDA returns 87 rows for `pma_number:"P790017"` because the FDA keeps
        # amending an approval - so the link goes to the number's page, where every supplement is
        # listed alongside it.
        f'<tr><td>{_first_party_link("pma", item.get("pma_number") or "")}'
        f'{" " + esc(item["supplement"]) if item.get("supplement") else ""}</td>'
        f'<td>{esc((item.get("trade_name") or "")[:70])}</td>'
        f'<td>{esc((item.get("decision_date") or "")[:10])}</td>'
        f'<td class="small muted">{esc(item.get("committee") or "—")}</td></tr>'
        for item in ((data.get("pma") or {}).get("recent") or []))
    pma_method = (data.get("pma") or {}).get("method")
    pma_note = ""
    if pma_rows and pma_method in ("first-word", "distinctive-word"):
        pma_note = (f'<p class="muted small">按申请人名称里的「'
                    f'{esc((data.get("pma") or {}).get("applicant") or "")}」做包含匹配——'
                    f'这是同一集团下的多个法人，不是这一个实体的精确统计。'
                    f'PMA 记录里没有 DUNS，无法像上面的注册表那样精确关联。</p>')
    elif pma_rows:
        pma_note = ('<p class="muted small">按申请人名称精确匹配。PMA 记录里没有 DUNS，'
                    '所以这是名称对上，不是法人实体对上。</p>')
    pma_html = (
        f'<div class="card">{pma_note}<table><thead><tr><th>PMA</th><th>器械</th>'
        f'<th>批准日</th><th>审评委员会</th></tr></thead><tbody>{pma_rows}</tbody></table></div>'
        if pma_rows
        else gap_note(data.get("pma_gap") or "pma_not_imported", where=str(name)))

    paper_rows = "".join(
        f'<tr><td>{esc(str(item.get("year") or "—")[:10])}</td>'
        # Round 316. This printed `paper_id` as plain text, so `/company?q=abbott` carried **five bare PMC
        # ids** - measured on the deployed page: PMC13448854, PMC13182386, PMC13687593, PMC13788349,
        # PMC13655711, each one a row in the 年份 / 编号 / 标题 table. `_paper_link` has resolved both PMC ids
        # and DOIs since round 211 and the device page has used it since; this table never asked.
        #
        # Third instance of exactly this shape, after the patent ids three lines below (round 301) and the
        # trials page's NCT column (round 314): **a table's own identifier column that does not go through the
        # helper.** Papers are cited as evidence, so an id a reader cannot open defeats the column's purpose.
        f'<td>{_paper_link(item.get("paper_id") or "")}</td>'
        f'<td>{esc((item.get("title") or "")[:90])}</td></tr>'
        for item in (data.get("paper_recent") or [])[:8])
    paper_note = ""
    if paper_rows:
        terms = "、".join(esc(t) for t in (data.get("paper_terms") or [])[:4])
        paper_note = (f'<p class="muted small">公司级匹配：论文里出现「{terms}」，'
                      f'不等于研究这台设备。</p>')
    paper_html = (f'<div class="card">{paper_note}<table><thead><tr><th>年份</th><th>编号</th>'
                  f'<th>标题</th></tr></thead><tbody>{paper_rows}</tbody></table></div>'
                  if paper_rows else gap_note(data.get("paper_gap") or "no_paper_mentions_this_device", where=str(name)))

    patent_rows = "".join(
        f'<tr><td>{esc((item.get("patent_date") or "—")[:10])}</td>'
        # Round 301. This printed `patent_id` as plain text, so the company page carried **8 bare patent
        # numbers** per company while the group page had linked them since round 272. Measured by running
        # `first_party_audit._counts` over four real company pages:
        #
        #     MEDTRONIC, INC.                NCT 8/0 · PMA 8/0 · patent 0/8     <- 8 bare
        #     COVIDIEN LP                    NCT 9/0 · PMA 8/0 · patent 0/8
        #     BOSTON SCIENTIFIC CORPORATION  NCT 13/0 · PMA 8/0 · patent 0/8
        #     ZIMMER BIOMET                  NCT 21/0 · PMA 8/0 · patent 0/1
        #
        # The audit had only ever been run against the ten group pages, so the defect sat on the page a
        # reader reaches *first* - the one they land on before they know a group exists.
        f'<td>{_first_party_link("patent", item.get("patent_id") or "")}</td>'
        f'<td>{esc((item.get("title") or "")[:90])}</td></tr>'
        for item in (data.get("patent_recent") or [])[:8])
    patent_note = ""
    if patent_rows and data.get("patent_variants"):
        # The same applicant is written several ways in the documents; say which spellings were merged.
        merged = "、".join(esc(v) for v in (data["patent_variants"] or [])[:4])
        patent_note = (f'<p class="muted small">已合并同一申请人的其他写法：{merged}</p>')
    if patent_rows and data.get("patent_searched_for"):
        patent_note += (f'<p class="muted small">另有 {n(data["patent_searched_for"])} 件是按这个名字'
                        f'搜到、但申请人字段并非本公司的记录，不计入。</p>')
    # Round 65: the group line, labelled as group-level. "Zimmer Biomet Spine" filing a patent is evidence about the
    # group, not about this legal entity, and the page must not launder one into the other.
    group_n = int(data.get("patent_group") or 0)
    if group_n:
        names = "、".join(esc(w) for w in (data.get("patent_group_names") or [])[:3])
        patent_note += (f'<p class="muted small">集团级匹配：另有 {n(group_n)} 条记录属于名称包含本公司的其他法人'
                        f'（{names}{" 等" if group_n > 3 else ""}）——<b>这是按名称包含的匹配，不是法定主体归属</b>，'
                        '所以没有并进上面的数字。</p>')
    # Round 65: the group line used to live inside the "we have rows" branch, so it vanished in exactly the case that
    # needs it most - this legal entity has none and its group does. The empty case now shows both: the gap, and the
    # group fact, both attributed.
    if patent_rows:
        patent_html = (f'<div class="card">{patent_note}<table><thead><tr><th>公开日</th><th>公开号</th>'
                       f'<th>标题</th></tr></thead><tbody>{patent_rows}</tbody></table></div>')
    else:
        patent_html = ('<div class="card">'
                       + gap_note(data.get("patent_gap") or "patent_bulk_tables_absent", where=str(name))
                       + patent_note + '</div>')

    from .watermark import utc_today

    # What the company's brands have reported. Placed after the scale block and before the fields,
    # because an engineer deciding whether to trust a supplier wants this next to their volume.
    brand_shape = data.get("brand_failures") or {}
    if int(brand_shape.get("total") or 0):
        events = brand_shape.get("by_event") or {}
        order = [("Malfunction", "故障"), ("Injury", "伤害"), ("Death", "死亡")]
        bits = " · ".join(f'{label} {n(int(events.get(k) or 0))}'
                          for k, label in order if events.get(k))
        other = int(brand_shape.get("total") or 0) - sum(int(events.get(k) or 0) for k, _ in order)
        if other > 0:
            bits += f' · 其他/未标注 {n(other)}'
        rows = "".join(
            f'<tr><td>{esc(str(item["brand"]))}</td>'
            f'<td class="num">{n(item["reports"])}</td></tr>'
            for item in (brand_shape.get("by_brand") or []))
        brand_failures_block = (
            '<h2>它的品牌报过哪些失效</h2>'
            f'<p class="muted small">用注册表里这家公司的全部 {n(brand_shape.get("brands"))} 个'
            f'品牌名称去匹配 FDA MAUDE，共 {n(brand_shape.get("total"))} 条 —— {bits}。'
            '<b>这是名称匹配，不是法定主体归属</b>：MAUDE 的品牌字段是上报人手写的自由文本，'
            '同一集团的不同法人、同一品牌的不同型号都会混在一起；'
            '而且上报是自愿的，数字大小取决于有多少人在报，不是故障率。要确认某台设备，'
            '看设备档案里按产品码统计的那一份。</p>'
            f'<div class="card"><table><thead><tr><th>品牌</th><th>报告数</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
    elif int(brand_shape.get("brands") or 0):
        # Nothing matched, and that is not the same as "nothing failed". Measured on Stryker GmbH: 59
        # brand names, 18,269 devices, zero matches - the reports for Stryker products sit under the
        # brand strings of its other legal entities, which this page does not claim.
        brand_failures_block = (
            '<h2>它的品牌报过哪些失效</h2>'
            f'<p class="muted small">用注册表里这家公司法人的 {n(brand_shape.get("brands"))} 个品牌'
            '名称去匹配 FDA MAUDE，<b>一条也没有匹配到</b>。这不等于没有失效：MAUDE 的品牌字段记的是'
            '被匹配上的那台设备的品牌，同一集团的其他法人、其他产品线会记在别的品牌名下。'
            '要按产品码看这类报告，去对应的技术领域页。</p>')
    else:
        brand_failures_block = ""

    # Registered devices by year, above the field block: it is the company's own record, not a lead.
    #
    # Drawn as a table, not bars. Measured on Medtronic: one backfill year holds 20,440 devices and the
    # recent years hold 803 / 1,904 / 881, so a bar chart scaled to the peak renders every interesting
    # year as a two-pixel stub. Reading the numbers beats reading a shape that cannot show them.
    years = data.get("device_years") or []
    this_year = str(utc_today())[:4]
    total_years = sum(int(item.get("n") or 0) for item in years)
    if years and total_years:
        peak = max(int(item.get("n") or 0) for item in years) or 1
        peak_year = next(str(item.get("year")) for item in years
                         if int(item.get("n") or 0) == peak)
        rows = "".join(
            f'<tr><td>{esc(str(item.get("year")))}'
            f'{soon_tag(item.get("year"), this_year)}'
            f'</td><td class="num">{n(item.get("n"))}</td>'
            f'<td class="num muted small">{100.0 * int(item.get("n") or 0) / total_years:.1f}%</td></tr>'
            for item in years)
        years_block = (
            '<h2>注册登记按年</h2>'
            f'<p class="muted small">这家公司的设备注册记录按 UDI 发布日期统计，{n(len(years))} 年，'
            f'合计 {n(total_years)} 台，最多一年是 {esc(peak_year)} 的 {n(peak)} 台。'
            '<b>这是 GUDID 的收录时间，不是研发时间</b>——登记可以晚于上市，早年设备也可能被集中补录；'
            '当前年份未满。因此这张表看的是记录节奏，不能当作研发投入的曲线。</p>'
            '<div class="card"><table><thead><tr><th>年份</th><th>注册台数</th><th>占比</th></tr>'
            f'</thead><tbody>{rows}</tbody></table></div>')
    else:
        years_block = ""

    primary = str(data.get("primary_specialty") or "")
    topics = data.get("field_topics") or []
    field_recent = data.get("field_recent") or []
    if primary and (topics or field_recent):
        chips = "".join(
            f'<span class="chip">{esc(str(item.get("term")))}'
            f'<span class="muted small"> {n(item.get("count"))}</span></span>'
            for item in topics)
        rows = "".join(
            f'<tr><td class="muted small">{esc(str(item.get("published_at") or ""))}</td>'
            f'<td><a href="/paper?id={esc(str(item.get("paper_id")))}">'
            f'{esc(str(item.get("title") or "")[:96])}</a></td></tr>'
            for item in field_recent)
        field_block = (
            '<h2>2c · 这些产品所在的领域在谈什么</h2>'
            f'<p class="muted small">它的产品码里 <b>{esc(primary)}</b> 最多'
            f'（{n(data.get("primary_specialty_count"))} 个）。下面是该领域已归档论文的词频与'
            f'最新几篇（<a href="/area?name={esc(primary)}">进该领域</a>）。'
            '这是"论文里出现的词"，不是我们的技术判断。</p>'
            + (f'<div class="chips">{chips}</div>' if chips else '')
            + (f'<div class="card" style="margin-top:10px"><table><thead><tr><th>发表日期</th>'
               f'<th>标题</th></tr></thead><tbody>{rows}</tbody></table></div>'
               if rows else gap_note("no_papers_for_this_specialty"))
            + _company_trend_line(primary, data.get("field_trend") or {}))
    else:
        field_block = ""

    body = f"""
{_crumbs([("首页", "/"), (name, "")])}
<p class="small muted"><a href="/">← 重新查询</a></p>
<h1>{esc(name)}</h1>{_company_verdict(data)}<p class="lede">{esc(data.get("matched_by") or "")} · DUNS {esc(data.get("labeler_duns") or "—")}
 · <a href="/compare?q={esc(quote(name))}">与其他公司对比</a></p>
{_same_name_family_block(data.get("query") or name, data.get("same_name_family") or [])}
<p class="small muted">导出：<a href="/download?kind=company&format=md&q={esc(quote(str(name)))}">Markdown</a>
 · <a href="/download?kind=company&format=csv&q={esc(quote(str(name)))}">CSV</a>
 · <a href="/download?kind=company&format=json&q={esc(quote(str(name)))}">JSON</a></p>
<div class="grid">{stats}</div>

<h2>1 · 它注册了哪些器械</h2><p class="muted small">来源：FDA UDI 设备注册表。点击品牌进入设备档案。{_brand_cut_note(data.get("brands") or [], data.get("brands_total"))}</p>{brand_html}
{recent_trials_html}
<p class="muted small">产品码（{n(len(codes))} 个，前 20）：
{esc("、".join(codes[:20]) or "—")}</p>

<h2>1b · 高风险批准（PMA）</h2>
<p class="muted small">来源：openFDA <code>device/pma</code>。510(k) 覆盖中低风险器械，
这里是被批准上市的高风险器械——植入物、起搏器、瓣膜、人工关节。
「补遗」是批准之后的一次变更申请，同一个 PMA 号下会有很多条。</p>
{pma_share_note}
{pma_html}
{_k510_block}

<h2>2 · 它在哪些技术方向上有公开证据</h2>
<p class="muted small">来自科技地图：每个方向一条，点进去看具体出处。</p>
{topic_html}

{_maude_coverage_note(data.get("maude_coverage") or {})}
{brand_failures_block}{data.get("maude_scope_note") or ""}
{years_block}
<h2>2b · 它在哪些技术领域注册了产品</h2>
<p class="muted small">按 FDA 产品码分类统计——<b>这是"注册了什么"，不是"发表了什么"</b>，
和上面那段（科技地图）回答的是不同的问题，不能混用。</p>
{area_html}

{_company_rank_block(data.get("code_ranks") or {}, len(codes))}

{field_block}
<h2 id="s3">3 · 在研试验</h2>
<p class="muted small">来源：ClinicalTrials.gov。这是"正在做什么"，不是"做成了什么"。
<!-- Round 66: /answer reports 274 for 「Biomet」 and this section reports 200, and both were right by their own rule -
     one counts any trial whose title or sponsor contains the word, the other the trials fetched under this name's query
     key. Two pages disagreeing without saying why is the defect, so the rule is printed here. -->
这里按<b>抓取时用的申办方查询名</b>归类（原名「{esc(str(data.get("trial_sponsor") or ""))}」），
所以它和 <a href="/answer?q={quote(str(name))}">四条线并排</a>里的数字可以不同——那一页数的是
「标题或申办方里出现这个词」，不分状态。</p>
{trial_html}

<h3>3b · 这些试验登记的研究负责人</h3>
{official_html}

<h2>4 · 相关论文</h2>
{paper_html}

<h2>5 · 专利</h2>
{patent_html}
"""
    # Round 65: when the reader typed a Chinese name the alias table resolved, say which English record the numbers belong to - the same sentence
    # /search has used since round 192, so the two entry points do not explain the same translation differently.
    alias_note = _alias_note(alias_from, str(name)) if alias_from else ""
    # Round 286. The entity page was a dead end: a reader arriving from a search lands on one legal
    # entity - `MEDTRONIC, INC.` - and the question they actually have is about the group. `for_entity`
    # has been in `groups.py` since round 269 and **nothing called it**, so my `/company` page rendered
    # `MEDTRONIC, INC.` with zero mentions of 集团 and no way up. Measured 2026-12-05:
    #
    #     pages.py  for_entity : 0 occurrences
    #     deployed line         : 1, inside a block its round 70 added for exactly this
    #
    # The link names the group and its size so the choice is informed rather than a bare arrow.
    try:
        from . import groups as _entity_groups

        _entity_group = _entity_groups.for_entity(str(name))
    except Exception as error:  # noqa: BLE001 - one link fewer, never a broken page
        quiet.note("render@group-link", error)
        _entity_group = None
    if _entity_group is not None:
        alias_note += (f'<p class="small muted">这只是 '
                       f'<a href="/company?q={quote(_entity_group.key)}">'
                       f'{esc(_entity_group.label)} 集团</a> 的一个法人——'
                       f'集团页把名下各家法人、510(k)/PMA、失效与试验放在一起看。</p>')
    from . import my_radar as _my_radar
    _mr_follow = _my_radar.company_follow_html(str(name), str(data.get("labeler_duns") or ""))
    return layout(title=f"{name} · MedRadar", active="company",
                  meta=(f'<meta name="medradar-brands-shown" content="{len(data.get("brands") or [])}">'
                        f'<meta name="medradar-brands-total" content="{int(data.get("brands_total") or 0)}">'),
                  body=_mr_follow + alias_note + body,
                  scripts=_my_radar.COMPANY_FOLLOW_SCRIPT)


def _scope_age(computed_at: Any) -> dict[str, str] | None:
    """How old the precomputed scope table is.

    Round 74: the thresholds and the wording moved to `freshness` - one vocabulary for every age on the site, because three
    copies would drift the way the cooldown default did in round 55.
    """
    from .freshness import hours_since, parse, phrase

    when = parse(computed_at)
    if when is None:
        return None
    return {"when": when.strftime("%Y-%m-%d %H:%M"), "phrase": phrase(hours_since(computed_at))}


def _selfcheck_history_block(radar_dir: Any = None) -> str:
    """Which self-check item has been failing, and when - the part a live status cannot tell you.

    Round 87. The page shows the current verdict of 18 checks. A check that is green now may have been red an hour ago, and
    the next person looking has no way to tell. This reads the recorded runs and shows only the items that were not passes,
    so the block is empty when everything has been fine.
    """
    import os as _os

    try:
        from .selfcheck_history import summary as _summary  # type: ignore[import-not-found]
    except ImportError:
        import sys as _sys
        from pathlib import Path as _P

        tools = _P(__file__).resolve().parents[2] / "tools"
        if str(tools) not in _sys.path:
            _sys.path.insert(0, str(tools))
        try:
            from selfcheck_history import summary as _summary  # type: ignore[import-not-found]
        except ImportError:
            return ""

    # `Path("")` is truthy and stringifies to ".", so a caller that passes it sent us to the process's working directory -
    # where there is of course no history file, and the block announced "还没有自检历史" while the file sat in the radar
    # directory. Treat the empty forms as "not given".
    base = str(radar_dir or "").strip()
    if base in ("", "."):
        base = str(_os.environ.get("MEDRADAR_RADAR_DIR") or "").strip() or ""
    base = base or None
    try:
        report = _summary(base)
    except Exception as error:  # noqa: BLE001 - the block is optional
        return f'<p class="small muted">自检历史读不出来（{type(error).__name__}）。</p>'
    if not report.get("available"):
        return ('<p class="small muted">还没有自检历史。'
                '跑一次 <code>tools/selfcheck.py --record</code> 就有了——'
                '在那之前，这一块只说"没有记录"，不替它说"一直很好"。</p>')

    trouble = [item for item in report["items"] if item["fails"] or item["unknown"]]
    if not trouble:
        return (f'<p class="small muted">最近 {n(report["runs"])} 次自检（{esc(str(report["oldest"])[:16])} → '
                f'{esc(str(report["newest"])[:16])}）里，每一项都是通过的。</p>')
    def _unknown_cell(item: Mapping[str, Any]) -> str:
        # Round 92: "说不了 5 次" answers nothing on its own. The reason decides whether the item is waiting for a run,
        # blocked by the network, or simply never able to judge - and the last case means it is not a check.
        reasons = item.get("unknown_reasons") or {}
        if not reasons:
            return n(item["unknown"])
        parts = "、".join(f"{esc(str(label))} {n(count)}"
                          for label, count in sorted(reasons.items(), key=lambda kv: -kv[1]))
        mark = ('<br><b>常态给不出结论</b>——它现在不是检查，是装饰' if item.get("decorative") else "")
        return f'{n(item["unknown"])}<br><span class="small muted">{parts}</span>{mark}'

    rows = "".join(
        f'<tr><td>{esc(item["name"])}</td>'
        f'<td class="num">{n(item["fails"])}</td>'
        f'<td class="num">{_unknown_cell(item)}</td>'
        f'<td class="small">{esc(str(item["last_fail"] or "—")[:16])}</td>'
        f'<td class="small muted">{esc(item["last_detail"][:60])}</td></tr>'
        for item in trouble)
    return (f'<p class="small">最近 {n(report["runs"])} 次自检里，这些项没有一直通过——'
            '<b>现在可能是绿的，红过这件事仍然算数</b>。</p>'
            '<div class="card"><table><thead><tr><th>检查项</th><th>失败次数</th><th>说不了</th>'
            f'<th>最近一次失败</th><th>它当时怎么说</th></tr></thead><tbody>{rows}</tbody></table></div>')


#: What the nightly patent step actually passes. Asserted against `deploy/preprint_nightly.sh` by a test: a page that promises
#: "the next three companies" while the script asks for a different number is worse than a page that says nothing.
NIGHTLY_COMPANIES = 3
NIGHTLY_PAGES = 8
NIGHTLY_MAX_REQUESTS = 26

#: freshness table name -> the Chinese label the consistency checker uses.
_TABLE_LABELS: dict[str, str] = {
    "maude_code_scope": "产品码口径（表）",
    "failure_sweep": "失效窗口扫描（表）",
    "product_code_class": "产品码口径（表）",
    "specialty_stats": "领域分布",
}


def _window_state(radar_dir: Any = None, *, recent: int = 96) -> dict[str, Any]:
    """What the quarter-hourly probes say about the door: how many attempts, how many found it open.

    Round 162.「连续零净增」 has two very different causes and they call for opposite actions: the source is shut (wait, or find another
    source) or the source is open and we still gain nothing (the fetching or the parsing is wrong). The probes are the only thing that
    can tell them apart, so their verdict is read once, here, and used by both the block and the stop rule.
    """
    import json as _json
    from pathlib import Path as _P

    out = {"available": False, "samples": 0, "opened": 0, "requests": 0, "net": 0,
           "last_open": "", "hours": {}}
    try:
        from .paper_abstract import default_radar_dir

        base = Path(str(radar_dir)) if radar_dir not in (None, "", ".") else default_radar_dir()
        log = _P(base) / "patent_window.jsonl"
        if not log.is_file():
            return out
        rows = []
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = _json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    except Exception:  # noqa: BLE001 - the caller renders without it
        return out
    rows = rows[-recent:]
    if not rows:
        return out
    hours: dict[str, int] = {}
    for row in rows:
        stamp = str(row.get("at") or "")
        if len(stamp) >= 13:
            hours[stamp[11:13]] = hours.get(stamp[11:13], 0) + 1
    opened = [row for row in rows if int(row.get("rows") or 0) > 0 or int(row.get("net") or 0) > 0]
    # Round 163: the probe adapts - a bigger slice after an open window, a cheap one after a shut one. Reporting the split is what
    # makes "how much came from seizing a window" answerable instead of inferred.
    seize = [row for row in rows if str(row.get("mode") or "") == "seize"]
    # Round 187: measured on the box - of 75 probes, only 85 requests were sent in total and the last three sent **none**, because the tool
    # skipped every company 「in cooldown」. Those rows were being counted as attempts, so 「门开 0 次」 mixed "the door was shut" with "we never
    # knocked". `knocks` counts only rows that actually sent a request; `cooldown` rows are their own thing and carry the eligible time.
    knocks = [row for row in rows if int(row.get("requests") or 0) > 0]
    cooling = [row for row in rows if str(row.get("mode") or "") == "cooldown"]
    out.update({
        "available": True, "samples": len(rows), "opened": len(opened),
        "knocks": len(knocks),
        "cooldown": len(cooling),
        "eligible": str(cooling[-1].get("eligible") or "") if cooling else "",
        "requests": sum(int(row.get("requests") or 0) for row in rows),
        "net": sum(int(row.get("net") or 0) for row in rows),
        "last_open": str(opened[-1].get("at") or "") if opened else "",
        "seize": len(seize),
        "seize_net": sum(int(row.get("net") or 0) for row in seize),
        "hours": hours,
    })
    return out


def _patent_window_block(radar_dir: Any = None) -> str:
    """How often the patent source's window is actually open, and what the probes brought back.

    Round 161. Measured 2026-12-02: the source answered 200 at 02:52, then 500, then 503 to the same requests minutes later. The nightly
    spends three attempts inside one fixed half-hour, so it catches an open window by luck - which is what twenty-one zero nights look
    like. A cheap quarter-hourly probe records every attempt, open or shut, so the page can state the real duty cycle instead of guessing.
    """
    state = _window_state(radar_dir)
    if not state.get("available"):
        return ""
    samples = int(state["samples"])
    opened = int(state["opened"])
    knocks = int(state.get("knocks") or 0)
    # The denominator is knocks, not rows: a cooldown row proves nothing about the door and must not dilute (or inflate) the rate.
    share = int(round(opened * 100 / knocks)) if knocks else 0
    if knocks < 24:
        # A day is 96 probes; anything less cannot describe a daily pattern, and saying "0%" over two attempts would be a lie by
        # precision. Round 162.
        verdict = (f'样本只有 {n(samples)} 次（一天应有约 96 次）——还不足以下「门多久开一次」的结论，'
                   '这里只报事实，不给结论。')
    elif share < 20:
        verdict = "窗口大部分时间是关的——这就是二十一夜零净增的样子，不是抓得不够努力"
    else:
        verdict = "窗口开着的时间不少，值得继续按这个节奏探"
    hours = state.get("hours") or {}
    hour_line = ""
    if knocks >= 24 and hours:
        spans = "、".join(f'{hour} 时×{n(count)}' for hour, count in sorted(hours.items())[:8])
        hour_line = f'<p class="small muted">按小时分布（取样覆盖到的时段）：{esc(spans)}。样本多了才谈得上「门几点开」。</p>'
    return ('<h2 id="patent-window">窗口探测：这扇门多久开一次</h2>'
            f'<p class="small">最近 {n(samples)} 条探测记录（每 15 分钟一次），其中 <b>{n(knocks)} 次真的发了请求</b>：'
            f'<b>{n(opened)} 次门是开的（{share}%）</b>，共花 {n(int(state["requests"]))} 次请求，'
            f'带回 {n(int(state["net"]))} 条新的申请人记录。{verdict}</p>'
            + (f'<p class="small muted">另有 {n(int(state.get("cooldown") or 0))} 条记录<b>一次请求都没发</b>——'
               f'源方被挡后的冷却期还没过（最早可再试 {esc(str(state.get("eligible") or "")[:16].replace("T", " "))}）。'
               '这些记录不再算进「门开 0 次」：没敲门不等于门关着。</p>'
               if state.get("cooldown") else "")
            + hour_line +
            (f'<p class="small muted">其中 {n(int(state.get("seize") or 0))} 次是「上一次门开着」后的加量探测'
             f'（带回 {n(int(state.get("seize_net") or 0))} 条）；其余是廉价探测——门关着时一次只花一两秒。</p>'
             if state.get("seize") else "") +
            '<p class="muted small">探测是廉价且自限的：<b>门关着时 1 家公司 1 页、最多 2 次请求</b>'
            '（实测：19 次关着时的探测白花了 62 次请求，所以把每次的代价压到 1 次）；'
            '<b>门开着时连续抢片，每片 2 家公司 8 页、最多 20 次请求，最多 4 片</b>，第一次被拒就停。'
            '每次探测都记账，开与不开都记——这样「门多久开一次」是量出来的，不是猜的。</p>')


def _export_size_block(radar_dir: Any = None) -> str:
    """What the public entry will actually hand out, in megabytes, measured.

    Round 171. With the credential prompt off, `/download?kind=trials&format=json` answers 1.29 MB in 0.13 s. Nothing is hidden (the export
    links are on the pages), but "we never measured the size of the public export" is the gap that turns growth into an incident. The
    numbers here come from `tools/export_sizes.py`; when they move, the block moves with them.
    """
    import json as _json
    from pathlib import Path as _P

    try:
        from .paper_abstract import default_radar_dir

        base = Path(str(radar_dir)) if radar_dir not in (None, "", ".") else default_radar_dir()
        report = _json.loads((_P(base) / "export_sizes.json").read_text(encoding="utf-8"))
        exports = report.get("exports") or []
    except Exception:  # noqa: BLE001 - the block renders without it
        return ""
    rows = []
    for item in exports:
        url = str(item.get("url") or "")
        kind = url.split("kind=")[-1].split("&")[0]
        # Show the query string only. The first version stripped "/download?" from the **full** URL and printed
        # `http://127.0.0.1:8791kind=...` - a local address leaking into a public page.
        query = url.split("/download?", 1)[-1] if "/download?" in url else url
        rows.append(f'<tr><td>{esc(kind)}</td><td class="num">{n(round(int(item.get("bytes") or 0) / 1024))} KB</td>'
                    f'<td class="small muted">?{esc(query)}</td></tr>')
    if not rows:
        return ""
    largest = int(report.get("largest_export_bytes") or 0)
    return ('<h3 id="export-sizes">公开导出有多大：量过的数</h3>'
            f'<p class="small">这份站点现在是匿名的，导出链接也公开。<b>最大的一个导出现在是 '
            f'{largest / 1024 / 1024:.2f} MB，没有按条数截断</b>——所以"公开"在这里是字面意思，不是「看得到但拿不走」。</p>'
            '<div class="card"><table><thead><tr><th>导出</th><th>体积</th><th>参数</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            f'<p class="muted small">测量于 {esc(str(report.get("measured_at") or "")[:16].replace("T", " "))}，'
            '由 <code>tools/export_sizes.py</code> 走 loopback 实测；体积随数据增长，下一次测量会把它带上来。'
            '如果你要的是「能读但不能整库拿走」，这一条现在不成立——需要的是限流之外的另一道限制，而不是装作没有。</p>')


def _patent_group_block(lane: Mapping[str, Any] | None = None) -> str:
    """How the assignee count folds into corporate groups - and how little of it the hand-written map covers.

    Round 164, clause (6)'s 「集团级匹配标注」. Two assignee names can belong to one group (MEDOS and MEDOS INTERNATIONAL S RL; TYCO
    HEALTHCARE and COVIDIEN under Medtronic), and adding them together silently would invent a bigger holder than the documents show. The
    map is small and hand-checked, so its coverage is printed next to its result - 「我们合成 7 个集团」 means nothing without 「表只覆盖
    11 / 181 家」.
    """
    try:
        from tools.group_attribution import report as _group_report

        data = _group_report()
    except Exception:  # noqa: BLE001 - the block renders without it
        return ""
    rows = []
    for group, count in list(data["by_group"].items())[:6]:
        members = "、".join(data["members"][group])
        rows.append(f'<tr><td>{esc(group)}</td><td class="num">{n(count)}</td>'
                    f'<td class="small muted">{esc(members)}</td></tr>')
    if not rows:
        return ""
    unused = data.get("unused_keys") or []
    return ('<h3 id="patent-groups">集团归属：人工表覆盖了多少</h3>'
            f'<p class="small">受让人 {n(int(data["total_orgs"]))} 家里，<b>只有 {n(int(data["mapped_orgs"]))} 家'
            f'（{n(int(data["coverage_share"]))}%）进了这张人工表</b>，合成 {n(int(data["groups"]))} 个集团；'
            '表外的一律按独立实体计，不做推断——把子公司的专利算到母公司头上，和把检索命中算成申请人记录是同一种错。</p>'
            '<div class="card"><table><thead><tr><th>集团</th><th>申请人记录</th><th>表里的实体</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            + (f'<p class="small muted">表里还有 {n(len(unused))} 个键在库中不存在（这些实体本部署从未抓到）：'
               f'{esc("、".join(unused))}——表比数据多，也是要写出来的。</p>' if unused else ""))


def _patent_stop_rule(streak: int, since: str = "", gaps: int = 0, door: Mapping[str, Any] | None = None) -> str:
    """State the stop rule and where the lane stands against it.

    Round 158. 「连续 9 夜零净增」 is a number; without a rule it is just a mood. This says the threshold, how far along the run is, and
    what happens when it is reached - so a stalled lane gets a decision instead of an open-ended wait, and a window that reopens is
    caught by the same three attempts a night that have been trying all along.
    """
    from .coverage import PATENT_STOP_AFTER_NIGHTS as threshold

    if streak <= 0:
        return f'<p class="small muted">停止判据：连续 {n(threshold)} 夜零净增就不再把它当「慢」，当「停了」。现在没有连续为零的夜。</p>'
    if streak >= threshold:
        return (f'<p class="small"><b class="warn">已触发停止判据</b>：连续 {n(streak)} 夜零净增（自 '
                f'{esc(since)} 起），阈值 {n(threshold)} 夜。这条按公司名抓取的路径应当标为「暂停等待可用源」，'
                '而不是继续按每晚 3 家排期——排期表上一个不会涨的数，比空着更误导。</p>')
    left = threshold - streak
    # Round 162: two causes, two diagnoses. Door shut → wait for the window or find another source. Door open and still nothing →
    # the fault is on our side (the query, the parsing, the coverage), and waiting will never fix it.
    door_note = ""
    state = dict(door or {})
    if state.get("available") and int(state.get("samples") or 0) >= 24:
        if int(state.get("opened") or 0) > 0 and int(state.get("net") or 0) == 0:
            door_note = (f'探测显示这扇门在最近 {n(int(state["samples"]))} 次里有 {n(int(state["opened"]))} 次是开的，'
                         f'却一条新记录也没带回——那不是窗口问题，是<b>抓取或解析出了问题</b>，等着不会好。')
        elif int(state.get("opened") or 0) == 0:
            door_note = (f'同一批探测里门一次都没开——所以「零净增」的成因是源关着，不是我们没抓。')
    gap_note = ('' if not gaps else
                f'另有 {n(gaps)} 夜<b>开始了却没走到专利步骤</b>——它们同样没有产出，所以一并算在这条判据里'
                '（只数走到专利步骤的夜，一条连崩溃的产线可以永远触发不了判据）。')
    return (f'<p class="small">停止判据：连续 {n(threshold)} 夜零净增就把这条路径标为「暂停」。现在是 {n(streak)} 夜'
            f'（自 {esc(since)} 起），还差 <b>{n(left)}</b> 夜——到那时不再按每晚 3 家排期，改为等一个能应答的源。'
            f'{gap_note}'
            f'{"<br>" + door_note if door_note else ""}</p>')


def _patent_nights_block(nights: Sequence[Mapping[str, Any]] | None = None) -> str:
    """Night by night: how many requests the source took, what they returned, how many it refused.

    Round 105. The patent lane prints a total and, since round 97, net-per-request - but only as one number over all recorded
    nights. "The source gives us nothing" and "the source took 26 requests and refused 26" are different facts, and only a
    per-night table shows which one is true this week.
    """
    rows = list(nights or [])
    if not rows:
        return ""
    # Round 143: what the night is *supposed* to spend, next to what it did. Until round 141 nothing recorded the spend at all, so a
    # 「净增 0」 night was equally consistent with "the window was shut" and "we never knocked". This paragraph makes the plan explicit
    # and, when no night has a budget yet, says so instead of printing an empty comparison.
    recorded = [item for item in rows if item.get("requests")]
    plan = (f'计划：每晚 {n(NIGHTLY_COMPANIES)} 家 × {n(NIGHTLY_PAGES)} 页，请求上限 {n(NIGHTLY_MAX_REQUESTS)} 次'
            '（`deploy/preprint_nightly.sh` 的实参）')
    if not recorded:
        plan += ('。<b>但还没有一夜把它实际花了多少记下来</b>——第 141 轮起才会写；'
                 '在那之前的「净增 0」既可能是窗口关着，也可能是根本没去敲。')
    else:
        last = recorded[-1]
        spent = int(last.get("requests") or 0)
        blocked = int(last.get("blocked") or 0)
        net = int(last.get("net") or 0)
        if blocked >= spent and spent:
            verdict = f'<b>最近一夜 {spent} 次请求全部被挡</b>——窗口关着，不是抓得浅'
        elif net > 0:
            verdict = f'最近一夜 {spent} 次请求、被挡 {blocked} 次、净增 <b>{n(net)}</b> 条'
        else:
            verdict = f'最近一夜 {spent} 次请求、被挡 {blocked} 次、净增 0——窗口开着，但这一夜没带回新东西'
        share = int(round(spent * 100 / max(1, NIGHTLY_MAX_REQUESTS)))
        # Round 167: the share needs its two inputs named. Measured on the first real night: 48 requests against a 13-request plan is
        # 369%, and 「用掉上限的 369%」 without saying what the cap is or where it comes from reads as a typo rather than as an overrun.
        plan += (f'。{verdict}——用掉上限的 {share}%'
                 f'（{spent} 次 / 上限 {n(NIGHTLY_MAX_REQUESTS)} 次；上限是脚本里的常量 NIGHTLY_MAX_REQUESTS，'
                 '不是按公司数算出来的）')
    streak, since = _zero_streak([night for night in rows if not night.get("dry")])
    # Round 160: runs that started and never reached the patent step are part of the same drought; counting only the nights that
    # reached it let a permanent crash sit below the threshold forever.
    gaps = 0
    try:
        from .nightly import attempted_nights as _attempted

        gaps = len([night for night in _attempted().get("nights") or []
                    if not night.get("reached_patent") and not night.get("dry")
                    and str(night.get("run") or "") > since])
    except Exception:  # noqa: BLE001 - the rule renders without it
        gaps = 0
    rule = _patent_stop_rule(streak, since, gaps, _window_state())
    cells = []
    for item in rows[-10:]:
        requests = item.get("requests")
        # A night that predates the budget shows a dash, not a zero: it did not spend zero requests, it did not record them.
        spent = f'{n(int(requests))}' if requests else "—"
        blocked = f'{n(int(item.get("blocked") or 0))}' if requests else "—"
        net = int(item.get("net") or 0)
        # Order matters: a rehearsal is a rehearsal whatever its net says, and a night where every request was refused is
        # the source being shut, not the lane being slow.
        if item.get("dry"):
            mark = "演练（不算产能）"
        elif net > 0:
            mark = "<b>有净增</b>"
        elif requests and int(item.get("blocked") or 0) >= int(requests):
            mark = "窗口关着"
        else:
            mark = "净增 0"
        cells.append(f'<tr><td class="small">{esc(str(item.get("run") or "")[5:16])}</td>'
                     f'<td class="num">{spent}</td><td class="num">{blocked}</td>'
                     f'<td class="num">{n(net)}</td><td class="small">{mark}</td></tr>')
    return ('<h2 id="patent-nights">专利抓取：按晚</h2>'
            f'<p class="small">{plan}</p>'
            '<p class="muted small">每一次夜间运行的请求数、被源挡掉多少、净增多少。'
            '<b>没有记请求数的夜晚显示 —</b>——那时还没有预算，不等于那里消耗了 0 次。</p>'
            + rule +
            '<div class="card"><table><thead><tr><th>开始</th><th>请求</th><th>被挡</th><th>净增</th><th>判定</th></tr></thead>'
            f'<tbody>{"".join(cells)}</tbody></table></div>')


def _patent_pending(reference: Any, *, limit: int = 50) -> dict[str, Any]:
    """The companies a patent request would go to next, with each one's state.

    Round 110. The coverage page states the gap as 「还差 827 家，413 晚」 - a number nobody can act on. The three rules that
    decide *which* company comes next already exist in `tools/google_patents.py`: rank by clearances (device count rewards
    distributors - Cardinal Health holds 383,755 devices and one clearance), skip what is covered, skip what the source is still
    refusing. This reuses those three, so the list cannot describe a different order from the one the batch follows.
    """
    try:
        import sys as _sys
        from pathlib import Path as _P

        root = _P(__file__).resolve().parents[2]
        if str(root) not in _sys.path:
            _sys.path.insert(0, str(root))
        from tools.google_patents import cooldown_map, covered_assignees, top_assignees
        # The normaliser lives in `patents_bulk` as `_norm`; the first version imported it from `patent_status`, where it does
        # not exist, and the bare `except` below turned that ImportError into "取不到排序规则" on the live page.
        from medradar.radar.patents_bulk import _norm as _norm_name
    except Exception as error:  # noqa: BLE001 - the page renders without the list
        return {"available": False, "rows": [],
                "reason": f"取不到抓取工具里的排序规则（{type(error).__name__}）"}

    try:
        covered = covered_assignees(reference)
        cooling = cooldown_map(reference)
        names = top_assignees(reference, limit * 6)
    except Exception as error:  # noqa: BLE001
        return {"available": False, "rows": [], "reason": f"读注册表失败（{type(error).__name__}）"}

    rows: list[dict[str, Any]] = []
    for name in names:
        key = _norm_name(name)
        if key in covered:
            state = "已覆盖"
        elif key in cooling:
            state = "冷却中（源最近拒绝过）"
        else:
            state = "待抓"
        rows.append({"name": name, "state": state})
        if len(rows) >= limit:
            break
    # Round 112: the list said what is left, not what happens next. The nightly takes the first N pending companies in this
    # same order, so those are the slots - and marking them turns 「413 晚」 into "these three tonight".
    slots = 0
    for row in rows:
        if row["state"] != "待抓":
            continue
        if slots < NIGHTLY_COMPANIES:
            row["state"] = f"下一夜（第 {slots + 1} 家）"
            slots += 1
    pending = [row for row in rows if row["state"].startswith("待抓")]
    return {"available": True, "rows": rows, "pending": len(pending), "slots": slots,
            "companies": NIGHTLY_COMPANIES, "requests": NIGHTLY_MAX_REQUESTS, "pages": NIGHTLY_PAGES,
            "reason": ""}


def _patent_pending_block(state: Mapping[str, Any] | None) -> str:
    """The list itself. A gap with 827 names in it should be a queue, not a number."""
    data = dict(state or {})
    if not data.get("available"):
        return (f'<p class="small muted">待抓清单算不出来：{esc(str(data.get("reason") or "未知原因"))}。</p>'
                if data else "")
    rows = data.get("rows") or []
    if not rows:
        return '<p class="small muted">没有可列的公司——注册表读不到，或全部已覆盖。</p>'
    cells = "".join(
        f'<tr><td class="small">{esc(str(row["name"]))}</td>'
        f'<td class="small">{esc(str(row["state"]))}</td></tr>'
        for row in rows)
    return ('<h2 id="patent-queue">下一批去哪几家</h2>'
            f'<p class="muted small">按「批文数」而不是器械数排序：器械数会奖励分销商——Cardinal Health 200 有 383,755 台器械、'
            f'却只有 <b>1 份批文</b>。下表最多 {n(len(rows))} 家，其中 <b>{n(int(data.get("pending") or 0))}</b> 家是待抓。'
            '「已覆盖」是已经有申请人记录，「冷却中」是源最近拒绝过、还没到重试时间。</p>'
            # Round 121: the unit, because 「1 份批文」 has three device rows under it - a reader running count(*) gets 3 and
            # would be right to call the sentence wrong. And the command, because this number was measured once by hand.
            '<p class="small muted">这里的「批文」按 submission 去重（这条标签下有 3 条器械记录）；'
            '这几个数是一次性手测的，重测命令在 <code>tools/remeasure.py</code>——离线的那条每次自检都会重跑。</p>'
            # Round 112: the arithmetic becomes an action. The nightly takes the first blocked-free names in exactly this
            # order, so 「下一夜」 in the table and the batch's argument list describe one decision, not two.
            + (f'<p class="small">下一夜会抓其中 <b>{n(int(data.get("slots") or 0))}</b> 家'
               f'（脚本参数：{n(int(data.get("companies") or 0))} 家 × {n(int(data.get("pages") or 0))} 页，'
               f'请求上限 {n(int(data.get("requests") or 0))} 次）。「冷却中」的会被跳过——源最近拒绝过它，'
               '换一家比再问一次划算。</p>' if data.get("slots") else "")
            + f'<div class="card"><table><thead><tr><th>公司</th><th>状态</th></tr></thead><tbody>{cells}</tbody></table></div>')


#: What the nightly abstract step actually passes. Kept here so the page can say how many records are queued, and asserted
#: against `deploy/preprint_nightly.sh` by a test - a number on a page that nothing checks is a number that will drift.
RETRY_LIMIT = 40
RECHECK_ABSENT = 5
ABSENT_AGE_DAYS = 7


def _retry_schedule(rows: Sequence[Mapping[str, Any]], abstracts: Mapping[str, Any]) -> dict[str, Any]:
    """How many records the next nightly will actually attempt - 「会重试」 as a number instead of a promise.

    Round 111. The page has said 「夜间任务按节奏重试，每次 40 条」 since round 95, and never said whether *these* records are
    among them. The step asks at most `RETRY_LIMIT` records that have neither an abstract nor a fresh "source has none"
    marker, and separately re-checks `RECHECK_ABSENT` older absences.
    """
    from .paper_abstract import lookup as _lookup, lookup_absent as _lookup_absent

    waited = 0        # no abstract, no marker: the queue proper
    marked = 0        # marked absent, marker older than the age gate: re-check candidates
    fresh = 0         # marked absent recently: not asked again until the gate passes
    for item in rows:
        ident, doi = str(item.get("identifier") or ""), str(item.get("doi") or "")
        if _lookup(abstracts, identifier=ident, doi=doi):
            continue
        marker = _lookup_absent(abstracts, identifier=ident, doi=doi)
        if not marker:
            waited += 1
            continue
        epoch = float(marker.get("fetched_at_epoch") or 0)
        import time as _time

        age_days = (_time.time() - epoch) / 86400.0 if epoch else 999.0
        if age_days >= ABSENT_AGE_DAYS:
            marked += 1
        else:
            fresh += 1
    return {"queued": waited, "will_try": min(RETRY_LIMIT, waited),
            "recheck_candidates": marked, "will_recheck": min(RECHECK_ABSENT, marked),
            "waiting_for_age_gate": fresh, "limit": RETRY_LIMIT,
            "recheck": RECHECK_ABSENT, "age_days": ABSENT_AGE_DAYS}


def _last_green_block(radar_dir: Any = None) -> str:
    """When the checks last ran with zero failures, and which commit that was.

    Round 132. `/ops` listed the checks and their state, which answers "is it passing now". It never said when it *last* was, or
    against which release - and a green run from another commit says nothing about the one deployed. Both halves travel together,
    and when they differ the block says so.
    """
    try:
        import sys as _sys
        from pathlib import Path as _P

        root = _P(__file__).resolve().parents[2]
        if str(root) not in _sys.path:
            _sys.path.insert(0, str(root))
        from tools.selfcheck_history import history_path, summary as history_summary

        path = history_path(str(radar_dir) if radar_dir not in (None, "", ".") else None)
        if not path.is_file():
            return ""
        import json as _json

        entries = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = _json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                entries.append(row)
        if not entries:
            return ""
        greens = [row for row in entries if int(row.get("failed") or 0) == 0]
        if not greens:
            return ""
        last = greens[-1]
        when = str(last.get("at") or "")[:16].replace("T", " ")
        sha = str(last.get("sha") or "").strip()
        total = int(last.get("total") or 0)
        unknown = int(last.get("unknown") or 0)
        # The deployed commit, for comparison. A missing stamp is not an error here; it just cannot be compared.
        current = ""
        # The stamp lives in the radar root, while this file sits four levels deeper inside `releases/<tag>/medradar/radar/`. The first
        # version looked only at parents[2] (= `releases`) and always came up empty - which the page then reported as 「读不到」, honest
        # but useless. Search upward, the same way `tools/selfcheck_history.py` does.
        for parent in list(_P(root).parents)[:6]:
            candidate = parent / "DEPLOYED_SHA"
            try:
                if candidate.is_file():
                    current = candidate.read_text(encoding="utf-8").strip()[:40]
                    if current:
                        break
            except OSError:
                continue
        parts = [f'最近一次 <b>0 失败</b>：{esc(when)}（{n(total)} 项检查，{n(unknown)} 项说不了）']
        if sha:
            parts.append(f'当时部署的是 <code>{esc(sha[:7])}</code>')
            if not current:
                # Round 153: an unreadable stamp used to fall into the "same version" branch and claim something it could not know.
                parts.append('读不到当前部署戳记，无法比较')
            elif not sha.startswith(current[:7]) and not current.startswith(sha[:7]):
                parts.append(f'<b class="warn">现在跑的是 {esc(current[:7])}——这次全绿不覆盖当前版本</b>')
            else:
                parts.append('就是当前这一版')
        else:
            parts.append('那条记录没有版本戳记，所以对不上现在跑的是哪一版')

        # Round 153: a system that is failing right now must not open with its last green run. Measured on the box: three consecutive
        # records had failed=1 while this line still read 「最近一次 0 失败」 - true about the past, misleading about the present.
        latest = entries[-1]
        if int(latest.get("failed") or 0) > 0:
            when_bad = str(latest.get("at") or "")[:16].replace("T", " ")
            parts.insert(0, f'<b class="warn">最近一次运行有 {n(int(latest["failed"]))} 项失败</b>（{esc(when_bad)}）')
        return f'<p class="small muted">{"；".join(parts)}。</p>'
    except Exception:  # noqa: BLE001 - the page renders without it
        return ""


def _selfcheck_map_block() -> str:
    """What each check stands behind, in one table.

    Round 117. The `/ops` page listed the checks and their state, which answers "is it passing". It never answered "what would I
    have believed if this check did not exist" - and that is the only reason a check is worth its runtime. Each row names the
    sentence on a page that the check stands guard over; a check that guards the deployment rather than a sentence says so.
    """
    try:
        import sys as _sys
        from pathlib import Path as _P

        root = _P(__file__).resolve().parents[2]
        if str(root) not in _sys.path:
            _sys.path.insert(0, str(root))
        from tools.selfcheck import CHECKS, GUARDS  # type: ignore[import-not-found]
    except Exception:  # noqa: BLE001 - the page renders without the map
        return ""

    rows = []
    unguarded = []
    for name, _argv, _meaning, _slow in CHECKS:
        guard = GUARDS.get(str(name), "")
        if not guard:
            unguarded.append(str(name))
            continue
        rows.append(f'<tr><td class="small">{esc(str(name))}</td><td class="small">{esc(guard)}</td></tr>')
    # A check with no sentence is listed, not hidden: it is either about the deployment or it is a gap in this table.
    for name in unguarded:
        rows.append(f'<tr><td class="small">{esc(name)}</td>'
                    '<td class="small muted">（还没有写下它守护哪句话）</td></tr>')

    return ('<h2 id="selfcheck-map">每项检查守护的是哪句话</h2>'
            '<p class="muted small">检查通过只说明"没发现问题"。这张表回答另一个问题：'
            '<b>如果这条检查不存在，我会相信哪一句不该相信的话</b>。'
            '写"部署本身"的，守的不是页面上的某句话；写"还没有写下"的，是这张表自己的缺口。</p>'
            f'<div class="card"><table><thead><tr><th>检查</th><th>它守护的句子</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def _claims_block() -> str:
    """The hand-written claims and who stands behind them.

    Round 118. A page carries two kinds of sentence: computed ones that a check re-derives, and written ones that nothing
    recomputes. The second kind is what a reader quotes and what quietly stops being true, so it is listed with its cover
    status instead of being left implicit.
    """
    try:
        from .claims import CLAIMS
    except Exception:  # noqa: BLE001 - the page renders without the table
        return ""
    if not CLAIMS:
        return ""
    rows = []
    for claim in CLAIMS:
        guard = (f'<span class="small">{esc(claim.covered_by)}</span>' if claim.covered_by
                 else '<b class="small">没有</b>')
        rows.append(f'<tr><td class="small">{esc(claim.text)}</td>'
                    f'<td class="small muted">{esc(claim.where)}</td><td>{guard}</td></tr>')
    covered = sum(1 for claim in CLAIMS if claim.covered_by)
    return ('<h2 id="claims">我写下来的话，谁在盯着</h2>'
            f'<p class="muted small">共 {n(len(CLAIMS))} 条手写断言，其中 <b>{n(covered)}</b> 条有检查重算，'
            f'<b>{n(len(CLAIMS) - covered)}</b> 条只有说明。算出来的话有代码重算；写下来的话没有——这张表把它们列出来，'
            '「没有」就是没有。</p>'
            f'<div class="card"><table><thead><tr><th>断言</th><th>出现位置</th><th>谁在盯着</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def _patent_attempts_block(reference: Any, *, limit: int = 8) -> dict[str, Any]:
    """The last few per-company attempts: who was tried, what came back, and what that company now contributes.

    Round 123. The ledger records a night's net total, and the queue says who is next - but nothing showed the middle: 「Smith &
    Nephew 被拒 500」 next to 「Biomet 成功了，现在贡献 174 条」. Without that, 「每晚 3 家」 is a rate with no evidence of motion.
    """
    try:
        rows = reference.conn.execute(
            "SELECT at, assignee, ok, http_status, reason FROM patent_fetch_attempt "
            "ORDER BY at DESC LIMIT ?", (max(1, limit),)).fetchall()
    except Exception as error:  # noqa: BLE001 - absent table means nothing has been attempted yet
        return {"available": False, "reason": f"读不到尝试记录（{type(error).__name__}）", "rows": []}

    totals = {"attempts": 0, "ok": 0, "applicants": 0, "matched": 0}
    try:
        row = reference.conn.execute("SELECT count(*), sum(ok) FROM patent_fetch_attempt").fetchone()
        totals["attempts"] = int((row or [0, 0])[0] or 0)
        totals["ok"] = int((row or [0, 0])[1] or 0)
    except Exception:  # noqa: BLE001
        pass

    out: list[dict[str, Any]] = []
    for at, assignee, ok, status, reason in rows:
        name = str(assignee or "")
        applicants = matched = 0
        try:
            from medradar.radar.patents_bulk import _norm as _norm_name

            norm = _norm_name(name)
            row = reference.conn.execute(
                "SELECT sum(CASE WHEN COALESCE(assignee_type, 'applicant') <> 'query_matched' THEN 1 ELSE 0 END),"
                "       sum(CASE WHEN assignee_type = 'query_matched' THEN 1 ELSE 0 END) "
                "  FROM bulk_patent_assignee WHERE organization_norm = ?", (norm,)).fetchone()
            applicants = int((row or [0, 0])[0] or 0)
            totals["applicants"] += applicants
            totals["matched"] += int((row or [0, 0])[1] or 0)
            # Two numbers, not one. Biomet holds 120 rows and **every one is a search hit** - which this project does not count
            # as an applicant record. Showing only the applicant count made a successful fetch look like it produced nothing.
            matched = int((row or [0, 0])[1] or 0)
        except Exception:  # noqa: BLE001
            pass
        out.append({"at": str(at or ""), "assignee": name, "ok": bool(ok),
                    "status": int(status or 0),
                    "reason": " ".join(str(reason or "").split())[:70],
                    "contributed": applicants, "matched": matched})
    return {"available": True, "reason": "", "rows": out, "totals": totals}


def _patent_attempts_html(state: Mapping[str, Any] | None, *, need_records: int = 0) -> str:
    data = dict(state or {})
    if not data.get("available"):
        return ""
    rows = data.get("rows") or []
    if not rows:
        return '<p class="small muted">还没有按公司的抓取记录——第一次成功之后这里会出现。</p>'
    cells = "".join(
        f'<tr><td class="small">{esc(str(row["at"])[5:16].replace("T", " "))}</td>'
        f'<td class="small">{esc(row["assignee"])}</td>'
        f'<td class="small">{("拿到" if row["ok"] else "被拒（" + str(row["status"]) + "）")}</td>'
        f'<td class="num">{n(int(row.get("contributed") or 0))}</td>'
        f'<td class="num muted">{n(int(row.get("matched") or 0))}</td></tr>'
        for row in rows)
    # Round 124: what these attempts have actually yielded, and what that does to the nights figure above. The 276 nights divide
    # the gap by 3 companies a night and assume each company brings back ~2.98 applicant records - the density already in the
    # store. If a real attempt brings back one record or none, the same gap needs far more nights, and the reader is deciding
    # whether to wait or to change route.
    totals = dict(data.get("totals") or {})
    attempts = int(totals.get("attempts") or 0)
    ok_count = int(totals.get("ok") or 0)
    applicants = int(totals.get("applicants") or 0)
    matched = int(totals.get("matched") or 0)
    yield_line = ""
    if attempts and need_records:
        per_attempt = applicants / attempts
        pessimistic = -(-need_records // 3) if per_attempt and per_attempt >= 1 else 0
        if per_attempt >= 1:
            bound = (f'按「一次尝试 ≈ {per_attempt:.1f} 条」算，同一个缺口要约 {n(pessimistic)} 晚。')
        else:
            # Below one record per attempt the division stops being meaningful, so say it in attempts instead of inventing nights.
            bound = (f'一次尝试平均还不到 1 条申请人记录，按这个速率缺口要 <b>{n(need_records)} 次尝试</b>'
                     f'（约 {n(-(-need_records // 3))} 晚）——上面那个「276 晚」是<b>目标速率下的上界</b>，不是实测。')
        yield_line = (f'<p class="small"><b>{n(attempts)} 次记录的尝试，{n(ok_count)} 次成功</b>：'
                      f'这些公司现在贡献 {n(applicants)} 条申请人记录、{n(matched)} 条检索命中。{bound}</p>')
    return ('<h2 id="patent-attempts">按公司的抓取记录</h2>'
            '<p class="muted small">最近几次尝试，以及这家公司现在贡献多少条申请人记录。'
            '「被拒」后面是源返回的状态码——被拒不是没试过。'
            '两列分开：<b>检索命中不算申请人记录</b>，一家公司 120 行全是检索命中时，它贡献的申请人记录仍然是 0。'
            '全库 533 条申请人记录主要来自一次<b>没有记入尝试账本</b>的手工批次，所以这里的收益率只覆盖账本里的尝试。</p>'
            + yield_line +
            '<div class="card"><table><thead><tr><th>时间</th><th>公司</th><th>结果</th>'
            '<th>申请人记录</th><th>检索命中（不计）</th></tr></thead>'
            f'<tbody>{cells}</tbody></table></div>')


def _recheck_history(radar_dir: Any, *, limit: int = 5) -> list[dict[str, Any]]:
    """The last few re-check batches: when, how many asked, how many recovered.

    Round 125. 「118 条源方本来就没有摘要」 is the assertion most likely to be overtaken: the source can add an abstract tomorrow and
    the sentence would be wrong, with nothing to show when it was last tested. Every run that re-checks appends a row and the page
    prints the last one with its date.
    """
    try:
        from pathlib import Path as _P

        base = _P(str(radar_dir)) if radar_dir not in (None, "", ".") else None
        if base is None:
            from .paper_abstract import default_radar_dir

            base = default_radar_dir()
        log = base / "recheck_log.jsonl"
        if not log.is_file():
            return []
        import json as _json

        rows: list[dict[str, Any]] = []
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = _json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
        return rows[-limit:]
    except Exception:  # noqa: BLE001 - the page renders without it
        return []


def _recheck_line(rows: Sequence[Mapping[str, Any]], absent_count: int) -> str:
    """One sentence: when the absences were last tested, and what came back."""
    if not rows:
        return (f'<p class="small muted">这 {n(int(absent_count))} 条「源方没有」还没有复核记录——'
                '它们第一次被标记之后就没人再问过。</p>' if absent_count else "")
    last = dict(rows[-1])
    asked = int(last.get("asked") or 0)
    recovered = int(last.get("recovered") or 0)
    when = str(last.get("at") or "")[:10]
    age = int(last.get("age_days") or 0)
    found = (f'救回 <b>{n(recovered)}</b> 条' if recovered else '一条也没救回来')
    return ('<p class="small muted">'
            f'上一次复核：{esc(when)}，问了 {n(asked)} 条，{found}；'
            f'标记满 {n(age)} 天才会被再问一次。'
            '「源方没有」是一条<b>有日期的断言</b>，不是结论——源明天补了摘要，这里就会变成「已降级」。</p>')


def _conclusion_block(lane: Mapping[str, Any], pending: Mapping[str, Any],
                      attempts: Mapping[str, Any], matched: Mapping[str, Any]) -> str:
    """The answer first, the evidence below.

    Round 127. `/sources` had grown eight patent sections; a reader had to scroll and add up to answer 「我到底还差多少、还要多久」. This
    is that answer in four sentences, each linking to the section that supports it - and each carrying its own number, so the
    summary cannot drift from the evidence without looking wrong.
    """
    # Any of these can be None when the caller renders the page without the extra blocks (several tests do exactly that).
    lane = dict(lane or {})
    pending = dict(pending or {})
    attempts = dict(attempts or {})
    matched = dict(matched or {})
    gap = dict(lane.get("gap") or {})
    need_records = int(gap.get("need_records") or 0)
    need_orgs = int(gap.get("need_orgs") or 0)
    totals = dict(attempts.get("totals") or {})
    tried = int(totals.get("attempts") or 0)
    got = int(totals.get("applicants") or 0)
    items: list[str] = []
    if need_records:
        items.append(f'<li>专利还差 <b>{n(need_records)}</b> 条申请人记录、<b>{n(need_orgs)}</b> 个受让人；'
                     '按目标速率折算是多久、按实测速率又是多久，'
                     '<a href="#patent-nights">都在专利节里分开写了</a>。</li>')
    if tried:
        items.append(f'<li>已经试过 <b>{n(tried)}</b> 家公司次，'
                     f'能追到的申请人记录 <b>{n(got)}</b> 条——'
                     f'<a href="#patent-attempts">每次尝试带回多少，逐条列着</a>。</li>')
    matched_rows = int(matched.get("matched_rows") or 0)
    if matched_rows:
        items.append(f'<li>另有 <b>{n(matched_rows)}</b> 条是<b>检索命中</b>，'
                     f'<a href="#patent-matched">不算申请人记录</a>——两者混算会把子公司的专利算到母公司头上。</li>')
    slots = int(pending.get("slots") or 0)
    if slots:
        items.append(f'<li>下一夜会抓其中 <b>{n(slots)}</b> 家，'
                     '<a href="#patent-queue">名字与状态在队列里</a>。</li>')
    if not items:
        return ""
    return ('<div class="card"><h2 style="margin-top:0">一句话结论</h2><ol class="small">'
            + "".join(items) + '</ol>'
            '<p class="small muted">下面每一节都是这句话的证据。数字不一致时以证据为准——'
            '结论段与证据段由同一批数据渲染，任何一处改了而另一处没改，都会在页面上看得出来。</p></div>')


def _matched_rows_block(reference: Any, *, top: int = 5) -> dict[str, Any]:
    """What the `query_matched` rows are, and why they are not counted as applicant records.

    Round 126. Clause (1) says 「检索命中永远不得冒充申请人记录」, and the page shows two columns - but the 775 rows themselves were a
    number only the code understood. Writing only the queried name would attribute a subsidiary's patents to the parent; writing
    only the recorded applicant would make the parent unqueryable. So both rows are written, and `assignee_type` says which is
    which: `applicant` is the name printed on the document (the fact), `query_matched` is the name this enquiry searched for (the
    trail).
    """
    try:
        matched = reference.conn.execute(
            "SELECT count(*), count(DISTINCT organization_norm) FROM bulk_patent_assignee "
            "WHERE assignee_type = 'query_matched'").fetchone()
        applicants = reference.conn.execute(
            "SELECT count(*), count(DISTINCT organization_norm) FROM bulk_patent_assignee "
            "WHERE COALESCE(assignee_type, 'applicant') <> 'query_matched'").fetchone()
        rows = reference.conn.execute(
            "SELECT organization_norm, count(*) FROM bulk_patent_assignee WHERE assignee_type = 'query_matched' "
            "GROUP BY organization_norm ORDER BY 2 DESC LIMIT ?", (max(1, top),)).fetchall()
    except Exception as error:  # noqa: BLE001
        return {"available": False, "reason": f"读不到（{type(error).__name__}）", "top": []}
    return {"available": True, "reason": "",
            "matched_rows": int((matched or [0, 0])[0] or 0),
            "matched_orgs": int((matched or [0, 0])[1] or 0),
            "applicant_rows": int((applicants or [0, 0])[0] or 0),
            "applicant_orgs": int((applicants or [0, 0])[1] or 0),
            "top": [{"name": str(row[0]), "count": int(row[1])} for row in rows]}


def _matched_rows_html(state: Mapping[str, Any] | None) -> str:
    data = dict(state or {})
    if not data.get("available"):
        return ""
    rows = data.get("top") or []
    cells = "".join(f'<tr><td class="small">{esc(row["name"])}</td>'
                    f'<td class="num">{n(int(row["count"]))}</td></tr>' for row in rows)
    return ('<h2 id="patent-matched">检索命中与申请人记录的区别</h2>'
            f'<p class="small">库里现在有 <b>{n(int(data.get("applicant_rows") or 0))}</b> 条申请人记录'
            f'（{n(int(data.get("applicant_orgs") or 0))} 家）和 <b>{n(int(data.get("matched_rows") or 0))}</b> 条'
            f'<b>检索命中</b>（{n(int(data.get("matched_orgs") or 0))} 个检索词）。两行都写进库里，'
            '<code>assignee_type</code> 说明哪行是哪个：</p>'
            '<ul class="small">'
            '<li><code>applicant</code> —— <b>文件上印着的申请人</b>，这是事实；</li>'
            '<li><code>query_matched</code> —— <b>这次检索用的那个名字</b>，这是线索。</li>'
            '</ul>'
            '<p class="small muted">为什么两行都写：只写检索名，会把子公司的专利算到母公司头上；'
            '只写文件上的申请人，母公司就再也检索不到。所以两者都留，计数只认 <code>applicant</code>——'
            '<b>检索命中永远不冒充申请人记录</b>。下面是检索命中最多的几个词：</p>'
            f'<div class="card"><table><thead><tr><th>检索词</th><th>命中行数</th></tr></thead><tbody>{cells}</tbody></table></div>')


def _abstract_samples_block(rows: Sequence[Mapping[str, Any]], abstracts: Mapping[str, Any],
                            *, limit: int = 3) -> str:
    """Three actual abstracts, with their source, so 「已降级为摘要」 can be read rather than taken on trust.

    Round 129. The page counts 215 downgraded records and states their level (「摘要级（作者摘要，非全文）」). Nothing on the page lets a
    reader check that what was stored is an abstract rather than a truncated body - the claim is a field, not a sample. These three
    are picked deterministically (source variety first, then identifier) so the same page shows the same three, and a reader can
    compare them against the source's own page.
    """
    from .paper_abstract import lookup as _lookup, notice_kind

    picked: list[dict[str, Any]] = []
    seen_sources: set[str] = set()
    candidates: list[tuple[str, dict[str, Any]]] = []
    for row in rows:
        ident, doi = str(row.get("identifier") or ""), str(row.get("doi") or "")
        entry = _lookup(abstracts, identifier=ident, doi=doi)
        if entry and str(entry.get("abstract") or "").strip():
            candidates.append((str(entry.get("source") or "unknown"), {"identifier": ident or doi, **entry}))
    if not candidates:
        return ""
    candidates.sort(key=lambda item: (item[0], item[1]["identifier"]))
    # One per source first: if all three came from the same index, a reader learns less.
    for source, entry in candidates:
        if source not in seen_sources and len(picked) < limit:
            picked.append(entry)
            seen_sources.add(source)
    for _source, entry in candidates:
        if len(picked) >= limit:
            break
        if entry not in picked:
            picked.append(entry)

    # Round 129's own finding: two of the first three samples were a retraction notice and a withdrawal statement, both filed
    # under 「摘要级」. They are labelled here rather than silently kept.
    labels = {"retraction": "撤稿声明", "withdrawal": "撤版声明", "erratum": "更正声明", "": ""}
    cells = ""
    for entry in picked:
        kind = notice_kind(entry.get("abstract"))
        mark = (f'<b class="warn">{labels.get(kind, kind)}</b>——不是摘要' if kind else "摘要")
        cells += (f'<tr><td class="small">{esc(entry["identifier"])}</td>'
                  f'<td class="small">{esc(str(entry.get("source") or "?"))}</td>'
                  f'<td class="small">{mark}</td>'
                  f'<td class="small">{" ".join(str(entry.get("abstract") or "").split())[:80]}…</td></tr>')
    return ('<details class="card"><summary class="small"><b>抽检：这三条摘要长什么样</b>——'
            '「已降级为摘要」是一个字段，下面是随手抽的三条，可以拿去和源站对照</summary>'
            '<table><thead><tr><th>记录</th><th>来源</th><th>它是什么</th><th>开头 80 字</th></tr></thead>'
            f'<tbody>{cells}</tbody></table>'
            '<p class="small muted">抽法：每个来源先取一条，再按标识符补足三条——同一页每次显示同一批，便于复核。'
            '如果这里看到的其实是正文开头，那说明降级层级标错了，该修的是取数。'
            '标了「撤稿／撤版／更正声明」的，源方存的不是作者摘要——它们算在降级里，但不是摘要。</p></details>')


def _honesty_handover_block() -> str:
    """Three preparations in one place: what I got wrong, the rules that came out of it, and whether the checks obey them.

    Round 136. Rounds 133-135 produced `CORRECTIONS.md`, `CHECKLIST.md` and a review of all the checks. They live in three files, so a
    reader had to assemble the story. This is that story in three sentences, each pointing at the file that supports it.
    """
    try:
        from .corrections import CORRECTIONS, by_kind
        from .checklist_review import REVIEWS
    except Exception:  # noqa: BLE001 - the page renders without it
        return ""
    if not CORRECTIONS:
        return ""
    counts = by_kind()
    main_kind = next(iter(counts))
    labels = {"counted-the-wrong-thing": "数了一个不是那个东西的东西",
              "stale-constant": "算术没错，输入已经变了",
              "failed-request-as-absence": "请求没完成，却被记成了源方的事实"}
    textual = [item for item in REVIEWS if item.selects == "文本"]
    items = [
        f'<li>说过但说错了的：<b>{n(len(CORRECTIONS))}</b> 条，其中最多的一类是「{esc(labels.get(main_kind, main_kind))}」'
        f'（{n(counts[main_kind])} 条）——清单在 <code>docs/radar/CORRECTIONS.md</code>。</li>',
        '<li>从这些错里抽出两条规则：<b>用结构选集合，不用文本选</b>；'
        '<b>句子里每个数都要能说出它的集合与单位</b>——写在 <code>docs/radar/CHECKLIST.md</code>。</li>',
        f'<li>拿两条规则反过来审现有的 <b>{n(len(REVIEWS))}</b> 项检查：'
        f'{n(len(REVIEWS) - len(textual))} 项按结构选集合，{n(len(textual))} 项按文本选'
        + (f'（{esc(textual[0].check)}，被检查的对象本身就是文本）' if textual else '')
        + '；每条评审引用的依据都在代码里能查到。</li>',
    ]
    return ('<h2>这三轮准备的东西，一句话各一条</h2>'
            '<p class="muted small">审计最难回答的问题是「你是不是一直在犯同一类错」。'
            '下面三句是那个答案，不是印象。</p>'
            f'<div class="card"><ol class="small">{"".join(items)}</ol></div>')


def _precomputed_block(rows: Sequence[Mapping[str, Any]], explained: Mapping[str, str] | None = None,
                       problems: Mapping[str, str] | None = None) -> str:
    """Every precomputed table the pages read, with its age - so a stale number is visible where the operator looks.

    Round 74, audit 26's third question. Round 68 gave one table an age line; there are four, and two of them record no
    timestamp at all. A number whose age nobody states becomes a second source of truth the moment its rebuild fails.
    """
    if not rows:
        return ""
    # Round 99: the consistency verdict, so an age arrives with its reason. Computed here rather than passed in: the page
    # that renders this block is assembled in a different function from the one that holds the render values, and threading
    # two dicts through it produced a NameError in six tests. Best-effort - a page that cannot reach the ledger still
    # renders the ages, it just says nothing about why.
    if explained is None and problems is None:
        try:
            import os as _os
            import sys as _sys
            from pathlib import Path as _P

            _tools = _P(__file__).resolve().parents[2] / "tools"
            if str(_tools) not in _sys.path:
                _sys.path.insert(0, str(_tools))
            from night_consistency import audit as _consistency_audit

            _report = _consistency_audit(_os.environ.get("MEDRADAR_RADAR_DIR") or None)
            explained = {str(item["label"]): str(item["note"]) for item in (_report.get("explained") or [])}
            problems = {str(item["label"]): str(item["detail"])
                        for item in (_report.get("findings") or []) if item.get("label")}
        except Exception:  # noqa: BLE001 - the ages are the point; the reason is the bonus
            explained, problems = {}, {}
    from .freshness import worst

    verdict = {"fresh": "新", "stale": "旧了", "old": "太旧", "unknown": "说不清"}[worst(rows)]
    def _why(row: Mapping[str, Any]) -> str:
        # Round 99: an age alone makes the reader judge. The consistency checker already knows whether a stale table is
        # stale on purpose; that verdict belongs next to the number, not in a tool's stdout.
        label = _TABLE_LABELS.get(str(row.get("name")), "")
        if not str(row.get("phrase")) or row.get("hours") is None:
            return '<span class="muted small">—</span>'
        if explained and label in explained:
            return f'<span class="small muted">旧得有理：{esc(explained[label])}</span>'
        if problems and label in problems:
            return f'<span class="small" style="color:var(--bad)"><b>没有解释</b>：{esc(problems[label])}</span>'
        return '<span class="muted small">—</span>'

    line = "".join(
        f'<tr><td>{esc(str(row["name"]))}</td>'
        f'<td class="num">{n(int(row["rows"] or 0))}</td>'
        f'<td class="small">{esc(str(row["phrase"]))}</td>'
        f'<td class="small">{_why(row)}</td>'
        f'<td class="small muted">{esc(str(row["purpose"]))}</td></tr>'
        for row in rows)
    return (f'<h2 id="precomputed">预计算表的新旧（最差：{verdict}）</h2>'
            '<p class="muted small">这些表由夜间任务重建，页面直接读它们。'
            '<b>没有时间戳的表，我们不知道它有多旧</b>——那不是"没问题"，是"说不了"。</p>'
            '<div class="card"><table><thead><tr><th>表</th><th>行数</th><th>多久以前算的</th><th>为什么旧（或没有解释）</th>'
            f'<th>它支撑页面上的什么</th></tr></thead><tbody>{line}</tbody></table></div>')


def _maude_code_scope_note(scope: Mapping[str, Any] | None, family: Sequence[Mapping[str, Any]]) -> str:
    """How large the population under this company's product codes is - stated next to the brand-name count, not instead.

    Round 67. §2 answers 「它的品牌报过哪些失效」 by matching brand strings, which is conservative: measured for BIOMET it
    found 2 events, while the codes that entity files under carry 1,272, and the rest of the family 139,667 more. Printing
    the small number alone was not wrong, it was incomplete in a way a reader could not detect.
    """
    if not scope:
        return ('<p class="small muted">产品码口径：还没有算过这家（'
                '<code>tools/maude_code_scope.py --refresh</code> 会算）。'
                '上面那个数是品牌名匹配的，不是全部。</p>')
    codes = int(scope.get("codes") or 0)
    events = int(scope.get("events") or 0)
    swept = int(scope.get("swept_codes") or 0)
    by_event = scope.get("by_event") or {}
    parts = " · ".join(f'{label} {n(int(by_event.get(key) or 0))}'
                       for key, label in (("Malfunction", "故障"), ("Injury", "伤害"), ("Death", "死亡"))
                       if int(by_event.get(key) or 0))
    head = (f'<p class="small">产品码口径：这家公司注册在 <b>{n(codes)}</b> 个产品码下，'
            f'索引里这些码共有 <b>{n(events)}</b> 条失效事件'
            + (f'（{parts}）' if parts else "") + "。")
    body = ('<b>这不等于「本公司的失效数」</b>：一个产品码由多家厂商共用，'
            '码下的记录里既有这家、也有别人。品牌名那一路是本公司自己的字符串，所以更小、更可信；'
            '两个数回答的是不同问题，不能相加也不能互相替代。'
            f'我们逐个扫过的品码是 {n(swept)} / {n(codes)}——没扫到不等于没记录。')
    # Round 68: the table is rebuilt nightly; a page that shows a number without its age cannot be trusted to be current.
    age = _scope_age(scope.get("computed_at"))
    stamp = (f'（本表算于 {esc(age["when"])}，{esc(age["phrase"])}）' if age else '')
    out = f'{head}{body}{stamp}</p>'
    if family:
        named = "、".join(f'{esc(str(row["company_key"]))}（{n(int(row["codes"]))} 个码 / {n(int(row["events"]))} 条）'
                          for row in family[:3])
        out += (f'<p class="small muted">名称包含本公司的其他法人还有这些：{named}'
                '——<b>不能相加</b>：共享的产品码会在每一家名下各算一次。</p>')
    return out


def _brand_cut_note(brands: Sequence[Mapping[str, Any]], total: Any) -> str:
    """Say when the brand list on the page is the top few rather than all of them.

    Round 41: `_company_data` takes the top 12 by device count, and the section was headed 「它注册了哪些器械」 with the
    list under it - so a company with 33 brands looked like it had 12.
    """
    shown = len(brands)
    total_n = int(total or 0)
    if total_n > shown:
        return f"品牌按设备数取前 {n(shown)} 个（共 {n(total_n)} 个），不是全部。"
    return f"品牌共 {n(shown)} 个。" if shown else ""


def _patent_tables_present(store: Any) -> bool:
    """One place that answers "do the patent tables exist", so a gap is never inferred from a missing number."""
    try:
        from .patents_bulk import tables_present

        return bool(tables_present(store))
    except Exception:  # noqa: BLE001 - unreadable is not the same as absent, and the caller says which
        return False


#: Brand strings that are not names. Measured on the live register: 181,161 devices (3.45%) carry one of these, and they were being
#: ranked as products next to 「CD HORIZON® Spinal System」.
_JUNK_BRANDS = ("NA", "N/A", "N.A.", "", "-", "NONE", "UNKNOWN", "NULL", "NOT APPLICABLE", "NO BRAND")
_JUNK_BRAND_SQL = ", ".join("'" + name.replace("'", "''") + "'" for name in _JUNK_BRANDS)


def _company_verdict(data: Mapping[str, Any]) -> str:
    """One sentence with denominators, before the table of numbers.

    Round 201, the company page's second half. Nine tables and a six-card grid answer "how much", but a reader arriving from a search box
    needs "so what" first: does this company have evidence here, in which of the four lines, and what is the biggest gap? Measured on
    /company?q=Medtronic: 45,433 devices, 121 clearances, 53,128 failure records, 38 trials, 2,841 patents, 431 papers.

    Every clause carries its own denominator or its own caveat, because the numbers on this page come from three different counting rules
    (device rows, distinct submission numbers, group-level trial matches). A sentence that hid those would be worse than no sentence.
    """
    def num(key: str) -> int:
        try:
            return int(data.get(key) or 0)
        except (TypeError, ValueError):
            return 0

    devices, clearances, failures, trials, patents, papers = (
        num("devices"), num("clearances"), num("failures"), num("trials"), num("patents"), num("papers"))
    if not devices:
        return ""

    lines = [f'在 FDA 设备注册表里有 <b>{n(devices)} 台</b>器械登记在这个公司名下']
    have = []
    if clearances:
        have.append(f'{n(clearances)} 个批文')
    if failures:
        have.append(f'{n(failures)} 条失效记录')
    if trials:
        tag = '；集团级匹配' if data.get("trial_method") == "group" else ''
        # Measured 2026-12-03: the first version of this sentence printed 「200 个在研试验」 for Medtronic - 200 is the harvest cap, not a
        # count. The registry reports 1,679 for that sponsor. A verdict that repeats a cap as a total is worse than no verdict.
        if data.get("trial_capped"):
            reported = data.get("trial_reported")
            cap = (f'抓取上限 200，登记库对该申办方自报 {n(reported)} 条' if reported
                   else '抓取上限 200')
            have.append(f'至少 {n(trials)} 个在研试验（{cap}{tag}）')
        else:
            exact = int(data.get("trial_exact") or 0)
            # Round 67: say both numbers when they differ, so a reader can see that the legal name was searched too and what it returned.
            detail = (f'；以法人名「{esc(str(data.get("company_name") or ""))[:40]}」检索另有 {n(exact)} 条' if exact and exact != trials else '')
            have.append(f'{n(trials)} 个在研试验' + (f'（集团级匹配{detail}）' if tag else detail))
    if papers:
        have.append(f'{n(papers)} 篇相关论文')
    if patents:
        tag = '，含其他写法' if data.get("patent_variants") else ''
        have.append(f'{n(patents)} 项专利{tag}')
    if have:
        lines.append("，另有 " + "、".join(have) + " 可以往下查")
    siblings = [item for item in (data.get("same_name_family") or []) if isinstance(item, dict)]
    if len(siblings) > 1:
        # Measured on /company?q=Medtronic: this page is one labeler (MEDTRONIC SOFAMOR DANEK, INC., 45,433 devices), while
        # MEDTRONIC, INC. is a separate registration with 29,841. Without this clause the verdict reads like the whole group.
        lines.append(f'；这只是 <b>{len(siblings)} 个名称相近的注册主体之一</b>，'
                     '另外几个的器械不在这台账上（下方「同名家族」逐条列出）')
    missing = [label for key, label in (("clearances", "批文"), ("failures", "失效记录"),
                                        ("trials", "试验"), ("patents", "专利"))
               if not num(key)]
    if missing:
        lines.append(f'；本库里<b>没有</b>{"、".join(missing)}——这是"没关联到"，不是"没有发生过"，'
                     '每一节的空位都写了原因')
    return '<p class="verdict">' + "".join(lines) + "。</p>"


def _prefix_extends(exact_name: str, exact_devices: int,
                    bigger_name: str, bigger_devices: int) -> bool:
    """Is the exact match a shell, and the containment match the same company spelled longer?

    Round 209. Measured on the box 2026-12-05: `/company?q=abbott` lands on the row `ABBOTT` with **14**
    devices, while `ABBOTT VASCULAR INC.` holds **1,876** - the reader asks about a company and gets an
    empty registration. Across the whole store 12,344 names have an exact match and **28** of them are
    this shape: the exact name is a prefix of a containment match at least twice its size (biomet 27 ->
    42,132, steris 25 -> 12,015, merit medical 312 -> 12,775).

    The two conditions are both load-bearing:

    * **prefix** - the bigger name must *begin* with the exact one. Without this, `solutions` would
      become `Aligned Medical Solutions` (6 -> 6,303), `medtech` would become `CG MedTech Co.,Ltd.`
      (265 -> 19,857) and `tek corporation` would become `3M UNITEK CORPORATION` (1 -> 10,028). Those
      are different companies that merely share a word.
    * **twice the size** - a comparable pair is a judgement call the reader should make, not one this
      function should make silently.
    """
    left = str(exact_name or "").strip().lower()
    right = str(bigger_name or "").strip().lower()
    if not left or left == right:
        return False
    starts_it = right.startswith(left + " ") or right.startswith(left + ",")
    if not starts_it:
        return False
    return int(bigger_devices or 0) > 2 * int(exact_devices or 0)


# PHASE III (2026-12-29, P0 企业错误归属): PMA rows have no DUNS, so a company is matched by applicant
# name. Exact match first; when that fails, the old fallback took words[0] (>=5 chars) and LIKE'd it — for
# "Shenzhen Comen Medical Instruments Co., Ltd." that was "Shenzhen", which pulled in OrbusNeich Medical
# (Shenzhen) Co., Ltd.'s P200041 Scoreflex catheter. A city / legal-form / generic industry word is not an
# identity token; skip them and use the first distinctive word (COMEN, ZIMMER, ABBOTT …) instead.
_PMA_GENERIC_TOKENS = frozenset("""
SHENZHEN SHANGHAI BEIJING GUANGZHOU GUANGDONG JIANGSU ZHEJIANG SHANDONG SICHUAN HANGZHOU SUZHOU NANJING
WUHAN TIANJIN CHONGQING XIAMEN CHANGSHA HENAN HUBEI HUNAN FUJIAN ANHUI SHAANXI JILIN LIAONING YUNNAN
HAINAN GANSU QINGHAI NINGXIA XINJIANG TIBET INNER MONGOLIA CHINA USA UNITED STATES UK EUROPE EUROPEAN
ASIA ASIAN GLOBAL INTERNATIONAL MEDICAL MEDICALS HEALTH HEALTHCARE DEVICE DEVICES TECHNOLOGY TECHNOLOGIES
TECH SCIENCE SCIENTIFIC PHARMA PHARMACEUTICAL PHARMACEUTICALS BIOTECH BIOTECHNOLOGY BIOLOGICAL BIOLOGICS
GROUP HOLDING HOLDINGS INDUSTRIES INDUSTRY CO CORP CORPORATION COMPANY INC LTD LIMITED LLC GMBH PLC LP
SA SAS BV AG SPA AB OY NV AS KK PTY
""".split())


def _pma_distinctive_token(name: str) -> str:
    import re as _re
    for token in _re.findall(r"[A-Za-z][A-Za-z0-9&-]*", str(name or "")):
        up = token.strip("-&").upper()
        if len(up) >= 4 and up not in _PMA_GENERIC_TOKENS:
            return up
    return ""


_RADAR_510K_CACHE: dict[str, Any] = {"path": "", "index": None}


def _norm_company_name(value: Any) -> str:
    import re as _re
    return _re.sub(r"[^A-Za-z0-9]+", "", str(value or "")).upper()


def _radar_510k_index() -> dict[str, dict[str, dict[str, Any]]]:
    """PHASE III (2026-12-29): udi_premarket is a stale 20,112-row slice (only 5,634 submission numbers) and has no
    K250854 for Shenzhen Comen. The radar DB holds the openFDA 510(k) observations. Index them by normalised
    applicant (punctuation/spacing-insensitive, exact after normalisation — no first-word matching)."""
    import json as _json
    import os as _os
    import sqlite3 as _sqlite3
    from pathlib import Path as _Path
    root = _os.environ.get("MEDRADAR_RADAR_DIR", "") or str(_Path(__file__).resolve().parents[2] / "data" / "radar")
    db = _Path(root) / "radar.db"
    key = str(db)
    if _RADAR_510K_CACHE["index"] is not None and _RADAR_510K_CACHE["path"] == key:
        return _RADAR_510K_CACHE["index"]
    idx: dict[str, dict[str, dict[str, Any]]] = {}
    try:
        if db.is_file():
            con = _sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
            try:
                rows = con.execute(
                    "SELECT o.official_identifier, o.source_url, v.payload FROM observation o"
                    " JOIN observation_version v ON v.version_id = o.latest_version_id"
                    " WHERE o.source = 'openfda_device' AND o.source_record_id LIKE '510k:%'").fetchall()
            finally:
                con.close()
            for ident, url, payload in rows:
                try:
                    d = _json.loads(payload) if isinstance(payload, str) else (payload or {})
                except Exception:
                    continue
                if not isinstance(d, dict):
                    continue
                k = str(d.get("k_number") or ident or "").strip().upper()
                norm = _norm_company_name(d.get("applicant"))
                if not k or not norm:
                    continue
                idx.setdefault(norm, {})[k] = {
                    "k_number": k,
                    "device_name": str(d.get("device_name") or ""),
                    "decision_date": str(d.get("decision_date") or ""),
                    "product_code": str(d.get("product_code") or ""),
                    "applicant": str(d.get("applicant") or ""),
                    "source_url": str(url or ""),
                }
    except Exception:  # noqa: BLE001 - absent radar DB is an empty index, never a page error
        idx = {}
    _RADAR_510K_CACHE["path"] = key
    _RADAR_510K_CACHE["index"] = idx
    return idx


def _company_510k(company_name: str) -> dict[str, dict[str, Any]]:
    return _radar_510k_index().get(_norm_company_name(company_name), {})


def _company_data(store: Any, query: str, *, snapshot: Mapping[str, Any],
                  duns: str = "") -> dict[str, Any]:
    """Everything the company page shows, in one place, with each absence named."""
    from .papers_index import papers_for_tokens, tokens as tokenise
    from .patents_bulk import patents_for_assignee
    from .trials import trials_for_sponsor

    from .watermark import utc_today

    out: dict[str, Any] = {"query": query, "found": False}
    row = None
    try:
        # Round 217: a name is not an identity. The "other entities" list on this page used to link by
        # `?q=<name>`, which runs the matcher again and can land back on the same row the reader was
        # trying to leave - `MEDTRONIC, INC.` and `MEDTRONIC SOFAMOR DANEK, INC.` both answer to the
        # word "medtronic". A DUNS is the identity FDA issues, so it wins over any name when given.
        if duns:
            row = store.conn.execute(
                "SELECT labeler_duns, company_name, device_count FROM udi_company "
                "WHERE labeler_duns = ? ORDER BY device_count DESC LIMIT 1",
                (duns,)).fetchone()
            if row is not None:
                out.update({"found": True, "labeler_duns": str(row[0] or ""),
                            "company_name": str(row[1] or ""),
                            "devices": int(row[2] or 0),
                            "matched_by": "DUNS 精确匹配"})
        matched_by = "公司名精确匹配"
        if row is None:
            row = store.conn.execute(
                "SELECT labeler_duns, company_name, device_count FROM udi_company "
                "WHERE company_name = ? COLLATE NOCASE ORDER BY device_count DESC LIMIT 1",
                (query,)).fetchone()
        # Round 209, measured on the box 2026-12-05: an exact match can be a shell. `abbott` hits the
        # row `ABBOTT` holding **14** devices, while `ABBOTT VASCULAR INC.` holds **1,876** - the
        # reader asks about a company and lands on an empty registration. Exact-first is right when the
        # two are comparable; it is wrong when the exact name is a *prefix* of a much larger legal
        # name, because that is the same company spelled shorter.
        #
        # Measured across the whole store: 12,344 names have an exact match, and **28** of them are a
        # prefix of a containment match at least twice their size - biomet 27 -> 42,132, steris 25 ->
        # 12,015, merit medical 312 -> 12,775, abbott 14 -> 1,876. The rule leaves the generic words
        # alone on purpose: `solutions`, `medtech` and `tek corporation` have containment matches
        # (6,303 / 19,857 / 10,028) that do not *begin* with the exact name, so they keep the exact
        # row - widening those would answer "Aligned Medical Solutions" for a search on "solutions".
        if row is not None:
            bigger = store.conn.execute(
                "SELECT labeler_duns, company_name, device_count FROM udi_company "
                "WHERE company_name LIKE ? ORDER BY device_count DESC LIMIT 1",
                (f"%{query}%",)).fetchone()
            if bigger is not None and bigger is not row:
                if _prefix_extends(row[1], row[2], bigger[1], bigger[2]):
                    row = bigger
                    matched_by = "公司名前缀扩展匹配"
        if row is None:
            row = store.conn.execute(
                "SELECT labeler_duns, company_name, device_count FROM udi_company "
                "WHERE company_name LIKE ? ORDER BY device_count DESC LIMIT 1",
                (f"%{query}%",)).fetchone()
            matched_by = "公司名包含匹配"
    except Exception as error:  # noqa: BLE001
        quiet.note("_company_data@1864", error)
        row = None
        # PHASE III round 48 (page DB fault simulation): a failed read is NOT a missing company. Callers use this
        # marker to show an honest "读库失败" page instead of "没有这家公司" (which is a claim about the register).
        out["lookup_error"] = f"{type(error).__name__}: {str(error)[:120]}"
    if row is None:
        return out

    duns, name, devices = str(row[0] or ""), str(row[1] or ""), int(row[2] or 0)
    out.update({"found": True, "labeler_duns": duns, "company_name": name,
                "devices": devices, "matched_by": matched_by})
    # A containment match picks the biggest entity and attributes every number to it. Measured 2026-11-29:
    # "Medtronic" resolved to MEDTRONIC SOFAMOR DANEK, INC. with 45,433 devices and 53,128 failure records, and
    # the other five legal entities that the same string matches were not mentioned anywhere on the page.
    # The numbers are that entity's own; the reader needs to know which one and what else was passed over.
    # An exact name can still be several entities: "MEDTRONIC, INC." holds seven DUNS in this register
    # (29,841 / 498 / 147 / 6 / 4 / 2 / 1 devices), and the page shows the biggest without a word. Same rule as
    # the containment case - name the rest, refuse the sum.
    if matched_by == "公司名精确匹配":
        try:
            same = [(str(row2[0]), int(row2[1] or 0)) for row2 in store.conn.execute(
                "SELECT labeler_duns, device_count FROM udi_company WHERE company_name = ? COLLATE NOCASE"
                " ORDER BY device_count DESC LIMIT 12", (name,))]
        except Exception as error:  # noqa: BLE001 - no register, no list
            quiet.note("_company_data@1888", error)
            same = []
        if len(same) > 1:
            out["same_name_family"] = [{"name": name, "devices": count, "duns": row_duns}
                                       for row_duns, count in same if row_duns != duns]
            out["same_name_total"] = sum(count for _, count in same)
    if matched_by in ("公司名包含匹配", "公司名前缀扩展匹配"):
        try:
            others = [(str(row2[0]), int(row2[1] or 0)) for row2 in store.conn.execute(
                "SELECT company_name, device_count FROM udi_company WHERE company_name LIKE ? COLLATE NOCASE"
                " ORDER BY device_count DESC LIMIT 12", (f"%{query}%",))]
        except Exception as error:  # noqa: BLE001 - no register, no list
            quiet.note("_company_data@1878", error)
            others = []
        out["same_name_family"] = [{"name": item[0], "devices": item[1]}
                                   for item in others if item[0] != name]

    def scalar(sql: str, args: Sequence[Any]) -> int | None:
        # None, not 0. A missing or moved table used to make the whole stats row print zeros - "注册设备 0
        # 批文 0 失效记录 0" about a company with 45,433 devices. `n()` renders None as an em dash, and the
        # caller says which table could not be read (audit 15).
        try:
            value = store.conn.execute(sql, args).fetchone()[0]
            out.setdefault("counts_unreadable", [])
            return int(value) if value is not None else 0
        except Exception as error:  # noqa: BLE001 - the reason is the payload
            out.setdefault("counts_unreadable", []).append(
                {"sql": sql.split("FROM")[-1].strip().split()[0] if "FROM" in sql else sql[:24],
                 "error": str(error) or type(error).__name__})
            return None

    out["clearances"] = scalar(
        "SELECT COUNT(DISTINCT submission_number) FROM udi_premarket WHERE labeler_duns = ?",
        (duns,))
    # PHASE III (2026-12-29, P0 科曼): udi_premarket lacks K250854 (and most recent 510(k)s). Add 510(k)
    # clearances from the radar DB's openFDA 510(k) observations where the normalised applicant equals the
    # normalised company name (Shenzhen Comen ... Co.,Ltd == Co., Ltd.). Count and list stay traceable to K numbers.
    _k510 = {}
    try:
        _k510 = _company_510k(name)
    except Exception:  # noqa: BLE001
        _k510 = {}
    if _k510:
        out["k510_count"] = len(_k510)
        out["k510_recent"] = sorted(_k510.values(), key=lambda x: str(x.get("decision_date") or ""), reverse=True)[:10]
        out["clearances"] = max(int(out.get("clearances") or 0), len(_k510))
    # "0 批文" here means "no 510(k) in our table carries this DUNS", not "this company has no clearances".
    # We hold no independent 510(k) applicant index to check that against, so the distinction cannot be
    # resolved - only stated. Measured on AMERICAN BREAST CARE, L.P.: 40 registered devices, 0 linked.
    out["clearances_unlinked"] = (out["clearances"] == 0)

    # PMA: the high-risk half of the device record. This deliberately does NOT join on DUNS the way
    # `clearances` does - openFDA's PMA rows carry only an applicant name, no DUNS - so the match is
    # on the name and the page has to say so. Exact first, then the first distinctive word, the same
    # degradation `trials_for_sponsor` uses. Measured 2026-12-05: 57,478 rows, 813 applicants,
    # Medtronic 12,971 / Boston Scientific 6,813 / Abbott 5,731.
    pma: dict[str, Any] = {"count": 0, "recent": [], "method": None, "applicant": None}
    pma_gap: str | None = "pma_not_imported"
    try:
        has_pma = store.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='pma_approval'").fetchone()
    except Exception as error:  # noqa: BLE001 - an unreadable schema is a stated gap
        quiet.note("_company_data@pma_schema", error)
        has_pma = None
        pma_gap = "pma_table_unreadable"
    if has_pma:
        pma_gap = "no_pma_for_this_applicant"
        candidate = name
        method = "exact"
        for attempt in ("exact", "distinctive-word"):
            if attempt == "distinctive-word":
                candidate = _pma_distinctive_token(name)
                if not candidate:
                    break
                method = "distinctive-word"
            try:
                if attempt == "exact":
                    where = "UPPER(applicant) = UPPER(?)"
                    argument = name
                else:
                    where = "UPPER(applicant) LIKE UPPER(?)"
                    argument = "%" + candidate + "%"
                total = int(store.conn.execute(
                    "SELECT COUNT(DISTINCT pma_number) FROM pma_approval WHERE " + where,
                    (argument,)).fetchone()[0] or 0)
                if not total:
                    continue
                pma = {
                    "count": total,
                    "method": method,
                    "applicant": candidate,
                    "recent": [
                        {"pma_number": str(row[0]), "supplement": str(row[1] or ""),
                         "trade_name": str(row[2] or ""), "decision_date": str(row[3] or ""),
                         "committee": str(row[4] or "")}
                        for row in store.conn.execute(
                            "SELECT pma_number, supplement_number, trade_name, decision_date,"
                            " advisory_committee FROM pma_approval WHERE " + where +
                            " ORDER BY decision_date DESC LIMIT 8", (argument,))],
                }
                pma_gap = None
                break
            except Exception as error:  # noqa: BLE001
                quiet.note("_company_data@pma", error)
                pma_gap = "pma_table_unreadable"
                break
    # How wide this company's slice of the high-risk record is. The figure the page prints
    # - 22.6% - is in no row: it is 12,971 / 57,478, so it is computed through the same
    # `voice.share` a generated sentence would face, and stored rather than formatted at
    # render time so the page cannot drift from the count.
    if pma and pma.get("count"):
        try:
            library = int(store.conn.execute(
                "SELECT COUNT(DISTINCT pma_number) FROM pma_approval").fetchone()[0] or 0)
        except Exception:  # noqa: BLE001 - a missing denominator is not an error
            library = 0
        if library:
            pma["library_total"] = library
            pma["share"] = voice_share(pma["count"], library)
    out["pma"] = pma
    out["pma_gap"] = pma_gap
    # How wide the patent lane is, so the note beside it is a number and not a memory of one. Measured
    # 2026-11-29: 148 assignees after a batch run grew it from 106.
    try:
        out["patent_assignees_covered"] = int(store.conn.execute(
            "SELECT COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee"
            " WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'").fetchone()[0] or 0)
    except Exception as error:  # noqa: BLE001 - no count, no note
        quiet.note("_company_data@1908", error)
    try:
        from .failure_index import coverage as _coverage

        out["maude_coverage"] = _coverage(store)
    except Exception as error:  # noqa: BLE001 - no sentence is better than a wrong one
        quiet.note("_company_data@1898", error)
    # Registered devices by year. Solid attribution (labeler DUNS) and large numbers, unlike papers,
    # which we can only tie to a company by brand-name mention. Measured on Medtronic: 45,433 devices
    # across 2019-2026 with a 7,554 peak in 2022 - a shape worth showing and worth bounding.
    try:
        # Twelve range counts instead of one GROUP BY substr(...). Measured on MEDLINE INDUSTRIES with
        # 252,243 devices: 218 ms for the GROUP BY (a temp B-tree over every row), 169 ms even with the
        # composite index, and about 60 ms for twelve index range reads, because each one is a seek and a
        # sequential count on idx_udi_duns_pub.
        #
        # The range bounds are half-open and cover the whole year, so nothing is counted twice or lost at
        # a boundary; an empty year is recorded as zero rather than omitted.
        end_year = int(str(utc_today())[:4])
        years_series: list[dict[str, Any]] = []
        for year in range(end_year - 11, end_year + 1):
            try:
                count = int(store.conn.execute(
                    "SELECT COUNT(*) FROM udi_device WHERE labeler_duns = ?"
                    " AND publish_date >= ? AND publish_date < ?",
                    (duns, f"{year}-01-01", f"{year + 1}-01-01")).fetchone()[0] or 0)
            except Exception as error:  # noqa: BLE001 - a broken count is a zero, not a failed page
                quiet.note("_company_data@1909", error)
                count = 0
            years_series.append({"year": str(year), "n": count})
        # Keep only years that actually have records, oldest first, so the table matches what the
        # company holds instead of padding a decade of zeros for a young labeler.
        out["device_years"] = [item for item in years_series if item["n"]]
    except Exception as error:  # noqa: BLE001 - no register is a stated gap
        quiet.note("_company_data@1915", error)
        out["device_years"] = []
    try:
        # The list is capped for display, and the cap is recorded rather than hidden: reporting
        # "共 200 个产品码" for a labeler that has 500 is a completeness claim the data does not
        # support. `product_code_total` is the true count; the cap only shortens the list.
        code_rows = [str(r[0]) for r in store.conn.execute(
            "SELECT DISTINCT j.value FROM udi_device d, json_each(d.product_codes) j "
            "WHERE d.labeler_duns = ? LIMIT 201", (duns,))]
        capped = len(code_rows) > 200
        codes = code_rows[:200]
        if capped:
            try:
                out["product_code_total"] = int(store.conn.execute(
                    "SELECT COUNT(DISTINCT j.value) FROM udi_device d, json_each(d.product_codes) j "
                    "WHERE d.labeler_duns = ?", (duns,)).fetchone()[0] or 0)
            except Exception as error:  # noqa: BLE001 - the cap note falls back to "more than 200"
                quiet.note("_company_data@1931", error)
                out["product_code_total"] = None
        else:
            out["product_code_total"] = len(codes)
    except Exception as error:  # noqa: BLE001 - a store without JSON1 still renders the rest
        quiet.note("_company_data@1935", error)
        codes = []
        out["product_code_total"] = None
    out["product_codes"] = codes
    out["product_codes_capped"] = bool(codes) and out.get("product_code_total") not in (None, len(codes))
    if codes:
        placeholders = ",".join("?" for _ in codes)
        out["failures"] = scalar(
            f"SELECT COUNT(*) FROM maude_failure_index WHERE product_code IN ({placeholders})",
            codes)
    else:
        out["failures"] = 0
    # Round 246. The count above covers **at most 200 product codes** - `codes` is capped because a list
    # is rendered from it. Measured 2026-12-05 on the 14 Medtronic entities their code counts are 141,
    # 162, 153, 24, 70, 22, 26, 13, 21, 21, 3, 1, 5, 3: the largest is 162, no entity is truncated, and
    # 196,188 is exact. That is luck rather than a property of the computation - a labeler with 300 codes
    # would have its failure count silently undercounted by whatever the missing 100 carry, and the
    # number would look exactly like this one. The list's cap is already recorded
    # (`product_codes_capped`); the count needs its own flag, because a reader who sees 「196,188 条」
    # has no way to know which codes produced it.
    out["failures_capped"] = bool(codes) and bool(out.get("product_codes_capped"))
    try:
        # Round 175. The register files 181,161 devices (3.45%) under a brand name that is not a name - 「NA」 105,723, 「N/A」 52,912,
        # 「N.A.」 22,178 - and they appeared in the brand ranking as if they were products: the Medtronic page showed 「N/A 4,986」 and
        # 「n/a 1,253」 among real brands. They are now excluded from the ranking and counted separately, because "this company has 181
        # devices without a brand name" is information, while a row called N/A is noise dressed as a product.
        out["brands_junk_devices"] = int(store.conn.execute(
            f"SELECT COUNT(*) FROM udi_device WHERE labeler_duns = ? "
            f"AND UPPER(TRIM(COALESCE(brand_name,''))) IN ({_JUNK_BRAND_SQL})", (duns,)).fetchone()[0] or 0)
        out["brands"] = [
            {"brand": str(r[0]), "devices": int(r[1])}
            for r in store.conn.execute(
                "SELECT brand_name, COUNT(*) FROM udi_device WHERE labeler_duns = ? "
                "AND brand_name IS NOT NULL AND brand_name <> '' "
                f"AND UPPER(TRIM(brand_name)) NOT IN ({_JUNK_BRAND_SQL}) "
                "GROUP BY brand_name ORDER BY 2 DESC LIMIT 12", (duns,))
        ]
        # Round 41: this list is the top 12 by device count, and both the page and the export called it 「品牌」 without
        # saying so. Measured on Zimmer Biomet: three different companies exported exactly 12 brands each, which is the
        # shape of a cap, not of a register. The total is what lets the cut be stated.
        out["brands_total"] = int(store.conn.execute(
            "SELECT COUNT(DISTINCT brand_name) FROM udi_device WHERE labeler_duns = ? "
            "AND brand_name IS NOT NULL AND brand_name <> '' "
            f"AND UPPER(TRIM(brand_name)) NOT IN ({_JUNK_BRAND_SQL})", (duns,)).fetchone()[0] or 0)
    except Exception as error:  # noqa: BLE001
        quiet.note("_company_data@1955", error)
        out["brands"] = []
        out["brands_total"] = 0

    # What the brands we just listed have reported to MAUDE. Name matching, not attribution: MAUDE brand
    # strings are free text typed by reporters, so a match is a lead to check against the device's own
    # record. Measured on MEDLINE INDUSTRIES: 326 reports across its 12 listed brands in 1 ms, and one of
    # the matches was NAMIC - a brand it owns, next to the ones a reader would expect, which is exactly
    # why the label has to say what the match is.
    # Both sides have to be normalised the same way. Measured on MEDTRONIC SOFAMOR DANEK: its brands are
    # stored as "CD HORIZON® Spinal System" and "CD Horizon™ ModuLeX™ Spinal System", while MAUDE holds a
    # normalised key - so a plain IN(...) match returned 0 for a company with 45,433 devices. The registry
    # side is normalised with the same function the failure index uses on its side.
    try:
        # normalise_brand, not normalise_model: the index keeps word boundaries (MAUDE holds
        # "CD HORIZON") while a model key drops every separator. Using the model function matched nothing
        # for a company with 45,433 devices.
        #
        # Every brand name the labeler uses, not the twelve on display. Measured on MEDTRONIC SOFAMOR
        # DANEK: 416 distinct names, and matching all of them is 2 ms - while the twelve most common
        # missed whole families, because a brand can appear on one device and still carry reports.
        from .failure_index import normalise_brand

        raw_brands = [str(row[0]) for row in store.conn.execute(
            "SELECT DISTINCT brand_name FROM udi_device WHERE labeler_duns = ?"
            " AND brand_name IS NOT NULL AND brand_name <> ''", (duns,))]
        brand_names = sorted({normalise_brand(name) for name in raw_brands})
        # A one-word placeholder is not a name anyone can match on; "N/A" is literally stored as a brand
        # by some labelers and would sweep in unrelated reports.
        brand_names = [name for name in brand_names
                       if len(name) >= 6 and name not in ("NA", "NONE", "UNKNOWN", "NOTAPPLICABLE")]
        out["brand_names_total"] = len(brand_names)
        brand_names = brand_names[:2000]
    except Exception as error:  # noqa: BLE001 - without the normaliser, match on the raw names
        quiet.note("_company_data@1987", error)
        brand_names = [str(item["brand"]) for item in (out.get("brands") or [])]
        out["brand_names_total"] = len(brand_names)
    brand_shape: dict[str, Any] = {"brands": int(out.get("brand_names_total") or len(brand_names)),
                                   "total": 0, "by_brand": [], "by_event": {}}
    if brand_names:
        marks = ",".join("?" for _ in brand_names)
        try:
            brand_shape["total"] = scalar(
                f"SELECT COUNT(*) FROM maude_failure_index WHERE brand_norm IN ({marks})",
                brand_names)
            brand_shape["by_brand"] = [
                {"brand": str(r[0]), "reports": int(r[1] or 0)}
                for r in store.conn.execute(
                    f"SELECT brand_norm, COUNT(*) AS n FROM maude_failure_index"
                    f" WHERE brand_norm IN ({marks}) GROUP BY 1 ORDER BY n DESC LIMIT 6",
                    brand_names)]
            brand_shape["by_event"] = {
                str(r[0] or "未标注"): int(r[1] or 0) for r in store.conn.execute(
                    f"SELECT event_type, COUNT(*) FROM maude_failure_index"
                    f" WHERE brand_norm IN ({marks}) GROUP BY 1", brand_names)}
        except Exception as error:  # noqa: BLE001 - no failure index is a stated gap
            quiet.note("_company_data@2008", error)
            brand_shape = {"brands": len(brand_names), "total": 0, "by_brand": [], "by_event": {}}
    out["brand_failures"] = brand_shape

    # The registry holds the legal entity ("MEDTRONIC SOFAMOR DANEK, INC."); registry sponsors are
    # filed under the group ("Medtronic"). Try the full name, then the first distinctive token, and
    # label the weaker match rather than reporting zero trials for a company that runs thousands.
    trials = trials_for_sponsor(store, name, limit=8)
    trial_method = "exact"
    # Round 67, measured: `MEDTRONIC SOFAMOR DANEK` is itself a query key, and it holds **1** study, so the old rule - fall back to the group name
    # only when the exact match is **zero** - never fired and the page said "1 个在研试验" for a company the register reports 1,678 studies for. A
    # non-zero number is not the same as an answer: when the group name finds more, that is the number a reader is asking about, and both belong on
    # the page. (The exact number is kept: it is what "we searched this legal name and found 1" honestly means.)
    first = name.replace(",", " ").split()
    candidate = first[0] if first and len(first[0]) >= 5 else ""
    trial_exact = int(trials.get("trials") or 0)
    if candidate:
        group_trials = trials_for_sponsor(store, candidate, limit=8)
        if int(group_trials.get("trials") or 0) > trial_exact:
            trials = group_trials
            trial_method = "group"
    out["trials"] = int(trials.get("trials") or 0)
    # Round 194: carry the registry's own total so no page can present the harvest cap as a count.
    out["trial_reported"] = trials.get("reported")
    out["trial_capped"] = bool(trials.get("capped"))
    out["trial_recent"] = trials.get("recent") or []
    out["trial_method"] = trial_method
    out["trial_exact"] = trial_exact
    out["trial_sponsor"] = trials.get("organization") or trials.get("sponsor") or name
    out["trial_gap"] = None if out["trials"] else "no_trial_for_this_sponsor"

    # The people those trials name. The claim is exact and narrow - "this person is recorded as an
    # official of this trial" - and every row keeps its NCT so a reader can re-check the record.
    # Empty is a stated gap with a reason code, never a blank: `trial_official` only exists after
    # tools/import_officials.py has run, and "no officials" must not look like "not imported".
    officials: list[dict[str, Any]] = []
    official_gap: str | None = "officials_not_imported"
    recent_ids = [str(item.get("nct_id")) for item in (trials.get("recent") or [])
                  if item.get("nct_id")]
    try:
        present = store.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='trial_official'").fetchone()
    except Exception as error:  # noqa: BLE001 - an unreadable schema is a stated gap
        quiet.note("_company_data@officials_schema", error)
        present = None
        official_gap = "officials_table_unreadable"
    if present:
        if not recent_ids:
            official_gap = "no_trial_to_name_officials"
        else:
            marks = ",".join("?" for _ in recent_ids)
            try:
                officials = [
                    {"nct_id": str(row[0]), "person": str(row[1]), "role": str(row[2] or ""),
                     "affiliation": str(row[3] or "")}
                    for row in store.conn.execute(
                        f"SELECT nct_id, person, role, affiliation FROM trial_official"
                        f" WHERE nct_id IN ({marks})"
                        f" ORDER BY CASE role WHEN 'PRINCIPAL_INVESTIGATOR' THEN 0 ELSE 1 END,"
                        f" person LIMIT 120", recent_ids)]
                # The name column is free text and sponsors do file departments in it. The query
                # above fetches deeper than the 24 shown so this filter cannot empty a list that
                # has people in it: measured 2026-12-05, 661 of 681 sponsors have no organisation
                # names at all, but Johnson & Johnson Pharmaceutical Research has 74 of 76.
                officials, dropped = split_officials(officials, name)
                officials = officials[:24]
                out["officials_dropped_as_organisations"] = len(dropped)
                official_gap = None if officials else "no_official_named_for_these_trials"
            except Exception as error:  # noqa: BLE001
                quiet.note("_company_data@officials", error)
                official_gap = "officials_table_unreadable"
    out["officials"] = officials
    out["official_gap"] = official_gap

    patents = patents_for_assignee(store, name, limit=8, include_variants=True)
    out["patents"] = int(patents.get("patents") or 0)
    out["patent_recent"] = patents.get("recent") or []
    out["patent_variants"] = patents.get("variants") or []
    out["patent_searched_for"] = int(patents.get("searched_for") or 0)
    # Round 65: the gap used to be inferred from `searched_for == 0`, so "we looked and the documents name somebody else"
    # and "we never looked" and "no table" all collapsed into 「专利表还没有导入过数据」. Measured on the live page for
    # BIOMET: it said the tables were absent while they held 405 applicant rows. The method is the evidence; use it.
    # Round 67: the product-code scope of this company's MAUDE population, read from a precomputed table because the
    # join through json_each costs 4.8 s per company. Measured for BIOMET: the brand-name match in §2 shows 2 events while
    # the codes this entity files under carry 1,272 - a population 600× larger that the page never mentioned.
    try:
        from .maude_scope import family as maude_family_of
        from .maude_scope import scope as maude_scope_of

        out["maude_scope"] = maude_scope_of(store, name)
        out["maude_family"] = maude_family_of(store, name, exclude=name)
        # Rendered here, where both halves are known; the template must not reach for a helper with missing arguments
        # (that mistake put a `data` reference into the device dossier twice today).
        out["maude_scope_note"] = _maude_code_scope_note(out["maude_scope"], out["maude_family"])
    except Exception:  # noqa: BLE001 - the section renders without this
        out["maude_scope"] = None
        out["maude_family"] = []
        out["maude_scope_note"] = ""

    if out["patents"]:
        out["patent_gap"] = None
    elif str(patents.get("method") or "") == "none" or not _patent_tables_present(store):
        out["patent_gap"] = "patent_bulk_tables_absent"
    elif out["patent_searched_for"]:
        out["patent_gap"] = "patent_only_searched_not_recorded"
    else:
        out["patent_gap"] = "patent_assignee_not_fetched"
    # Group-level: other legal entities whose name contains this one. Labelled, never merged into the count above - the
    # same rule the failure index follows, because "Zimmer Biomet Spine" filing is not "BIOMET" filing.
    try:
        needle = f"%{name.upper()}%"
        out["patent_group"] = int(store.conn.execute(
            "SELECT COUNT(*) FROM bulk_patent_assignee"
            " WHERE organization_norm LIKE ? AND organization_norm <> ?"
            "   AND COALESCE(assignee_type,'applicant') <> 'query_matched'",
            (needle, name.upper())).fetchone()[0])
        out["patent_group_names"] = [str(row[0]) for row in store.conn.execute(
            "SELECT DISTINCT organization_norm FROM bulk_patent_assignee"
            " WHERE organization_norm LIKE ? AND organization_norm <> ?"
            "   AND COALESCE(assignee_type,'applicant') <> 'query_matched' LIMIT 5",
            (needle, name.upper()))]
    except Exception:  # noqa: BLE001 - the group line is extra, never the section
        out["patent_group"] = 0
        out["patent_group_names"] = []

    # A company name is *supposed* to be common: "medtronic" occurs in 117 of 2,552 papers, which
    # the device-level 2% cut-off would call generic. At company level that frequency is the signal,
    # so the allowance is raised and the weaker claim is labelled in the page.
    papers = papers_for_tokens(store, tokenise(name), max_df_ratio=0.10)
    out["papers"] = int(papers.get("papers") or 0)
    out["paper_recent"] = papers.get("recent") or []
    out["paper_terms"] = papers.get("terms") or []
    out["paper_gap"] = (None if out["papers"]
                        else ("paper_index_absent" if not papers.get("available")
                              else "no_paper_mentions_this_device"))

    topics = []
    for topic in snapshot.get("topics") or []:
        for company in topic.get("companies") or []:
            if str(company.get("organization_id") or "") and (
                    str(company.get("display_name") or "").lower() == name.lower()
                    or str(company.get("organization_id") or "").lower() in name.lower()
                    or name.lower().startswith(str(company.get("display_name") or "###").lower())):
                topics.append({"topic_id": topic.get("topic_id"),
                               "label_zh": topic.get("label_zh"),
                               "description": topic.get("description"),
                               "evidence_total": company.get("evidence_total")})
                break
    out["topics"] = topics
    # "This company is not in the graph" and "the graph has no evidence" are different statements.
    out["topic_gap"] = None if topics else (
        "company_not_in_technology_map" if (snapshot.get("topics")) else "no_topic_evidence")

    # Technology areas from the FDA product-code classification: this answers for every labeler in
    # the register, not only the three the radar graph tracks. It is a different claim from the map -
    # the map is what a company published about, this is what it registered.
    from .product_codes import classes_for_codes, specialty_counts

    code_cap = 400
    codes_for_areas = codes[:code_cap]
    out["area_codes_used"] = len(codes_for_areas)
    # The true number of codes, not the length of the display list: a company with 500 codes
    # must not be described as having 200.
    out["area_codes_total"] = out.get("product_code_total") or len(codes)
    out["specialties"] = specialty_counts(store, codes_for_areas)
    classes = classes_for_codes(store, codes_for_areas)
    examples: dict[str, list[str]] = {}
    for code in codes_for_areas:
        meta = classes.get(code)
        if not meta:
            continue
        name = str(meta.get("medical_specialty") or "").strip() or "Unclassified"
        label = str(meta.get("device_name") or "").strip()
        if label and label not in examples.setdefault(name, []):
            examples[name].append(label)
    out["specialty_examples"] = {k: v[:3] for k, v in examples.items()}
    # The field this company mostly registers in, and what that field's literature says. A reader
    # looking up a manufacturer is one hop away from "what is being published around their products",
    # which is the question this product exists for.
    try:
        # specialty_counts returns a list of {"specialty", "codes"} dicts, not a mapping - reading it as
        # a mapping raised inside the try and silently produced an empty block for every company.
        ranked = sorted((row for row in (out["specialties"] or []) if isinstance(row, dict)),
                        key=lambda row: -int(row.get("codes") or 0))
        primary, primary_codes = "", 0
        for row in ranked:
            name = str(row.get("specialty") or "")
            if name and name != "Unknown" and int(row.get("codes") or 0):
                primary, primary_codes = name, int(row.get("codes") or 0)
                break
        if primary:
            from .paper_passes import field_topics, recent_for

            out["primary_specialty"] = primary
            out["primary_specialty_count"] = primary_codes
            out["field_topics"] = field_topics(store, primary, limit=8)
            out["field_recent"] = recent_for(store, primary, limit=5)
    except Exception as error:  # noqa: BLE001 - no literature yet is a stated gap
        quiet.note("_company_data@2110", error)
        out["primary_specialty"] = ""
        out["field_topics"] = []
        out["field_recent"] = []
    from .product_codes import table_present as classification_present

    out["area_gap"] = None if out["specialties"] else (
        "product_classification_absent" if not classification_present(store)
        else "no_classified_product_code")
    return out


def _group_company_data(store: Any, group: Any) -> dict[str, Any]:
    """A group in the shape `_company_data` returns, so /compare and its export share one definition.

    Round 77: the export branch resolved names itself and knew nothing about groups, so `/download?q=美敦力,强生&kind=compare` answered **200 with a
    header-only CSV** - worse than the earlier 500, because it looked like success. One helper, two call sites.
    """
    from . import groups as _groups_mod

    joined = _groups_mod.summary(store, group)
    return {
        "found": True,
        "company_name": f"{group.label}（{len(joined['entities'])} 个法人）",
        "query": group.key,
        "devices": joined["devices"],
        "clearances": joined["clearances"],
        "failures": joined["failures"]["total"],
        "trials": joined["studies"],
        "patents": joined["patents"]["held"],
        "papers": None,
        "clearances_unlinked": joined["clearances"] == 0,
        # Patents for a group are a **sample** of what the source reports (波科: 52 of 218,444 = 0.02%), so the export's coverage column must not say
        # "yes". The page states the share; the file says "no" and the reader goes to the page for the denominator.
        "patent_gap": "group_partial_coverage",
        "group": group,
        # The denominator the page needs to平摊 numbers over legal entities without re-querying.
        "group_entities": len(joined["entities"]),
    }


def _per_entity_sentence(rows: Sequence[Mapping[str, Any]]) -> str:
    """One sentence about the shape these groups have, not about which is better.

    Round 80. The page printed counts and left the arithmetic to the reader; the sentence that follows is the arithmetic, said out loud, with the
    one caveat that matters: a high trial-per-entity or a low device-per-entity is a **registration structure**, not a quality rank. The data cannot
    support "better", so the sentence never says it.
    """
    def value(item: Mapping[str, Any], key: str) -> float | None:
        try:
            entities = int(item.get("group_entities") or 0)
            number = item.get(key)
        except (TypeError, ValueError):
            return None
        if not entities or number is None:
            return None
        return int(number) / entities

    trials = [(str(i.get("company_name") or "").split("（")[0], value(i, "trials")) for i in rows]
    devices = [(str(i.get("company_name") or "").split("（")[0], value(i, "devices")) for i in rows]
    trials = [(n, v) for n, v in trials if v]
    devices = [(n, v) for n, v in devices if v]
    if len(trials) < 2 or len(devices) < 2:
        return ""
    top_trials = max(trials, key=lambda pair: pair[1])
    top_devices = max(devices, key=lambda pair: pair[1])
    return (f'<p class="lede">按法人平摊：<b>{esc(top_trials[0])}</b> 每个法人平均 '
            f'<b>{top_trials[1]:,.0f}</b> 个试验，是三家里最高的；'
            f'<b>{esc(top_devices[0])}</b> 每个法人平均 <b>{top_devices[1]:,.0f}</b> 台器械，登记结构最分散。'
            '这是<b>结构</b>差异，不是优劣——注册多不等于产品线深，试验多为多中心拆分也可能是同一款产品。</p>')

def compare_page(*, companies: Sequence[Mapping[str, Any]],
                 substitutions: Mapping[str, str] | None = None,
                 data_recency: Mapping[str, Mapping[str, Any]] | None = None) -> str:
    """Two to four companies side by side.

    Built on the same per-company lookups the dossier uses, not on /api/radar/compare: that endpoint
    walks the whole graph and took longer than forty seconds to answer for two companies, which is
    useless behind a page. These numbers come from the register and the indexes and answer in about
    a second for four companies.

    ``substitutions`` maps a name the reader typed to the one that was looked up; it is printed so a
    reader who typed 美敦力 knows they are looking at Medtronic and not at something else.
    """
    from .watermark import utc_today

    swapped = dict(substitutions or {})
    found = [item for item in companies if item.get("found")]
    if not found:
        return layout(
            title="公司对比 · MedRadar",
            body=('<h1>没有可比的公司</h1>'
                  + gap_note("company_not_in_register")
                  + '<p class="small muted"><a href="/">← 重新查询</a></p>'),
            active="company")

    def cell(value: Any) -> str:
        # Round 289. `None` means "not compared on this basis", and printing 0 there says "none" - the
        # difference between "we did not compare this" and "there is nothing to compare" is the whole subject
        # of this programme. A group has no defined paper basis, so its column shows a dash.
        if value is None:
            return '<td class="num muted" title="集团口径未定义，不参与对比">—</td>'
        return f'<td class="num">{n(value)}</td>'

    # The PMA block is a dict on the company page; a comparison needs one comparable

    # number. None means the table was unreadable - a different answer from zero.

    for _item in found:

        _pma = _item.get("pma") or {}

        _item["pma_count"] = (int(_pma.get("count") or 0)

                               if _pma and not _item.get("pma_gap") else None)


    metrics = [
        ("注册设备", "devices"), ("批文", "clearances"), ("失效记录", "failures"),
        ("在研试验", "trials"),
        ("高风险批准", "pma_count"), ("专利", "patents"), ("相关论文", "papers"),
    ]
    def _header(item: Mapping[str, Any]) -> str:
        name = str(item.get("company_name") or "")
        typed = str(item.get("query") or "")
        # When a prefix resolved to one entity, the column says the entity - the typed string is in the note
        # below the table, so the header is not a claim about the group.
        label = name if not item.get("same_name_family") else f'{name}（法人之一）'
        title = f' 你查的是「{typed}」，这一列是 {name}' if item.get("same_name_family") else ""
        return (f'<th><a href="/company?q={esc(quote(name))}" title="{esc(title)}">'
                f'{esc(label)}</a></th>')

    header = "".join(_header(item) for item in found)

    # A zero is only a zero when we looked. The patent lane covers 92 applicants out of the whole register,
    # so "专利 0" for a company outside it reads as "it holds no patents" - which is a claim we cannot make.
    # The per-company lookup already records which case it is; the comparison used to drop that.
    gap_by_key = {"patents": "patent_gap", "trials": "trial_gap",
                  # A zero clearance count is "no 510(k) in our table carries this DUNS", not "no clearances".
                  # The per-company page says so; the comparison dropped it (audit round 166).
                  "clearances": "clearances_unlinked"}

    def _cell_for(item: Mapping[str, Any], key: str, top: Any) -> str:

        if key == "pma_count" and item.get("pma_count") is None:

            # Not a zero: the table was unreadable, so this company was not measured.

            # Printing 0 would put it in a comparison it did not take part in.

            return ('<td class="num muted" title="PMA 表读不出来，这一列没有测到">'

                    '—<span class="small"> 未测到</span></td>')
        # Round 289. `None` is "not compared on this basis" - a group has no defined paper basis - and `or 0`
        # below turns that into the same lie the PMA and clearance cells already guard against. The group
        # rows set `papers: None` on purpose; this is what reads it.
        if item.get(key) is None:
            return ('<td class="num muted" title="集团口径未定义，不参与对比">'
                    '—<span class="small"> 不比较</span></td>')
        value = item.get(key) or 0
        gap = gap_by_key.get(key)
        if key == "clearances" and int(value) == 0 and item.get("clearances_unlinked"):
            return ('<td class="num muted" title="批文按厂商 DUNS 关联；这家公司名下没有一条这样的关联，'
                    '不等于它没有批文">0<span class="small"> 未关联</span></td>')
        cover_less = (gap and int(value) == 0 and item.get(gap) == "patent_only_searched_not_recorded")
        if cover_less:
            # Searched and absent is still a real answer; it is the *coverage* that is partial, so the cell
            # says so rather than printing a zero that will be compared.
            return ('<td class="num muted" title="专利库只覆盖已抓取的受让人，'
                    '这家公司按名称搜过但没有入库记录">—<span class="small"> 未收录</span></td>')
        lead = " lead" if top is not None and value == top else ""
        return f'<td class="num{lead}">{n(value)}</td>'

    # Round 80: counts alone leave the arithmetic to the reader. Per-legal-entity averages are computed **only** where both sides of the ratio are on
    # the same basis - devices and trials are counted per legal name, so their per-name average is meaningful. Clearances are NOT: the harvested slice
    # covers 1,704 of 12,537 labelers and 波士顿科学 has no rows at all, so a clearance-per-device ratio would be a number about our harvest. Failures
    # are counted per **product code**, so a failure-per-device ratio would describe a code, not a company.
    group_rows = [c for c in found if c.get("group") is not None]
    per_entity_rows = ""
    if len(group_rows) >= 2:
        def _ratio(c: Mapping[str, Any], key: str) -> str:
            try:
                entities = int(c.get("group_entities") or 0)
            except (TypeError, ValueError):
                entities = 0
            value = c.get(key)
            if not entities or value is None:
                return "—"
            return f"{int(value) / entities:,.0f}"

        for label, key in (("每法人器械", "devices"), ("每法人试验", "trials"), ("每法人专利", "patents")):
            cells = "".join(f'<td class="num">{_ratio(c, key)}</td>' for c in group_rows)
            per_entity_rows += f"<tr><td>{label}</td>{cells}</tr>"
        per_entity_rows = (
            '<section class="card"><h2>平摊到每个法人</h2>'
            '<p class="small muted">只在<b>两侧口径一致</b>的指标上算：器械与试验都按法人登记/检索，'
            '所以「每个法人平均多少」是有意义的；<b>批文与失效不算</b>——批文只覆盖全库 1,704/12,537 家法人（波科在这张子集里为 0），'
            '失效是按<b>产品码</b>计的，除出来描述的是产品码，不是这家公司。</p>'
            '<table class="grid"><thead><tr><th>指标</th>'
            + "".join(f'<th>{esc(str(c.get("company_name") or ""))}</th>' for c in group_rows)
            + f'</tr></thead><tbody>{per_entity_rows}</tbody></table></section>')

    # The comparison resolves each typed name to ONE legal entity, same as the company page. Say which entity
    # each column is, and that the string matched others - otherwise "Medtronic" in a column reads as the group
    # (round 168 taught the company page this; the comparison still printed the bare name).
    covered = [item for item in found if item.get("patent_assignees_covered")]
    patent_coverage_note = ""
    if covered:
        counts = sorted({int(item.get("patent_assignees_covered") or 0) for item in covered})
        patent_coverage_note = (
            '<p class="small muted">专利库当前覆盖 '
            + ("、".join(f"{n(value)}" for value in counts))
            + ' 家已抓取的受让人；不在这份名单里的公司显示「未收录」，'
              '不是「没有专利」。</p>')
    family_notes = "".join(
        _same_name_family_block(str(item.get("query") or item.get("company_name") or ""),
                                item.get("same_name_family") or [])
        for item in found if item.get("same_name_family"))

    unlinked = [str(item.get("company_name") or "") for item in found
                if int(item.get("clearances") or 0) == 0 and item.get("clearances_unlinked")]
    # Round 123：`f'{'、'.join(…)}'` 同样是嵌套 f-string（外层 ' 里又用 '），只有 3.12 允许。
    # 先算好名字串，再拼进外层 f-string，语法回到 3.10 可编译。
    unlinked_names = "、".join(esc(name) for name in unlinked[:3])
    clearances_note = (f'<p class="small muted"><b>批文列的 0 标着「未关联」：</b>'
                       f'{unlinked_names} 名下没有一条按 DUNS 关联到 510(k) 的记录'
                       '——这是我们没有关联上来，不是它没有批文；我们手上没有独立的申请人索引可以核对。</p>'
                       ) if unlinked else ""

    rows = []
    for label, key in metrics:
        values = [item.get(key) or 0 for item in found]
        top = max(values) if values and max(values) > 0 else None
        cells = "".join(_cell_for(item, key, top) for item in found)
        rows.append(f"<tr><td>{esc(label)}</td>{cells}</tr>")
    # Round 80: the per-entity averages sit above the counts, because a reader comparing three groups is asking "which of these is
    # wider / more research-heavy per legal entity", not for a raw sum.
    table = (_per_entity_sentence([c for c in found if c.get("group") is not None]) + per_entity_rows +
             f'<div class="card"><table><thead><tr><th>指标</th>{header}</tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table></div>'
             # The two rows whose zero needs a sentence. Without them the patent row reads as a comparison of
             # patent holdings, and the paper row as a comparison of research, in a register where one of the
             # two lanes covers 92 applicants and the other only archived full texts.
             # Every claim kept, none deleted: 37% of this page used to be caveat text in five paragraphs, which
             # is honest and unreadable. The headline states the three limits that change a conclusion; the full
             # wording stays one click away.
             '<p class="small"><b>读这张表前要知道的三件事：</b>专利库只覆盖已抓取的受让人（「未收录」'
             '不等于没有专利）；论文列是名称匹配，不等于研究这家公司；失效记录是自愿上报的报告数，不是故障率。'
             + family_notes
             + clearances_note + patent_coverage_note +
             '<details><summary>完整口径</summary>'
             '<p class="muted small"><b>专利列</b>：只统计申请人字段为本公司的记录。专利库目前只覆盖已抓取的'
             '受让人，不在覆盖范围内的公司显示「未收录」而不是 0——那是"我们还没抓"，不是"它没有专利"；'
             '按名字搜到但未计入的记录单独标注。</p>'
             '<p class="muted small"><b>论文列</b>：按注册品牌名称在已归档全文中匹配。提到名称不等于研究这家'
             '公司或这台设备，而且索引只含已归档全文——摘要与付费墙后的正文不在内。</p>'
             '</details></p>')

    # Registrations by year, side by side: the only column here that says whether a company is moving.
    # Table, not bars - one company's backfill year (Medtronic 2015: 20,440) flattens every other bar to
    # a stub, which is exactly what the single-company block was changed away from last round.
    year_maps = [{str(item.get("year")): int(item.get("n") or 0)
                  for item in (company.get("device_years") or [])} for company in found]
    year_names = sorted({year for mapping in year_maps for year in mapping}, reverse=True)[:12]
    if year_names:
        this_year = str(utc_today())[:4]
        year_rows = []
        for year in year_names:
            values = [mapping.get(year) or 0 for mapping in year_maps]
            top = max(values) if values and max(values) > 0 else None
            cells = "".join(
                f'<td class="num{" lead" if top is not None and value == top else ""}">'
                f'{n(value) if value else "—"}</td>' for value in values)
            label = year + ("<span class=\"muted small\">·未满</span>" if year == this_year else "")
            year_rows.append(f"<tr><td>{label}</td>{cells}</tr>")
        year_table = (f'<div class="card"><table><thead><tr><th>年份</th>{header}</tr></thead>'
                      f'<tbody>{"".join(year_rows)}</tbody></table></div>'
                      '<p class="muted small">按 UDI 发布日期统计的注册台数，只列最近 12 个有记录的年份。'
                      '<b>这是 GUDID 的收录时间，不是研发时间</b>：登记可以晚于上市，早年设备也可能被'
                      '集中补录，当前年份未满。所以它说明记录节奏，不是研发投入的曲线。</p>')
    else:
        year_table = ""
    year_block = (f'<h2>注册登记按年</h2>{year_table}' if year_table else "")

    # How active the literature is in the fields each company sits in. A weighted mean over the company's
    # own product codes, so it answers "is this company's area moving", not "does this company publish".
    field_recency = data_recency if isinstance(data_recency, Mapping) else {}
    if field_recency:
        recency_rows = []
        for company in found:
            pairs = [(str(item["specialty"]), int(item["codes"]))
                     for item in (company.get("specialties") or []) if item.get("codes")]
            weighted, weight = 0.0, 0
            for name, codes in pairs:
                entry = field_recency.get(name) or {}
                if entry:
                    weighted += float(entry.get("pct") or 0) * codes
                    weight += codes
            if not weight:
                recency_rows.append(f'<tr><td>{esc(str(company.get("company_name") or ""))}</td>'
                                    f'<td class="num muted">—</td>'
                                    f'<td class="muted small">它的产品码没有落在已抓文献的领域里</td></tr>')
                continue
            mean = int(round(weighted / weight))
            top = sorted(((name, field_recency[name]) for name, _ in pairs if name in field_recency),
                         key=lambda pair: -int(pair[1].get("pct") or 0))[:3]
            detail = "；".join(f'{esc(name)} {int(entry.get("pct") or 0)}%'
                              for name, entry in top)
            recency_rows.append(f'<tr><td>{esc(str(company.get("company_name") or ""))}</td>'
                                f'<td class="num">{mean}%</td>'
                                f'<td class="muted small">{detail}</td></tr>')
        recency_block = (
            '<h2>所在领域的文献活跃度</h2>'
            '<div class="card"><table><thead><tr><th>公司</th><th>近 90 天文献占比</th>'
            '<th>它的主要领域</th></tr></thead>'
            f'<tbody>{"".join(recency_rows)}</tbody></table></div>'
            '<p class="muted small">按公司各产品码所在领域的「近 90 天发表占比」加权平均。'
            '<b>这衡量的是它所在赛道的文献活跃度，不是这家公司的产出</b>：'
            '一家公司自己发不发论文，这个数字都说明不了；它只说这个领域的近期工作在变多还是变少。</p>')
    else:
        recency_block = ""

    # What each company's brands have reported. Kept out of the metrics table above, because those are
    # counts of the company's own records while these are name matches into someone else's free text -
    # putting them in the same table would imply they are the same kind of number.
    reports = []
    for company in found:
        shape = company.get("brand_failures") or {}
        reports.append({
            "name": str(company.get("company_name") or company.get("query") or ""),
            "brands": int(shape.get("brands") or 0),
            "total": int(shape.get("total") or 0),
            "events": shape.get("by_event") or {},
        })
    if any(item["total"] for item in reports):
        rows = []
        for item in reports:
            events = item["events"]
            if item["total"]:
                cells = "".join(
                    f'<td class="num">{n(int(events.get(k) or 0))}</td>'
                    for k in ("Malfunction", "Injury", "Death"))
                rows.append(f'<tr><td>{esc(item["name"])}</td><td class="num">{n(item["total"])}</td>'
                            f'{cells}</tr>')
            else:
                # Zero matches is not zero reports: say which one it is.
                rows.append(f'<tr><td>{esc(item["name"])}</td>'
                            f'<td class="num" colspan="4">— 按 {n(item["brands"])} 个品牌名未匹配到</td></tr>')
        brand_table = (
            '<div class="card"><table><thead><tr><th>公司</th><th>报告数</th><th>故障</th>'
            '<th>伤害</th><th>死亡</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            '<p class="small">按注册品牌名称匹配 FDA MAUDE：<b>名称匹配，不是法定主体归属</b>，不跨法人合并。'
            '<details><summary>这意味着什么</summary>'
            '<p class="muted small">同一集团的不同公司各算各的；上报是自愿的，数字大小取决于有多少人在报，'
            '<b>不是故障率，不能用来比较谁更安全</b>。</p></details></p>')
    else:
        brand_table = ""
    brand_block = (f'<h2>品牌报告（名称匹配）</h2>{brand_table}' if brand_table else "")

    # Technology areas side by side: where two companies both register devices is where they compete.
    # A row is a specialty, a cell is how many of that company's product codes fall in it. This uses
    # the FDA classification, so it is "registered in", not "leads in" - the note says so.
    specialty_sets = [{item["specialty"]: int(item["codes"])
                       for item in (company.get("specialties") or [])} for company in found]
    area_names: dict[str, int] = {}
    for mapping in specialty_sets:
        for name, count in mapping.items():
            area_names[name] = area_names.get(name, 0) + count
    area_rows = []
    for name in sorted(area_names, key=lambda key: -area_names[key])[:12]:
        cells = "".join(
            f'<td class="num{" lead" if mapping.get(name) else ""}">'
            f'{n(mapping.get(name)) if mapping.get(name) else "—"}</td>'
            for mapping in specialty_sets)
        area_rows.append(f"<tr><td>{esc(name)}</td>{cells}</tr>")
    area_table = (f'<div class="card"><h4>技术领域（按 FDA 产品码分类）</h4>'
                  f'<p class="muted small">数字是该公司落在该领域的产品码数量；— 表示没有产品码落在那里。'
                  f'这是"注册了什么"，不是"发表了什么"，也不代表技术领先。</p>'
                  f'<table><thead><tr><th>技术领域</th>{header}</tr></thead>'
                  f'<tbody>{"".join(area_rows)}</tbody></table></div>'
                  if area_rows else gap_note("no_classified_product_code"))

    # Product-code overlap: the codes two companies both hold are where they actually compete.
    codes = [set(item.get("product_codes") or []) for item in found]
    shared = set.intersection(*codes) if codes else set()
    union = set.union(*codes) if codes else set()
    # A company with no classified product codes is a real state (its devices carry codes the
    # classification table does not cover), and it made this line divide by zero. Say it instead.
    if union:
        overlap_head = (f'<h4>共同覆盖的产品码 {n(len(shared))} 个'
                        f'（合计 {n(len(union))} 个，重合度 '
                        f'{(100.0 * len(shared) / len(union)):.0f}%）</h4>')
    else:
        overlap_head = ('<h4>没有可比较的产品码</h4>'
                        '<p class="muted small">这些公司在注册表里的产品码为空，'
                        '或都还没被产品码分类表覆盖，所以算不出重合度。</p>')
    overlap = (f'<div class="card">{overlap_head}'
               + (f'<p class="muted small">{esc("、".join(sorted(shared)[:40]))}</p>'
                  if shared else ('<p class="muted small">没有共同的产品码。</p>' if union else ''))
               + "</div>")

    brands = []
    for item in found:
        items = item.get("brands") or []
        listing = "".join(
            f'<tr><td><a href="/device?query={esc(b["brand"])}">{esc(b["brand"])}</a></td>'
            f'<td class="num">{n(b["devices"])}</td></tr>'
            for b in items[:5])
        brands.append(
            f'<div class="card"><h4><a href="/company?q={esc(quote(item.get("company_name")))}">'
            f'{esc(item.get("company_name"))}</a></h4>'
            f'<table><tbody>{listing or "<tr><td class=muted>无品牌记录</td></tr>"}</tbody>'
            f'</table></div>')

    missing = [item for item in companies if not item.get("found")]

    def _corrected_link(item: Mapping[str, Any], replacement: str) -> str:
        """The same comparison with one name replaced, so the reader keeps the other columns."""
        names = [str(entry.get("query") or "") for entry in companies]
        for index, entry in enumerate(companies):
            if entry is item:
                names[index] = replacement
        query = ",".join(name for name in names if name)
        return f'/compare?q={esc(quote(query))}'

    def _missing_line(item: Mapping[str, Any]) -> str:
        typed = esc(item.get("query"))
        # A device identifier in a comparison of companies: name the shape and offer the page that holds it,
        # before the suggestion list (which will be empty or irrelevant for an identifier).
        wrong_box = _wrong_box_hint(str(item.get("query") or ""))
        if wrong_box:
            return wrong_box.replace("不是公司名", "不是公司名，这里只比公司") 
        names = item.get("suggestions") or []
        if not names:
            return f'<p class="small muted">「{typed}」没有匹配到公司，未参与对比。</p>'
        links = "、".join(
            f'<a href="{_corrected_link(item, name)}">{esc(name)}</a>' for name in names[:3])
        return (f'<p class="small muted">「{typed}」没有匹配到公司，未参与对比。'
                f'注册表里的相近公司：{links}'
                f'<span class="muted">（点一个用正确名称重新对比）</span></p>')

    missing_html = "".join(_missing_line(item) for item in missing)
    # A swapped name is printed, not hidden: a reader who typed 美敦力 must be able to see that the
    # column is Medtronic and not a different company with a similar name.
    swapped_html = "".join(
        f'<p class="small muted">「{esc(typed)}」按英文法定名称「{esc(english)}」对比'
        f'<span class="muted">（中文名对照只是方便输入，不是注册表内容）</span></p>'
        for typed, english in swapped.items()) if swapped else ""

    body = f"""
<p class="small muted"><a href="/">← 重新查询</a></p>
<h1>公司对比</h1>
<p class="lede">{n(len(found))} 家公司并列。数字大的标出来，但"大"不等于"强"——
注册设备多是铺货广，批文多才是产品线深。</p>
<p class="small muted">导出：<a href="/download?kind=compare&format=md&q={esc(quote(','.join(str(c.get('company_name') or c.get('query')) for c in found)))}">Markdown</a>
 · <a href="/download?kind=compare&format=csv&q={esc(quote(','.join(str(c.get('company_name') or c.get('query')) for c in found)))}">CSV</a>
 · <a href="/download?kind=compare&format=json&q={esc(quote(','.join(str(c.get('company_name') or c.get('query')) for c in found)))}">JSON</a></p>
{swapped_html}
{missing_html}
{_compare_verdict(found, metrics)}
<h2>规模与产出</h2>
{table}
{year_block}
{recency_block}
{brand_block}
<h2>技术领域对比</h2>
{area_table}
<h2>竞争面</h2>
{overlap}
<h2>各自的品牌</h2>
{''.join(brands)}
"""
    # Round 194: `trial` holds at most ~200 rows per search key, so a column can show the same number for two companies whose real volume
    # differs by an order of magnitude. Where the registry's own total was recorded, say it; where it was not, say nothing rather than imply
    # the number is complete.
    capped_rows = [item for item in found if item.get("trial_capped")]
    if capped_rows:
        bits = "；".join(
            f'{esc(str(item.get("company_name") or "")[:40])} 存了 {n(int(item.get("trials") or 0))} 条，'
            f'登记库自报 {n(int(item.get("trial_reported") or 0))} 条'
            for item in capped_rows)
        body += ('<div class="gap"><b>「在研试验」这一行是抓取上限，不是总数。</b>'
                 f'{esc(bits)}。抓取按公司名分页，每家最多存到上限为止；'
                 '要完整数字得按那份名单逐家重抓，这页不假装有。'
                 '另外这一行<b>不分状态</b>：已完成的也算在内，所以它不是「在研」的数量。</div>')
    # Round 92: /compare was the last page without a trail (measured 0 of 12).
    return layout(title="公司对比 · MedRadar",
                  body=_crumbs([("首页", "/"), ("公司对比", "")]) + body, active="company")


def warmup(service: Any) -> dict[str, Any]:
    """Touch the stores before a reader does.

    Measured on a freshly restarted process: the first `/device?query=X1209255` took 15 s, of which
    `resolve` was 6.8 s and the paper history 4.1 s - for queries that answer in milliseconds once
    the pages are in memory. Nothing was slow; everything was cold. Index pages for a 5.2M-row table
    and the 785k-row paper index have to come off disk the first time.

    So the process reads them at startup, in a daemon thread, while nobody is waiting. Every step is
    allowed to fail: a deployment without a device register must still serve its pages.
    """
    report: dict[str, Any] = {"queries": 0, "papers": False, "errors": []}
    store = None
    try:
        from .reference import UdiReference

        path = service.paths.reference
        if not path.is_file():
            report["errors"].append("no device register")
            return report
        store = UdiReference(str(path))
        # One of each identifier shape, because each takes a different index - and the company and
        # brand shapes are the expensive ones (ten device timelines each). These are exactly the
        # examples the landing page offers, so the first reader who clicks one does not pay for it.
        for query in ("08800055700571", "K213506", "X1209255", "Medtronic", "Clydesdale"):
            try:
                from .device_view import resolve

                resolve(store, query)
                report["queries"] += 1
            except Exception as error:  # noqa: BLE001
                report["errors"].append(f"{query}: {type(error).__name__}")
        try:
            from .device_view import build as build_view

            corpus = service.paths.corpus
            build_view(store, "Medtronic", limit=10,
                       corpus_root=corpus if corpus.is_dir() else None)
            report["dossier"] = True
        except Exception as error:  # noqa: BLE001
            report["errors"].append(f"dossier: {type(error).__name__}")
        # The field pages need the 318k-term vocabulary loaded before their topic chips can be built.
        # Measured: the first /area in a fresh process took 1.1-1.35 s and every one after it 0.26-0.30 s,
        # with field_topics itself at 851-959 ms on the first call and 33 ms afterwards.
        try:
            from .paper_passes import field_topics

            field_topics(store, "Dental")
            report["vocabulary"] = True
        except Exception as error:  # noqa: BLE001 - no literature yet is normal
            report["errors"].append(f"vocabulary: {type(error).__name__}")

        try:
            from .papers_index import _total_papers

            _total_papers(store)
            report["papers"] = True
        except Exception as error:  # noqa: BLE001
            report["errors"].append(f"papers: {type(error).__name__}")
        # The landing page counts four stores; on a cold process those counts read millions of
        # index pages off disk and the first visitor paid for it (measured 8 s for "/").
        for key, sql in (("devices", "SELECT COUNT(*) FROM udi_device"),
                         ("failures", "SELECT COUNT(*) FROM maude_failure_index"),
                         ("trials", "SELECT COUNT(*) FROM trial"),
                         ("patents", "SELECT COUNT(*) FROM bulk_patent")):
            try:
                store.conn.execute(sql).fetchone()
                report[key] = True
            except Exception as error:  # noqa: BLE001 - an absent table is normal on a fresh deploy
                report["errors"].append(f"{key}: {type(error).__name__}")

        # Every page in the navigation, not just the landing page. Measured: /paper took 4.71 s for
        # the first reader after a restart and 0.29 s for the second - the whole cost was a cold
        # index, paid by whoever happened to open the second-most-prominent link in the nav. This
        # runs the same queries the pages run, so the pages' own caches are primed too.
        warmed: dict[str, Any] = {}
        # The suggestion table is 339,101 brand names and 1.3 s to build; a miss page must not be the
        # first caller.
        try:
            from .suggestions import suggest_brands, suggest_companies

            suggest_brands(store, "medtronic")
            suggest_companies(store, "medtronic")
            warmed["suggestions"] = True
        except Exception as error:  # noqa: BLE001
            report["errors"].append(f"suggestions: {type(error).__name__}")

        try:
            from .papers_index import brands_for_terms, distinctive_terms, paper_record, paper_terms

            row = store.conn.execute(
                "SELECT paper_id FROM paper_term GROUP BY paper_id "
                "ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
            sample = str(row[0]) if row and row[0] else None
            if sample:
                paper_record(store, sample)
                terms = [str(item["term"]) for item in paper_terms(store, sample, limit=60)]
                kept, _dropped = distinctive_terms(store, terms)
                brands_for_terms(store, kept, limit=30)
                warmed["paper"] = sample
        except Exception as error:  # noqa: BLE001
            report["errors"].append(f"paper: {type(error).__name__}")

        # /radar was not warmed at all and cost the first reader 3.8 s (measured cold, twice):
        # the feed reads the whole observation table. /compare likewise - 1.8 s cold, 0.29 s warm.
        try:
            from .health import change_stream

            with service.ledger() as ledger:
                change_stream(ledger, limit=40)
                ledger.raw("SELECT COUNT(*) AS n FROM observation")
            warmed["radar"] = True
        except Exception as error:  # noqa: BLE001 - no ledger is a normal first deployment
            report["errors"].append(f"radar: {type(error).__name__}")
        try:
            names, _substitutions = _resolve_compare_names(store, ["Medtronic", "Stryker"], {})
            for name in names[:2]:
                _company_data(store, name, snapshot={})
            warmed["compare"] = len(names)
        except Exception as error:  # noqa: BLE001
            report["errors"].append(f"compare: {type(error).__name__}")

        for name, builder in (("company", lambda: _company_data(store, "Medtronic", snapshot={})),
                              ("areas", lambda: __import__(
                                  "medradar.radar.specialty", fromlist=["read"]).read(store)),
                              ("sources", lambda: __import__(
                                  "medradar.radar.coverage", fromlist=["coverage"]).coverage(store))):
            try:
                builder()
                warmed[name] = True
            except Exception as error:  # noqa: BLE001 - a page that cannot warm still serves
                report["errors"].append(f"{name}: {type(error).__name__}")
        # Prime the rendered pages themselves. This is the step audit 06 said was missing: the data
        # below these routes was warm and the cache entry was not, so /compare still cost 1.76 s cold.
        primed: dict[str, bool] = {}
        for name, call in list(_PAGE_ROUTES.items()):
            try:
                call()
                primed[name] = True
            except Exception as error:  # noqa: BLE001 - a page that cannot warm still serves
                report["errors"].append(f"prime:{name}: {type(error).__name__}")
        report["primed"] = primed

        # Every field page, staggered.
        #
        # Measured: the first /area for a field that has not been read in this process costs 0.3-1.35 s
        # and every later one 0.26-0.34 s, because that field's rows come off disk then. Touring all
        # twenty fields paid it twenty times. Priming them all at once was measured to be worse than
        # useless - the burst competed with real requests and /compare went from 1.76 s to 4.6 s - so
        # they are spread out, one every two seconds, and the loop stops if the process is shutting down.
        #
        # This runs last: a reader who arrives during it has every page except the field they asked for.
        try:
            from .specialty import read as read_specialties

            names = [str(item.get("specialty") or "") for item in
                     (read_specialties(store).get("items") or [])]
            staggered: list[str] = []
            for name in names:
                if not name or _AREA_PRIMER is None:
                    continue
                try:
                    _AREA_PRIMER(name=name)
                    staggered.append(name)
                except Exception as error:  # noqa: BLE001 - one field must not stop the rest
                    report["errors"].append(f"prime:area:{name}: {type(error).__name__}")
                time.sleep(2.0)
            report["primed_areas"] = len(staggered)
        except Exception as error:  # noqa: BLE001
            report["errors"].append(f"prime:areas: {type(error).__name__}")
        report["warmed"] = warmed
    except Exception as error:  # noqa: BLE001
        report["errors"].append(f"{type(error).__name__}: {error}")
    finally:
        if store is not None:
            try:
                store.close()
            except Exception:  # noqa: BLE001
                pass
    return report


def paper_page(*, record: Mapping[str, Any] | None, terms: Sequence[Mapping[str, Any]],
               brands: Sequence[Mapping[str, Any]], paper_id: str,
               suggestions: Sequence[str] = (),
               title_matches: Sequence[Mapping[str, Any]] = (),
               terms_error: str = "", terms_unfiltered: str = "") -> str:
    """The reverse of the device dossier: a reader arrives with a paper and asks who makes the thing.

    Every other page here starts from a device. An engineer reading a paper has the opposite problem,
    and the honest answer is narrow: the index can say which registered brand names share the words
    this paper was indexed under. That is a lead to check, not a claim that the paper studies that
    product, and the page says so before the list rather than after it.
    """
    from .watermark import utc_today

    # The sentence above the chips says the list was filtered for cross-field vocabulary. When that filter
    # could not run, the words are still real but the sentence is not - say it here.
    unfiltered_note = (
        '<div class="gap"><b>这张词表这次没有过跨领域过滤。</b>'
        f'统计"哪些词在十个以上领域都出现"这一步读不出来（{esc(str(terms_unfiltered)[:70])}），'
        '所以下面会混进 each、analysis 这类到处都有的词——上面那句"只索引了注册表里出现过的名称"这次不成立。</div>'
    ) if terms_unfiltered else ""

    if record is None:
        # A reader who arrives with a title used to be told the paper was not in the index, which was
        # false whenever the title did match - the page only looked at identifiers. Titles are now
        # searched, and the matches are offered as candidates rather than as an identity: a title can
        # repeat across papers, and a paraphrased one will not match at all.
        # Round 185, clause (2): an identifier that exists **only** as a cache entry (biorxiv_10.…, PMC…) is not "not in the index" - we hold its
        # abstract or excerpt, and the page must say which level that is before showing it. This branch sits above the not-found wording.
        degraded = _degraded_paper_block(paper_id)
        if degraded:
            found = (f'<p class="small muted">这个编号在索引里没有全文条目，但我们为它存了降级文本——'
                     f'下面的层级说明它是什么、不是什么。</p>{degraded}')
        elif title_matches:
            rows = "".join(
                f'<tr><td><a href="/paper?id={esc(str(item.get("paper_id")))}">'
                f'{esc(str(item.get("title")))}</a></td>'
                f'<td class="muted small">{esc(str(item.get("journal") or ""))}</td>'
                f'<td class="muted small">{esc(str(item.get("published_at") or ""))}</td></tr>'
                for item in title_matches)
            found = (f'<h2>相关论文候选有 {len(title_matches)} 篇</h2>'
                     f'<p class="small muted">标题里有这几个字的有 {len(title_matches)} 篇；按 Scholar 术语扩展 / 标题与摘要匹配给出候选，不是唯一识别；'
                     '点开确认是哪一篇。</p>'
                     f'<div class="card"><table><thead><tr><th>标题</th><th>期刊</th>'
                     f'<th>发表日期</th></tr></thead><tbody>{rows}</tbody></table></div>')
        elif _claims_to_be_paper_id(paper_id):
            # A well-formed identifier we do not hold is a coverage statement.
            found = (gap_note("paper_not_in_index")
                     + '<p class="small muted">标题里也没有这几个字。索引只收录已归档全文，'
                       '摘要和付费墙后的正文不在内。</p>')
        else:
            # Not an identifier at all. "This paper is not in the index" would be a claim about a paper that
            # was never named - the same wording for both cases told the reader the wrong thing.
            found = ('<div class="gap"><b>「' + esc(str(paper_id)[:60]) + '」不像论文编号。</b>'
                     '这里认三种写法：<code>PMC13788955</code>、7–8 位数字的 PMID、'
                     '<code>10.xxxx/…</code> 形式的 DOI；或者直接给标题里的几个英文词。'
                     '刚才按标题也没找到匹配——索引只收录我们已归档全文的论文，'
                     '摘要和付费墙后的正文不在内。</div>')

        return layout(
            title="论文 · MedRadar",
            body=(_crumbs([("首页", "/"), ("论文反查", "/paper")])
                  + f'<h1>没有这篇论文：{esc(paper_id)}</h1>'
                  '<p class="lede">可以输入论文编号（如 PMC13788955），也可以输入标题里的几个词。</p>'
                  '<form class="search" method="get" action="/paper">'
                  f'<input type="search" name="id" value="{esc(paper_id)}" '
                  'aria-label="论文编号或标题关键词">'
                  '<button type="submit">反查</button></form>'
                  + _paper_primary_evidence(paper_id)
                  + found
                  + (f'<p class="small muted">例如：'
                     + " · ".join(f'<a href="/paper?id={esc(s)}">{esc(s)}</a>' for s in suggestions[:4])
                     + "</p>" if suggestions else "")),
            active="device")

    term_rows = "".join(
        f'<span class="chip">{esc(item["term"])} · {n(item["hits"])}</span>'
        for item in terms[:24])
    brand_rows = "".join(
        f'<tr><td><a href="/device?query={esc(item["brand_name"])}">'
        f'{esc(item["brand_name"])}</a></td>'
        f'<td class="num">{n(item.get("shared"))}</td>'
        f'<td class="muted small">{esc("、".join(item.get("shared_terms") or []))}</td></tr>'
        for item in brands)
    brand_html = (f'<div class="card"><table><thead><tr><th>已注册品牌</th><th>共同词</th>'
                  f'<th>是哪些词</th></tr></thead><tbody>{brand_rows}</tbody></table></div>'
                  if brand_rows else gap_note("no_registered_brand_shares_these_terms"))

    # A date after today is a journal pre-filling an upcoming issue, not a paper published in the
    # future. Measured in the live corpus: 14 of 3,366 records carry one (three at 2027-01-01).
    raw_date = str(record.get("year") or "")[:10]
    if raw_date and raw_date > str(utc_today()):
        date_note = f' · {esc(raw_date)}<span class="muted small">（期刊预填，尚未出版）</span>'
    else:
        date_note = f' · {esc(raw_date)}' if raw_date else ""

    body = f"""
{_crumbs([("首页", "/"), ("论文索引", "/preprints"), (paper_id, "")])}
{_paper_verdict(paper_id, terms, brands, record)}
{_degraded_paper_block(paper_id) if not record else '<p class="small muted">你读到的是：<b>索引里的全文条目</b>（不是仅摘要的降级记录）。</p>'}
<p class="small muted"><a href="/">← 重新查询</a></p>
<h1>{esc(record.get("title") or paper_id)}</h1>
{_paper_primary_evidence(paper_id)}
<p class="small muted">导出：<a href="/download?kind=paper&format=md&q={esc(quote(str(paper_id)))}">Markdown</a>
 · <a href="/download?kind=paper&format=csv&q={esc(quote(str(paper_id)))}">CSV</a>
 · <a href="/download?kind=paper&format=json&q={esc(quote(str(paper_id)))}">JSON</a>
 —— 词表与品牌线索都在里面，带出处和边界说明。</p>
<p class="lede">{esc(paper_id)}{date_note}</p>

<h2>这篇论文被索引到的词</h2>
<p class="muted small">只索引了注册表里出现过的名称，所以这张词表本身就是"这篇论文提到了哪些已知产品名"。</p>
<div class="chips">{term_rows or ('<span class="muted">索引词读不出来（' + esc(terms_error[:70]) + '）——不是这篇论文没有索引词</span>' if terms_error else '<span class="muted">没有索引词</span>')}</div>
{unfiltered_note}

<h2>这些词指向哪些已注册产品</h2>
<div class="gap"><b>先看清楚这是什么：</b>下面是<b>共用这些词</b>的已注册品牌名，
<b>不代表</b>这篇论文研究的就是这些产品。它是一条线索，判断还得打开原文核对。</div>
{brand_html}
"""
    # Round 44: the page shows the first 24 terms; the machine-readable total lets a checker compare it with the export
    # instead of reading 「前 24 个」 out of a sentence.
    return layout(title=f"{record.get('title') or paper_id} · MedRadar", active="device",
                  meta=(f'<meta name="medradar-terms-shown" content="{min(len(terms), 24)}">'
                        f'<meta name="medradar-terms-total" content="{len(terms)}">'),
                  body=(_crumbs([("首页", "/"), ("论文反查", "/paper")]) + body))


def _claims_to_be_paper_id(text: str) -> bool:
    """Does this string present itself as a paper identifier?

    A looser test than `_looks_like_paper_id`, because it answers a different question. Routing needs a strict
    shape - a bare five-digit number must not hijack the device search. A miss message needs only to know
    whether the reader was naming a paper at all: "PMC404" claims to be a PMC id even though real ones are
    longer, and telling that reader "this does not look like an identifier" is wrong.
    """
    import re

    token = text.strip()
    return bool(re.match(r"PMC\d+", token, re.IGNORECASE)
                or re.fullmatch(r"\d{6,9}", token)
                or re.fullmatch(r"10\.\d{4,9}/\S+", token))


def _looks_like_paper_id(text: str) -> bool:
    """Paper identifiers the paper page can accept, recognised by shape rather than by asking the database.

    A shape test is a claim about the string, not about the corpus: `PMC99999999` looks like a paper id and the
    paper page will say it does not hold it. That is the right division - this function only decides which page
    answers, never whether an answer exists.
    """
    import re

    token = text.strip()
    if re.fullmatch(r"PMC\d{4,9}", token, re.IGNORECASE):
        return True
    # A bare number is ambiguous and the two candidates have fixed lengths: a DUNS is exactly nine digits, and
    # PubMed identifiers are currently at most eight. Nine digits therefore belongs to the device search, where
    # a DUNS resolves to a company; sending it to the paper page would answer "no such paper" about a company
    # identifier, which is a wrong answer rather than a miss.
    if re.fullmatch(r"\d{7,8}", token):                       # a bare PMID
        return True
    if re.fullmatch(r"10\.\d{4,9}/\S+", token):              # a DOI
        return True
    return False


def order_area_items(items: Sequence[Mapping[str, Any]], order: str, *,
                     trends: Mapping[str, Any] | None = None,
                     recency: Mapping[str, Any] | None = None,
                     literature: Mapping[str, Any] | None = None) -> list[Mapping[str, Any]]:
    """The five orders of /areas, in one place.

    Two callers need them - the page and the export - and five orders implemented twice is how the file and
    the page end up disagreeing about which field comes first. The export had no orders at all before this.
    """
    trends = trends or {}
    recency = recency or {}
    literature = literature or {}

    def _paper_count(specialty: str) -> int:
        entry = literature.get(specialty) or {}
        return int(entry.get("papers") or entry.get("stored") or 0)

    def _recency_pct(specialty: str) -> int:
        return int((recency.get(specialty) or {}).get("pct") or 0)

    def _lift(entry: Mapping[str, Any]) -> float:
        row = trends.get(str(entry.get("specialty"))) or {}
        if not row.get("term"):
            return -1.0
        if int(row.get("recent_total") or 0) < TREND_SMALL_WINDOW:
            return -1.0
        return float(row.get("lift") or 0)

    rows = list(items)
    if order == "recent":
        return sorted(rows, key=lambda item: (-_recency_pct(str(item.get("specialty"))),
                                              -int(item.get("devices") or 0)))
    if order == "papers":
        return sorted(rows, key=lambda item: (-_paper_count(str(item.get("specialty"))),
                                              -int(item.get("devices") or 0)))
    if order == "pending":
        return sorted(rows, key=lambda item: (str(item.get("specialty")) in literature,
                                              -int(item.get("devices") or 0)))
    if order == "companies":
        return sorted(rows, key=lambda item: -int(item.get("companies") or 0))
    if order == "trend":
        return sorted(rows, key=lambda item: (-_lift(item), -int(item.get("devices") or 0)))
    return sorted(rows, key=lambda item: -int(item.get("devices") or 0))


def _official_and_direct_html(timeline: Any) -> str:
    """ENG-242：Level A（官方文件段落）与 Level B（标题级直接研究）两块 HTML。

    只做一层转发：真正的渲染在 `device_evidence_html` 里（纯函数、有 7 条测试）。
    缺字段时返回空串，页面不会因为证据缺失而 500。
    """
    try:
        from .device_evidence_html import render_evidence_blocks
        return render_evidence_blocks(timeline)
    except Exception:
        return ""


def _device_evidence_timeline(timeline: Any, store: Any, limit: int = 10) -> str:
    """One chronological view of when this device's evidence appeared - and which lane has no dates at all.

    Round 41 of the programme. The device page answered in five numbered sections (clearance / failures / trials / patents / papers) and never put
    them on one axis, so "when did anything happen here" needed the reader to hold five blocks in their head. The timeline answers it, and it is
    built from dates that already exist:

    * the register's `publish_date` for the device row;
    * `maude_failure_index.date_received` - one bounded query for the head device, because the timeline object carries **counts by type**, not events;
    * `trial.start_date` and the paper year, both already on the timeline object.

    Two lanes have no dates and the block says so rather than leaving a gap: clearances (the table stores the submission number and its text, not
    FDA's decision date) and patents (no grant date was fetched). A timeline that silently omitted them would read as "nothing happened".
    """
    refs = getattr(timeline, "refs", None) or []
    if not refs:
        return ""
    head = refs[0]
    events: list[tuple[str, str, str]] = []

    published = str(getattr(head, "publish_date", "") or "")[:10]
    if published:
        events.append((published, "注册", f"这台设备进入 UDI 注册表（{esc(str(getattr(head, 'device_key', ''))[:22])}）"))

    # Round 651. **The clearance date was on the page and missing from the timeline.**
    #
    # Measured 2026-12-10 on `/device?query=K133006`: the header of section 1 read 「批准 2014-04-17」 while this
    # block said 「没有一条带日期的证据」. The docstring above still claims "clearances (the table stores no FDA
    # decision date)" — that was true before round 611 added `DocumentSummary.decision_date`, which section 1
    # now renders. The timeline was never updated, so for a device whose only dated fact is its clearance, the
    # page contradicted itself on one screen.
    for number, clearance in (getattr(timeline, "clearances", None) or {}).items():
        day = str(getattr(clearance, "decision_date", "") or "")[:10]
        if not day:
            continue
        device_label = str(getattr(clearance, "index_device_name", "") or "").strip()
        label = f"FDA 批准 {esc(str(number))}"
        events.append((day, "批文", f"{label}——{esc(device_label[:60])}" if device_label else label))

    # One bounded query: the failure index stores one row per (product code, model, event type, date), so this returns dates, not a count.
    model = str(getattr(head, "version_or_model", "") or "")
    failure_dates = 0
    if model and store is not None:
        try:
            # The index stores `model_norm` **uppercase with punctuation removed** (`medtronic - beige` -> `MEDTRONICBEIGE`) and
            # `date_received` as **`YYYYMMDD`**. My first version compared `model.lower()` and sliced `[:10]`, which matched nothing and
            # printed an 8-digit date - a silently empty lane, in the block whose whole job is to show when things happened. Both rules are
            # reused from the indexer instead of re-derived.
            from .failure_index import normalise_model

            # A model that normalises to `NA`, `1` or `00` matches millions of unrelated rows - measured: `N/A` matches 147 M index rows,
            # `NA` 15.6 M, `1` 2.8 M. Attaching those dates to this device would be a false accusation of failure, so a degenerate key is
            # treated as "no match" and the block says the lane is empty.
            key = normalise_model(model)
            # `UNKNOWN` matched 1,158 index rows in the live store - the same false-attribution problem as `NA`, just long enough to slip past a
            # length test. A stop-list beats a cleverer heuristic here: these are words a filing uses when it does not know the model.
            if len(key) < 4 or key.isdigit() or key in {"UNKNOWN", "NONE", "NULL", "NIL", "TBD", "NA", "NAN"}:
                raise ValueError("degenerate model key")
            rows = store.conn.execute(
                "SELECT event_type, MAX(date_received) AS day FROM maude_failure_index "
                "WHERE model_norm = ? GROUP BY event_type ORDER BY day DESC LIMIT 5",
                (key,)).fetchall()
            for row in rows:
                raw_day = str(row[1] or "").strip()
                # `YYYYMMDD` -> `YYYY-MM-DD`; anything else is shown as stored rather than reformatted into a lie.
                day = (f"{raw_day[:4]}-{raw_day[4:6]}-{raw_day[6:8]}"
                       if len(raw_day) == 8 and raw_day.isdigit() else raw_day[:10])
                if day:
                    failure_dates += 1
                    events.append((day, "失效", f"{esc(str(row[0] or '事件'))} 的记录（型号精确匹配）"))
        except Exception:  # noqa: BLE001 - no dated failures is a gap the block states
            failure_dates = 0

    for history in (getattr(timeline, "trials", None) or {}).values():
        # `TrialHistory.trials` is a list on the live object but a **count** on the fixture several tests build; iterating an int raised
        # `TypeError: 'int' object is not iterable` and took the page down. Only sequences are walked.
        rows = getattr(history, "trials", None)
        if not isinstance(rows, (list, tuple)):
            break
        for trial in list(rows)[:3]:
            day = str(getattr(trial, "start_date", "") or "")[:10]
            if day:
                events.append((day, "试验", f"试验 {esc(str(getattr(trial, 'nct_id', '') or '')[:12])} 开始（{esc(str(getattr(trial, 'status', '') or ''))}）"))
        break  # the head device's own history is enough for one axis

    for history in (getattr(timeline, "papers", None) or {}).values():
        rows = getattr(history, "recent", None)
        if not isinstance(rows, (list, tuple)):
            break
        for paper in list(rows)[:3]:
            day = str((paper.get("year") if isinstance(paper, Mapping) else getattr(paper, "year", "")) or "")[:10]
            title = str((paper.get("title") if isinstance(paper, Mapping) else getattr(paper, "title", "")) or "")[:70]
            if day:
                events.append((day, "论文", esc(title) or "（无标题）"))
        break

    if not events:
        return ('<div class="gap"><b>没有一条带日期的证据。</b>'
                '这台设备在注册表里没有发布日期，失效、试验、论文也都没匹配到日期——'
                '不是「什么都没发生」，是「这一页能拿到的日期是空的」。</div>')

    events.sort(key=lambda item: item[0], reverse=True)
    shown = events[:limit]
    rows = "".join(f'<tr><td class="nw small">{esc(day)}</td><td class="small">{esc(kind)}</td>'
                   f'<td class="small">{label}</td></tr>' for day, kind, label in shown)
    kinds = ", ".join(f"{kind} {sum(1 for item in events if item[1] == kind)}" for kind in ("注册", "批文", "失效", "试验", "论文")
                      if any(item[1] == kind for item in events))
    gap = ""
    if not failure_dates:
        gap = ('<p class="small muted">失效一条带日期的记录都没有：要么这台设备没有被匹配到失效报告，'
               '要么型号归一后对不上——两种情况在「现场失效」一节里分开写。</p>')
    # Round 695. **Two or more dates are a timeline; one is a fact, and a fact does not need a chapter.**
    #
    # Measured 2026-12-10 on `/device?query=K263827`: the page held nine h2 and this one carried exactly one row
    # (`2026-11-23 批文 FDA 批准 K263827`), which §1 already prints as 「批准 2026-11-23」 in its card. A heading
    # that announces one entry gives the reader a section to scroll past, and it also pushes the five numbered
    # sections further down — the opposite of why round 41 built the axis (hold five blocks in one view).
    #
    # So: two or more events keep the heading, because then the axis really is doing the joining. One or none
    # renders without a heading, as a line of context above §1.
    _head = '<h2>证据时间轴</h2>' if len(events) > 1 else ''
    return (f'{_head}'
            f'<p class="small muted">按日期倒序，共 {len(events)} 条（{esc(kinds)}）；本表显示最近 {len(shown)} 条。'
            # Round 101, measured: the old sentence said 「专利没有抓授权日」, and that is false - `bulk_patent.patent_date` exists (980 rows) and
            # §4 prints it as 公开日. Patents are still kept off this axis, but for the honest reason: they belong to the **company**, and putting
            # them on a device's axis would attribute group-level evidence to one device. Clearances genuinely have no date - the 510(k) sidecars
            # carry only `device_description` and `indications`.
            '批文用 FDA 的决定日期（§1 卡片上那个）。'
            '专利也有日期（§4 每张专利卡片上的「公开日」就是它），但它属于<b>公司</b>而不是这台设备，'
            '放到这台设备的轴上会把公司级证据算成单台器械的证据，所以留在 §4。两者不在轴上，都不是没有发生。</p>'
            f'<div class="card"><table><thead><tr><th>日期</th><th>来源</th><th>发生了什么</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>{gap}')


def _ops_index() -> str:
    """Which of the twenty sections to read first, and on what cadence.

    Round 709. Measured 2026-12-10 with `read_page.py --heads` on `/ops`: **twenty `h2` sections flat**, from
    「计数口径」 to 「自检怎么跑」, with nothing saying which ones a person checks every night and which are
    one-time explanations. The longest is 15,154 characters (「每项检查守护的是哪句话」) and the two that answer
    「is anything broken」 are 4,672 and 1,964 — so the page's own length argues for reading it in the wrong order.

    A table of contents is the cheapest honest fix: it changes no section and adds one screen, and it lets the
    reader pick a cadence instead of scrolling. Three groups, by how often the answer changes:

    * **今晚** — what the last nightly run did, and whether the last check was green;
    * **这一周** — the patent crawl's pace and the window probe, which move over days;
    * **一次性的说明** — the counting rules, the claims, the self-check map: true until someone edits them.

    The anchors are the section ids already on the page (`_selfcheck_map_block` etc. emit `id=` on several); the
    rest are matched by their exact heading text through a fragment the browser resolves by id only, so any
    heading without an id is listed as plain text rather than as a link that would go nowhere.
    """
    tonight = [("最近一次夜间任务", "#night"), ("最近几晚（运维快照）", "#nights"),
               ("部署版本", "#deploy"), ("数据库存", "#store")]
    this_week = [("专利抓取：按晚", "#patent-nights"), ("专利抓取：近几天", "#patent-days"),
                 ("按周看：这条路还在工作吗", "#patent-weeks"), ("窗口探测：这扇门多久开一次", "#patent-window"),
                 ("预计算表的新旧（最差：太旧）", "#precomputed")]
    once = [("计数口径：行数 ≠ 记录数", "#count-units"), ("每项检查守护的是哪句话", "#selfcheck-map"),
            ("七个结论，各一个数，各一个来源", "#health"), ("我写下来的话，谁在盯着", "#claims"),
            ("公网入口", "#domain"), ("自检怎么跑", "")]
    rows = []
    for label, items in (("今晚", tonight), ("这一周", this_week), ("一次性的说明", once)):
        links = " · ".join(
            (f'<a href="{esc(href)}">{esc(text)}</a>' if href else esc(text))
            for text, href in items)
        rows.append(f'<tr><th>{esc(label)}</th><td class="small">{links}</td></tr>')
    return ('<div class="card"><h2 id="index">这一页怎么读</h2>'
            '<p class="small muted">二十节全部平铺在这一页上，按<b>多久会变一次</b>分三组。'
            '先看「今晚」那四节——它们每天都会变；其余是说明，读到需要时再看。</p>'
            f'<table class="grid"><tbody>{"".join(rows)}</tbody></table></div>')


def _ops_verdict(night: Mapping[str, Any], probe: Mapping[str, Any], build: Mapping[str, Any]) -> str:
    """What a maintainer can trust on this page, and which of the numbers are partly self-inflicted.

    Round 38 of the programme. `/ops` is nineteen blocks of machinery state and no statement of which numbers are comparable. Round 29-31 of this
    programme produced three wrong readings from exactly that gap: a CPU percentage with no denominator, a latency taken while the warm-up was
    running, and a request count that included my own probe loop. A maintainer reading this page needs those three confessions in one sentence,
    because otherwise the same mistakes get repeated by whoever is on shift next.

    The counts are the loader's own; the caveats are dated measurements, stated as properties of the page rather than as vague warnings.
    """
    parts: list[str] = []
    steps = list(night.get("steps") or [])
    if night.get("available") and steps:
        failed = [str(name) for name in (night.get("failed") or [])] or \
                 [str(step.get("step")) for step in steps if not step.get("ok")]
        run = str(night.get("run") or "")[:16].replace("T", " ")
        # `steps` is the **window** (20), not the run: my first version said "跑了 20 步、5 步没通过" for a run that had 36 steps and 4 failures,
        # which is the exact mistake `_night_summary` documents. The loader's own total is the only honest denominator.
        total = int(night.get("total_steps") or len(steps))
        clause = f"最近一次夜间任务（{run}）跑了 <b>{total}</b> 步"
        if night.get("truncated") and total > len(steps):
            clause += f"（这一页只显示最近 {len(steps)} 步）"
        clause += f"，<b>{len(failed)}</b> 步没通过" + (f"（{esc(', '.join(failed[:4]))}）" if failed else "，全部通过")
        parts.append(clause)
    elif night and not night.get("available"):
        parts.append("夜间任务还没有记录——这不是「最近一次通过了」，是「还没有跑过」")

    materialised = []
    parts.append("这一页的请求数包含<b>维护者自己的探测</b>（本机 loopback 与预热），所以它不是纯读者流量")
    parts.append("延迟类数字只有在<b>预热单元未运行</b>时才可比——重启会拉起预热，那时测到的是争用")
    parts.append("CPU 百分比必须配一个分母：单核 48% 在没有「每次请求多少毫秒」的情况下无法判断好坏")

    if not parts:
        return ""
    return '<div class="verdict"><p>' + "；".join(parts) + "。</p></div>"


def _radar_verdict(stats: Mapping[str, Any], feed: Mapping[str, Any], items: Sequence[Mapping[str, Any]]) -> str:
    """What this feed can and cannot tell you, before the table.

    Round 37 of the programme. `/radar` opened with four counters and then a table whose rows carry two very different meanings - a history backfill
    the moment a source was switched on, and a change we actually observed. The page already says so in a gap box under the table; the conclusion
    belongs first, because "how much of this is news" decides whether the page is worth a second look.

    The counts are the page's own, and the phase split is counted from the same rows the table renders, so the sentence cannot drift from them.
    """
    observations = int(stats.get("observations") or 0)
    changes = int(stats.get("changes") or 0)
    sources = int(stats.get("sources") or 0)
    if not observations:
        return ""

    backfill = sum(1 for item in items if str(item.get("discovery_phase") or "") == "INITIAL_DISCOVERY")
    shown = len(items)
    observed_rows = shown - backfill

    new_rows = int(stats.get("new_rows") or 0)
    updated_rows = int(stats.get("updated_rows") or 0)
    updated_obs = int(stats.get("updated_observations") or 0)
    if new_rows and updated_rows and updated_obs:
        # 行数 ≠ 记录数, applied to this table: the extra rows are updates of observations already counted once.
        head = (f'<b>{sources}</b> 个源累计 <b>{observations:,}</b> 条观测'
                + ('，每条恰好一条首次记录（NEW）' if new_rows == observations else f'，其中 {new_rows:,} 条有首次记录（NEW）'))
        if changes > observations:
            head += (f'；其中 <b>{updated_obs:,}</b> 条后来又变了，产生 <b>{updated_rows:,}</b> 条更新记录——'
                     f'所以变化记录 <b>{changes:,}</b> 条比观测数多 {changes - observations:,}，'
                     '多出来的是同一条观测的第二次记录，不是新东西')
        else:
            head += f'、<b>{changes:,}</b> 条变化记录'
        parts = [head]
    else:
        parts = [f'<b>{sources}</b> 个源累计 <b>{observations:,}</b> 条观测、<b>{changes:,}</b> 条变化记录']
    if shown:
        if backfill and observed_rows:
            parts.append(f"本页 {shown} 条里 <b>{backfill}</b> 条是<b>首次开启时的历史回填</b>，只有 <b>{observed_rows}</b> 条是我们观察到的变化")
        elif backfill:
            parts.append(f"本页 {shown} 条<b>全部</b>是首次开启时的历史回填——这一刻没有观察到新变化，不代表没有变化")
        else:
            parts.append(f"本页 {shown} 条都是观察到的变化，没有历史回填")
    parts.append("「NEW」只说明这条记录是第一次出现在我们的台账里，不说明它是刚发生的新闻或监管决定")
    return '<div class="verdict"><p>' + "；".join(parts) + "。</p></div>"


def _paper_verdict(paper_id: str, terms: Sequence[Mapping[str, Any]], brands: Sequence[Mapping[str, Any]],
                  record: Mapping[str, Any] | None, shown: int = 24) -> str:
    """What this page is evidence *of*, before the chips and the brand table.

    Round 36 of the programme. `/paper` opened with a small muted line ("你读到的是：索引里的全文条目") and then two blocks a reader can easily
    conflate: a list of indexed words, and a table of registered brands that share them. The distinction - "this paper mentions known product names"
    versus "this paper studied those products" - is the whole reason the page keeps them apart, and it was stated in a gap box rather than as the
    page's conclusion.

    Every clause carries its denominator, and the level of the record is named: an index entry with terms is not an abstract, and neither is a
    full text.
    """
    if record is None:
        return ""
    total_terms = len(terms)
    brand_total = len(brands)
    parts: list[str] = []
    level = "索引里的全文条目" if not record.get("abstract_level") else "降级记录（摘要或节选级）"
    parts.append(f"你读到的是<b>{esc(level)}</b>，不是论文原文")
    if total_terms:
        shown_note = f"（本页显示前 {shown} 个）" if total_terms > shown else ""
        parts.append(f"它被索引到 <b>{total_terms:,} 个</b>词{shown_note}")
    else:
        parts.append("它没有被索引到任何词——这是「没有命中已知名称」，不是「这篇论文没有内容」")
    if brand_total:
        parts.append(f"这些词共指向 <b>{brand_total:,} 个</b>已注册品牌名，"
                     "但那只是<b>共用词</b>：能证明这篇论文提到了这些名字，不能证明它研究的是这些产品")
    else:
        parts.append("这些词没有指向任何已注册品牌名——线索到这里为止，判断要回到原文")
    return '<div class="verdict"><p>' + "；".join(parts) + "。</p></div>"


def _sources_verdict(shape: Mapping[str, Any], bodyless: Mapping[str, Any], nightly: Mapping[str, Any]) -> str:
    """What this corpus can and cannot answer, before any table.

    Round 35 of the programme. `/sources` is the page that exists to say "this tool knows X and does not know Y", and it opened with a lede and
    eight blocks of tables - no single sentence a reader could carry away. The sentence has to be made of the page's own numbers, and it has to
    name the two lanes where absence is structural rather than accidental: patents cover only the assignees that were fetched, and trials only the
    companies somebody searched for.

    Every clause is emitted only when its number is present - a verdict that invents a count is worse than no verdict.
    """
    parts: list[str] = []
    assignees = int(shape.get("patent_assignees") or 0)
    sponsors = int(shape.get("trial_sponsors") or 0)
    fixed = int(shape.get("failure_models") or 0)
    specialties = int(shape.get("specialties") or 0)
    register_codes = int(shape.get("register_codes") or 0)
    checked = int(shape.get("failure_codes_checked") or 0)

    can = []
    if specialties and register_codes:
        can.append(f"某个产品码归在哪个专科（<b>{specialties}</b> 个专科、对照注册表 <b>{register_codes:,}</b> 个产品码）")
    if fixed:
        can.append(f"哪些型号被投诉过（失效记录覆盖 <b>{fixed:,}</b> 个型号）")
    if can:
        parts.append("这份库能回答：" + "、".join(can))

    cannot = []
    if assignees:
        cannot.append(f"<b>谁在研发下一代</b>——专利只覆盖已抓取的 <b>{assignees:,}</b> 家受让人，其他公司的专利不在这里")
    if sponsors:
        cannot.append(f"<b>某个领域有多少在研试验</b>——试验表是按公司名检索填的（<b>{sponsors:,}</b> 家申办方），没搜过的公司不会出现")
    if checked and register_codes and checked < register_codes:
        cannot.append(f"<b>每个产品码都有失效数据</b>——扫过 <b>{checked:,}</b> 个产品码，注册表里有 <b>{register_codes:,}</b> 个")
    if cannot:
        parts.append("不能回答：" + "、".join(cannot))

    # "345 / 351" is what the block below prints: the pool, and how much of it was rescued. Saying only the total would overstate the gap.
    held = int(bodyless.get("total") or 0) if isinstance(bodyless, Mapping) else 0
    rescued = int(bodyless.get("downgraded") or 0) if isinstance(bodyless, Mapping) else 0
    if held:
        tail = ""
        if rescued:
            tail = (f"，其中 <b>{rescued:,}</b> 条已经降级为摘要或开放全文节选（{100.0 * rescued / held:.0f}%），"
                    "剩下的是连摘要都拿不到的")
        parts.append(f"另有 <b>{held:,}</b> 条记录「知道它存在但拿不到正文」{tail}；"
                     "每一条都带着原因，没有被悄悄算进任何结论")

    if not parts:
        return ""
    return '<div class="verdict"><p>' + "；".join(parts) + "。</p></div>"


def _area_verdict(specialty: str, summary: Mapping[str, Any], companies: Sequence[Mapping[str, Any]],
                  data: Mapping[str, Any]) -> str:
    """Whether this field is worth a reader's time, and on what evidence.

    Round 34 of the programme. `/area` opened with "1,435,239 台设备 · 239 个产品码 · 1,069 家公司" - three numbers and no statement of what they
    add up to. The question a reader arrives with is "is this field concentrated, crowded, or empty", and the answer is in the ratios: how many
    devices per company, how much of the field the leader holds, and whether the literature follows the register at all.

    Every clause carries its denominator. The share of the whole register is stated only when `register_devices` is known, because a share
    against an unknown total is a guess wearing a percentage.
    """
    devices = int(summary.get("devices") or 0)
    codes = int(summary.get("codes") or 0)
    firms = int(summary.get("companies") or 0)
    if not devices or not firms:
        return ""

    per_firm = devices / firms
    parts = [f'这个领域有 <b>{devices:,} 台</b>设备、<b>{codes:,} 个产品码</b>，分散在 <b>{firms:,} 家</b>公司名下'
             f'——平均一家 <b>{per_firm:,.0f} 台</b>']

    ranked = [item for item in companies if isinstance(item, Mapping)]
    top = max(ranked, key=lambda item: int(item.get("devices") or 0), default=None) if ranked else None
    if top:
        top_devices = int(top.get("devices") or 0)
        if top_devices:
            share = 100.0 * top_devices / devices
            name = str(top.get("company_name") or "")[:30]
            parts.append(f'最大的一家 {esc(name)} 占 <b>{share:.1f}%</b>')
            if share >= 25:
                parts.append('集中度高：这一行的领头者决定了这个领域长什么样')
            elif share <= 5:
                parts.append('集中度低：没有谁一家说了算，读者得逐家看')

    # `field_rank` is a mapping (the field's rank among all fields, from the trend table), not a scalar - my first version tested it with
    # isinstance(int) and silently dropped the clause. The literature share is deliberately **not** in this sentence: it is one global number
    # (44% of the indexed corpus is filed under a field at all), identical on every area page, and the topics block below already states it.
    rank_block = data.get("field_rank") or {}
    rank_value = rank_block.get("rank") if isinstance(rank_block, Mapping) else None
    of_total = rank_block.get("of") if isinstance(rank_block, Mapping) else None
    try:
        rank_number = int(rank_value) if rank_value is not None else 0
    except (TypeError, ValueError):
        rank_number = 0
    if rank_number > 0:
        # "全部 9 个领域" would contradict the site's own "21 个技术领域" - the trend table covers only the fields it has monthly history for.
        # Stating the denominator as what it is (the ranked set, not the register) keeps the two sentences from disagreeing.
        parts.append(f'按设备数在<b>有趋势数据的 {int(of_total) if of_total else "?"} 个</b>领域里排第 <b>{rank_number}</b>'
                     f'（全库共 21 个技术领域，其余没有月度趋势，不参与排名）')

    parts.append('设备数按注册条目计，一台设备带多个产品码会在各领域分别计入；'
                 '在这里设备多说明<b>铺得广</b>，不说明<b>技术领先</b>')
    return '<div class="verdict"><p>' + "；".join(parts) + "。</p></div>"


def _compare_verdict(items: Sequence[Mapping[str, Any]], metrics: Sequence[tuple[str, str]]) -> str:
    """Who leads on what, and what leading does not mean.

    Round 33 of the programme. `/compare` put two to four columns side by side and left the reader to add them up. The join is the answer the page
    exists to give - and the caveat has to travel with it, because "more devices" and "deeper product line" are different things that this table
    can easily make look like one.

    Zero is not a loss here: a column with no patents because the company is outside the patent file is a gap, not a nil, so a metric where both
    sides are zero is skipped rather than scored.
    """
    rows = [item for item in items if isinstance(item, Mapping) and item.get("found")]
    if len(rows) < 2:
        return ""
    # Round 332. **A column that counts a group and a column that counts one legal entity are not two numbers
    # of the same kind.** Measured on the deployed service 2026-12-05: `/compare?q=Medtronic,Abbott` printed
    # 「美敦力（14 个法人）98,258 对 ABBOTT 14（7018.4 倍）」 and scored it as a win - the 7,018 was the ratio
    # between a whole group and a single row of the register, not between two comparable things.
    #
    # Refusing to rank is the honest outcome, and it is a refusal with a reason rather than an empty section: the
    # table below still prints both columns so a reader can see what each one counted.
    levels = {str(item.get("level") or "") for item in rows}
    if len(levels) > 1:
        named = "、".join(
            f"<b>{esc(str(item.get('company_name') or item.get('query') or '?')[:28])}</b>"
            for item in rows if str(item.get("level") or "") != "group")
        grouped = "、".join(
            f"<b>{esc(str(item.get('company_name') or '?')[:28])}</b>"
            for item in rows if str(item.get("level") or "") == "group")
        group_queries = [str(item.get("query") or "") for item in rows
                         if str(item.get("level") or "") == "group" and item.get("query")]
        tail = ('要同口径对比，请两边都用集团名'
                + (f'（{"、".join(group_queries)}）' if group_queries else '')
                + '，或两边都用你在／公司页看到的同一个法人。</p>')
        return (f'<p class="lede">这一屏<b>不评胜负</b>：{grouped} 是<b>整个集团</b>（它名下所有法人的合计），'
                f'{named} 只是<b>注册表里的一行</b>。'
                '两者的倍数差是口径差，不是规模差——把集团和单个法人并排比较，得到的任何比值都没有意义。'
                + tail)
    scored: list[tuple[str, str, list[int]]] = []
    for label, key in metrics:
        values = [int(item.get(key) or 0) for item in rows]
        if sum(values) <= 0:
            continue
        scored.append((label, key, values))
    if not scored:
        return ""

    wins = [0] * len(rows)
    ties = 0
    for _label, _key, values in scored:
        best = max(values)
        leaders = [index for index, value in enumerate(values) if value == best and best > 0]
        if len(leaders) > 1:
            # A metric two companies share is not a win for either. Counting it for both made the sentence say "6 and 1" across 6 metrics,
            # which a reader would notice before I did.
            ties += 1
            continue
        for index in leaders:
            wins[index] += 1

    names = [str(item.get("company_name") or item.get("query") or "?")[:28] for item in rows]
    order = sorted(range(len(rows)), key=lambda index: -wins[index])
    top, second = order[0], order[1]
    parts = [f"在这 <b>{len(scored)} 个指标</b>上，<b>{esc(names[top])}</b> 领先 "
             f"<b>{wins[top]} 项</b>，{esc(names[second])} 领先 <b>{wins[second]} 项</b>"]

    # The most lopsided metric, stated as a ratio rather than as "bigger".
    def ratio(index: int, values: Sequence[int]) -> float:
        other = max((value for position, value in enumerate(values) if position != index), default=0)
        return values[index] / other if other else float(values[index] > 0)

    lopsided = max(scored, key=lambda item: max(ratio(index, item[2]) for index in range(len(rows))))
    values = lopsided[2]
    lead = max(range(len(values)), key=lambda index: values[index])
    tail = min(range(len(values)), key=lambda index: values[index])
    # Computed through `voice.ratio`, the same function a generated sentence would face, so
    # the figure in "81.1 倍" is one the record can account for rather than one this line typed.
    if values[tail]:
        parts.append(f'差距最大的是<b>{esc(lopsided[0])}</b>：{esc(names[lead])} '
                     f'<b>{values[lead]:,}</b> 对 {values[tail]:,}（{voice_ratio(values[lead], values[tail], places=1)} 倍）')

    if ties:
        parts.append(f"另有 <b>{ties} 项</b>两边相同")
    parts.append('这不等于「谁更强」：注册设备多是<b>铺货广</b>，批文多才是<b>产品线深</b>，'
                 '失效记录多可能是卖得多、也可能是质量差——这一屏只负责把数字并排放好')
    return '<div class="verdict"><p>' + "；".join(parts) + "。</p></div>"


def _trials_verdict(total: int, active: int, studies: int, sponsors: int,
                    span: tuple[Any, Any], searched: int) -> str:
    """One sentence about what this lane can and cannot answer.

    Round 32 of the programme: `/trials` was one of the eight pages still opening with a heading and a table. The number that decides whether a
    reader trusts the list is not "how many rows" but **how the table was filled** - 30 company names were searched, so a company nobody searched
    for is absent, and absence here means "we did not look". That sentence has to come before the table, with both numbers.
    """
    if not total or not studies:
        return ""
    first, last = (str(span[0] or "")[:4], str(span[1] or "")[:4]) if span else ("", "")
    period = f"{first}–{last}" if first and last and first != last else (first or last or "")
    parts = [f"试验表 <b>{total:,} 行</b>、<b>{studies:,} 个不同试验号</b>"
             f"（一行是「一次检索命中」，同一试验被多次搜到会占多行，所以行数不是试验数）"]
    if active:
        parts.append(f"其中 <b>{active:,} 条</b>正在招募或进行中")
    if sponsors:
        parts.append(f"涉及 <b>{sponsors:,} 家</b>申办方")
    if period:
        parts.append(f"开始日期落在 {period}")
    sentence = "；".join(parts) + "。"
    # The page already explains how the table was filled (「覆盖口径」 below). The verdict's job is the conclusion that follows from the
    # numbers, not a second copy of the caveat: 「有」is provable here, 「没有」is not.
    sentence += ("所以这条线能证明「有」——某家公司在做什么试验；不能证明「没有」——"
                 "没被检索过的公司不会出现在这里。")
    return f'<div class="verdict"><p>{sentence}</p></div>'


def _areas_verdict(items: Sequence[Mapping[str, Any]], literature: Mapping[str, Any], order: str) -> str:
    """One sentence about the whole market split, before the tabs and tables.

    Round 8 of the programme, backlog P1-2. `/areas` opened with a caption (「全库 21 个技术领域里，各自有多少设备、多少家公司」) and then the
    tables - no statement of what the split actually looks like. A reader deciding where to look needs three things at once: how many fields the
    register uses, how lopsided they are, and how much of the field list has any literature at all.

    Every clause carries its denominator, and the caveat that a device with several product codes is counted under each is stated rather than
    implied - it is the reason these numbers do not sum to 5,258,159.
    """
    rows = [item for item in items if isinstance(item, Mapping)]
    if not rows:
        return ""
    fields = len(rows)
    total_devices = sum(int(item.get("devices") or 0) for item in rows)
    if not total_devices:
        return ""

    top = max(rows, key=lambda item: int(item.get("devices") or 0))
    top_name = str(top.get("specialty") or top.get("name") or "")
    top_devices = int(top.get("devices") or 0)
    # Computed through `voice.share` rather than by hand: 27.1 is in no row, it is
    # 1,435,239 / 5,286,601, and the function that produces it is the one a generated
    # sentence would face.
    share = voice_share(top_devices, total_devices) or 0.0

    parts = [f'注册表把器械分成 <b>{fields} 个技术领域</b>，合计 <b>{n(total_devices)} 条</b>注册（同一台设备带多个产品码时在各自领域里都计一次，'
             '所以这不等于器械总数）']
    parts.append(f'；最大的是 <b>{_area_name_html(top_name)}</b>，{n(top_devices)} 条，占 <b>{share:.1f}%</b>')

    # How much of the field list has literature at all - the question the paper column cannot answer on its own.
    have_papers = [item for item in rows
                   if int((literature.get(str(item.get("specialty") or "")) or {}).get("papers") or 0) > 0]
    if literature:
        parts.append(f'；{len(have_papers)} / {fields} 个领域已经抓到论文，'
                     f'其余 {fields - len(have_papers)} 个是空的（那说明还没抓，不是没有研究）')

    if order != "devices":
        parts.append('；下面按你选的列排序，句子里的排名仍按注册设备数说')
    return '<p class="verdict">' + "".join(parts) + '。</p>'


def areas_page(*, data: Mapping[str, Any]) -> str:
    """Every medical specialty in the register: how big, and who is crowded into it.

    This is the whole-market view the company pages could not give. It answers a different question
    from the technology map and from a company dossier: not what one company registered, but how the
    register splits across device categories, and which manufacturers dominate each.
    """
    items = data.get("items") or []
    trends = data.get("trends") or {}
    rising_terms = data.get("rising_terms") or {}
    if not items:
        return layout(
            title="技术领域 · MedRadar",
            body=('<h1>技术领域分布</h1>'
                  + gap_note(data.get("gap") or "specialty_stats_absent")),
            active="areas")

    largest = max((int(item.get("devices") or 0) for item in items), default=0) or 1
    literature = data.get("literature") or {}
    literature_gap = str(data.get("literature_error") or "")

    def _paper_count(specialty: str) -> int:
        # The linked total, not the last run's yield: a re-run that finds everything cached reports
        # stored 0 and used to make a well-covered field look empty.
        entry = literature.get(specialty) or {}
        return int(entry.get("papers") or entry.get("stored") or 0)

    recency = data.get("recency") or {}

    def _recency_pct(specialty: str) -> int:
        return int((recency.get(specialty) or {}).get("pct") or 0)

    order = str(data.get("sort") or "devices")
    items = order_area_items(items, order, trends=trends, recency=recency, literature=literature)

    tabs = "".join(
        f'<a class="tab{" on" if key == order else ""}" href="/areas?sort={key}">{esc(label)}</a>'
        for key, label in (("devices", "按设备数"), ("companies", "按公司数"),
                           ("papers", "按已抓论文"), ("recent", "按近 90 天占比"),
                           ("trend", "按上升幅度"), ("pending", "按未抓取优先")))
    literature_note = (f'<div class="gap"><b>「已抓论文」这一列读不出来。</b>'
                       f'论文与领域的关联表当前读不出来（{esc(literature_gap[:70])}），'
                       '所以这一列是 0——不是这些领域没有论文。</div>') if literature_gap else ""
    order_note = {
        "devices": "按注册设备数排序：市场铺得最广的领域在前。",
        "companies": "按公司数排序：挤进来的厂商最多的领域在前。",
        "papers": "按已归档论文数排序：文献线目前投得最多的领域在前。",
        "recent": ("按「近 90 天发表占比」排序：每个领域我们只保留最新的 120 篇，"
                   "占比高说明这个领域近期产出密集到把这个名额填满。"),
        "trend": ("按「上升最快的词」的涨幅排序。只排近 90 天样本达到 "
                  f"{TREND_SMALL_WINDOW} 篇的领域——样本更小的领域涨幅容易被个别论文拉高，"
                  "排在最后而不是参与排序。涨幅大不等于重要，它是词频变化。"),
        "pending": "还没被文献线抓到过的领域排在最前，再按设备数——这是待办队列，不是阅读顺序。",
    }.get(order, "")

    rising_block = _rising_terms_block(trends, trends_gap="", rising=rising_terms)

    def _recent_cell(specialty: str) -> str:
        entry = recency.get(specialty) or {}
        if not entry:
            return '<span class="muted">—</span>'
        pct = int(entry.get("pct") or 0)
        return (f'{pct}%<span class="muted small"> {int(entry.get("recent") or 0)}/'
                f'{int(entry.get("held") or 0)}</span>')

    def _trend_cell(specialty: str) -> str:
        """The top rising term, from the table the night built - and the date it was built.

        Not computed here: twenty fields cost 0.84 s warm, and this page answers in 0.67 s. A field with no
        rising term says so, rather than showing an empty cell that reads like a missing value.
        """
        entry = trends.get(specialty) or {}
        term = str(entry.get("term") or "")
        if not term:
            return '<span class="muted small">无</span>' if entry else '<span class="muted">—</span>'
        total = int(entry.get("recent_total") or 0)
        share = (f' {int(entry.get("recent") or 0)}/{total} 篇' if total
                 else f' {int(entry.get("recent") or 0)} 篇')
        return (f'<a href="/area?name={esc(specialty)}">{esc(term)}</a>'
                f'<span class="muted small">{share} · {int(entry.get("lift") or 0)}×</span>')

    def lit_cell(specialty: str) -> str:
        """What the literature lane has done for this field - and nothing it has not.

        A field that has never been crawled and a field whose query found nothing are different
        states; printing a dash for both would make the second look like an absence of research.
        """
        entry = literature.get(specialty)
        if not entry and specialty == "Unknown":
            # FDA's own catch-all: 420 product codes the classification table files under no specialty.
            # It has no query because there is nothing to query - saying "未纳入轮转" would imply a
            # backlog that does not exist.
            return '<span class="muted small">FDA 未分类，不做文献轮转</span>'
        if not entry:
            # Not the same as "no research exists": the first papers were fetched for weeks by one
            # fixed query that was not recorded per field, so a well-covered field can legitimately be
            # absent from the rotation table. "未抓取" would understate orthopaedics.
            return '<span class="muted small">未纳入轮转</span>'
        stored = int(entry.get("papers") or entry.get("stored") or 0)
        matched = int(entry.get("matched") or 0)
        gap = max(0, matched - stored)
        if stored:
            extra = f'（查询命中 {n(matched)}，其中 {n(gap)} 篇没有全文）' if gap else ''
            return (f'<span class="num">{n(stored)}</span>'
                    f'<span class="muted small"> 篇已归档{extra}</span>')
        return (f'<span class="muted small">候选 {n(entry.get("candidates") or 0)}，'
                f'其中 {n(entry.get("skipped") or 0)} 篇已缓存</span>')

    rows = []
    for item in items:
        leaders = item.get("top_companies") or []
        share = int(round(100.0 * int(item.get("devices") or 0) / largest))
        company_list = "；".join(
            f'<a href="/company?q={esc(quote(str(lead.get("company") or "")))}">'
            f'{esc(str(lead.get("company") or ""))[:34]}</a>'
            f'<span class="muted small"> {n(lead.get("devices"))}</span>'
            for lead in leaders[:4])
        rows.append(
            f'<tr><td>{_area_name_html(item.get("specialty"))}</td>'
            f'<td class="num">{n(item.get("codes"))}</td>'
            f'<td class="num">{n(item.get("devices"))}</td>'
            f'<td class="num">{n(item.get("companies"))}</td>'
            f'<td>{company_list or EMPTY_DASH}</td>'
            f'<td>{lit_cell(str(item.get("specialty")))}</td>'
            f'<td class="num">{_recent_cell(str(item.get("specialty")))}</td>'
            f'<td>{_trend_cell(str(item.get("specialty")))}</td>'
            f'<td><span class="bar" style="width:{share}%"></span></td></tr>')
    body = f"""
<h1>技术领域分布</h1>
<p class="lede">按 FDA 产品码分类，全库 {n(len(items))} 个技术领域里，各自有多少设备、多少家公司，
以及设备数最多的那几家。点公司名直接进档案。</p>
{_areas_verdict(items, literature, order)}
<p class="small">{tabs}</p>
<p class="muted small">{esc(order_note)}</p>
{rising_block}
<p class="small muted">导出：<a href="/download?kind=areas&format=md">Markdown</a>
 · <a href="/download?kind=areas&format=csv">CSV</a>
 · <a href="/download?kind=areas&format=json">JSON</a></p>
<div class="gap"><b>这张表说明什么：</b>它数的是<b>注册了什么</b>——产品码来自厂商登记，
不是论文、不是专利。一家公司在某领域设备多，说明它在那里铺得广，不说明它技术领先。
「设备数」按注册条目计，同一台设备有多个产品码时会分别计入各领域，所以各行相加会大于总设备数。</div>
{literature_note}
<div class="card"><table>
<thead><tr><th>技术领域</th><th>产品码</th><th>设备数</th><th>公司数</th><th>设备最多的公司</th>
<th>文献抓取</th><th>近 90 天占比</th><th>上升最快的词</th><th>规模</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="small muted">数据更新于 {esc(str(data.get("updated_at") or "未知")[:16])}{_stale_mark(data.get("updated_at"))}，
由夜间任务重算（全库聚合约 29 秒，不实时计算）。
「上升最快的词」也由同一趟夜间任务算（二十个领域约 3.3 秒），算于 {esc(_trend_stamp(trends, data.get("trend_status")))}；
词频不是技术判断，点进领域看两栏明细。</p>
"""
    # Round 89: 「›」 appeared 0 times on /areas - the page most of the home hero traffic lands on had no trail back.
    return layout(title="技术领域分布 · MedRadar",
                  body=_crumbs([("首页", "/"), ("技术领域", "")]) + body, active="areas")


def _recent_publications_block(payload: Mapping[str, Any]) -> str:
    """What came out in the last fortnight, per field.

    The change table below answers "what did our sources do"; a reader opens this page to ask "what is new".
    Both belong here, and the numbers say which is which: papers we hold, grouped by the query that fetched
    them, with the window printed.
    """
    fields = payload.get("fields") or []
    total = int(payload.get("total") or 0)
    days = int(payload.get("days") or 14)
    until = str(payload.get("until") or "")
    if payload.get("error"):
        # "No papers in the window" and "the field table cannot be read" are different sentences, and the first
        # one is false when the second is true.
        return ('<h2>近两周发表</h2>'
                '<div class="gap"><b>这段时间的论文列表暂时读不出来。</b>'
                '论文与领域的关联表按页面的列读不出来（通常是表结构变了），'
                f'所以这里没有内容——不是这段时间没有发表。原因：{esc(str(payload.get("error"))[:80])}</div>')
    if not total:
        return ('<h2>近两周发表</h2><p class="muted small">这段时间我们抓到的论文里，'
                '按发表日期没有一篇落在最近两周。语料还在补，这不代表这两个月没有研究。</p>')
    cards = []
    for item in fields:
        lines = "".join(
            f'<li><a href="/paper?id={esc(paper_id)}">{esc(title[:96])}</a>'
            f'<span class="muted small"> {esc(published)}</span></li>'
            for paper_id, title, published in (item.get("papers") or []))
        cards.append(
            f'<div class="card"><h4><a href="/area?name={esc(item.get("specialty"))}">'
            f'{_area_name_html(item.get("specialty"))}</a>'
            f'<span class="muted small"> {n(item.get("count"))} 篇</span></h4>'
            f'<ul class="small">{lines}</ul></div>')
    return (f'<h2>近 {days} 天发表</h2>'
            f'<p class="muted small">截至 {esc(until)}，我们抓到的论文里有 {n(total)} 篇的发表日期落在过去 '
            f'{days} 天，按领域分组，每个领域列最新的几篇。'
            '<b>这是我们抓到的，不是该领域全部发表</b>——没被任何一个领域查询命中的论文不会出现在这里；'
            '未来日期的记录已排除（期刊会预填下期）。'
            '<br>导出：'
            '<a href="/download?kind=recent&format=md">Markdown</a> · '
            '<a href="/download?kind=recent&format=csv">CSV</a> · '
            '<a href="/download?kind=recent&format=json">JSON</a></p>'
            f'<div class="cards">{"" .join(cards)}</div>')


def _trend_stamp(trends: Mapping[str, Mapping[str, Any]],
                 status: Mapping[str, Any] | None = None) -> str:
    """When the materialised trend table was built; blank when it never has been."""
    stamps = sorted({str(row.get("computed_at") or "") for row in trends.values()} - {""})
    if stamps:
        return stamps[-1]
    info = dict(status or {})
    if info.get("present") and not info.get("readable"):
        # Exists, unreadable: the nightly tooling and the page disagree about the schema.
        return f'读不出来（{str(info.get("error") or "结构不匹配")[:60]}）'
    return "从未算过"


def _emerging_block(emerging: Mapping[str, Any], rank: Mapping[str, Any] | None = None,
                    rank_gap: str = "") -> str:
    """What this field's newest papers say more than its older ones did.

    A word frequency with two windows, not a model and not a judgement: the numbers are the share of recent
    papers using a term against the share of the year before. Three limits are printed with the block,
    because each one changes what a reader should conclude.
    """
    terms = emerging.get("terms") or []
    recent = int(emerging.get("recent") or 0)
    baseline = int(emerging.get("baseline") or 0)
    if not terms or not recent or not baseline:
        # No baseline means nothing to compare against; the page says that above, in the topics note.
        return ""
    def _row(item: Mapping[str, Any], label: str) -> str:
        return (f'<tr><td>{esc(str(item["term"]))}</td>'
                f'<td class="num">{label}</td>'
                f'<td class="num">{n(item["recent"])}/{n(recent)}</td>'
                f'<td class="num">{n(item["baseline"])}/{n(baseline)}</td>'
                f'<td class="num">{esc(str(item["lift"]))}×</td></tr>')

    rising = terms
    fresh = emerging.get("new") or []
    rows = "".join(_row(item, "已存在") for item in rising)
    fresh_rows = "".join(_row(item, "新出现") for item in fresh)
    fresh_block = ""
    if fresh_rows:
        fresh_block = (
            '<h3>近 90 天新出现的说法</h3>'
            '<p class="muted small">这些词在之前一年里一次都没出现在本领域的论文中。'
            '<b>可能是新方向，也可能只是一个仪器品牌或作者名</b>——所以按出现的篇数排，'
            f'并且要求至少出现在 {max(3, int(0.08 * recent))} 篇里。要判断它是不是真方向，'
            '点开几篇原文看比看这个列表可靠。</p>'
            '<div class="card"><table><thead><tr><th>说法</th><th>类型</th><th>近 90 天</th>'
            f'<th>之前一年</th><th>涨幅</th></tr></thead><tbody>{fresh_rows}</tbody></table></div>')
    until = str(emerging.get("until") or "")
    anchor = f'（截至 {esc(until)}）' if until else ""
    # Where this field sits among the fields that qualify. A single page cannot show a ranking, and "is this a
    # lot?" is the question a number like 14x provokes.
    rank_note = ""
    info = dict(rank or {})
    if info.get("rank"):
        rank_note = (f'<p class="muted small">在全部 {n(info.get("of"))} 个够格领域里，'
                     f'这个领域的上升幅度排<b>第 {n(info.get("rank"))}</b>'
                     f'（<a href="/areas?sort=trend">看排序</a>）。</p>')
    elif rank_gap:
        rank_note = (f'<p class="muted small">这个领域的上升幅度排名读不出来（{esc(str(rank_gap)[:60])}）'
                     '——不是它没有资格参与排名。</p>')
    elif info.get("recent_total"):
        rank_note = (f'<p class="muted small">这个领域近 90 天只有 {n(info.get("recent_total"))} 篇，'
                     f'少于参与排序所需的 {n(info.get("min_total"))} 篇，所以不参与排名——'
                     '样本太小时倍数容易被个别论文拉高。</p>')
    return (f'<h2>近 {n(emerging.get("recent_days") or 90)} 天相对上升的说法</h2>'
            f'<p class="muted small">拿本领域近 {n(emerging.get("recent_days") or 90)} 天{anchor}的 '
            f'{n(recent)} 篇，对比之前一年的 {n(baseline)} 篇：算每个词在两边各占多少篇，再看占比涨了多少倍。'
            + (f'<b>样本偏小：近 90 天只有 {n(recent)} 篇，倍数容易被个别论文拉高，请结合右边绝对篇数看。</b>'
               if recent < _TREND_MIN_PAPERS else '')
            + '<b>这是词频，不是我们的技术判断</b>；涨的原因是这几篇新论文用了它，'
            '而且只统计我们抓到的这批（不是该领域全部论文）。'
            '倍数很大通常意味着这个词以前几乎没出现，未必意味着方向重要——看右边两列的绝对篇数再判断。</p>'
            + rank_note
            + '<div class="card"><table><thead><tr><th>说法</th><th>类型</th><th>近 90 天</th>'
            f'<th>之前一年</th><th>涨幅</th></tr></thead><tbody>{rows}</tbody></table></div>'
            + fresh_block)


def area_page(*, specialty: str, summary: Mapping[str, Any] | None,
              companies: Sequence[Mapping[str, Any]],
              data: Mapping[str, Any] | None = None) -> str:
    """One specialty: its leaders, what its literature talks about, and a way to compare them.

    The link from /areas used to lead nowhere; the chain is 领域 -> 公司 -> 对比, and this is the
    middle. The checkboxes submit several `q` values to /compare, which joins them, so the comparison
    page is reachable without typing a comma-separated URL.

    The literature block answers the question this product exists for - what is being researched in
    this field now - and is careful about what it claims: term frequency in the papers this field's own
    query fetched, with structural words removed, not a judgement about technology direction.
    """
    data = data or {}
    if summary is None:
        # A table that exists and cannot be read is not "this is not an FDA name". Audit 14 broke a store by
        # renaming one column: /area?name=Dental answered "技术领域用的是 FDA 的英文分类名" about a name that
        # is exactly an FDA name.
        if str(data.get("lookup_gap") or "") == "specialty_stats_unreadable":
            return layout(
                title="技术领域 · MedRadar",
                body=(_crumbs([("首页", "/"), ("技术领域", "/areas"), (specialty, "")])
                  + f'<h1>{esc(specialty)}</h1>'
                      + gap_note("specialty_stats_unreadable")
                      + '<p class="small muted"><a href="/areas">← 全部技术领域</a> · '
                        '<a href="/sources">物化表状态</a></p>'),
                active="areas")
        # The field exists under its English name. Saying only "统计表缺失" would report our vocabulary
        # as missing data - the same mistake as answering 美敦力 with "不在注册表里".
        from .aliases import lookup_specialty

        hits = lookup_specialty(specialty)
        if hits:
            links = "、".join(
                f'<a href="/area?name={esc(item["specialty"])}">{esc(item["specialty"])}</a>'
                for item in hits[:3])
            hint = (f'<div class="gap"><b>技术领域用的是 FDA 的英文分类名。</b>'
                    f'「{esc(hits[0]["chinese"])}」在库里叫 {links}'
                    f'<span class="muted small">（中文名对照只是方便输入，不是库里的字段）</span></div>')
        else:
            hint = ('<div class="gap"><b>技术领域用的是 FDA 的英文分类名。</b>'
                    '可以用 Orthopedic、Dental、Cardiovascular 这样的英文名，'
                    '或从 <a href="/areas">技术领域总表</a> 里点进去。</div>')
        return layout(
            title=f"{specialty} · MedRadar",
            body=(_crumbs([("首页", "/"), ("技术领域", "/areas"), (specialty, "")])
                  + f'<h1>{esc(specialty)}</h1>' + hint
                  + '<p class="small muted"><a href="/areas">← 全部技术领域</a></p>'),
            active="areas")

    kept = len(companies)
    total = int(summary.get("companies") or 0)
    rows = "".join(
        f'<tr><td class="num">{n(item.get("rank"))}</td>'
        f'<td><label><input type="checkbox" name="q" value="{esc(item.get("company_name"))}"> '
        f'<a href="/company?q={esc(quote(item.get("company_name")))}">'
        f'{esc(item.get("company_name"))}</a></label></td>'
        f'<td class="num">{n(item.get("devices"))}</td></tr>'
        for item in companies)
    table = (f'<form method="get" action="/compare">'
             f'<div class="card"><table><thead><tr><th>#</th><th>公司（勾选后一起对比）</th>'
             f'<th>该领域设备数</th></tr></thead><tbody>{rows}</tbody></table>'
             f'<p><button type="submit">对比勾选的公司（最多 4 家）</button></p></div></form>'
             if rows else gap_note("no_company_in_this_specialty"))
    # A list of fifty is a sample of the field, and saying which sample matters.
    coverage = (f'<p class="small muted">下面是该领域设备数最多的 {n(kept)} 家'
                f'（全领域共 {n(total)} 家）。没上榜不等于规模为零，只表示排在这 {n(kept)} 家之后。'
                f'</p>' if kept < total else
                f'<p class="small muted">该领域全部 {n(total)} 家公司都在下面。</p>')
    # What the field's own papers talk about. Restricted to the papers this field's query brought in,
    # so the answer is about the field rather than about the corpus as a whole.
    resolved_from = str(data.get("resolved_from") or "")
    # Never swap a field silently: say which name was used for the lookup.
    resolved_note = (f'<p class="small muted">「{esc(resolved_from)}」按英文分类名 '
                     f'「{esc(specialty)}」查询。</p>' if resolved_from else "")
    topics = data.get("field_topics") or []
    field_papers = data.get("field_papers") or []
    if topics:
        # "in 42 of 120 papers" is checkable; a hit count is not, because it depends on how often a paper
        # repeats a word. The hits stay in the tooltip for anyone who wants them.
        # How much of the corpus the field pages speak for. Audit 09 asked for this: 120 papers is a
        # sample of the field's literature, and 43% of the corpus is split into fields at all.
        coverage = data.get("literature_coverage") or {}
        coverage_note = ""
        if coverage.get("indexed") and coverage.get("field_linked"):
            share = int(round(100.0 * int(coverage["field_linked"]) / int(coverage["indexed"])))
            coverage_note = (f'全部 {n(coverage["indexed"])} 篇已索引论文里，'
                             f'{n(coverage["field_linked"])} 篇（{share}%）被分进了某个领域；'
                             '其余没有命中任何领域的查询，所以领域页说的是它自己那批，不是全库。')
        chips = "".join(
            f'<span class="chip" title="{n(item.get("count"))} 次命中">{esc(str(item["term"]))}'
            f'<span class="muted small"> {n(item.get("papers"))}/{n(item.get("held"))} 篇</span></span>'
            for item in topics)
        topics_block = (
            '<h2>这个领域的文献在谈什么</h2>'
            f'<p class="muted small">从本领域查询抓进来的 {n(len(field_papers))} 篇全文中统计词频。'
            '这是「论文里出现的词」，不是我们的技术判断。两条过滤：结构性虚词按词表去掉，'
            '同时在 10 个以上领域都出现的词也去掉——到处都有的词说明不了这个领域。'
            f'数字是「出现在这 {n(len(field_papers))} 篇里的多少篇」，不是出现次数。{coverage_note}</p>'
            f'<div class="chips">{chips}</div>')
        topics_block += _emerging_block(data.get("field_emerging") or {},
                                        data.get("field_rank") or {},
                                        str(data.get("field_rank_gap") or ""))
    else:
        topics_block = ('<h2>这个领域的文献在谈什么</h2>'
                        + gap_note("no_papers_for_this_specialty"))
    # Outside the literature branch: the codes are the register's structure, not a property of the papers.
    topics_block += _field_codes_block(data.get("field_codes") or {}, str(specialty or ""),
                                       data.get("field_failures") or {},
                                       str(data.get("codes_order") or "devices"),
                                       str(data.get("leader_gap") or ""))
    # What goes wrong in this field, from MAUDE. Counts of reports, not rates: MAUDE is voluntary, so a
    # popular code has more reports partly because it has more devices in use and more reporters.
    shape = data.get("field_failures") or {}
    if int(shape.get("total") or 0):
        events = shape.get("by_event") or {}
        order = [("Malfunction", "故障"), ("Injury", "伤害"), ("Death", "死亡")]
        event_bits = " · ".join(
            f'{label} {n(int(events.get(key) or 0))}' for key, label in order if events.get(key))
        other = int(shape.get("total") or 0) - sum(
            int(events.get(key) or 0) for key, _ in order)
        if other > 0:
            event_bits += f' · 其他/未标注 {n(other)}'
        rows = "".join(
            f'<tr><td>{esc(item["code"])}'
            f'<span class="muted small"> {esc(str((shape.get("names") or {}).get(item["code"]) or "")[:52])}</span>'
            f'</td><td class="num">{n(item["reports"])}</td></tr>'
            for item in (shape.get("by_code") or []))
        failures_block = (
            '<h2>这个领域报过哪些失效</h2>'
            f'<p class="muted small">按 FDA MAUDE 报告统计：本领域 {n(shape.get("codes"))} 个产品码下'
            f'共 {n(shape.get("total"))} 条报告 —— {event_bits}。'
            '<b>这是报告数，不是故障率</b>：MAUDE 靠自愿上报，产品用得越多、上报的人越多，'
            '数字就越大；不能用来比较两个产品谁更安全。</p>'
            f'<div class="card"><table><thead><tr><th>产品码</th><th>报告数</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
        # When those reports arrived, and why the shape is ours rather than the field's. Measured on
        # Dental: 2015-2026, with 5,457 of 12,428 in 2026 because the sweep walks the newest files;
        # DZE's 1,653 are all 2026. Printed as numbers with that sentence, not as bars, because a bar
        # chart of a crawl window reads as a safety trend.
        years = shape.get("by_year") or {}
        if years:
            keys = sorted(years)
            total_year = sum(years.values()) or 1
            # Round 692. **Same `max()` as `export.py`, a second copy of it, and this round found it by asking
            # 「那一句在页面上还有一份吗」.**
            #
            # Two years can tie for the most reports; `max()` names one, and 「其中 X 年占 N%」 then reads as a
            # fact about a single year. Round 691 fixed the exported Markdown because an export has no list to
            # re-sort — but the page needs the same fix even though it prints 「最近几年：…」 right beside it,
            # because a reader who scans one clause should not have to reconstruct it from the other.
            _top_count = max(int(v or 0) for v in years.values())
            _leaders = sorted(str(k) for k, v in years.items() if int(v or 0) == _top_count)
            share = 100.0 * _top_count / total_year
            listed = " · ".join(f"{k} {n(years[k])}" for k in keys[-6:])
            _which = ("、".join(_leaders) + " 年并列，各占"
                      if len(_leaders) > 1 else _leaders[0] + " 年占")
            failures_block += (
                f'<p class="muted small">报告日期 {esc(keys[0])}–{esc(keys[-1])}，'
                f'最近几年：{listed}。'
                f'其中 {esc(_which)} {share:.0f}%——'
                '<b>因为我们的失效索引扫的是最近的报告文件</b>，所以近年偏多；'
                '这不是该领域变得更危险了。</p>')
    elif shape.get("error"):
        failures_block = (
            '<h2>这个领域报过哪些失效</h2>'
            + gap_note("failure_index_unreadable",
                       extra=f'<br><span class="muted small">{esc(str(shape.get("error"))[:80])}</span>'))
    elif int(shape.get("codes") or 0):
        # Checked and empty: say so, because an absent section reads as "not looked at".
        failures_block = (
            '<h2>这个领域报过哪些失效</h2>'
            f'<p class="muted small">这个领域的 {n(shape.get("codes"))} 个产品码下，'
            '我们扫过的 MAUDE 报告里一条也没有匹配到。这不等于没有上报：'
            '可能是这些码的报告文件还没扫到。</p>')
    else:
        failures_block = ""

    # Monthly shape. The corpus is one crawl, made now, so the series says when our papers were
    # published - not how much the field publishes. The sentence under the bars states that.
    monthly = data.get("field_monthly") or []
    if monthly and sum(int(item.get("n") or 0) for item in monthly):
        peak = max(int(item.get("n") or 0) for item in monthly) or 1
        bars = "".join(
            f'<div class="month"><div class="bar" style="height:{max(2, int(round(60 * int(item.get("n") or 0) / peak)))}px"'
            f' title="{esc(str(item.get("ym")))}：{n(item.get("n"))} 篇"></div>'
            f'<span class="muted small">{esc(str(item.get("ym"))[2:])}</span></div>'
            for item in monthly)
        # The same measure /areas sorts by, stated here so the field page answers "is this field busy"
        # without the reader going back to the list.
        recent_note = ""
        recency = data.get("field_recency") or {}
        if recency:
            recent_note = (f'其中近 90 天发表 {n(int(recency.get("recent") or 0))} 篇'
                           f'（{int(recency.get("pct") or 0)}%）——'
                           '每个领域我们只保留最新的 120 篇，这个比例衡量的是产出密度，不是产量。')
        monthly_block = (
            '<h2>按月分布</h2>'
            f'<p class="muted small">本领域已归档论文按发表日期统计，近 {n(len(monthly))} 个月，'
            f'最高一个月 {n(peak)} 篇。{recent_note}'
            '<b>这反映的是我们这批论文的发表时间</b>，不是该领域的总发表量——'
            '语料是一轮抓取的结果，年份集中在抓取时可见的近几年。</p>'
            f'<div class="months">{bars}</div>')
    else:
        monthly_block = ""

    # What has been published lately among what we hold. Bounded in the sentence itself: this is the
    # newest of the papers this field's lane fetched, not everything published in the field.
    recent = data.get("field_recent") or []
    if recent:
        recent_rows = "".join(
            f'<tr><td class="muted small">{esc(str(item.get("published_at") or ""))}</td>'
            f'<td><a href="/paper?id={esc(str(item.get("paper_id")))}">'
            f'{esc(str(item.get("title") or "")[:110])}</a>'
            f'<div class="muted small">{esc(str(item.get("journal") or ""))[:70]}</div></td></tr>'
            for item in recent)
        recent_block = (
            '<h2>这个领域最近发表的</h2>'
            f'<p class="muted small">本领域已归档论文中发表日期最新的 {n(len(recent))} 篇。'
            '这是"我们手上的这些论文里最新的"，不是"这个领域全部新论文"；'
            '出版日期在未来的期刊预填记录已排除。</p>'
            f'<p class="small muted">导出：'
            f'<a href="/download?kind=papers&format=md&name={esc(specialty)}">Markdown</a>'
            f' · <a href="/download?kind=papers&format=csv&name={esc(specialty)}">CSV</a>'
            f' · <a href="/download?kind=papers&format=json&name={esc(specialty)}">JSON</a>'
            f'<span class="muted"> —— CSV 是纯数据表，上面那句边界说明不在文件里；'
            f'要连说明一起转发，用 Markdown。</span></p>'
            f'<div class="card"><table><thead><tr><th>发表日期</th><th>标题</th></tr></thead>'
            f'<tbody>{recent_rows}</tbody></table></div>')
    else:
        recent_block = ""
    body = f"""
<p class="small muted"><a href="/areas">← 全部技术领域</a></p>
<h1>{esc(specialty)}</h1>
<p class="lede">{n(summary.get("devices"))} 台设备 · {n(summary.get("codes"))} 个产品码 ·
{n(summary.get("companies"))} 家公司</p>
{_area_verdict(specialty, summary, companies, data)}
{resolved_note}
<p class="small muted">导出：
<a href="/download?kind=area&format=md&name={esc(specialty)}">Markdown</a>
 · <a href="/download?kind=area&format=csv&name={esc(specialty)}">CSV</a>
 · <a href="/download?kind=area&format=json&name={esc(specialty)}">JSON</a>
 · 失效表 <a href="/download?kind=area_failures&format=csv&name={esc(specialty)}">CSV</a></p>
<div class="gap"><b>这张表数的是注册，不是技术。</b>设备数按注册条目计，一台设备带多个产品码时
会在各领域分别计入；一家公司在这里设备多，说明它铺得广，不说明它领先。</div>
{topics_block}
{monthly_block}
{_maude_coverage_note(data.get("maude_coverage") or {}) if failures_block else ""}
{failures_block}
{recent_block}
{coverage}
{table}
<p class="small muted">数据更新于 {esc(str(summary.get("updated_at") or "未知")[:16])}。</p>
"""
    # Round 89: the field page a reader reaches from /areas had no trail; it now names its parent list as well as the home page.
    return layout(title=f"{specialty} · MedRadar",
                  body=_crumbs([("首页", "/"), ("技术领域", "/areas"), (specialty, "")]) + body, active="areas")


#: Trailing corporate suffixes people type and registries do not always spell. Normalisation only - ownership is never inferred.
_COMPANY_SUFFIXES = {"plc", "inc", "incorporated", "ltd", "limited", "llc", "gmbh", "ag", "sa", "srl", "co", "corp", "corporation",
                     "company", "nv", "bv", "oy", "ab", "as", "spa", "kg", "pty"}


def _company_base(name: str) -> str:
    """Drop a trailing corporate suffix. 「Medtronic plc」 and 「Stryker Corporation」 are how people write it; registries do not.

    Round 172, second pass: the first version stripped the suffix only for **matching**, then redirected with the raw text, so
    `/company?q=Medtronic plc` rendered an empty page (measured: 415 characters, no device count) - a blank page is worse than the device
    page it replaced. The redirect now carries the same normalised name that matched.
    """
    words = " ".join(str(name).split()).split()
    while len(words) > 1 and words[-1].lower().strip(".,") in _COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


#: Above this many registered companies, a contains-match is not a family, it is a **topic word** - measured 2026-12-02: 「spinal」 13
#: companies (a real family), 「dental」 239, 「surgical」 220, 「medical」 2,235. Routing those to a company page would answer a topic question
#: with one arbitrary company, which is the round-172 defect wearing a different mask.
FAMILY_LIMIT = 25


def _company_shaped(store: Any, name: str) -> str:
    """Is this string a company name a reader would expect a company page for?

    Round 172. Measured on the live site: typing 「Medtronic」 in the one box produced
    `/device?query=Medtronic` → **one arbitrary device** (INFINITY™ Occipitocervical …) reporting 「0 批文 0 规格 0 失效」, while the
    site held 45,433 Medtronic devices, 121 approvals and 53,128 failure records one URL away at `/company?q=Medtronic`. The old rule
    required an **exact** registered name, and no company is registered as the bare word "Medtronic".

    The rule now: the string matches at least two registered companies by name prefix (a family — exactly what the company page is for),
    or it matches one company exactly. A brand like 「Clydesdale」 does not start a company name and still goes to the device search.
    """
    text = " ".join(str(name).split())
    if not text:
        return False
    # 「Medtronic plc」 and 「Stryker Corporation」 are how people write a company; the register never spells it that way. Dropping a trailing
    # corporate suffix is a spelling normalisation, not a guess about ownership.
    base = _company_base(text) or text
    like_base = base.replace("%", r"\%").replace("_", r"\_")
    try:
        exact = store.conn.execute(
            "SELECT 1 FROM udi_company WHERE company_name = ? COLLATE NOCASE LIMIT 1", (base,)).fetchone()
        if exact is not None:
            return "company"
        # Prefix match: two or more registered names sharing the prefix is a family, and a family belongs on the company page - that page
        # already says 「匹配到不止一家法人」 and lists them rather than silently picking one.
        rows = store.conn.execute(
            "SELECT count(*) FROM udi_company WHERE company_name LIKE ? COLLATE NOCASE",
            (like_base + "%",)).fetchone()
        prefix_hits = int(rows[0] or 0) if rows else 0
        if prefix_hits >= 2:
            # The limit applies here too: measured 「medical%」 = 59 registered companies, and answering a word like that with a company page
            # is the same defect as the contains tier. Only the exact tier may bypass the limit.
            return "company" if prefix_hits <= FAMILY_LIMIT else "topic"
        # A distinctive word inside the name: 「ZEISS」 is registered as 「CARL ZEISS MEDITEC, INC.」 and the prefix rule alone sent it to a
        # single device page. Two or more hits keeps this from firing on a one-off substring.
        if len(base) >= 4:
            rows = store.conn.execute(
                "SELECT count(*) FROM udi_company WHERE company_name LIKE ? COLLATE NOCASE",
                ("%" + like_base + "%",)).fetchone()
            hits = int(rows[0] or 0) if rows else 0
            if hits >= 2:
                return "company" if hits <= FAMILY_LIMIT else "topic"
        return ""
    except Exception as error:  # noqa: BLE001 - no table, no match
        quiet.note("_company_shaped@3314", error)
        return ""


def _exact_company(store: Any, name: str) -> bool:
    """Is this string a registered company name exactly? One indexed read, not a name scan.

    `udi_company.company_name` is indexed and the lookup is NOCASE, so a false answer costs a B-tree seek
    rather than the ~1 s scan `_company_data` performs when a company is not in the register.
    """
    try:
        row = store.conn.execute(
            "SELECT 1 FROM udi_company WHERE company_name = ? COLLATE NOCASE LIMIT 1",
            (" ".join(str(name).split()),)).fetchone()
    except Exception as error:  # noqa: BLE001 - no table, no match
        quiet.note("_exact_company@3314", error)
        return False
    return row is not None


#: Comma-separated input breaks every registered name that itself contains a comma. Measured 2026-11-29:
#: /compare?q=AMERICAN BREAST CARE, L.P.,Artelon reported "3 家公司并列" and compared a company the reader never
#: typed (KLS-Martin L.P.), because "L.P." resolved as its own name. These suffixes are re-joined to the fragment
#: before them.
_CORPORATE_SUFFIX = re.compile(
    r"^(l\.?p\.?|llp|ltd\.?|limited|inc\.?|incorporated|llc|l\.l\.c\.?|corp\.?|corporation|co\.?|"
    r"company|gmbh|ag|s\.?a\.?|b\.?v\.?|n\.?v\.?|pty\.?|s\.?p\.?a\.?|k\.?k\.?)$",
    re.IGNORECASE)


def _rejoin_corporate_suffixes(parts: Sequence[str]) -> list[str]:
    """Put "…, L.P." back together, so a name with a comma is one company rather than two.

    A suffix standing on its own is never a company name; it is the tail of the one before it.
    """
    out: list[str] = []
    for part in parts:
        if out and _CORPORATE_SUFFIX.match(part.strip().rstrip(".")):
            out[-1] = f"{out[-1]}, {part}"
        elif out and _CORPORATE_SUFFIX.match(part.strip()):
            out[-1] = f"{out[-1]}, {part}"
        else:
            out.append(part)
    return out


def _compare_names(store: Any, raw: Sequence[str], snapshot: Mapping[str, Any]) -> list[str]:
    """Which companies the URL asked for.

    Repeated `q` values (what /area's checkboxes send) are literal names - splitting them on commas
    broke every company whose registered name contains one, and "GLOBUS MEDICAL, INC." became two
    companies plus a fragment. A single comma string (what a person types) is still split, but only
    after the whole string fails to resolve as one company.
    """
    values = [str(value).strip() for value in raw if str(value).strip()]
    if len(values) == 1 and "," in values[0]:
        whole = values[0]
        # The whole-string test used to be a full `_company_data`, which costs about a second when it misses -
        # and it nearly always misses here, because the string is a list. An exact indexed lookup answers the
        # same question without the scan. Measured 2026-11-28: /compare with five names took 6.57 s, of which
        # one second was this probe and one second was the fifth name that the cap then threw away.
        if _exact_company(store, whole):
            return [whole]
        parts = _rejoin_corporate_suffixes([part.strip() for part in whole.split(",") if part.strip()])
        return list(dict.fromkeys(parts))[:4]
    return list(dict.fromkeys(values))[:4]


def _resolve_compare_names(store: Any, names: Sequence[str],
                           snapshot: Mapping[str, Any]) -> tuple[list[str], dict[str, str]]:
    """Swap Chinese company names for the English name the register holds.

    Measured: /compare?q=美敦力,捷迈 resolved neither, so a reader who typed two company names in
    Chinese got two "not found" columns and no comparison. The mapping is explicit data, and every
    substitution is reported back so the page can say which name it looked up - a silent swap would be
    worse than the failure it fixes.
    """
    from .aliases import lookup

    def exists(name: str) -> bool:
        """Is this a company the register knows? Two columns, not a dossier.

        This used to call _company_data, which builds the whole company view - brands, failures,
        trials, patents, papers, specialties, years. Measured on /compare?q=Bauerfeind,Medline: the
        resolve step called it 3 times and the render called it twice more, so two companies cost five
        dossiers and the cold page took 1.9 s instead of 0.8 s.
        """
        try:
            return store.conn.execute(
                "SELECT 1 FROM udi_company WHERE company_name = ? COLLATE NOCASE"
                " OR company_name LIKE ? LIMIT 1", (name, f"%{name}%")).fetchone() is not None
        except Exception as error:  # noqa: BLE001 - an absent register means "not found", same as before
            quiet.note("exists@3364", error)
            return False

    resolved: list[str] = []
    substitutions: dict[str, str] = {}
    for name in names:
        candidate = name
        if not exists(name):
            for hit in lookup(name):
                target = str(hit["search_as"])
                if exists(target):
                    candidate = target
                    substitutions[name] = target
                    break
        if candidate not in resolved:
            resolved.append(candidate)
    return resolved[:4], substitutions


def radar_page(*, feed: Mapping[str, Any], stats: Mapping[str, Any],
               recent_papers: Mapping[str, Any] | None = None) -> str:
    """A server-rendered front door for the live radar.

    /radar used to be the SPA alone: the server answered with an empty shell, so the page could not
    be linked into a summary, could not be read with JavaScript off, and had nothing to show if the
    bundle failed to load. This is the same data the app fetches, ordered for reading.

    The distinction the feed's own note makes is kept visible in the table: a NEW row from the
    INITIAL_DISCOVERY phase is a historical record that was already public when the source was
    switched on, not a new event. Printing both as "new" is the overstatement this product exists to
    avoid.
    """
    items = feed.get("items") or []
    _feed_note = str(feed.get("note") or "").strip()
    if _feed_note.startswith("读不到雷达台账"):
        # PHASE III round 55: radar_view caught the corrupt-ledger error into feed.note, but this renderer never
        # printed the note — the page showed 「— 观测总数 … 还没有任何变化记录」 for an unreadable ledger. That is a
        # claim about the world built from a failed read. Name the failure and keep the absence distinction.
        _err_html = ('<div class="gap"><b>雷达台账读不出来。</b>'
                     f'{esc(_feed_note)}。这是读取失败，<b>不代表没有变化记录</b>，也不是在产出的源为 0；请稍后重试。</div>')
        return layout(title="实时雷达读不出来 · MedRadar",
                      body=_crumbs([("首页", "/"), ("数据覆盖", "/sources"), ("实时雷达", "")])
                           + '<h1>实时雷达</h1>' + _err_html,
                      active="feed")

    def stamp(value: Any) -> str:
        return str(value or "")[:19].replace("T", " ")

    rows = []
    # 2026-12-14 第 48 轮：/radar 表里 `record_type` 与 `change_state` 一直印裸枚举
    # （regulatory_record / publication / NEW / UPDATED），note 还是一整句英文。
    _CHANGE_STATE_ZH = {"NEW": "新发现", "UPDATED": "有更新",
                        "REMOVED_OR_UNAVAILABLE": "来源下架", "FETCH_FAILED": "抓取失败",
                        "UNCHANGED": "无变化"}
    _RECORD_TYPE_ZH = {"regulatory_record": "监管记录", "publication": "论文", "grant_award": "资助",
                       "patent_grant": "专利", "procurement_award": "采购",
                       "medical_safety_alert": "安全警报", "exchange_announcement": "交易所公告",
                       "press_release": "新闻稿", "media_article": "媒体报道", "device_recall": "召回"}
    for item in items:
        phase = str(item.get("discovery_phase") or "")
        state = str(item.get("change_state") or "")
        state_label = (f"{_CHANGE_STATE_ZH[state]}（{esc(state)}）"
                       if state in _CHANGE_STATE_ZH else esc(state))
        record_type = str(item.get("record_type") or "")
        type_label = (f"{_RECORD_TYPE_ZH[record_type]}（{esc(record_type)}）"
                      if record_type in _RECORD_TYPE_ZH else esc(record_type))
        first_seen = stamp(item.get("first_observed_at"))
        observed = stamp(item.get("observed_at"))
        # INITIAL_DISCOVERY is history, not news. Say so in the row itself.
        if phase == "INITIAL_DISCOVERY":
            when = (f'<span class="muted small">历史记录 · 首次开启时已公开</span><br>'
                    f'<span class="small muted">{esc(observed)}</span>')
        else:
            when = esc(observed)
        title = esc(str(item.get("title") or "")[:120])
        url = str(item.get("url") or "")
        link = (f'<a href="{esc(url)}" rel="noopener noreferrer nofollow">{title}</a>'
                if url.startswith(("http://", "https://")) else title)
        rows.append(
            f'<tr><td class="small">{when}</td>'
            f'<td class="small">{esc(str(item.get("source") or ""))}</td>'
            f'<td class="small">{type_label}</td>'
            f'<td>{link}</td>'
            f'<td class="small">{state_label}</td></tr>')

    body = f"""
<h1>实时雷达</h1>
<p class="lede">各追踪源最近观测到的变化。下面的表由服务端直出，不需要 JavaScript——
没有第二个"交互式视图"：这个站只读，这一页就是全部。</p>
{_radar_verdict(stats, feed, items)}
<div class="grid">
  <div class="stat"><b>{n(stats.get("observations"))}</b><span>观测总数</span></div>
  <div class="stat"><b>{n(stats.get("changes"))}</b><span>变化记录</span></div>
  <div class="stat"><b>{n(stats.get("sources"))}</b><span>在产出的源</span></div>
  <div class="stat"><b>{n(len(items))}</b><span>本页条数</span></div>
</div>
{_recent_publications_block(recent_papers or {})}
<h2>源的变动</h2>
<div class="gap"><b>怎么读这张表：</b>「NEW」不都是新闻。首次开启某个源时回填的历史记录也会以 NEW 出现，
这类行标着<span class="muted">历史记录 · 首次开启时已公开</span>。只有不带这个标记的行才是我们观察到的变化。</div>
<div class="card"><table><thead><tr><th>观测时间</th><th>源</th><th>类型</th><th>标题</th>
<th>变化</th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan="5" class="muted">还没有任何变化记录</td></tr>'}</tbody></table></div>
{f'<p class="small muted">这是我们观察到的一次变化。一条「新发现（NEW）」的行，如果它的首次观察时间落在 INITIAL_DISCOVERY 阶段，那它是源刚接入时就已公开的历史记录——不是新事件。</p>' if str(feed.get("note") or "").strip() else ''}
"""
    # Round 92: 「›」 appeared 0 times here too - the last page of the list. The trail is two hops because 数据覆盖 is what explains a feed's sources.
    return layout(title="实时雷达 · MedRadar",
                  body=_crumbs([("首页", "/"), ("数据覆盖", "/sources"), ("实时雷达", "")]) + body,
                  active="feed")


#: The canonical request for each page, filled by pages_router() and used by warmup().
#
# Warming the data underneath a page is not the same as warming the page: every route returns
# `cached(key, ttl, render)` (rendered HTML), while warmup() called the builders. Measured cold after a
# restart: /compare 1.76 s, and the audit recorded the cause but not the fix. Calling the route functions
# themselves primes the entry the reader will ask for.
_PAGE_ROUTES: dict[str, Any] = {}

#: The field-page handler, registered by pages_router() so warmup() can prime every field.
#:
#: area_view is a local function inside pages_router, so warmup() could not see it: the first attempt
#: referenced it by name, raised NameError inside a try/except, and silently primed nothing - the fields
#: still cost about a second each on first visit.
_AREA_PRIMER: Any = None


#: Round 75: one lock and one event per cache key, so a cold page is built once even when two readers ask together.
_INFLIGHT: dict[str, threading.Event] = {}
_INFLIGHT_LOCK = threading.Lock()
FLIGHT_WAIT_SECONDS = 30.0


def single_flight(cache: dict[str, Any], key: str, ttl: float, render: Any, *,
                  cache_if: Any = None) -> str:
    """Render once per key; anyone who arrives mid-render waits for that result instead of building a second copy.

    Measured on a freshly restarted 2-vCPU box: the first /ops took 4.86 s alone and **8.18 s** when the warm-up thread was
    rendering it too. The cost was not the render; it was doing it twice on two cores.
    """
    hit = cache.get(key)
    now = time.time()
    if hit and now - hit[0] < ttl:
        return hit[1]
    with _INFLIGHT_LOCK:
        flight = _INFLIGHT.get(key)
        owner = flight is None
        if owner:
            flight = threading.Event()
            _INFLIGHT[key] = flight
    if not owner:
        flight.wait(timeout=FLIGHT_WAIT_SECONDS)
        ready = cache.get(key)
        if ready:
            return ready[1]
        # The owner failed or timed out: build it here rather than hand the reader nothing.
    try:
        page = render()
        # A degraded busy page is a truthful answer for this request, not a fact
        # worth freezing for PAGE_TTL: retries must be allowed to reach a free slot.
        if cache_if is None or cache_if(page):
            cache[key] = (time.time(), page)
        return page
    finally:
        if owner:
            with _INFLIGHT_LOCK:
                _INFLIGHT.pop(key, None)
            flight.set()


#: Rows + kind on every export response, so a checker can compare two numbers instead of parsing a CSV. Round 91: only the
#: trials branch carried `X-Medradar-Rows`; the other five were unverifiable.


def pages_router(service: Any, *, endpoints: Mapping[str, Any] | None = None) -> Any:
    """Reader-facing routes, mounted at the site root rather than under /api/radar.

    The workbench SPA keeps `/radar` and `/radar/technology-map`; these paths are the ones a person
    types or shares. Registered before the SPA catch-all, so a specific path wins.
    """
    from fastapi import APIRouter, Query, Request
    from fastapi.responses import HTMLResponse, RedirectResponse

    from .device_view import build as build_view
    from .reference import UdiReference

    router = APIRouter()
    # Measured on the production store: the landing page counts 5.2M device rows and globs 40,731
    # corpus files (5.8 s), and one device dossier builds a todo list of clearances, failures,
    # trials, patents and papers (12.6 s). Neither number may change inside a few minutes, and a
    # reader who waits twelve seconds decides the tool is broken. Small in-process TTL cache, one
    # entry per key.
    cache: dict[str, tuple[float, str]] = {}
    # Per-worker warm generation already materialised into this worker's ops:base cache.  Each uvicorn
    # worker has its own closure and cache; a warm run (one generation) must rebuild this expensive base
    # at most once in each worker, while still reaching every worker that receives a pass (Round293).
    _OPS_REFRESH_GENERATION: dict[str, str] = {}

    # Round 107: bypassing the page cache (round 106) made `basis_check` honest but slow - 41 s, of which `/radar` alone is ~6 s because
    # `recent_publications()` opens the 3.5 GB reference database. That data cannot change between nightlies, so a **fresh render** may still
    # reuse a value that is keyed to the database's identity: `realpath + st_mtime_ns + st_size`. Same mechanism as round 95's store cache,
    # applied to the render path instead of the checker. Data changes → fingerprint changes → recompute.
    _recent_cache: dict[str, Any] = {"fingerprint": None, "at": 0.0, "value": {}}

    def _reference_fingerprint() -> str:
        try:
            stat = os.stat(service.paths.reference)
        except OSError:
            return ""
        return f"{os.path.realpath(service.paths.reference)}|{stat.st_mtime_ns}|{stat.st_size}"

    # Round 107, second half: every device page re-opens the 3.5 GB reference database and re-runs the whole clearance/failure/trial/patent lane
    # build. With the cache bypass of round 106, `basis_check` visits six device pages and paid that six times - measured **82 s** for a full run
    # right after a restart. The timeline cannot change without the database changing, so it is cached by (fingerprint, query) in a **bounded**
    # dict (32 entries, oldest out) - bounded because an unbounded cache keyed by user input is a memory leak waiting for a crawl.
    _timeline_cache: "OrderedDict[tuple, Any]" = OrderedDict()
    _TIMELINE_MAX = 32

    def timeline_cached(query: str, limit: int = 25, detail_for: int | None = None) -> Any:
        fingerprint = _reference_fingerprint()
        key = (fingerprint, query, limit, detail_for)
        if fingerprint and key in _timeline_cache:
            _timeline_cache.move_to_end(key)
            return _timeline_cache[key]
        store = _store()
        try:
            from .device_view import build as build_view

            corpus = service.paths.corpus
            value = build_view(store, query, limit=limit, detail_for=detail_for,
                               corpus_root=corpus if corpus.is_dir() else None)
        finally:
            if store is not None:
                store.close()
        # Round 150：**不要缓存"查失败"的结果。**
        # 实测：一次瞬时失败产生的空时间线被缓存下来，之后每次请求都回同一条「注册表里没有这个号码」，
        # 直到库指纹变化（下一次夜间）或服务重启。进程内 `resolve()` 返回 1 条、HTTP 回"没找到"，差的就是这层缓存。
        # 真正的"没有"（`device_not_in_udi_register`）仍然缓存——那是稳定事实；带 `lookup_failed`
        # 或 `name_scan_stopped_at_budget` 的空结果不缓存，下次请求重新查。
        # Round 152：**只缓存"查到了什么"的时间线，空结果一律不缓存。**
        # 实测：部署后第一次 `/device?query=BK040066` 落在库还没就绪的窗口里，得到一条纯净的空结果
        # （缺口只有 `device_not_in_udi_register`、没有任何失败标记），于是它被当作事实缓存下来，
        # 之后每次请求都回「注册表里没有这个号码」——而库里那一行一直在（BK040066=1、K213506=3、DI=1，525 万行设备）。
        # 真"没有"的代价是每次重查（冷态约 2.5 秒）；假"没有"的代价是一个用户查不到已知器械。
        # 对一个雷达产品，这两者不等价，所以这一层只缓存正结果。
        gaps = set(getattr(value, "gaps", ()) or ())
        cacheable = bool(fingerprint) and bool(getattr(value, "refs", None)) and not (
            getattr(getattr(value, "refs", None), "lookup_error", None)
            or gaps & {"lookup_failed", "name_scan_stopped_at_budget"})
        if cacheable:
            _timeline_cache[key] = value
            while len(_timeline_cache) > _TIMELINE_MAX:
                _timeline_cache.popitem(last=False)
        return value

    # Round 108: `_count_units_block` is the single most expensive item in a `/ops` render - measured 2.22 s of a 3.05 s data phase, because it
    # counts 5.26M device rows and the distinct keys behind them. Those counts cannot change without the reference database changing, so they are
    # cached under the same fingerprint as everything else here: data changes → fingerprint changes → recompute.
    _units_cache: dict[str, Any] = {"fingerprint": None, "value": ""}

    # Round 109: `/radar` is the second most expensive page in a checker run - measured 3.18 s of 21.3 s - and six of its numbers are COUNTs over
    # the ledger (`observation` 62k, `observation_change` 78k). They can only change when the ledger changes, so they are cached under the ledger's
    # identity, the same `realpath + st_mtime_ns + st_size` fingerprint used for the reference database. `change_stream(limit=40)` stays live: it is
    # the page's actual content, not a statistic about it.
    _ledger_stats_cache: dict[str, Any] = {"fingerprint": None, "value": {}}

    def ledger_stats_cached(ledger: Any) -> dict[str, Any]:
        try:
            stat = os.stat(service.paths.radar.ledger)
            fingerprint = f"{os.path.realpath(service.paths.radar.ledger)}|{stat.st_mtime_ns}|{stat.st_size}"
        except (AttributeError, OSError):
            fingerprint = ""
        if fingerprint and _ledger_stats_cache.get("fingerprint") == fingerprint:
            return dict(_ledger_stats_cache.get("value") or {})
        values: dict[str, Any] = {}
        values["observations"] = int(ledger.raw("SELECT COUNT(*) AS n FROM observation")[0]["n"] or 0)
        values["changes"] = int(ledger.raw(
            "SELECT COUNT(*) AS n FROM observation_change "
            "WHERE change_state IN ('NEW','UPDATED','REMOVED_OR_UNAVAILABLE')")[0]["n"] or 0)
        values["sources"] = int(ledger.raw(
            "SELECT COUNT(DISTINCT source) AS n FROM observation_change")[0]["n"] or 0)
        values["new_rows"] = int(ledger.raw(
            "SELECT COUNT(*) AS n FROM observation_change WHERE change_state = 'NEW'")[0]["n"] or 0)
        values["updated_rows"] = int(ledger.raw(
            "SELECT COUNT(*) AS n FROM observation_change WHERE change_state = 'UPDATED'")[0]["n"] or 0)
        values["updated_observations"] = int(ledger.raw(
            "SELECT COUNT(*) AS n FROM (SELECT observation_id FROM observation_change "
            "WHERE change_state = 'UPDATED' GROUP BY observation_id)")[0]["n"] or 0)
        if fingerprint:
            _ledger_stats_cache.update({"fingerprint": fingerprint, "value": values})
        return values

    def count_units_cached(store: Any) -> str:
        fingerprint = _reference_fingerprint()
        if fingerprint and _units_cache.get("fingerprint") == fingerprint:
            return str(_units_cache.get("value") or "")
        value = _count_units_block(store)
        if fingerprint:
            _units_cache.update({"fingerprint": fingerprint, "value": value})
        return value

    def recent_publications_cached(store: Any) -> dict[str, Any]:
        fingerprint = _reference_fingerprint()
        fresh = (fingerprint and _recent_cache.get("fingerprint") == fingerprint
                 and time.time() - float(_recent_cache.get("at") or 0.0) < 3600)
        if fresh:
            return dict(_recent_cache.get("value") or {})
        from .paper_passes import recent_publications

        value = recent_publications(store)
        _recent_cache.update({"fingerprint": fingerprint, "at": time.time(), "value": value})
        return value

    # Round 106: `basis_check` compares a rendered page against a **live** query. The page cache (300 s) made that comparison lie: after the
    # nightly wrote new observations, `/radar` reported 页面 61,690 · 库 61,797 - a mismatch that was the cache's age, not a page defect.
    # A request that declares itself the operator's checker now bypasses the cache, so it always sees a fresh render.
    def cached(key: str, ttl: float, render, *, cache_if: Any = None) -> str:
        from .cache_switch import CACHE_BYPASS

        if CACHE_BYPASS.get():
            return render()
        return single_flight(cache, key, ttl, render, cache_if=cache_if)

    def _store():
        # Round 474. **The same connection per request, one layer down.**
        #
        # Round 473 fixed `_reference_store()` after `/trials` returned 500 five times out of five while its neighbours
        # answered 200. This is the same defect in the store every other page uses: measured 2026-12-08 on the running
        # service, `/proc/<pid>/fd` held **9 descriptors to `reference_slim.db`** and ten `/areas` requests later it
        # held **8** - so each request opened one and Python's collector closed an older one. It never crashed, because
        # the pages that use this closure open the file while nothing is writing and the retry in `reference.py` covers
        # the busy moments; it did mean a 3.7 GB store was reopened for every reader.
        #
        # Memoised by path, so a deployment that points `service.paths.reference` at a different file still gets a
        # store for that file. Readers see committed writes through their own connection, so a cached store does not go
        # stale the way a cached *result* would - which is why the page cache above exists separately.
        # Round 477b. Reverted with `_reference_store`: a shared connection is not safe across threads.
        path = service.paths.reference
        if not path.is_file():
            return None
        return UdiReference(str(path))

    # Round 449. Both are closed over `service`, so nothing outside this function can call them - which is why the
    # start-up warm-up in `product/api.py` had no way to fill the masthead cache before the first reader arrived.
    # Publishing them here is the smallest way to keep one implementation and still let the app warm it.
    global _store_for_warmup, _counts_for_warmup
    _store_for_warmup = _store
    _counts_for_warmup = lambda s: _counts(s)  # noqa: E731 - the lambda closes over the def below

    def _counts(store) -> dict[str, int]:
        # Round 445. **The front page's headline numbers cost 2.2 s on a cold render, and one of them cannot be
        # indexed away.** Measured 2026-12-08 on the live store:
        #
        #     SELECT COUNT(DISTINCT paper_id) FROM paper_term   2.068 s   ->  5,772
        #     SELECT COUNT(*) FROM udi_device                   0.080 s   ->  5,258,159
        #
        # and the first request after a restart therefore took **6.57 s** against **0.016 s** for the second. The
        # `papers` query already uses `COVERING INDEX idx_paper_term_paper` - the cost is 1.79M index entries, which
        # no further index removes. A `GROUP BY` subquery is the same 1.75 s.
        #
        # These are a masthead: 「5,258,159 台器械」 does not need to be true to the second, and a reader arriving
        # in the first second after a deploy should not wait six for it. Cached for `_COUNTS_TTL`, so at most one
        # render per window pays and the rest are free.
        global _COUNTS_CACHE
        now = time.time()
        if _COUNTS_CACHE and now - _COUNTS_CACHE[0] < _COUNTS_TTL:
            return dict(_COUNTS_CACHE[1])
        out = {"devices": 0, "failures": 0, "trials": 0, "papers": 0, "patents": 0}
        if store is None:
            return out
        queries = {
            "devices": "SELECT COUNT(*) FROM udi_device",
            "failures": "SELECT COUNT(*) FROM maude_failure_index",
            "trials": "SELECT COUNT(*) FROM trial",
            "papers": "SELECT COUNT(DISTINCT paper_id) FROM paper_term",
            "patents": "SELECT COUNT(*) FROM bulk_patent",
        }
        for key, sql in queries.items():
            try:
                row = store.conn.execute(sql).fetchone()
                out[key] = int(row[0]) if row and row[0] is not None else 0
            except Exception as error:  # noqa: BLE001 - the reason is the payload
                # None, not 0: a broken table used to make the front page print "失效记录 0" about a corpus
                # holding 348,742 of them. `n(None)` renders an em dash and the strip says why.
                out[key] = None
                out.setdefault("_unreadable", {})[key] = str(error) or type(error).__name__
        # Only a clean reading is cached. A dict carrying `_unreadable` or a `None` is the reason the strip prints an
        # em dash, and freezing that for ten minutes would turn a transient read failure into a stated fact.
        if store is not None and not out.get("_unreadable") and all(isinstance(out.get(k), int) for k in
                                                                   ("devices", "failures", "trials", "papers", "patents")):
            _COUNTS_CACHE = (now, dict(out))
        return out

    @router.get("/", response_class=HTMLResponse)
    def home() -> Any:
        def render() -> str:
            examples = [("X1209255", "按 DI"), ("K213506", "按 K 号"),
                        ("Medtronic", "按公司"), ("Clydesdale", "按品牌")]
            store = _store()
            try:
                # Prefer the materialised counts: the paper count alone is a 360 ms scan over 785k
                # rows, and none of these numbers changes between two visits. The timestamp goes on
                # the page, because a cached number is a claim about the past.
                stored = _stored_counts(store) if store is not None else None
                if stored and stored.get("available"):
                    counts = stored["counts"]
                    stats = {
                        "设备注册": counts.get("devices", 0),
                        "批文语料": counts.get("corpus", 0),
                        "失效记录": counts.get("failures", 0),
                        "在研试验": counts.get("trials", 0),
                        "专利": counts.get("patents", 0),
                        "论文索引": counts.get("papers", 0),
                    }
                    # Round 740: **both** paths of this render must serve the two-column screen. The first version
                    # only changed the slow path, and production has the materialised counts, so it took this
                    # branch and kept serving the old landing - measured: `/` was 17,586 bytes of the previous
                    # page while the router, asked in-process, returned the new one.
                    from .front import first_screen, radar_counters

                    return first_screen(counters=list(stats.items())
                                        + radar_counters(service.paths.ledger))
                counts = _counts(store)
                corpus_docs = 0
                try:
                    corpus = service.paths.corpus
                    if corpus.is_dir():
                        corpus_docs = len(list(corpus.glob("*.json")))
                except Exception as error:  # noqa: BLE001
                    quiet.note("render@3548", error)
                    corpus_docs = 0
                stats = {
                    "设备注册": counts["devices"],
                    "批文语料": corpus_docs,
                    "失效记录": counts["failures"],
                    "在研试验": counts["trials"],
                    "专利": counts["patents"],
                    "论文索引": counts["papers"],
                }
            finally:
                if store is not None:
                    store.close()
            # No timestamp: these were counted just now.
            # Round 740, founder decision: the first screen is two columns - what the industry published, and
            # what it did. R19 measured why: the default feed was ~87% literature while the device intelligence
            # lived on the event page, and neither column could show the other. The literature counts stay (they
            # are the deployment's own numbers); the radar counts join them so the masthead and the columns agree.
            from .front import first_screen, radar_counters

            return first_screen(counters=list(stats.items()) + radar_counters(service.paths.ledger))

        # Round 431. **The key carries the newest brief's mtime, so a new brief is visible at once.**
        #
        # Measured 2026-12-08: `medradar-daily` wrote `2026-12-08.json` at **07:04:24** (35 items, 5/5 sources ok),
        # and at **07:05:43** the homepage still read 「盘上最新的是 2026-12-07（昨天）……2026-12-08 这一天的简报还
        # 没有生成」. The render is cached under a fixed `"home"` key for `PAGE_TTL = 300 s`, so a reader arriving
        # right after the daily run is told the opposite of the truth - and the founder's reader arrives at exactly
        # that minute.
        #
        # A time-based TTL cannot know that the content changed. The brief's own file mtime can, and it is the same
        # trick `groups._cache_key` uses for the store (round 394): put the identity in the key instead of waiting for
        # the clock. One new entry per brief, so the cache does not grow.
        return HTMLResponse(cached(f"home:{_newest_brief_stamp()}", PAGE_TTL, render))

    @router.get("/device", response_class=HTMLResponse)
    def device_page_view(query: str | None = Query(None, max_length=120),
                         q: str | None = Query(None, max_length=120),
                         limit: int = Query(25, ge=1, le=100),
                         from_: str = Query("", alias="from", max_length=16),
                         alias: str = Query("", max_length=40),
                         request: Request | None = None) -> Any:
        # `q` is accepted as an alias. Measured 2026-11-29: /device?q=INFINITY rendered the introduction page with no
        # results and no explanation, because the parameter is `query` - and `q` is what people guess, since /search
        # and /compare both use it. An unknown parameter that silently means "no query" reads like a broken search.
        #
        # P0 2026-12-14 — **the values are re-read from the request when it is available.**
        # `lineage_display`/`pma_identity` rebuild this route in some trees and only replace its callable in others;
        # in the latter case FastAPI calls the new callable with the *old* signature and the `Query(...)` defaults
        # arrive as plain values. Measured on production: every `/device` query answered 500 with
        # `'Query' object is not iterable` / `'Query' object has no attribute 'strip'`, while `/`, `/ops`, `/research`
        # stayed 200 — which reads like one broken page and is actually the route registration.
        # Reading them back here makes the page correct whichever way it was mounted; an absent request keeps the
        # injected values, so the normal path is unchanged.
        if request is not None:
            params = request.query_params
            query = params.get("query") or params.get("q") or None
            q = params.get("q") or None
            try:
                limit = int(params.get("limit") or 25)
            except (TypeError, ValueError):
                limit = 25
            from_ = params.get("from") or ""
            alias = params.get("alias") or ""
        if not isinstance(query, str):
            query = str(getattr(query, "default", "") or "")
        if not isinstance(q, str):
            q = str(getattr(q, "default", "") or "")
        if not isinstance(limit, int):
            limit = int(getattr(limit, "default", 25) or 25)
        query = query or q
        if not query:
            return HTMLResponse(landing(stats={"设备注册": 0}, examples=[]))
        try:
            from .flagship_pages import redirect_for_device_query as _flagship_device_redirect
            _flagship_target = _flagship_device_redirect(query)
            if _flagship_target:
                return RedirectResponse(_flagship_target, status_code=303)
        except Exception as _error:  # noqa: BLE001 - flagship hook must never break device page
            quiet.note("device_view@flagship", _error)

        # 第 346 轮（创始人指令 CONVERGENCE-001 §五.B）：**中文品类词先去产品码页**，
        # 不要让英文模糊匹配抢先命中一台不相关的器械。
        # 实测 2026-12-14：/device?q=起搏器 → 「External Pacemaker Analyzer」（分析仪），
        # /device?q=呼吸机 → 「Ventilator Tubing」（管路配件）——都是「碰巧含关键词的器械」，
        # 不是品类。品类查询要回答「这一类」：产品码页列出该码下登记的器械与厂商。
        if _looks_chinese(query):
            try:
                from .aliases import lookup_product_codes as _cat_codes

                _category_hits = _cat_codes(query)
            except Exception as error:  # noqa: BLE001 - a failed lookup falls back to the old path
                quiet.note("device_page@category_hop", error)
                _category_hits = []
            if _category_hits:
                _first = _category_hits[0]
                _list = _first.get("codes") or []
                _primary = str(_list[0]) if _list else ""
                if _primary:
                    from urllib.parse import quote as _quote

                    return RedirectResponse(
                        f"/code?code={_quote(_primary)}"
                        f"&from_category={_quote(str(_first.get('label') or query))}",
                        status_code=303)

        def render() -> str:
            from . import phases as _phases

            _phases.start()
            # A name query resolves up to `limit` devices and the dossier summarises them; 25 of
            # them costs 11 s cold (resolve 6.7 s + a paper history each, 4.4 s) to produce a page
            # that shows one head device, a summary row and a brand table. Ten is enough for that,
            # and an identifier query still gets the full allowance. Measured: 11 s -> 4 s cold.
            width = limit if any(ch.isdigit() for ch in query) else min(limit, 10)
            store = _store()
            if store is None:
                return layout(
                    title="设备库不存在 · MedRadar",
                    body=(f'<h1>这台部署没有设备库</h1>'
                          + gap_note("device_not_in_udi_register")),
                    active="device")
            try:
                # PHASE III round 49 (page DB fault simulation): with a malformed reference file the timeline builder
                # swallowed the sqlite error and the page told the reader 「注册表里没有这个号码」. A one-row probe
                # tells a broken store apart from an absent device; the cost is one indexed read on the normal path.
                store.conn.execute("SELECT 1 FROM udi_device LIMIT 1").fetchone()
            except Exception as error:  # noqa: BLE001 - a failed read must be named, never rendered as absence
                quiet.note("render@device_db", error)
                store.close()
                return layout(title="设备页读不出来 · MedRadar", active="device",
                              body=('<h1>设备页读不出来</h1>'
                                    f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                    f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                    '<p class="small muted"><a href="/">← 回到查询</a></p>'))
            corpus = service.paths.corpus
            timeline = timeline_cached(query, width, 1)
            # A Chinese company name used to dead-end: the page knew the mapping (it printed 试试：Medtronic
            # as a hint) and still said 没有找到. The register holds English legal names, so resolve through
            # the alias table and report the substitution, the same way /compare does.
            substituted_from = ""
            _alias_ok = _looks_chinese(query) or not any(ch.isdigit() for ch in query)
            if not timeline.refs and _alias_ok:
                try:
                    from .aliases import lookup

                    for hit in lookup(query):
                        target = str(hit.get("search_as") or "")
                        if not target:
                            continue
                        candidate = build_view(store, target, limit=width, detail_for=1,
                                               corpus_root=corpus if corpus.is_dir() else None)
                        if candidate.refs:
                            timeline = candidate
                            substituted_from = target
                            break
                except Exception as error:  # noqa: BLE001 - a failed alias lookup is the old behaviour
                    quiet.note("render@3608", error)
                    substituted_from = ""
            # 2026-12-14 — the company table above answers 「美敦力」; a **device-category** word (「起搏器」「血糖仪」) is a
            # different question and fell through to 「没有找到」 here, while `/search` translated it and answered 56 hits.
            # Measured: same word, two entrances, opposite answers — which reads as "the site search is broken".
            # Try the category table too, after the company table (a company name is the more specific match),
            # and record the substitution so the page says which English term it used.
            if not timeline.refs and _looks_chinese(query):
                try:
                    from .aliases import lookup_category

                    for hit in lookup_category(query):
                        term = str(hit.get("english") or "")
                        if not term:
                            continue
                        # 只用整串短语，**不退回首词**。实测「吻合器」→ `surgical stapler` 无结果，
                        # 退回首词 `surgical` 就匹配到「32" 4K OLED Surgical Display」——通用形容词
                        # 不是短语的缩写版本，这种「再试一次就能命中」正是把人带到错器械的原因。
                        candidate = build_view(store, term, limit=width, detail_for=1,
                                               corpus_root=corpus if corpus.is_dir() else None)
                        # 整串短语必须体现在**命中器械的名字（或 gmdn）**里：
                        # 实测 `surgical stapler` 会被 FTS 用其中的 `surgical` 命中「32" 4K OLED
                        # Surgical Display」，于是页面显示「按『surgical』收窄」并把一台显示器当成
                        # 吻合器。翻译来的短语只有命中「头词」（最后一词，如 stapler）才算数。
                        _head = (term.split()[-1] if term.split() else term).lower()
                        _hit_ok = any(
                            _head in str(getattr(_ref, "brand_name", "") or "").lower()
                            or _head in str(getattr(_ref, "gmdn_name", "") or "").lower()
                            or _head in str(getattr(_ref, "version_or_model", "") or "").lower()
                            for _ref in candidate.refs)
                        if candidate.refs and _hit_ok:
                            timeline = candidate
                            substituted_from = term
                            break
                except Exception as error:  # noqa: BLE001 - a failed category lookup falls back to the miss page
                    quiet.note("render@category", error)
            # 短语在设备名里查不到，但它是已知器械品类时，**带读者去产品码页**（与 /search 同一落点），
            # 而不是把「没有匹配」渲染成一台不相干的器械。
            if not timeline.refs:
                try:
                    from .aliases import lookup_product_codes

                    _codes = lookup_product_codes(query)
                except Exception as error:  # noqa: BLE001 - a failed lookup keeps the old behaviour
                    quiet.note("device_page@product_code_hop", error)
                    _codes = []
                if _codes:
                    # 返回结构是 {chinese, english, label, codes:[...]}——第 342 轮第一版按 "code" 取，
                    # 拿到 None，跳转就没生效（实测本地三个词都仍是 None）。
                    _first = _codes[0]
                    _list = _first.get("codes") or []
                    _primary = str(_list[0]) if _list else ""
                    _label = str(_first.get("label") or query)
                    if _primary:
                        from urllib.parse import quote as _quote

                        # render() 的契约是返回 str（缓存后由外层包 HTMLResponse）。
                        # 实测：在这里直接 return RedirectResponse 会让 starlette 对响应对象调用
                        # .encode()，报 `AttributeError: 'RedirectResponse' object has no attribute 'encode'`，
                        # 吻合器/血管闭合两个词当场 500。改成返回内部标记，由外层转 303。
                        return (f"@@REDIRECT:/code?code={_quote(_primary)}"
                                f"&from_category={_quote(_label)}")
            # Still nothing: offer the register's own spellings - but only when the name scan was cut
            # short by its time budget. Otherwise resolve() already looked at every brand, and this is a
            # second, slower way to learn the same nothing (measured: 2.5 s cold for an absent name).
            suggestions: list[str] = []
            if not timeline.refs and "name_scan_stopped_at_budget" in (timeline.gaps or []):
                try:
                    from .suggestions import suggest_brands

                    suggestions = suggest_brands(store, query)
                except Exception as error:  # noqa: BLE001 - no suggestions is one block fewer
                    quiet.note("render@3619", error)
                    suggestions = []
            # Who else registers under the same product codes, from the table the night builds.
            code_peers: dict[str, Any] = {}
            code_peers_gap = ""
            if timeline.refs:
                try:
                    from .code_leaders import leaders_for, status as leaders_status

                    code_peers = leaders_for(store, list(timeline.refs[0].product_codes or [])[:4])
                    # tools/store_probe.py found this path going silent: a leader table whose schema moved
                    # returned {} and the page simply lost the block, exactly as audit 14 found on /areas.
                    if not code_peers:
                        state = leaders_status(store)
                        if state.get("present") and not state.get("readable"):
                            code_peers_gap = str(state.get("error") or "code_leader_unreadable")
                except Exception as error:  # noqa: BLE001 - one block fewer
                    quiet.note("render@3635", error)
                    code_peers = {}
            # "Medtronic" is not a registered company name - the register holds MEDTRONIC, INC., MEDTRONIC
            # MINIMED, INC. and three more. Sent from the one box, that resolves to a single device, which is
            # literally correct and a dead end: the reader wanted the company. Offer the way out rather than
            # guessing which destination they meant.
            company_alternatives: list[str] = []
            if from_ == "search" and store is not None:
                try:
                    company_alternatives = [str(row[0]) for row in store.conn.execute(
                        "SELECT company_name FROM udi_company WHERE company_name LIKE ? COLLATE NOCASE"
                        " ORDER BY company_name LIMIT 6", (str(query).strip() + "%",))]
                except Exception as error:  # noqa: BLE001 - no register, no line
                    quiet.note("render@3660", error)
            try:
                return _phases.timed("dossier", device_dossier, timeline, query=query, store=store,
                    company_alternatives=company_alternatives,
                    substituted_from=substituted_from,
                    suggestions=suggestions,
                    routed_from=("search" if from_ == "search" else ""),
                    code_peers=code_peers,
                    code_peers_gap=code_peers_gap,
                    alias_from=alias)
            finally:
                store.close()

        # The marker belongs in the key: without it the first render - whichever route asked first - was cached
        # and served to both, so a direct visit showed "sent here by the one box" that never happened.
        # Round 26: same instrument as /compare. `x-render-phases` answers "which part of the page", which is the question K-14 asks and the
        # one `x-response-time-ms` cannot: a company name resolves in 0.00-0.10 s yet the page took 3.4-8.2 s.
        from . import phases as _phases

        # Round 157：**降级窗口内不缓存**。页面这一层是 120 秒响应缓存，而 store 打不开的窗口里渲染出来的
        # 是一张「没有找到」——缓存它等于把一次失败放大成两分钟关于覆盖面的假事实。
        # `recently_degraded()` 在观察到 CANTOPEN 后 60 秒内为真，此期间每次请求重新渲染。
        from .device_view import recently_degraded as _recently_degraded

        if _recently_degraded():
            body = render()
        else:
            body = cached(f"device:{query}:{limit}:{from_}:{alias}", 120.0, render)
        if isinstance(body, str) and body.startswith("@@REDIRECT:"):
            return RedirectResponse(body[len("@@REDIRECT:"):], status_code=303)
        # Round 733 (EVOLUTION-002 R13). The research record already exists as `/research/<subject>`; a device page
        # that does not say so makes the reader find it by guessing a URL. The block is inserted at `</body>`
        # rather than inside `device_dossier` on purpose: that function is 900 lines into a 12,000-line file, and an
        # anchor there has failed twice before (AGENTS.md). One point lookup, outside the page cache.
        try:
            from .research_pages import report as _research_report

            record = _research_report(str(service.paths.ledger), str(query).strip().upper())
            if record:
                # Built in a variable, not inline in the f-string: the link checker reads href literals in the
                # source, and an interpolated one looked like a route named after the interpolation (CI, round 733).
                # (The comment deliberately does not quote an example href - quoting one makes the audit read the
                # comment as a link, which is what this comment used to do.)
                from urllib.parse import quote as _quote

                href = "/research" + "/" + _quote(str(record.get("subject") or ""))
                block = (
                    '<div class="card" style="margin:16px 0;padding:10px 12px">'
                    f'<b>研究记录</b>：事实 {int(record.get("facts_count") or 0)} · '
                    f'缺口 {int(record.get("gaps_count") or 0)} · '
                    f'证据 {int(record.get("evidence_count") or 0)} · '
                    f'<a href="{href}">读这份记录</a>'
                    '<div class="small muted">九节三态：每节标明「有证据 / 查过没有 / 查不了」，'
                    '并给出证据所在表与行数。</div></div>')
                if "</body>" in body:
                    body = body.replace("</body>", block + "</body>", 1)
        except Exception:  # noqa: BLE001 - a missing link must never break the device page
            pass
        try:
            from .flagship_pages import inject_flagship_search_suggestions
            body = inject_flagship_search_suggestions(body, str(query))
        except Exception:
            pass
        response = HTMLResponse(body)
        detail = _phases.header()
        if detail:
            response.headers["X-Render-Phases"] = detail
        return response

    @router.get("/sources", response_class=HTMLResponse)
    def sources_view() -> Any:
        def render() -> str:
            store = _store()
            data: dict[str, Any] = {}
            try:
                if store is not None:
                    from .coverage import coverage as build_coverage

                    data = build_coverage(store, corpus_dir=service.paths.corpus, service=service)
            finally:
                if store is not None:
                    store.close()
            meta: dict[str, Any] = {"sources": []}
            try:
                payload = service.meta() if hasattr(service, "meta") else None
                if isinstance(payload, Mapping):
                    meta["sources"] = payload.get("sources") or []
            except Exception as error:  # noqa: BLE001 - the coverage page must render even if meta fails
                quiet.note("render@3669", error)
                meta["sources"] = []
            # Which materialised tables a page depends on are missing, stale or unreadable. Every one of these
            # reads is wrapped in `except Exception` so a page degrades instead of failing - which used to make
            # "broken" and "empty" the same thing. Audit 14's first question; the same fix as audit 13's
            # field_trend, applied to the other three.
            try:
                from .materialised import all_status as materialised_status

                if store is not None:
                    data = dict(data or {})
                    data["materialised"] = materialised_status(store)
                    # "Not materialised" and "materialised but unreadable" are different sentences; the first
                    # version printed the former for both.
                    from .materialised import table_status as _one_state

                    _counts_state = _one_state(store, "store_stats")
                    if _counts_state.get("present") and not _counts_state.get("readable"):
                        data["counts_error"] = str(_counts_state.get("error") or "store_stats_unreadable")
                    # The nightly's store probe, written beside the counts.
                    try:
                        radar_dir = getattr(service, "radar_dir", None) or os.environ.get("MEDRADAR_RADAR_DIR")
                        if radar_dir:
                            probe_path = Path(str(radar_dir)) / "store_probe.json"
                            if probe_path.is_file():
                                report = json.loads(probe_path.read_text(encoding="utf-8"))
                                # The last twenty runs, so "green tonight" cannot hide "red last night".
                                history_path = probe_path.with_name("store_probe_history.jsonl")
                                if history_path.is_file():
                                    lines = history_path.read_text(encoding="utf-8").splitlines()[-20:]
                                    report["history"] = [json.loads(line) for line in lines if line.strip()]
                                data["probe"] = report
                    except Exception as error:  # noqa: BLE001 - no report is no block
                        quiet.note("render@3701", error)
                        data["probe"] = {}
            except Exception as error:  # noqa: BLE001 - no status block is the old page
                quiet.note("render@3703", error)
                pass
            # What the last nightly run did, so a step that silently did nothing is visible here.
            try:
                from .nightly import summary_for_page

                data = dict(data or {})
                data["nightly"] = summary_for_page(getattr(service.paths, "radar", None))
            except Exception as error:  # noqa: BLE001 - a missing ledger is not a page failure
                quiet.note("render@3711", error)
                pass
            # The tunnel's own state, from the files its shell script writes. Absent files are reported
            # as a gap, not as an empty address.
            try:
                from .tunnel import state as tunnel_state

                # The service does not carry the radar directory on `paths`; it resolves it once at
                # startup and exposes it to the app. Asking `paths` returned nothing and the page
                # printed the "tunnel not started" gap while the tunnel was running.
                radar_dir = getattr(service, "radar_dir", None) or os.environ.get("MEDRADAR_RADAR_DIR")
                tunnel = (tunnel_state(Path(str(radar_dir)) / "public_url.txt",
                                       Path(str(radar_dir)) / "public_url_history.tsv")
                          if radar_dir else {"available": False})
            except Exception as error:  # noqa: BLE001 - the coverage page renders without it
                quiet.note("render@3725", error)
                tunnel = {"available": False}
            try:
                from .build_info import read as read_build

                build_state = read_build()
            except Exception as error:  # noqa: BLE001 - the page renders without it
                quiet.note("render@3728", error)
                build_state = {}
            try:
                from .data_inventory import inventory as read_inventory

                stock = read_inventory(now=time.time())
            except Exception as error:  # noqa: BLE001 - the page renders without this table
                quiet.note("render@3733", error)
                stock = []
            try:
                from .tunnel import endpoints as tunnel_endpoints

                both = tunnel_endpoints(Path(str(radar_dir))) if radar_dir else []
            except Exception as error:  # noqa: BLE001 - the page renders with one endpoint
                quiet.note("render@3730", error)
                both = []
            # Round 110: the pending-companies list needs its own handle - the one above is closed in a `finally`.
            pending: dict[str, Any] = {}
            attempts: dict[str, Any] = {}
            matched_rows: dict[str, Any] = {}
            store4 = _store()
            if store4 is not None:
                try:
                    pending = _patent_pending(store4)
                    attempts = _patent_attempts_block(store4)
                    matched_rows = _matched_rows_block(store4)
                except Exception as error:  # noqa: BLE001 - the page renders without the list
                    quiet.note("render@sources-pending", error)
                finally:
                    store4.close()
            return sources_page(meta=meta, coverage=data, tunnel=tunnel, endpoints=both,
                                patent_pending=pending, patent_attempts=attempts,
                                matched_rows=matched_rows,
                                inventory=stock, build=build_state,
                                night=summary_for_page(getattr(service.paths, "radar", None)))

        return HTMLResponse(cached("sources", SOURCES_PAGE_TTL, render))

    @router.get("/ops", response_class=HTMLResponse)
    def ops_view(request: _FastApiRequest) -> Any:
        """Operator state: deployed commit, self-check verdict, materialised tables, nightly run, dataset ages."""

        def render() -> str:
            store = _store()
            data: dict[str, Any] = {}
            count_units = ""
            try:
                if store is not None:
                    from .coverage import coverage as build_coverage

                    data = build_coverage(store, corpus_dir=service.paths.corpus, service=service)
                    # Round 198: measured while the store is open, in the route - `ops_page` is a pure function of its data.
                    try:
                        count_units = count_units_cached(store)
                    except Exception as error:  # noqa: BLE001 - the page renders without it
                        quiet.note("render@ops_units", error)
                        count_units = ""
            finally:
                if store is not None:
                    store.close()
            try:
                from .build_info import read as read_build

                build_state = read_build()
            except Exception as error:  # noqa: BLE001 - the page renders without it
                quiet.note("render@ops", error)
                build_state = {}
            try:
                from .data_inventory import inventory as read_inventory

                stock = read_inventory(now=time.time())
            except Exception as error:  # noqa: BLE001
                quiet.note("render@ops2", error)
                stock = []
            # Round 74: the ages of the precomputed tables. Read here, in the operator view, because /ops is where somebody
            # looks when a number on a reader page seems off - and read while the store is open.
            precomputed: list[dict[str, Any]] = []
            if store is not None:
                try:
                    from .freshness import tables as freshness_tables

                    precomputed = freshness_tables(store)
                except Exception as error:  # noqa: BLE001 - the page renders without it
                    quiet.note("render@ops0", error)
                    night: dict[str, Any] = {}
            try:
                from .nightly import summary_for_page

                night = summary_for_page(getattr(service.paths, "radar", None))
            except Exception as error:  # noqa: BLE001
                quiet.note("render@ops3", error)
            probe = data.get("probe")
            patent_days: list[dict[str, Any]] = []
            store2 = _store()
            if store2 is not None:
                try:
                    from .patent_status import daily_series

                    patent_days = daily_series(store2, days=7)
                except Exception as error:  # noqa: BLE001 - the page renders without it
                    quiet.note("render@ops4", error)
                finally:
                    store2.close()
            # Round 105: the per-night table reads the ledger directly - no new data needed, and no network.
            night_rows: list[dict[str, Any]] = []
            try:
                from .nightly import patent_nights as _patent_nights

                radar_dir = getattr(service.paths, "radar", None)
                night_rows = list(_patent_nights(radar_dir).get("nights") or [])
                from .nightly import patent_weeks as _patent_weeks

                week_rows = _patent_weeks(radar_dir)
            except Exception as error:  # noqa: BLE001 - the page renders without it
                quiet.note("render@ops5", error)
            return ops_page(data=data, build=build_state, inventory=stock, night=night, probe=probe,
                            count_units=count_units,
                            patent_days=patent_days, patent_nights=night_rows,
                            patent_weeks=week_rows,
                            tunnel_history=_tunnel_rows(),
                            history=_ops_history_summary(),
                            radar_dir=getattr(service.paths, "radar", None),
                            precomputed=precomputed,
                            outside_html=OPS_OUTSIDE_SLOT)

        radar_dir = getattr(service.paths, "radar", None)
        # Cache the expensive base page once per observer cycle. The outside observer updates every
        # few minutes; keying the whole page on its file made every beacon recompute coverage/selfcheck/
        # nightly and left /ops cold (7.2s real on 2026-12-31 02:02) even though one small block changed.
        # Warm and selfcheck requests (X-Medradar-Selfcheck) explicitly refresh this entry after each
        # guarded beacon, so the 360s TTL spans the 321–345s probe gap without letting operator data age.
        # Round 216: warm_pages sends six passes. Every pass still carries selfcheck for the throttle exemption,
        # but only pass 0 forces a refresh. Later passes opt out with X-Medradar-Ops-Refresh:0 and hit the freshly
        # rendered base instead of paying its 4.4–8.6s cost again. Other selfcheck users send no opt-out header
        # and keep the original forced-refresh contract; --check is single-pass and also keeps it.
        selfcheck_header = str(request.headers.get("x-medradar-selfcheck") or "").strip()
        ops_refresh_opt_out = str(request.headers.get("x-medradar-ops-refresh") or "").strip().lower()
        warm_generation = str(request.headers.get("x-medradar-warm-generation") or "").strip()[:128]
        if selfcheck_header and warm_generation:
            # Later warm passes still carry the run generation.  Already-refreshed worker ignores them;
            # a worker seeing this generation for the first time rebuilds exactly once, regardless of
            # whether SO_REUSEPORT happened to send pass 0 here.
            if _OPS_REFRESH_GENERATION.get("token") != warm_generation:
                cache.pop("ops:base", None)
                _OPS_REFRESH_GENERATION["token"] = warm_generation
        elif selfcheck_header and ops_refresh_opt_out not in {"0", "false", "no", "off"}:
            cache.pop("ops:base", None)
        body = cached("ops:base", OPS_BASE_TTL, render)
        # Refresh the small dynamic block on every request, immediately after a beacon is stored.
        body = _fill_ops_outside(body, radar_dir)
        # Round 741 (EVOLUTION-002 R31). The objective function, on the page.
        #
        # R29 made the number reproducible and R30 made its clock correct; until now both lived in a CLI tool and
        # one log line, so an operator asking 「are we fast?」 had to remember a command. Appended at `</body>` for
        # the same reason the L3 block is: `ops_page(...)` takes eleven arguments and editing its body inside this
        # 12,000-line file is the risky move. A metric must never take the page down, hence the guard.
        try:
            from .latency import block as _latency_block

            body = body.replace("</body>", _latency_block(service.paths.ledger) + "</body>", 1)
        except Exception as error:  # noqa: BLE001 - a metric is not worth a 500
            quiet.note("ops@latency", error)
        # Round 743 (EVOLUTION-002 R33). The upstream-lag probe, read from the file its timer writes.
        #
        # R32's tool found openfda_maude 18 days behind its own publisher and it only ran when a person ran it -
        # the same failure class it had just found. The timer (`medradar-upstream-lag.timer`, every 6 h) writes one
        # JSON file; the page reads the file and never calls the network while rendering, so a slow probe cannot
        # become a slow page and a probe failure cannot become a 500.
        try:
            from .upstream import block as _upstream_block

            # RadarPaths has no .radar; its directory is .root. Measured 2026-12-11: the first version
            # referenced an attribute that does not exist, the guard swallowed the AttributeError, and the card
            # silently never appeared - a metric that fails to render looks exactly like a metric with no news.
            probe = service.paths.root / "upstream_lag.json"
            body = body.replace("</body>", _upstream_block(probe) + "</body>", 1)
        except Exception as error:  # noqa: BLE001 - same rule as above
            quiet.note("ops@upstream", error)
        # Round 735 (EVOLUTION-002 R16). L3 is a timer now, and an operator should not have to SSH to learn whether it
        # is alive. Appended at `</body>` rather than threaded through `ops_page(...)`: that function takes eleven
        # arguments and a new one means editing its body too, in a 12,000-line file. One read of `research_*`.
        try:
            from .research_pages import reports as _research_reports

            rows = _research_reports(str(service.paths.ledger), limit=500)
            if rows:
                newest = rows[0]
                block = (
                    '<div class="card" style="margin:16px 0;padding:10px 12px">'
                    f'<b>研究循环（L3）</b>：已生成 <b>{len(rows)}</b> 份记录 · '
                    f'最新 {html.escape(str(newest.get("generated_at") or ""))} · '
                    f'平均 事实 {sum(int(r["facts_count"]) for r in rows) / len(rows):.1f} / '
                    f'缺口 {sum(int(r["gaps_count"]) for r in rows) / len(rows):.1f} · '
                    '<a href="/research">看记录</a> · <a href="/watch">看方向</a>'
                    '<div class="small muted">由 medradar-research.timer 每 30 分钟生成；'
                    '队列在台账 research_task 里，失败上限 3 次。</div></div>')
                if "</body>" in body:
                    body = body.replace("</body>", block + "</body>", 1)
        except Exception:  # noqa: BLE001 - an operator page must render even when L3 is empty
            pass
        # Round 764 (EVOLUTION-002 R64). The L3 block above renders **only when reports exist**, so an empty queue
        # looked exactly like a healthy one - which is how the queue stayed empty for ~30 rounds with nobody able to
        # say so from this page. Depth, throughput and drain are now printed, including "queue empty" as its own
        # statement rather than silence.
        try:
            from .research_readout import block as _research_readout_block

            body = body.replace("</body>", _research_readout_block(service.paths.ledger) + "</body>", 1)
        except Exception as error:  # noqa: BLE001 - a readout is not worth a 500
            quiet.note("ops@research-readout", error)
        return HTMLResponse(body)

    @router.get("/trials", response_class=HTMLResponse)
    def trials_view(limit: int = Query(50, ge=1, le=200), dir: str = Query("", max_length=24),
                    scope: str = Query("", max_length=20),
                    condition: str = Query("", max_length=80),
                    q: str = Query("", max_length=120)) -> Any:
        """Who is developing what right now. Coverage is by company name, and the page says so first.

        Round 80: `q` is accepted because every action link this site emitted used it. Without it the filter was dropped
        and the reader landed on the whole list, believing they had searched.
        """
        def render_trials() -> str:
            try:
                return trials_page(limit, dir, q, scope, condition)
            except Exception as error:  # noqa: BLE001 - PHASE III round 49: broken reference DB must not be a JSON 500
                quiet.note("render@trials", error)
                return layout(title="在研试验读不出来 · MedRadar", active="trials",
                              body=('<h1>在研试验读不出来</h1>'
                                    f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                    f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                    '<p class="small muted"><a href="/">← 回到首页</a></p>'))

        return HTMLResponse(cached(f"trials:{limit}:{dir}:{q}:{scope}:{condition}", PAGE_TTL, render_trials))

    @router.get("/lineage", response_class=HTMLResponse)
    def lineage_view(q: str = Query("", max_length=12)) -> Any:
        """Which clearance claims which earlier one. A regulatory claim of continuity, not ownership."""
        return HTMLResponse(cached(f"lineage:{q}", PAGE_TTL, lambda: lineage_page(q)))

    # Founder directive 002, deliverable 5: the intelligence desk. `intelligence.py` already held the editorial
    # vocabulary (ARCHIVE/CANDIDATE/INTELLIGENCE, FIRST_DISCOVERED_HISTORICAL) and fed `/radar`; what was missing was
    # a reader-facing page that answers 「发生了什么、影响谁、依据在哪、哪些还不知道」 without a query.
    # Round 359, founder directive: 先把第一份报纸印出来. /daily is the newest brief, /daily/<date> any day we kept.
    @router.get("/static/app.css")
    def app_stylesheet() -> Any:
        """The one stylesheet, cacheable for a year because the URL carries the content digest."""
        from fastapi.responses import Response

        return Response(content=CSS.encode("utf-8"), media_type="text/css; charset=utf-8",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @router.get("/voices", response_class=HTMLResponse)
    def voices_index_view() -> Any:
        """MedRadar Voices: what the industry's builders are thinking (founder directive 004)."""
        from . import voices as _voices

        def render() -> str:
            return _voices.index()

        return HTMLResponse(cached("voices:index", PAGE_TTL, render))

    @router.get("/voices/{date}", response_class=HTMLResponse)
    def voices_day_view(date: str) -> Any:
        """One collection of MedRadar Voices."""
        from . import voices as _voices

        def render() -> str:
            payload = _voices.load(date)
            return _voices.page(date, payload, dates=_voices.available_dates())

        return HTMLResponse(cached(f"voices:{date}", PAGE_TTL, render))

    @router.get("/api/radar/my-radar/history")
    def my_radar_history_view(days: int = Query(7, ge=1, le=30), end: str = Query("", max_length=10)) -> Any:
        """Read-only compact history for the browser-local My Radar filters (no preferences accepted)."""
        from fastapi.responses import JSONResponse
        from . import my_radar as _my_radar

        n = 30 if int(days) >= 30 else 7
        return JSONResponse(_my_radar.build_history_payload(days=n, end=end.strip() or None),
                            headers={"Cache-Control": "public, max-age=300"})

    @router.get("/daily", response_class=HTMLResponse)
    def daily_index_view() -> Any:
        """The newest day of the brief, plus every date on disk."""
        from . import daily as _daily

        stamp = _daily_brief_stamp()
        return HTMLResponse(cached(f"daily:index:{stamp}", DAILY_PAGE_TTL, lambda: _daily.index()))

    @router.get("/daily/window", response_class=HTMLResponse)
    def daily_window_view(days: int = Query(7)) -> Any:
        """PHASE II: 近 7 / 30 天聚合视图（合并区间内各日简报，按日期与重要性排列）。"""
        from . import daily as _daily

        clean = 30 if int(days or 7) == 30 else 7
        stamp = _daily_brief_stamp()
        return HTMLResponse(cached(f"daily:window:{clean}:{stamp}", DAILY_PAGE_TTL, lambda: _daily.window_page(clean)))

    @router.get("/daily/{date}", response_class=HTMLResponse)
    def daily_date_view(date: str, only: str = Query("", max_length=16)) -> Any:
        """One dated brief. A day we never collected says so instead of printing an empty industry."""
        from . import daily as _daily

        def render() -> str:
            dates = _daily.available_dates()
            payload = _daily.load(date)
            if payload is None and date == "latest":
                return _daily.index()
            return _daily.page(date, payload, dates=dates, only=only if only in ("important", "new") else "")

        stamp = _daily_brief_stamp(date)
        return HTMLResponse(cached(f"daily:{date}:{only}:{stamp}", DAILY_PAGE_TTL, render))

    @router.get("/intel", response_class=HTMLResponse)
    def intel_index_view() -> Any:
        """Every event record we hold, with what each one actually claims."""
        from . import intel as _intel

        def render() -> str:
            events, generated = _intel.load_events()
            return _intel.index_page(events, generated_at=generated)

        return HTMLResponse(cached("intel:index", PAGE_TTL, render))

    @router.get("/intel/{event_id}", response_class=HTMLResponse)
    def intel_event_view(event_id: str) -> Any:
        """One event as a report: facts with their status, entities read from the register, judgements marked."""
        from . import intel as _intel

        def render() -> str:
            events, _ = _intel.load_events()
            chosen = next((e for e in events if str(e.get("id")) == event_id), None)
            if chosen is None:
                ledger_event = _intel.ledger_event(service.paths.ledger, event_id)
                if ledger_event is not None:
                    from . import research_pages as _rp
                    research_href = (f"/research/{event_id}"
                                     if _rp.report(service.paths.ledger, event_id) is not None else "")
                    observation = _intel.ledger_event_observation(service.paths.ledger, ledger_event)
                    return _intel.ledger_event_page(ledger_event, research_href=research_href, observation=observation)
                return _intel.index_page(events, generated_at="", )
            store = None
            try:
                store = _intel._store()
            except Exception:  # noqa: BLE001 - the page has an honest block for "no register"
                store = None
            try:
                from . import research_pages as _rp
                research_href = (f"/research/{event_id}"
                                 if _rp.report(service.paths.ledger, event_id) is not None else "")
                return _intel.event_page(chosen, store=store, research_href=research_href)
            finally:
                if store is not None:
                    try:
                        store.close()
                    except Exception:  # noqa: BLE001
                        pass

        return HTMLResponse(cached(f"intel:event:{event_id}", PAGE_TTL, render))

    @router.get("/preprints", response_class=HTMLResponse)
    def preprints_page(limit: int = Query(50, ge=1, le=200), q: str = Query("", max_length=120)) -> Any:
        """The bodyless records, listed. One page, one question: what do we know and cannot read?"""

        from .preprint_meta import payload as bodyless_payload, slice_rows

        # Round 57, measured: the rendered HTML was cached for 300 s under a key that ignored the data, so after a nightly run the page kept
        # serving the previous scan — `351 条` while the file already held `357`, and `preprints_audit` duly reported a mismatch that was really a
        # stale render. The scan has a generation (`scanned_at`); putting it in the key means new data renders immediately and an unchanged scan
        # still costs nothing.
        generation = int((bodyless_payload() or {}).get("scanned_at") or 0)

        def render() -> str:
            # One scan, cached in one file, shared with /download?kind=preprints: scanning 11,399 sidecars takes
            # 5.98 s (measured 2026-11-29), and the export used to pay it on every request while the page paid
            # it once. See preprint_meta.payload - the cache stores the unlimited scan and the page slices it.
            full = bodyless_payload()
            needle = q.strip().lower()
            if needle:
                rows = full.get("rows") or []
                rows = [r for r in rows if needle in " ".join(str(r.get(k) or "") for k in ("title", "doi", "pmid", "pmcid", "url", "source", "id")).lower()]
                full = dict(full); full["rows"] = rows
            payload = slice_rows(full, limit)
            return _bodyless_page(payload, all_rows=full.get("rows") or [])

        if q.strip():
            return HTMLResponse(cached(f"preprints:{limit}:{q.strip()}:{generation}", PAGE_TTL, render))
        return HTMLResponse(cached(f"preprints:{limit}:{generation}", PAGE_TTL, render))

    def _snapshot() -> Mapping[str, Any]:
        path = Path(str(getattr(service.paths, "root", ""))) / "map_page.json"
        if not path.is_file():
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            quiet.note("_snapshot@3776", error)
            return {}
        return payload if isinstance(payload, Mapping) else {}

    @router.get("/topic", response_class=HTMLResponse)
    def topic_view(id: str | None = Query(None, max_length=80)) -> Any:
        if not id:
            return HTMLResponse(layout(
                title="科技地图 · MedRadar",
                body=('<h1>主题</h1><p class="lede">这一页要一个主题 id 才能打开。'
                      '主题是科技地图上的一个技术方向，每个方向挂着「哪家公司在做、出处是什么」。</p>'
                      '<p>去 <a href="/map">科技地图</a> 挑一个方向——那里每一条都能点进来看出处；'
                      '也可以直接在地址栏补成 <code>/topic?id=主题id</code>。</p>'
                      '<p class="small muted">原来这里只写「缺少主题 id」，等于让人自己去猜。</p>'),
                     active="map"))

        def render() -> str:
            payload = _snapshot()
            topic = next((t for t in (payload.get("topics") or [])
                          if str(t.get("topic_id")) == id), None)
            literature: dict[str, Any] = {}
            store = _store()
            if topic is not None and store is not None:
                try:
                    from .papers_index import distinctive_terms, papers_for_tokens, tokens

                    # The topic's own words, filtered for distinctiveness exactly like the device page
                    # does: a word shared by thousands of papers points at nothing.
                    words = tokens(" ".join([str(topic.get("label_en") or ""),
                                             str(topic.get("description") or "")]))
                    kept, _dropped = distinctive_terms(store, words)
                    found = papers_for_tokens(store, kept[:8], limit=5) or {}
                    recent = [dict(item) for item in (found.get("recent") or [])]
                    from .paper_passes import dates_for

                    dates = dates_for(store, [str(item.get("paper_id") or "") for item in recent])
                    for item in recent:
                        item.setdefault("published_at", dates.get(str(item.get("paper_id") or ""), ""))
                    # The heading promises "最近发表的" and the index returns matches by mention count.
                    # Measured: the table read 2026-11-18, 2026-05-10, 2026-08-01 under a heading that
                    # said newest first. Sort the claim to match the word.
                    recent.sort(key=lambda item: str(item.get("published_at") or ""), reverse=True)
                    literature = {"terms": kept[:8], "papers": recent}
                except Exception as error:  # noqa: BLE001 - no literature is a stated gap, not a failure
                    quiet.note("render@3814", error)
                    literature = {}
                finally:
                    store.close()
            elif store is not None:
                store.close()
            return topic_page(payload=payload, topic_id=id, data=literature)

        return HTMLResponse(cached(f"topic:{id}", PAGE_TTL, render))

    @router.get("/person", response_class=HTMLResponse)
    def person_view(q: str | None = Query(None, max_length=120)) -> Any:
        if not q:
            return HTMLResponse(layout(
                title="专家 · MedRadar",
                body='<h1>缺少专家姓名</h1><p class="muted small">从公司的负责人列表点进来，'
                     '或者直接带上名字：<code>/person?q=姓名</code>。</p>'
                     '<p><a href="/">← 查询</a></p>', active="person"))

        def render() -> str:
            from . import phases as _phases

            with _phases.phase("store"):
                store = _store()
            if store is None:
                return layout(title="设备库不存在 · MedRadar",
                              body=gap_note("device_not_in_udi_register"), active="person")
            try:
                data = _person_data(store, q)
            except Exception as error:  # noqa: BLE001 - a page must render something
                quiet.note("person_view", error)
                data = {"name": q, "trials": [], "gap": "officials_table_unreadable"}
            return person_page(data)

        return HTMLResponse(render())

    @router.get("/company", response_class=HTMLResponse)
    def company_view(q: str | None = Query(None, max_length=120),
                     alias: str = Query("", max_length=40),
                     duns: str = Query("", max_length=20)) -> Any:
        if not q:
            return HTMLResponse(layout(
                title="公司 · MedRadar",
                body='<h1>缺少公司名</h1><p><a href="/">← 查询</a></p>', active="company"))

        # Round 65, measured on the assignment's three companies: 「美敦力」「强生」「波士顿科学」 all answered "没有找到" on /company while the alias
        # table held all three mappings - the page printed "试试：Medtronic" and waited for a second click. `/search` resolved aliases since round
        # 192; this route did not. Resolving here is the difference between "we have never heard of Medtronic" and the company page.
        # Round 66: a group name goes straight to the group hub. `/group` as its own route did not register on the live app (measured: 404 while
        # `/company`, defined nine lines below in the same function, answered 200 - never explained), and the honest fix is the better UX anyway:
        # the reader types 「强生」 into the company box, so that box should answer with the group instead of the smallest of its twenty legal names.
        from . import groups as _groups

        if _groups.by_key(q) is not None:
            def render_group() -> str:
                store = _store()
                if store is None:
                    return layout(title="设备库不存在 · MedRadar", body=gap_note("device_not_in_udi_register"),
                                  active="company")
                try:
                    data = _groups.summary(store, _groups.by_key(q))
                except Exception as error:  # noqa: BLE001 - a hub must not 500: say what failed and with which store
                    quiet.note("render@group", error)
                    return layout(title="集团页读不出来 · MedRadar", active="company",
                                  body=(f'<h1>集团页读不出来</h1>'
                                        f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                        f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                        '<p class="small muted"><a href="/">← 回到查询</a></p>'))
                finally:
                    store.close()
                return group_page(data=data)

            return HTMLResponse(cached(f"group:{q}", PAGE_TTL, render_group))

        alias_from = ""
        from .aliases import lookup as _alias_lookup

        hits = _alias_lookup(q)
        if hits and _alias_rewrite_allowed(q, str(hits[0].get("matched_by") or "")):
            _target = str(hits[0].get("search_as") or q)
            if _target and _target.lower() != str(q).lower():
                alias_from = str(q)
                q = _target

        def render() -> str:
            from . import phases as _phases

            with _phases.phase("store"):
                store = _store()
            if store is None:
                return layout(title="设备库不存在 · MedRadar",
                              body=gap_note("device_not_in_udi_register"), active="company")
            try:
                data = _company_data(store, q, snapshot=_snapshot(), duns=duns)
                if not data.get("found") and data.get("lookup_error"):
                    # PHASE III round 48: simulated sqlite OperationalError on udi_company used to fall through to
                    # 「没有这家公司」 with HTTP 200. Say what failed (type + first 120 chars), like the group route.
                    return layout(title="公司页读不出来 · MedRadar", active="company",
                                  body=('<h1>公司页读不出来</h1>'
                                        f'<p class="lede">读库失败：<code>{esc(str(data["lookup_error"]))}</code></p>'
                                        f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                        '<p class="small muted"><a href="/">← 回到查询</a></p>'))
                if alias_from:
                    data["alias_from"] = alias_from
                # Round 622. The 未找到 branch needs the ledger to say 「this register has not got it, but the
                # brief mentioned it」. The path is resolved here and underscored because it is plumbing, not a
                # fact about the company; `company_page` reads it and nothing else does.
                try:
                    from .paths import radar_paths

                    data["_ledger"] = radar_paths().ledger
                except Exception as error:  # noqa: BLE001 - the sentence is optional, the page is not
                    quiet.note("render@3861", error)
                # The rising term of the field this company registers most in, from the materialised table.
                try:
                    from .paper_passes import field_trends

                    primary = str(data.get("primary_specialty") or "")
                    data["field_trend"] = (field_trends(store).get(primary) or {}) if primary else {}
                except Exception as error:  # noqa: BLE001 - one line fewer
                    quiet.note("render@3844", error)
                    data["field_trend"] = {}
                # Where it sits inside its own product codes, from the leader table.
                try:
                    from .code_leaders import ranks_for_company

                    data["code_ranks"] = ranks_for_company(
                        store, str(data.get("company_name") or q),
                        list(data.get("product_codes") or [])[:400])
                except Exception as error:  # noqa: BLE001 - one block fewer
                    quiet.note("render@3853", error)
                    data["code_ranks"] = {}
                # A miss used to end at "company_not_in_register" while the register held MEDTRONIC under
                # a longer legal name. Same net as /device, cheaper to build: 12,392 names in 1.5 s, primed
                # during warm-up.
                suggestions: list[str] = []
                if not data.get("found"):
                    try:
                        from .suggestions import suggest_companies

                        suggestions = suggest_companies(store, q)
                    except Exception as error:  # noqa: BLE001 - one block fewer
                        quiet.note("render@3864", error)
                        suggestions = []
            finally:
                store.close()
            page = company_page(data=data, suggestions=suggestions, alias_from=alias_from)
            try:
                from .flagship_pages import inject_flagship_search_suggestions
                page = inject_flagship_search_suggestions(page, alias_from or str(q or ""))
            except Exception:
                pass
            if alias:
                # Round 192: the reader typed a Chinese name and the search box translated it; say so, because a page that silently
                # answers a different word than the one typed is how people conclude the site is broken.
                page = page.replace("<h1>", _alias_note(alias, str(q or "")) + "<h1>", 1)
            return page

        return HTMLResponse(cached(f"company:{q}:{alias}:{alias_from}", PAGE_TTL, render))

    @router.get("/compare", response_class=HTMLResponse)
    def compare_view(q: list[str] | None = Query(None)) -> Any:
        raw = [str(value) for value in (q or []) if str(value).strip()]
        if not raw:
            return HTMLResponse(layout(
                title="公司对比 · MedRadar",
                body=('<h1>公司对比</h1>'
                      '<p class="lede">用逗号分隔两到四家公司，例如 '
                      '<a href="/compare?q=Medtronic,Bauerfeind">Medtronic,Bauerfeind</a>。</p>'
                      '<p class="small muted">不知道写哪个名字？<a href="/areas">技术领域</a>里每个领域列着该领域设备最多的公司，'
                      '点公司名进档案、档案页右上有「与其他公司对比」。名字照注册表的写法最稳，'
                      '写法不同会被当成两家——这一点对比页自己也会标出来。</p>'
                      '<form class="search" method="get" action="/compare">'
                      '<input type="search" name="q" placeholder="公司A, 公司B" aria-label="对比">'
                      '<button type="submit">对比</button></form>'),
                active="company"))
        key = "|".join(raw)

        def render() -> str:
            store = _store()
            if store is None:
                return layout(title="设备库不存在 · MedRadar",
                              body=gap_note("device_not_in_udi_register"), active="company")
            snapshot = _snapshot()
            field_recency: dict[str, Any] = {}
            try:
                from . import phases as _phases

                with _phases.phase("names"):
                    names = _compare_names(store, raw, snapshot)
                    names, substitutions = _resolve_compare_names(store, names, snapshot)
                    # Round 289. A group name must reach the group branch **as typed**. The alias table
                    # resolves 强生 to "Johnson", which then matched JOHNSON & JOHNSON SURGICAL VISION - a
                    # 3-device subsidiary - so `/compare?q=美敦力,强生,波士顿科学` produced an empty page. That is
                    # the round-66 mis-landing, reintroduced here by resolving before looking: reverse the
                    # substitution for any name that is a group's alias.
                    from . import groups as _cmp_groups
                    from .aliases import lookup as _cmp_lookup

                    _group_english: dict[str, str] = {}
                    for _g in _cmp_groups.GROUPS:
                        try:
                            for _hit in _cmp_lookup(_g.key):
                                if _hit.get("search_as"):
                                    _group_english[str(_hit["search_as"]).lower()] = _g.key
                        except Exception:  # noqa: BLE001 - one alias fewer, never a broken comparison
                            continue
                    names = [_group_english.get(str(name).strip().lower(), name) for name in names]
                    for _english in _group_english:
                        for _key in [k for k in substitutions if str(k).lower() == _english]:
                            substitutions.pop(_key, None)
                data = []
                for position, name in enumerate(names):
                    # Round 289. The phase name travels in the `X-Render-Phases` header, and HTTP headers are
                    # latin-1 - a Chinese group name raised UnicodeEncodeError and turned the page into a 500.
                    # A position is all this label needs to be.
                    with _phases.phase(f"company:{position}"):
                        # A group name compares on the group's basis: the union of its legal entities. Without
                        # this branch `by_key` was never consulted and the column said "not found", which is
                        # what `/compare?q=美敦力,强生` did. Papers are left out - there is no defined
                        # group-level paper basis, and 0 would say "no research" about companies with
                        # thousands.
                        from . import groups as _cmp_groups_mod

                        _cmp_group = _cmp_groups_mod.by_key(str(name))
                        if _cmp_group is not None:
                            try:
                                _joined = _cmp_groups_mod.summary(store, _cmp_group)
                            except Exception as error:  # noqa: BLE001 - page-level DB read failure: say so, never 500 or a zero column
                                quiet.note("render@compare", error)
                                return layout(title="公司对比读不出来 · MedRadar", active="company",
                                              body=('<h1>公司对比读不出来</h1>'
                                                    f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                                    f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                                    '<p class="small muted"><a href="/compare">← 回到对比</a></p>'))
                            data.append({
                                "found": True,
                                "company_name": f"{_cmp_group.label}（{len(_joined['entities'])} 个法人）",
                                "query": str(name),
                                "devices": _joined["devices"],
                                "clearances": _joined["clearances"],
                                "failures": _joined["failures"]["total"],
                                "trials": _joined["studies"],
                                "patents": _joined["patents"]["held"],
                                "papers": None,
                                # Round 332. The group branch counts on the union of its legal entities; the
                                # entity branch counts one row of the register. A verdict cannot score across
                                # those two, so each column says which it is and `_compare_verdict` reads it.
                                "level": "group",
                                # Round 290: the export cannot see that this count came from the
                                # 980-patent sample unless the row says so, and a downloaded file that
                                # says 178 without saying "of 980" is read as a census.
                                "patents_coverage": "sample",
                                # a zero clearance count keeps its existing explanation when the group sits
                                # outside the harvested slice
                                "clearances_unlinked": _joined["clearances"] == 0,
                                "group": _cmp_group,
                                "group_entities": len(_joined["entities"]),
                            })
                            continue
                        data.append(_company_data(store, name, snapshot=snapshot))
                        data[-1]["level"] = "entity"
                        if not data[-1].get("found") and data[-1].get("lookup_error"):
                            # PHASE III round 48: a broken reference store made /compare print 「没有可比的公司」.
                            return layout(title="公司对比读不出来 · MedRadar", active="company",
                                          body=('<h1>公司对比读不出来</h1>'
                                                f'<p class="lede">读库失败：<code>{esc(str(data[-1]["lookup_error"]))}</code></p>'
                                                f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                                '<p class="small muted"><a href="/compare">← 回到对比</a></p>'))
                # Round 332. **Every column states which basis it was counted on.** Measured on the deployed
                # service: `/compare?q=Medtronic,Abbott` printed 「美敦力（14 个法人）98,258 对 ABBOTT 14（7018.4
                # 倍）」 - one column resolved to the group and the other to a single legal entity, and the
                # verdict scored that as a win. `_compare_verdict` now refuses to rank columns counted on
                # different bases, and it needs this field to see that they were.
                # A typed name that matched nothing is where a suggestion belongs: the page already says it
                # did not take part, and every other column is still there to keep. Measured 2026-11-28:
                # "Medtronic,Strykr" silently compared one company.
                try:
                    from .suggestions import suggest_companies

                    for item in data:
                        if not item.get("found"):
                            item["suggestions"] = suggest_companies(store, item.get("query") or "")
                except Exception as error:  # noqa: BLE001 - no suggestions is one line fewer
                    quiet.note("render@3907", error)
                    pass
                # The literature-activity column needs the per-field recency map; 5 ms, computed here
                # rather than inside the page so the page stays a pure function of its data.
                from .paper_passes import recency_by_specialty

                field_recency = recency_by_specialty(store)
            finally:
                store.close()
            with _phases.phase("page"):
                return compare_page(companies=data, substitutions=substitutions,
                                    data_recency=field_recency)

        # Round 21: `ContextVar` does not travel back from the endpoint task to the middleware, so the phases are read here, in the same
        # context that recorded them, and attached to this response. Serving from the page cache records nothing and adds no header.
        from . import phases as _phases

        _phases.start()
        body = cached(f"compare:{key}", PAGE_TTL, render)
        response = HTMLResponse(body)
        detail = _phases.header()
        if detail:
            response.headers["X-Render-Phases"] = detail
        return response

    @router.get("/download")
    def download(q: str = Query("", max_length=240),
                 name: str = Query("", max_length=120),
                 kind: str = Query("device",
                          pattern="^(device|compare|areas|area|area_failures|company|papers|recent|map|paper|preprints|trials|lineage)$"),
                 format: str = Query("md", pattern="^(md|csv|json)$"),
                 dir: str = Query("", max_length=24),
                 sort: str = Query("devices",
                          pattern="^(devices|papers|pending|companies|recent|trend)$")) -> Any:
        """One dossier, one comparison, the whole field map, or one specialty - as a file.

        A reader who has to send the answer onward was previously limited to a screenshot, which
        carries no source and cannot be checked. The exporters live in export.py and follow the same
        rules as the pages: every section names its source, every absence carries its reason code,
        and a weaker match keeps its label. /areas and /area were view-only until audit 02 listed
        them; the caveats travel with them for the same reason.
        """
        from fastapi.responses import Response

        from . import export as export_mod

        def _with_count(body_text: str, rows: int) -> str:
            """Round 102: a markdown export had no countable claim at all - the CSV and JSON carried a row count in a header,
            the .md carried prose. A recipient could not check it and neither could a tool, which made it the one surface
            audit 29 listed as never covered. An HTML comment is invisible in the rendered document and exact in the file.
            """
            if format != "md":
                return body_text
            return body_text.rstrip("\n") + f"\n\n<!-- medradar-count: {int(rows)} -->\n"

        if kind in {"device", "compare", "company"} and not q:
            # Round 178: this answered 400 with a generic 「没有数据」 note. It is not a data gap, it is a missing parameter - and a
            # reader who guessed the URL deserves to be told how the route is called, not that the archive is empty.
            return HTMLResponse(layout(
                title="导出需要指向一份内容 · MedRadar",
                body=('<h1>导出</h1><p class="lede">导出不是整库下载，而是把某一页的内容原样取成文件。'
                      '所以要告诉它取哪一份：<code>kind</code> 决定内容，<code>q</code> 或 <code>name</code> 决定对象。</p>'
                      '<ul class="small">'
                      '<li><code>/download?kind=device&amp;q=K213506&amp;format=csv</code> —— 一台器械</li>'
                      '<li><code>/download?kind=company&amp;q=Medtronic&amp;format=json</code> —— 一家公司</li>'
                      '<li><code>/download?kind=compare&amp;q=Medtronic,Zimmer&amp;format=md</code> —— 对比</li>'
                      '<li><code>/download?kind=trials&amp;format=json</code> —— 全部在研试验（约 1.3 MB）</li>'
                      '<li><code>/download?kind=preprints&amp;format=json</code> —— 全部论文索引（约 0.6 MB）</li>'
                      '<li><code>/download?kind=map&amp;format=csv</code> —— 科技地图</li>'
                      '</ul>'
                      '<p><a href="/">回设备查询</a> · <a href="/preprints">论文索引</a> · '
                      '<a href="/trials">在研试验</a></p>'
                      '<p class="small muted">这里原来只回一句「没有数据」并带 400——把「你没给对象」说成了「库里没有」。</p>'),
                active="device"), status_code=400)
        if kind in {"area", "papers"} and not name:
            return HTMLResponse(layout(
                title="导出需要指向一个技术领域 · MedRadar",
                body=('<h1>导出</h1><p class="lede">这一类按技术领域取，需要 <code>name</code>——'
                      '名字照 <a href="/areas">技术领域</a> 列表里的写法。</p>'
                      '<p><code>/download?kind=area&amp;name=Orthopedic&amp;format=csv</code></p>'
                      '<p class="small muted">这里原来也回「没有数据」，把缺参数写成了缺数据。</p>'),
                active="areas"), status_code=400)

        store = _store()
        if store is None:
            return HTMLResponse(layout(title="设备库不存在 · MedRadar",
                                       body=gap_note("device_not_in_udi_register"),
                                       active="device"), status_code=503)
        try:
            # PHASE III round 52: with a malformed reference file the compare exporter still emitted a 200 CSV with
            # ONLY the header row — an artefact that travels and says the companies have no data. Probe first and
            # refuse with 503 + a named error instead of producing an empty-looking download.
            store.conn.execute("SELECT 1 FROM udi_device LIMIT 1").fetchone()
        except Exception as error:  # noqa: BLE001 - exporter must fail loudly, never emit header-only
            quiet.note("download@db", error)
            store.close()
            return HTMLResponse(layout(title="导出失败 · MedRadar", active="device",
                                       body=('<h1>导出失败：读库失败</h1>'
                                             f'<p class="lede"><code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                             f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                             '<p class="small muted">没有生成文件——请稍后重试；若持续出现请报告这条错误。</p>'
                                             '<p class="small muted"><a href="/">← 回到首页</a></p>')), status_code=503)
        # Counts the export knows about its own payload; the shared Response turns them into headers so a checker can
        # compare them with the page's <meta> instead of parsing prose (round 44).
        _rows_header: dict[str, str] = {}
        try:
            if kind == "trials":
                from .watermark import utc_today
                from .trial_buckets import BUCKETS as _BUCKETS, buckets_for as _buckets_for

                # Round 39: the export follows the view. A filtered page whose file drops the filter is the same defect
                # as a truncated list labelled as the set.
                scope = str(dir or "").strip()
                if scope and scope not in _BUCKETS:
                    scope = ""
                rows = [dict(zip(("nct_id", "lead_sponsor", "title", "status", "phase", "start_date",
                                  "completion_date", "enrollment", "interventions", "countries"), row))
                        for row in store.conn.execute(
                            "SELECT nct_id, lead_sponsor, title, status, phase, start_date, completion_date,"
                            " enrollment, interventions, countries FROM trial"
                            " ORDER BY COALESCE(start_date, '') DESC")]
                if scope:
                    # Match the view exactly: the page shows trials that are still recruiting or running, so a scoped
                    # file that silently included completed ones would not be the thing the reader clicked from
                    # (measured 2026-11-30: view said 33, file held 176).
                    rows = [row for row in rows
                            if str(row.get("status") or "") in ("RECRUITING", "ACTIVE_NOT_RECRUITING")
                            and scope in _buckets_for(str(row.get("interventions") or ""))]
                # Round 189: the page now collapses a study to one row, so the file has to do the same - `population match` went red the
                # moment they disagreed, which is exactly what it is for (「同一个标签下两个人群」). Dedupe by study id here too, and keep
                # the first occurrence rather than inventing a merge.
                if rows:
                    seen_ids: set[str] = set()
                    kept = []
                    for row in rows:
                        key = str(row.get("nct_id") or "")
                        if key and key in seen_ids:
                            continue
                        if key:
                            seen_ids.add(key)
                        kept.append(row)
                    rows = kept
                names = store.conn.execute(
                    "SELECT COUNT(DISTINCT query_key) FROM trial").fetchone()[0] or 0
                body_text = export_mod.trials_any(rows, format, searched_names=int(names), total=len(rows),
                                                  scope=scope)
                body_text = _with_count(body_text, len(rows))
                return Response(
                    content=body_text.encode("utf-8"),
                    media_type={"md": "text/markdown; charset=utf-8",
                                "csv": "text/csv; charset=utf-8",
                                "json": "application/json; charset=utf-8"}.get(format, "text/plain"),
                    headers={"X-Medradar-Rows": str(len(rows)), "X-Medradar-Kind": "trials", "Content-Disposition":
                             f'attachment; filename="medradar-trials-{utc_today()}.{format}"',
                             # Machine-readable, so a checker compares two numbers instead of parsing a CSV or a
                             # sentence. Same contract as the page's <meta name="medradar-count">.
                             "X-Medradar-Rows": str(len(rows)),
                             # HTTP header values are latin-1: a Chinese direction name in a header raised
                             # UnicodeEncodeError and turned every scoped export into a 500 (measured 2026-11-30).
                             "X-Medradar-Scope": _header_safe(scope) if scope else "all"})
            if kind == "lineage":
                import json as _json

                from .paper_abstract import default_radar_dir
                from .watermark import utc_today

                path = Path(default_radar_dir()) / "k510_lineage.json"
                try:
                    data = _json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return HTMLResponse(layout(title="血缘还没有生成 · MedRadar",
                                               body=gap_note("lineage_not_built"),
                                               active="sources"), status_code=503)
                body_text = export_mod.lineage_any(data.get("edges") or {}, format,
                                                   stats=data.get("stats") or {})
                body_text = _with_count(body_text, len(data.get("edges") or {}))
                return Response(
                    content=body_text.encode("utf-8"),
                    media_type={"md": "text/markdown; charset=utf-8",
                                "csv": "text/csv; charset=utf-8",
                                "json": "application/json; charset=utf-8"}.get(format, "text/plain"),
                    headers={"X-Medradar-Rows": str(len(data.get("edges") or {})), "X-Medradar-Kind": "lineage", "Content-Disposition":
                             f'attachment; filename="medradar-lineage-{utc_today()}.{format}"'})
            if kind == "preprints":
                from .watermark import utc_today
                # Scanned without a cap: an export that listed only the page's first 20 would be a fragment
                # labelled as the set.
                from .preprint_meta import payload as bodyless_payload

                # The shared cache: one 6-second scan a day, not one per export (and not a second one behind the
                # page's). `payload` also carries the deployment default for the corpus directory, which an
                # empty MEDRADAR_PAPERS silently broke in round 176.
                payload = bodyless_payload()
                body_text = export_mod.preprints_any(payload, format)
                body_text = _with_count(body_text, len(payload.get("rows") or []))
                return Response(
                    content=body_text.encode("utf-8"),
                    media_type={"md": "text/markdown; charset=utf-8",
                                "csv": "text/csv; charset=utf-8",
                                "json": "application/json; charset=utf-8"}.get(format, "text/plain"),
                    headers={"X-Medradar-Rows": str(len(payload.get("rows") or [])), "X-Medradar-Kind": "preprints", "Content-Disposition":
                             f'attachment; filename="medradar-bodyless-{utc_today()}.{format}"'})
            if kind == "paper":
                # The paper page's own data path, so the file cannot say more than the page does.
                from .papers_index import brands_for_terms, distinctive_terms, paper_record, paper_terms

                if not q:
                    return HTMLResponse(layout(title="缺少论文编号 · MedRadar",
                                               body=gap_note("no_data"), active="device"),
                                        status_code=400)
                record = paper_record(store, q)
                if record is None:
                    return HTMLResponse(layout(
                        title="没有这篇论文 · MedRadar",
                        body=gap_note("paper_not_in_index"), active="device"), status_code=404)
                try:
                    raw_terms = paper_terms(store, q, limit=120)
                except Exception as error:  # noqa: BLE001 - the reason travels in the file
                    quiet.note("download@3978", error)
                    raw_terms = []
                kept, _generic = distinctive_terms(store, [t["term"] for t in raw_terms])
                # The same second filter the page applies: drop words that appear across 10+ fields. Skipping it made
                # the file say 23 where the page said 10 - two populations under one label (measured 2026-11-30).
                try:
                    from .papers_index import is_generic, term_field_spread

                    _spread = term_field_spread(store)
                    kept = [term for term in kept if not is_generic(str(term), _spread)]
                except Exception as error:  # noqa: BLE001 - the file then carries the wider list, and its headers say
                    quiet.note("download@paper_spread", error)
                try:
                    brands = brands_for_terms(store, kept, limit=30)
                except Exception as error:  # noqa: BLE001
                    quiet.note("download@3984", error)
                    brands = []
                # Round 42: the query caps at 120 terms, so the file needs the index's own count to say what it left out.
                try:
                    term_total = int(store.conn.execute(
                        "SELECT COUNT(*) FROM paper_term WHERE paper_id = ?", (q,)).fetchone()[0] or 0)
                except Exception as error:  # noqa: BLE001 - unknown total means no note, not a failed export
                    quiet.note("download@paper_total", error)
                    term_total = 0
                body_text = export_mod.paper_any(record, raw_terms, brands, q, format, term_total=term_total)
                body_text = _with_count(body_text, 1)
                return Response(
                    content=body_text.encode("utf-8"),
                    media_type={"md": "text/markdown; charset=utf-8",
                                "csv": "text/csv; charset=utf-8",
                                "json": "application/json; charset=utf-8"}.get(format, "text/plain"),
                    headers={"X-Medradar-Rows": str(1), "X-Medradar-Kind": "paper", "Content-Disposition":
                             f'attachment; filename="medradar-paper-{q}.{format}"',
                             # Two populations live in one file: the page shows the distinctive terms, the file also
                             # carries every indexed term. Both are reported, separately and under names that say which
                             # (measured: the page said 10, the file said 120/1280, and both called it 「术语」).
                             "X-Medradar-Distinctive-Shown": str(len(kept)),
                             "X-Medradar-Distinctive-Total": str(len(kept)),
                             "X-Medradar-Raw-Terms-Shown": str(len(raw_terms)),
                             "X-Medradar-Raw-Terms-Total": str(int(term_total or 0))})
            if kind == "map":
                from .watermark import utc_today
                # The map reads a snapshot, not tables: same file the page uses, so the export cannot disagree
                # with the page it came from (audit 17's rule about one number, one source).
                snapshot = Path(str(getattr(service.paths, "root", ""))) / "map_page.json"
                if not snapshot.is_file():
                    return HTMLResponse(layout(
                        title="科技地图还没有生成 · MedRadar",
                        body=gap_note("technology_map_unavailable"),
                        active="map"), status_code=503)
                try:
                    payload = json.loads(snapshot.read_text(encoding="utf-8"))
                except (OSError, ValueError) as error:
                    return HTMLResponse(layout(
                        title="科技地图快照读取失败 · MedRadar",
                        body=gap_note("technology_map_unavailable",
                                      extra=f'<span class="small muted">{esc(str(error)[:200])}</span>'),
                        active="map"), status_code=503)
                body_text = export_mod.map_any(payload if isinstance(payload, Mapping) else {}, format)
                body_text = _with_count(body_text, len((payload or {}).get("topics") or []))
                return Response(
                    content=body_text.encode("utf-8"),
                    media_type={"md": "text/markdown; charset=utf-8",
                                "csv": "text/csv; charset=utf-8",
                                "json": "application/json; charset=utf-8"}.get(format, "text/plain"),
                    headers={"X-Medradar-Rows": str(len((payload or {}).get("topics") or [])), "X-Medradar-Kind": "map", "Content-Disposition":
                             f'attachment; filename="medradar-map-{utc_today()}.{format}"'})
            if kind == "areas":
                from .specialty import read as read_specialties

                data = read_specialties(store)
                items = data.get("items") or []
                # One recency computation, not two: the first version called recency_by_specialty twice in
                # this branch, once for the page data and once for the export.
                try:
                    from .paper_passes import recency_by_specialty

                    recency = recency_by_specialty(store)
                except Exception as error:  # noqa: BLE001 - an empty column, not a failed export
                    quiet.note("download@3967", error)
                    recency = {}
                try:
                    from .paper_passes import field_trends as read_trends

                    trends = read_trends(store)
                except Exception as error:  # noqa: BLE001 - an empty column
                    quiet.note("download@3973", error)
                    trends = {}
                # The order travels with the file, and it is the same function the page uses.
                items = order_area_items(items, sort, trends=trends, recency=recency,
                                         literature=data.get("literature") or {})
                if format == "csv":
                    body = export_mod.areas_csv(items, recency=recency, trends=trends)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                elif format == "json":
                    body = export_mod.areas_json(items, updated_at=data.get("updated_at"),
                                                 recency=recency, trends=trends, order=sort)
                    media, suffix = "application/json; charset=utf-8", "json"
                else:
                    body = export_mod.areas_markdown(items, updated_at=data.get("updated_at"),
                                                     recency=recency, trends=trends, order=sort)
                    media, suffix = "text/markdown; charset=utf-8", "md"
                stem = "medradar-areas"
            elif kind == "area":
                from .specialty import companies_in_specialty, one

                summary = one(store, name) or {}
                companies = companies_in_specialty(store, name)
                # The failure record goes into the export too: the page has carried it since round 71,
                # and a document that omits it would report a field without its reports.
                try:
                    from .specialty import failure_shape as read_failures

                    failures = read_failures(store, name)
                except Exception as error:  # noqa: BLE001 - no failure index is a stated gap
                    quiet.note("download@4001", error)
                    failures = {}
                # The product codes the field is made of; one query plus the same census the page uses.
                try:
                    from .product_codes import codes_for_specialty

                    field_codes = codes_for_specialty(store, name)
                except Exception as error:  # noqa: BLE001 - one section fewer
                    quiet.note("download@4008", error)
                    field_codes = {}
                # The monthly shape comes along so a JSON consumer sees the same series the page draws.
                try:
                    from .paper_passes import field_topics as read_topics, monthly_counts

                    monthly = monthly_counts(store, name)
                    field_topics = read_topics(store, name)
                    from .paper_passes import emerging_terms_cached

                    emerging = emerging_terms_cached(store, name)
                except Exception as error:  # noqa: BLE001 - no literature yet is a stated gap
                    quiet.note("download@4019", error)
                    monthly = []
                    field_topics = []
                    emerging = {}
                if format == "csv":
                    body = export_mod.area_csv(companies)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                elif format == "json":
                    body = export_mod.area_json(name, summary, companies,
                                                failures=failures, monthly=monthly,
                                                topics=field_topics, emerging=emerging,
                                                codes=field_codes)
                    media, suffix = "application/json; charset=utf-8", "json"
                else:
                    body = export_mod.area_markdown(name, summary, companies, failures=failures,
                                                    topics=field_topics, emerging=emerging,
                                                    codes=field_codes)
                    media, suffix = "text/markdown; charset=utf-8", "md"
                stem = f"medradar-area-{_slug(name)}"
            elif kind == "area_failures":
                # Its own file: a CSV holds one table, and the caveats live in the JSON's bounds.
                from .specialty import failure_shape as read_failures

                failures = read_failures(store, name)
                if format == "json":
                    body = export_mod.area_failures_json(name, failures)
                    media, suffix = "application/json; charset=utf-8", "json"
                else:
                    body = export_mod.area_failures_csv(name, failures)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                stem = f"medradar-area-failures-{_slug(name)}"
            elif kind == "papers":
                from .paper_passes import papers_for, recent_for

                held = len(papers_for(store, name))
                items = recent_for(store, name, limit=60)
                if format == "csv":
                    body = export_mod.field_papers_csv(items)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                elif format == "json":
                    body = export_mod.field_papers_json(name, items, held=held)
                    media, suffix = "application/json; charset=utf-8", "json"
                else:
                    body = export_mod.field_papers_markdown(name, items, held=held)
                    media, suffix = "text/markdown; charset=utf-8", "md"
                stem = f"medradar-papers-{_slug(name)}"
            elif kind == "recent":
                # The last fortnight per field, as a file: the same bounds the page prints, because a
                # forwarded list without them reads as "this is what was published".
                from .paper_passes import recent_publications

                payload = recent_publications(store)
                if format == "csv":
                    body = export_mod.recent_csv(payload)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                elif format == "json":
                    body = export_mod.recent_json(payload)
                    media, suffix = "application/json; charset=utf-8", "json"
                else:
                    body = export_mod.recent_markdown(payload)
                    media, suffix = "text/markdown; charset=utf-8", "md"
                stem = "medradar-recent"
            elif kind == "company":
                snapshot = _snapshot()
                data = _company_data(store, q, snapshot=snapshot)
                if format == "csv":
                    body = export_mod.company_csv(data)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                elif format == "json":
                    body = export_mod.company_json(data)
                    media, suffix = "application/json; charset=utf-8", "json"
                else:
                    body = export_mod.company_markdown(data)
                    media, suffix = "text/markdown; charset=utf-8", "md"
                _rows_header = {"X-Medradar-Brands-Shown": str(len(data.get("brands") or [])),
                                "X-Medradar-Brands-Total": str(int(data.get("brands_total") or 0))}
                stem = f"medradar-company-{_slug(str(data.get('company_name') or q))}"
            elif kind == "device":
                corpus = service.paths.corpus
                # Round 31, measured: a device export cost **2090 ms of CPU** against 0-95 ms for every other route, because it built detail
                # for **25** refs (papers ~40 ms and failures ~27 ms each). The page has capped a name query at 10 since round 34; the export
                # did not, so the same question cost four times more to answer in a file than on screen. Same rule here, and the cap is stated
                # in the response headers rather than silently applied:
                #     identifier-shaped (contains a digit) -> full width, a K number rarely resolves to many devices
                #     a name -> 10, and `X-Medradar-Rows-Total` says which number was shown out of how many
                width = 25 if any(ch.isdigit() for ch in q) else 10
                timeline = build_view(store, q, limit=width,
                                      corpus_root=corpus if corpus.is_dir() else None)
                shelf: dict[str, int] = {}
                try:
                    from .code_census import product_code_census

                    shelf = product_code_census(store)
                except Exception as error:  # noqa: BLE001 - no census is a line fewer, not a failed export
                    quiet.note("download@4103", error)
                    shelf = {}
                # The rising term of the device's field, from the materialised table, so the file says what
                # is moving around this product rather than only how many records it has.
                # The same leader table the device page reads; one indexed query per code.
                peers: dict[str, Any] = {}
                try:
                    from .code_leaders import leaders_for

                    if timeline.refs:
                        peers = leaders_for(store, list(timeline.refs[0].product_codes or [])[:4])
                except Exception as error:  # noqa: BLE001 - one section fewer
                    quiet.note("download@4114", error)
                    peers = {}
                emerging: dict[str, Any] = {}
                try:
                    from .paper_passes import field_trends

                    specialty = str(getattr(timeline, "field_specialty", "") or "")
                    row = field_trends(store).get(specialty) if specialty else None
                    if row and row.get("term"):
                        # The window sizes travel with the row now, so the file prints 17/62 the way the page
                        # does. Round 114 blanked recent_total here because the table had no such column.
                        emerging = dict(row)
                except Exception as error:  # noqa: BLE001 - one section fewer
                    quiet.note("download@4126", error)
                    emerging = {}
                if format == "md":
                    body = export_mod.device_markdown(timeline, query=q, shelf=shelf,
                                                      emerging=emerging, code_peers=peers)
                    media, suffix = "text/markdown; charset=utf-8", "md"
                elif format == "csv":
                    body = export_mod.device_csv(timeline, query=q, shelf=shelf)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                else:
                    body = export_mod.device_json(timeline, query=q, code_peers=peers)
                    media, suffix = "application/json; charset=utf-8", "json"
                # Round 31: a cap the reader cannot see is a silent truncation. `width` bounds the rows for a name query, so the file says so in a
                # header (CSV has nowhere else to put it) and the page's own wording is used - the same number, the same reason.
                if any(ch.isdigit() for ch in q):
                    _rows_header["X-Medradar-Row-Cap"] = "none"
                else:
                    _rows_header["X-Medradar-Row-Cap"] = str(width)
                    _rows_header["X-Medradar-Row-Cap-Reason"] = "name_query_capped_at_10"
                _rows_header["X-Medradar-Rows-Shown"] = str(len(timeline.refs))
                stem = f"medradar-device-{_slug(q)}"
            else:
                names = [part.strip() for part in q.split(",") if part.strip()][:4]
                snapshot = _snapshot()
                from . import groups as _groups_export

                data = []
                for company_name in names:
                    group = _groups_export.by_key(company_name)
                    data.append(_group_company_data(store, group) if group is not None
                                else _company_data(store, company_name, snapshot=snapshot))
                if format == "md":
                    body = export_mod.compare_markdown(data)
                    media, suffix = "text/markdown; charset=utf-8", "md"
                elif format == "csv":
                    body = export_mod.compare_csv(data)
                    media, suffix = "text/csv; charset=utf-8", "csv"
                else:
                    # A plain dump of the internal dicts shipped every field including the ones the page
                    # deliberately keeps apart. The envelope names the schema and separates the
                    # name-matched block, so a consumer cannot merge it into the hard numbers by accident.
                    body = export_mod.compare_json(data)
                    media, suffix = "application/json; charset=utf-8", "json"
                stem = f"medradar-compare-{_slug('-'.join(names))}"
        finally:
            store.close()
        # Round 77: an export whose name contains Chinese 500s. The filename goes into `Content-Disposition`, and HTTP headers are latin-1 - so
        # `/download?q=美敦力,强生&kind=compare` answered `UnicodeEncodeError` for all three formats. Send an ASCII `filename` for old clients and the
        # real name in RFC 5987 `filename*`, which is what every current browser reads.
        from urllib.parse import quote as _quote

        ascii_stem = stem.encode("ascii", "ignore").decode("ascii").strip("-") or "compare"
        disposition = (f'attachment; filename="{ascii_stem}.{suffix}"; '
                       f"filename*=UTF-8''{_quote(stem, safe='')}.{suffix}")
        return Response(
            content=body,
            media_type=media,
            headers={"Content-Disposition": disposition,
                     "X-Robots-Tag": "noindex, nofollow",
                     # Round 44: whatever this branch counted is a number the page also prints, so the pair can be
                     # compared by a checker instead of by reading prose. Empty for kinds that have no such count.
                     **_rows_header},
        )

    @router.get("/paper", response_class=HTMLResponse)
    def paper_view(id: str | None = Query(None, max_length=80)) -> Any:
        if not id:
            return HTMLResponse(layout(
                title="论文 · MedRadar",
                body=(_crumbs([("首页", "/"), ("论文反查", "")])
                      + '<h1>论文反查</h1><p class="lede">输入论文编号，例如 '
                      '<a href="/paper?id=PMC13713206">PMC13713206</a>。</p>'
                      '<p class="small muted">不知道编号？先看 <a href="/preprints">已索引的论文</a>，'
                      '那里按领域与日期排，点标题就回到这一页。</p>'
                      '<form class="search" method="get" action="/paper">'
                      '<input type="search" name="id" placeholder="PMC13713206" aria-label="论文编号">'
                      '<button type="submit">反查</button></form>'),
                active="device"))

        def render() -> str:
            from .papers_index import (brands_for_terms, distinctive_terms, paper_record,
                                       paper_terms)

            store = _store()
            if store is None:
                return layout(title="设备库不存在 · MedRadar",
                              body=gap_note("device_index_absent"), active="device")
            try:
                # PHASE III round 52: paper_record/paper_terms swallowed the malformed-store error deeper in the
                # stack and /paper ended as a JSON 500. Probe once and give the reader a named error page instead.
                store.conn.execute("SELECT 1 FROM paper_term LIMIT 1").fetchone()
            except Exception as error:  # noqa: BLE001
                quiet.note("render@paper_db", error)
                store.close()
                return layout(title="论文页读不出来 · MedRadar", active="device",
                              body=('<h1>论文页读不出来</h1>'
                                    f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                    f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                    '<p class="small muted"><a href="/preprints">← 回到论文索引</a></p>'))
            try:
                record = paper_record(store, id)
                # Not an identifier: try the title. Measured 6 ms over 5,485 titles.
                title_matches = []
                if record is None:
                    from .papers_index import search_paper_titles

                    title_matches = search_paper_titles(store, id)
                # The same cross-field rule the field pages use: a word that appears in ten or more of
                # the twenty fields says nothing about this paper either. Measured on PMC13788955: the
                # list led with implants, prosthetic, children, bone, growth, treatment, years, clinical.
                terms_error = ""
                terms_unfiltered = ""
                try:
                    from .papers_index import is_generic, term_field_spread

                    spread = term_field_spread(store)
                    # An empty spread means the "which words appear in 10+ fields" question was not answered -
                    # `is_generic` then rejects nothing and the filter is a no-op. That is the silent
                    # degradation this page used to show as a normal list (measured: each / analysis / each).
                    if not spread:
                        terms_unfiltered = "跨领域词频表读不出来"
                    terms = [item for item in paper_terms(store, id, limit=120)
                             if not is_generic(str(item["term"]), spread)][:24]
                except Exception as error:  # noqa: BLE001 - the unfiltered list is the old behaviour
                    # Falling back to the unfiltered list is what the page used to do silently: the words
                    # stayed, the cross-field filter did not run, and "只索引了注册表里出现过的名称" became
                    # false (measured 2026-11-29: each / analysis / manufacturing appeared in the list).
                    terms_unfiltered = str(error) or type(error).__name__
                    try:
                        terms = paper_terms(store, id, limit=60)
                    except Exception as second:  # noqa: BLE001 - the reason is the payload
                        quiet.note("render@4217", error)
                        # "没有索引词" is a claim about the paper; a broken join is a claim about us.
                        terms = []
                        terms_error = str(second) or type(second).__name__
                # Only words that can name a product: a paper is indexed under "with" and "the" too,
                # and every brand would share those.
                kept, _generic = distinctive_terms(store, [t["term"] for t in terms])
                brands = brands_for_terms(store, kept, limit=30)
                suggestions = [str(r[0]) for r in store.conn.execute(
                    "SELECT DISTINCT paper_id FROM paper_term ORDER BY paper_id LIMIT 4")]
            finally:
                store.close()
            scholar_html = None
            if record is None:
                try:
                    from .scholar_pages import unified_paper_html
                    scholar_html = unified_paper_html(id)
                except Exception:
                    scholar_html = None
            html = scholar_html if scholar_html else paper_page(record=record, terms=terms, brands=brands, paper_id=id,
                              suggestions=suggestions, title_matches=title_matches,
                              terms_error=terms_error, terms_unfiltered=terms_unfiltered)
            try:
                from .flagship_pages import paper_product_links_html, paper_patent_links_html
                block = paper_product_links_html(id) + paper_patent_links_html(id)
                if block:
                    if "</main>" in html:
                        html = html.replace("</main>", block + "</main>", 1)
                    elif "<footer" in html:
                        html = html.replace("<footer", block + "<footer", 1)
                    else:
                        html += block
            except Exception:
                pass
            return html

        return HTMLResponse(cached(
            f"paper:{id}", PAGE_TTL, render,
            cache_if=lambda html: "外部查询正忙，请稍后重试" not in html,
        ))

    @router.get("/areas", response_class=HTMLResponse)
    def areas_view(sort: str = Query("devices", max_length=16)) -> Any:
        # Sorting is the answer to "which field do I look at first", and the three orders answer three
        # different questions: biggest, most researched, and not researched at all.
        order = sort if sort in ("devices", "papers", "pending", "companies", "recent",
                                 "trend") else "devices"

        def render() -> str:
            store = _store()
            if store is None:
                return layout(title="技术领域 · MedRadar",
                              body=gap_note("device_index_absent"), active="areas")
            try:
                from .specialty import read as read_specialties

                data = dict(read_specialties(store))
                # One query over a table the night built; computing these on the page cost 0.84 s warm for
                # twenty fields, on a page that answers in 0.67 s.
                from .paper_passes import field_trends as read_trends

                data["trends"] = read_trends(store)
                # A table that exists and cannot be read is not "never computed"; saying so would be a
                # different claim about the same empty column.
                try:
                    from .paper_passes import field_trends_status

                    data["trend_status"] = field_trends_status(store)
                except Exception as error:  # noqa: BLE001 - no status is the old wording
                    quiet.note("render@4262", error)
                    data["trend_status"] = {}
                # The order has to travel inside the data: areas_page reads data["sort"], and without this
                # the tab highlighted 按近 90 天占比 while the table stayed in register order.
                data["sort"] = order
                # Same for the recency column. This is computed here, in the page's own render, not in the
                # download branch - the first attempt put it there and every cell rendered as a dash.
                try:
                    from .paper_passes import recency_by_specialty

                    data["recency"] = recency_by_specialty(store)
                except Exception as error:  # noqa: BLE001 - an empty column, not a broken page
                    quiet.note("render@4273", error)
                    data["recency"] = {}
                if not data.get("available"):
                    # `read_specialties` reports "unavailable" for both a missing table and an unreadable one.
                    # Audit 14's broken store showed the difference matters: the reader was told to run the
                    # build tool for a table that exists.
                    from .materialised import table_status

                    state = table_status(store, "specialty_stats")
                    # PHASE III round 50: read_specialties() and table_status() catch the sqlite error themselves, so
                    # the malformed-file case arrives here (not at the outer except). It is not a moved column: name it.
                    _state_err = str(state.get("error") or "")
                    _low = _state_err.lower()
                    if any(_token in _low for _token in ("malformed", "not a database", "disk i/o", "encrypted", "corrupt")):
                        quiet.note("render@areas_db", _state_err)
                        return layout(title="技术领域读不出来 · MedRadar", active="areas",
                                      body=('<h1>技术领域读不出来</h1>'
                                            f'<p class="lede">读库失败：<code>{esc(_state_err[:140])}</code></p>'
                                            f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                            '<p class="small muted"><a href="/">← 回到首页</a></p>'))
                    data["gap"] = ("specialty_stats_absent" if not state.get("present")
                                   else "specialty_stats_unreadable")
                    data["gap_detail"] = str(state.get("error") or "")
                # What the literature lane has actually done per field. Empty is a legitimate answer
                # and the page distinguishes "never crawled" from "crawled, nothing new".
                try:
                    from .paper_passes import by_specialty

                    literature = by_specialty(store)
                    data["literature_error"] = str(literature.get("_error") or "")
                    data["literature"] = {key: value for key, value in literature.items()
                                          if not str(key).startswith("_")}
                except Exception as error:  # noqa: BLE001 - no paper_pass table yet
                    quiet.note("render@4294", error)
                    data["literature"] = {}
                    data["literature_error"] = ""
            except Exception as error:  # noqa: BLE001 - an absent table is a gap, not a crash
                # "还没有生成" is only true when the table is absent. Audit 14 broke the store by renaming a
                # column: the table was there, the read failed, and this branch told the reader to run a tool
                # that would not have helped.
                # PHASE III round 50: a malformed/encrypted/not-a-database file is NOT a moved column. The
                # rebuild hint was wrong for it; name the read failure and the store instead.
                _low = str(error).lower()
                if any(_token in _low for _token in ("malformed", "not a database", "disk i/o", "encrypted", "corrupt")):
                    quiet.note("render@areas_db", error)
                    return layout(title="技术领域读不出来 · MedRadar", active="areas",
                                  body=('<h1>技术领域读不出来</h1>'
                                        f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                        f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                        '<p class="small muted"><a href="/">← 回到首页</a></p>'))
                from .materialised import table_status

                state = table_status(store, "specialty_stats")
                data = {"available": False, "items": [], "updated_at": None,
                        "gap": ("specialty_stats_absent" if not state.get("present")
                                else "specialty_stats_unreadable"),
                        "gap_detail": ("" if state.get("readable")
                                       else str(state.get("error") or type(error).__name__))}
            finally:
                store.close()
            # The top few rising terms per field, materialised by tools/rising_terms.py. Absent means the block
            # falls back to the one-term field_trend rather than claiming there is nothing to show.
            try:
                from .paper_passes import field_rising

                data["rising_terms"] = field_rising(store) if store is not None else {}
            except Exception as error:  # noqa: BLE001 - one block fewer
                quiet.note("render@4300", error)
                data["rising_terms"] = {}
            data["sort"] = order
            return areas_page(data=data)

        return HTMLResponse(cached(f"areas:{order}", PAGE_TTL, render))

    @router.get("/area", response_class=HTMLResponse)
    def area_view(name: str | None = Query(None, max_length=120),
                  codes: str = Query("devices",
                                     pattern="^(devices|reports)$")) -> Any:
        if not name:
            return HTMLResponse(layout(
                title="技术领域 · MedRadar",
                body=('<h1>技术领域</h1>'
                      '<p class="lede">这一页要一个领域名才能打开。领域按 FDA 产品码分类，'
                      '每个领域有自己的设备数、公司排名与文献词频。</p>'
                      '<p>去 <a href="/areas">全部技术领域</a> 挑一个——那里按设备数／公司数／已抓论文／近 90 天占比排序；'
                      '也可以直接在地址栏补成 <code>/area?name=Orthopedic</code>（名字照那个列表的写法）。</p>'
                      '<p class="small muted">原来这里只有一句「从列表选一个」，没说是哪些、也没说名字怎么写。</p>'),
                active="areas"))

        def render() -> str:
            store = _store()
            if store is None:
                return layout(title="设备库不存在 · MedRadar",
                              body=gap_note("device_index_absent"), active="areas")
            try:
                from .specialty import companies_in_specialty, one

                summary = one(store, name)
                # `name` comes from the query string and must stay read-only here: assigning to it
                # inside this closure made it a local and raised UnboundLocalError on the first read.
                resolved_name = name
                resolved_from = ""
                if summary is None:
                    # Case and spacing are not a different field. Measured 2026-11-28: /area?name=dental
                    # answered 500 (a NameError, fixed above) and then a "not an FDA name" hint, although
                    # "Dental" was one keystroke away. Try the same name case-insensitively first.
                    try:
                        row = store.conn.execute(
                            "SELECT medical_specialty FROM product_code_class"
                            " WHERE LOWER(medical_specialty) = LOWER(?) LIMIT 1",
                            (" ".join(str(name).split()),)).fetchone()
                    except Exception as error:  # noqa: BLE001 - no table, no match
                        quiet.note("render@4349", error)
                        row = None
                    if row and row[0]:
                        candidate = one(store, str(row[0]))
                        if candidate is not None:
                            summary, resolved_from, resolved_name = candidate, str(name), str(row[0])
                if summary is None:
                    # Before guessing at the name, find out whether the table could be read at all.
                    from .materialised import table_status

                    state = table_status(store, "specialty_stats")
                    if state.get("present") and not state.get("readable"):
                        resolved_name = name
                        return area_page(specialty=str(name), summary=None, companies=[],
                                         data={"lookup_gap": "specialty_stats_unreadable"})
                if summary is None:
                    # A Chinese field name is a different spelling of a field we hold, not a missing
                    # field. Resolve it explicitly rather than only telling the reader to retype - and
                    # say on the page which name was used, so nothing changes silently.
                    from .aliases import lookup_specialty

                    hits = lookup_specialty(name)
                    if hits:
                        mapped = hits[0]["specialty"]
                        candidate = one(store, mapped)
                        if candidate is not None:
                            summary, resolved_from, resolved_name = candidate, str(name), mapped
                companies = companies_in_specialty(store, resolved_name) if summary else []
                field_topics: list[dict[str, Any]] = []
                field_papers: list[str] = []
                field_recent: list[dict[str, Any]] = []
                field_monthly: list[dict[str, Any]] = []
                field_failures: dict[str, Any] = {}
                field_rank_gap = ""
                # Declared with the others, not inside the branch below. They were assigned only when the
                # name resolved, so an unknown field raised NameError - a 500 for a typo, on a page every
                # field page links to. Found by audit 10 asking /area for "dental", "dentistry" and
                # "Dental Implants": all three 500, while 牙科 (which resolves through the alias table) worked.
                field_recency: dict[str, Any] = {}
                literature_coverage: dict[str, Any] = {}
                field_emerging: dict[str, Any] = {}
                field_rank: dict[str, Any] = {}
                field_codes: dict[str, Any] = {}
                if summary:
                    try:
                        from .paper_passes import field_topics as read_topics, papers_for

                        field_papers = papers_for(store, resolved_name)
                        field_topics = read_topics(store, resolved_name, limit=12)
                        from .paper_passes import monthly_counts, recent_for

                        field_recent = recent_for(store, resolved_name, limit=10)
                        field_monthly = monthly_counts(store, resolved_name)
                    except Exception as error:  # noqa: BLE001 - no literature yet is a stated gap
                        quiet.note("render@4402", error)
                        field_topics, field_papers, field_monthly, field_recent = [], [], [], []
                    # Reports are independent of the literature: a field with no papers still has a
                    # failure record, so this is computed outside the literature try.
                    try:
                        from .specialty import failure_shape

                        field_failures = failure_shape(store, resolved_name)
                        try:
                            from .failure_index import coverage as _coverage

                            data_coverage = _coverage(store)
                        except Exception as error:  # noqa: BLE001 - no sentence is better than a wrong one
                            quiet.note("render@4380", error)
                            data_coverage = {}
                    except Exception as error:  # noqa: BLE001 - the reason is the payload
                        # An empty shape renders as no section at all, which reads as "this field has no
                        # reports". Measured with tools/live_breakage.py: renaming maude's product_code made
                        # /area the only page that got quieter instead of explaining itself.
                        field_failures = {"error": str(error) or type(error).__name__}
                    # The same measure /areas sorts by, computed once per field page (5 ms).
                    try:
                        from .paper_passes import field_coverage, recency_by_specialty

                        field_recency = recency_by_specialty(store).get(resolved_name) or {}
                        # What the field's newest papers say more than its older ones: the question the
                        # product exists for, answered as a word frequency and labelled as one.
                        from .paper_passes import emerging_terms_cached

                        field_emerging = emerging_terms_cached(store, resolved_name)
                        from .paper_passes import field_trends as read_trends, trend_rank

                        trend_rows = read_trends(store)
                        field_rank = trend_rank(trend_rows, resolved_name,
                                                min_total=TREND_SMALL_WINDOW)
                        if not trend_rows:
                            # The rank sentence used to vanish with the table: 42809 B against a 42962 B
                            # baseline, no explanation (tools/live_breakage.py, field_trend.recent_total).
                            from .paper_passes import field_trends_status

                            _state = field_trends_status(store)
                            if _state.get("present") and not _state.get("readable"):
                                field_rank_gap = str(_state.get("error") or "field_trend_unreadable")
                        from .product_codes import codes_for_specialty

                        field_codes = codes_for_specialty(store, resolved_name)
                        # How much of the corpus the field pages speak for at all: audit 09 asked for it.
                        literature_coverage = field_coverage(store)
                    except Exception as error:  # noqa: BLE001 - no literature is an empty note
                        quiet.note("render@4443", error)
                        field_recency = {}
                        literature_coverage = {}
            finally:
                store.close()
            return area_page(specialty=resolved_name, summary=summary, companies=companies,
                             data={"field_topics": field_topics, "field_papers": field_papers,
                                   "field_recent": field_recent, "field_monthly": field_monthly,
                                   "field_failures": field_failures,
                                   "maude_coverage": data_coverage,
                                   "field_recency": field_recency,
                                   "field_emerging": field_emerging,
                                   "field_rank": field_rank,
                                   "field_rank_gap": field_rank_gap,
                                   "field_codes": field_codes,
                                   "leader_gap": (field_codes or {}).get("leader_gap") or "",
                                   "codes_order": codes,
                                   "literature_coverage": literature_coverage,
                                   "resolved_from": resolved_from})

        # The order belongs in the key: without it the first render is served to both tabs.
        return HTMLResponse(cached(f"area:{name}:{codes}", PAGE_TTL, render))

    @router.get("/search")
    def search_view(q: str = Query("", max_length=200),
                    all_: str = Query("", alias="all", max_length=8)) -> Any:
        """One box for everything the site can answer.

        The front page had two: a device box and a paper box. A reader holding "PMC13788955", "Dental" or
        "Medtronic" has to know which one applies before they can ask - and the site knows the answer to that
        question already, from the shape of the string.

        The route decides and redirects; it never guesses silently, because every destination states what it
        matched. Anything unrecognised goes to the device search, which resolves brands and companies and whose
        miss page explains what the box accepts.
        """
        text = " ".join(str(q or "").split())
        if not text:
            return RedirectResponse("/", status_code=303)

        # PHASE II (2026-12-23): a Chinese product-line name is a navigation intent of its own —
        # 患者监护 / 呼吸与麻醉 / 心血管介入 → the /line page (FDA codes + specialties for that line).
        try:
            from .product_lines import match_line as _match_product_line
            _product_line = _match_product_line(text)
            if _product_line is not None:
                return RedirectResponse(f"/line?id={quote(str(_product_line['id']))}", status_code=303)
        except Exception as error:  # noqa: BLE001 - additive routing
            quiet.note("search_view@product_line", error)

        # Unified query understanding: a research / technical question (脉冲电场消融, PFA, 血氧运动伪影,
        # 超声刀热损伤, 飞利浦 监护仪) must not be forced into device-identity search. When the Scholar
        # expander recognises technical concepts and no product-code category owns the whole phrase, send
        # it to the multi-lane answer page; company-only queries and category words (吻合器 → GAG/GDW,
        # 超声刀 → LFL) keep their existing routes.
        try:
            from .scholar_terms import expand_query as _scholar_expand
            from .aliases import lookup as _alias_lookup_search
            from .aliases import lookup_product_codes as _alias_codes

            _exp = _scholar_expand(text)
            # A company-name expansion (company:comen) is not a technical concept: the entity
            # lanes (/company) must still win for 科曼 / keman / 德尔格.
            _concepts = [c for c in (_exp.get("concepts") or []) if not str(c).startswith("company:")]
            if _concepts:
                _alias_hits_s = _alias_lookup_search(text) or []
                _alias_in = any(str(h.get("chinese") or "") in text for h in _alias_hits_s)
                _codes = _alias_codes(text) or []
                _strong = len(_concepts) >= 2 or "pfa" in _concepts
                if ((not _alias_in and (not _codes or _strong)) or
                        (_alias_in and not _codes and _strong)):
                    return RedirectResponse(f"/answer?q={quote(text)}", status_code=303)
        except Exception as error:  # noqa: BLE001 - routing a technical term is additive
            quiet.note("search_view@scholar_terms", error)
        try:
            from .flagship_pages import redirect_for_device_query as _flagship_search_redirect
            _flagship_target = _flagship_search_redirect(text)
            if _flagship_target:
                return RedirectResponse(_flagship_target, status_code=303)
        except Exception as _error:  # noqa: BLE001 - never break search
            quiet.note("search_view@flagship", _error)

        # Round 64: the home page offers one field with two questions - 「查」 (route to the best lane) and 「四条线一起看」
        # (all four side by side). Asking for all four is an instruction, not a guess, so it skips the routing entirely.
        if str(all_ or "").strip() in ("1", "true", "yes", "on"):
            return RedirectResponse(f"/answer?q={quote(text)}", status_code=303)

        # CUA-002 (2026-12-29): official recall numbers and event ids are not device-registry lookups.
        # Route them to the event-library identifier trace before any company/device fallback can claim a miss.
        try:
            from .event_library import unified_search_target as _event_identifier_target
            _identifier_target = _event_identifier_target(text)
            if _identifier_target:
                return RedirectResponse(_identifier_target, status_code=303)
        except Exception as error:  # noqa: BLE001 - additive routing must never break search
            quiet.note("search_view@event_library", error)

        # A paper identifier is unambiguous: PMC ids, bare PMIDs, and DOIs.
        if _looks_like_paper_id(text):
            return RedirectResponse(f"/paper?id={quote(text)}", status_code=303)

        # PHASE II (2026-12-23): an exact category word beats a specialty substring — 「麻醉机」 contains 「麻醉」,
        # and the specialty branch sent it to Anesthesiology instead of anesthesia machines.
        try:
            from .aliases import lookup_category as _exact_category, lookup_product_codes as _exact_codes
            if any(str(_h.get("chinese") or "") == text for _h in _exact_category(text)):
                _pc = _exact_codes(text)
                if _pc:
                    _primary_code = str(_pc[0]["codes"][0])
                    return RedirectResponse(
                        f"/code?code={quote(_primary_code)}&from_category={quote(text)}", status_code=303)
                _first_cat = _exact_category(text)[0]
                return RedirectResponse(
                    f"/answer?q={quote(str(_first_cat.get('english') or text))}&alias={quote(text)}", status_code=303)
        except Exception as error:  # noqa: BLE001 - category routing is additive
            quiet.note("search_view@exact_category", error)

        # A field name goes to the field page, not to the device search - "Dental" sent to /device matched a
        # brand called Ceramill TEMP, which answers a question nobody asked. Two ways to recognise one: the
        # Chinese alias table, and the register's own English names.
        try:
            from .aliases import lookup_specialty

            if lookup_specialty(text):
                return RedirectResponse(f"/area?name={quote(text)}", status_code=303)
        except Exception as error:  # noqa: BLE001 - no alias table, try the register
            quiet.note("search_view@4493", error)
            pass
        try:
            store = _store()
            if store is not None:
                try:
                    row = store.conn.execute(
                        "SELECT medical_specialty FROM product_code_class"
                        " WHERE LOWER(medical_specialty) = LOWER(?) LIMIT 1",
                        (text,)).fetchone()
                finally:
                    store.close()
                if row and row[0]:
                    return RedirectResponse(f"/area?name={quote(str(row[0]))}", status_code=303)
        except Exception as error:  # noqa: BLE001 - no register, fall through to the device search
            quiet.note("search_view@4507", error)
            pass

        # A clinical direction, in Chinese, has its own view - and the search box did not know it. Measured 2026-11-30:
        # 「膝关节」 fell through to the device search and answered 「没有找到「膝关节」」 while the site held 33 trials in
        # exactly that direction. The bucket list already exists for the trials page, so recognising one is a lookup,
        # not a guess. Placed after the specialty table (Dental is both) and before the company lookup (a bucket is never
        # a company), and it only matches a whole bucket label - a near-miss still belongs in the device search.
        try:
            from .trial_buckets import BUCKETS

            if text in BUCKETS:
                return RedirectResponse(f"/trials?direction={quote(text)}", status_code=303)
        except Exception as error:  # noqa: BLE001 - no bucket list, fall through
            quiet.note("search_view@4527", error)


        # A company name has its own page, and the device search was sending it to one arbitrary product: measured 2026-11-29 and again
        # on 2026-12-02, "Medtronic" landed on INFINITY™ Occipitocervical Upper Thoracic System reporting 0 批文 0 规格 0 失效, while
        # 45,433 devices and 53,128 failure records sat one URL away. The match is now family-aware (`_company_shaped`), because no company
        # is registered under the bare word "Medtronic" - the old exact-name rule could never fire for the most obvious query there is.
        try:
            store = _store()
            if store is not None:
                try:
                    exact = _company_shaped(store, text)
                finally:
                    store.close()
                # Round 192: 「美敦力」 used to land on /device, print the "the register is in English" hint and wait for a second click.
                # The alias table already knows the name; the search box should use it instead of making the reader do the translation.
                try:
                    from .aliases import lookup as _alias_lookup

                    _hits = _alias_lookup(text)
                except Exception as error:  # noqa: BLE001 - routing falls through to the ordinary path
                    quiet.note("search_alias@4416", error)
                    _hits = []
                _first = _hits[0] if _hits else None
                _reason = str(_first.get("matched_by") or "") if _first else ""
                _cn_in = bool(_first) and (
                    _reason.startswith("中文名") or str(_first.get("chinese") or "") in text)
                if _first and _reason == "英文名包含匹配":
                    # P0 CUA-003: an English brand contained in a longer legal name
                    # cannot choose another entity.  Send the raw query to /company,
                    # which can honestly report a miss or a brief-only mention.
                    return RedirectResponse(f"/company?q={quote(text)}", status_code=303)
                # Round 2026-12-23 (PHASE II): Chinese aliases were the only keys the box understood.
                # Pinyin (keman), near-miss spellings and English alias names (Comen Medical) now take
                # the same lane, and a company the register holds under a single legal name (Comen →
                # Shenzhen Comen Medical Instruments Co., Ltd.) reaches its company page instead of
                # an arbitrary device brand page.
                _alias_route = bool(_first) and _alias_rewrite_allowed(
                    text, _reason, allow_exact_english=True)
                if _alias_route:
                    _english = str(_first.get("search_as") or "")
                    _matched_name = str(_first.get("matched_text") or _first.get("chinese") or "")
                    _rest = (" ".join(str(text).replace(_matched_name, " ").split())
                             if _cn_in else "")
                    _mixed_hits = []
                    if _rest:
                        try:
                            from .aliases import lookup_product_codes as _mixed_codes
                            _mixed_hits = _mixed_codes(text)
                        except Exception as error:  # noqa: BLE001
                            quiet.note("search_mixed_codes@showcase", error)
                            _mixed_hits = []
                    if _rest and _mixed_hits:
                        return RedirectResponse(f"/discover?q={quote(text)}", status_code=303)
                    if _english and not _looks_chinese(_english):
                        _alias_label = (str(_first.get("chinese") or "") if _cn_in
                                        else (text if _reason in ("拼音匹配", "拼写近似匹配") else ""))
                        _alias_q = ("&alias=" + quote(_alias_label)) if _alias_label else ""
                        _is_group = False
                        try:
                            from . import groups as _search_groups
                            _is_group = _search_groups.by_key(_english) is not None
                        except Exception as error:  # noqa: BLE001
                            quiet.note("search_alias_group@phase2", error)
                        _registered = False
                        if not _is_group and _company_shaped(store, _english) != "company":
                            try:
                                from .aliases import company_registered as _company_registered
                                _registered = _company_registered(store, _english)
                            except Exception as error:  # noqa: BLE001
                                quiet.note("search_alias_registered@phase2", error)
                        if _is_group or _registered or _company_shaped(store, _english) == "company":
                            return RedirectResponse(
                                f"/company?q={quote(_english)}{_alias_q}", status_code=303)
                        # PHASE II (2026-12-23): a brand alias the UDI register does not hold as a company
                        # (鱼跃 Yuwell, 三诺 Sinocare, 启明医疗 Venus Medtech …) still has devices / papers /
                        # trials in the four lanes; /answer carries them all, while /device said 「没有找到」
                        # for brands whose papers and trials exist.
                        return RedirectResponse(
                            f"/answer?q={quote(_english)}{_alias_q}", status_code=303)
                if not _hits:
                    # Round 193: a Chinese **category** word (「起搏器」) is not a company name and no lane can match Chinese against an
                    # English corpus. Translating the word and searching the English term works - measured 14–298 hits per term - so the
                    # four-lane page gets the translation, with the table's size stated there.
                    try:
                        # 第 327 轮（创始人：「我想搜一个产品类目，中文搜不到」）。实测 13 组中英对照查询：
                        # 超声刀 / 吻合器 / 血管闭合 与 ultrasonic / stapler / vessel sealing **全部「没有找到」**，
                        # 能命中的只有厂商名。根因不是中文，而是品类词没有落到可查询的键上——
                        # MedRadar 的器械按 FDA 产品码组织（LFL / GEI / GAG / GDW），而这条桥不存在。
                        # 顺序很关键：**先**产品码（落到器械列表），**再**原有的 /answer 翻译通道
                        # （起搏器/支架这类没有产品码映射的品类继续走它）。
                        # 第 330 轮：工程术语（爆破压/热扩散/钉高…）走 `/answer` 的四条线，
                        # **必须排在品类之前**——否则「钉高」里的「钉」会被品类关键词吃掉，落到产品码页。
                        try:
                            from .aliases import lookup_technical as _technical

                            _terms = _technical(text)
                        except Exception as error:  # noqa: BLE001 - no table, fall through
                            quiet.note("search_technical@330", error)
                            _terms = []
                        if _terms:
                            _first = _terms[0]
                            return RedirectResponse(
                                f"/answer?q={quote(_first['english'])}&alias={quote(_first['chinese'])}",
                                status_code=303)
                        try:
                            from .aliases import lookup_product_codes as _product_codes

                            _by_code = _product_codes(text)
                        except Exception as error:  # noqa: BLE001 - no bridge, fall through
                            quiet.note("search_product_code@327", error)
                            _by_code = []
                        if _by_code:
                            _primary = str(_by_code[0]["codes"][0])
                            # 参数名必须是 `code`：`code_view(code: str = Query(""))` 收到空码会 303 到 /areas，
                            # 于是「搜品类」看起来命中了，实际跳到了领域总览。第一次写的 `name=` 就是这个结果。
                            _label = str(_by_code[0].get("chinese") or _by_code[0].get("label") or "")
                            return RedirectResponse(
                                f"/code?code={quote(_primary)}&from_category={quote(_label)}",
                                status_code=303)
                        from .aliases import lookup_category as _category_lookup

                        _cats = _category_lookup(text)
                    except Exception as error:  # noqa: BLE001 - routing falls through
                        quiet.note("search_category@4420", error)
                        _cats = []
                    if _cats:
                        return RedirectResponse(
                            f"/answer?q={quote(_cats[0]['english'])}&alias={quote(_cats[0]['chinese'])}",
                            status_code=303)
                if exact == "company":
                    return RedirectResponse(f"/company?q={quote(_company_base(text) or text)}", status_code=303)
                if exact == "topic":
                    # A topic word is answered across lanes, not by one company: 「dental」 matches 239 registered companies.
                    return RedirectResponse(f"/answer?q={quote(text)}", status_code=303)
        except Exception as error:  # noqa: BLE001 - no register, fall through to the device search
            quiet.note("search_view@4519", error)

        # The marker travels so the device page can say how the site decided; it is dropped by every link on
        # that page, so it never accumulates.
        return RedirectResponse(f"/device?query={quote(text)}&from=search", status_code=303)

    @router.get("/directory", response_class=HTMLResponse)
    def directory_view() -> Any:
        def render() -> str:
            body = _showcase_directory_body()
            return layout(title="产品与企业 · MedRadar", body=body, active="directory")
        return HTMLResponse(cached("directory:v2", PAGE_TTL, render))

    @router.get("/discover", response_class=HTMLResponse)
    def discover_view(q: str = Query("", max_length=200)) -> Any:
        def render() -> str:
            body = _showcase_discover_body(q)
            title = (f"{q} · 检索 · MedRadar" if q else "检索 · MedRadar")
            return layout(title=title, body=body, active="directory")
        return HTMLResponse(render())

    @router.get("/code", response_class=HTMLResponse)
    def code_view(code: str = Query("", max_length=16),
                  from_category: str = Query("", max_length=40)) -> Any:
        """A product code is the FDA's own analytic unit; it had no page, so links to it landed on 「没有找到」."""
        text = " ".join(str(code or "").split())
        if not text:
            return RedirectResponse("/areas", status_code=303)

        def render() -> str:
            store = _store()
            try:
                body = code_page(text, store, from_category=from_category)
            finally:
                if store is not None:
                    store.close()
            return layout(title=f"产品码 {text.upper()} · MedRadar", body=body, active="areas")

        return HTMLResponse(cached(f"code:{text.upper()}", PAGE_TTL, render))

    @router.get("/line", response_class=HTMLResponse)
    def line_view(id: str = Query("", max_length=40)) -> Any:
        """Chinese R&D product-line page (PHASE II): /directory → /line?id=… → verified FDA codes."""
        from .product_lines import by_id as _line_by_id, line_page_html as _line_page_html

        line = _line_by_id(id)
        if line is None:
            return RedirectResponse("/directory", status_code=303)

        def render() -> str:
            return layout(title=f"{line['zh']} · 产品线 · MedRadar", body=_line_page_html(line), active="directory")

        return HTMLResponse(cached(f"line:{line['id']}", PAGE_TTL, render))

    @router.get("/claims", response_class=HTMLResponse)
    def claims_view(grade: str = Query("", max_length=80), product: str = Query("", max_length=80)) -> Any:
        """PHASE II: 厂商声明核查 — vendor wording vs regulatory/literature evidence, filter by grade."""
        from .phase2_pages import claims_page as _claims_page

        return HTMLResponse(cached(f"claims:{grade}:{product}", PAGE_TTL, lambda: layout(
            title="厂商声明核查 · MedRadar", body=_claims_page(grade, product), active="claims")))

    @router.get("/pricing", response_class=HTMLResponse)
    def pricing_view(kind: str = Query("", max_length=8), maker: str = Query("", max_length=80), q: str = Query("", max_length=80)) -> Any:
        """PHASE II: 公开采购价格记录 — contract totals are never rendered as unit prices."""
        from .phase2_pages import pricing_page as _pricing_page

        clean = kind if kind in ("", "unit", "total") else ""
        return HTMLResponse(cached(f"pricing:{clean}:{maker}:{q}", PAGE_TTL, lambda: layout(
            title="公开采购价格记录 · MedRadar", body=_pricing_page(clean, maker, q), active="pricing")))

    @router.get("/surgery", response_class=HTMLResponse)
    def surgery_view() -> Any:
        """PHASE II: 外科频道 — 25 surgical directions + first 10 deep dives from the research batch."""
        from .phase2_pages import surgery_page as _surgery_page

        return HTMLResponse(cached("surgery", PAGE_TTL, lambda: layout(
            title="外科频道 · 技术方向 · MedRadar", body=_surgery_page(), active="surgery")))

    @router.get("/answer", response_class=HTMLResponse)
    def answer_view(q: str = Query("", max_length=200),
                    alias: str = Query("", max_length=40)) -> Any:
        """Every lane's answer on one page, instead of a redirect to whichever lane guessed first."""
        from .answer import cache_key as _answer_cache_key, search

        text = " ".join(str(q or "").split())
        if not text:
            return RedirectResponse("/", status_code=303)

        def render() -> str:
            result: dict[str, Any] = {"query": text, "lanes": [], "available": bool(text)}
            store = _store()
            if store is not None:
                try:
                    # PHASE III round 50: answer.search() catches a failure inside every lane (by design, so one
                    # bad lane cannot empty the page). With a malformed reference file that made /answer print
                    # 「四条线都没有命中」 for a K number that is in the register. Probe the store once and name
                    # the read failure instead of turning it into four empty lanes.
                    store.conn.execute("SELECT 1 FROM udi_device LIMIT 1").fetchone()
                    result = search(store, text)
                except Exception as error:  # noqa: BLE001 - the page says so instead of failing
                    quiet.note("answer_view", error)
                    return layout(title="检索读不出来 · MedRadar", active="search",
                                  body=('<h1>检索读不出来</h1>'
                                        f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                        f'<p class="small muted">库路径：<code>{esc(str(service.paths.reference))}</code></p>'
                                        '<p class="small muted"><a href="/">← 回到首页</a></p>'))
                finally:
                    store.close()
            page = answer_page(result, alias_from=alias)
            try:
                from .flagship_pages import inject_flagship_search_suggestions
                page = inject_flagship_search_suggestions(page, text)
            except Exception:
                pass
            return page

        return HTMLResponse(cached(_answer_cache_key(text, alias), PAGE_TTL, render))

    # Round 726 (EVOLUTION-002 R8). The research records produced by `radar research-run` had nowhere to be
    # read. Two routes, both read-only over `radar.db`; the bodies live in `research_pages.py` so no existing
    # page function is touched. Measured before this: `research_report` held 5 rows and `/research` answered 404.
    @router.get("/research", response_class=HTMLResponse)
    def research_index_view(q: str = Query("", max_length=80),
                            page: int = Query(1, ge=1),
                            kind: str = Query(""),
                            type: str = Query("", max_length=40)) -> Any:
        from . import research_pages

        needle = " ".join(str(q or "").split())
        report_kind = kind if kind in ("device", "event") else ""
        event_type = str(type or "").strip() if report_kind == "event" else ""
        offset = (int(page) - 1) * 50

        def render() -> str:
            return layout(
                title="研究记录 · MedRadar",
                body=research_pages.index_body(service.paths.ledger, needle=needle, offset=offset,
                                               kind=report_kind, event_type=event_type),
                active="research",
                meta='<meta name="medradar-page" content="research-index">',
            )

        return HTMLResponse(cached(f"research:index:{needle}:{report_kind}:{event_type}:{page}", PAGE_TTL, render))

    @router.get("/research/{subject}", response_class=HTMLResponse)
    def research_detail_view(subject: str) -> Any:
        from . import research_pages

        body = research_pages.detail_body(service.paths.ledger, subject)
        if body is None:
            return HTMLResponse(
                layout(title="没有这份研究记录 · MedRadar",
                       body=(f"<h1>没有 {esc(subject)} 的研究记录</h1>"
                             + gap_note("research_report_absent")),
                       active="research"),
                status_code=404)
        page_title = research_pages.detail_title(service.paths.ledger, subject) or "研究记录 · MedRadar"
        return HTMLResponse(layout(title=page_title, body=body, active="research"))

    # HERMES Research Center (Round 005): released deep-research publications compiled by the HERMES
    # pipeline. Bodies live in `library_pages.py`, content in `library_data/`; no database write.
    @router.get("/library", response_class=HTMLResponse)
    def library_index_view(q: str = Query("", max_length=120),
                           track: str = Query("", max_length=8),
                           company: str = Query("", max_length=120),
                           tech: str = Query("", max_length=120),
                           year: str = Query("", max_length=8),
                           sort: str = Query("recent", max_length=16)) -> Any:
        from . import library_pages

        needle = " ".join(str(q or "").split())
        return HTMLResponse(layout(
            title="MedRadar Research 研究中心",
            body=library_pages.index_body(q=needle, track=track, company=company, tech=tech,
                                         year=year, sort=sort),
            active="library",
            meta='<meta name="medradar-page" content="library-index">',
        ))

    @router.get("/library/assets/{relpath:path}")
    def library_asset_view(relpath: str) -> Any:
        from fastapi.responses import Response
        from . import library_pages

        path = library_pages.asset_path(relpath=relpath)
        if path is None:
            return Response(status_code=404)
        return Response(
            content=path.read_bytes(),
            media_type=library_pages.asset_media_type(path),
            headers={"Cache-Control": "public, max-age=3600", "X-Content-Type-Options": "nosniff"},
        )

    @router.get("/library/{report_id}", response_class=HTMLResponse)
    def library_report_view(report_id: str) -> Any:
        from . import library_pages

        body = library_pages.report_body(report_id=report_id)
        if body is None:
            return HTMLResponse(
                layout(title="没有这份研究报告 · MedRadar",
                       body=(f"<h1>没有 {esc(report_id)} 这份研究报告</h1>"
                             '<p class="small muted">它尚未发布，或编号不存在。'
                             '<a href="/library">返回研究中心</a></p>'),
                       active="library"),
                status_code=404)
        return HTMLResponse(layout(
            title=f"{report_id} · MedRadar Research",
            body=body,
            active="library",
            meta='<meta name="medradar-page" content="library-report">',
        ))
    # Round 731 (EVOLUTION-002 R12). The R&D-direction briefs: which of the changes we found belong to one
    # field, with the words that decided it. Read-only over radar.db, bodies in `watch_pages.py`.
    @router.get("/watch", response_class=HTMLResponse)
    def watch_index_view() -> Any:
        from . import watch_pages

        def render() -> str:
            try:
                body = watch_pages.index_body(str(service.paths.ledger))
            except Exception as error:  # noqa: BLE001 - PHASE III round 52: missing/corrupt radar ledger used to be a JSON 500
                quiet.note("render@watch", error)
                return layout(title="研发方向简报读不出来 · MedRadar", active="feed",
                              body=('<h1>研发方向简报读不出来</h1>'
                                    f'<p class="lede">读库失败：<code>{esc(type(error).__name__)}: {esc(str(error)[:120])}</code></p>'
                                    f'<p class="small muted">台账路径：<code>{esc(str(service.paths.ledger))}</code></p>'
                                    '<p class="small muted"><a href="/">← 回到首页</a></p>'))
            return layout(title="研发方向简报 · MedRadar", body=body, active="feed",
                          meta='<meta name="medradar-page" content="watch-index">')

        return HTMLResponse(cached("watch:index", PAGE_TTL, render))

    @router.get("/watch/{key}", response_class=HTMLResponse)
    def watch_detail_view(key: str) -> Any:
        from . import watch_pages

        body = watch_pages.detail_body(str(service.paths.ledger), key)
        if body is None:
            return HTMLResponse(
                layout(title="没有这个方向 · MedRadar",
                       body=(f"<h1>没有 {esc(key)} 这个研发方向</h1>"
                             + gap_note("specialty_unknown")),
                       active="feed"),
                status_code=404)
        return HTMLResponse(layout(title=f"{key} · 研发方向简报 · MedRadar", body=body, active="feed"))

    @router.get("/radar", response_class=HTMLResponse)
    def radar_view() -> Any:
        def render() -> str:
            feed: dict[str, Any] = {"items": [], "note": ""}
            recent_papers: dict[str, Any] = {}
            try:
                store = _store()
                if store is not None:
                    try:
                        recent_papers = recent_publications_cached(store)
                    finally:
                        store.close()
            except Exception as error:  # noqa: BLE001 - the change table still renders without it
                quiet.note("render@4528", error)
                recent_papers = {}
            stats: dict[str, Any] = {}
            try:
                from .health import change_stream

                with service.ledger() as ledger:
                    feed = change_stream(ledger, limit=40)
                    stats.update(ledger_stats_cached(ledger))
            except Exception as error:  # noqa: BLE001 - no ledger is a state, and the page says so
                quiet.note("render@4545", error)
                feed = {"items": [], "note": f"读不到雷达台账：{type(error).__name__}"}
            return radar_page(feed=feed, stats=stats, recent_papers=recent_papers)

        # 60 s was shorter than the thing it caches: the scheduler cycle is 300 s, so the feed could not
        # change between two refresh intervals, and priming it at startup was wasted - measured /radar at
        # 1.06 s a hundred seconds after a restart, i.e. after its own warm entry had expired.
        return HTMLResponse(cached("radar", PAGE_TTL, render))

    @router.get("/map", response_class=HTMLResponse)
    def map_view() -> Any:
        # Served from a snapshot, not computed per request. Measured: the live call walks 122k nodes
        # and 107k edges and took longer than two minutes cold, and the answer cannot change faster
        # than the 300-second scheduler cycle anyway. tools/build_map.py writes the snapshot; the
        # nightly job refreshes it. An absent snapshot says so, and says what to run.
        snapshot = Path(str(getattr(service.paths, "root", ""))) / "map_page.json"
        if not snapshot.is_file():
            return HTMLResponse(layout(
                title="科技地图 · MedRadar",
                body=('<h1>科技地图还没有生成</h1>'
                      + gap_note("technology_map_unavailable",
                                 extra='<p class="small muted">运行 '
                                       '<code>tools/build_map.py</code> 生成快照；'
                                       '夜间任务也会刷新。</p>')),
                active="map"), status_code=503)
        # The snapshot's own age, not the knowledge cut it carries: `known_at` says which store state the
        # query saw, `snapshot_at` says when the file was written. A nightly that has been failing for a week
        # shows up in the second number and not the first.
        from datetime import datetime as _dt, timezone as _tz

        try:
            snapshot_at = _dt.fromtimestamp(snapshot.stat().st_mtime, _tz.utc).isoformat(
                timespec="seconds")
        except OSError:
            snapshot_at = ""
        try:
            payload = json.loads(snapshot.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            return HTMLResponse(layout(
                title="科技地图 · MedRadar",
                body=('<h1>科技地图快照读取失败</h1>'
                      + gap_note("technology_map_unavailable",
                                 extra=f'<span class="small muted">{esc(str(error)[:200])}</span>')),
                active="map"), status_code=503)
        return HTMLResponse(map_page(payload=payload if isinstance(payload, Mapping) else {},
                                     snapshot_at=snapshot_at))

    @router.get("/groups", response_class=HTMLResponse)
    def groups_chart_view() -> Any:
        # Round 305. The first graph on this site that exists. Round 304 measured **zero** `<svg>` and zero
        # `<canvas>` on every page - `/map`'s own prose advertises a graph the deployed release cannot draw,
        # because it has no `map_svg.py` at all.
        #
        # Three decisions, each measured:
        #
        #   the browser draws      `/compare` is the only live-computed page (0.52 s for four companies,
        #                          ~0.15 s each uncached); layout is presentation, not query work
        #   five metrics, five axes  devices run to six figures and PMA approvals to three, so one axis would
        #                          make the PMA bar invisible - and ranking them together asserts a trade-off
        #                          nobody measured
        #   the table stays        with no JavaScript, or a crawler, the table is the page
        from . import groups as _chart_groups
        from .groups_chart import chart_page as _chart_page
        from .groups_chart import overlap as _chart_overlap
        from . import groups_chart as _chart_codes

        store = _store()
        if store is None:
            return HTMLResponse(layout(title="前十家并排 · MedRadar", active="company",
                                       body=gap_note("device_not_in_udi_register")), status_code=503)
        rows: list[dict[str, Any]] = []
        codes: dict[str, set[str]] = {}
        try:
            for group in _chart_groups.GROUPS:
                data = _chart_groups.summary(store, group)
                # Round 306, found by opening the page in a browser and reading the payload: five groups came
                # through as `studies: 0, type: number`, so the chart drew them a zero-length bar labelled 0 -
                # the same falsehood round 296 removed from the group page, leaking back in through the new
                # page. 碧迪 / 雅培 / 西门子医疗 / 百特 / GE 医疗 have **twelve query keys between them and not
                # one has ever been harvested**, so `None` (「— 未采集」) is the true value and 0 is not.
                queries = data.get("queries") or []
                harvested = any(item.get("searched") is not False for item in queries)
                rows.append({
                    "key": group.key, "label": group.label,
                    "devices": data.get("devices"),
                    "clearances": data.get("clearances"),
                    "pma": (data.get("pma") or {}).get("numbers"),
                    "failures": (data.get("failures") or {}).get("total"),
                    "studies": data.get("studies") if harvested else None,
                    # Round 329. The per-entity sentence on the chart page divides by this. `summary()` already
                    # returns it; the row did not carry it, so the division had no denominator.
                    "entities": data.get("entities_count"),
                })
                # Round 309. The overlap matrix needs each group's product codes, and that is a second pass over
                # `udi_device` - measured 1.9 s for ten groups, so it rides along with the summary rather than
                # being a second route with its own cache.
                codes[group.label] = _chart_codes.product_codes(store, group)
        finally:
            store.close()
        # Round 311. The depth table comes from a snapshot, not a request: one scan of `udi_device` is 21.8 s.
        # `tools/build_overlap_snapshot.py` writes it beside `map_page.json` and the nightly refreshes it. An
        # absent file is passed through as `None` so the page can say 「还没算过」 rather than render nothing -
        # a reader must be able to tell 「nothing overlaps」 from 「nobody ran the tool」.
        depth: dict[str, Any] | None = None
        depth_at = ""
        snapshot_path = Path(str(getattr(service.paths, "root", ""))) / "overlap_depth.json"
        if snapshot_path.is_file():
            try:
                loaded = json.loads(snapshot_path.read_text(encoding="utf-8"))
                if isinstance(loaded, Mapping):
                    depth = dict(loaded)
                    depth_at = str(loaded.get("snapshot_at") or "")
            except (OSError, ValueError):
                depth = None
        return HTMLResponse(_chart_page(rows=rows, overlap_result=_chart_overlap(codes),
                                        depth=depth, depth_at=depth_at))

    # Canonical requests, in the order a first reader is likely to need them. Each one goes through
    # cached(), so the page is rendered once at startup instead of on the first click.
    # Only the pages that are expensive cold. Measured on the 2-vCPU box: priming all seven made the
    # first requests *slower* (compare 4.6 s, radar 3.9 s) because the warm-up thread was competing with
    # them for both cores. home, areas and map answer in 0.27-0.39 s cold and need nothing.
    global _AREA_PRIMER
    _AREA_PRIMER = area_view
    _PAGE_ROUTES.clear()
    _PAGE_ROUTES.update({
        "sources": lambda: sources_view(),
        "radar": lambda: radar_view(),
        "company": lambda: company_view("Medtronic"),
        # The cache key is built from the raw q values, so the priming call must use the shape a browser
        # sends: one comma-separated string. Passing two list items produced the key "Medtronic|Stryker"
        # while the page asks for "Medtronic,Stryker" - primed under a name nobody requests.
        "compare": lambda: compare_view(["Medtronic,Stryker"]),
    })

    try:
        from .flagship_pages import register as _register_flagship
        _register_flagship(router)
    except Exception as _error:  # noqa: BLE001 - other routes must still mount
        quiet.note("pages_router@flagship", _error)

    try:
        from .event_library import register as _register_event_library
        _register_event_library(router)
    except Exception as _error:  # noqa: BLE001 - the event library must not break other routes
        quiet.note("pages_router@event_library", _error)

    try:
        from .intel_audit import register as _register_intel_audit
        _register_intel_audit(router)
    except Exception as _error:  # noqa: BLE001 - the internal audit centre must not break other routes
        quiet.note("pages_router@intel_audit", _error)

    @router.get("/demo", response_class=HTMLResponse)
    def demo_view() -> Any:
        """Guided SHOWCASE-002 demo page; real products and production pages only."""
        from .front import demo_screen
        return HTMLResponse(demo_screen())

    return router


__all__ = ["CSS", "device_dossier", "esc", "gap_note", "landing", "layout", "map_page",
           "pages_router", "sources_page"]
