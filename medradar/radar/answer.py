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


def _like(text: str) -> str:
    return f"%{text}%"


def _q(text: str) -> str:
    """把查询词放进 URL 参数里 —— 行上的链接要能直接点进公司/器械页。"""
    from urllib.parse import quote

    return quote(str(text or "").strip())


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
                    id_rows.append({"title": str(brand or "（无品牌名）"),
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
        total = store.conn.execute(
            "SELECT COUNT(*) FROM udi_company WHERE company_name LIKE ?", (pattern,)).fetchone()[0]
        rows = [{"title": str(name), "extra": f"{int(count or 0):,} 件器械",
                 "href": f"/company?q={_q(name)}"}
                for name, count in store.conn.execute(
                    "SELECT company_name, device_count FROM udi_company"
                    " WHERE company_name LIKE ? ORDER BY device_count DESC LIMIT ?", (pattern, sample))]
        if id_rows:
            lane("devices", int(total) + len(id_rows), id_rows + rows,
                 href=f"/device?query={_q(text)}", note="按编号命中的排在前面（型号 / DI / DUNS / 批文号），其后是公司名匹配")
        else:
            lane("devices", int(total), rows, href=f"/device?query={_q(text)}")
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
            # Round 59: `trial` holds one row per (query_key, trial) - measured 2,967 rows for 2,656 distinct `nct_id` - so counting rows and
            # listing rows showed a reader the same study twice ("Tapestry Rotator Cuff Repair PMCF" appeared back to back for Zimmer). The
            # trials page was de-duplicated in round 189; this card was not, and the two then disagreed about how many trials exist. Count and
            # list **distinct studies**, and say how many rows collapsed, because "行数≠记录数" is a rule about what the reader is told.
            total = store.conn.execute(
                "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
                (pattern, pattern)).fetchone()[0]
            raw = store.conn.execute(
                "SELECT COUNT(*) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
                (pattern, pattern)).fetchone()[0]
            rows = [{"title": str(title), "extra": f"{sponsor} · {_trial_status_label(status)}",
                     "href": f"/trials?q={_q(nct_id)}"}
                    for title, sponsor, status, nct_id in store.conn.execute(
                        "SELECT MAX(title), MAX(lead_sponsor), MAX(status), nct_id FROM trial"
                        " WHERE title LIKE ? OR lead_sponsor LIKE ? GROUP BY nct_id"
                        " ORDER BY MAX(start_date) DESC LIMIT ?",
                        (pattern, pattern, sample))]
            collapsed = int(raw) - int(total)
            note = (f"按 NCT 去重：{int(total):,} 个试验。表里是 {int(raw):,} 行——同一试验在多个查询名下各存一行，"
                    f"合并掉的 {collapsed:,} 行不是新试验。" if collapsed > 0 else "")
            _scope = ("试验线查标题与申办方；表里没有简要说明列，所以 0 表示「这两列里没有」，"
                      "不代表没有相关试验。")
            lane("trials", int(total), rows, href=f"/trials?q={_q(text)}",
                 note="；".join(part for part in (note, _scope) if part))
    except Exception as error:  # noqa: BLE001
        lane("trials", None, [], note=f"这条线读不出来：{type(error).__name__}")

    # --- papers: title ----------------------------------------------------------------------------------------
    try:
        # 第 332 轮：`paper_abstract` 由 tools/ops/backfill_paper_abstracts.py 从 Europe PMC 补入
        # （paper_meta.paper_id 就是 PMC 号）。有摘要的按摘要查，没有的只能按标题查——
        # 所以页面必须给出覆盖率，否则读者会以为整库都按摘要查过。
        try:
            total = store.conn.execute(
                "SELECT COUNT(*) FROM paper_meta m LEFT JOIN paper_abstract a ON a.paper_id = m.paper_id"
                " WHERE m.title LIKE ? OR a.abstract LIKE ?", (pattern, pattern)).fetchone()[0]
            rows = [{"title": str(title)[:160], "extra": f"{journal or ''} · {str(published or '')[:10]}",
                     "href": f"/paper?id={_q(paper_id)}"}
                    for paper_id, title, journal, published in store.conn.execute(
                        "SELECT m.paper_id, m.title, m.journal, m.published_at FROM paper_meta m"
                        " LEFT JOIN paper_abstract a ON a.paper_id = m.paper_id"
                        " WHERE m.title LIKE ? OR a.abstract LIKE ?"
                        " ORDER BY m.published_at DESC LIMIT ?", (pattern, pattern, sample))]
        except Exception as error:  # noqa: BLE001 - `paper_abstract` 还没建时退回只查标题
            quiet.note("answer@papers_abstract", error)
            total = store.conn.execute(
                "SELECT COUNT(*) FROM paper_meta WHERE title LIKE ?", (pattern,)).fetchone()[0]
            rows = [{"title": str(title)[:160], "extra": f"{journal or ''} · {str(published or '')[:10]}",
                     "href": f"/paper?id={_q(paper_id)}"}
                    for paper_id, title, journal, published in store.conn.execute(
                        "SELECT paper_id, title, journal, published_at FROM paper_meta"
                        " WHERE title LIKE ? ORDER BY published_at DESC LIMIT ?", (pattern, sample))]
        try:
            _papers = int(store.conn.execute("SELECT COUNT(*) FROM paper_meta").fetchone()[0])
            _abstracts = int(store.conn.execute("SELECT COUNT(*) FROM paper_abstract").fetchone()[0])
        except Exception as error:  # noqa: BLE001 - no table yet is a coverage of zero, not a crash
            quiet.note("answer@papers_coverage", error)
            _papers = _abstracts = 0
        if _abstracts and _papers:
            _cover = f"论文线查标题与摘要；摘要覆盖 {_abstracts:,}/{_papers:,} 篇" \
                     f"（{_abstracts / _papers * 100:.1f}%），没有摘要的那部分只能按标题命中。"
        else:
            _cover = ("论文线只查标题：**还没有摘要**（paper_meta 只有 title/journal/published_at），"
                      "所以 0 表示「标题里没有」，不代表这项研究不存在。")
        lane("papers", int(total), rows, href=f"/preprints?q={_q(text)}", note=_cover)
    except Exception as error:  # noqa: BLE001
        lane("papers", None, [], note=f"这条线读不出来：{type(error).__name__}")

    # --- patents: applicant only, and the reason a zero is usually coverage -------------------------------------
    try:
        # LIKE on the organisation name, applicant rows only: an exact-name lookup answered 0 for 「Biomet」 while the
        # table held "ZIMMER BIOMET SPINE" (measured 2026-11-30).
        # 第 331 轮：原来只匹配申请人（受让人），于是「burst pressure」「transducer」这类工程术语必然是 0——
        # 术语不会出现在受让人名里。`bulk_patent.title` 就在同一张 JOIN 上，没有理由不查。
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
