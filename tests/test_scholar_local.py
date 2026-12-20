"""Local Scholar index/search regression using a tiny synthetic reference DB (no network)."""
import json, sqlite3
from pathlib import Path
from medradar.radar.scholar import build_index, search_local, paper_detail

def _make_ref(path):
    c = sqlite3.connect(path)
    c.executescript("""
    CREATE TABLE paper_meta(paper_id TEXT PRIMARY KEY,title TEXT,journal TEXT,published_at TEXT);
    CREATE TABLE paper_abstract(paper_id TEXT PRIMARY KEY,abstract TEXT,source TEXT,fetched_at TEXT);
    CREATE TABLE paper_field(paper_id TEXT,specialty TEXT,added_at TEXT);
    CREATE TABLE paper_device_link(brand TEXT,company TEXT,paper_id TEXT,pmid TEXT,title TEXT,year TEXT,match_level TEXT,source TEXT,query TEXT,fetched_at TEXT);
    INSERT INTO paper_meta VALUES ('PMC90000001','Pulsed field ablation with FARAWAVE 31mm catheter','J Test','2026-12-01');
    INSERT INTO paper_meta VALUES ('PMC90000002','Pulse oximetry motion artifact compensation in low perfusion','J Test 2','2026-12-02');
    INSERT INTO paper_abstract VALUES ('PMC90000001','Pulsed field ablation using the FARAWAVE catheter.','europepmc','2026-12-13');
    INSERT INTO paper_abstract VALUES ('PMC90000002','PPG motion artefact in pulse oximetry during low perfusion.','europepmc','2026-12-13');
    INSERT INTO paper_field VALUES ('PMC90000001','Cardiology','2026-12-13');
    INSERT INTO paper_device_link VALUES ('FARAWAVE','Boston Scientific','PMC90000001',NULL,'Pulsed field ablation with FARAWAVE 31mm catheter','2026','title','test','x','2026-12-13');
    """)
    c.commit(); c.close()

def test_build_and_search(tmp_path):
    ref = tmp_path / "reference.db"; _make_ref(ref)
    papers = tmp_path / "papers"; papers.mkdir()
    (papers / "paper_PMC90000001.json").write_text(json.dumps({"identifier":"PMC90000001","title":"Pulsed field ablation with FARAWAVE 31mm catheter","abstract":"Pulsed field ablation using FARAWAVE catheter.","journal":"J Test","published_at":"2026-12-01","authors":"A. Author"}), encoding="utf-8")
    (papers / "paper_PMC90000001.txt").write_text("Pulsed field ablation full text body with FARAWAVE.", encoding="utf-8")
    (papers / "paper_PMC90000002.json").write_text(json.dumps({"identifier":"PMC90000002","title":"Pulse oximetry motion artifact compensation in low perfusion","abstract":"PPG motion artefact in pulse oximetry during low perfusion.","journal":"J Test 2","published_at":"2026-12-02"}), encoding="utf-8")
    out = tmp_path / "scholar.db"
    stats = build_index(str(ref), str(papers), str(out))
    assert stats["total_papers"] == 2 and stats["with_fulltext"] == 1
    r = search_local("脉冲电场消融", db_path=str(out))
    assert r["results"] and r["results"][0]["paper_id"] == "PMC90000001"
    assert "pulsed field ablation" in r["expanded"]["expanded_terms"]
    r2 = search_local("PFA", db_path=str(out))
    assert r2["results"] and r2["results"][0]["paper_id"] == "PMC90000001"
    r3 = search_local("血氧运动伪影", db_path=str(out))
    assert r3["results"] and r3["results"][0]["paper_id"] == "PMC90000002"
    r4 = search_local("FARAWAVE 31mm", db_path=str(out))
    assert r4["results"] and r4["results"][0]["paper_id"] == "PMC90000001"
    d = paper_detail("PFA", db_path=str(out))
    assert d is None  # PFA is a query, not an identifier; paper reverse lookup handles via search_paper_titles
    d2 = paper_detail("PMC90000001", db_path=str(out))
    assert d2 and d2["title"].startswith("Pulsed field ablation")
