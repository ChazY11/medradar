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
/* SHOWCASE-002: homepage & demo */
.home-hero{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(380px,.92fr);gap:26px;align-items:stretch;padding:28px 30px;border:1px solid var(--line);border-radius:18px;background:linear-gradient(135deg,#f5f9ff 0%,#ffffff 60%);box-shadow:0 8px 26px rgba(11,37,69,.06)}
.home-hero-copy{min-width:0;display:flex;flex-direction:column;justify-content:center}
.home-brand{margin:0 0 4px;font:800 30px/1.1 var(--sans);color:#0b2545;letter-spacing:-.02em}
.home-eyebrow{margin:0 0 12px;font-size:14px;font-weight:700;color:#0b5fd1;letter-spacing:.04em}
.home-hero h1{font-size:36px;line-height:1.25;margin:0 0 10px;letter-spacing:-.02em;max-width:18ch}
.home-hero h1 span{display:block;color:#0b5fd1}
.home-value{font-size:15px;line-height:1.7;margin:0 0 16px;max-width:54ch;color:var(--muted)}
.home-search{display:flex;gap:8px;margin:0 0 12px;max-width:660px}
.home-search input{flex:1 1 auto;min-width:0;min-height:48px;padding:10px 12px;border:1px solid var(--line-strong);border-radius:10px;font:inherit;font-size:15px;background:#fff}
.home-search button{min-height:48px;padding:10px 20px;border:0;border-radius:10px;background:#0b5fd1;color:#fff;font:700 15px/1 inherit;cursor:pointer;white-space:nowrap}
.home-quick{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 12px;font-size:12px;color:var(--muted)}
.home-quick span{font-weight:700;color:var(--muted)}
.home-quick a{display:inline-flex;align-items:center;min-height:36px;padding:4px 10px;border:1px solid #cbd9ea;border-radius:999px;color:#0b4aa6;text-decoration:none;background:#fff;font-size:12px}
.home-quick a:hover{background:#eef5ff}
.home-hero-actions{display:flex;flex-wrap:wrap;gap:8px 14px;font-size:13px;font-weight:700}
.home-hero-actions a{display:inline-flex;align-items:center;min-height:44px;color:#0b4aa6;text-decoration:none}
.home-flagships{min-width:0;border-left:1px solid var(--line);padding-left:24px}
.home-flagships-head{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:0 0 8px;font-size:12px;font-weight:700;color:var(--muted)}
.home-flagships-head a{color:#0b4aa6;text-decoration:none;min-height:44px;display:inline-flex;align-items:center}
.home-products{display:flex;flex-direction:column;gap:8px}
.home-product-card{display:flex;gap:12px;align-items:stretch;border:1px solid var(--line);border-radius:12px;background:#fff;padding:8px;min-width:0}
.home-product-media{flex:0 0 124px;display:flex;align-items:center;justify-content:center;background:#f7f9fc;border:1px solid #edf1f5;border-radius:9px;overflow:hidden;text-decoration:none}
.home-product-media img{width:100%;height:92px;object-fit:contain;display:block}
.home-product-body{min-width:0;flex:1 1 auto;display:flex;flex-direction:column;gap:2px}
.home-product-tag{font-size:11px;font-weight:700;color:#0b5fd1;letter-spacing:.04em}
.home-product-body h3{margin:0;font-size:15px;line-height:1.35}
.home-product-body h3 a{color:#0b2545;text-decoration:none}
.home-product-fact{margin:0;font-size:12px;font-weight:600;color:#29415f;line-height:1.45;overflow-wrap:anywhere}
.home-product-desc{margin:0;font-size:12px;color:var(--muted);line-height:1.5;overflow-wrap:anywhere}
.home-product-links{display:flex;flex-wrap:wrap;gap:4px 10px;margin-top:2px;font-size:12px;font-weight:700}
.home-product-links a{display:inline-flex;align-items:center;min-height:36px;color:#0b4aa6;text-decoration:none}
.home-product-open{color:#0b5fd1!important}
.home-block{margin-top:18px}
.home-section-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:8px 14px;margin:0 0 10px}
.home-section-head h2{font-size:22px;margin:2px 0 0;line-height:1.3}
.home-kicker{margin:0;font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:#0b5fd1}
.home-scope{font-size:12px;color:var(--muted);max-width:62ch;line-height:1.5}
.home-stat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px}
.home-stat{display:flex;flex-direction:column;gap:2px;border:1px solid var(--line);border-radius:10px;background:#fff;padding:10px 12px;min-width:0}
.home-stat b{font-size:23px;line-height:1.15;color:#0b2545}
.home-stat span{font-size:13px;font-weight:700;color:#29415f}
.home-stat small{font-size:11px;color:var(--muted);line-height:1.4;overflow-wrap:anywhere}
.home-task-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.home-task{display:flex;flex-direction:column;gap:4px;border:1px solid var(--line);border-radius:12px;background:#fff;padding:12px 14px;min-width:0}
.home-task h3{margin:0;font-size:16px}
.home-task p{margin:0;font-size:13px;line-height:1.55;color:var(--muted)}
.home-task a.home-task-link{display:inline-flex;align-items:center;min-height:44px;margin-top:2px;color:#0b4aa6;font-weight:700;font-size:13px;text-decoration:none}
.home-updates{padding-top:4px}
.home-updates-head{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin:4px 0 6px;font-size:13px}
.demo-page{padding-top:24px;max-width:1180px;margin:0 auto}
.demo-hero{border:1px solid var(--line);border-radius:18px;padding:24px 28px;background:linear-gradient(135deg,#f5f9ff,#fff);margin-bottom:16px}
.demo-hero h1{font-size:32px;line-height:1.3;margin:4px 0 8px}
.demo-hero p{margin:0;font-size:15px;line-height:1.7;color:var(--muted);max-width:80ch}
.demo-nav{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.demo-nav a,.demo-card-actions a,.demo-back a{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:8px 12px;border:1px solid #bfd4ee;border-radius:9px;color:#0b4aa6;background:#fff;text-decoration:none;font-weight:700;font-size:13px}
.demo-nav a.demo-primary,.demo-card-actions a.demo-primary{background:#0b5fd1;border-color:#0b5fd1;color:#fff}
.demo-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.demo-card{border:1px solid var(--line);border-radius:16px;background:#fff;padding:16px;display:flex;flex-direction:column;gap:8px;min-width:0;scroll-margin-top:20px}
.demo-card--wide{grid-column:1/-1}
.demo-card-top{display:flex;gap:12px;align-items:flex-start;min-width:0}
.demo-card-media{flex:0 0 132px;border:1px solid #e7edf4;border-radius:10px;background:#f7f9fc;padding:4px;display:flex;align-items:center;justify-content:center}
.demo-card-media img{width:100%;height:98px;object-fit:contain;display:block}
.demo-card h2{font-size:20px;line-height:1.35;margin:0 0 2px}
.demo-q{margin:0;font-size:13px;color:#0b5fd1;font-weight:700;line-height:1.5}
.demo-card h3{font-size:13px;margin:4px 0 0;color:#29415f}
.demo-data{margin:0;padding-left:18px;font-size:13px;line-height:1.75;color:#243b53}
.demo-card-actions{display:flex;flex-wrap:wrap;gap:6px;margin-top:2px}
.demo-back{margin:16px 0 8px;display:flex;flex-wrap:wrap;gap:8px}
@media(max-width:900px){.home-hero{grid-template-columns:1fr;padding:20px 18px;gap:16px}.home-flagships{border-left:0;border-top:1px solid var(--line);padding-left:0;padding-top:14px}.home-task-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){.home-brand{font-size:24px}.home-hero h1{font-size:26px}.home-hero{padding:16px 14px;border-radius:14px}.home-value{font-size:13px;margin-bottom:10px}.home-search{flex-direction:column}.home-search button{width:100%}.home-products{gap:6px}.home-product-card{padding:6px;gap:9px}.home-product-media{flex-basis:88px}.home-product-media img{height:76px}.home-product-desc{display:none}.home-product-body h3{font-size:14px}.home-product-fact{font-size:11px}.home-quick a{min-height:44px}.home-product-links a{min-height:44px}.home-section-head h2{font-size:19px}.home-task-grid{grid-template-columns:1fr}.home-stat-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.demo-page{padding-top:14px}.demo-hero{padding:16px 14px;border-radius:14px}.demo-hero h1{font-size:24px}.demo-grid{grid-template-columns:1fr}.demo-card{padding:12px;border-radius:12px}.demo-card-media{flex-basis:92px}.demo-card-media img{height:78px}.demo-card h2{font-size:17px}.demo-nav a,.demo-card-actions a,.demo-back a{flex:1 1 auto}}
@media(max-width:600px){
.home-hero{padding:12px 12px;gap:10px}
.home-brand{font-size:22px;margin-bottom:1px}
.home-eyebrow{font-size:12px;margin-bottom:5px}
.home-hero h1{font-size:22px;line-height:1.25;margin-bottom:6px;max-width:none}
.home-value{font-size:12px;line-height:1.5;margin-bottom:7px}
.home-search{flex-direction:row;gap:6px;margin-bottom:7px}
.home-search input{min-height:44px;font-size:12px;padding:8px 9px}
.home-search button{width:auto;min-height:44px;padding:8px 12px;font-size:13px}
.home-quick{margin-bottom:5px;gap:4px}
.home-quick a{min-height:44px;padding:4px 9px;font-size:12px}
.home-quick a:nth-of-type(n+4){display:none}
.home-hero-actions a{min-height:44px;font-size:12px}
.home-hero-actions a[href="/sources"]{display:none}
.home-flagships{padding-top:6px}
.home-flagships-head{margin-bottom:3px}
.home-product-body h3 a{display:inline-flex;align-items:center;min-height:44px}
.home-product-media{flex-basis:82px}
.home-product-media img{height:72px}
.home-product-card{padding:6px;gap:8px}
.demo-card p.small{margin:2px 0 0;line-height:1.5}
.demo-card p.small a{display:inline-flex;align-items:center;min-height:44px;padding:0 4px;font-weight:700;color:#0b4aa6}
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
    if (type === "procurement_award") return 1.5;
    if (type === "safety_event") return 2;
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
    _asset_meta = {
        "设备注册": "FDA UDI 注册设备", "批文语料": "公开批文语料", "失效记录": "MAUDE 失效记录",
        "在研试验": "在研临床试验", "专利": "专利记录", "论文索引": "已索引论文",
        "观测": "情报观测", "事件": "情报事件", "研究记录": "主动研究记录",
    }
    _asset_cards = []
    for _label, _value in counters:
        if _label in _asset_meta and int(_value or 0) > 0:
            _asset_cards.append(
                f'<div class="home-stat"><b>{int(_value):,}</b><span>{esc(_label)}</span>'
                f'<small>{esc(_asset_meta[_label])}</small></div>')
    _stats_html = "".join(_asset_cards) or '<p class="legend">正在读取实时数据资产统计。</p>'
    _home_products = [
        {"slug": "intellivue-mx850", "name": "Philips IntelliVue MX850",
         "img": "/flagship/assets/intellivue-mx850-official.jpg",
         "alt": "Philips IntelliVue MX850 床旁患者监护仪官方产品图", "tag": "患者监护",
         "fact": "22 英寸 Full HD pCAP · 11 项核心参数 · 9 条原始来源",
         "desc": "床旁监护仪：规格、报警安全与召回证据可逐条核对。",
         "report": "/flagship/intellivue-mx850/report.pdf"},
        {"slug": "farawave-31mm", "name": "Boston Scientific FARAWAVE 31 mm",
         "img": "/flagship/assets/farawave-31mm-flower.jpg",
         "alt": "Boston Scientific FARAWAVE 31 mm 脉冲电场消融导管官方产品图（flower 形态）", "tag": "脉冲电场消融",
         "fact": "31 mm · 12F · 5 瓣 20 电极 · 29 条原始来源",
         "desc": "PFA 导管结构、ADVENT 临床证据、FDA 审评与召回。",
         "report": "/flagship/farawave-31mm/report.pdf"},
        {"slug": "evita-v800", "name": "Dräger Evita V800",
         "img": "/flagship/assets/evita-v800-official.jpg",
         "alt": "Dräger Evita V800 重症监护呼吸机官方产品图", "tag": "呼吸麻醉",
         "fact": "有创 / 无创通气 · 容量与压力控制模式 · FDA K253647",
         "desc": "重症呼吸机工程参数、监管批文与原始证据。",
         "report": "/flagship/evita-v800/report.pdf"},
    ]
    _product_parts = []
    for _prod in _home_products:
        _product_parts.append(
            f'<article class="home-product-card"><a class="home-product-media" href="/flagship/{_prod["slug"]}" aria-label="打开 {esc(_prod["name"])} 旗舰档案">'
            f'<img src="{_prod["img"]}" alt="{esc(_prod["alt"])}" width="124" height="92" loading="lazy"></a>'
            f'<div class="home-product-body"><span class="home-product-tag">{esc(_prod["tag"])}</span>'
            f'<h3><a href="/flagship/{_prod["slug"]}">{esc(_prod["name"])}</a></h3>'
            f'<p class="home-product-fact">{esc(_prod["fact"])}</p>'
            f'<p class="home-product-desc">{esc(_prod["desc"])}</p>'
            f'<div class="home-product-links"><a class="home-product-open" href="/flagship/{_prod["slug"]}">进入产品档案 →</a>'
            f'<a href="{_prod["report"]}">下载技术报告 PDF ↓</a></div></div></article>')
    _products_html = "".join(_product_parts)
    _home_tasks = [
        ("研究竞争产品", "从企业 + 品类双入口拆解竞争格局与在研方向。", "/discover?q=美敦力%20吻合器", "打开检索路由 →"),
        ("检索技术论文", "用中英文、DOI/PMID 或技术方向检索论文与相似研究。", "/scholar?q=脉冲电场消融", "检索论文 →"),
        ("查找相关专利", "统一检索覆盖专利线，并查看公司专利线索与来源。", "/search?q=FARAWAVE", "查看专利线索 →"),
        ("企业竞争对比", "同口径对照企业批文、失效、试验与专利活动。", "/compare?q=Mindray,Philips", "对比企业 →"),
        ("安全风险研究", "查看器械上市后安全、召回与可核查的原始记录。", "/device?q=MX850", "查看安全档案 →"),
        ("追踪企业和产品", "在「我的雷达」关注企业/产品，查看可解释推荐理由。", "/daily", "打开我的雷达 →"),
    ]
    _task_parts = []
    for _title, _desc, _href, _cta in _home_tasks:
        _task_parts.append(
            f'<article class="home-task"><h3>{esc(_title)}</h3><p>{esc(_desc)}</p>'
            f'<a class="home-task-link" href="{_href}">{esc(_cta)}</a></article>')
    _tasks_html = "".join(_task_parts)
    body = f"""
<div class="front-page home2">
<section class="home-hero" aria-labelledby="front-title">
  <div class="home-hero-copy">
    <p class="home-brand">MedRadar</p>
    <p class="home-eyebrow">全球医疗器械研发情报平台</p>
    <h1 id="front-title">把一个器械问题，<span>变成可核对的研究结论。</span></h1>
    <p class="home-value">连接 FDA 批文、临床证据、原始说明书与论文专利，一次检索直达产品档案、竞争格局与可下载报告。</p>
    <form class="home-search" method="get" action="{esc(search_action)}" role="search">
      <input type="search" name="q" placeholder="搜索产品、企业、K 号、PMA、DI 或技术问题" aria-label="搜索 MedRadar" autocomplete="off">
      <button type="submit">检索</button>
    </form>
    <div class="home-quick" aria-label="中文快捷技术关键词">
      <span>快捷检索</span>
      <a href="/scholar?q=脉冲电场消融">脉冲电场消融</a>
      <a href="/search?q=患者监护">患者监护</a>
      <a href="/search?q=手术机器人">手术机器人</a>
      <a href="/search?q=ECMO">ECMO</a>
      <a href="/search?q=吻合器">吻合器</a>
    </div>
    <div class="home-hero-actions">
      <a href="/flagship">查看全部旗舰档案 →</a>
      <a href="/demo">查看展示路线 →</a>
      <a href="/sources">数据覆盖与口径</a>
    </div>
  </div>
  <aside class="home-flagships" aria-label="重点旗舰产品档案">
    <div class="home-flagships-head"><span>真实产品档案 · 旗舰直达</span><a href="/flagship">全部 →</a></div>
    <div class="home-products">{_products_html}</div>
  </aside>
</section>
<section class="home-block home-assets" aria-labelledby="home-assets-title">
  <div class="home-section-head">
    <div><p class="home-kicker">真实数据资产</p><h2 id="home-assets-title">平台里的数据，实时计数</h2></div>
    <p class="home-scope">统计范围：当前部署数据库实时读取；不同数据源口径不同，不可相加，详见数据覆盖页。</p>
  </div>
  <div class="home-stat-grid">{_stats_html}</div>
</section>
<section class="home-block" aria-labelledby="home-tasks-title">
  <div class="home-section-head">
    <div><p class="home-kicker">直接开始一项真实研发任务</p><h2 id="home-tasks-title">六类入口，点开就能用</h2></div>
  </div>
  <div class="home-task-grid">{_tasks_html}</div>
</section>
<section class="home-block home-updates" id="home-updates" aria-labelledby="home-updates-title">
  <div class="home-section-head">
    <div><p class="home-kicker">近期情报与研究更新</p><h2 id="home-updates-title">今天新增了什么</h2></div>
    <span class="front-day" id="front-day">今日技术情报</span>
  </div>
<section class="front-lead-grid" aria-label="今日首条与数据更新">
  <div data-front-lead aria-live="polite">
    <p class="front-lead-label">今日首条 · 正在读取</p>
    <div class="skel" style="width:92%"></div><div class="skel" style="width:68%"></div>
  </div>
  <aside class="front-research" aria-label="深入阅读入口">
    <p class="front-section-label">继续深入</p>
    <h2>从首页进入研究与证据</h2>
    <ul class="front-research-links">
      <li><a href="/daily"><span>每日情报<small>今天的编辑判断与完整日报</small></span><span class="arrow">→</span></a></li>
      <li><a href="/library"><span>研究中心<small>可筛选、可下载的深度研究报告</small></span><span class="arrow">→</span></a></li>
      <li><a href="/flagship"><span>旗舰技术档案<small>产品参数、证据与原始文件</small></span><span class="arrow">→</span></a></li>
      <li><a href="/research"><span>研究记录<small>设备、事件与证据缺口</small></span><span class="arrow">→</span></a></li>
      <li><a href="/sources"><span>数据覆盖<small>当前口径、缺口与更新时间</small></span><span class="arrow">→</span></a></li>
      <li><a href="/map"><span>科技地图<small>按技术领域查看产品与企业分布</small></span><span class="arrow">→</span></a></li>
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
    <div class="slot" aria-busy="true" aria-live="polite">{_events_slot}</div>
  </section>
  <section class="col" id="front-papers" data-col="papers" aria-labelledby="col-papers">
    <div class="colhead">
      <h2 id="col-papers">研究文献 · 近 24 小时</h2>
      <span class="why">新发现的高相关作品与主题关联</span>
      <span class="count">{_papers_count}</span>
    </div>
    <div class="slot" aria-busy="true" aria-live="polite">{_papers_slot}</div>
  </section>
</div>
<details class="front-method legend"><summary>这份首页怎样排序，时间又该怎么读</summary>
<p>先读产品与企业变化，再看安全、专利和新文献。产品、企业、临床事件先于批量安全通告与专利；同一组内使用系统已有重要性，同分时专业行业媒体先于通稿聚合，再按首次发现时间排序。这是编辑呈现规则，不是新的技术判断。两栏各自取数、各自失败，任一栏暂时不可用时另一栏仍可阅读。</p>
<p>所有条目按首次发现归栏，来源日期可能更早。「来源日期」来自原始记录；「首次发现」是 MedRadar 第一次看到它的时间。今天发现的旧文件不会被写成今天发生。完整口径与覆盖边界见 <a href="/sources">数据覆盖</a>。</p>
</details>
<p class="front-inventory">{numbers + " · " if numbers else ""}<span id="two-col-stamp"></span> · <a href="/sources">数据口径与已知缺口</a></p>
</section>
</div>
"""
    # layout(scripts=...) adds its own script element; the module therefore stays in the body as one complete tag.
    return layout(title="MedRadar · Medical Device Intelligence · 医疗器械技术情报平台",
                  body=body + _STYLE + '<script type="module">' + _SCRIPT + "</script>",
                  active="home")


def demo_screen() -> str:
    """SHOWCASE-002 demonstration routes using only real products, data and links."""
    scenes = [
        {
            "id": "scene-mx850", "title": "飞利浦 MX850 竞争产品研究", "media": "/flagship/assets/intellivue-mx850-official.jpg",
            "alt": "Philips IntelliVue MX850 床旁患者监护仪官方产品图",
            "question": "MX850 的核心监护参数、监管路径与上市后安全风险是什么？与同类床旁监护产品相比差异在哪里？",
            "points": ["22 英寸光学贴合 LCD，1920×1080 Full HD pCAP", "11 项核心参数 · 9 条原始来源",
                       "召回 Z-0870-2026：未报警风险，涉及 1,913,441 台", "监管编号：K210906 / K231671 / K221348 / K251702"],
            "evidence": ("打开飞利浦官方规格原文 ↗", "https://acc.philips.no/healthcare/product/HC866470"),
            "links": [("打开 MX850 旗舰档案 →", "/flagship/intellivue-mx850"), ("企业竞争对比 →", "/compare?q=Philips,GE%20HealthCare"),
                      ("上市后安全与召回 →", "/flagship/intellivue-mx850#fp-safety")],
            "report": ("/flagship/intellivue-mx850/report.pdf", "下载 MX850 技术报告 PDF ↓"),
        },
        {
            "id": "scene-farawave", "title": "FARAWAVE 前沿技术深度研究", "media": "/flagship/assets/farawave-31mm-flower.jpg",
            "alt": "Boston Scientific FARAWAVE 31 mm 脉冲电场消融导管官方产品图（flower 形态）",
            "question": "FARAWAVE 的导管结构、PFA 技术路线、临床证据与监管风险有哪些可核对事实？",
            "points": ["31 mm · 12F · 5 瓣 20 电极 · 115 cm", "PMA P230030 · 29 条原始来源",
                       "ADVENT / ADVANTAGE AF 系统级临床证据", "召回 Z-2278-2025；参数与来源逐项可核对"],
            "evidence": ("打开 FDA PMA 原始文件（第1页） ↗", "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030C.pdf#page=1"),
            "links": [("打开 FARAWAVE 旗舰档案 →", "/flagship/farawave-31mm"), ("检索 FARAWAVE 论文 →", "/scholar?q=FARAWAVE"),
                      ("查看核心参数与证据 →", "/flagship/farawave-31mm#fp-specs")],
            "report": ("/flagship/farawave-31mm/report.pdf", "下载 FARAWAVE 技术报告 PDF ↓"),
        },
        {
            "id": "scene-evita", "title": "Evita V800 呼吸机工程研究", "media": "/flagship/assets/evita-v800-official.jpg",
            "alt": "Dräger Evita V800 重症监护呼吸机官方产品图",
            "question": "Evita V800 的通气模式、适用人群与工程 / 监管证据如何对应？",
            "points": ["适用人群：成人、儿童、新生儿（FDA K253647）", "容量控制模式：VC-CMV、VC-SIMV、VC-AC、VC-MMV",
                       "压力控制模式：PC-CMV、PC-BIPAP/SIMV+、PC-SIMV、PC-AC、PC-APRV、PC-PSV", "治疗类型：有创通气、无创通气（NIV）、氧疗"],
            "evidence": ("打开 FDA K253647 原始文件（第4页） ↗", "https://www.accessdata.fda.gov/cdrh_docs/pdf25/K253647.pdf#page=4"),
            "links": [("打开 Evita V800 旗舰档案 →", "/flagship/evita-v800"), ("检索 Evita V800 →", "/search?q=Evita%20V800"),
                      ("查看原始文件与证据 →", "/flagship/evita-v800#fp-evidence")],
            "report": ("/flagship/evita-v800/report.pdf", "下载 Evita V800 技术报告 PDF ↓"),
        },
        {
            "id": "scene-pfa", "title": "脉冲电场消融学术检索", "media": "/flagship/assets/farawave-31mm-flower.jpg",
            "alt": "FARAWAVE 官方产品图（脉冲电场消融学术检索相关技术资料）",
            "question": "PFA 在房颤消融中的临床研究、并发症与证据边界有哪些？",
            "points": ["Scholar 本地索引：查询「脉冲电场消融」命中 85 篇", "支持中英文、DOI / PMID / PMCID 与相似论文检索",
                       "示例论文：PFA 后高负荷溶血相关急性肾损伤病例报告（PMC13741229）", "原始论文页面可一键直达，不把本地索引当论文原文"],
            "evidence": ("打开 PMC13741229 论文原文 ↗", "https://pmc.ncbi.nlm.nih.gov/articles/PMC13741229/"),
            "links": [("在 Scholar 检索脉冲电场消融 →", "/scholar?q=脉冲电场消融"), ("查看 FARAWAVE 临床证据 →", "/flagship/farawave-31mm#fp-clinical"),
                      ("查看论文详情（反查品牌线索） →", "/paper?id=PMC13741229")],
            "report": ("/flagship/farawave-31mm/report.pdf", "下载相关产品报告 PDF ↓"),
        },
        {
            "id": "scene-myradar", "title": "企业关注及个性化行业情报", "media": "/flagship/assets/intellivue-mx850-official.jpg",
            "alt": "Philips IntelliVue MX850 官方产品图（企业关注与产品追踪示例）",
            "question": "如何只跟踪我关注的企业与产品，并理解每条推荐为什么与我相关？",
            "points": ["在「我的雷达」关注企业 / 产品，每日情报按关注筛选", "支持 001A 技术标签与产品族匹配，元数据直接展示在情报条", 
                       "推荐理由显示关联依据（例如：你关注了美敦力（Medtronic）。）", "个性化保存在当前浏览器；不影响完整日报阅读"],
            "evidence": ("打开每日情报与我的雷达 →", "/daily"),
            "links": [("关注飞利浦企业 →", "/company?q=Philips"), ("关注 FARAWAVE 产品 →", "/flagship/farawave-31mm"),
                      ("返回每日情报 →", "/daily")],
            "report": ("/flagship/intellivue-mx850/report.pdf", "下载相关产品报告 PDF ↓"),
        },
    ]
    parts = []
    for sc in scenes:
        _pts = "".join(f"<li>{esc(x)}</li>" for x in sc["points"])
        _ev_label, _ev_href = sc["evidence"]
        _ev_attr = ' target="_blank" rel="noopener noreferrer"' if _ev_href.startswith("http") else ""
        _links = "".join(f'<a href="{esc(href)}">{esc(label)}</a>' for label, href in sc["links"])
        _rep_href, _rep_label = sc["report"]
        parts.append(
            f'<article class="demo-card" id="{sc["id"]}"><div class="demo-card-top">'
            f'<div class="demo-card-media"><img src="{sc["media"]}" alt="{esc(sc["alt"])}" loading="lazy"></div>'
            f'<div><p class="home-kicker">真实场景</p><h2>{esc(sc["title"])}</h2><p class="demo-q">研发问题：{esc(sc["question"])}</p></div></div>'
            f'<h3>核心数据</h3><ul class="demo-data">{_pts}</ul>'
            f'<div class="demo-card-actions"><a class="demo-primary" href="{esc(_ev_href)}"{_ev_attr}>{esc(_ev_label)}</a>{_links}'
            f'<a href="{_rep_href}">{esc(_rep_label)}</a></div>'
            f'<p class="small"><a href="#demo-scenarios">↑ 返回演示目录</a> · <a href="/">返回首页</a> · <a href="/flagship">返回旗舰目录</a></p></article>')
    grid = "".join(parts)
    body = (
        '<div class="demo-page">'
        '<header class="demo-hero"><p class="home-kicker">MEDRADAR SHOWCASE-002</p>'
        '<h1>五个真实研究场景，点击即可走通</h1>'
        '<p>页面只使用真实数据库、真实产品档案、真实图片与现有功能：每一项都有研发问题、核心数据、原始证据入口、可下载报告和返回路径。离线备份仅作截图与 PDF 保存，不伪装实时数据。</p>'
        '<nav class="demo-nav" aria-label="演示导航"><a class="demo-primary" href="#demo-scenarios">进入五个场景 ↓</a>'
        '<a href="/">返回首页</a><a href="/flagship">旗舰目录</a><a href="/daily">每日情报</a><a href="/sources">数据覆盖</a></nav></header>'
        '<h2 id="demo-scenarios" style="scroll-margin-top:16px">演示场景目录</h2>'
        '<div class="demo-grid">' + grid + '</div>'
        '<div class="demo-back"><a href="/">← 返回 MedRadar 首页</a><a href="/flagship">返回旗舰目录</a><a href="/daily">返回每日情报</a></div>'
        '</div>'
    )
    return layout(title="MedRadar 展示路线 · 真实研究场景", body=body + _STYLE, active="home")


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
