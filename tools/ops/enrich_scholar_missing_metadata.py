#!/usr/bin/env python3
"""Backfill missing Scholar title/abstract/metadata from Europe PMC by PMCID (batched, no invention)."""
from __future__ import annotations
import argparse, json, sqlite3, time, urllib.parse, urllib.request
from datetime import datetime, timezone

UA = "MedRadar-Scholar/1.0 (academic metadata; contact@medradar.icu)"

def fetch(ids):
    q = " OR ".join("PMCID:" + x for x in ids)
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": q, "format": "json", "pageSize": 100, "resultType": "core"})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="/srv/medradar/data/radar/scholar.db")
    args = ap.parse_args()
    con = sqlite3.connect(args.db, timeout=30); con.row_factory = sqlite3.Row
    rows = con.execute("SELECT paper_id, pmcid FROM scholar_paper WHERE COALESCE(pmcid,'')<>'' AND (COALESCE(title,'')='' OR COALESCE(abstract,'')='') ORDER BY paper_id").fetchall()
    ids = [str(r["pmcid"]) for r in rows]
    added_title = added_abs = added_pmid = added_doi = retr = corr = errors = 0
    for i in range(0, len(ids), 40):
        batch = ids[i:i+40]
        try:
            data = fetch(batch)
        except Exception as exc:
            errors += 1; time.sleep(0.8); continue
        for rec in data.get("resultList", {}).get("result") or []:
            pil = str(rec.get("pmcid") or "")
            row = con.execute("SELECT * FROM scholar_paper WHERE paper_id=? OR pmcid=? LIMIT 1", (pil, pil)).fetchone()
            if not row: continue
            sets = []; vals = []
            title = (rec.get("title") or "").strip()
            abstract = (rec.get("abstractText") or "").strip()
            if title and not (row["title"] or "").strip():
                sets.append("title=?"); vals.append(title); added_title += 1
            if abstract and not (row["abstract"] or "").strip():
                sets.append("abstract=?"); vals.append(abstract); added_abs += 1
                sets.append("abstract_source=?"); vals.append("europepmc")
            pmid = str(rec.get("pmid") or "").strip()
            doi = str(rec.get("doi") or "").strip().lower()
            if pmid and not (row["pmid"] or "").strip():
                sets.append("pmid=?"); vals.append(pmid); added_pmid += 1
            if doi and not (row["doi"] or "").strip():
                sets.append("doi=?"); vals.append(doi); added_doi += 1
            journal = (((rec.get("journalInfo") or {}).get("journal") or {}).get("title") or "").strip()
            if journal and not (row["journal"] or "").strip(): sets.append("journal=?"); vals.append(journal)
            authors = (rec.get("authorString") or "").strip()
            if authors and not (row["authors"] or "").strip(): sets.append("authors=?"); vals.append(authors)
            pub = str(rec.get("firstPublicationDate") or rec.get("pubYear") or "")[:10]
            if pub and not (row["published_at"] or "").strip(): sets.append("published_at=?"); vals.append(pub)
            cited = rec.get("citedByCount")
            if cited is not None and int(row["citation_count"] or 0) == 0:
                sets.append("citation_count=?"); vals.append(int(cited)); sets.append("citation_source=?"); vals.append("Europe PMC")
            if str(rec.get("isOpenAccess") or "").lower() == "y" and not row["open_access"]:
                sets.append("open_access=?"); vals.append(1)
            lic = (rec.get("license") or "").strip()
            if lic and not (row["licence"] or "").strip(): sets.append("licence=?"); vals.append(lic)
            # retraction/correction markers from real title/abstract/commentCorrectionList
            status = row["retraction_status"] or "unknown"
            low_t, low_a = title.lower(), abstract.lower()
            cc = json.dumps(rec.get("commentCorrectionList") or {}, ensure_ascii=False).lower()
            if low_t.startswith("retracted:") or "this retracts" in low_a or '"type": "retraction"' in cc or "retraction in" in cc:
                status = "retracted_notice"; retr += 1
            elif "correction" in low_t or "erratum" in low_t or "correction" in cc or "erratum" in cc:
                status = "correction_notice"; corr += 1
            if status != (row["retraction_status"] or "unknown"):
                sets.append("retraction_status=?"); vals.append(status)
            if not sets: continue
            sets.append("verified_at=?"); vals.append(datetime.now(timezone.utc).isoformat(timespec="seconds"))
            con.execute("UPDATE scholar_paper SET " + ", ".join(sets) + " WHERE paper_id=?", (*vals, row["paper_id"]))
            # keep FTS title/abstract in sync
            fts_sets = []; fts_vals = []
            if title and not (row["title"] or "").strip(): fts_sets.append("title=?"); fts_vals.append(title)
            if abstract and not (row["abstract"] or "").strip(): fts_sets.append("abstract=?"); fts_vals.append(abstract)
            if fts_sets:
                con.execute("UPDATE scholar_fts SET " + ", ".join(fts_sets) + " WHERE paper_id=?", (*fts_vals, row["paper_id"]))
            for typ, val in (("pmid", pmid), ("doi", doi)):
                if val and not (row[typ] or "").strip():
                    con.execute("INSERT OR IGNORE INTO scholar_identifier (id_type,id_value,paper_id) VALUES (?,?,?)", (typ, val, row["paper_id"]))
        con.commit(); time.sleep(0.35)
    # refresh stats metadata
    stat_row = con.execute("SELECT COUNT(*), SUM(CASE WHEN COALESCE(title,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(abstract,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN fulltext_status IN ('archived','json_sections') THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(pmid,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(pmcid,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(doi,'')<>'' THEN 1 ELSE 0 END) FROM scholar_paper").fetchone()
    keys = ["total_papers","with_title","with_abstract","with_fulltext","with_pmid","with_pmcid","with_doi"]
    stats = dict(zip(keys, [int(x or 0) for x in stat_row]))
    meta = con.execute("SELECT value FROM scholar_meta WHERE key='stats'").fetchone()
    old = json.loads(meta[0]) if meta else {}
    old.update(stats); old["metadata_enriched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con.execute("INSERT OR REPLACE INTO scholar_meta(key,value) VALUES('stats',?)", (json.dumps(old, ensure_ascii=False),))
    con.commit()
    print(json.dumps({"requested": len(ids), "batches": (len(ids)+39)//40, "added_title": added_title, "added_abstract": added_abs, "added_pmid": added_pmid, "added_doi": added_doi, "retracted_notice": retr, "correction_notice": corr, "errors": errors, "after": stats}, ensure_ascii=False))
    con.close()

if __name__ == "__main__":
    main()
