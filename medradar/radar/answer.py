"""One query, four lanes, on one page.

Why
---
Measured 2026-11-30 against the live site: the one search box answered 「膝关节」 with a redirect to the trials view (good),
「Medtronic」 to the device search, 「PMC13788955」 to a paper - but a reader had to know which lane held the answer, and each
destination showed only its own lane. Somebody asking "what does this site know about X" needed four tries.

What this does not do
---------------------
It does not pretend the lanes are equal. The patent lane holds a few hundred applicant records, so a patent miss is usually
**coverage**, not absence; the trials lane is keyed by sponsor query, so a device brand finds nothing there while its parent
company finds hundreds. Each lane therefore reports what it searched and how much it holds, and the page repeats it.
"""

from __future__ import annotations

import html as _html
import json
from typing import Any, Mapping

from . import quiet

#: How much of each lane exists at all, so a zero can be read as "not covered" rather than "does not exist".
_LANE_LIMITS = {
    "devices": ("公司名与品牌名", "UDI 注册表"),
    "trials": ("试验标题与申办方", "ClinicalTrials.gov 抓取"),
    "papers": ("论文标题", "Europe PMC / 预印本"),
    "patents": ("申请人（受让人）名称", "Google Patents / bulk 导入"),
}


def _trial_status_label(status: Any) -> str:
    """试验状态给中文标签 + 英文原名 —— 2026-12-14：检索结果里印的是裸枚举（「… · COMPLETED」）。"""
    text = str(status or "").strip()
    if not text:
        return ""
    try:
        from .pages import TRIAL_STATUS_ZH

        label = TRIAL_STATUS_ZH.get(text)
    except Exception:  # noqa: BLE001 - 标签表读不到就原样显示
        label = None
    return f"{label}（{text}）" if label else text


def _display_text(value: Any) -> str:
    """Decode HTML entities in stored display labels once; pages.esc still escapes markup afterwards.

    Real CUA found udi_device brand names carrying numeric/named entities (&#8482;, &#174;, &trade;);
    escaping them again printed the entity source literally. Unicoding known entities yields the
    intended ®/™ glyphs, while any resulting markup characters are escaped by the page layer.
    """
    return str(_html.unescape(str(value)))


def _like(text: str) -> str:
    return f"%{text}%"


def _q(text: str) -> str:
    """把查询词放进 URL 参数里 —— 行上的链接要能直接点进公司/器械页。"""
    from urllib.parse import quote

    return quote(str(text or "").strip())


def cache_key(text: str, alias: str = "") -> str:
    """Stable cache key for /answer: exact normalized query text + alias."""
    return "answer:" + " ".join(str(text or "").split()) + ":" + str(alias or "").strip()


def search(store: Any, query: str, *, sample: int = 5) -> dict[str, Any]:
    """Counts and a few examples per lane. Every number comes from a query that was actually run."""
    text = " ".join(str(query or "").split())
    out: dict[str, Any] = {"query": text, "lanes": [], "available": bool(text)}
    if not text:
        return out
    pattern = _like(text)

    def lane(key: str, total: int | None, rows: list[dict[str, Any]], note: str = "",
             href: str = "") -> None:
        label, source = _LANE_LIMITS[key]
        out["lanes"].append({"key": key, "searched": label, "source": source, "total": total,
                             "rows": rows, "note": note, "href": href})

    # --- devices: company names, with how many devices each holds -----------------------------------------------
    try:
        # Round 184: this lane searched **company names only**, so `/answer?q=K213506` reported four empty lanes while `/device?query=K213506`
        # answered fine - the same "found on one page, not found on another" defect the jump fixes were about. An identifier is looked up in
        # the register before the name search, and the lane says which of the two answered.
        identifier = str(text).strip().upper()
        id_rows: list[dict[str, str]] = []
        if identifier:
            try:
                # `COLLATE NOCASE`, not `UPPER(column)`: wrapping the column in a function disables `idx_udi_model_nocase` and turns this into a
                # full scan of 5,258,159 rows - measured 2.77 s for one lookup, which is what made `/answer` take 10 s cold. With the collation
                # the same predicate uses the index.
                for di, brand, company in store.conn.execute(
                        "SELECT di, brand_name, company_name FROM udi_device WHERE version_or_model = ? COLLATE NOCASE "
                        "OR di = ? OR labeler_duns = ? LIMIT ?", (identifier, identifier, identifier, sample)):
                    id_rows.append({"title": _display_text(brand or "（无品牌名）"),
                                    "extra": f"{company or ''} · DI {di}",
                                    "href": f"/device?q={_q(brand or '')}"})
            except Exception as error:  # noqa: BLE001 - identifier lookup is a bonus, not a requirement
                quiet.note("answer_devices_id", error)
            if not id_rows:
                try:
                    for (number,) in store.conn.execute(
                            "SELECT DISTINCT submission_number FROM udi_premarket WHERE UPPER(submission_number) = ? LIMIT ?",
                            (identifier, sample)):
                        id_rows.append({"title": str(number), "extra": "批文号 · 见器械档案",
                                        "href": f"/device?q={_q(number)}"})
                except Exception as error:  # noqa: BLE001
                    quiet.note("answer_devices_knum", error)
            if not id_rows:
                # PHASE III (2026-12-29, real Chrome): clicking K250854 on the Comen company page led here and the
                # page said "四条线都没有命中", while /device?query=K250854 answered with the device and udi_premarket
                # is a stale slice without this clearance. The radar DB's openFDA 510(k) observations do hold it;
                # look the identifier up there by exact official_identifier (indexed), same source as the company table.
                try:
                    from . import event_library as _event_library

                    _rcon = _event_library._connect()
                    if _rcon is not None:
                        try:
                            for _off, _payload, _url in _rcon.execute(
                                    "SELECT o.official_identifier, v.payload, o.source_url FROM observation o"
                                    " JOIN observation_version v ON v.version_id = o.latest_version_id"
                                    " WHERE o.official_identifier = ? AND o.source = 'openfda_device' LIMIT ?",
                                    (identifier, sample)).fetchall():
                                try:
                                    _d = json.loads(_payload or "{}")
                                except Exception:  # noqa: BLE001 - unreadable payload still names the number
                                    _d = {}
                                _name = str(_d.get("device_name") or _off or "")
                                _bits = [str(_d.get("applicant") or "").strip()]
                                if _d.get("decision_date"):
                                    _bits.append("批准日 " + str(_d.get("decision_date"))[:10])
                                if _d.get("product_code"):
                                    _bits.append("产品码 " + str(_d.get("product_code")))
                                _bits.append("510(k) 批文 · 雷达 FDA 观测库")
                                id_rows.append({"title": _name, "extra": " · ".join(b for b in _bits if b),
                                                "href": f"/device?query={_q(_d.get('k_number') or _off or identifier)}"})
                        finally:
                            _rcon.close()
                except Exception as error:  # noqa: BLE001 - identifier lookup is a bonus, not a requirement
                    quiet.note("answer_devices_radar510k", error)
        # Chinese company aliases (飞利浦 → Philips, 美敦力 → Medtronic) and query text inside
        # a mixed phrase (「美敦力吻合器」) cannot match English UDI rows with a raw LIKE.
        alias_names: list[tuple[str, str]] = []
        try:
            from .aliases import lookup as _alias_lookup

            for _hit in (_alias_lookup(text) or []):
                _cn = str(_hit.get("chinese") or "").strip()
                _sa = str(_hit.get("search_as") or _hit.get("english") or "").strip()
                if _cn and _cn in text and _sa and _sa.lower() != text.lower():
                    _pair = (_cn, _sa)
                    if _pair not in alias_names:
                        alias_names.append(_pair)
        except Exception as error:  # noqa: BLE001 - alias table is a bridge, not a requirement
            quiet.note("answer_devices_alias", error)

        model_rows: list[dict[str, str]] = []
        try:
            for di, brand, model, company in store.conn.execute(
                    "SELECT di, brand_name, version_or_model, company_name FROM udi_device"
                    " WHERE brand_name LIKE ? OR version_or_model LIKE ? LIMIT ?",
                    (pattern, pattern, sample)):
                model_rows.append({"title": _display_text(brand or model or "（无品牌名）"),
                                   "extra": f"{company or ''} · 型号 {model or ''} · DI {di}",
                                   "href": f"/device?q={_q(model or brand or '')}"})
        except Exception as error:  # noqa: BLE001
            quiet.note("answer_devices_model", error)

        total = int(store.conn.execute(
            "SELECT COUNT(*) FROM udi_company WHERE company_name LIKE ?", (pattern,)).fetchone()[0])
        rows = [{"title": _display_text(name), "extra": f"{int(count or 0):,} 件器械",
                 "href": f"/company?q={_q(name)}"}
                for name, count in store.conn.execute(
                    "SELECT company_name, device_count FROM udi_company"
                    " WHERE company_name LIKE ? ORDER BY device_count DESC LIMIT ?", (pattern, sample))]
        seen_company = {str(r["title"]) for r in rows}
        alias_notes = []
        for cn, search_as in alias_names:
            apattern = _like(search_as)
            atotal = int(store.conn.execute(
                "SELECT COUNT(*) FROM udi_company WHERE company_name LIKE ?", (apattern,)).fetchone()[0])
            arows = [{"title": str(name), "extra": f"{int(count or 0):,} 件器械",
                      "href": f"/company?q={_q(name)}"}
                     for name, count in store.conn.execute(
                         "SELECT company_name, device_count FROM udi_company"
                         " WHERE company_name LIKE ? ORDER BY device_count DESC LIMIT ?", (apattern, sample))
                     if str(name) not in seen_company]
            if atotal or arows:
                total += atotal
                rows.extend(r for r in arows if str(r["title"]) not in seen_company)
                seen_company.update(str(r["title"]) for r in arows)
                alias_notes.append(f"「{cn}」按企业别名表展开为「{search_as}」查询（来源：企业别名表）")
        id_titles = {str(x["title"]) for x in id_rows}
        # Round 227: model_rows is explicitly LIMIT sample (default 5) for display. Those sampled
        # rows are examples, not a count. Adding len(model_unique) to total made Biomet jump from
        # the 14 company-name hits to 19, while udi_device actually had 1573 fuzzy brand/model
        # matches; the number changed with the page size. Count company-name hits plus exact
        # identifier hits only; keep fuzzy model/brand matches as examples in the rows.
        model_examples = [r for r in model_rows if str(r["title"]) not in id_titles]
        rows = (id_rows + model_examples + rows)[:sample]
        note_parts = []
        if id_rows:
            note_parts.append("按编号命中的排在前面（型号 / DI / DUNS / 批文号），其后是公司名匹配")
        if model_rows:
            note_parts.append("列表另含 UDI 型号/品牌名模糊匹配示例（展示样本，不计入公司名命中数）")
        note_parts.extend(alias_notes)
        lane("devices", total + len(id_rows), rows,
             href=f"/device?query={_q(text)}" if not alias_names else f"/device?query={_q(alias_names[0][1])}",
             note="；".join(note_parts))
    except Exception as error:  # noqa: BLE001 - one lane failing must not empty the page
        lane("devices", None, [], note=f"这条线读不出来：{type(error).__name__}")

    # --- trials: a clinical direction uses the same bucket logic the trials page uses ---------------------------
    # Measured 2026-11-30: 「膝关节」 matched 0 titles because the titles are English; the trials page reports 33 because it
    # buckets on interventions as well. A search box that printed 0 there would contradict the page next door.
    bucket_hit = None
    try:
        from .trial_buckets import BUCKETS, summary as bucket_summary

        if text in BUCKETS:
            bucket_hit = int((bucket_summary(store.conn)["counts"] or {}).get(text) or 0)
    except Exception:  # noqa: BLE001 - no bucket summary means fall through to the text match
        bucket_hit = None
    try:
        if bucket_hit is not None:
            total = bucket_hit
            # The examples must be examples OF this bucket. Measured 2026-11-30: the first version listed the five newest
            # recruiting trials whatever they were, so 「膝关节」 was illustrated by a rectal-cancer trial - a sample that
            # does not support the claim is worse than no sample.
            from .trial_buckets import buckets_for

            rows = []
            for title, sponsor, status, interventions, query_key, nct_id in store.conn.execute(
                    "SELECT title, lead_sponsor, status, interventions, query_key, nct_id FROM trial"
                    " WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')"
                    " ORDER BY start_date DESC"):
                blob = " ".join(str(part or "") for part in (title, interventions, query_key))
                if text in buckets_for(blob):
                    rows.append({"title": str(title)[:160], "extra": f"{sponsor} · {_trial_status_label(status)}",
                                 "href": f"/trials?q={_q(nct_id)}"})
                    if len(rows) >= sample:
                        break
            lane("trials", total, rows, href=f"/trials?direction={_q(text)}",
                 note="按方向归类命中（和试验页同一个判据，含干预措施，不只是标题）。")
        else:
            # Scholar concepts expand Chinese/English technical queries into AND groups. Measure: 脉冲电场消融
            # (raw text) returned 0 trials while pulsed field ablation matches 67 studies across title/sponsor/
            # interventions/query_key; 美敦力吻合器 returns 11 with Medtronic AND stapler.
            _expanded = None
            try:
                from .scholar_terms import expand_query as _expand_query

                _e = _expand_query(text)
                if _e.get("concepts") and _e.get("groups"):
                    _expanded = _e
            except Exception:  # noqa: BLE001
                _expanded = None
            if _expanded is not None:
                _clauses = []
                _params: list[Any] = []
                for _g in _expanded["groups"]:
                    _ors = []
                    for _term in _g:
                        for _col in ("title", "lead_sponsor", "interventions", "query_key"):
                            _ors.append(f"{_col} LIKE ?")
                            _params.append(f"%{_term}%")
                    _clauses.append("(" + " OR ".join(_ors) + ")")
                _where = " AND ".join(_clauses)
                total = store.conn.execute(
                    f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE {_where}", tuple(_params)).fetchone()[0]
                raw_count = store.conn.execute(
                    f"SELECT COUNT(*) FROM trial WHERE {_where}", tuple(_params)).fetchone()[0]
                rows = [{"title": str(title)[:160], "extra": f"{sponsor} · {_trial_status_label(status)}",
                         "href": f"/trials?q={_q(nct_id)}"}
                        for title, sponsor, status, nct_id in store.conn.execute(
                            f"SELECT MAX(title), MAX(lead_sponsor), MAX(status), nct_id FROM trial"
                            f" WHERE {_where} GROUP BY nct_id ORDER BY MAX(start_date) DESC LIMIT ?",
                            tuple(_params) + (sample,))]
                _collapsed = int(raw_count) - int(total)
                _desc = " / ".join("|".join(str(x) for x in g[:3]) for g in _expanded["groups"][:3])
                _dedupe = (f"按 NCT 去重：{int(total):,} 个试验；表里是 {int(raw_count):,} 行，合并掉的 {_collapsed:,} 行不是新试验。"
                           if _collapsed > 0 else "")
                lane("trials", int(total), rows, href=f"/trials?q={_q(text)}",
                     note="；".join(part for part in (
                         f"按 Scholar 查询扩展（{_desc}）组合匹配标题、申办方、干预措施与查询键",
                         _dedupe,
                         "0 表示这些扩展字段里没有组合命中，不代表没有相关试验。") if part))
            else:
                total = store.conn.execute(
                    "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
                    (pattern, pattern)).fetchone()[0]
                raw_count = store.conn.execute(
                    "SELECT COUNT(*) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
                    (pattern, pattern)).fetchone()[0]
                rows = [{"title": str(title), "extra": f"{sponsor} · {_trial_status_label(status)}",
                         "href": f"/trials?q={_q(nct_id)}"}
                        for title, sponsor, status, nct_id in store.conn.execute(
                            "SELECT MAX(title), MAX(lead_sponsor), MAX(status), nct_id FROM trial"
                            " WHERE title LIKE ? OR lead_sponsor LIKE ? GROUP BY nct_id"
                            " ORDER BY MAX(start_date) DESC LIMIT ?",
                            (pattern, pattern, sample))]
                collapsed = int(raw_count) - int(total)
                note = (f"按 NCT 去重：{int(total):,} 个试验。表里是 {int(raw_count):,} 行——同一试验在多个查询名下各存一行，"
                        f"合并掉的 {collapsed:,} 行不是新试验。" if collapsed > 0 else "")
                _scope = ("试验线查标题与申办方；表里没有简要说明列，所以 0 表示「这两列里没有」，"
                          "不代表没有相关试验。")
                lane("trials", int(total), rows, href=f"/trials?q={_q(text)}",
                     note="；".join(part for part in (note, _scope) if part))
    except Exception as error:  # noqa: BLE001
        lane("trials", None, [], note=f"这条线读不出来：{type(error).__name__}")

    # --- papers: Scholar local FTS5 (with bilingual query expansion) --------------------------------
    try:
        from .scholar import search_local as _scholar_search
        try:
            _sres = _scholar_search(text, limit=max(sample, 5))
            _rows = []
            for _r in (_sres.get("results") or [])[:sample]:
                _rows.append({
                    "title": str(_r.get("title") or _r.get("paper_id") or "")[:160],
                    "extra": f"{_r.get('journal') or ''} · {str(_r.get('published_at') or '')[:10]}",
                    "href": f"/paper?id={_q(_r.get('paper_id') or '')}",
                })
            _exp = _sres.get("expanded") or {}
            _terms = "、".join((_exp.get("expanded_terms") or [])[:6])
            _cover = (f"Scholar 本地索引检索标题/摘要/全文；查询扩展：{_terms or '无'}；"
                      f"本地总量 {int(_sres.get('index', {}).get('total_papers') or 0):,} 篇，"
                      f"命中 {int(_sres.get('total') or 0):,} 篇。")
            lane("papers", int(_sres.get("total") or 0), _rows, href=f"/scholar?q={_q(text)}", note=_cover)
        except FileNotFoundError:
            # Scholar index not built yet: preserve the old title/abstract lane and state its coverage.
            try:
                total = int(store.conn.execute(
                    "SELECT COUNT(*) FROM paper_meta m LEFT JOIN paper_abstract a ON a.paper_id = m.paper_id"
                    " WHERE m.title LIKE ? OR a.abstract LIKE ?", (pattern, pattern)).fetchone()[0])
                rows = [{"title": str(title)[:160], "extra": f"{journal or ''} · {str(published or '')[:10]}",
                         "href": f"/paper?id={_q(paper_id)}"}
                        for paper_id, title, journal, published in store.conn.execute(
                            "SELECT m.paper_id, m.title, m.journal, m.published_at FROM paper_meta m"
                            " LEFT JOIN paper_abstract a ON a.paper_id = m.paper_id"
                            " WHERE m.title LIKE ? OR a.abstract LIKE ?"
                            " ORDER BY m.published_at DESC LIMIT ?", (pattern, pattern, sample))]
            except Exception:
                total = int(store.conn.execute("SELECT COUNT(*) FROM paper_meta WHERE title LIKE ?", (pattern,)).fetchone()[0])
                rows = [{"title": str(title)[:160], "extra": f"{journal or ''} · {str(published or '')[:10]}",
                         "href": f"/paper?id={_q(paper_id)}"}
                        for paper_id, title, journal, published in store.conn.execute(
                            "SELECT paper_id, title, journal, published_at FROM paper_meta WHERE title LIKE ? ORDER BY published_at DESC LIMIT ?", (pattern, sample))]
            try:
                _papers = int(store.conn.execute("SELECT COUNT(*) FROM paper_meta").fetchone()[0])
                _abstracts = int(store.conn.execute("SELECT COUNT(*) FROM paper_abstract").fetchone()[0])
            except Exception:
                _papers = _abstracts = 0
            _cover = (f"Scholar 索引尚未构建；回退标题/摘要 LIKE，摘要覆盖 {_abstracts:,}/{_papers:,} 篇。")
            lane("papers", total, rows, href=f"/preprints?q={_q(text)}", note=_cover)
    except Exception as error:  # noqa: BLE001
        lane("papers", None, [], note=f"这条线读不出来：{type(error).__name__}")

    # --- patents: applicant only, and the reason a zero is usually coverage -------------------------------------
    try:
        # LIKE on the organisation name, applicant rows only: an exact-name lookup answered 0 for 「Biomet」 while the
        # table held "ZIMMER BIOMET SPINE" (measured 2026-11-30). Titles are searched too so engineering terms can hit.
        _expanded_p = None
        try:
            from .scholar_terms import expand_query as _expand_query_p

            _ep = _expand_query_p(text)
            if _ep.get("concepts") and _ep.get("groups"):
                _expanded_p = _ep
        except Exception:  # noqa: BLE001
            _expanded_p = None
        if _expanded_p is not None:
            _pclauses = []
            _pparams: list[Any] = []
            for _g in _expanded_p["groups"]:
                _pors = []
                for _term in _g:
                    _pct = f"%{str(_term).upper()}%"
                    _pors.append("(a.organization_norm LIKE ? OR p.title LIKE ? COLLATE NOCASE)")
                    _pparams.extend([_pct, _pct])
                _pclauses.append("(" + " OR ".join(_pors) + ")")
            _pwhere = (" AND ".join(_pclauses) +
                       " AND COALESCE(a.assignee_type,'applicant') <> 'query_matched'")
            total = int(store.conn.execute(
                "SELECT COUNT(DISTINCT a.patent_id) FROM bulk_patent_assignee a"
                " JOIN bulk_patent p ON p.patent_id = a.patent_id"
                f" WHERE {_pwhere}", tuple(_pparams)).fetchone()[0])
            rows = [{"title": str(title or "")[:160], "extra": f"{org} · {str(date or '')[:10]}"}
                    for title, org, date in store.conn.execute(
                        "SELECT p.title, a.organization_norm, p.patent_date"
                        " FROM bulk_patent_assignee a JOIN bulk_patent p ON p.patent_id = a.patent_id"
                        f" WHERE {_pwhere} ORDER BY p.patent_date DESC LIMIT ?",
                        tuple(_pparams) + (sample,))]
            _pdesc = " / ".join("|".join(str(x) for x in g[:3]) for g in _expanded_p["groups"][:3])
            lane("patents", total, rows, href=f"/sources",
                 note=f"专利线按 Scholar 查询扩展（{_pdesc}）组合匹配申请人（受让人）与标题；只收了申请人字段明确的记录，"
                      "检索命中的那批不计入；所以这里的 0 通常表示「还没覆盖到」，不是「没有专利」。")
        else:
            _pattern = f"%{text.upper()}%"
            total = int(store.conn.execute(
                "SELECT COUNT(DISTINCT a.patent_id) FROM bulk_patent_assignee a"
                " JOIN bulk_patent p ON p.patent_id = a.patent_id"
                " WHERE (a.organization_norm LIKE ? OR UPPER(p.title) LIKE ?)"
                "   AND COALESCE(a.assignee_type,'applicant') <> 'query_matched'",
                (_pattern, _pattern)).fetchone()[0])
            rows = [{"title": str(title or "")[:160], "extra": f"{org} · {str(date or '')[:10]}"}
                    for title, org, date in store.conn.execute(
                        "SELECT p.title, a.organization_norm, p.patent_date"
                        " FROM bulk_patent_assignee a JOIN bulk_patent p ON p.patent_id = a.patent_id"
                        " WHERE (a.organization_norm LIKE ? OR UPPER(p.title) LIKE ?)"
                        "   AND COALESCE(a.assignee_type,'applicant') <> 'query_matched'"
                        " ORDER BY p.patent_date DESC LIMIT ?", (_pattern, _pattern, sample))]
            lane("patents", total, rows, href=f"/sources",
                 note="专利线查的是申请人（受让人）与标题；只收了申请人字段明确的记录，"
                      "检索命中的那批不计入；所以这里的 0 通常表示「还没覆盖到」，不是「没有专利」。")
    except Exception as error:  # noqa: BLE001
        lane("patents", None, [], note=f"这条线读不出来：{type(error).__name__}")

    return out


def totals(result: Mapping[str, Any]) -> dict[str, int | None]:
    """A one-line summary: how many of the four lanes answered, and how many hits in all."""
    lanes = result.get("lanes") or []
    answered = [lane for lane in lanes if lane.get("total") is not None]
    return {"lanes": len(lanes), "answered": len(answered),
            "hits": sum(int(lane["total"] or 0) for lane in answered)}


__all__ = ["search", "totals"]
