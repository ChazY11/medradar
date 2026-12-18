"""HERMES Research Center: `/library` renders only compiled, released content."""
from __future__ import annotations
import json
from pathlib import Path
from medradar.radar import library_pages as lp

def _write(root: Path, rel: str, text: str = '') -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path

def _manifest() -> dict:
    return {
        'schema': 'medradar.research_library.v1',
        'reports': [
            {'id': 'D01', 'track': 'D', 'title': 'Voluson 技术演进', 'summary': '<script>alert(1)</script> 摘要',
             'companies': ['GE HealthCare'], 'technologies': ['Voluson', 'SonoLyst'], 'products': ['Voluson Signature'],
             'regulatory_ids': ['K262393'], 'trials': ['NCT04612244'], 'published_at': '2026-12-18', 'evidence_cutoff': '2026-12-17',
             'last_revised_at': '2026-12-19', 'version': '1.0', 'status': 'published',
             'qc': {'structural': 'warn', 'evidence_verified': True, 'flags': []},
             'html': 'reports/D01.html', 'toc': [{'id': 's1', 'title': '执行摘要', 'level': 2}],
             'pdf': 'pdf/D01.pdf', 'related': ['B01'], 'han_chars': 3500, 'reading_minutes': 9,
             'sources': [{'title': 'FDA 510(k) K262393', 'url': 'https://www.accessdata.fda.gov/cdrh_docs/pdf26/K262393.pdf', 'publisher': 'FDA', 'source_type': 'fda_510k', 'published_at': '2026-11-17T00:00:00Z', 'supports': 'Signature 代际'}],
             'limitations': ['未公开硬件细节不作推断']},
            {'id': 'B01', 'track': 'B', 'title': 'FARAPULSE 系统', 'summary': 'PFA 系统研究',
             'companies': ['Boston Scientific'], 'technologies': ['PFA'], 'published_at': '2026-12-17', 'evidence_cutoff': '2026-12-17',
             'status': 'published', 'html': 'reports/B01.html', 'pdf': 'pdf/B01.pdf', 'year': '2026'},
            {'id': 'D02', 'track': 'D', 'title': '草稿不应公开', 'summary': 'draft', 'status': 'draft'},
        ]
    }

def _fixture(tmp_path: Path) -> Path:
    root = tmp_path / 'library_data'
    root.mkdir()
    _write(root, 'manifest.json', json.dumps(_manifest(), ensure_ascii=False))
    _write(root, 'reports/D01.html', '<h2 id="s1">执行摘要</h2><p>正文</p>')
    _write(root, 'reports/B01.html', '<h2>摘要</h2>')
    _write(root, 'pdf/D01.pdf', '%PDF-1.4 fake')
    _write(root, 'pdf/B01.pdf', '%PDF-1.4 fake')
    _write(root, 'assets/D01.svg', '<svg xmlns="http://www.w3.org/2000/svg"></svg>')
    return root

def test_missing_manifest_says_so(tmp_path):
    body = lp.index_body(tmp_path)
    assert 'MedRadar Research 研究中心' in body
    assert 'manifest.json' in body and '尚未编译' in body

def test_index_lists_published_and_hides_drafts(tmp_path):
    root = _fixture(tmp_path)
    body = lp.index_body(root)
    assert 'Voluson 技术演进' in body and 'FARAPULSE 系统' in body
    assert '草稿不应公开' not in body
    assert '已发布 <b>2</b> 份' in body
    assert 'href="/library/D01"' in body and 'href="/library/B01"' in body

def test_search_requires_all_tokens_and_escapes(tmp_path):
    root = _fixture(tmp_path)
    body = lp.index_body(root, q='K262393 Voluson')
    assert 'Voluson 技术演进' in body and 'FARAPULSE 系统' not in body
    assert '<script>alert(1)</script>' not in body
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in body
    body2 = lp.index_body(root, q='不存在的词')
    assert '没有匹配的已发布报告' in body2

def test_filters_track_company_year_tech(tmp_path):
    root = _fixture(tmp_path)
    assert 'FARAPULSE 系统' in lp.index_body(root, track='B')
    assert 'Voluson 技术演进' not in lp.filter_reports(lp.load_manifest(root), track='B')
    rows = lp.filter_reports(lp.load_manifest(root), company='Boston Scientific', year='2026')
    assert [r['id'] for r in rows] == ['B01']
    rows = lp.filter_reports(lp.load_manifest(root), tech='SonoLyst')
    assert [r['id'] for r in rows] == ['D01']
    body = lp.index_body(root, tech='SonoLyst')
    assert 'name="tech" value="SonoLyst"' in body and '</form>' in body
    assert body.index('name="tech"') < body.index('</form>')

def test_detail_renders_evidence_toc_pdf_and_related(tmp_path):
    root = _fixture(tmp_path)
    body = lp.report_body(root, 'D01')
    assert body is not None
    for needle in ['Voluson 技术演进', 'href="#s1"', '执行摘要', 'id="evidence"', 'FDA 510(k) K262393', 'href="/device?q=K262393"', 'https://clinicaltrials.gov/study/NCT04612244', '/library/assets/pdf/D01.pdf', 'id="limitations"', '未公开硬件细节不作推断', 'href="/library/B01"', '已独立证据核验']:
        assert needle in body, needle
    assert lp.report_body(root, 'NOPE') is None
    assert lp.report_body(root, 'D02') is None

def test_pdf_without_file_shows_pending_not_broken_link(tmp_path):
    root = _fixture(tmp_path)
    (root / 'pdf/B01.pdf').unlink()
    body = lp.report_body(root, 'B01')
    assert body is not None and 'PDF 待生成' in body
    assert '/library/assets/pdf/B01.pdf' not in body

def test_facets_exclude_drafts_and_sort_is_deterministic(tmp_path):
    root = _fixture(tmp_path)
    m = lp.load_manifest(root)
    f = lp.facets(m)
    assert dict(f['tracks']) == {'B': 1, 'D': 1}
    assert [r['id'] for r in lp.filter_reports(m, sort='track')] == ['B01', 'D01']
    assert [r['id'] for r in lp.filter_reports(m, sort='id')] == ['B01', 'D01']

def test_asset_path_rejects_traversal_and_bad_suffix(tmp_path):
    root = _fixture(tmp_path)
    good = lp.asset_path(root, 'assets/D01.svg')
    assert good is not None and good.name == 'D01.svg'
    assert lp.asset_media_type(good) == 'image/svg+xml'
    assert lp.asset_path(root, '../manifest.json') is None
    assert lp.asset_path(root, 'assets/../../manifest.json') is None
    assert lp.asset_path(root, '/etc/passwd') is None
    assert lp.asset_path(root, 'manifest.json') is None
    assert lp.asset_path(root, 'assets/D01.html') is None
    assert lp.asset_path(root, 'pdf/missing.pdf') is None

