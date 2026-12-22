#!/usr/bin/env python3
"""SCALE-001 automatic blind-test pipeline (read-only wrapper around flagship_blind_probe).

Runs the generic FDA/reference-DB blind probe for the five pre-registered SCALE-001
products and writes machine-readable JSON plus a compact Markdown run report. It does
not fill in missing facts, translate or promote heuristic parameters; unresolved items
remain explicit for manual review.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from flagship_blind_probe import run_probe  # noqa: E402

def openfda_lookup(k_number: str) -> dict:
    url = "https://api.fda.gov/device/510k.json?search=k_number:" + urllib.parse.quote(k_number) + "&limit=5"
    out = {"source_url": url, "resolved": False, "rows": 0, "record": None, "error": None}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MedRadar-SCALE-001-Blind-Pipeline/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        rows = [r for r in (data.get("results") or []) if str(r.get("k_number", "")).upper() == k_number.upper()]
        out["rows"] = len(rows)
        if rows:
            r = rows[0]
            out["resolved"] = True
            out["record"] = {
                "k_number": r.get("k_number"), "device_name": r.get("device_name"),
                "applicant": r.get("applicant"), "product_code": r.get("product_code"),
                "regulation_number": r.get("regulation_number"), "decision_date": r.get("decision_date"),
                "advisory_committee": r.get("advisory_committee"),
            }
            # FDA 510(k) summary PDF path by K year group (e.g. K182075 -> pdf18)
            suffix = k_number[1:3]
            out["document_candidate_url"] = "https://www.accessdata.fda.gov/cdrh_docs/pdf" + suffix + "/" + k_number + ".pdf"
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out

SCHEMA = 'medradar.scale-001.blind-pipeline.v1'

CASE_DEFS = [
    ('SCALE-001-022', 'Mindray BeneVision N17', 'K182075'),
    ('SCALE-001-037', 'Hamilton C6', 'K201658'),
    ('SCALE-001-068', 'Mindray A9', 'K201957'),
    ('SCALE-001-104', 'Philips Avalon FM30', 'K111083'),
    ('SCALE-001-132', 'Canon Aplio i800', 'K252074'),
]


def main() -> int:
    ap = argparse.ArgumentParser(description='SCALE-001 automatic read-only blind-test pipeline.')
    ap.add_argument('--db', default='/srv/medradar/reference_slim.db')
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--date', default='2026-12-22')
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    cases = []
    db_available = Path(args.db).exists()
    for product_id, label, query in CASE_DEFS:
        t0 = time.perf_counter()
        if db_available:
            try:
                result = run_probe(query, args.db)
                error = None
            except Exception as exc:  # record failure honestly; never synthesize identity
                result = None
                error = f'{type(exc).__name__}: {exc}'
        else:
            result = None
            error = None
        openfda = openfda_lookup(query)
        ident = (result or {}).get('identity', {})
        docs = (result or {}).get('documents', {})
        cases.append({
            'product_id': product_id,
            'label': label,
            'query': query,
            'query_basis': 'public FDA 510(k) number (pre-registered)',
            'error': error,
            'runtime_ms': round((time.perf_counter() - t0) * 1000, 2),
            'identity': ident,
            'openfda_510k': openfda,
            'documents': docs,
            'maude': (result or {}).get('maude'),
            'trials': (result or {}).get('trials'),
            'source_coverage': (result or {}).get('source_coverage'),
            'warnings_mismatch_limits': (result or {}).get('warnings_mismatch_limits', []),
            'manual_interventions': (result or {}).get('manual_interventions', []),
        })
    summary = {
        'cases': len(cases),
        'probe_identity_resolved': sum(1 for c in cases if (c.get('identity') or {}).get('resolved')),
        'openfda_identity_resolved': sum(1 for c in cases if (c.get('openfda_510k') or {}).get('resolved')),
        'cases_with_documents': sum(1 for c in cases if (c.get('documents') or {}).get('count', 0) > 0),
        'total_documents': sum((c.get('documents') or {}).get('count', 0) for c in cases),
        'total_spec_candidates': sum(len((c.get('documents') or {}).get('spec_candidates') or []) for c in cases),
        'cases_with_errors': sum(1 for c in cases if c.get('error')),
    }
    payload = {
        'schema': SCHEMA,
        'generated_by': 'tools/scale_001_blind_pipeline.py',
        'date': args.date,
        'db_path': args.db,
        'db_mode': 'read_only_uri' if db_available else 'db_not_present_probe_skipped',
        'total_runtime_ms': round((time.perf_counter() - started) * 1000, 2),
        'case_definitions': [{'product_id': p, 'label': l, 'query': q} for p, l, q in CASE_DEFS],
        'summary': summary,
        'cases': cases,
    }
    json_path = out_dir / f'blind-test-5-auto-{args.date}.json'
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lines = [
        f'# SCALE-001 五款盲测自动流水线运行（{args.date}）',
        '',
        '- 运行方式：`tools/scale_001_blind_pipeline.py` 调用通用只读探针 `tools/flagship_blind_probe.py`；输入为 5 个公开 FDA 510(k) 编号。',
        f'- 数据源：只读 reference DB（`{args.db}`）；{"已加载" if db_available else "本机不存在，已跳过本地探针，仅执行 openFDA 回退"}；不使用旗舰 JSON 或人工预填结论。',
        f'- 汇总：本地探针身份解析 {summary["probe_identity_resolved"]}/{summary["cases"]}；openFDA 510(k) 身份解析 {summary["openfda_identity_resolved"]}/{summary["cases"]}；有文档 {summary["cases_with_documents"]}/{summary["cases"]}；文档总数 {summary["total_documents"]}；启发式参数候选 {summary["total_spec_candidates"]}（未审核，不作发布值）；错误 {summary["cases_with_errors"]}。',
        '',
        '| 编号 | 产品 | 查询 | 本地身份 | openFDA身份 | 文档数 | 参数候选 | 错误/人工干预 |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for c in cases:
        d = c.get('documents') or {}
        ident = c.get('identity') or {}
        manual = '；'.join(c.get('manual_interventions') or [])[:180].replace('|', '/')
        err = (c.get('error') or '')[:100].replace('|', '/')
        of = c.get('openfda_510k') or {}
        lines.append('| ' + ' | '.join([c['product_id'], c['label'], c['query'], str(ident.get('resolved')), str(of.get('resolved')), str(d.get('count', 0)), str(len(d.get('spec_candidates') or [])), (err or manual)]) + ' |')
    lines += ['', '## 限制', '', '- 自动参数为正则启发式，verification_status=heuristic_auto_unreviewed，需人工抽查；未解析或零文档不得当作已完成。', '- UDI 宽口径候选可能混入同产品码其他品牌；必须型号精确复核。', '- 该流水线只生成证据候选，不修改产品等级；等级升级需人工/独立审核。', '']
    md_path = out_dir / f'BLIND-TEST-5-AUTO-RUN-{args.date}.md'
    md_path.write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'json': str(json_path), 'md': str(md_path), 'summary': summary}, ensure_ascii=False))
    return 0 if summary['cases_with_errors'] == 0 else 2


if __name__ == '__main__':
    raise SystemExit(main())
