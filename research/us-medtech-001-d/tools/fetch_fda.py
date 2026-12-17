#!/usr/bin/env python3
"""Download FDA 510(k) PDFs with explicit research identification and archive text."""
from __future__ import annotations
import argparse, hashlib, json, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
import requests

UA = "MedRadar research contact research@medradar.icu"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("ids", nargs="+")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {"accessed_at":datetime.now(timezone.utc).isoformat(),"items":[]}
    for number in args.ids:
        number = number.upper()
        url = f"https://www.accessdata.fda.gov/cdrh_docs/pdf{number[1:3]}/{number}.pdf"
        item = {"id":number,"url":url}
        try:
            r = requests.get(url, headers={"User-Agent":UA,"Accept":"application/pdf"}, timeout=60)
            item.update(http_status=r.status_code,bytes=len(r.content),content_type=r.headers.get("content-type"))
            if r.ok and r.content.startswith(b"%PDF"):
                pdf = args.output / f"{number}.pdf"
                txt = args.output / f"{number}.txt"
                pdf.write_bytes(r.content)
                subprocess.run(["pdftotext","-layout",str(pdf),str(txt)],check=True)
                item.update(sha256=hashlib.sha256(r.content).hexdigest(),text_chars=txt.stat().st_size)
            else:
                item["error"] = "not_a_pdf"
        except Exception as exc:
            item["error"] = f"{type(exc).__name__}: {exc}"
        manifest["items"].append(item)
        print(json.dumps(item))
        time.sleep(0.4)
    (args.output/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
if __name__ == "__main__":
    main()
