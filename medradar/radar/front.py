"""The daily intelligence front door.

FRONTEND EXPERIENCE EVOLUTION-001 changes the editorial order, not the event contract. The previous front door used
arrival order, so a batch of old patents could occupy every visible row while a current product clearance sat below it.
The page now gives product/company changes the lead, keeps safety and patents in named lanes, and puts research paths
beside the news. Every statement still comes from the existing APIs.

Design rules:

* **The shell is server-rendered.** Search, the daily brief and research routes work without JavaScript.
* **Each lane fails on its own.** A failed literature request never blanks the event desk.
* **No external assets.** The page remains a server response plus one inline, dependency-free module.
* **Two clocks stay separate.** Source/event dates and MedRadar's first-detection time are labelled independently.
* **Importance is read, not invented.** Existing event types control placement; existing importance breaks ties.
* **Nothing pretends to be data before it loads.** Loading, empty and failure states remain explicit.
"""
from __future__ import annotations

from typing import Any, Sequence

from .pages import layout
from .text_utils import esc

#: Page-scoped styles stay out of the shared, content-addressed stylesheet until another page reuses the components.
_STYLE = """
<style>
.front-page{padding-top:26px;--front-paper:var(--bg);--front-ink:var(--fg);--front-rule:var(--line-strong)}
.front-masthead{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(240px,.55fr);gap:40px;
  padding:0 0 24px;border-bottom:2px solid var(--front-ink)}
.front-kicker{margin:0 0 14px;font:600 11px/1.4 var(--mono);letter-spacing:.12em;text-transform:uppercase;
  color:var(--accent-ink);max-width:none}
.front-masthead h1{font-size:clamp(29px,3.5vw,44px);line-height:1.16;max-width:20ch;margin:0 0 14px;
  letter-spacing:-.035em}
.front-nowrap{display:inline-block}
.front-deck{font-size:17px;line-height:1.7;max-width:64ch;color:var(--fg-soft);margin:0}
.front-edition{border-left:1px solid var(--front-rule);padding-left:20px;align-self:end}
.front-edition p{font-size:13px;color:var(--muted);margin:0 0 7px;max-width:none}
.front-edition .front-day{font:600 14px/1.5 var(--mono);color:var(--fg);font-variant-numeric:tabular-nums}
.front-edition a{font-weight:650}
.front-lead-grid{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(290px,.8fr);gap:44px;
  padding:28px 0 30px;align-items:start}
.front-lead-label,.front-section-label{margin:0 0 10px;font:650 11px/1.4 var(--mono);letter-spacing:.09em;
  color:var(--muted);text-transform:uppercase;max-width:none}
.front-lead-story{padding:0 0 4px;border-top:1px solid var(--front-ink)}
.front-lead-story .front-lead-label{padding-top:12px}
.front-lead-story .t{display:block;font-size:clamp(22px,2.25vw,31px);font-weight:720;line-height:1.28;
  letter-spacing:-.024em;margin:0 0 16px;max-width:28ch}
.front-lead-story .t a{color:var(--fg)}
.front-lead-story .meta{font-size:13px}
.front-research{border-top:1px solid var(--front-ink);padding-top:12px}
.front-research h2{font-size:18px;margin:0 0 12px;padding:0;border:0;letter-spacing:-.01em}
.front-search-note{font-size:13px;color:var(--muted);margin:0 0 12px;max-width:none}
form.search.front-search{display:flex;gap:8px;margin:0 0 14px;flex-wrap:nowrap}
.front-search input{min-height:44px;padding:10px 12px;border-radius:4px;background:var(--card)}
.front-search button{min-height:44px;padding:10px 16px;border-radius:4px}
.front-research-links{margin:4px 0 0;padding:0;list-style:none}
.front-research-links li{border-top:1px solid var(--line)}
.front-research-links a{display:flex;justify-content:space-between;gap:14px;padding:10px 0;color:var(--fg);
  min-height:44px;align-items:center}
.front-research-links a:hover{color:var(--accent);text-decoration:none}
.front-research-links small{display:block;color:var(--muted);font-size:12px;margin-top:1px}
.front-research-links .arrow{font-family:var(--mono);color:var(--accent);flex:0 0 auto}
.front-briefbar{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap;
  border-top:1px solid var(--front-rule);border-bottom:1px solid var(--front-rule);padding:12px 0;margin:0 0 28px}
.front-briefbar a{font-weight:700;color:var(--fg)}
.front-briefbar a:hover{color:var(--accent)}
.front-summary{font-size:12.5px;color:var(--muted);font-variant-numeric:tabular-nums}
.twocol{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);gap:44px;margin:0 0 28px;align-items:start}
@media (max-width:900px){.twocol{grid-template-columns:1fr}}
.twocol .col{min-width:0;overflow-wrap:anywhere}
.twocol .col,.front-jump{scroll-margin-top:12rem}
.front-jump{display:none}
@media (max-width:900px){.front-jump{display:flex;gap:18px}.front-jump a{padding:8px 0;min-height:44px}}
.twocol .colhead{display:grid;grid-template-columns:1fr auto;gap:4px 16px;align-items:baseline;
  border-top:2px solid var(--front-ink);border-bottom:1px solid var(--line);padding:12px 0 10px;margin:0 0 4px}
.twocol .colhead h2{font-size:19px;margin:0;letter-spacing:-.01em;padding:0;border:0}
.twocol .colhead .why{grid-column:1;font-size:12.5px;color:var(--muted);font-weight:400}
.twocol .count{grid-column:2;grid-row:1 / span 2;font-variant-numeric:tabular-nums;color:var(--muted);
  font-size:12px;white-space:nowrap}
.feed-group{margin:0 0 18px}
.feed-group>h3{font:650 11px/1.4 var(--mono);letter-spacing:.1em;color:var(--muted);margin:18px 0 2px;
  padding:0;text-transform:uppercase}
.feed{list-style:none;margin:0;padding:0}
.feed li,.front-story{padding:14px 0;border-bottom:1px solid var(--line)}
.feed li:last-child{border-bottom:0}
.feed .t{display:block;font-size:16px;font-weight:650;line-height:1.48;margin:0 0 7px;letter-spacing:-.006em}
.feed .t a{color:var(--fg)}
.feed .t a:hover,.front-lead-story .t a:hover{color:var(--accent);text-decoration:underline}
.feed .meta,.front-story .meta{font-size:12px;color:var(--muted);display:flex;gap:5px 10px;flex-wrap:wrap;
  align-items:center;line-height:1.55}
.feed .kind,.front-story .kind{color:var(--accent-ink);font-weight:700}
.feed .source,.front-story .source{font-family:var(--mono);font-size:11px}
.feed .meta>span+span:not(.idchip)::before,.front-lead-story .meta>span+span:not(.idchip)::before{
  content:"·";margin-right:10px;color:var(--line-strong)}
.feed .idchip{font-variant-numeric:tabular-nums;font-size:11px;padding:1px 5px;border-radius:3px;
  border:1px solid var(--line);color:var(--accent-ink);white-space:nowrap}
.feed .idchip.plain{border-style:dashed;color:var(--muted)}
.feed .dup{color:var(--muted);border:1px dashed var(--line);padding:0 4px}
.front-topic{color:var(--fg-soft)}
.skel{height:10px;border-radius:2px;background:linear-gradient(90deg,var(--line),transparent,var(--line));
  background-size:200% 100%;animation:sk 1.2s linear infinite;margin:12px 0}
@keyframes sk{0%{background-position:200% 0}100%{background-position:-200% 0}}
@media (prefers-reduced-motion:reduce){.skel{animation:none}}
.fail{margin:12px 0;padding:12px 0;border-top:1px solid var(--warn);border-bottom:1px solid var(--line);
  font-size:13px;max-width:65ch}
.legend{font-size:12.5px;color:var(--muted);margin:12px 0 6px}
.front-method{border:0;border-top:1px solid var(--line);border-radius:0;background:transparent;padding:12px 0 0}
.front-method summary{min-height:36px}
.front-method p{font-size:13px;line-height:1.7}
.front-inventory{font-size:11.5px;color:var(--muted);margin:14px 0 0;max-width:none}
@media(max-width:760px){
  .front-page{padding-top:18px}
  .front-masthead,.front-lead-grid{grid-template-columns:1fr;gap:22px}
  .front-masthead h1{font-size:31px;max-width:20ch}
  .front-deck{font-size:16px}
  .front-edition{border-left:0;border-top:1px solid var(--line);padding:12px 0 0}
  .front-lead-grid{padding:22px 0 24px}
  .front-lead-story .t{font-size:24px;max-width:none}
  .twocol{gap:28px}
  .front-briefbar{gap:8px}
  form.search.front-search{flex-wrap:wrap}
  .front-search input{flex-basis:100%}
  .front-search button{width:100%}
}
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
    {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const external = (url) => typeof url === "string" && /^https?:[/][/]/i.test(url) ? url : "";
  const node = (selector) => document.querySelector(selector);

  const fail = (col, message) => {
    const box = node(`[data-col="${col}"] .slot`);
    const count = node(`[data-col="${col}"] .count`);
    if (count) count.textContent = "未取到";
    if (!box) return;
    box.removeAttribute("aria-busy");
    box.innerHTML = `<p class="fail"><b>这一栏没取到。</b><br>${esc(message)}<br>` +
      `<span class="muted">另一栏不受影响；页面其余部分照常可读。</span></p>`;
    if (col === "events") {
      const lead = node("[data-front-lead]");
      if (lead) lead.innerHTML = '<p class="legend">事件流暂不可用；<a href="/daily">先读今日完整简报</a>。</p>';
    }
  };

  const empty = (col) => {
    const box = node(`[data-col="${col}"] .slot`);
    const count = node(`[data-col="${col}"] .count`);
    box.removeAttribute("aria-busy");
    box.innerHTML = `<p class="legend">近 24 小时没有新条目。这是「这段时间没有」，不是「这个方向没有变化」。</p>`;
    if (count) count.textContent = "0 条";
  };

  const paper = (it) => {
    const link = external(it.source_url || it.journal_url || it.url);
    const when = it.source_published_at || it.event_date || "";
    const shown = when ? "来源日期 " + when.slice(0, 10) : "来源日期未标明";
    const topics = Array.isArray(it.technology_topics) ? it.technology_topics.slice(0, 2) : [];
    const topicText = topics.map(t => t.label_zh || t.label_en).filter(Boolean).join(" · ");
    return `<li><span class="t">${link
      ? `<a href="${esc(link)}" rel="noopener">${esc(it.title)}</a>` : esc(it.title)}</span>
    <span class="meta"><span class="kind">${esc(it.source || "文献")}</span>
    ${topicText ? `<span class="front-topic" title="规则主题关联，不代表企业能力确认">${esc(topicText)}</span>` : ""}
    <span>${esc(shown)}</span>
    ${it.first_observed_at ? `<span>首次发现 ${esc(ago(it.first_observed_at))}</span>` : ""}</span></li>`;
  };

  const DEVICE_KINDS = {"510k": "K 号", pma: "PMA", recall: "召回号", mdr: "MDR"};
  const identity = (it) => {
    const id = it.identity || {};
    if (!id.value) return id.kind === "media" ? `<span class="muted">媒体 · 无编号</span>` : "";
    if (id.kind === "notice" && it.source === "fda_device_alerts") return "";
    let href = external(id.url) || (DEVICE_KINDS[id.kind]
      ? `/device?query=${encodeURIComponent(id.value)}` : "");
    // Some event payloads carry a duplicated patent prefix in identity.url. The event's own URL already resolves;
    // prefer it only when it contains the exact patent identifier. Never construct or repair an unrelated identity.
    const eventUrl = external(it.url);
    if (id.kind === "patent" && eventUrl && eventUrl.includes(String(id.value))) href = eventUrl;
    const text = `${DEVICE_KINDS[id.kind] || (id.kind === "notice" ? "通告号" : id.kind)} ${id.value}`;
    return href ? `<a class="idchip" href="${esc(href)}" rel="noopener">${esc(text)}</a>`
      : `<span class="idchip plain">${esc(text)}</span>`;
  };

  const story = (it, lead = false) => {
    // Dot #926：发生/生效、来源发布和本站首次发现是三个不同的时钟。
    const world = it.listing_date ? `公布 ${it.listing_date}` :
      it.date ? (it.date_in_future ? `生效 ${it.date}` : `来源日期 ${it.date}`) : "来源日期未标明";
    const published = it.source_published_at && String(it.source_published_at).slice(0, 10) !== String(it.date || "")
      ? `发布 ${String(it.source_published_at).slice(0, 10)}` : "";
    const seen = it.detected_at ? `首次发现 ${ago(it.detected_at)}` : "首次发现时间未标明";
    const title = external(it.url) ? `<a href="${esc(it.url)}" rel="noopener">${esc(it.title)}</a>` : esc(it.title);
    const tag = lead ? "article" : "li";
    return `<${tag} class="${lead ? "front-lead-story" : "front-story"}">
      ${lead ? '<p class="front-lead-label">今日首条 · 产品与企业变化优先</p>' : ""}
      <span class="t">${title}</span>
      <span class="meta"><span class="kind">${esc(it.label || it.event_type || "事件")}</span>
      ${it.title_collisions > 1 ? `<span class="dup" title="相同标题的事件数">×${it.title_collisions}</span>` : ""}
      ${identity(it)}<span>${esc(world)}</span>
      ${published ? `<span class="muted">${esc(published)}</span>` : ""}
      <span>${esc(seen)}</span><span class="source">${esc(it.source || "")}</span></span></${tag}>`;
  };

  const typeRank = (it) => {
    const type = String(it.event_type || "");
    if (["product_launch", "product_clearance", "new_product", "product_upgrade"].includes(type)) return 0;
    if (["regulatory_clearance", "regulatory_approval", "pma", "510k", "fda_510k_clearance", "fda_pma_approval", "fda_de_novo"].includes(type)) return 0.5;
    if (["corporate_change", "acquisition", "investment", "licensing", "financing", "partnership", "clinical_result", "clinical_trial_started", "clinical_trial_results", "clinical_trial_status_change"].includes(type)) return 1;
    if (["safety_event", "product_recall", "safety_alert", "adverse_event_signal", "recall"].includes(type)) return 2;
    if (type === "patent") return 3;
    return 1.5;
  };
  const isOffTopic = (it) => it.focus === "off_topic";
  const sourceRank = (it) => {
    const source = String(it.source || "").toLowerCase();
    if (/medtech|massdevice|medicaldevice|fierce/.test(source)) return 0;
    if (/prnews|businesswire|globenewswire/.test(source)) return 2;
    return 1;
  };
  const rankedEvents = (items) => [...items].sort((a, b) => {
    const focus = Number(isOffTopic(a)) - Number(isOffTopic(b));
    if (focus) return focus;
    const lane = typeRank(a) - typeRank(b);
    if (lane) return lane;
    const importance = Number(b.importance || 0) - Number(a.importance || 0);
    if (importance) return importance;
    const source = sourceRank(a) - sourceRank(b);
    if (source) return source;
    return String(b.detected_at || "").localeCompare(String(a.detected_at || ""));
  });
  const group = (label, items) => items.length ? `<section class="feed-group"><h3>${esc(label)}</h3>` +
    `<ul class="feed">${items.map(it => story(it)).join("")}</ul></section>` : "";

  const renderPapers = (data) => {
    const items = data.items || [];
    if (!items.length) { empty("papers"); return; }
    const box = node('[data-col="papers"] .slot');
    box.removeAttribute("aria-busy");
    box.innerHTML = `<ul class="feed">${items.map(paper).join("")}</ul>`;
    const count = node('[data-col="papers"] .count');
    count.textContent = data.total > items.length ? `显示 ${items.length} / ${data.total} 条` : `${items.length} 条`;
  };

  const renderEvents = (data) => {
    const items = data.items || data.events || [];
    const total = Number(data.total ?? items.length);
    const summary = node("[data-front-event-summary]");
    const types = data.by_type || {};
    if (summary) {
      const parts = [`近 24 小时首次发现 ${total} 条`];
      if (types.product_launch) parts.push(`产品动态 ${types.product_launch}`);
      if (types.corporate_change) parts.push(`企业变化 ${types.corporate_change}`);
      if (types.safety_event) parts.push(`安全 ${types.safety_event}`);
      if (types.patent) parts.push(`专利 ${types.patent}`);
      summary.textContent = parts.join(" · ");
    }
    if (!items.length) {
      empty("events");
      const lead = node("[data-front-lead]");
      if (lead) lead.innerHTML = '<p class="legend">近 24 小时没有首次发现的事件。这不等于行业没有变化；请查看数据覆盖与采集状态。</p>';
      return;
    }
    const ranked = rankedEvents(items);
    const core = ranked.filter(it => !isOffTopic(it));
    if (!core.length) {
      empty("events");
      const lead = node("[data-front-lead]");
      if (lead) lead.innerHTML = '<p class="legend">近 24 小时没有通过器械相关准入的事件。这是「这段时间没有合格条目」，不是「行业没有变化」。</p>';
      return;
    }
    const leadItem = core[0];
    const remainder = core.filter(it => it !== leadItem);
    const lead = node("[data-front-lead]");
    if (lead) lead.innerHTML = story(leadItem, true);

    const businessPool = remainder.filter(it => typeRank(it) < 1.5);
    const productTypes = ["product_launch", "product_clearance", "new_product", "product_upgrade"];
    const corpTypes = ["corporate_change", "acquisition", "investment", "licensing", "financing", "partnership"];
    const productPick = businessPool.filter(it => productTypes.includes(it.event_type)).slice(0, 2);
    const corpPick = businessPool.filter(it => !productPick.includes(it) && corpTypes.includes(it.event_type)).slice(0, 2);
    const regPick = businessPool.filter(it => !productTypes.includes(it.event_type) && !corpTypes.includes(it.event_type)).slice(0, Math.max(0, 5 - productPick.length - corpPick.length));
    const business = [...productPick, ...corpPick, ...regPick];
    const other = remainder.filter(it => typeRank(it) === 1.5).slice(0, 2);
    const safety = remainder.filter(it => it.event_type === "safety_event").slice(0, 4);
    const patents = remainder.filter(it => it.event_type === "patent").slice(0, 3);
    const visible = 1 + business.length + other.length + safety.length + patents.length;
    const box = node('[data-col="events"] .slot');
    box.removeAttribute("aria-busy");
    box.innerHTML = group("产品、企业与临床", business) + group("其他行业事件", other) +
      group("安全与监管", safety) + group("知识产权", patents);
    const count = node('[data-col="events"] .count');
    count.textContent = total > visible ? `显示 ${visible} / ${total} 条` : `${visible} 条`;
  };

  const load = async (col, url, render) => {
    try {
      const response = await fetch(url, {headers: {"Accept": "application/json"},
        signal: window.AbortSignal?.timeout?.(20000)});
      if (!response.ok) throw new Error(`HTTP ${response.status} · ${url}`);
      const data = await response.json();
      const items = data.items || data.events;
      if (!Array.isArray(items)) throw new Error("没有收到预期的条目列表");
      render(data);
    } catch (error) {
      fail(col, error.message || String(error));
    }
  };

  // Both lanes share one observed-time window. The event request reads the full bounded window before placing lanes;
  // the first 14 arrival-ordered rows hid current product news behind a same-source patent backlog.
  const DAYS = 1;
  load("papers", `/api/radar/feed?record_type=publication&limit=8&scope=observed&tier=HIGH_RELEVANCE&admission_days=${DAYS}`, renderPapers);
  load("events", `/api/radar/events?days=${DAYS}&limit=200&basis=detected`, renderEvents);

  const now = new Date();
  const stamp = document.getElementById("two-col-stamp");
  if (stamp) stamp.textContent = "页面载入 " + now.toLocaleTimeString("zh-CN",
    {hour: "2-digit", minute: "2-digit"});
  const day = document.getElementById("front-day");
  if (day) day.textContent = now.toLocaleDateString("zh-CN", {year:"numeric", month:"long", day:"numeric", weekday:"long"});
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
            columns = {row[1] for row in connection.execute("PRAGMA table_info(intel_event)")}
            summary_sql = "summary" if "summary" in columns else "''"
            rows = connection.execute(
                "SELECT title, event_type, event_date, first_detected_at, source_id, evidence_json,"
                " " + summary_sql + " FROM intel_event WHERE datetime(first_detected_at) BETWEEN datetime('now', '-1 day') AND datetime('now') ORDER BY datetime(first_detected_at) DESC LIMIT 5000",
                ()).fetchall()
        finally:
            connection.close()
    except Exception as error:  # noqa: BLE001 - a missing ledger is not a reason to fail the page
        return [], type(error).__name__
    labels = {"regulatory_approval": "批文", "safety_event": "安全", "patent": "专利",
              "procurement_award": "采购", "investment": "融资", "corporate_change": "公司变动",
              "acquisition": "并购", "product_launch": "上市", "licensing": "授权"}
    from .event_focus import classify_event
    from .event_selection import select_balanced
    candidates: list[dict[str, str]] = []
    for title, kind, date, detected, source, evidence, summary in rows:
        focus = classify_event({"source_id": source, "title": title, "summary": summary})
        if focus["focus"] == "off_topic":
            continue
        url = ""
        try:
            for item in _json.loads(evidence or "[]"):
                if isinstance(item, dict) and item.get("url"):
                    url = str(item["url"])
                    break
        except ValueError:
            url = ""
        candidates.append({
            "title": str(title or ""), "event_type": str(kind or ""),
            "url": url, "importance": 0, "confidence": 0,
            "detected_at": str(detected or ""),
            "label": labels.get(str(kind or ""), str(kind or "事件")),
            "date": str(date or "")[:10],
            "detected": str(detected or "")[:10],
            "source": str(source or ""),
        })
    chosen = select_balanced(candidates, int(limit) + 4)[:int(limit)]
    return chosen, ""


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
    """A newspaper-style front door whose shell remains useful before either feed resolves."""
    preferred = ("设备注册", "观测", "事件", "研究记录", "批文语料")
    lookup = dict(counters)
    ordered = [(label, lookup[label]) for label in preferred if lookup.get(label)]
    numbers = " · ".join(f"{label} {int(value):,}" for label, value in ordered)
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
<div class="front-page">
<section class="front-masthead" aria-labelledby="front-title">
  <div>
    <p class="front-kicker">MEDICAL DEVICE INTELLIGENCE · 医疗器械技术情报平台</p>
    <h1 id="front-title">今天，哪些变化值得<span class="front-nowrap">研发关注？</span></h1>
    <p class="front-deck">MedRadar 连接 FDA 批文、现场失效、在研试验、专利、论文与深度研究，为医疗器械企业的研发、产品、战略与竞争情报团队提供可追溯的技术情报。</p>
    <p class="front-deck" style="margin-top:-4px">先读产品与企业变化，再看安全、专利和新文献。所有条目按首次发现归栏，来源日期可能更早；需要深入时直接沿产品、企业与原始证据继续研究；每个数字与结论都标明来源，没有数据时会说明缺口。</p>
    <form class="showcase-search front-mast-search" method="get" action="/search" role="search" style="margin-top:14px;max-width:680px">
      <input type="search" name="q" placeholder="搜索产品、企业、K 号或技术方向，例如：美敦力 吻合器 / Voluson / K 号或产品名" aria-label="搜索 MedRadar" autocomplete="off">
      <button type="submit">开始检索</button>
    </form>
  </div>
  <aside class="front-edition" aria-label="今日版本">
    <p class="front-day" id="front-day">今日技术情报</p>
    <p>不是数据库首页，而是一张研发工作台。<br>重要内容先出现，未知与缺口不隐藏。</p>
    <a href="/daily">读今日完整简报 →</a>
  </aside>
</section>
<section aria-label="旗舰技术档案" style="margin:10px 0 8px;border:1px solid var(--line,#c9d2cc);background:var(--card,#fbfaf7);padding:16px 18px;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between">
  <div><div style="font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted,#5d6d67);font-weight:700">MedRadar Intelligence · Flagship Device Intelligence</div>
  <div style="font-size:19px;font-weight:700;margin-top:4px">旗舰技术档案：FARAWAVE 1.0 31 mm 脉冲电场消融导管</div>
  <div style="font-size:13px;color:var(--muted,#5d6d67);margin-top:4px">从精确身份到原始证据：参数、五瓣式结构、ADVENT、FDA 审评与召回 Z-2278-2025。</div></div>
  <div style="display:flex;gap:8px;flex-wrap:wrap"><a href="/flagship/farawave-31mm" style="display:inline-flex;align-items:center;min-height:42px;padding:8px 14px;background:#0d5b50;color:#fff;text-decoration:none;font-weight:700;font-size:13px">进入 FARAWAVE 旗舰档案 →</a><a href="/flagship" style="display:inline-flex;align-items:center;min-height:42px;padding:8px 14px;border:1px solid #10231f;color:#10231f;text-decoration:none;font-size:13px">全部旗舰档案</a></div>
</section>
<section class="showcase-routes front-routes" aria-label="三条旗舰演示路线" style="margin-top:6px">
  <a class="showcase-route" href="/library/D01">
    <div class="num">ROUTE 01 · 技术演进</div>
    <div class="rt">研究中心 → 原始证据</div>
    <h3>GE HealthCare 高端超声平台与 Voluson 技术演进</h3>
    <p>沿多代产品、探头与工作流的变化，进入报告来源与 FDA 原始批文。</p>
    <div class="arrow">阅读 D01 研究报告 →</div>
  </a>
  <a class="showcase-route" href="/discover?q=%E7%BE%8E%E6%95%A6%E5%8A%9B%20%E5%90%BB%E5%90%88%E5%99%A8">
    <div class="num">ROUTE 02 · 产品与企业</div>
    <div class="rt">搜索 → 企业 / 品类 → 产品与证据</div>
    <h3>美敦力 × 吻合器：企业上下文与产品品类同时保留</h3>
    <p>从查询进入美敦力企业档案、吻合器产品码页面与真实器械记录。</p>
    <div class="arrow">打开检索路由 →</div>
  </a>
  <a class="showcase-route" href="/compare?q=Mindray,Philips">
    <div class="num">ROUTE 03 · 企业竞争</div>
    <div class="rt">企业研究 → 同口径对比</div>
    <h3>迈瑞 / 飞利浦：同一口径看研发与产品变化</h3>
    <p>把企业放回相同的公开证据坐标：批文、失效、试验与专利。</p>
    <div class="arrow">进入企业对比 →</div>
  </a>
</section>
<section class="front-lead-grid" aria-label="今日首条与产品研究">
  <div data-front-lead aria-live="polite">
    <p class="front-lead-label">今日首条 · 正在读取</p>
    <div class="skel" style="width:92%"></div><div class="skel" style="width:68%"></div>
  </div>
  <aside class="front-research" aria-labelledby="research-entry">
    <p class="front-section-label">Research desk</p>
    <h2 id="research-entry">研究一个产品或竞争对手</h2>
    <p class="front-search-note">输入 K 号、PMA、DI、公司、产品名或技术问题。</p>
    <form class="search front-search" method="get" action="{search_action}" role="search">
      <input type="search" name="q" placeholder="例如 美敦力 吻合器 / Voluson / K 号 / PMA 号"
             aria-label="搜索产品、企业或技术" autocomplete="off">
      <button type="submit">研究</button>
    </form>
    <ul class="front-research-links">
      <li><a href="/library"><span>进入研究中心<small>可筛选、可下载的深度研究报告</small></span><span class="arrow">→</span></a></li>
      <li><a href="/directory"><span>产品与企业<small>按 FDA 产品码与公司档案进入</small></span><span class="arrow">→</span></a></li>
      <li><a href="/device?query=K213799&amp;from=search"><span>查器械<small>批文、规格、失效与相关研究</small></span><span class="arrow">↗</span></a></li>
      <li><a href="/research"><span>读主动研究档案<small>技术事实、未知问题与证据</small></span><span class="arrow">→</span></a></li>
      <li><a href="/compare"><span>对比企业<small>沿同一口径看竞争活动</small></span><span class="arrow">→</span></a></li>
    </ul>
  </aside>
</section>
<div class="front-briefbar">
  <a href="/daily">今天的编辑判断与完整日报 →</a>
  <span class="front-summary" data-front-event-summary>正在读取近 24 小时的事件分布</span>
</div>
<div class="front-jump"><a href="#front-events">行业变化 ↓</a><a href="#front-papers">研究文献 ↓</a></div>
<div class="twocol">
  <section class="col" id="front-events" data-col="events" aria-labelledby="col-events">
    <div class="colhead">
      <h2 id="col-events">行业变化 · 近 24 小时</h2>
      <span class="why">产品与企业优先，安全和专利分栏</span>
      <span class="count">{_events_count}</span>
    </div>
    <div class="slot" aria-busy="true" aria-live="polite">
      {_events_slot}
    </div>
  </section>
  <section class="col" id="front-papers" data-col="papers" aria-labelledby="col-papers">
    <div class="colhead">
      <h2 id="col-papers">研究文献 · 近 24 小时</h2>
      <span class="why">新发现的高相关作品与主题关联</span>
      <span class="count">{_papers_count}</span>
    </div>
    <div class="slot" aria-busy="true" aria-live="polite">
      {_papers_slot}
    </div>
  </section>
</div>
<details class="front-method legend"><summary>这份首页怎样排序，时间又该怎么读</summary>
<p>产品、企业、临床事件先于批量安全通告与专利；同一组内使用系统已有重要性，同分时专业行业媒体先于通稿聚合，
  再按首次发现时间排序。这是编辑呈现规则，不是新的技术判断。两栏各自取数、各自失败，任一栏暂时不可用时另一栏仍可阅读。</p>
<p>「来源日期」来自原始记录；「首次发现」是 MedRadar 第一次看到它的时间。今天发现的旧文件不会被写成今天发生。
  文献按作品合并，事件按记录展示；完整口径与覆盖边界见 <a href="/sources">数据覆盖</a>。</p>
</details>
<p class="front-inventory">{numbers + " · " if numbers else ""}<span id="two-col-stamp"></span>
  · <a href="/sources">数据口径与已知缺口</a></p>
</div>
"""
    # layout(scripts=...) adds its own script element; the module therefore stays in the body as one complete tag.
    return layout(title="MedRadar · Medical Device Intelligence · 医疗器械技术情报平台",
                  body=body + _STYLE + '<script type="module">' + _SCRIPT + "</script>",
                  active="home")


def radar_counters(ledger_path) -> list[tuple[str, int]]:
    """Read the small set of inventory counts shown below the editorial content."""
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
