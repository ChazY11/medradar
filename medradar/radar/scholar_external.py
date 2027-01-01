"""External scholarly adapters for MedRadar Scholar (standard library + urllib, no secrets)."""
from __future__ import annotations

import hashlib
import json
import os
import time
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .scholar_terms import eutils_query, pubmed_query

UA = "MedRadar-Scholar/1.0 (academic metadata research; contact@medradar.icu)"
CACHE_DIR = Path(os.environ.get("MEDRADAR_SCHOLAR_CACHE") or "/srv/medradar/data/radar/cache/scholar")
CACHE_TTL = 3600
# The response cache is disposable but each distinct upstream URL gets its own file.  Without
# eviction the directory grows without bound (527,106 files / 4.4 GB observed live on 2027-01-01),
# eventually starving SQLite and the nightly preprint pass of disk.  Keep eviction off the hot path:
# at most one bounded batch per interval, only for entries already past TTL plus a grace period.
CACHE_PRUNE_INTERVAL_SECONDS = 300
CACHE_PRUNE_GRACE_SECONDS = 300
CACHE_PRUNE_BATCH = 4096
CACHE_PRUNE_LOCK = threading.Lock()
_cache_last_prune_at = 0.0
TIMEOUT = 12.0
HEALTH_FILE = CACHE_DIR / "health.json"
FAILURE_COOLDOWN_SECONDS = 600
FAILURE_THRESHOLD = 2
_HEALTH_LOCK = threading.Lock()


def _cache_path(url: str) -> Path:
    return CACHE_DIR / (hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json")


def _prune_expired_cache(
    directory: str | Path | None = None,
    *,
    now: float | None = None,
    max_remove: int | None = None,
) -> int:
    """Best-effort bounded eviction of expired, disposable Scholar response files.

    Only regular ``*.json`` files strictly older than TTL + grace are candidates.  Health metadata,
    other file types, directories, symlinks and fresh responses are never touched.  Files vanish
    while another request may be reading them: unlink is atomic on POSIX and the reader either
    already has the old inode or fetches again, so a missing/racing entry is harmless.
    """
    root = Path(directory) if directory is not None else CACHE_DIR
    current = time.time() if now is None else now
    batch = CACHE_PRUNE_BATCH if max_remove is None else max(0, int(max_remove))
    if batch == 0:
        return 0
    expired_before = current - CACHE_TTL - CACHE_PRUNE_GRACE_SECONDS
    removed = 0
    try:
        entries = os.scandir(root)
    except OSError:
        return 0
    with entries:
        for entry in entries:
            if removed >= batch:
                break
            if entry.name == "health.json" or not entry.name.endswith(".json"):
                continue
            try:
                if not entry.is_file(follow_symlinks=False):
                    continue
                if entry.stat(follow_symlinks=False).st_mtime >= expired_before:
                    continue
                os.unlink(entry.path)
                removed += 1
            except OSError:
                # Race with a concurrent writer/unlink, permissions, or a transient filesystem error:
                # leave that entry for a later pass and never disturb the upstream lookup.
                continue
    return removed


def _maybe_prune_cache() -> int:
    """Run one bounded prune pass at most every interval; non-blocking for concurrent callers."""
    global _cache_last_prune_at
    now = time.monotonic()
    if _cache_last_prune_at and now - _cache_last_prune_at < CACHE_PRUNE_INTERVAL_SECONDS:
        return 0
    if not CACHE_PRUNE_LOCK.acquire(blocking=False):
        return 0
    try:
        now = time.monotonic()
        if _cache_last_prune_at and now - _cache_last_prune_at < CACHE_PRUNE_INTERVAL_SECONDS:
            return 0
        removed = _prune_expired_cache()
        _cache_last_prune_at = now
        return removed
    finally:
        CACHE_PRUNE_LOCK.release()


def _get_json(url: str, *, timeout: float = TIMEOUT, attempts: int = 2) -> Any:
    try:
        _maybe_prune_cache()
    except Exception:
        pass  # cache housekeeping is best effort and must never break retrieval
    path = _cache_path(url)
    try:
        if path.exists() and time.time() - path.stat().st_mtime < CACHE_TTL:
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    last: Exception | None = None
    for attempt in range(max(1, int(attempts))):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            try:
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass
            return payload
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt + 1 < max(1, int(attempts)):
                time.sleep(1.2 if getattr(exc, "code", None) == 429 else 0.4)
    raise RuntimeError(f"HTTP error: {type(last).__name__}: {last}")


def _read_health() -> dict[str, Any]:
    try:
        return json.loads(HEALTH_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"sources": {}, "updated_at": None}


def record_source_health(name: str, status: str, *, total: int | None = None, error: str | None = None) -> None:
    """Persist per-source health without storing user queries (best effort, atomic replace)."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with _HEALTH_LOCK:
        data = _read_health()
        sources = data.setdefault("sources", {})
        entry = dict(sources.get(name) or {"source": name, "consecutive_failures": 0})
        entry["last_status"] = status
        entry["last_checked_at"] = now
        entry["last_total"] = total
        if status == "ok":
            entry["last_ok_at"] = now
            entry["consecutive_failures"] = 0
            entry["last_error"] = None
            entry["cooldown_until"] = None
        else:
            entry["last_error_at"] = now
            entry["consecutive_failures"] = int(entry.get("consecutive_failures") or 0) + 1
            entry["last_error"] = (error or "unknown error")[:500]
            if entry["consecutive_failures"] >= FAILURE_THRESHOLD:
                entry["cooldown_until"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + FAILURE_COOLDOWN_SECONDS))
        sources[name] = entry
        data["updated_at"] = now
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = HEALTH_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(HEALTH_FILE)
        except Exception:
            pass


def source_health() -> dict[str, Any]:
    data = _read_health()
    data["expected_sources"] = ["pubmed", "europepmc", "openalex", "crossref", "pubmed_elink"]
    return data


def cooldown_remaining(name: str) -> float:
    """Seconds left in a source circuit-breaker cooldown (0 when callable)."""
    entry = (_read_health().get("sources") or {}).get(name) or {}
    until = entry.get("cooldown_until")
    if not until:
        return 0.0
    try:
        from datetime import datetime, timezone
        moment = datetime.strptime(str(until), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return max(0.0, (moment - datetime.now(timezone.utc)).total_seconds())
    except Exception:
        return 0.0


def _doi_from_summary(item: dict[str, Any]) -> str | None:
    for aid in item.get("articleids") or []:
        if str(aid.get("idtype") or "").lower() == "doi":
            return str(aid.get("value") or "").strip() or None
    return None


def _pubmed_summary_rows(summary: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    ids = summary.get("result", {}).get("uids") or []
    for uid in ids:
        item = summary.get("result", {}).get(uid) or {}
        authors = []
        for a in item.get("authors") or []:
            name = str(a.get("name") or "").strip()
            if name:
                authors.append(name)
        rows.append({
            "source": "pubmed", "external_id": str(uid), "pmid": str(uid),
            "title": str(item.get("title") or "").strip().rstrip("."),
            "journal": str(item.get("fulljournalname") or item.get("source") or "").strip(),
            "published_at": str(item.get("sortpubdate") or item.get("pubdate") or "")[:10],
            "authors": authors[:30], "doi": _doi_from_summary(item),
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{uid}/",
            "study_type": "pubmed_record", "source_query": "pubmed",
        })
    return rows


def search_pubmed(expanded: dict[str, Any], limit: int = 20) -> dict[str, Any]:
    ident = expanded.get("identifier")
    if ident:
        typ, val = ident["type"], ident["value"]
        if typ == "pmid":
            term = f"{val}[uid]"
        elif typ == "pmcid":
            term = f"{val}[pmc]"
        else:
            term = f'"{val}"[doi]'
    else:
        term = pubmed_query(expanded)
    if not term:
        return {"status": "ok", "total": 0, "results": [], "query": term}
    params = urllib.parse.urlencode({"db": "pubmed", "term": term, "retmode": "json",
                                     "retmax": min(max(1, limit), 50), "tool": "medradar",
                                     "email": "contact@medradar.icu"})
    search = _get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + params)
    result = search.get("esearchresult") or {}
    total = int(result.get("count") or 0)
    ids = [str(x) for x in (result.get("idlist") or [])]
    rows: list[dict[str, Any]] = []
    if ids:
        time.sleep(0.35)
        sp = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(ids), "retmode": "json",
                                     "tool": "medradar", "email": "contact@medradar.icu"})
        summary = _get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + sp)
        by_id = {r["pmid"]: r for r in _pubmed_summary_rows(summary)}
        rows = [by_id[i] for i in ids if i in by_id]
        for r in rows:
            r["reason"] = "pubmed_esearch_hit"
    return {"status": "ok", "total": total, "results": rows, "query": term,
            "query_url": "https://pubmed.ncbi.nlm.nih.gov/?term=" + urllib.parse.quote(term)}


def pubmed_fetch_abstracts(pmids: list[str]) -> dict[str, str]:
    """EFetch detailed abstracts for a bounded PMID list."""
    ids = [str(x).strip() for x in pmids if str(x).strip()][:50]
    if not ids:
        return {}
    params = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(ids), "retmode": "xml",
                                     "tool": "medradar", "email": "contact@medradar.icu"})
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + params
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"PubMed EFetch failed: {type(exc).__name__}: {exc}") from exc
    import re
    out: dict[str, str] = {}
    for block in re.split(r"<PubmedArticle\b", raw)[1:]:
        m = re.search(r"<PMID[^>]*>(\d+)</PMID>", block)
        if not m:
            continue
        parts = re.findall(r"<AbstractText[^>]*>(.*?)</AbstractText>", block, re.S)
        text = " ".join(re.sub(r"<[^>]+>", "", p).strip() for p in parts).strip()
        if text:
            out[m.group(1)] = re.sub(r"\s+", " ", text)
    return out


def pubmed_pmcid_map(pmids: list[str]) -> dict[str, str]:
    ids = [str(x).strip() for x in pmids if str(x).strip()][:50]
    if not ids:
        return {}
    params = urllib.parse.urlencode({"dbfrom": "pubmed", "db": "pmc", "id": ",".join(ids),
                                     "retmode": "json", "tool": "medradar", "email": "contact@medradar.icu"})
    data = _get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/elink.fcgi?" + params)
    out: dict[str, str] = {}
    for linkset in data.get("linksets") or []:
        source_id = str((linkset.get("ids") or [""])[0])
        if not source_id:
            continue
        for db in linkset.get("linksetdbs") or []:
            for link in db.get("links") or []:
                val = str(link).strip()
                if val.upper().startswith("PMC"):
                    out[source_id] = val.upper()
    return out


def pubmed_similar(pmid: str, limit: int = 20) -> dict[str, Any]:
    """PubMed ELink pubmed_pubmed neighbor_score; returns ALL link candidates + bounded details."""
    pmid = str(pmid or "").strip()
    if not pmid.isdigit():
        return {"status": "error", "error": "PMID must be numeric", "total": 0, "results": []}
    params = urllib.parse.urlencode({"dbfrom": "pubmed", "db": "pubmed", "id": pmid,
                                     "cmd": "neighbor_score", "retmode": "json",
                                     "linkname": "pubmed_pubmed", "tool": "medradar",
                                     "email": "contact@medradar.icu"})
    data = _get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/elink.fcgi?" + params)
    links: list[dict[str, Any]] = []
    for linkset in data.get("linksets") or []:
        for db in linkset.get("linksetdbs") or []:
            if str(db.get("linkname") or "") != "pubmed_pubmed":
                continue
            for item in db.get("links") or []:
                if isinstance(item, dict):
                    links.append({"pmid": str(item.get("id") or ""), "score": item.get("score")})
                else:
                    links.append({"pmid": str(item), "score": None})
    # de-duplicate preserving official order
    seen: dict[str, dict[str, Any]] = {}
    for item in links:
        pid = item["pmid"]
        if pid and pid != pmid and pid not in seen:
            seen[pid] = item
    ordered = list(seen.values())
    top = ordered[:max(1, min(limit, 50))]
    details: dict[str, dict[str, Any]] = {}
    if top:
        time.sleep(0.35)
        sp = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(x["pmid"] for x in top),
                                     "retmode": "json", "tool": "medradar", "email": "contact@medradar.icu"})
        summary = _get_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + sp)
        details = {r["pmid"]: r for r in _pubmed_summary_rows(summary)}
    results = []
    for item in top:
        row = details.get(item["pmid"]) or {"source": "pubmed", "external_id": item["pmid"],
                                            "pmid": item["pmid"], "title": "", "url": f"https://pubmed.ncbi.nlm.nih.gov/{item['pmid']}/"}
        row = dict(row)
        row["reason"] = "pubmed_elink:pubmed_pubmed:neighbor_score"
        row["relation"] = "related_topic_or_citation"
        if item["score"] is not None:
            row["elink_score"] = item["score"]
        results.append(row)
    return {"status": "ok", "total": len(ordered), "elink_count": len(ordered),
            "candidates": [x["pmid"] for x in ordered], "results": results,
            "query_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"}


def search_europepmc(expanded: dict[str, Any], limit: int = 20) -> dict[str, Any]:
    ident = expanded.get("identifier")
    if ident:
        if ident["type"] == "pmid":
            query = f"EXT_ID:{ident['value']} AND SRC:MED"
        elif ident["type"] == "pmcid":
            query = f"PMCID:{ident['value']}"
        else:
            query = f'DOI:"{ident["value"]}"'
    else:
        query = eutils_query(expanded)
    if not query:
        return {"status": "ok", "total": 0, "results": [], "query": query}
    params = urllib.parse.urlencode({"query": query, "format": "json", "pageSize": min(max(1, limit), 25),
                                     "resultType": "lite"})
    data = _get_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + params)
    results = []
    for r in (data.get("resultList") or {}).get("result") or []:
        results.append({
            "source": "europepmc", "external_id": str(r.get("id") or r.get("pmid") or ""),
            "pmid": str(r.get("pmid") or "") or None, "pmcid": str(r.get("pmcid") or "") or None,
            "doi": str(r.get("doi") or "") or None, "title": str(r.get("title") or "").strip(),
            "journal": str(r.get("journalTitle") or "").strip(),
            "published_at": str(r.get("firstPublicationDate") or r.get("pubYear") or "")[:10],
            "authors": [str(r.get("authorString") or "")], "open_access": str(r.get("isOpenAccess") or "").lower() == "y",
            "url": f"https://europepmc.org/article/{r.get('source') or 'MED'}/{r.get('id') or r.get('pmid') or ''}",
            "reason": "europepmc_search_hit",
        })
    return {"status": "ok", "total": int(data.get("hitCount") or 0), "results": results, "query": query}


def _openalex_abstract(inverted: Any) -> str:
    if not isinstance(inverted, dict):
        return ""
    words: list[tuple[int, str]] = []
    for word, positions in inverted.items():
        if isinstance(positions, list):
            for pos in positions:
                if isinstance(pos, int):
                    words.append((pos, str(word)))
    words.sort()
    return " ".join(w for _, w in words)[:4000]


def search_openalex(expanded: dict[str, Any], limit: int = 15) -> dict[str, Any]:
    ident = expanded.get("identifier")
    base = "https://api.openalex.org/works"
    if ident and ident["type"] == "doi":
        url = base + "?filter=" + urllib.parse.quote(f"doi:{ident['value'].lower()}") + "&per-page=5"
    elif ident and ident["type"] == "pmid":
        url = base + "?filter=" + urllib.parse.quote(f"pmids.pmid:{ident['value']}") + "&per-page=5"
    else:
        terms = expanded.get("expanded_terms") or []
        query = " ".join(t for t in terms if not str(t).startswith("10."))
        if not query:
            return {"status": "ok", "total": 0, "results": [], "query": ""}
        url = base + "?" + urllib.parse.urlencode({"search": query, "per-page": min(max(1, limit), 25)})
    data = _get_json(url)
    results = []
    for r in data.get("results") or []:
        ids = r.get("ids") or {}
        authors = []
        for a in r.get("authorships") or []:
            name = ((a.get("author") or {}).get("display_name") or "").strip()
            if name:
                authors.append(name)
        results.append({
            "source": "openalex", "external_id": str(r.get("id") or ""),
            "openalex_id": str(r.get("id") or "").rsplit("/", 1)[-1] or None,
            "doi": str(r.get("doi") or "").replace("https://doi.org/", "") or None,
            "pmid": str(ids.get("pmid") or "").rsplit("/", 1)[-1] or None,
            "title": str(r.get("display_name") or "").strip(),
            "journal": str(((r.get("primary_location") or {}).get("source") or {}).get("display_name") or ""),
            "published_at": str(r.get("publication_date") or "")[:10],
            "authors": authors[:30], "citation_count": int(r.get("cited_by_count") or 0),
            "citation_source": "OpenAlex",
            "abstract": _openalex_abstract(r.get("abstract_inverted_index")),
            "open_access": bool(((r.get("open_access") or {}).get("is_oa"))),
            "url": str(r.get("doi") or r.get("id") or ""), "reason": "openalex_search_hit",
        })
    total = int((data.get("meta") or {}).get("count") or len(results))
    return {"status": "ok", "total": total, "results": results, "query": url}


def search_crossref(expanded: dict[str, Any], limit: int = 10) -> dict[str, Any]:
    ident = expanded.get("identifier")
    if ident and ident["type"] == "doi":
        url = "https://api.crossref.org/works/" + urllib.parse.quote(ident["value"], safe="/")
    else:
        query = " ".join(expanded.get("expanded_terms") or [])
        if not query:
            return {"status": "ok", "total": 0, "results": [], "query": ""}
        url = "https://api.crossref.org/works?" + urllib.parse.urlencode({
            "query.bibliographic": query, "rows": min(max(1, limit), 25),
            "select": "DOI,title,author,container-title,published,is-referenced-by-count,URL,type",
        })
    data = _get_json(url)
    message = data.get("message") or {}
    items = message.get("items") if "items" in message else [message]
    results = []
    for it in items:
        titles = it.get("title") or []
        title = titles[0] if titles else ""
        authors = []
        for a in it.get("author") or []:
            name = " ".join(x for x in (a.get("given"), a.get("family")) if x).strip()
            if name:
                authors.append(name)
        parts = ((it.get("published") or {}).get("date-parts") or [[]])[0]
        published = "-".join(str(x) for x in parts if x is not None)
        doi = str(it.get("DOI") or "")
        results.append({
            "source": "crossref", "external_id": doi, "doi": doi or None, "title": str(title).strip(),
            "journal": str((it.get("container-title") or [""])[0] or ""),
            "published_at": published[:10], "authors": authors[:30],
            "citation_count": int(it.get("is-referenced-by-count") or 0), "citation_source": "Crossref",
            "url": str(it.get("URL") or (f"https://doi.org/{doi}" if doi else "")),
            "reason": "crossref_metadata_lookup",
        })
    total = int(message.get("total-results") or len(results))
    return {"status": "ok", "total": total, "results": results, "query": url}


def search_external(expanded: dict[str, Any], limit: int = 10,
                    sources: tuple[str, ...] = ("pubmed", "europepmc", "openalex", "crossref")) -> dict[str, Any]:
    calls = {"pubmed": search_pubmed, "europepmc": search_europepmc,
             "openalex": search_openalex, "crossref": search_crossref}
    out: dict[str, Any] = {}
    for name in sources:
        fn = calls.get(name)
        if fn is None:
            continue
        remain = cooldown_remaining(name)
        if remain > 0:
            out[name] = {"status": "cooldown", "total": None, "results": [], "query": "",
                         "error": f"circuit_open: {remain:.0f}s cooldown after repeated failures"}
            continue
        try:
            out[name] = fn(expanded, limit=limit)
            record_source_health(name, str(out[name].get("status") or "ok"), total=out[name].get("total"), error=out[name].get("error"))
        except Exception as exc:  # noqa: BLE001 - per-source isolation; never report failure as 0 papers
            out[name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}",
                         "total": None, "results": [], "query": ""}
            record_source_health(name, "error", error=out[name]["error"])
    return out
