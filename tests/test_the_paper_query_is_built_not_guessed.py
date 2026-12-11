"""R69: the paper lane was empty because the harvest query could not match, not because no papers exist.

Measured on europepmc 2026-12-11:

```
"Amplia" AND "Medtronic Cardiac Rhythm Disease Management"   0 hits      <- what the harvester builds
"Trilogy" AND "JenaValve"                                   132 hits
"Trilogy Transcatheter Heart Valve"                          16 hits
"Amplia MRI" AND "Medtronic"                                 13 hits
```

Two structural mistakes in the derived query: the brand field is a **list** (`A; B; C`) and the company field is a
**division name**. Requiring both to match exactly returns zero forever.

Then the first version of the fix produced its own lesson: parsing only PMA titles left 510(k) titles to a fallback that
turned `company_short` into `"Brain"`, `"Personal"`, `"The"`, and `"Ultimate" AND "Brain"` returned **96,262 hits** -
a number about the wrong subject, in the very round written to prevent that. Hence the two refusals below: a company name
that does not look like a company is not emitted, and a weak brand token (`REAL`, `NEW`, `THE`) is not used as identity.
"""
from __future__ import annotations

from tools.ops.paper_query import company_short, head, parse_title, queries

PMA = "JenaValve Technology, Inc. 获 PMA 批准 P250024/S005：Trilogy Transcatheter Heart Valve System"
K510 = "Blue Belt Technologies, Inc. 获 510(k) 清关 K263850：REAL INTELLIGENCE™ CORI™ XT"
LISTED = ("Medtronic Cardiac Rhythm Disease Management 获 PMA 批准 P010031/S400："
          "Amplia MRI CRT-D; Amplia MRI Quad CRT-D")
PAREN = "Boston Scientific Corporation 获 510(k) 清关 K263759：OptiCross Coronary Imaging Catheter (H749518110)"


def test_a_brand_list_is_split_into_atomic_brands():
    parsed = parse_title(LISTED)
    assert parsed["brands"] == ["Amplia MRI CRT-D", "Amplia MRI Quad CRT-D"]
    assert parsed["company_short"] == "Medtronic", "the division words must not enter the query"


def test_a_510k_title_parses_like_a_pma_title():
    """Before this, 510(k) titles fell back to a split and yielded company names like `Brain` and `The`."""
    assert parse_title(K510)["company_short"] == "Blue Belt"
    assert parse_title(PAREN)["company_short"] == "Boston Scientific"


def test_a_weak_brand_token_is_not_used_as_identity():
    assert head("REAL INTELLIGENCE™ CORI™ XT") == "", "`REAL` is an adjective, not a device"
    parsed = parse_title(K510)
    # 整条产品名可以作为短语查询；**不能**出现以 REAL 为 token 的查询。
    token_queries = [q for q in queries(parsed) if q.startswith('"REAL"')]
    assert token_queries == [], token_queries


def test_a_parenthetical_model_number_is_not_part_of_the_name():
    assert head("OptiCross Coronary Imaging Catheter (H749518110)") == "OptiCross"


def test_the_first_query_is_the_specific_one():
    parsed = parse_title(PMA)
    assert queries(parsed)[0] == '"Trilogy" AND "JenaValve"'


def test_a_company_that_cannot_be_parsed_yields_no_company_query():
    """`"Ultimate" AND "Brain"` returned 96,262 hits - refusing is the correct output."""
    parsed = parse_title("Somewhere 获 510(k) 清关 K000001：Ultimate rTMS")
    assert company_short("The Personal Brain") == ""
    assert all(" AND " not in query for query in queries(parsed)), queries(parsed)
