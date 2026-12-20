#!/usr/bin/env python3
"""Refresh Scholar product/company links from reference_slim.db paper_device_link by paper_id/pmid/doi."""
from __future__ import annotations
import argparse, json, sqlite3

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scholar", default="/srv/medradar/data/radar/scholar.db")
    ap.add_argument("--reference", default="/srv/medradar/reference_slim.db")
    args = ap.parse_args()
    ref = sqlite3.connect("file:" + args.reference + "?mode=ro", uri=True, timeout=15); ref.row_factory = sqlite3.Row
    links = {}
    for r in ref.execute("SELECT paper_id, pmid, brand, company FROM paper_device_link"):
        for key in (str(r["paper_id"] or "").strip(), str(r["pmid"] or "").strip()):
            if not key: continue
            slot = links.setdefault(key, {"products": set(), "companies": set()})
            if r["brand"]: slot["products"].add(str(r["brand"]).strip())
            if r["company"]: slot["companies"].add(str(r["company"]).strip())
    ref.close()
    con = sqlite3.connect(args.scholar, timeout=30); con.row_factory = sqlite3.Row
    updated = 0
    for row in con.execute("SELECT paper_id, pmid, products, companies FROM scholar_paper WHERE COALESCE(pmid,'')<>''").fetchall():
        hit = links.get(str(row["pmid"])) or links.get(str(row["paper_id"])) or links.get(str(row["pmid"]).lower())
        if not hit: continue
        products = "; ".join(sorted(set([x for x in (row["products"] or "").split(";") if x.strip()] + list(hit["products"]))))
        companies = "; ".join(sorted(set([x for x in (row["companies"] or "").split(";") if x.strip()] + list(hit["companies"]))))
        con.execute("UPDATE scholar_paper SET products=?, companies=? WHERE paper_id=?", (products, companies, row["paper_id"]))
        con.execute("UPDATE scholar_fts SET products=?, companies=? WHERE paper_id=?", (products, companies, row["paper_id"]))
        updated += 1
    con.commit()
    print(json.dumps({"links_source_keys": len(links), "scholar_rows_updated": updated, "rows_with_products": con.execute("SELECT COUNT(*) FROM scholar_paper WHERE COALESCE(products,'')<>''").fetchone()[0], "rows_with_companies": con.execute("SELECT COUNT(*) FROM scholar_paper WHERE COALESCE(companies,'')<>''").fetchone()[0]}, ensure_ascii=False))
    con.close()

if __name__ == "__main__":
    main()
