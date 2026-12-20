"""Regression tests for unified paper detail and Scholar relevance."""
from __future__ import annotations
import json, sqlite3
from pathlib import Path
from medradar.radar import scholar, scholar_pages


def _local_paper(**over):
    paper = {
        "paper_id": "40412875", "title": "Catheters and Tools with Pulsed Field Ablation: Pentaspline Farawave.",
        "title_zh": "", "journal": "Card Electrophysiology Clinics", "published_at": "2025/06/01",
        "authors": "Oates CP; Turagam MK", "affiliations": "Mount Sinai", "doi": "10.1016/j.ccep.2025.02.014",
        "pmid": "40412875", "pmcid": "", "abstract": "Real abstract.", "abstract_available": True,
        "fulltext_status": "archived", "fulltext_available": True, "fulltext_chars": 1000, "paper_url": "",
    }
    paper.update(over)
    return paper


def test_unified_paper_html_uses_local_fulltext(monkeypatch):
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: _local_paper())
    monkeypatch.setattr(scholar, "similar", lambda *a, **k: {"local": []})
    html = scholar_pages.unified_paper_html("40412875")
    assert "已收录全文" in html
    assert "Catheters and Tools with Pulsed Field Ablation" in html
    assert "pubmed.ncbi.nlm.nih.gov/40412875" in html
    assert "没有这篇论文" not in html


def test_unified_paper_html_falls_back_to_external_abstract(monkeypatch):
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: None)
    monkeypatch.setattr(scholar, "external_paper", lambda identifier: {"status": "ok", "paper": _local_paper(fulltext_available=False, fulltext_status="external_unknown", fulltext_chars=0, abstract="External abstract from PubMed EFetch.", abstract_source="pubmed_efetch", origin="pubmed")})
    monkeypatch.setattr(scholar, "similar", lambda *a, **k: {"local": []})
    html = scholar_pages.unified_paper_html("40412875")
    assert "仅有摘要" in html and "External abstract from PubMed EFetch." in html
    assert "没有这篇论文" not in html


def test_unified_paper_html_preserves_original_entry_when_external_unavailable(monkeypatch):
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: None)
    monkeypatch.setattr(scholar, "external_paper", lambda identifier: {"status": "error", "paper": None, "error": "timeout"})
    html = scholar_pages.unified_paper_html("40412875")
    assert "外部来源暂时不可用" in html
    assert "pubmed.ncbi.nlm.nih.gov/40412875" in html
    assert "没有这篇论文" not in html


def _make_ref(path):
    c = sqlite3.connect(path)
    c.executescript("""
    CREATE TABLE paper_meta(paper_id TEXT PRIMARY KEY,title TEXT,journal TEXT,published_at TEXT);
    CREATE TABLE paper_abstract(paper_id TEXT PRIMARY KEY,abstract TEXT,source TEXT,fetched_at TEXT);
    CREATE TABLE paper_field(paper_id TEXT,specialty TEXT,added_at TEXT);
    CREATE TABLE paper_device_link(brand TEXT,company TEXT,paper_id TEXT,pmid TEXT,title TEXT,year TEXT,match_level TEXT,source TEXT,query TEXT,fetched_at TEXT);
    INSERT INTO paper_meta VALUES ('PMC91000001','Feasibility of a SOFA-Derived Organ Dysfunction Score in Cats','J Test','2026-12-01');
    INSERT INTO paper_meta VALUES ('PMC91000002','Pulse oximetry accuracy during low perfusion: a prospective validation study','J Test','2026-12-02');
    INSERT INTO paper_abstract VALUES ('PMC91000001','Pulse oximetry has inherent limitations during hypoperfusion; full-text discussion only.','europepmc','2026-12-13');
    INSERT INTO paper_abstract VALUES ('PMC91000002','We measured SpO2 accuracy and error of pulse oximetry in low perfusion.','europepmc','2026-12-13');
    """)
    c.commit(); c.close()


def test_low_perfusion_oximetry_ranks_device_accuracy_study_above_fulltext_mention(tmp_path):
    ref = tmp_path / "reference.db"; _make_ref(ref)
    papers = tmp_path / "papers"; papers.mkdir()
    (papers / "paper_PMC91000001.json").write_text(json.dumps({"identifier":"PMC91000001","title":"Feasibility of a SOFA-Derived Organ Dysfunction Score in Cats","abstract":"Pulse oximetry has inherent limitations during hypoperfusion.","journal":"J Test","published_at":"2026-12-01"}), encoding="utf-8")
    (papers / "paper_PMC91000001.txt").write_text("Pulse oximetry has inherent limitations during hypoperfusion. Full-text passing mention.", encoding="utf-8")
    (papers / "paper_PMC91000002.json").write_text(json.dumps({"identifier":"PMC91000002","title":"Pulse oximetry accuracy during low perfusion: a prospective validation study","abstract":"We measured SpO2 accuracy and error of pulse oximetry in low perfusion.","journal":"J Test","published_at":"2026-12-02"}), encoding="utf-8")
    out = tmp_path / "scholar.db"; scholar.build_index(str(ref), str(papers), str(out))
    r = scholar.search_local("低灌注血氧", db_path=str(out), limit=5)
    assert r["results"] and r["results"][0]["paper_id"] == "PMC91000002", [x["title"] for x in r["results"]]
    assert any(x["paper_id"] == "PMC91000001" for x in r["results"])  # mention stays, not excluded


def test_search_eval_set_has_at_least_30_queries():
    p = Path(__file__).resolve().parents[1] / "docs" / "scholar" / "SEARCH-EVAL-30.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    assert len(data["queries"]) >= 30
    assert all(q.get("core_terms") and q.get("technical_terms") for q in data["queries"])
