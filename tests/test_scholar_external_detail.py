from medradar.radar import scholar

def test_external_paper_uses_efetch(monkeypatch):
    monkeypatch.setattr(scholar, "paper_detail", lambda identifier, db_path=None: None)
    monkeypatch.setattr(scholar, "search_external", lambda exp, limit=3, sources=(): {
        "pubmed": {"status": "ok", "total": 1, "results": [{"source": "pubmed", "pmid": "40412875", "title": "Catheters and Tools with Pulsed Field Ablation", "authors": ["Oates CP"], "journal": "Cardiac Electrophysiology Clinics", "published_at": "2025/06/01", "url": "https://pubmed.ncbi.nlm.nih.gov/40412875/", "origin": "pubmed", "doi": "10.1016/j.ccep.2025.02.014"}]},
        "europepmc": {"status": "ok", "total": 0, "results": []}, "crossref": {"status": "ok", "total": 0, "results": []}})
    monkeypatch.setattr(scholar, "pubmed_fetch_abstracts", lambda pmids: {"40412875": "REAL EFETCH ABSTRACT"})
    out = scholar.external_paper("PMID 40412875")
    assert out["status"] == "ok"
    assert out["paper"]["abstract"] == "REAL EFETCH ABSTRACT"
    assert out["paper"]["abstract_source"] == "pubmed_efetch"
    assert out["paper"]["pmid"] == "40412875"
