"""2026-12-19：`tools/audit_pubmed_citations.py` 必须能在修复后重跑，而不是只跑过一次。

前一轮的引用错链审计是**一次性脚本**的产物：19 个 PMID 指向了完全无关的论文（MitraClip 引用指向
结肠癌 survivin），而「PMID 存在」这条检查 102/102 通过。修复已经做在 `manifest.json` 里，但
**没有任何可重复执行的证据保留下来**——下一个会话只能相信文档里的数字。这个文件钉住三件事：

1. 离线部分（manifest 收集、标题前缀与 URL 的号码一致性、词重合）真实可用且**不碰网络**；
2. 一旦有人把标题前缀的号码和链接的号码写岔，工具返回 1；
3. 仓库当前的 `manifest.json` 里没有任何一条这样的错位，且所有 PubMed 链接都是数字 PMID
   （这一条不需要网络，因此每次 CI 都会跑）。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "audit_pubmed_citations.py"
MANIFEST = ROOT / "medradar" / "radar" / "library_data" / "manifest.json"


def _load_tool():
    spec = importlib.util.spec_from_file_location("audit_pubmed_citations", TOOL)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _source(**overrides) -> dict:
    source = {
        "source_id": "X01-S01",
        "title": "PubMed 12345678 — Some trial of stents",
        "url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
        "publisher": "PubMed",
        "source_type": "peer_reviewed",
    }
    source.update(overrides)
    return source


def test_collect_references_reads_url_and_title_prefix_separately():
    tool = _load_tool()
    manifest = {"reports": [{"id": "X01", "sources": [_source()]}]}
    refs = tool.collect_references(manifest)
    assert len(refs) == 1
    ref = refs[0]
    assert ref["pmid"] == "12345678"
    assert ref["url_pmid"] == "12345678"
    assert ref["title_pmid"] == "12345678"
    # the prefix is stripped so the leftover is the human title only
    assert ref["manifest_title"] == "Some trial of stents"


def test_non_pubmed_sources_are_ignored():
    tool = _load_tool()
    manifest = {"reports": [{"id": "X01", "sources": [
        _source(source_id="X01-S02", title="FDA 510(k) K123456",
                url="https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID=K123456"),
    ]}]}
    assert tool.collect_references(manifest) == []


def test_title_prefix_number_disagreeing_with_url_is_flagged_and_exits_1(tmp_path):
    tool = _load_tool()
    manifest = {"reports": [{"id": "X01", "sources": [
        _source(title="PubMed 87654321 — Some trial of stents"),  # prefix says another paper
    ]}]}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    report = tool.audit(path, threshold=0.6, timeout=1.0, pause=0.0, offline=True)
    flagged = report["title_url_number_mismatches"]
    assert len(flagged) == 1
    # the row keeps both numbers so a human can see which side is wrong
    assert (flagged[0]["url_pmid"], flagged[0]["title_pmid"]) == ("12345678", "87654321")
    assert tool.main(["--manifest", str(path), "--offline"]) == 1


def test_offline_audit_makes_no_network_call(monkeypatch, tmp_path):
    tool = _load_tool()

    def _explode(*args, **kwargs):  # a network call in offline mode is the bug
        raise AssertionError("offline audit must not fetch from NCBI")

    monkeypatch.setattr(tool, "fetch_summaries", _explode)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"reports": [{"id": "X01", "sources": [_source()]}]}),
                    encoding="utf-8")
    assert tool.audit(path, 0.6, 1.0, 0.0, offline=True)["references"] == 1
    assert tool.main(["--manifest", str(path), "--offline"]) == 0


def test_overlap_measures_vocabulary_containment():
    tool = _load_tool()
    same, _ = tool.overlap("Randomized trial of stents versus surgery",
                           "Randomized trial of stents versus surgery in 2020")
    assert same == 1.0
    unrelated, _ = tool.overlap("Percutaneous repair for mitral regurgitation",
                                "Expression of survivin in colon cancer")
    assert unrelated == 0.0


def test_repository_manifest_has_no_title_url_pmid_disagreement():
    """The invariant that failed in 2026-12-19: the number in the title and the link differ.

    Runs offline, so it holds on every CI run rather than only where NCBI is reachable.
    """
    tool = _load_tool()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    refs = tool.collect_references(manifest)
    assert refs, "no PubMed references collected — the manifest shape changed"
    mismatched = [r for r in refs
                  if r["url_pmid"] and r["title_pmid"] and r["url_pmid"] != r["title_pmid"]]
    assert mismatched == []
    for ref in refs:
        assert ref["pmid"].isdigit(), ref

def test_pmid_resolving_to_an_unrelated_paper_is_a_hard_failure(monkeypatch, tmp_path):
    """The 2026-12-19 failure shape: the number resolves, but to another paper.

    All 19 mislinked PMIDs scored containment 0.00, so zero shared vocabulary is a
    verdict rather than a question for a human.
    """
    tool = _load_tool()
    monkeypatch.setattr(tool, "fetch_summaries", lambda pmids, timeout, pause: {
        "12345678": {"title": "Expression of the antiapoptotic protein survivin in colon cancer"},
    })
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"reports": [{"id": "X01", "sources": [_source()]}]}),
                    encoding="utf-8")

    report = tool.audit(path, threshold=0.6, timeout=1.0, pause=0.0, offline=False)
    assert [row["pmid"] for row in report["mislinked"]] == ["12345678"]
    assert report["needs_review"] == []
    assert tool.main(["--manifest", str(path)]) == 1


def test_short_descriptive_title_with_partial_overlap_is_not_a_failure(monkeypatch, tmp_path):
    """A correct paper cited by a short title must not turn the audit red.

    Measured 2026-12-19: "ULTIMATE randomized IVUS trial" scores 0.50 against the
    real ULTIMATE paper, so low-but-non-zero overlap stays a human question.
    """
    tool = _load_tool()
    monkeypatch.setattr(tool, "fetch_summaries", lambda pmids, timeout, pause: {
        "12345678": {
            "title": "Intravascular Ultrasound Versus Angiography-Guided Drug-Eluting "
                     "Stent Implantation: The ULTIMATE Trial.",
            "pubdate": "2018 Nov 27",
        },
    })
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"reports": [{"id": "X01", "sources": [
        _source(title="PubMed 12345678 — ULTIMATE randomized IVUS trial"),
    ]}]}), encoding="utf-8")

    report = tool.audit(path, threshold=0.6, timeout=1.0, pause=0.0, offline=False)
    assert report["mislinked"] == []
    assert len(report["needs_review"]) == 1
    assert 0.0 < report["needs_review"][0]["containment"] < 0.6
    assert tool.main(["--manifest", str(path)]) == 0


def test_pmid_that_ncbi_does_not_know_is_a_hard_failure(monkeypatch, tmp_path):
    tool = _load_tool()
    monkeypatch.setattr(tool, "fetch_summaries", lambda pmids, timeout, pause: {
        "12345678": {"error": "cannot get document summary"},
    })
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"reports": [{"id": "X01", "sources": [_source()]}]}),
                    encoding="utf-8")

    report = tool.audit(path, threshold=0.6, timeout=1.0, pause=0.0, offline=False)
    assert report["missing_in_ncbi"] == ["12345678"]
    assert report["mislinked"] == []
    assert tool.main(["--manifest", str(path)]) == 1


def test_offline_run_does_not_claim_a_citation_verdict_it_did_not_measure(capsys, tmp_path):
    """Offline the tool never reads an NCBI title, so it must not print "错链 0 条".

    Printing a zero there is the same shape of quiet lie the 2026-12-19 audit exists
    to stop: the number looks measured, the run never measured it.  The offline run
    must say which checks it actually did (title-prefix vs URL numbers) and leave the
    citation verdict undecided.
    """
    tool = _load_tool()
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"reports": [{"id": "X01", "sources": [_source()]}]}),
                    encoding="utf-8")

    assert tool.main(["--manifest", str(path), "--offline"]) == 0
    out = capsys.readouterr().out
    assert "错链 0 条" not in out, out
    assert "未判定" in out, out
    assert "低重合待人工确认" not in out, out


def test_offline_misalignment_is_still_reported_in_words(capsys, tmp_path):
    """The offline check that IS performed must still name the conflicting numbers."""
    tool = _load_tool()
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"reports": [{"id": "X01", "sources": [
        _source(title="PubMed 87654321 — Some trial of stents"),
    ]}]}), encoding="utf-8")

    assert tool.main(["--manifest", str(path), "--offline"]) == 1
    out = capsys.readouterr().out
    assert "87654321" in out and "12345678" in out, out
