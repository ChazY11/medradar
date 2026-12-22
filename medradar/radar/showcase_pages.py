# -*- coding: utf-8 -*-
"""SHOWCASE-001 public product surfaces: global nav, brand home, directory, discover."""
from __future__ import annotations

from html import escape as _esc
from urllib.parse import quote


def _e(value: object) -> str:
    return _esc(str(value or ""), quote=True)


NAV_MAIN = (
    ("/", "首页", "home"),
    ("/daily", "每日情报", "daily"),
    ("/flagship", "旗舰", "flagship"),
    ("/library", "研究中心", "library"),
    ("/directory", "产品与企业", "directory"),
)
NAV_MORE = (
    ("/research", "研究记录", "research"),
    ("/intel", "深度报道", "intel"),
    ("/paper", "论文反查", "paper"),
    ("/scholar", "Scholar 学术检索", "scholar"),
    ("/map", "科技地图", "map"),
    ("/areas", "技术领域", "areas"),
    ("/compare", "公司对比", "compare"),
    ("/lineage", "器械血缘", "lineage"),
    ("/surgery", "外科频道", "surgery"),
    ("/claims", "声明核查", "claims"),
    ("/pricing", "价格记录", "pricing"),
    ("/trials", "在研试验", "trials"),
    ("/sources", "数据覆盖", "sources"),
    ("/radar", "实时雷达", "feed"),
)


def nav_html(active: str = "") -> str:
    def link(path: str, label: str, key: str) -> str:
        on = (key == active) or (key == "directory" and active in ("directory", "device"))
        return f'<a href="{_e(path)}"' + (' class="on" aria-current="page"' if on else "") + f">{_e(label)}</a>"

    parts = [link(path, label, key) for path, label, key in NAV_MAIN]
    more_on = any(key == active for _, _, key in NAV_MORE)
    more_links = "".join(link(path, label, key) for path, label, key in NAV_MORE)
    parts.append(
        '<details class="nav-more"' + (" open" if False else "") + '><summary>更多</summary>'
        '<div class="nav-more-list">' + more_links + "</div></details>"
    )
    return "<nav>" + "".join(parts) + "</nav>"


def _manifest_count() -> str:
    try:
        from .library_pages import load_manifest
        manifest = load_manifest()
        return f"{len(manifest.get('reports') or [])} 份"
    except Exception:
        return "持续更新"


def home_hero(examples=None) -> str:
    examples = list(examples or [])
    quick_links = [
        ("/scholar", "Scholar 学术检索"),
        ("/library", "研究中心"),
        ("/daily", "每日情报"),
        ("/directory", "产品与企业"),
        ("/company?q=Medtronic", "美敦力档案"),
        ("/discover?q=" + quote("美敦力 吻合器"), "美敦力 × 吻合器"),
        ("/compare?q=Mindray,Philips", "迈瑞 / 飞利浦对比"),
    ]
    quick = "".join(f'<a href="{_e(href)}">{_e(label)}</a>' for href, label in quick_links)
    ex = "".join(
        f'<a href="/search?q={quote(str(q))}">{_e(q)}<span class="muted"> · {_e(what)}</span></a>'
        for q, what in examples[:5]
    )
    ex_line = ('<div class="examples" style="margin:0 0 24px">' + ex + "</div>") if ex else ""
    return f"""
<section class="showcase-hero" id="showcase-home">
  <div class="showcase-eyebrow">Medical Device Intelligence · 医疗器械技术情报平台</div>
  <h1 class="showcase-title">把医疗器械的<em>公开证据</em><br>变成研发与产品决策</h1>
  <p class="showcase-lede">MedRadar 连接 FDA 批文、现场失效、在研试验、专利、论文与深度研究，为医疗器械企业的研发、产品、战略与竞争情报团队提供可追溯的技术情报。</p>
  <form class="showcase-search" method="get" action="/search" role="search">
    <input type="search" name="q" placeholder="查产品、企业、K 号、DI、型号或技术方向，例如：美敦力 吻合器 / Voluson / K262393" aria-label="搜索 MedRadar" autocomplete="off">
    <button type="submit">开始检索</button>
  </form>
  <div class="showcase-quick"><span>快速进入</span>{quick}</div>
  {ex_line}
  <section style="margin:22px 0 4px;border:1px solid var(--line,#d7e3f2);background:var(--card,#ffffff);padding:16px 18px;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between">
    <div><div style="font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted,#5c7189);font-weight:700">MedRadar Intelligence · Flagship Device Intelligence</div>
    <div style="font-size:19px;font-weight:700;margin-top:4px">旗舰技术档案：Boston Scientific FARAWAVE 1.0 31 mm</div>
    <div style="font-size:13px;color:var(--muted,#5c7189);margin-top:4px">真实监管身份、参数证据、Boston Scientific 官方产品实物图、临床与上市后风险，逐条可追溯。</div></div>
    <div style="flex:0 0 210px;max-width:210px"><img src="https://www.bostonscientific.com/content/dam/bostonscientific/ep/farapulse/31mm-Flower-Straight-No-Guidewire-Ghost-1.jpg?width=400" alt="Boston Scientific FARAWAVE 1.0 31 mm PFA catheter in flower position — official product image" loading="lazy" decoding="async" referrerpolicy="no-referrer" style="display:block;width:100%;height:135px;object-fit:contain;background:#fff;border:1px solid var(--line,#d7e3f2);border-radius:8px"></div>
    <div style="flex:0 0 210px;max-width:210px"><img src="/flagship/assets/farawave-31mm-flower.jpg" alt="Boston Scientific FARAWAVE 1.0 31 mm PFA catheter in flower position — official product image" loading="lazy" decoding="async" referrerpolicy="no-referrer" style="display:block;width:100%;height:135px;object-fit:contain;background:#fff;border:1px solid var(--line,#d7e3f2);border-radius:8px"></div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><a href="/flagship/farawave-31mm" style="display:inline-flex;align-items:center;min-height:42px;padding:8px 14px;background:#0b5fd1;color:#fff;text-decoration:none;font-weight:700;font-size:13px">进入 FARAWAVE 旗舰档案 →</a><a href="/flagship" style="display:inline-flex;align-items:center;min-height:42px;padding:8px 14px;border:1px solid #0b2545;color:#0b2545;text-decoration:none;font-size:13px">全部旗舰档案</a></div>
  </section>
  <div class="showcase-routes" aria-label="三条旗舰演示路线">
    <a class="showcase-route" href="/library/D01">
      <div class="num">ROUTE 01 · 技术演进</div>
      <div class="rt">研究中心 → 原始证据</div>
      <h3>GE HealthCare 高端超声平台与 Voluson 技术演进</h3>
      <p>沿多代产品、探头与工作流的变化，进入报告来源与 FDA 原始批文。</p>
      <div class="arrow">阅读 D01 研究报告 →</div>
    </a>
    <a class="showcase-route" href="/discover?q={quote('美敦力 吻合器')}">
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
  </div>
  <div class="showcase-meta">
    <span><b>{_manifest_count()}</b> 深度研究报告</span>
    <span><b>FDA</b> 510(k) / PMA · MAUDE · UDI · ClinicalTrials</span>
    <span><b>公开来源</b> 专利与论文 · 每条结论可追溯</span>
    <a href="/library">浏览全部研究 →</a>
  </div>
</section>
"""


def _category_items():
    try:
        from .aliases import CATEGORY_PRODUCT_CODES
    except Exception:
        return []
    out = []
    seen = set()
    for canonical, label, codes, _terms in CATEGORY_PRODUCT_CODES:
        key = (label, tuple(codes))
        if key in seen:
            continue
        seen.add(key)
        out.append({"label": label, "canonical": canonical, "codes": tuple(codes)})
    return out


def directory_body() -> str:
    cats = _category_items()
    cat_html = "".join(
        f'<a class="dir-tile" href="/code?code={quote(item["codes"][0])}&from_category={quote(item["label"])}">'
        f'<span class="tag">FDA 产品码 {_e(" / ".join(item["codes"]))}</span>'
        f'<b>{_e(item["label"])}</b><span>{_e(item["canonical"])}</span></a>'
        for item in cats
    ) or '<div class="dir-note">产品品类映射暂时不可用；请直接使用上方搜索。</div>'
    companies = [
        ("美敦力", "Medtronic"), ("迈瑞", "Mindray"), ("飞利浦", "Philips"),
        ("GE HealthCare", "GE HealthCare"), ("波士顿科学", "Boston Scientific"),
        ("雅培", "Abbott"), ("强生", "Johnson & Johnson"), ("史赛克", "Stryker"),
        ("贝朗", "B. Braun"), ("百特", "Baxter"),
    ]
    co_html = "".join(
        f'<a class="dir-row" href="/company?q={quote(en)}"><span><b>{_e(cn)}</b><span class="en">{_e(en)}</span></span><span class="go">企业档案 →</span></a>'
        for cn, en in companies
    )
    # PHASE II (2026-12-23): every company in the shared entity registry is browsable from /directory —
    # the fixed 10 above were the only names a reader could click without typing.
    try:
        from .entity_registry import entities as _registry_entities
        _seen_cn = {str(cn) for cn, _ in companies}
        _extra_rows = []
        for _rec in _registry_entities():
            _zh = str(_rec["zh"][0])
            if _zh in _seen_cn:
                continue
            _extra_rows.append(
                f'<a class="dir-row" href="/search?q={quote(_zh)}"><span><b>{_e(_zh)}</b>'
                f'<span class="en">{_e(_rec["en"][0])}</span></span><span class="go">检索档案 →</span></a>')
        co_html += "".join(_extra_rows)
    except Exception:  # noqa: BLE001 - a missing registry leaves the fixed list
        pass
    try:
        from .product_lines import lines_directory_html as _lines_directory_html
        lines_html = _lines_directory_html()
    except Exception:  # noqa: BLE001 - a missing product-line map leaves the other sections
        lines_html = ""
    return f"""
<div class="dir-head">
  <div class="kicker">Products & Companies · 产品与企业</div>
  <h1>从产品品类，或从一家企业开始</h1>
  <p>MedRadar 用 FDA 产品码组织器械，用企业档案汇聚批文、失效、在研试验与专利。输入公司、品牌、型号或 K 号，也可以从下面的真实入口进入。</p>
  <form class="dir-search" method="get" action="/search" role="search">
    <input type="search" name="q" placeholder="输入企业、产品、品牌、型号或 K 号，例如：美敦力 吻合器" aria-label="搜索产品或企业">
    <button type="submit">检索</button>
  </form>
</div>
<div class="showcase-section-kicker">按产品线浏览 · 中文研发导航</div>
{lines_html}
<div class="showcase-section-kicker">按产品品类 · FDA 产品码</div>
<div class="dir-grid">{cat_html}</div>
<div class="showcase-section-kicker">按企业 · 集团与法人档案</div>
<div class="dir-list">{co_html}</div>
<div class="showcase-section-kicker">按其他维度浏览</div>
<div class="chips" style="margin-bottom:10px">
<a class="chip" href="/areas">FDA 医学专业</a>
<a class="chip" href="/flagship">旗舰产品系列</a>
<a class="chip" href="/map">技术方向地图</a>
<a class="chip" href="/answer?q=PMA">监管路径：PMA</a>
<a class="chip" href="/answer?q=De%20Novo">监管路径：De Novo</a>
<a class="chip" href="/answer?q=510(k)">监管路径：510(k)</a>
<a class="chip" href="/answer?q=recall">监管路径：召回</a>
<a class="chip" href="/daily">每日关注</a>
</div>
<div class="dir-note">没有找到你要的产品或企业？可以进入 <a href="/answer">四条线一起查</a>，或查看 <a href="/sources">数据覆盖</a> 了解每个来源覆盖了什么、还缺什么。研究内容在 <a href="/library">研究中心</a>。</div>
"""


def discover_body(q: str) -> str:
    text = " ".join(str(q or "").split())
    if not text:
        text = ""
    companies = []
    categories = []
    try:
        from .aliases import lookup as _alias_lookup
        hits = _alias_lookup(text) if text else []
    except Exception:
        hits = []
    for hit in (hits or [])[:3]:
        cn = str(hit.get("chinese") or "")
        en = str(hit.get("search_as") or hit.get("english") or "")
        if cn and en:
            companies.append({"cn": cn, "en": en})
    try:
        from .aliases import lookup_product_codes
        categories = lookup_product_codes(text) if text else []
    except Exception:
        categories = []
    co_html = "".join(
        f'<a class="discover-card" href="/search?q={quote(item["en"])}"><div class="k">企业 / 公司</div><h2>{_e(item["cn"])} <span class="muted" style="font-weight:400;font-size:14px">{_e(item["en"])}</span></h2><p>进入企业档案：批文与失效、在研试验、专利与公司层级证据。</p><div class="go">打开企业档案 →</div></a>'
        for item in companies
    )
    cat_html = ""
    for item in categories[:4]:
        codes = item.get("codes") or []
        label = str(item.get("label") or "")
        links = "".join(
            f'<a href="/code?code={quote(str(c))}&from_category={quote(label)}">查看 {_e(str(c))} 产品码 →</a>'
            for c in codes
        )
        cat_html += (
            f'<div class="discover-card">'
            f'<div class="k">产品品类 · FDA 产品码 {_e(" / ".join(str(c) for c in codes))}</div>'
            f'<h2>{_e(label)}</h2>'
            f'<p>{_e(item.get("english") or "")}：查看该品类下的器械、批文、规格与失效记录。</p>'
            f'<div class="discover-links">{links}</div></div>'
        )
    cards = co_html + cat_html
    if not cards:
        cards = f'<div class="dir-note">没有把「{_e(text)}」映射到明确的企业或产品品类。可以尝试 <a href="/search?q={quote(text)}">通用检索</a> 或 <a href="/answer?q={quote(text)}">四条线一起查</a>，结果页会说明每条线的覆盖范围。</div>'
    extra = ""
    if companies and categories:
        extra = ('<p class="small muted" style="margin:14px 0 0">这条查询同时保留了企业上下文与产品品类：企业页回答“谁在做”，产品码页回答“这类产品有哪些真实器械记录”。两边都携带原始来源，未找到的字段会明确说明原因。</p>')
    return f"""
<div class="dir-head">
  <div class="kicker">Search Routing · 检索路由</div>
  <h1>「{_e(text)}」的检索入口</h1>
  <p>同一个查询可能同时包含一家企业和一个产品品类。MedRadar 不丢弃其中任何一个上下文，而是把可核验的入口并排给出。</p>
  <form class="dir-search" method="get" action="/search" role="search">
    <input type="search" name="q" value="{_e(text)}" aria-label="继续搜索">
    <button type="submit">重新检索</button>
  </form>
</div>
<div class="discover-result">{cards}</div>
{extra}
<div class="dir-note">这不是演示专用逻辑：页面由企业别名表与 FDA 产品码映射生成，对所有匹配的查询一致生效。若数据不足，页面会给出缺口，而不是编造结果。也可以 <a href="/answer?q={quote(text)}">四条线一起查</a> 或返回 <a href="/directory">产品与企业</a>。</div>
"""


def not_found_body(path: str = "/") -> str:
    """Branded 404 for unknown public paths. Keeps the status 404 and offers real next steps."""
    from urllib.parse import quote
    return f"""
<section class="showcase-hero not-found" style="min-height:52vh">
  <div class="showcase-eyebrow">404 · Page not found</div>
  <h1 class="showcase-title" style="font-size:clamp(30px,4.6vw,52px)">这个页面没有找到</h1>
  <p class="showcase-lede">路径 <span class="not-found-path">{_e(path)}</span> 不存在，可能是旧链接或拼写不同。可以直接搜索，或从下面的入口继续。</p>
  <form class="showcase-search" method="get" action="/search" role="search">
    <input type="search" name="q" placeholder="搜索产品、企业、K 号或技术方向" aria-label="搜索 MedRadar" autocomplete="off">
    <button type="submit">开始检索</button>
  </form>
  <div class="showcase-meta" style="margin-top:18px">
    <a href="/">回到首页</a>
    <a href="/library">研究中心</a>
    <a href="/directory">产品与企业</a>
    <a href="/daily">每日情报</a>
  </div>
</section>
"""
