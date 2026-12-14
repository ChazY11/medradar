"""Recall must be measured per device family, because the general sample saturated.

Round 338: +176 papers, and the ten commonest engineering terms stayed at exactly 253 four-lane hits — the
sample was saturated, not the corpus (同期按族取词：harmonic scalpel 74 papers, ligasure 61, circular
stapler 40). So the measurement instrument has to ask each family its own words.

`tools/ops/answer_recall_probe.py` reads the four lane counts straight off `/answer` — devices, trials,
papers, patents — and never adds them into a claim about importance: the aggregate is "how many records
this family returns", nothing more.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "answer_recall_probe", ROOT / "tools" / "ops" / "answer_recall_probe.py")
assert SPEC and SPEC.loader
probe_mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe_mod)

TERMS = ROOT / "docs" / "radar" / "CORPUS_RECALL_TERMS.json"

SAMPLE_HTML = """
<div>devices · 0 条</div><div>trials · 3 条</div>
<div>papers · 74 条</div><div>patents · 1 条</div>
"""


def test_the_repository_term_set_covers_the_six_families():
    families = probe_mod.load_terms(str(TERMS))
    assert set(families) == {"ultrasonic_shears", "vessel_sealing", "linear_staplers",
                             "circular_staplers", "energy_platforms", "clinical_outcomes"}
    assert all(len(group["terms"]) >= 3 for group in families.values()), "每族至少三个词"


def test_lane_counts_are_read_from_the_page_not_inferred():
    assert probe_mod.lane_counts(SAMPLE_HTML) == {"devices": 0, "trials": 3, "papers": 74, "patents": 1}


def test_a_page_without_lane_counts_is_reported_not_silently_zero(monkeypatch):
    """读不到计数与「四条线都是 0」是两件事，不能都显示成 0。"""

    class _Fake:
        def read(self) -> bytes:
            return b"<html>there is no lane markup here</html>"

        def __enter__(self) -> "_Fake":
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    monkeypatch.setattr(probe_mod.urllib.request, "urlopen", lambda *a, **k: _Fake())
    result = probe_mod.probe("harmonic scalpel")
    assert result["counts"] == {}
    assert result["error"], "没有计数时必须带原因"


def test_a_failed_request_is_an_error_not_a_zero(monkeypatch):
    def _fail(*args, **kwargs):
        raise TimeoutError("measured: 25 s")

    monkeypatch.setattr(probe_mod.urllib.request, "urlopen", _fail)
    result = probe_mod.probe("ligasure")
    assert result["total"] == 0 and "TimeoutError" in str(result["error"])


def test_the_probe_writes_and_reads_a_baseline(tmp_path, monkeypatch):
    class _Fake:
        def read(self) -> bytes:
            return SAMPLE_HTML.encode()

        def __enter__(self) -> "_Fake":
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    monkeypatch.setattr(probe_mod.urllib.request, "urlopen", lambda *a, **k: _Fake())
    terms = tmp_path / "terms.json"
    terms.write_text(json.dumps({"families": {"f": {"label": "族", "terms": ["a", "b"]}}}),
                     encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    assert probe_mod.main(["--terms", str(terms), "--write-baseline", str(baseline)]) == 0
    payload = json.loads(baseline.read_text(encoding="utf-8"))
    assert payload["terms"]["a"]["total"] == 78, "0+3+74+1"
    assert payload["terms"]["b"]["total"] == 78


def test_an_empty_term_set_fails_loudly(tmp_path):
    path = tmp_path / "terms.json"
    path.write_text(json.dumps({"families": {}}), encoding="utf-8")
    with pytest.raises(SystemExit):
        probe_mod.load_terms(str(path))
