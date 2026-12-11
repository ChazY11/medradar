"""R74: 'has hits' is not 'has evidence' - and at the title gate the paper lane yields zero.

Measured on production 2026-12-11, 6 random `REACHABLE_NAME` dossiers, 2 returned titles each:

```
有命中：            4/6  95% 区间 30%–90%
逐条读标题（7 条）：{'other': 6, 'company-only': 1}
标题里点名这台器械：0/7  95% 区间 0%–35%
```

What the returned titles actually were:

* `"Cyperus" AND "Contrario"` -> a paper on the flora of Cabo Verde. **Cyperus is a plant genus**; the brand token
  matched a different domain entirely.
* `"Esteem" AND "Envoy"` -> ossicular chain reconstruction. The device is an implantable hearing aid; the title never
  names it.
* `"ROTAPRO" AND "Boston Scientific"` -> rotational atherectomy papers that do not name ROTAPRO.
* `"Ilivia" AND "Biotronik"` -> a BIOTRONIK ICD battery-longevity analysis: company named, device not.

So the honest conclusion is a **negative result**: with europepmc title-level retrieval, "hits" do not become
device-level evidence. Under 「No Evidence, No Claim」 that means the paper lane cannot currently supply `LEVEL B` device
evidence at this gate - it needs abstract/full-text matching or a different route, not a looser acceptance rule.

The judgement is a rule, not a vibe: a title counts only when it contains the brand token (`names-device`); a title with
only the company word is `company-only`; everything else is `other`.
"""
from __future__ import annotations

from tools.ops.paper_query import COMPANY_ONLY, NAMES_DEVICE, OTHER, judge_title


def test_a_title_naming_the_brand_is_evidence():
    verdict, evidence = judge_title("Outcomes of the Trilogy transcatheter valve in native regurgitation",
                                    brand="Trilogy Transcatheter Heart Valve System", company="JenaValve")
    assert verdict == NAMES_DEVICE
    assert "品牌词" in evidence


def test_a_title_naming_only_the_company_is_not_evidence():
    verdict, _ = judge_title("Worldwide data analysis of BIOTRONIK ICD and CRT-D battery longevity",
                             brand="Ilivia", company="Biotronik")
    assert verdict == COMPANY_ONLY


def test_a_title_naming_neither_is_other():
    verdict, _ = judge_title("Diversity of Useful Plants in Cabo Verde Islands",
                             brand="Cyperus", company="Contrario")
    assert verdict == OTHER


def test_a_short_company_word_does_not_count_as_a_match():
    """`Envoy` is 5 chars but a 3-char company fragment must not make a paper 'company-only'."""
    verdict, _ = judge_title("A study of ossicular chain reconstruction", brand="Esteem", company="Env")
    assert verdict == OTHER
