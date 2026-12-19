#!/usr/bin/env python3
"""Repeatable handoff checks for the FLAGSHIP-002 deliveries.

Checks product dossiers, research packages, media indexes, README/publication/deep-read
files, portfolio index paths/metrics and relative Markdown links under docs/flagship-001.
Structural checks only; this tool does not judge factual accuracy or evidence quality.
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs' / 'data' / 'flagship'
FLAG = ROOT / 'docs' / 'flagship-001'
PRODUCTS = ['FARAWAVE-01','02-MICRA-AV2','03-TRICLIP-G4','04-EVOQUE','05-VOLUSON-SIGNATURE-20','06-INTELLIVUE-MX850','07-EVITA-V800','08-HUGO-RAS','09-HARMONIC-1100','10-MASIMO-ROOT']
REQ_RP = ['identity','key_parameters','components','technology_timeline','engineering_verification','clinical_evidence','publications','patents','postmarket','rd_questions','presentation_tiers','unknowns','conflicts','boundaries','media_index_ref']
TIERS = ['executive_30s','technical_5min','deep_20min']

def main():
    errors = []
    notes = []
    def need(ok, msg):
        if not ok: errors.append(msg)
    # all JSON files under docs/data/flagship parse
    for p in sorted(DATA.glob('*.json')):
        try:
            with p.open(encoding='utf-8') as fh:
                json.load(fh)
        except Exception as exc:
            errors.append(f'JSON parse failed {p.relative_to(ROOT)}: {exc}')
    pi_path = DATA / 'FLAGSHIP-002.portfolio-index-v1.json'
    pi = None
    if pi_path.exists():
        pi = json.loads(pi_path.read_text(encoding='utf-8'))
    else:
        errors.append('missing portfolio index')
    rows = {r.get('product_id'): r for r in (pi or {}).get('rows', [])}
    for pid in PRODUCTS:
        mj_p = DATA / f'{pid}.json'
        rp_p = DATA / f'{pid}.research-package-v1.json'
        mi_p = DATA / f'{pid}.media-index.json'
        for p in (mj_p, rp_p, mi_p):
            if not p.exists(): errors.append(f'missing {p.relative_to(ROOT)}')
        for rel in ['README.md','publication-v1-zh.md','publication-v1-en-summary.md']:
            if not (FLAG / pid / rel).exists(): errors.append(f'missing {pid}/{rel}')
        if pid != 'FARAWAVE-01' and not (FLAG / pid / 'deep-read-20min.md').exists():
            errors.append(f'missing {pid}/deep-read-20min.md')
        if not mj_p.exists() or not rp_p.exists() or not mi_p.exists(): continue
        mj = json.loads(mj_p.read_text(encoding='utf-8'))
        rp = json.loads(rp_p.read_text(encoding='utf-8'))
        mi = json.loads(mi_p.read_text(encoding='utf-8'))
        for k in REQ_RP: need(k in rp, f'{pid} rp missing {k}')
        pt = rp.get('presentation_tiers') or {}
        for k in TIERS: need(k in pt, f'{pid} rp missing tier {k}')
        need(len(str(rp.get('executive_summary_zh',''))) <= 150, f'{pid} executive summary >150')
        need(len(rp.get('rd_questions') or []) >= 3, f'{pid} rd_questions <3')
        need(len(mj.get('sources') or []) > 0, f'{pid} no sources')
        need(len(mi.get('assets') or []) > 0, f'{pid} no media assets')
        mir = rp.get('media_index_ref')
        need(isinstance(mir,str) and (ROOT / mir).exists(), f'{pid} media_index_ref invalid')
        row = rows.get(pid)
        need(bool(row), f'{pid} missing from portfolio index')
        if row:
            for key in ['package','media_index','publication_zh','publication_en']:
                v = row.get(key)
                need(isinstance(v,str) and (ROOT / v).exists(), f'{pid} portfolio {key} invalid')
            if pid != 'FARAWAVE-01':
                need(row.get('deep_read_exists') is True and isinstance(row.get('deep_read_path'),str) and (ROOT / row['deep_read_path']).exists(), f'{pid} deep_read_path invalid')
    if pi:
        v = pi.get('validation') or {}
        need(v.get('deep_read_count') == 9, 'portfolio deep_read_count != 9')
        need(v.get('all_passed') is True, 'portfolio all_passed not true')
        need(v.get('media_asset_total') == sum(len(json.loads((DATA / f'{pid}.media-index.json').read_text(encoding='utf-8')).get('assets', [])) for pid in PRODUCTS if (DATA / f'{pid}.media-index.json').exists()), 'portfolio media_asset_total mismatch')
    # relative markdown links
    md_files = sorted(FLAG.rglob('*.md'))
    link_re = re.compile(r'\]\(([^)]+)\)')
    checked = 0
    for md in md_files:
        text = md.read_text(encoding='utf-8')
        for m in link_re.finditer(text):
            t = m.group(1).strip()
            if not t or t.startswith('#') or re.match(r'^(https?:|mailto:)', t): continue
            t = t.split('#', 1)[0]
            if not t: continue
            checked += 1
            dest = (ROOT / t.lstrip('/')) if t.startswith('/') else (md.parent / t).resolve()
            if not dest.exists(): errors.append(f'broken markdown link {md.relative_to(ROOT)} -> {t}')
    print(f'products={len(PRODUCTS)} json_files={len(list(DATA.glob("*.json")))} md_files={len(md_files)} relative_links={checked}')
    print(f'errors={len(errors)}')
    for e in errors[:80]: print(' -', e)
    return 1 if errors else 0

if __name__ == '__main__':
    sys.exit(main())
