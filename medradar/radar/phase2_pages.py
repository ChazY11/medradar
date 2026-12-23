"""PHASE II research pages: claims verification, price records, surgical directions.

Renders JSON handed over by the research side under docs/data/phase2 (copied from
D:\\DEPPSKK\\phase2 on 2026-12-23). Hard rules from the handoff:
  * a contract_award_total_obligation is never shown as a unit price;
  * quantity=null means no per-unit figure is derived or implied;
  * every claim shows the vendor wording, verification grade, evidence and what is still open.
"""
from __future__ import annotations

import html as _html
import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

_DIR = Path(__file__).resolve().parents[2] / "docs" / "data" / "phase2"


def _e(v: Any) -> str:
    return _html.escape("" if v is None else str(v), quote=True)


def _load(name: str, default: Any) -> Any:
    try:
        return json.loads((_DIR / name).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - missing file renders as an empty state
        return default


def _badge(text: str, tone: str = "") -> str:
    return f'<span class="tag fp-tag{(" fp-tag--" + tone) if tone else ""}">{_e(text)}</span>'


def _num(v: Any) -> str:
    try:
        f = float(v)
        return f"{f:,.2f}" if f != int(f) else f"{int(f):,}"
    except Exception:  # noqa: BLE001
        return str(v if v is not None else "—")


def claims_page(grade: str = "", product: str = "") -> str:
    payload = _load("claims.json", {"claims": []})
    claims = payload.get("claims") or []
    grades = sorted({str(c.get("verify") or "") for c in claims})
    products = sorted({str(c.get("product") or "") for c in claims})
    grade = " ".join(str(grade or "").split())
    product = " ".join(str(product or "").split())
    shown = [c for c in claims
             if (not grade or str(c.get("verify") or "") == grade)
             and (not product or str(c.get("product") or "") == product)]
    chips = ['<a class="chip" href="/claims">全部 ' + str(len(claims)) + '</a>']
    for g in grades:
        cls = " chip--on" if g == grade else ""
        chips.append(f'<a class="chip{cls}" href="/claims?grade={quote(g)}">{_e(g)}</a>')
    cards = []
    for c in shown:
        cards.append(
            '<article class="card claim-card" style="margin:12px 0">'
            f'<p class="small muted">{_e(c.get("id"))} · {_e(c.get("product"))}</p>'
            f'<h2 style="font-size:19px">厂商原话</h2><blockquote>{_e(c.get("vendor_claim"))}</blockquote>'
            f'<p class="small">{_badge("核查分级：" + str(c.get("verify") or "未分级"), "live")}</p>'
            f'<p class="small"><b>来源</b>：{_e(c.get("source"))}</p>'
            f'<p class="small"><b>监管/文献证据</b>：{_e(c.get("evidence"))}</p>'
            f'<p class="small"><b>仍待验证</b>：{_e(c.get("remaining"))}</p>'
            '</article>')
    empty = "" if cards else '<div class="gap">这个分级下没有记录。</div>'
    gen = _e(payload.get("generated_at") or "—")
    return (
        '<div class="dir-head"><div class="kicker">Claims verification · 声明核查</div>'
        '<h1>厂商声明核查</h1>'
        '<p class="lede">把厂商自己的说法（原话）和监管文件、论文证据逐条对照：哪些已被直接证据证实，哪些只是宣传。</p>'
        f'<p class="small muted">数据生成：{gen} · 共 {len(claims)} 条声明 · 分级是对证据强度的判断，不是对产品好坏的评分。</p>'
        '</div>'
        '<div class="chips" style="margin:10px 0">' + "".join(chips) + '</div>'
        + '<form class="dir-search" method="get" action="/claims" role="search" style="margin:8px 0">'
          + (f'<input type="hidden" name="grade" value="{_e(grade)}">' if grade else "")
          + '<select name="product" aria-label="按产品筛选"><option value="">全部产品</option>'
          + "".join(f'<option value="{_e(p)}"{" selected" if p == product else ""}>{_e(p)}</option>' for p in products)
          + '</select><button type="submit">按产品筛选</button></form>'
        + "".join(cards) + empty +
        '<div class="dir-note"><a href="/surgery">外科频道</a> · <a href="/pricing">价格记录</a> · <a href="/directory">产品与企业</a></div>'
    )


def pricing_page(kind: str = "", maker: str = "", q: str = "") -> str:
    recs: list[dict[str, Any]] = []
    for name in ("price-records.json", "price-records-gpo.json"):
        d = _load(name, {})
        recs.extend(d.get("records") or [])
    kind = " ".join(str(kind or "").split())
    maker = " ".join(str(maker or "").split())
    q = " ".join(str(q or "").split())
    def is_unit(r: dict[str, Any]) -> bool:
        return str(r.get("is_unit_price")).lower() == "true"
    makers = sorted({str(r.get("manufacturer") or "").strip() for r in recs if r.get("manufacturer")})
    needle = q.lower()
    def matches(r: dict[str, Any]) -> bool:
        if kind == "unit" and not is_unit(r):
            return False
        if kind == "total" and is_unit(r):
            return False
        if maker and str(r.get("manufacturer") or "").strip().lower() != maker.lower():
            return False
        if needle and needle not in " ".join(str(r.get(k) or "") for k in ("manufacturer", "brand", "model", "label", "specification")).lower():
            return False
        return True
    shown = [r for r in recs if matches(r)]
    n_unit = sum(1 for r in recs if is_unit(r))
    n_total = len(recs) - n_unit
    chips = (
        f'<a class="chip{" chip--on" if not kind else ""}" href="/pricing">全部 {len(recs)}</a>'
        f'<a class="chip{" chip--on" if kind == "unit" else ""}" href="/pricing?kind=unit">单价 {n_unit}</a>'
        f'<a class="chip{" chip--on" if kind == "total" else ""}" href="/pricing?kind=total">合同总额（非单价）{n_total}</a>')
    cards = []
    for r in shown[:120]:
        unit = is_unit(r)
        qty = r.get("quantity")
        qty_txt = "未披露" if qty in (None, "", "None") else _e(qty)
        cur = _e(r.get("original_currency") or "")
        if unit:
            headline = f'<p><b>单价</b>：{cur} {_num(r.get("original_amount"))}' + (
                f' <span class="small muted">（数量单位：{_e(r.get("quantity_unit"))}）</span>' if r.get("quantity_unit") not in (None, "", "None") else '') + '</p>'
        else:
            headline = (f'<p style="background:#fff4e5;padding:8px 10px;border-radius:8px"><b>⚠ 合同总额（非单价）</b>：'
                        f'{cur} {_num(r.get("original_amount"))} · 数量 {qty_txt} — 不得推算为每台/每件价格</p>')
        src = r.get("original_file") or ""
        src_html = f'<a href="{_e(src)}" target="_blank" rel="noopener noreferrer">原始文件/记录 ↗</a>' if str(src).startswith("http") else _e(src or "—")
        cards.append(
            '<article class="card" style="margin:12px 0">'
            f'<p class="small muted">{_e(r.get("record_id"))} · {_e(r.get("transaction_date"))} · {_e(r.get("country"))}</p>'
            f'<h2 style="font-size:18px">{_e(r.get("manufacturer"))} · {_e(r.get("brand"))} {_e(r.get("model"))}</h2>'
            f'{headline}'
            f'<p class="small">类型：{_e(r.get("price_type"))} · 来源：{_e(r.get("source_name"))} · 主体：{_e(r.get("recipient") or "—")}</p>'
            f'<p class="small">可比性：{_e(r.get("price_comparability") or "—")}</p>'
            f'<p class="small muted">{_e(r.get("notes") or "")}</p>'
            f'<p class="small">{src_html}</p>'
            '</article>')
    empty = "" if cards else '<div class="gap">这个筛选下没有记录。</div>'
    return (
        '<div class="dir-head"><div class="kicker">Price records · 价格记录</div>'
        '<h1>公开采购价格记录</h1>'
        '<p class="lede">只展示可核对的原始记录。合同总额、单价、GPO 合同价是三种不同的东西，逐条标注、绝不混算。</p>'
        f'<p class="small muted">共 {len(recs)} 条：单价 {n_unit} 条、合同总额（非单价）{n_total} 条。数量为 null 的记录不显示每台/每件价格。</p>'
        '</div>'
        '<div class="chips" style="margin:10px 0">' + chips + '</div>'
        + '<form class="dir-search" method="get" action="/pricing" role="search" style="margin:8px 0">'
          + (f'<input type="hidden" name="kind" value="{_e(kind)}">' if kind else "")
          + '<select name="maker" aria-label="按厂商筛选"><option value="">全部厂商</option>'
          + "".join(f'<option value="{_e(x)}"{" selected" if x.lower() == maker.lower() else ""}>{_e(x)}</option>' for x in makers)
          + '</select>'
          + f'<input type="search" name="q" value="{_e(q)}" placeholder="型号/品牌/关键词，如 MX850" aria-label="按型号检索">'
          + '<button type="submit">筛选</button></form>'
        + f'<p class="small muted">当前筛选结果：{len(shown)} 条（共 {len(recs)} 条）</p>'
        + "".join(cards) + empty +
        '<div class="dir-note"><a href="/claims">声明核查</a> · <a href="/surgery">外科频道</a> · <a href="/directory">产品与企业</a></div>'
    )


_SURG_FLAG_DIR = Path(__file__).resolve().parents[2] / "docs" / "data" / "surgical-flagships"


def _surgery_flagships_html() -> str:
    """Kimi surgical-flagship research batch (PR #2237, 10 products) rendered as collapsible cards."""
    files = sorted(_SURG_FLAG_DIR.glob("*.json")) if _SURG_FLAG_DIR.is_dir() else []
    if not files:
        return ""
    cards = []
    for fp in files:
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(d, dict):
            continue
        ident = d.get("identity") if isinstance(d.get("identity"), dict) else {}
        kps = [k for k in (d.get("key_parameters") or []) if isinstance(k, dict)]
        srcs = [x for x in (d.get("sources") or []) if isinstance(x, dict)]
        regs = [r for r in (d.get("regulatory") or []) if isinstance(r, dict)]
        ks = " / ".join(str(r.get("k_number") or "") for r in regs if r.get("k_number"))
        params = "；".join(
            f"{k.get('parameter_name_zh') or k.get('parameter_name_en') or '参数'}：{k.get('value')}"
            for k in kps[:2])
        links = "".join(
            f'<li><a href="{_e(x.get("url"))}" target="_blank" rel="noopener noreferrer">{_e(x.get("title") or x.get("id") or "来源")} ↗</a></li>'
            for x in srcs[:3] if str(x.get("url") or "").startswith("http"))
        cards.append(
            '<details class="card" style="margin:10px 0"><summary><b>'
            f'{_e(d.get("title_zh") or d.get("slug") or fp.stem)}</b>'
            f'<span class="small muted"> · {_e(ident.get("manufacturer") or "")}'
            f' · {len(srcs)} 条来源 · {len(kps)} 项参数</span></summary>'
            f'<p class="small muted">{_e(d.get("title_en") or "")}</p>'
            f'<p class="small"><b>注册证据</b>：{_e(ks or "—")} · <b>参数</b>：{_e(params or "—")}</p>'
            + (f'<p class="small"><b>证据来源</b></p><ul class="small">{links}</ul>' if links else "")
            + '</details>')
    if not cards:
        return ""
    return ('<div class="showcase-section-kicker">外科旗舰技术档案（研究批次 2026-12-23 · 10 款）</div>'
            '<p class="small muted">协作侧外科旗舰研究：每款含注册编号、关键参数、来源链接与证据边界（点开查看）。</p>'
            + "".join(cards))


def surgery_page() -> str:
    dirs = (_load("surgical-directions.json", {}) or {}).get("directions") or []
    deep = (_load("surgical-deep-dives.json", {}) or {}).get("products") or []
    rows = "".join(
        f'<tr><td><b>{_e(d.get("direction"))}</b></td><td>{_e(d.get("category"))}</td><td>{_e(d.get("maturity"))}</td>'
        f'<td class="small">{_e(d.get("key_players"))}</td><td class="small">{_e(d.get("representative_products"))}</td>'
        f'<td class="small">{_e(d.get("fda_product_codes"))}</td><td class="small">{_e(d.get("tech_focus"))}</td></tr>'
        for d in dirs)
    cards = []
    for p in deep:
        params = p.get("parameters") or []
        if isinstance(params, str):
            params = [params]
        gaps = p.get("gaps") or []
        if isinstance(gaps, str):
            gaps = [gaps]
        cards.append(
            '<article class="card" style="margin:12px 0">'
            f'<p class="small muted">{_e(p.get("id"))} · {_e(p.get("family"))}</p>'
            f'<h2 style="font-size:19px">{_e(p.get("brand"))} · {_e(p.get("manufacturer"))}</h2>'
            f'<p class="small"><b>型号/变体</b>：{_e(p.get("variants"))}</p>'
            f'<p class="small">{_e(p.get("description"))}</p>'
            f'<p class="small"><b>关键参数</b>：{_e("；".join(str(x) for x in params[:6]))}</p>'
            f'<p class="small"><b>技术要点</b>：{_e(str(p.get("tech") or "")[:600])}</p>'
            f'<p class="small"><b>证据缺口</b>：{_e("；".join(str(x) for x in gaps[:5]))}</p>'
            '</article>')
    return (
        '<div class="dir-head"><div class="kicker">Surgery channel · 外科频道</div>'
        '<h1>外科 25 个技术方向</h1>'
        '<p class="lede">能量外科、吻合与闭合、内镜与机器人等方向的企业、代表产品、FDA 产品码与技术焦点。</p>'
        f'<p class="small muted">方向 {len(dirs)} 个 · 首批深档 {len(deep)} 个。来自协作侧研究批次 2026-12-23。</p></div>'
        '<div class="card" style="overflow-x:auto"><table><thead><tr><th>方向</th><th>类别</th><th>成熟度</th><th>主要玩家</th>'
        '<th>代表产品</th><th>FDA 码</th><th>技术焦点</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
        '<div class="showcase-section-kicker">首批深档（10 个产品/产品族）</div>' + "".join(cards) +
        _surgery_flagships_html() +
        '<div class="dir-note"><a href="/claims">声明核查</a> · <a href="/pricing">价格记录</a> · <a href="/directory">产品与企业</a></div>'
    )
