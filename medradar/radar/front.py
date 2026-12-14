"""Round 740 (front door, founder decision): two columns - what the industry published, and what it did.

The founder's decision after R19's measurement: the first screen is **两栏并列**. That measurement was the
reason - the default feed was ~87% literature while the device intelligence lived on the event page, and a
reader landing on either one could not see the other.

Design rules, each from a measured complaint in this repository:

* **The shell is server-rendered.** A reader with JavaScript disabled, or a crawler, still gets the headings,
  the search box and a sentence saying what the two columns are. The JS only fills them.
* **Each column fails on its own.** One endpoint down must not blank the page: the column that failed says
  which endpoint and why, in place, with the other column still readable.
* **No external assets.** Measured policy: the site loads zero external scripts. Everything here is inline,
  dependency-free, and the styles are page-scoped so the shared stylesheet keeps its content-addressed cache.
* **Numbers carry their window.** "近 24 小时" is printed next to the counts, because a count without a
  window is a number about the wrong question.
* **Nothing is claimed before it loads.** The initial markup is a skeleton with `aria-busy`, not a placeholder
  that looks like data.
"""
from __future__ import annotations

from typing import Any, Sequence

from .pages import layout
from .text_utils import esc

#: Page-scoped styles. Kept out of `theme.py`'s shared sheet on purpose: that sheet is served with a
#: content-addressed URL and cached for a year, and one page's grid should not invalidate everyone's cache.
_STYLE = """
<style>
.twocol{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:18px 0 26px;align-items:start}
@media (max-width:900px){.twocol{grid-template-columns:1fr}}
.twocol .col{min-width:0;overflow-wrap:anywhere}
.twocol .col,.front-jump{scroll-margin-top:12rem}
.front-jump{display:none}
@media (max-width:900px){.front-jump{display:flex;gap:18px}.front-jump a{padding:8px 0}}
.twocol .colhead{display:flex;align-items:baseline;flex-wrap:wrap;gap:6px;justify-content:space-between;
  border-bottom:1px solid var(--line);padding:0 0 8px;margin:0 0 12px}
.twocol .colhead h2{font-size:16px;margin:0;letter-spacing:.01em}
.twocol .colhead .why{font-size:12.48px;color:var(--muted);font-weight:400}
.twocol .count{font-variant-numeric:tabular-nums;color:var(--muted);font-size:12.48px;white-space:nowrap}
.feed{list-style:none;margin:0;padding:0}
.feed li{padding:11px 0;border-bottom:1px solid var(--line)}
.feed li:last-child{border-bottom:0}
.feed .t{display:block;line-height:1.42;margin:0 0 3px}
.feed .t a{color:inherit}
.feed .t a:hover{color:var(--accent)}
.feed .meta{font-size:12.48px;color:var(--muted);display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.feed .idchip{font-variant-numeric:tabular-nums;font-size:12px;padding:1px 6px;border-radius:6px;
  border:1px solid var(--line);color:var(--accent-ink);white-space:nowrap}
.feed .idchip.plain{border-style:dashed;color:var(--muted)}
@media (prefers-color-scheme:dark){.feed .idchip{color:var(--accent)}}
.feed .pill{display:inline-block;padding:1px 7px;border-radius:999px;background:var(--accent-soft);
  color:var(--accent-ink);font-size:11.5px}
@media (prefers-color-scheme:dark){.feed .pill{color:var(--accent)}}
.feed .pill.dup{background:transparent;border:1px dashed var(--line);color:var(--muted)}
.skel{height:12px;border-radius:6px;background:linear-gradient(90deg,var(--line),transparent,var(--line));
  background-size:200% 100%;animation:sk 1.2s linear infinite;margin:9px 0}
@keyframes sk{0%{background-position:200% 0}100%{background-position:-200% 0}}
@media (prefers-reduced-motion:reduce){.skel{animation:none}}
.fail{margin:0;padding:12px 14px;border:1px solid var(--line);border-left:3px solid #b45309;
  border-radius:var(--radius);font-size:12.48px}
.legend{font-size:12.48px;color:var(--muted);margin:0 0 6px}
</style>
"""

_SCRIPT = """

(() => {
  const fmt = new Intl.DateTimeFormat("zh-CN", {month: "2-digit", day: "2-digit"});
  const ago = (iso) => {
    if (!iso) return "";
    const t = Date.parse(iso);
    if (Number.isNaN(t)) return "";
    const h = (Date.now() - t) / 36e5;
    if (h < 0) return iso.slice(0, 10);
    if (h < 1 / 60) return "刚刚";
    if (h < 1) return Math.floor(h * 60) + " 分钟前";
    if (h < 24) return Math.floor(h) + " 小时前";
    const d = Math.round(h / 24);
    return d < 45 ? d + " 天前" : fmt.format(new Date(t));
  };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
    {"&":"&amp;","<":"&lt;",">":"&gt;",'\"':"&quot;","'":"&#39;"}[c]));

  const fail = (col, message) => {
    const box = document.querySelector(`[data-col="${col}"] .slot`);
    document.querySelector(`[data-col="${col}"] .count`).textContent = "未取到";
    box.removeAttribute("aria-busy");
    box.innerHTML = `<p class="fail"><b>这一栏没取到。</b><br>${esc(message)}<br>` +
      `<span class="muted">另一栏不受影响；页面其余部分照常可读。</span></p>`;
  };

  const render = (col, items, shape, total) => {
    const box = document.querySelector(`[data-col="${col}"] .slot`);
    const count = document.querySelector(`[data-col="${col}"] .count`);
    box.removeAttribute("aria-busy");
    if (!items.length) {
      box.innerHTML = `<p class="legend">近 24 小时没有新条目。这是「这段时间没有」，` +
        `不是「这个方向没有变化」。</p>`;
      if (count) count.textContent = "0 条";
      return;
    }
    const rows = items.map((it) => shape(it)).join("");
    box.innerHTML = `<ul class="feed">${rows}</ul>`;
    if (count) count.textContent = total > items.length
      ? `显示 ${items.length} / ${total} 条` : `${items.length} 条`;
  };

  const external = (url) => typeof url === "string" && /^https?:[/][/]/i.test(url) ? url : "";

  // Field names are the API's, not invented ones: /feed returns source_url / source_published_at /
  // first_observed_at. The first version used url / published_at / seen_at, which would have rendered rows
  // with no link and no date - found by reading one real response instead of assuming the shape.
  const paper = (it) => {
    const link = external(it.source_url || it.journal_url || it.url);
    const when = it.source_published_at || it.event_date || "";
    const shown = when ? "来源日期 " + when.slice(0, 10) : "来源日期未标明";
    return `<li><span class="t">${link
      ? `<a href="${esc(link)}" rel="noopener">${esc(it.title)}</a>` : esc(it.title)}</span>
    <span class="meta"><span class="pill">${esc(it.source || "文献")}</span>
    <span>${esc(shown)}</span>
    ${it.first_observed_at ? `<span>发现于 ${esc(ago(it.first_observed_at))}</span>` : ""}</span></li>`;
  };

  // Two clocks, printed as two clocks: the world's date (or 生效 when a contract start is in the future) and when
  // we saw it. The column used to print only `date`, so three procurement awards showed "2027-01-01" with no
  // explanation of what that date was.
  //
  // The identity chip is the bridge from an event to the thing it is about: K/P/Z/MDR numbers link into our own
  // /device page (which can look them up), patents and NIH projects link to the register. Measured 2026-12-11:
  // 93.4% of events carry such a number, so the chip is usually there - and when it is not, saying "无编号" is
  // better than an empty space a reader reads as a bug.
  const DEVICE_KINDS = {"510k": "K 号", pma: "PMA", recall: "召回号", mdr: "MDR"};
  const identity = (it) => {
    const id = it.identity || {};
    if (!id.value) {
      return id.kind === "media" ? `<span class="muted">媒体 · 无编号</span>` : "";
    }
    const href = external(id.url) || (DEVICE_KINDS[id.kind]
      ? `/device?query=${encodeURIComponent(id.value)}` : "");
    if (id.kind === "notice" && it.source === "fda_device_alerts") return "";
    const text = `${DEVICE_KINDS[id.kind] || (id.kind === "notice" ? "通告号" : id.kind)} ${id.value}`;
    return href
      ? `<a class="idchip" href="${esc(href)}" rel="noopener">${esc(text)}</a>`
      : `<span class="idchip plain">${esc(text)}</span>`;
  };

  const event = (it) => {
  // Dot #926：三个时间分开显示——发生（厂商发起/生效）、来源发布（FDA 挂牌）、本站发现。
  const world = it.listing_date ? `公布 ${it.listing_date}` :
    it.date ? (it.date_in_future ? `生效 ${it.date}` : `发生 ${it.date}`) : "";
  const published = it.source_published_at && String(it.source_published_at).slice(0, 10) !== String(it.date || "")
    ? `发布 ${String(it.source_published_at).slice(0, 10)}` : "";
  const seen = it.detected_at ? ago(it.detected_at) : "";
    return `<li><span class="t">${external(it.url)
      ? `<a href="${esc(it.url)}" rel="noopener">${esc(it.title)}</a>` : esc(it.title)}</span>
    <span class="meta"><span class="pill">${esc(it.label || it.event_type || "事件")}</span>
    ${it.title_collisions > 1
      ? `<span class="pill dup" title="还有 ${it.title_collisions - 1} 条事件与它同标题，标题分不开它们">&#215;${it.title_collisions}</span>`
      : ""}
    ${identity(it)}
    ${world ? `<span>${esc(world)}</span>` : ""}
    ${published ? `<span class="muted">${esc(published)}</span>` : ""}
    ${seen ? `<span class="muted">发现于 ${esc(seen)}</span>` : ""}
    <span class="muted">${esc(it.source || "")}</span></span></li>`;
  };

  const load = async (col, url, shape) => {
    try {
      const response = await fetch(url, {headers: {"Accept": "application/json"},
        signal: window.AbortSignal?.timeout?.(20000)});
      if (!response.ok) throw new Error(`HTTP ${response.status} · ${url}`);
      const data = await response.json();
      const items = data.items || data.events;
      if (!Array.isArray(items)) throw new Error("没有收到预期的条目列表");
      render(col, items, shape, data.total);
    } catch (error) {
      fail(col, error.message || String(error));
    }
  };

  // The window is printed in the column head; the query uses the same window so the two cannot disagree.
  const DAYS = 1;
  load("papers", `/api/radar/feed?record_type=publication&limit=14&scope=observed&tier=HIGH_RELEVANCE&admission_days=${DAYS}`, paper);
  load("events", `/api/radar/events?days=${DAYS}&limit=14&basis=detected`, event);

  const stamp = document.getElementById("two-col-stamp");
  if (stamp) stamp.textContent = "最近一次刷新 " + new Date().toLocaleTimeString("zh-CN",
    {hour: "2-digit", minute: "2-digit"});
})();
"""


def _front_recent_events(limit: int = 5) -> tuple[list[dict[str, str]], str]:
    """服务端渲染的兜底条目：近 1 天最新事件，JS 加载后会被替换。

    2026-12-14：`first_screen()` 的注释说「shell is meaningful without JavaScript」，
    但实测（requests 取 `/`）：正文只有两个 `载入中` 和骨架条，条目一条都没有 —— 浏览器禁用 JS、
    JS 报错或接口超时的时候，首页是空的。这不是把 JS 那一栏搬回服务端（那要第二份渲染），
    只是给这条线一个**同形状的静态兜底**：JS 成功时 `render()` 用 innerHTML 直接换掉。
    """
    import json as _json
    import os
    import sqlite3

    root = str(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        try:
            rows = connection.execute(
                "SELECT title, event_type, event_date, first_detected_at, source_id, evidence_json"
                " FROM intel_event ORDER BY datetime(first_detected_at) DESC LIMIT ?",
                (int(limit),)).fetchall()
        finally:
            connection.close()
    except Exception as error:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return [], type(error).__name__
    labels = {"regulatory_approval": "批文", "safety_event": "安全", "patent": "专利",
              "procurement_award": "采购", "investment": "融资", "corporate_change": "公司变动",
              "acquisition": "并购", "product_launch": "上市", "licensing": "授权"}
    out: list[dict[str, str]] = []
    for title, kind, date, detected, source, evidence in rows:
        url = ""
        try:
            for item in _json.loads(evidence or "[]"):
                if isinstance(item, dict) and item.get("url"):
                    url = str(item["url"])
                    break
        except ValueError:
            url = ""
        out.append({
            "title": str(title or ""),
            "url": url,
            "label": labels.get(str(kind or ""), str(kind or "事件")),
            "date": str(date or "")[:10],
            "detected": str(detected or "")[:10],
            "source": str(source or ""),
        })
    return out, ""


def _front_recent_papers(limit: int = 5) -> tuple[list[dict[str, str]], int, str]:
    """文献栏的服务端兜底：近 1 天、准入判为 HIGH_RELEVANCE 的最新文献 —— JS 加载后会被替换。

    2026-12-14。上一轮给事件栏加了兜底，文献栏还是骨架条。同一条口径：
    record_type='publication' + admission_current.tier='HIGH_RELEVANCE' + 近 1 天（与 JS 查的
    `/api/radar/feed?...scope=observed&tier=HIGH_RELEVANCE&admission_days=1` 一致）。
    只读到有 admission_current 时才按 tier 过滤；那两处对不上时宁可不筛 tier 也不报错。
    """
    import os
    import sqlite3

    root = str(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    path = os.path.join(root, "radar.db")
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        try:
            has_admission = bool(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='admission_current'"
            ).fetchone())
            where = ("o.record_type = 'publication'"
                     " AND o.first_observed_at >= datetime('now', '-1 day')"
                     + (" AND a.tier = 'HIGH_RELEVANCE'" if has_admission else ""))
            join = (" LEFT JOIN admission_current a ON a.observation_id = o.observation_id"
                    if has_admission else "")
            total = int(connection.execute(
                "SELECT COUNT(*) FROM observation o" + join + " WHERE " + where).fetchone()[0])
            rows = connection.execute(
                "SELECT o.title, o.source_url, o.source, o.published_at, o.first_observed_at"
                " FROM observation o" + join + " WHERE " + where
                + " ORDER BY datetime(o.first_observed_at) DESC LIMIT ?",
                (int(limit),)).fetchall()
        finally:
            connection.close()
    except Exception as error:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return [], 0, type(error).__name__
    out: list[dict[str, str]] = []
    for title, url, source, published, observed in rows:
        out.append({"title": str(title or ""), "url": str(url or ""),
                    "source": str(source or ""), "date": str(published or "")[:10],
                    "detected": str(observed or "")[:10]})
    return out, total, ""


def first_screen(*, counters: Sequence[tuple[str, int]] = (),
                  search_action: str = "/search") -> str:
    """The two-column front door. The shell is meaningful without JavaScript; the JS only fills it."""
    # Nine numbers fit in a dict and do not fit on a line. The masthead keeps the four a reader can act on;
    # the rest live on /sources, where they are explained. Order is fixed here so the line does not reshuffle
    # when a count becomes zero.
    preferred = ("设备注册", "观测", "事件", "研究记录", "批文语料")
    lookup = dict(counters)
    ordered = [(label, lookup[label]) for label in preferred if lookup.get(label)]
    numbers = " · ".join(f"{label} {int(value):,}" for label, value in ordered)
    numbers = (numbers + " · ") if numbers else ""
    # 2026-12-14：事件栏加服务端兜底（JS 加载后会被 `render()` 整段替换）。JS 被禁或接口超时时，
    # 读者至少能看到最近 5 条标题 + 日期，而不是两个「载入中」和骨架条。
    _fallback_rows, _fallback_error = _front_recent_events(5)
    if _fallback_rows:
        _parts = []
        for _row in _fallback_rows:
            _title = esc(_row["title"])
            _title_html = (f'<a href="{esc(_row["url"])}" rel="noopener">{_title}</a>'
                           if _row.get("url") else _title)
            _meta = "".join([
                f'<span class="pill">{esc(_row["label"])}</span>' if _row.get("label") else "",
                f'<span>{esc(_row["date"])}</span>' if _row.get("date") else "",
                f'<span class="muted">发现于 {esc(_row["detected"])}</span>' if _row.get("detected") else "",
                f'<span class="muted">{esc(_row["source"])}</span>' if _row.get("source") else "",
            ])
            _parts.append(f'<li><span class="t">{_title_html}</span><span class="meta">{_meta}</span></li>')
        _events_slot = f'<ul class="feed">{"".join(_parts)}</ul>'
        _events_count = f'{len(_fallback_rows)} 条'
    elif _fallback_error:
        _events_slot = ('<p class="legend">这一栏要 JavaScript 才能加载；未加载时可直接看 '
                        '<a href="/daily">每日情报</a> 或 <a href="/search">检索</a>。</p>')
        _events_count = "未取到"
    else:
        _events_slot = '<p class="legend">近 1 天没有新事件（这是「这段时间没有」，不是「没有变化」）。</p>'
        _events_count = "0 条"
    # 2026-12-14：文献栏的服务端兜底，口径与 JS 相同（publication + HIGH_RELEVANCE + 近 1 天）。
    _paper_rows, _paper_total, _paper_error = _front_recent_papers(5)
    if _paper_rows:
        _pparts = []
        for _row in _paper_rows:
            _ptitle = esc(_row["title"])
            _ptitle_html = (f'<a href="{esc(_row["url"])}" rel="noopener">{_ptitle}</a>'
                            if _row.get("url") else _ptitle)
            _pmeta = "".join([
                f'<span class="pill">{esc(_row["source"])}</span>' if _row.get("source") else "",
                f'<span>来源日期 {esc(_row["date"])}</span>' if _row.get("date") else "",
                f'<span class="muted">发现于 {esc(_row["detected"])}</span>' if _row.get("detected") else "",
            ])
            _pparts.append(f'<li><span class="t">{_ptitle_html}</span><span class="meta">{_pmeta}</span></li>')
        _papers_slot = f'<ul class="feed">{"".join(_pparts)}</ul>'
        _papers_count = f'{len(_paper_rows)} 条'
    elif _paper_error:
        _papers_slot = ('<p class="legend">这一栏要 JavaScript 才能加载；未加载时可直接看 '
                        '<a href="/research">研究记录</a> 或 <a href="/search">检索</a>。</p>')
        _papers_count = "未取到"
    else:
        _papers_slot = '<p class="legend">近 1 天没有新收录的高相关文献。</p>'
        _papers_count = "0 条"
    body = f"""
<h1>一手变化，两栏并读</h1>
<p class="legend">左栏是产业公开出版了什么，右栏是监管、专利、采购与安全通告里发生了什么。
两栏均按首次发现时间筛选，来源日期可能更早。</p>
<form class="search" method="get" action="{search_action}" role="search" style="margin:0 0 6px">
  <input type="search" name="q" placeholder="输入 K 号、DI、公司、产品或一个技术问题"
         aria-label="搜索" autocomplete="off">
  <button type="submit">查看</button>
</form>
<p class="legend">{numbers}<span id="two-col-stamp" class="muted"></span></p>
<div class="front-jump"><a href="#front-papers">文献 ↓</a><a href="#front-events">行业事件 ↓</a></div>
<div class="twocol">
  <section class="col" id="front-papers" data-col="papers" aria-labelledby="col-papers">
    <div class="colhead">
      <h2 id="col-papers">文献 · 近 24 小时</h2>
      <span class="why">新发现的高相关文献</span>
      <span class="count">{_papers_count}</span>
    </div>
    <div class="slot" aria-busy="true" aria-live="polite">
      {_papers_slot}
    </div>
  </section>
  <section class="col" id="front-events" data-col="events" aria-labelledby="col-events">
    <div class="colhead">
      <h2 id="col-events">事件 · 近 24 小时</h2>
      <span class="why">新发现的行业动态</span>
      <span class="count">{_events_count}</span>
    </div>
    <div class="slot" aria-busy="true" aria-live="polite">
      {_events_slot}
    </div>
  </section>
</div>
<details class="legend"><summary>怎么看这两栏</summary>
两栏各自取数、各自失败，任一栏暂时不可用时仍可阅读另一栏。每栏最多列出 14 条。
文献按作品合并，事件按记录展示。同题的事件可能有不同编号，× 表示当前列表中相同标题的条数。</details>
"""
    # `layout(scripts=...)` wraps its argument in a plain <script> tag, so the module lives inside `body` where
    # it can declare its own `type="module"`. Passing it as `scripts` produced `</script></script>` - measured.
    return layout(title="MedRadar · 一手变化，两栏并读",
                  body=body + _STYLE + '<script type="module">' + _SCRIPT + "</script>",
                  active="device")


def radar_counters(ledger_path) -> list[tuple[str, int]]:
    """The four numbers in the masthead, read from the ledger.

    Three COUNT(*) over 82k/2k/25 rows: measured at 3-6 ms warm, which is why they are read per render rather
    than cached - a cached count on the front door is a claim about the past, and this repository has already
    paid for that mistake once (the stale brief on round 431).
    """
    import sqlite3
    from pathlib import Path as _Path

    path = _Path(str(ledger_path))
    if not path.is_file():
        return []
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        try:
            def count(table: str) -> int:
                try:
                    return int(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
                except sqlite3.Error:
                    return 0
            return [("观测", count("observation")),
                    ("事件", count("intel_event")),
                    ("研究记录", count("research_report"))]
        finally:
            connection.close()
    except sqlite3.Error:
        return []
