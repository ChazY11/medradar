"""SEARCH-UNIFICATION-001B: flagship index search must match Chinese company aliases (飞利浦 → MX850)."""
from __future__ import annotations

from medradar.radar import flagship_pages as fp


def test_flagship_index_search_finds_mx850_by_chinese_company_alias(monkeypatch):
    row = {"file": "mx850.json", "title_zh": "Philips IntelliVue MX850 床旁患者监护仪"}
    data = {
        "title_zh": "Philips IntelliVue MX850 床旁患者监护仪",
        "title_en": "Philips IntelliVue MX850 Bedside Patient Monitor",
        "identity": {"manufacturer": "Philips Medizin Systeme Böblingen GmbH", "k_numbers": ["K210906"]},
        "sources": ["s1", "s2"],
    }
    monkeypatch.setattr(fp, "_load", lambda fid: data)
    monkeypatch.setattr(fp, "_pkg", lambda fid: {})
    monkeypatch.setattr(fp, "_status", lambda r: ("basic", "basic"))
    monkeypatch.setattr(fp, "_card_visual", lambda *a, **k: "")
    cards = fp._index_cards([row], focus="飞利浦", cat="")
    assert "MX850" in cards and "未找到匹配" not in cards
    cards_en = fp._index_cards([row], focus="philips", cat="")
    assert "MX850" in cards_en
    missing = fp._index_cards([row], focus="不存在的企业zzz", cat="")
    assert "未找到匹配" in missing


def test_flagship_alias_helper_maps_common_manufacturers():
    assert "飞利浦" in fp._company_alias_text("Philips Medizin Systeme Böblingen GmbH")
    assert "美敦力" in fp._company_alias_text("Medtronic Inc")
    assert "波士顿科学" in fp._company_alias_text("Boston Scientific")
