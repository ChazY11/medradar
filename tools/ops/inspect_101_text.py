#!/usr/bin/env python3
"""看 real 8-K item 1.01 正文里"与谁签约"到底怎么写的。"""
import re
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.intelligence.events import edgar  # noqa: E402

for company, cik in (("Zimmer Biomet", 1136869), ("Boston Scientific", 885725)):
    filings = edgar.filings(cik, forms=("8-K",), since="2026-01-01", limit=20)
    hits = [f for f in filings if "1.01" in f.item_codes()]
    print(f"\n  {company}: 1.01 的 8-K {len(hits)} 份")
    for filing in hits[:2]:
        try:
            text = edgar.document_text(filing.url)
        except Exception as error:  # noqa: BLE001
            print(f"    {filing.accession}: 取不到（{type(error).__name__}）")
            continue
        print(f"    {filing.filed} {filing.accession} · 正文 {len(text):,} 字符 · items={filing.items}")
        for pattern in (r"[^.]{0,90}entered into[^.]{0,160}\.",
                        r"[^.]{0,90}agreement with[^.]{0,120}\.",
                        r"[^.]{0,60}Agreement[^.]{0,80}\."):
            found = re.findall(pattern, text, re.I)
            if found:
                print(f"      匹配 {pattern[:24]}… {len(found)} 处")
                for line in found[:2]:
                    print(f"        · {re.sub(chr(92)+'s+', ' ', line).strip()[:170]}")
                break
