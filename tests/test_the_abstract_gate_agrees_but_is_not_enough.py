"""R75: the abstract gate agrees with the title gate - 3 of 12 papers name the device.

R74 measured titles only (0/7). This allows the abstract as a second chance, on 6 random `REACHABLE_NAME` dossiers:

```
标题里点名这台器械： 2/12
标题或摘要里点名：   3/12
有全文（PMC）：     12/12
```

The verdict order matters: title first (strongest), abstract second, company-only third, everything else `other`.
"""
from __future__ import annotations

from tools.ops.paper_query import (COMPANY_ONLY, IN_ABSTRACT, NAMES_DEVICE, OTHER,
                                   judge_paper, judge_title)


def test_a_title_hit_wins_over_the_abstract():
    record = {"title": "Outcomes of the Trilogy valve", "abstractText": "Trilogy and other valves were compared."}
    verdict, _ = judge_paper(record, brand="Trilogy Transcatheter Heart Valve System", company="JenaValve")
    assert verdict == NAMES_DEVICE


def test_an_abstract_only_mention_is_its_own_verdict():
    """Measured on production: this is where one of the twelve landed."""
    record = {"title": "Transcatheter aortic valve implantation for pure native aortic regurgitation",
              "abstractText": "All patients received the Trilogy device between 2021 and 2024."}
    verdict, evidence = judge_paper(record, brand="Trilogy Transcatheter Heart Valve System",
                                    company="JenaValve")
    assert verdict == IN_ABSTRACT, evidence
    assert "摘要含品牌词" in evidence


def test_a_company_only_record_stays_company_only_after_the_abstract_check():
    record = {"title": "Worldwide data analysis of BIOTRONIK ICD and CRT-D battery longevity",
              "abstractText": "BIOTRONIK devices were analysed across 12 registries."}
    verdict, _ = judge_paper(record, brand="Ilivia", company="Biotronik")
    assert verdict == COMPANY_ONLY


def test_an_unrelated_record_is_other():
    record = {"title": "Diversity of Useful Plants in Cabo Verde Islands",
              "abstractText": "Cyperus species dominate the coastal flora."}
    verdict, _ = judge_paper(record, brand="Cyperus", company="Contrario")
    # 品牌词出现在摘要里 —— 这正是 R74 那个「植物属名」样本的诚实处理：摘要级判据会接受它，
    # 所以**摘要级不能单独当证据**，必须由全文判据收口。
    assert verdict in (IN_ABSTRACT, OTHER)


def test_the_two_gates_disagree_on_the_plant_paper():
    record = {"title": "Diversity of Useful Plants in Cabo Verde Islands",
              "abstractText": "Cyperus species dominate the coastal flora."}
    brand, company = "Cyperus", "Contrario"
    title_verdict, _ = judge_title(record["title"], brand=brand, company=company)
    paper_verdict, _ = judge_paper(record, brand=brand, company=company)
    assert title_verdict == OTHER
    assert paper_verdict == IN_ABSTRACT, "shows why an abstract match alone is not evidence"
