import importlib.util, sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def _load(rel,name):
    spec=importlib.util.spec_from_file_location(name, ROOT/rel); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def test_backfill_and_ingest_plain_helpers():
    back=_load('tools/ops/backfill_paper_abstracts.py','backfill_abs_test')
    ing=_load('tools/ops/ingest_papers_by_query.py','ingest_papers_test')
    assert back._plain('A &amp; <i>B</i> <=0.5 - >=32') == 'A & B <=0.5 - >=32'
    assert ing._plain('A &amp; <sup>®</sup>') == 'A & ®'

def test_ingest_store_cleans_meta_and_abstract():
    ing=_load('tools/ops/ingest_papers_by_query.py','ingest_papers_test2')
    conn=sqlite3.connect(':memory:'); conn.executescript(ing.SCHEMA)
    ing.store(conn,[{'paper_id':'PMC1','title':'A &amp; B <sup>®</sup>','journal':'J &amp; <i>X</i>','published_at':'2026-01-01','abstract':'Study &amp; <b>design</b>'}])
    assert conn.execute('select title,journal from paper_meta where paper_id=?',('PMC1',)).fetchone()==('A & B ®','J & X')
    assert conn.execute('select abstract from paper_abstract where paper_id=?',('PMC1',)).fetchone()[0]=='Study & design'
