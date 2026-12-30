"""MedRadar Scholar: unified paper corpus, local SQLite FTS5 index, multi-source and similarity.

Real data only. Local index is derived from reference_slim.db paper tables and
/srv/medradar/intel/papers JSON/TXT files; no external call is made for local scope.
"""
from __future__ import annotations

import copy
import glob
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .scholar_external import search_external, pubmed_similar, record_source_health, pubmed_fetch_abstracts
from .scholar_terms import detect_identifier, expand_query, fts_groups

DEFAULT_INDEX = os.environ.get("MEDRADAR_SCHOLAR_DB") or "/srv/medradar/data/radar/scholar.db"
DEFAULT_REFERENCE = os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
DEFAULT_PAPERS = os.environ.get("MEDRADAR_PAPERS") or "/srv/medradar/intel/papers"
SCHEMA_VERSION = "scholar-001a-v1"
#: Unknown /paper ids trigger synchronous external HTTPS calls. Under a rotating-IP
#: crawl one worker's AnyIO pool was filled with 5-20s Crossref/PubMed waits. Keep
#: only a small number of external resolutions in flight per process; excess traffic
#: degrades immediately to a truthful busy page instead of occupying every worker.
_DEFAULT_EXTERNAL_LOOKUP_CONCURRENCY = 2
_DEFAULT_EXTERNAL_LOOKUP_BUSY_WAIT_SECONDS = 0.15


def _env_positive_int(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def _env_nonnegative_float(name: str, default: float) -> float:
    try:
        value = float(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value >= 0 else default


_EXTERNAL_LOOKUP_SLOTS = threading.BoundedSemaphore(_env_positive_int(
    "MEDRADAR_EXTERNAL_PAPER_CONCURRENCY", _DEFAULT_EXTERNAL_LOOKUP_CONCURRENCY))
EXTERNAL_LOOKUP_BUSY_WAIT_SECONDS = _env_nonnegative_float(
    "MEDRADAR_EXTERNAL_PAPER_BUSY_WAIT_SECONDS", _DEFAULT_EXTERNAL_LOOKUP_BUSY_WAIT_SECONDS)

PAPER_COLUMNS = [
    "paper_id", "title", "title_zh", "abstract", "authors", "affiliations", "journal",
    "published_at", "online_at", "volume_issue", "doi", "pmid", "pmcid", "openalex_id",
    "semantic_scholar_id", "other_ids_json", "sources_json", "fulltext_status", "open_access",
    "citation_count", "citation_source", "study_type", "research_objects", "keywords",
    "products", "companies", "version", "retraction_status", "verified_at", "licence",
    "paper_url", "abstract_source", "fulltext_chars", "updated_at",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS scholar_paper (
 paper_id TEXT PRIMARY KEY, title TEXT, title_zh TEXT, abstract TEXT, authors TEXT,
 affiliations TEXT, journal TEXT, published_at TEXT, online_at TEXT, volume_issue TEXT,
 doi TEXT, pmid TEXT, pmcid TEXT, openalex_id TEXT, semantic_scholar_id TEXT,
 other_ids_json TEXT, sources_json TEXT, fulltext_status TEXT, open_access INTEGER,
 citation_count INTEGER, citation_source TEXT, study_type TEXT, research_objects TEXT,
 keywords TEXT, products TEXT, companies TEXT, version TEXT, retraction_status TEXT,
 verified_at TEXT, licence TEXT, paper_url TEXT, abstract_source TEXT,
 fulltext_chars INTEGER, updated_at TEXT
);
CREATE INDEX IF NOT EXISTS scholar_paper_doi ON scholar_paper(doi);
CREATE INDEX IF NOT EXISTS scholar_paper_pmid ON scholar_paper(pmid);
CREATE INDEX IF NOT EXISTS scholar_paper_pmcid ON scholar_paper(pmcid);
CREATE INDEX IF NOT EXISTS scholar_paper_date ON scholar_paper(published_at);
CREATE TABLE IF NOT EXISTS scholar_identifier (
 id_type TEXT NOT NULL, id_value TEXT NOT NULL, paper_id TEXT NOT NULL,
 PRIMARY KEY (id_type, id_value, paper_id)
);
CREATE INDEX IF NOT EXISTS scholar_identifier_lookup ON scholar_identifier(id_type, id_value);
CREATE TABLE IF NOT EXISTS scholar_meta (key TEXT PRIMARY KEY, value TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS scholar_fts USING fts5(
 paper_id UNINDEXED, title, title_zh, abstract, authors, affiliations, journal,
 keywords, products, companies, body, tokenize='unicode61 remove_diacritics 2'
);
"""

BM25_WEIGHTS = "0,10,8,6,2,1.5,1.5,2,5,3,1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(value: Any) -> str:
    return " ".join(str(value or "").replace("\x00", " ").split())


def _as_text(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return "; ".join(_clean(x) for x in value if _clean(x))
    return _clean(value)


def _norm_doi(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    text = text.replace("https://doi.org/", "").replace("http://doi.org/", "")
    return text.lower().rstrip(".,;")


def _base_record(pid: str) -> dict[str, Any]:
    return {
        "paper_id": pid, "title": "", "title_zh": "", "abstract": "", "authors": "",
        "affiliations": "", "journal": "", "published_at": "", "online_at": "",
        "volume_issue": "", "doi": "", "pmid": "", "pmcid": "",
        "openalex_id": "", "semantic_scholar_id": "", "other_ids_json": "{}",
        "sources_json": "[]", "fulltext_status": "metadata_only", "open_access": 0,
        "citation_count": 0, "citation_source": "", "study_type": "",
        "research_objects": "", "keywords": "", "products": "", "companies": "",
        "version": "", "retraction_status": "unknown", "verified_at": _now(),
        "licence": "", "paper_url": "", "abstract_source": "", "fulltext_chars": 0,
        "updated_at": _now(),
    }


def _merge_record(dst: dict[str, Any], src: dict[str, Any]) -> None:
    for k, v in src.items():
        if k in ("sources_json", "sources"):
            continue
        if k == "sources":
            continue
        if v not in (None, "", 0, "{}", "[]") and (not dst.get(k) or k in ("fulltext_status", "updated_at")):
            dst[k] = v
    sources = set(json.loads(dst.get("sources_json") or "[]"))
    if isinstance(src.get("sources"), list):
        sources.update(str(x) for x in src["sources"])
        dst["sources_json"] = json.dumps(sorted(sources), ensure_ascii=False)


def _add_source(rec: dict[str, Any], name: str) -> None:
    sources = set(json.loads(rec.get("sources_json") or "[]"))
    sources.add(name)
    rec["sources_json"] = json.dumps(sorted(sources), ensure_ascii=False)


def _read_jsonl_map(path: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    conn = sqlite3.connect("file:" + path + "?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        for r in conn.execute("SELECT paper_id,title,journal,published_at FROM paper_meta"):
            pid = str(r["paper_id"] or "")
            if not pid:
                continue
            if pid.startswith("biorxiv:") or pid.startswith("medrxiv:"):
                doi = pid.split(":", 1)[1].lower()
                pid = "doi:" + doi
            rec = _base_record(pid)
            rec["title"] = _clean(r["title"]); rec["journal"] = _clean(r["journal"])
            rec["published_at"] = str(r["published_at"] or "")[:10]
            rec["sources"] = ["paper_meta"]
            out[pid] = rec
        for r in conn.execute("SELECT paper_id,abstract,source FROM paper_abstract"):
            pid = str(r["paper_id"] or "")
            if pid not in out:
                out[pid] = _base_record(pid)
            out[pid]["abstract"] = _clean(r["abstract"])
            out[pid]["abstract_source"] = _clean(r["source"])
            _add_source(out[pid], "paper_abstract")
        for r in conn.execute("SELECT paper_id, GROUP_CONCAT(DISTINCT specialty) AS spec FROM paper_field GROUP BY paper_id"):
            pid = str(r["paper_id"] or "")
            if pid in out:
                out[pid]["research_objects"] = _clean(r["spec"])
        links: dict[str, dict[str, Any]] = {}
        try:
            for r in conn.execute("SELECT paper_id,pmid,brand,company FROM paper_device_link"):
                for key in (str(r["paper_id"] or ""), str(r["pmid"] or "")):
                    if not key:
                        continue
                    slot = links.setdefault(key, {"products": set(), "companies": set(), "pmid": ""})
                    if r["brand"]: slot["products"].add(_clean(r["brand"]))
                    if r["company"]: slot["companies"].add(_clean(r["company"]))
                    if r["pmid"]: slot["pmid"] = str(r["pmid"])
        except Exception:
            pass
        for key, slot in links.items():
            rec = out.get(key)
            if not rec and key.isdigit():
                # a link row keyed by PMID may match a meta paper whose id is not PMID
                for candidate in out.values():
                    if candidate.get("pmid") == key:
                        rec = candidate; break
            if rec is None:
                continue
            if slot["products"]:
                rec["products"] = "; ".join(sorted(slot["products"]))
            if slot["companies"]:
                rec["companies"] = "; ".join(sorted(slot["companies"]))
            if slot["pmid"]:
                rec["pmid"] = slot["pmid"]
            _add_source(rec, "paper_device_link")
    finally:
        conn.close()
    return out


def build_index(reference_db: str = DEFAULT_REFERENCE, papers_dir: str = DEFAULT_PAPERS,
                out_db: str = DEFAULT_INDEX) -> dict[str, Any]:
    """Build scholar.db from real paper metadata, abstracts, preprint JSON and full text."""
    records = _read_jsonl_map(reference_db)
    papers_path = Path(papers_dir)
    json_files = sorted(glob.glob(str(papers_path / "paper_*.json")))
    txt_ids = {Path(p).stem.removeprefix("paper_") for p in glob.glob(str(papers_path / "paper_*.txt"))}
    for jf in json_files:
        try:
            d = json.loads(Path(jf).read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        ident = _clean(d.get("identifier") or Path(jf).stem.removeprefix("paper_"))
        doi = _norm_doi(d.get("doi") or "")
        if ident.upper().startswith("PMC"):
            pid = ident.upper()
        elif doi:
            pid = "doi:" + doi
        else:
            pid = ident or Path(jf).stem.removeprefix("paper_")
        rec = records.get(pid)
        if rec is None:
            # try to merge a meta record by DOI suffix / identifier
            for key, candidate in records.items():
                if (key.startswith("doi:") and doi and key == "doi:" + doi) or key == ident:
                    rec = candidate; pid = key; break
        if rec is None:
            rec = _base_record(pid); records[pid] = rec
        rec["title"] = _clean(d.get("title") or rec["title"])
        rec["journal"] = _clean(d.get("journal") or rec["journal"])
        rec["published_at"] = str(d.get("published_at") or d.get("published") or rec["published_at"] or "")[:10]
        rec["authors"] = _as_text(d.get("authors") or rec["authors"])
        rec["licence"] = _clean(d.get("licence") or rec["licence"])
        rec["abstract"] = _clean(d.get("abstract") or rec["abstract"])
        if rec["abstract"] and not rec["abstract_source"]:
            rec["abstract_source"] = "fulltext_json"
        if doi:
            rec["doi"] = doi
        if d.get("pmid"):
            rec["pmid"] = str(d.get("pmid"))
        if d.get("pmcid"):
            rec["pmcid"] = str(d.get("pmcid")).upper()
        elif pid.startswith("PMC"):
            rec["pmcid"] = pid
        if d.get("server"):
            rec["study_type"] = "preprint"
            _add_source(rec, "preprint_" + str(d.get("server")))
            rec["paper_url"] = rec.get("paper_url") or (f"https://doi.org/{doi}" if doi else "")
        else:
            _add_source(rec, "pmc_json")
            rec["paper_url"] = f"https://pmc.ncbi.nlm.nih.gov/articles/{pid}/" if pid.startswith("PMC") else ""
        txt = papers_path / ("paper_" + pid + ".txt")
        if txt.exists():
            body = txt.read_text(encoding="utf-8", errors="replace")
            rec["fulltext_status"] = "archived"
            rec["fulltext_chars"] = len(body)
            rec["_body"] = body[:600000]
            rec["open_access"] = 1
            _add_source(rec, "pmc_fulltext")
        elif d.get("sections") or d.get("canonical"):
            sections = d.get("sections") or d.get("canonical") or {}
            body = " ".join(_clean(v) for v in sections.values() if isinstance(v, str)) if isinstance(sections, dict) else ""
            if body:
                rec["fulltext_status"] = "json_sections"
                rec["fulltext_chars"] = len(body)
                rec["_body"] = body[:600000]
                rec["open_access"] = 1
                _add_source(rec, "fulltext_json")
    now = _now()
    out_path = Path(out_db)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(str(tmp))
    con.executescript(SCHEMA)
    n_rows = n_abs = n_full = n_title = n_doi = n_pmid = n_pmcid = 0
    for rec in records.values():
        pid = rec["paper_id"]
        body = rec.pop("_body", "")
        rec["sources_json"] = rec.get("sources_json") or "[]"
        con.execute("INSERT OR REPLACE INTO scholar_paper (" + ",".join(PAPER_COLUMNS) + ") VALUES (" + ",".join("?" * len(PAPER_COLUMNS)) + ")", [rec.get(c, "") for c in PAPER_COLUMNS])
        con.execute("INSERT OR REPLACE INTO scholar_fts (paper_id,title,title_zh,abstract,authors,affiliations,journal,keywords,products,companies,body) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (pid, rec.get("title", ""), rec.get("title_zh", ""), rec.get("abstract", ""), rec.get("authors", ""),
                     rec.get("affiliations", ""), rec.get("journal", ""), rec.get("keywords", ""), rec.get("products", ""),
                     rec.get("companies", ""), body))
        for typ, val in (("pmcid", rec.get("pmcid")), ("pmid", rec.get("pmid")), ("doi", _norm_doi(rec.get("doi"))),
                         ("openalex", rec.get("openalex_id"))):
            if val:
                con.execute("INSERT OR IGNORE INTO scholar_identifier (id_type,id_value,paper_id) VALUES (?,?,?)", (typ, str(val).upper() if typ == "pmcid" else str(val), pid))
        n_rows += 1
        n_title += bool(rec.get("title")); n_abs += bool(rec.get("abstract"))
        n_full += rec.get("fulltext_status") in ("archived", "json_sections")
        n_doi += bool(rec.get("doi")); n_pmid += bool(rec.get("pmid")); n_pmcid += bool(rec.get("pmcid"))
    stats = {"schema_version": SCHEMA_VERSION, "built_at": now, "total_papers": n_rows,
             "with_title": n_title, "with_abstract": n_abs, "with_fulltext": n_full,
             "with_pmid": n_pmid, "with_pmcid": n_pmcid, "with_doi": n_doi,
             "reference_db": reference_db, "papers_dir": papers_dir}
    con.execute("INSERT OR REPLACE INTO scholar_meta (key,value) VALUES (?,?)", ("stats", json.dumps(stats, ensure_ascii=False)))
    con.commit(); con.close()
    try:
        os.replace(tmp, out_path)
    except Exception:
        # another process may hold old inode; replace via copy fallback is caller's sync script
        raise
    return stats


def _open(db_path: str | None = None) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_INDEX)
    if not path.exists():
        raise FileNotFoundError(str(path))
    con = sqlite3.connect("file:" + str(path) + "?mode=ro", uri=True, timeout=15)
    con.row_factory = sqlite3.Row
    return con


def warmup(db_path: str | None = None) -> bool:
    """Load the local FTS index pages into cache; local-only, never network."""
    try:
        if not Path(db_path or DEFAULT_INDEX).exists():
            return False
        search_local("pulsed field ablation", limit=1, db_path=db_path, fetch_total=False)
        search_local("pulse oximetry motion artifact", limit=1, db_path=db_path, fetch_total=False)
        con = _open(db_path)
        try:
            con.execute("SELECT COUNT(*) FROM scholar_paper").fetchone()
        finally:
            con.close()
        return True
    except Exception:
        return False


def index_stats(db_path: str | None = None) -> dict[str, Any]:
    try:
        con = _open(db_path)
        try:
            row = con.execute("SELECT value FROM scholar_meta WHERE key='stats'").fetchone()
            return json.loads(row[0]) if row else {}
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"}


def _identifier_clause(identifier: dict[str, str]):
    typ = identifier["type"]; val = identifier["value"]
    if typ == "pmcid":
        return "p.pmcid = ? COLLATE NOCASE", (val.upper(),)
    if typ == "pmid":
        return "p.pmid = ?", (val,)
    return "LOWER(p.doi) = ?", (val.lower(),)


def _record_from_row(row: sqlite3.Row, *, score: float = 0.0, reasons: list[str] | None = None,
                     snippet: str = "", origin: str = "local") -> dict[str, Any]:
    return {
        "paper_id": row["paper_id"], "title": row["title"], "title_zh": row["title_zh"] or "",
        "journal": row["journal"] or "", "published_at": row["published_at"] or "",
        "authors": row["authors"] or "", "doi": row["doi"] or "", "pmid": row["pmid"] or "",
        "pmcid": row["pmcid"] or "", "openalex_id": row["openalex_id"] or "",
        "abstract": (row["abstract"] or "")[:800], "abstract_available": bool(row["abstract"]),
        "abstract_source": row["abstract_source"] or "", "fulltext_status": row["fulltext_status"] or "metadata_only",
        "fulltext_available": (row["fulltext_status"] or "") in ("archived", "json_sections"),
        "open_access": bool(row["open_access"]), "licence": row["licence"] or "",
        "citation_count": int(row["citation_count"] or 0), "citation_source": row["citation_source"] or "",
        "study_type": row["study_type"] or "", "research_objects": row["research_objects"] or "",
        "products": row["products"] or "", "companies": row["companies"] or "",
        "sources": json.loads(row["sources_json"] or "[]"), "retraction_status": row["retraction_status"] or "unknown",
        "paper_url": row["paper_url"] or "", "origin": origin,
        "score": round(float(score), 3), "match_reasons": reasons or [], "snippet": snippet or (row["abstract"] or "")[:280],
    }


def _local_identifier_search(con: sqlite3.Connection, ident: dict[str, str], limit: int) -> list[sqlite3.Row]:
    typ = ident["type"]; val = ident["value"]
    rows = con.execute(
        "SELECT p.* FROM scholar_identifier i JOIN scholar_paper p ON p.paper_id=i.paper_id "
        "WHERE i.id_type=? AND i.id_value=? LIMIT ?", (typ, val.upper() if typ == "pmcid" else val, limit)
    ).fetchall()
    if rows:
        return rows
    clause, param = _identifier_clause(ident)
    return con.execute("SELECT p.* FROM scholar_paper p WHERE " + clause + " LIMIT ?", (*param, limit)).fetchall()


def _search_local_uncached(query: str, limit: int = 20, sort: str = "relevance", db_path: str | None = None,
                 expanded: dict[str, Any] | None = None, exclude_id: str = "", fetch_total: bool = True) -> dict[str, Any]:
    t0 = time.perf_counter()
    exp = expanded or expand_query(query)
    con = _open(db_path)
    try:
        limit = max(1, min(int(limit or 20), 100))
        ident = exp.get("identifier")
        if ident:
            rows = _local_identifier_search(con, ident, limit)
            results = [_record_from_row(r, reasons=[f"identifier:{ident['type']}:{ident['value']}"]) for r in rows]
            return {"query": exp["original"], "scope": "local", "language": exp["language"],
                    "expanded": exp, "total": len(results), "results": results, "status": {"local": "ok"},
                    "index": index_stats(db_path), "timing_ms": round((time.perf_counter() - t0) * 1000, 1)}
        expr = fts_groups(exp)
        if not expr:
            return {"query": exp["original"], "scope": "local", "language": exp["language"], "expanded": exp,
                    "total": 0, "results": [], "status": {"local": "ok"}, "index": index_stats(db_path),
                    "timing_ms": round((time.perf_counter() - t0) * 1000, 1), "note": "查询词为空或只有停用词"}
        where = "scholar_fts MATCH ?"
        if exclude_id:
            where += " AND p.paper_id <> ?"
        params: list[Any] = [expr] + ([exclude_id] if exclude_id else [])
        order = "rank ASC" if sort == "relevance" else ("p.published_at DESC" if sort == "date" else "p.citation_count DESC, rank ASC")
        fetch = limit if fetch_total is False else min(max(limit, 100), 300)
        sql = ("SELECT p.*, bm25(scholar_fts," + BM25_WEIGHTS + ") AS rank, "
               "snippet(scholar_fts,3,'','','…',18) AS abs_snip, snippet(scholar_fts,10,'','','…',16) AS body_snip "
               "FROM scholar_fts JOIN scholar_paper p ON p.paper_id=scholar_fts.paper_id WHERE " + where +
               " ORDER BY " + order + " LIMIT ?")
        try:
            rows = con.execute(sql, (*params, fetch)).fetchall()
        except sqlite3.OperationalError:
            # FTS syntax fallback: simple AND of first term per group
            fallback = " AND ".join('"' + str(g[0]).replace('"', " ") + '"' for g in exp.get("groups") or [] if g)
            rows = con.execute("SELECT p.*, bm25(scholar_fts," + BM25_WEIGHTS + ") AS rank, '' AS abs_snip, '' AS body_snip FROM scholar_fts JOIN scholar_paper p ON p.paper_id=scholar_fts.paper_id WHERE scholar_fts MATCH ? ORDER BY rank LIMIT ?", (fallback, fetch)).fetchall() if fallback else []
        groups = exp.get("groups") or []
        results = []
        for r in rows:
            hay = " ".join(str(r[k] or "") for k in ("title", "abstract", "products", "companies", "keywords")).lower()
            matched_groups = []
            reasons = []
            for g in groups:
                hit = next((t for t in g if str(t).lower() in hay), None)
                if hit:
                    matched_groups.append(hit)
                    field = "title" if hit.lower() in (r["title"] or "").lower() else ("abstract" if hit.lower() in (r["abstract"] or "").lower() else "metadata")
                    reasons.append(f"{field} matched: {hit}")
            if r["body_snip"]:
                reasons.append("fulltext matched: " + _clean(r["body_snip"])[:120])
            if r["products"] or r["companies"]:
                reasons.append("linked product/company metadata present")
            raw_score = -float(r["rank"] or 0)
            title_l = str(r["title"] or "").lower()
            abstract_l = str(r["abstract"] or "").lower()
            group_terms = [list(g) for g in groups if g]
            title_hits = sum(1 for g in group_terms if any(str(t).lower() in title_l for t in g))
            abstract_hits = sum(1 for g in group_terms if any(str(t).lower() in abstract_l for t in g))
            concepts = set(exp.get("concepts") or [])
            tech_concepts = {"oximetry", "low_perfusion", "motion_artifact", "medical_sensor", "signal_processing", "clinical_validation", "reliability", "nibp", "patient_monitoring", "ecg", "anesthesia_depth", "ventilation", "asynchrony"}
            original_l = str(exp.get("original") or "").lower()
            tech_intent = bool(concepts & tech_concepts) or any(k in original_l for k in ("准确性", "测量", "传感器", "算法", "误差", "验证", "性能", "技术路线", "原理", "accuracy", "validation", "measurement", "sensor", "algorithm", "performance", "error"))
            # Relevance for medical-device R&D: semantic intent (title/abstract core concepts and
            # device/sensor/measurement/validation signals) dominates raw fulltext BM25 length.
            # A full-text mention stays in the result set; it does not lead technical queries.
            base = raw_score * (0.30 if tech_intent else 1.0)
            base += 4.0 * title_hits + 1.2 * abstract_hits
            if group_terms and title_hits == len(group_terms):
                base += 2.0
            if tech_intent:
                tech_terms = ("pulse oximetry", "pulse oximeter", "photoplethysmography", "spo2", "ppg", "sensor", "wearable", "device", "monitor", "monitoring", "algorithm", "accuracy", "validation", "measurement", "error", "performance", "reliability", "calibration", "signal", "optical", "clinical evaluation", "bias", "agreement", "technology", "system", "diagnostic", "review", "prospective", "evaluation")
                title_tech = sum(1 for term in tech_terms if term in title_l)
                abstract_tech = sum(1 for term in tech_terms if term in abstract_l)
                base += min(8.0, 2.2 * title_tech + 0.45 * abstract_tech + 0.25 * sum(1 for g in group_terms for term in g[:3] if str(term).lower() in title_l))
                if title_tech == 0:
                    base -= 1.5
            if group_terms and title_hits == 0 and abstract_hits == 0:
                base -= 1.5
            rec = _record_from_row(r, score=base, reasons=reasons, snippet=(r["abs_snip"] or r["body_snip"] or ""), origin="local")
            rec["matched_terms"] = matched_groups
            results.append(rec)
        total = len(results)
        if fetch_total and results:
            try:
                total = int(con.execute("SELECT COUNT(*) FROM scholar_fts WHERE scholar_fts MATCH ?", (expr,)).fetchone()[0])
            except Exception:
                total = len(results)
        results = sorted(results, key=lambda x: (-x["score"], x["paper_id"]))[:limit] if sort == "relevance" else results[:limit]
        return {"query": exp["original"], "scope": "local", "language": exp["language"], "expanded": exp,
                "total": total, "results": results, "status": {"local": "ok"}, "index": index_stats(db_path),
                "timing_ms": round((time.perf_counter() - t0) * 1000, 1)}
    finally:
        con.close()


_SEARCH_CACHE: dict[tuple[str, int, str, int, str, str, bool], tuple[float, dict[str, Any]]] = {}
_SEARCH_CACHE_TTL = 30.0


def search_local(query: str, limit: int = 20, sort: str = "relevance", db_path: str | None = None,
                 expanded: dict[str, Any] | None = None, exclude_id: str = "", fetch_total: bool = True) -> dict[str, Any]:
    """Short-TTL per-process cache for repeated local queries; invalidated by index mtime."""
    path = Path(db_path or DEFAULT_INDEX)
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        return _search_local_uncached(query, limit=limit, sort=sort, db_path=db_path, expanded=expanded, exclude_id=exclude_id, fetch_total=fetch_total)
    now = time.monotonic()
    key = (str(path), mtime, str(query), int(limit), str(sort), str(exclude_id), bool(fetch_total))
    hit = _SEARCH_CACHE.get(key)
    if hit is not None and now - hit[0] < _SEARCH_CACHE_TTL:
        return copy.deepcopy(hit[1])
    result = _search_local_uncached(query, limit=limit, sort=sort, db_path=db_path, expanded=expanded, exclude_id=exclude_id, fetch_total=fetch_total)
    _SEARCH_CACHE[key] = (now, copy.deepcopy(result))
    if len(_SEARCH_CACHE) > 512:
        for old in sorted(_SEARCH_CACHE, key=lambda k: _SEARCH_CACHE[k][0])[:128]:
            _SEARCH_CACHE.pop(old, None)
    return copy.deepcopy(result)


def paper_detail(identifier: str, db_path: str | None = None) -> dict[str, Any] | None:
    ident = detect_identifier(identifier) or {"type": "paper_id", "value": str(identifier).strip()}
    con = _open(db_path)
    try:
        if ident["type"] == "paper_id":
            row = con.execute("SELECT * FROM scholar_paper WHERE paper_id=? COLLATE NOCASE", (ident["value"],)).fetchone()
            if row is None:
                row = con.execute("SELECT * FROM scholar_paper WHERE pmcid=? COLLATE NOCASE OR pmid=? OR LOWER(doi)=? LIMIT 1", (ident["value"].upper(), ident["value"], ident["value"].lower())).fetchone()
        else:
            rows = _local_identifier_search(con, ident, 1)
            row = rows[0] if rows else None
        if row is None:
            return None
        rec = _record_from_row(row, reasons=["local_record"], snippet=(row["abstract"] or "")[:500])
        rec["fulltext_chars"] = int(row["fulltext_chars"] or 0)
        return rec
    finally:
        con.close()


def external_paper(identifier: str, *, db_path: str | None = None) -> dict[str, Any]:
    """Resolve an identifier outside the local corpus, using PubMed EFetch for abstracts."""
    local = paper_detail(identifier, db_path=db_path)
    if local:
        local = dict(local); local["origin"] = "local"; local["lookup"] = "local"; return {"status": "ok", "paper": local, "sources": {"local": "ok"}}
    # Local hits never consume this scarce external capacity. Busy is deliberately
    # not an error: callers render a retryable page, and the sources' own health /
    # circuit breakers stay untouched because no upstream request was attempted.
    if not _EXTERNAL_LOOKUP_SLOTS.acquire(timeout=EXTERNAL_LOOKUP_BUSY_WAIT_SECONDS):
        return {
            "status": "busy", "paper": None, "sources": {"external": "busy"},
            "error": "external paper lookup capacity is busy; retry shortly",
        }
    try:
        exp = expand_query(identifier)
        try:
            ext = search_external(exp, limit=3, sources=("pubmed", "europepmc", "crossref"))
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "paper": None, "error": f"{type(exc).__name__}: {exc}"}
        rows = _merge_external([], ext)
        status = {k: v.get("status") for k, v in ext.items()}
        if not rows:
            ok_any = any(v == "ok" for v in status.values())
            return {"status": "not_found" if ok_any else "error", "paper": None, "sources": status}
        row = dict(rows[0])
        pmid = str(row.get("pmid") or "").strip()
        if not pmid and exp.get("identifier", {}).get("type") == "pmid":
            pmid = exp["identifier"]["value"]
        abstract = str(row.get("abstract") or "").strip()
        abstract_source = "search_result" if abstract else ""
        if not abstract and pmid:
            try:
                fetched = pubmed_fetch_abstracts([pmid])
                if fetched.get(pmid):
                    abstract = fetched[pmid]; abstract_source = "pubmed_efetch"
            except Exception as exc:  # noqa: BLE001
                row["abstract_fetch_error"] = f"{type(exc).__name__}: {exc}"
        paper = {
            "paper_id": row.get("pmcid") or pmid or row.get("doi") or identifier,
            "title": row.get("title") or "", "journal": row.get("journal") or "",
            "published_at": row.get("published_at") or "", "authors": "; ".join(row.get("authors") or []) if isinstance(row.get("authors"), list) else str(row.get("authors") or ""),
            "doi": row.get("doi") or "", "pmid": pmid or None, "pmcid": row.get("pmcid") or None,
            "abstract": abstract[:4000], "abstract_available": bool(abstract), "abstract_source": abstract_source,
            "fulltext_status": "external_unknown", "fulltext_available": False,
            "open_access": bool(row.get("open_access") or False), "origin": row.get("origin") or "external",
            "url": row.get("url") or "", "sources": [k for k, v in status.items() if v == "ok"],
            "match_reasons": row.get("match_reasons") or ["external_identifier_lookup"],
        }
        return {"status": "ok", "paper": paper, "sources": status}
    finally:
        _EXTERNAL_LOOKUP_SLOTS.release()


def resolve_paper_detail(identifier: str, db_path: str | None = None) -> dict[str, Any]:
    """Unified paper resolution: trusted local record first, then allowed public metadata."""
    local = paper_detail(identifier, db_path=db_path)
    if local:
        return {"status": "ok", "paper": local, "origin": "local", "source_error": ""}
    # PHASE II (2026-12-23): an identifier page must not answer a different paper. Measured on
    # production: /paper?id=zzz-not-a-paper fell through to the external full-text search and
    # returned the first hit (a cancer phase-separation review). Only a recognised identifier
    # (PMCID / DOI / PMID) may go to the external resolver; free text stops as not_found here.
    _ident = None
    try:
        from .scholar_terms import detect_identifier as _detect_identifier
        _ident = _detect_identifier(identifier)
    except Exception:  # noqa: BLE001 - absent detector keeps the old behaviour
        _ident = True
    if not _ident:
        return {"status": "not_found", "paper": None, "origin": "local", "source_error": "not_found"}
    try:
        try:
            external = external_paper(identifier, db_path=db_path)
        except TypeError:  # callers/tests may stub external_paper(identifier) with one argument
            external = external_paper(identifier)
    except Exception as error:  # noqa: BLE001 - carry the failure, preserve the identifier
        return {"status": "error", "paper": None, "origin": "external", "source_error": type(error).__name__ + ": " + str(error)[:160]}
    paper = (external or {}).get("paper")
    if paper:
        return {"status": "ok", "paper": paper, "origin": "external", "source_error": ""}
    return {"status": str((external or {}).get("status") or "not_found"), "paper": None, "origin": "external", "source_error": str((external or {}).get("status") or "not_found")}


def _merge_external(local_results: list[dict[str, Any]], ext: dict[str, Any]) -> list[dict[str, Any]]:
    merged = list(local_results)
    seen: dict[str, int] = {}
    for i, r in enumerate(merged):
        for k in ("pmcid", "doi", "pmid"):
            if r.get(k):
                seen[f"{k}:{str(r[k]).lower()}"] = i
    for src, payload in ext.items():
        for row in payload.get("results") or []:
            keys = [f"pmcid:{str(row['pmcid']).upper()}" for _ in [0] if row.get("pmcid")] + [f"doi:{str(row['doi']).lower()}" for _ in [0] if row.get("doi")] + [f"pmid:{row['pmid']}" for _ in [0] if row.get("pmid")]
            hit = next((seen[k] for k in keys if k in seen), None)
            if hit is not None:
                merged[hit].setdefault("also_in", []).append(src)
                continue
            row = dict(row)
            row.setdefault("origin", src)
            row.setdefault("match_reasons", [f"{src} returned this record"])
            row.setdefault("score", 0.0)
            idx = len(merged); merged.append(row)
            for k in keys:
                seen[k] = idx
    return merged


def search(query: str, *, limit: int = 20, scope: str = "local", sort: str = "relevance",
           db_path: str | None = None) -> dict[str, Any]:
    exp = expand_query(query)
    if scope == "local":
        local = search_local(query, limit=limit, sort=sort, db_path=db_path, expanded=exp)
        if exp.get("identifier") and not local.get("results"):
            # Explicit PMID/PMCID/DOI queries are public identifiers; if not yet in the local corpus,
            # resolve via PubMed/Europe PMC and label every returned row with its real origin.
            try:
                ext = search_external(exp, limit=min(max(1, int(limit)), 20), sources=("pubmed", "europepmc"))
                rows = _merge_external([], ext)
                local["results"] = rows
                local["total"] = len(rows)
                local["status"].update({k: v.get("status") for k, v in ext.items()})
                local["external_fallback"] = True
                local["sources"] = {k: {"status": v.get("status"), "total": v.get("total"), "error": v.get("error")} for k, v in ext.items()}
                local["note"] = "本地索引未收录该标识符；已用公开 PubMed/Europe PMC 解析，结果 origin 标注外部来源。"
            except Exception as exc:
                local["identifier_fallback_error"] = f"{type(exc).__name__}: {exc}"
        return local
    local = search_local(query, limit=limit, sort=sort, db_path=db_path, expanded=exp)
    if scope == "external" and exp.get("identifier"):
        # local lookup still cheap and gives a source marker
        pass
    ext = search_external(exp, limit=min(max(1, int(limit)), 25))
    status = {"local": "ok" if "error" not in local else "error"}
    for k, v in ext.items():
        status[k] = v.get("status") if isinstance(v, dict) else "error"
    rows = _merge_external(local.get("results") or [], ext)
    return {"query": exp["original"], "scope": scope, "language": exp["language"], "expanded": exp,
            "total": len(rows), "local_total": local.get("total", 0), "results": rows,
            "status": status, "sources": {k: {"status": v.get("status"), "total": v.get("total"), "error": v.get("error")} for k, v in ext.items()},
            "index": local.get("index"), "timing_ms": local.get("timing_ms")}


def similar(identifier: str, *, limit: int = 20, include_external: bool = True,
            db_path: str | None = None) -> dict[str, Any]:
    t0 = time.perf_counter()
    local = paper_detail(identifier, db_path=db_path)
    ident = detect_identifier(identifier)
    pmid = str(local.get("pmid") or "") if local else ""
    if not pmid and ident and ident["type"] == "pmid":
        pmid = ident["value"]
    if not pmid and str(identifier).strip().isdigit():
        pmid = str(identifier).strip()
    out: dict[str, Any] = {"query_id": identifier, "paper": local,
                           "local": [], "external": {}, "status": {}, "recommendation_types": []}
    if local and local.get("title"):
        try:
            loc = search_local(local["title"], limit=min(limit + 2, 25), db_path=db_path, exclude_id=local["paper_id"])
            out["local"] = [r for r in loc.get("results") or [] if r["paper_id"] != local["paper_id"]][:limit]
            for r in out["local"]:
                r["relation"] = "local_title_abstract_similarity"
                r["reason"] = "; ".join(r.get("match_reasons") or []) or "shared title/abstract keywords"
            out["status"]["local"] = "ok"
            out["recommendation_types"].append("local_keyword_similar")
        except Exception as exc:  # noqa: BLE001
            out["status"]["local"] = "error"; out["local_error"] = f"{type(exc).__name__}: {exc}"
    else:
        out["status"]["local"] = "not_found"
    if include_external and pmid:
        try:
            out["external"]["pubmed_elink"] = pubmed_similar(pmid, limit=min(limit, 20))
            out["status"]["pubmed_elink"] = out["external"]["pubmed_elink"].get("status")
            record_source_health("pubmed_elink", str(out["status"]["pubmed_elink"] or "ok"), total=out["external"]["pubmed_elink"].get("total"), error=out["external"]["pubmed_elink"].get("error"))
            out["recommendation_types"].append("pubmed_elink_neighbor_score")
        except Exception as exc:  # noqa: BLE001
            out["external"]["pubmed_elink"] = {"status": "error", "error": f"{type(exc).__name__}: {exc}", "total": None, "results": []}
            out["status"]["pubmed_elink"] = "error"
            record_source_health("pubmed_elink", "error", error=f"{type(exc).__name__}: {exc}")
    out["timing_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return out


__all__ = ["build_index", "index_stats", "warmup", "search", "search_local", "paper_detail", "similar"]
