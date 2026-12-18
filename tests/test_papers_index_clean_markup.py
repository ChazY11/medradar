import json, sqlite3
from types import SimpleNamespace
from medradar.radar.papers_index import index_corpus

def test_papers_index_cleans_markup_in_meta_terms_and_body(tmp_path):
    conn = sqlite3.connect(':memory:')
    ref = SimpleNamespace(conn=conn)
    papers = tmp_path / 'papers'; papers.mkdir()
    (papers / 'a.json').write_text(json.dumps({
        'identifier': 'PMC999',
        'title': 'Use of GalaxyStar<sup>®</sup> &amp; Seal',
        'journal': 'J &amp; <i>Medicine</i>',
        'year': '2026',
        'abstract': 'Study &amp; more',
        'sections': {'results': 'GalaxyStar &gt; 10 cases'},
    }), encoding='utf-8')
    res = index_corpus(ref, papers, vocab={'galaxystar'})
    assert res['papers_indexed'] == 1
    row = conn.execute('SELECT title, journal FROM paper_meta WHERE paper_id=?', ('PMC999',)).fetchone()
    assert row == ('Use of GalaxyStar ® & Seal', 'J & Medicine')
    t = conn.execute('SELECT title FROM paper_term WHERE paper_id=? LIMIT 1', ('PMC999',)).fetchone()
    assert t[0] == 'Use of GalaxyStar ® & Seal'
    assert '&amp;' not in row[0] and '&amp;' not in row[1]
