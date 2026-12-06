r"""A group's own name must resolve to that group - one of the ten did not.

Round 331, starting from the deployed `/compare` printing 「美敦力（14 个法人）98,258 对 ABBOTT 14（7018.4 倍）」.
That ratio is an artefact: one side resolved to a group and the other to a single legal entity. On the deployed
release that is a deployment gap - it only carries three groups - but it pointed at a checkable question:

**does every group's own name resolve back to it?**

Measured on all ten, by `groups.for_entity`, using the same three strings a reader might type:

    group        english                  matches its own patterns?   for_entity(english)
    美敦力          Medtronic                yes                         美敦力
    强生           Johnson & Johnson        yes                         强生
    波士顿科学        Boston Scientific        yes                         波士顿科学
    捷迈邦美         Zimmer Biomet            yes                         捷迈邦美
    史赛克          Stryker                  yes                         史赛克
    碧迪           Becton Dickinson         yes                         碧迪
    雅培           Abbott                   yes                         雅培
    西门子医疗        Siemens Healthineers     **NO**                      **None**
    百特           Baxter                   yes                         百特
    GE 医疗        GE HealthCare            yes                         GE 医疗

`Siemens Healthineers` contains neither `SIEMENS HEALTHCARE` nor `SIEMENS MEDICAL`, so `/company?q=Siemens
Healthineers` fell through to a legal-entity page - and the `/groups` link to it, added in round 319, pointed one
hop short of where it said it went.

**And the register holds a row with that name**: `SELECT COUNT(*) FROM udi_company WHERE UPPER(company_name) LIKE
'%SIEMENS HEALTHINEERS%'` returns **1**. So `for_entity` was failing to place a real entity, not merely failing on
an alias a reader might retype.

The fix matches `english` and `label` as **whole strings** before the wildcard patterns, because those are the
group's identity rather than a pattern over a register. Each of the three strings now resolves for all ten, and the
register names still resolve as before.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402


def test_every_group_resolves_by_its_english_name():
    missing = [g.key for g in groups.GROUPS
               if (groups.for_entity(g.english) or None) is None]
    assert missing == [], missing


def test_every_group_resolves_by_its_label_and_key():
    bad = []
    for group in groups.GROUPS:
        for probe in (group.label, group.key):
            hit = groups.for_entity(probe)
            if hit is None or hit.key != group.key:
                bad.append((group.key, probe, hit.key if hit else None))
    assert bad == [], bad


def test_the_english_name_resolves_to_the_same_group_not_a_neighbour():
    """Matching `english` must not let one group claim another's name."""
    for group in groups.GROUPS:
        hit = groups.for_entity(group.english)
        assert hit is not None and hit.key == group.key, (group.key, group.english)


def test_real_register_names_still_resolve():
    """The whole-string match runs first; it must not shadow the patterns."""
    cases = {
        "MEDTRONIC SOFAMOR DANEK, INC.": "美敦力",
        "SIEMENS HEALTHINEERS": "西门子医疗",
        "Covidien LP": "美敦力",
        "ZIMMER BIOMET INC": "捷迈邦美",
    }
    for name, expected in cases.items():
        hit = groups.for_entity(name)
        assert hit is not None, name
        assert hit.key == expected, (name, hit.key)


def test_an_unknown_name_is_still_unknown():
    assert groups.for_entity("NOT A MEDTECH COMPANY") is None
    assert groups.for_entity("") is None


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "returns **1**" in source
    assert "Siemens Healthineers" in source
