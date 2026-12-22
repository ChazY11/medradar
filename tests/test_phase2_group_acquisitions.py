"""PHASE II: group patterns include post-merger brands from the research handoff (Abiomed/Shockwave -> J&J, Inari -> Stryker)."""
from __future__ import annotations
from medradar.radar import groups


def test_acquired_brands_are_in_their_group_patterns():
    jnj = groups.by_key("强生")
    stryker = groups.by_key("史赛克")
    assert "%ABIOMED%" in jnj.entity_patterns and "%SHOCKWAVE%" in jnj.entity_patterns
    assert "%INARI%" in stryker.entity_patterns
    # aliases resolve to the group as well
    assert groups.by_key("Abiomed") is jnj and groups.by_key("Shockwave") is jnj
    assert groups.by_key("Inari") is stryker
    # nothing that was there before is dropped
    assert "%DEPUY%" in jnj.entity_patterns and "%ETHICON%" in jnj.entity_patterns
    assert "%STRYKER%" in stryker.entity_patterns
