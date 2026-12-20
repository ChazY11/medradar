#!/usr/bin/env python3
"""Enrich Scholar paper PMID/DOI from NCBI PMC ID Converter (batched, idempotent)."""
from __future__ import annotations
import argparse, json, sqlite3, time, urllib.parse, urllib.request

UA = "MedRadar-Scholar/1.0 (academic metadata; contact@medradar.icu)"
URL = "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/"

def fetch(ids):
    params = urllib.parse.urlencode({"ids": ",".join(ids), "format": "json", "tool": "medradar", "email": "contact@medradar.icu"})
    req = urllib.request.Request(URL + "?" + params, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="/srv/medradar/data/radar/scholar.db")
    args = ap.parse_args()
    con = sqlite3.connect(args.db, timeout=30)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT paper_id, pmcid FROM scholar_paper WHERE COALESCE(pmcid,'')<>'' AND (COALESCE(pmid,'')='' OR COALESCE(doi,'')='')").fetchall()
    ids = [str(r["pmcid"]) for r in rows]
    updated = 0; requests = 0; errors = []
    for i in range(0, len(ids), 180):
        batch = ids[i:i+180]
        try:
            data = fetch(batch); requests += 1
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}"); continue
        for rec in data.get("records") or []:
            pil = str(rec.get("pmcid") or rec.get("requested-id") or "")
            row = con.execute("SELECT paper_id FROM scholar_paper WHERE paper_id=? OR pmcid=? LIMIT 1", (pil, pil)).fetchone()
            if not row:
                continue
            pmid = str(rec.get("pmid") or "").strip()
            doi = str(rec.get("doi") or "").strip().lower()
            fields = []; values = []
            if pmid: fields.append("pmid=?"); values.append(pmid)
            if doi: fields.append("doi=?"); values.append(doi)
            if not fields: continue
            fields.append("updated_at=?"); values.append(time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()))
            con.execute("UPDATE scholar_paper SET " + ", ".join(fields) + " WHERE paper_id=?", (*values, row["paper_id"]))
            for typ, val in (("pmid", pmid), ("doi", doi)):
                if val: con.execute("INSERT OR IGNORE INTO scholar_identifier (id_type,id_value,paper_id) VALUES (?,?,?)", (typ, val, row["paper_id"]))
            updated += 1
        con.commit(); time.sleep(0.4)
    stats = dict(con.execute("SELECT COUNT(*) total, SUM(CASE WHEN COALESCE(pmid,'')<>'' THEN 1 ELSE 0 END) pmid, SUM(CASE WHEN COALESCE(doi,'')<>'' THEN 1 ELSE 0 END) doi, SUM(CASE WHEN COALESCE(pmcid,'')<>'' THEN 1 ELSE 0 END) pmcid FROM scholar_paper").fetchone())
    print(json.dumps({"requested": len(ids), "requests": requests, "updated": updated, "errors": errors[:5], "after": stats}, ensure_ascii=False))
    con.close()

if __name__ == "__main__":
    main()
