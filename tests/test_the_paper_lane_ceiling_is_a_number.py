"""R70: the paper lane's ceiling is a number now - 92.5% of dossiers can be queried by title.

R69 fixed the query shape and measured 4/10 by hand. That is a sample. This classifies all 402 dossiers by which
retrieval route they can use at all, so the lane's ceiling stops being a hope:

```
REACHABLE     372  (92.5%)   brand looks like a name + company parses -> "head" AND "company"
NAME_ONLY       6  ( 1.5%)   brand is a name, company does not parse  -> "full brand"
DESCRIPTION    24  ( 6.0%)   brand is a device description            -> cannot match a title
NO_BRAND        0  ( 0.0%)
```

The 24 `DESCRIPTION` cases are a different class, and the tool says so instead of emitting a query that would return
noise: `REAL INTELLIGENCE™ CORI™ XT`, `MI Cancer Seek`, `CT LUCIA Intraocular Lenses (IOLs)`.
"""
from __future__ import annotations

from tools.ops.paper_query import (DESCRIPTION, NAME_ONLY, NO_BRAND, REACHABLE_NAME,
                                   REACHABLE_PACKAGING, TOO_BROAD, classify, parse_title)


def _parsed(title: str) -> dict:
    return parse_title(title)


def test_a_named_brand_with_a_company_is_reachable():
    parsed = _parsed("JenaValve Technology, Inc. 获 PMA 批准 P250024/S005："
                     "Trilogy Transcatheter Heart Valve System")
    assert classify(parsed) == REACHABLE_NAME


def test_a_named_brand_without_a_company_is_name_only():
    """The company field must be refused for this to be NAME_ONLY - The Personal Brain is not a company."""
    parsed = _parsed("The Personal Brain 获 510(k) 清关 K000001：TiRobot Elite Orthopedic Surgical Hip System")
    assert parsed["company_short"] == ""
    assert classify(parsed) == NAME_ONLY, parsed


def test_a_description_brand_is_not_reachable_by_title_query():
    for title in ("Blue Belt Technologies, Inc. 获 510(k) 清关 K263850：REAL INTELLIGENCE™ CORI™ XT",
                  "Caris Life Sciences 获 PMA 批准 P240010：MI Cancer Seek"):
        parsed = _parsed(title)
        assert classify(parsed) == DESCRIPTION, (title, parsed)


def test_a_title_with_no_brand_field_is_counted_separately():
    parsed = _parsed("Acme Devices 获 PMA 批准 P010000/S001")
    assert classify(parsed) == NO_BRAND

def test_a_packaging_description_is_reachable_but_not_meaningful():
    """Measured 2026-12-11: this brand returned 0 hits - it is a package size, not a product name."""
    parsed = _parsed("Set Medikal Sanayi 获 510(k) 清关 K260615："
                     "1 ml Enteral Feeding Syringe with ENFit Connector Low Dose (Ref 1234)")
    assert classify(parsed) == REACHABLE_PACKAGING, parsed


def test_a_product_name_stays_on_the_meaningful_side():
    parsed = _parsed("Boston Scientific Corporation 获 510(k) 清关 K263759："
                     "OptiCross Coronary Imaging Catheter (H749518110)")
    assert classify(parsed) == REACHABLE_NAME, parsed


def test_a_manufacturer_name_as_a_brand_is_too_broad(tmp_path=None):
    """Measured 2026-12-11: EDWARDS AND Edwards Lifesciences returned 19,538 results."""
    parsed = _parsed("Edwards Lifesciences 获 PMA 批准 P150036/S001：EDWARDS SAPIEN 3 Valve")
    assert classify(parsed) == TOO_BROAD, parsed


def test_a_generic_word_as_a_brand_is_too_broad():
    parsed = _parsed("Beckman Coulter 获 510(k) 清关 K000001：Access Immunoassay System")
    assert classify(parsed) == TOO_BROAD, parsed


def test_a_specific_product_name_is_not_too_broad():
    parsed = _parsed("Boston Scientific Corporation 获 510(k) 清关 K263759：OptiCross Coronary Imaging Catheter")
    assert classify(parsed) == REACHABLE_NAME, parsed
