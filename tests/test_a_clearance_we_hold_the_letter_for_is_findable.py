"""Round 605: a K number we hold the clearance letter for must not answer 「没有找到」.

Measured 2026-12-10 on production before the change:

    /device?query=K260001  →  没有找到 · MedRadar
    /srv/medradar/intel/corpus510k/510k_summary_K260001.txt   42,744 bytes, 37,831 chars

The user-facing promise this holds shut is the one in the founder's criterion: an engineer typing a real FDA
number should reach the document we already have. 36,719 of the 39,727 stored summaries were unreachable because
`resolve()` only ever asked `udi_premarket` (5,624 K numbers, newest 1999).
"""

from pathlib import Path

import pytest
import json

from medradar.radar import device_view


#: A real clearance letter head, copied from `510k_summary_K260001.txt` measured 2026-12-10.
K260001_HEAD = """U.S. Food & Drug Administration
10903 New Hampshire Avenue
D o c I D # 0 4 0 1 7 . 0 8.05
Silver Spring, MD 20993
www.fda.gov
September 11, 2026
Beta Bionics, Inc.
Douglas Ferguson
11 Hughes
Irvine, California 92618
Re: K260001
Trade/Device Name: Mint ACE Pump
Regulation Number: 21 CFR 880.5730
Regulation Name: Alternate controller enabled infusion pump
Regulatory Class: Class II
Product Code: QFG
Dated: December 31, 2025
Received: January 2, 2026
Dear Douglas Ferguson:
We have reviewed your section 510(k) premarket notification of intent to market the device referenced above
"""


@pytest.fixture()
def corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K260001.txt").write_text(K260001_HEAD, encoding="utf-8")
    (root / "510k_summary_K260001.json").write_text(
        '{"kind": "510k_summary", "identifier": "K260001", "url": '
        '"https://www.accessdata.fda.gov/cdrh_docs/pdf26/K260001.pdf", "status": "text", '
        '"bytes": 42744, "char_count": 37831, "text_chars": 37831, '
        '"sections": {"indications": "The Mint ACE Pump is indicated for..."}}',
        encoding="utf-8",
    )
    # A number the corpus does not have, so the honest gap can still be asserted.
    return root


def test_the_identity_block_is_read_from_the_letter_head(corpus: Path):
    info = device_view._corpus_identity(corpus, "K260001")
    assert info is not None
    assert info["device_name"] == "Mint ACE Pump"
    assert info["product_code"] == "QFG"
    assert info["regulation_number"] == "21 CFR 880.5730"
    assert info["device_class"] == "Class II"
    assert info["applicant"] == "Beta Bionics, Inc."
    assert info["text_chars"] == 37831
    assert info["has_sections"] is True


def test_a_number_the_corpus_lacks_returns_nothing(corpus: Path):
    assert device_view._corpus_identity(corpus, "K263827") is None


def test_a_not_published_sidecar_is_not_a_ref(corpus: Path):
    (corpus / "510k_summary_K000001.json").write_text(
        '{"identifier": "K000001", "status": "not_published", "text_chars": 0, "sections": {}}',
        encoding="utf-8",
    )
    assert device_view._corpus_identity(corpus, "K000001") is None


def test_the_ref_carries_the_prefix_build_recognises(corpus: Path):
    ref = device_view._ref_from_corpus(corpus, "K260001")
    assert ref is not None
    assert ref.device_key == "510k:K260001"
    assert ref.device_key.startswith(device_view._CORPUS_KEY_PREFIX)
    assert ref.device_key[len(device_view._CORPUS_KEY_PREFIX):] == "K260001"
    assert ref.brand_name == "Mint ACE Pump"
    assert ref.company_name == "Beta Bionics, Inc."
    assert ref.product_codes == ["QFG"]
    assert ref.di is None, "there is no UDI row, and inventing one would be a fabricated identifier"
    assert ref.matched_by == "cdrh_docs_summary", "the reader must be able to see which source answered"


def test_no_corpus_root_means_no_ref():
    assert device_view._corpus_identity(None, "K260001") is None
    assert device_view._ref_from_corpus(None, "K260001") is None


def test_the_ref_company_name_prefers_the_fda_index_applicant(corpus: Path, tmp_path: Path):
    (tmp_path / "510k_index.json").write_text(json.dumps({"records": {
        "K260001": {"applicant": "BETA BIONICS, INC.", "device_name": "Mint ACE Pump"},
    }}), encoding="utf-8")
    ref = device_view._ref_from_corpus(corpus, "K260001")
    assert ref is not None
    assert ref.company_name == "BETA BIONICS, INC."


def test_the_ref_brand_name_falls_back_to_the_fda_index_when_the_letter_lacks_it(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(device_view, "_corpus_identity",
                        lambda root, k: {"applicant": "OCR CO", "device_name": None, "product_code": "QFG"})
    monkeypatch.setattr(device_view, "index_entry",
                        lambda root, k: {"applicant": "INDEX CO", "device_name": "Index Pump"})
    ref = device_view._ref_from_corpus(tmp_path, "K260001")
    assert ref is not None
    assert ref.brand_name == "Index Pump"
    assert ref.company_name == "INDEX CO"


def test_the_ref_product_code_falls_back_to_the_fda_index(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(device_view, "_corpus_identity",
                        lambda root, k: {"applicant": "OCR CO", "device_name": "Pump", "product_code": ""})
    monkeypatch.setattr(device_view, "index_entry",
                        lambda root, k: {"applicant": "INDEX CO", "device_name": "Index Pump", "product_code": "PQA"})
    ref = device_view._ref_from_corpus(tmp_path, "K260001")
    assert ref is not None
    assert ref.product_codes == ["PQA"]


def test_the_ref_splits_multiple_parsed_product_codes(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(device_view, "_corpus_identity",
                        lambda root, k: {"applicant": "OCR CO", "device_name": "Pump",
                                          "product_code": "MHX, DSI, QFG"})
    monkeypatch.setattr(device_view, "index_entry", lambda root, k: {})
    ref = device_view._ref_from_corpus(tmp_path, "K213799")
    assert ref is not None
    assert ref.product_codes == ["MHX", "DSI", "QFG"]


#: Round 606b. Measured on the real corpus: the identity block exists in two shapes.
#: K260001 puts one field per line; K263827 puts the whole thing on the 「Re:」 line, which the first version
#: of the pattern missed because it anchored on ^. The page then showed only the number instead of the product.
K263827_HEAD = """U.S. Food & Drug Administration 10903 New Hampshire Avenue Doc ID# 04017.09.02 Silver Spring, MD 20993
November 23, 2026
Boston Scientific Corporation
Ezgi Tas
Senior Regulatory Affairs Specialist
5825 Explorer Drive
Mississauga, Ontario L4W5P6
Re: K263827 Trade/Device Name: FARA DRIVE+ Steerable Sheath Regulation Number: 21 CFR 870.1280
Regulation Name: Steerable catheter
Regulatory Class: Class II
Product Code: DRA
Dated: October 26, 2026
Received: October 26, 2026
"""


def test_the_identity_block_is_read_when_the_whole_thing_is_on_one_line(tmp_path: Path):
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K263827.txt").write_text(K263827_HEAD, encoding="utf-8")
    (root / "510k_summary_K263827.json").write_text(
        '{"identifier": "K263827", "status": "text", "text_chars": 17497, '
        '"sections": {"indications": "x"}}', encoding="utf-8")

    info = device_view._corpus_identity(root, "K263827")
    assert info is not None
    assert info["device_name"] == "FARA DRIVE+ Steerable Sheath", (
        "the name must stop at the next field label — otherwise it swallows the regulation number")
    assert info["product_code"] == "DRA"
    assert info["regulation_number"] == "21 CFR 870.1280"
    assert info["device_class"] == "Class II"
    assert info["applicant"] == "Boston Scientific Corporation"


#: Round 606c. Two real files put statute text where the device name belongs — the PDF text layer emitted the
#: boilerplate first. Measured 2026-12-10 on the freshly backfilled corpus:
#:
#:     K263850  「Trade/Device Name:」 then a newline, then 「product submissions. The general controls …」
#:     K263887  「Trade/Device Name: CORIOGRAPH Pre -」 then the same paragraph
#:
#: A wrong device name is worse than no name: the reader cannot tell it is wrong. The page therefore falls back to
#: the K number, which is at least true.
BAD_NAME_HEAD = """U.S. Food & Drug Administration 10903 New Hampshire Avenue
November 28, 2026
Blue Belt Technologies, Inc.
Samantha Zanetti
Re: K263850 Trade/Device Name:
product submissions. The general controls provisions of the Act include requirements for annual registration,
listing of devices, good manufacturing practice, labeling, and prohibitions against misbranding and
Regulatory Class: Class II
Product Code: DRA
"""


def test_statute_text_is_never_shown_as_a_device_name(tmp_path: Path):
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K263850.txt").write_text(BAD_NAME_HEAD, encoding="utf-8")
    (root / "510k_summary_K263850.json").write_text(
        '{"identifier": "K263850", "status": "text", "text_chars": 20000, '
        '"sections": {"indications": "x"}}', encoding="utf-8")

    info = device_view._corpus_identity(root, "K263850")
    assert info is not None
    assert "device_name" not in info, (
        "the boilerplate paragraph is not a device name — showing it would be a fabricated product identity")
    # The fields that ARE readable must still come through.
    assert info["product_code"] == "DRA"
    assert info["device_class"] == "Class II"


def test_a_truncated_name_fragment_is_rejected_not_guessed():
    assert device_view._name_is_plausible("CORIOGRAPH Pre -") is True, "a short brand fragment is legitimate"
    assert device_view._name_is_plausible("product submissions. The general controls") is False
    assert device_view._name_is_plausible("requirements for annual registration") is False
    assert device_view._name_is_plausible("") is False
    assert device_view._name_is_plausible(None) is False
    assert device_view._name_is_plausible("Mint ACE Pump") is True


#: Round 607. The fourth shape: no 「Trade/Device Name:」 label at all, the name sits alone after 「Re: K…」.
#: Measured 2026-12-10 on 510k_summary_K243979.txt — the page showed only the number.
BARE_NAME_HEAD = """U.S. Food & Drug Administration
February 6, 2026
Inova Diagnostics, inc.
Edward Brehm
Staff Regulatory Affairs Specialist
9900 Old Grove Rd
San Diego, California 92131
Re: K243979
Aptiva APS IgA Reagent
Dear Edward Brehm:
We have reviewed your section 510(k) premarket notification
Regulatory Class: Class II
Product Code: GIM
"""


def test_a_name_without_a_label_is_read_from_the_line_after_re(tmp_path: Path):
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K243979.txt").write_text(BARE_NAME_HEAD, encoding="utf-8")
    (root / "510k_summary_K243979.json").write_text(
        '{"identifier": "K243979", "status": "text", "text_chars": 59168, '
        '"sections": {"indications": "x"}}', encoding="utf-8")

    info = device_view._corpus_identity(root, "K243979")
    assert info is not None
    assert info["device_name"] == "Aptiva APS IgA Reagent"
    assert info["applicant"] == "Inova Diagnostics, inc."
    assert info["product_code"] == "GIM"


def test_the_bare_name_fallback_still_refuses_statute(tmp_path: Path):
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K999999.txt").write_text(
        "Re: K999999\n"
        "product submissions. The general controls provisions of the Act include requirements\n"
        "Product Code: XYZ\n",
        encoding="utf-8")
    (root / "510k_summary_K999999.json").write_text(
        '{"identifier": "K999999", "status": "text", "text_chars": 1000, "sections": {}}',
        encoding="utf-8")
    info = device_view._corpus_identity(root, "K999999")
    assert info is not None
    assert "device_name" not in info, "the fallback must apply the same plausibility check as the label path"
    assert info["product_code"] == "XYZ"
