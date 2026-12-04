"""Records the corpus holds without a body - and why each one has none.

The harvest writes a sidecar for every fetch it attempts. Most carry text; some carry only a status and a
reason, because the source refused to serve the body (rate limiting, an operator that blocks automated clients)
or because the record was front matter only. Those files are not failures to hide: they are the list of papers
we know exist and could not read, and 131 of them sit in the production corpus (measured 2026-11-29).

Before round 148 a refused record did not even carry the title, so this list could not have been shown.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

#: Statuses that mean "we know about it, we have no text". Anything else with text is not this list.
BODYLESS = ("rate_limited_block", "access_restricted", "empty_record", "no_fulltext", "failed")

#: The note is the part a reader needs; the rest is provenance.
_KEEP = ("title", "doi", "server", "published", "authors", "url", "status", "note")


def _files(corpus_dir: Path) -> Iterable[Path]:
    return sorted(Path(corpus_dir).glob("paper_*.json"))


def scan(corpus_dir: str | Path | None, *, limit: int = 0) -> dict[str, Any]:
    """Every bodyless record, with a per-status breakdown.

    ``limit`` caps the rows returned, not the count: the page prints "showing 20 of 131" rather than pretending
    the list is complete.
    """
    root = Path(corpus_dir) if corpus_dir else None
    if root is None or not root.is_dir():
        return {"available": False, "total": 0, "by_status": {}, "rows": [], "corpus": ""}
    rows: list[dict[str, Any]] = []
    by_status: dict[str, int] = {}
    scanned = 0
    for path in _files(root):
        scanned += 1
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - an unreadable sidecar is counted as unknown, not skipped silently
            by_status["unreadable"] = by_status.get("unreadable", 0) + 1
            continue
        status = str(payload.get("status") or "")
        if status not in BODYLESS:
            continue
        by_status[status] = by_status.get(status, 0) + 1
        row = {key: payload.get(key) for key in _KEEP if payload.get(key) not in (None, "")}
        row.setdefault("status", status)
        row["file"] = path.name
        # The filename encodes what the identifier was; `_out_path` replaces the separators.
        row["identifier"] = path.stem[len("paper_"):]
        rows.append(row)
    # Titled records first: they are the ones a reader can act on.
    rows.sort(key=lambda item: (not item.get("title"), str(item.get("published") or ""), item["file"]))
    total = len(rows)
    if limit:
        rows = rows[:limit]
    # `scanned` is the difference between "no bodyless records" and "no records at all" - the first time this
    # page was wired it pointed at the 510(k) corpus and printed "0 条" about a directory that holds no papers.
    return {"available": True, "total": total, "by_status": by_status, "rows": rows,
            "corpus": str(root), "shown": len(rows), "scanned": scanned}


#: Where the full scan is cached. One file, shared by the page and the export, so a 6-second scan can never run
#: twice for the same answer.
CACHE_NAME = "bodyless.json"

#: The corpus only changes when the nightly runs, so a day is the right window.
CACHE_TTL_SECONDS = 86400.0


def _abstracts_moved(root, scanned_at: float) -> bool:
    """Did the nightly add abstracts since this scan? If so the scan is stale, whatever the TTL says.

    Round 57, measured: `CACHE_TTL_SECONDS` is **86400** (a day), so a scan taken before the night kept the page reporting
    `downgraded 227 · unseen 6` while `paper_abstracts.json` already held 233/0 - the night's work was invisible to readers until someone
    restarted the service (a restart forced the rescan, which is how this was found). A day-old number on a page whose whole point is "what we still
    cannot read" is not a cache, it is a wrong answer.

    The fix costs one rescan of about six seconds per night and nothing in between: if the abstracts file is newer than the scan, scan again.
    """
    from pathlib import Path as _Path

    try:
        abstracts = _Path(root) / "paper_abstracts.json"
        return abstracts.is_file() and abstracts.stat().st_mtime > scanned_at
    except OSError:
        return False


def payload(*, radar_dir: str | Path | None = None, papers_dir: str | Path | None = None,
            use_cache: bool = True) -> dict[str, Any]:
    """The full bodyless scan, cached in one file and shared by every caller.

    Measured 2026-11-29: scanning 11,399 sidecars takes 5.98 s, and the export paid it on every request while the
    page paid it on the first hit after a restart. The cache stores the **unlimited** scan once; the page slices
    it and the export takes it whole, so neither can disagree about the total.
    """
    import json as _json
    import os as _os
    import time as _time
    from pathlib import Path as _Path

    root = _Path(radar_dir or _os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    cache = root / CACHE_NAME
    if use_cache and cache.is_file():
        try:
            cached = _json.loads(cache.read_text(encoding="utf-8"))
            scanned_at = float(cached.get("scanned_at") or 0)
            if (_time.time() - scanned_at) < CACHE_TTL_SECONDS and not _abstracts_moved(root, scanned_at):
                return cached
        except Exception:  # noqa: BLE001 - a broken cache means scanning again, never a failed page
            pass
    fresh = scan(papers_dir or _os.environ.get("MEDRADAR_PAPERS") or "/srv/medradar/intel/papers", limit=0)
    fresh["scanned_at"] = _time.time()
    if use_cache:
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(_json.dumps(fresh, ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001 - an unwritable cache directory is not a failed answer
            pass
    return fresh


def slice_rows(full: dict[str, Any], limit: int) -> dict[str, Any]:
    """The same payload with `rows` cut to `limit`, keeping the total honest."""
    rows = list(full.get("rows") or [])
    if limit and limit < len(rows):
        return dict(full, rows=rows[:limit], shown=limit)
    return dict(full, shown=len(rows))


#: What happens next to a record we cannot read. Round 95: the list said what went wrong and never what follows, so a reader
#: could not tell a record that will be retried tonight from one that will never have an abstract.
NEXT_STEPS: dict[str, tuple[str, str]] = {
    "abstract": ("可读摘要（降级）", "作者摘要，不是全文；层级见 abstract_level"),
    "rate_limited_block": ("会重试", "被源限流拒绝（403/429）；夜间任务按节奏重试，每次 40 条"),
    "failed": ("会换源再试", "抓取失败；下一轮改走 Europe PMC 或 bioRxiv/medRxiv 的 REST 接口"),
    "empty_record": ("到此为止", "来源返回了空记录——这条可能本来就没有正文"),
    "no_abstract_at_source": ("到此为止", "源方记录存在但摘要为空（已复核），不是我们没取到"),
}


def next_step(status: str, *, has_abstract: bool = False, absent: bool = False) -> tuple[str, str]:
    """The short label and the sentence behind it. One source of truth for the page, the CSV and the JSON."""
    if has_abstract:
        return NEXT_STEPS["abstract"]
    if absent:
        return NEXT_STEPS["no_abstract_at_source"]
    return NEXT_STEPS.get(str(status or ""), ("未分类", "这条没有归类的失败原因——需要补一个"))

