"""Round 611: the downloaded 510(k) index supplies the decision date the sidecar has never had.

Measured 2026-12-10: `/srv/medradar/intel/510k_index.json` holds 129,462 clearances (every one the API declares
for 1990-2026). The sidecars carry no date field at all, so `/device` used to tell the reader
「批文确实没有日期可放」.

The index also carries `device_name` and `applicant`, which is the fallback for the filings whose letter head our
regex cannot read — the European template, the Caesar-shifted font, the image-only scan.
"""

import json
from pathlib import Path

import pytest

from medradar.radar import device_view


@pytest.fixture(autouse=True)
def _clear_index_cache():
    """The index is cached per process by path; without this the second test reads the first test's file."""
    device_view._index_cache = None
    device_view._index_loaded_from = None
    yield
    device_view._index_cache = None
    device_view._index_loaded_from = None


@pytest.fixture()
def corpus_with_index(tmp_path: Path) -> Path:
    """A corpus directory with an index beside it, which is the layout `_load_index` expects."""
    corpus = tmp_path / "corpus510k"
    corpus.mkdir()
    index = {
        "generated_at": "2026-12-10T03:08:41Z",
        "total_declared": 2,
        "records": {
            "K101791": {
                "decision_date": "2011-02-17",
                "device_name": "ROSA SURGICAL DEVICE",
                "applicant": "MEDTECH SA",
                "product_code": "HAW",
            },
            "K260001": {
                "decision_date": "2026-09-11",
                "device_name": "MINT ACE PUMP",
                "applicant": "BETA BIONICS, INC.",
                "product_code": "QFG",
            },
        },
    }
    (tmp_path / "510k_index.json").write_text(json.dumps(index), encoding="utf-8")

    # A sidecar with text but no sections — the K101791 case: European template, splitter found no headings.
    (corpus / "510k_summary_K101791.json").write_text(
        '{"identifier": "K101791", "status": "text", "text_chars": 20077, "sections": {}}',
        encoding="utf-8")
    return corpus


def test_the_decision_date_comes_from_the_index(corpus_with_index: Path):
    summary = device_view.summarise_document(corpus_with_index, "K101791")
    assert summary.decision_date == "2011-02-17"
    assert summary.index_device_name == "ROSA SURGICAL DEVICE"
    assert summary.index_applicant == "MEDTECH SA"


def test_a_document_we_could_not_split_still_reports_its_date(corpus_with_index: Path):
    """The whole point: 「we could not split this」 must not also mean 「we know nothing about it」."""
    summary = device_view.summarise_document(corpus_with_index, "K101791")
    assert summary.sections == {}
    assert summary.gap == device_view.GAP_SECTIONS_NOT_SPLIT
    assert summary.text_chars == 20077
    assert summary.decision_date == "2011-02-17", (
        "the date does not depend on the splitter — it comes from the index")
    assert summary.to_dict()["decision_date"] == "2011-02-17"


def test_a_number_the_index_does_not_know_says_none_not_a_date(corpus_with_index: Path):
    (corpus_with_index / "510k_summary_K999999.json").write_text(
        '{"identifier": "K999999", "status": "text", "text_chars": 500, "sections": {}}', encoding="utf-8")
    summary = device_view.summarise_document(corpus_with_index, "K999999")
    assert summary.decision_date is None, "an unknown number must not borrow someone else's date"
    assert summary.gap == device_view.GAP_SECTIONS_NOT_SPLIT


def test_a_missing_index_file_is_not_an_error(tmp_path: Path):
    corpus = tmp_path / "corpus510k"
    corpus.mkdir()
    (corpus / "510k_summary_K111111.json").write_text(
        '{"identifier": "K111111", "status": "text", "text_chars": 900, "sections": {}}', encoding="utf-8")
    summary = device_view.summarise_document(corpus, "K111111")
    assert summary.decision_date is None
    assert summary.gap == device_view.GAP_SECTIONS_NOT_SPLIT, (
        "no index must not change what we say about the document itself")


def test_index_entry_returns_none_for_an_unknown_number(corpus_with_index: Path):
    assert device_view.index_entry(corpus_with_index, "K000001") is None
    assert device_view.index_entry(None, "K101791") is None
