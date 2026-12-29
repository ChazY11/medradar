"""Curated device-registry parent aliases extend existing event identity keys only."""
from __future__ import annotations

from medradar.config import load_companies
from medradar.intelligence.events import entity_alias as ea


def test_every_registry_name_and_alias_for_mapped_groups_resolves_to_its_existing_key():
    by_key = {company["key"]: company for company in load_companies("device").all()}
    for registry_key, canonical_key in ea._DEVICE_REGISTRY_CANONICAL.items():
        assert canonical_key in ea.ALIASES
        company = by_key[registry_key]
        variants = {canonical_key.lower(), *(str(v).strip().lower() for v in ea.ALIASES[canonical_key])}
        for value in [company["name_en"], *company.get("aliases", [])]:
            assert str(value).strip().lower() in variants, (registry_key, value)
            assert ea.canonical(value) == canonical_key, (registry_key, value)
            assert ea.is_known(value) is True


def test_registry_subsidiary_and_legal_suffix_forms_map_to_parent_without_changing_keys():
    assert ea.canonical("Medtronic MiniMed, Inc.") == "medtronic"
    assert ea.canonical("Covidien LP") == "medtronic"
    assert ea.canonical("St. Jude Medical") == "abbott"
    assert ea.canonical("ETHICON, INC.") == "johnson & johnson"
    assert ea.canonical("ACCLARENT") == "johnson & johnson"
    assert ea.canonical("Boston Scientific Scimed") == "boston scientific"
    assert ea.canonical("Philips Ultrasound") == "philips"
    assert ea.canonical("CareFusion") == "becton dickinson"
    # Existing keys are retained rather than replaced by registry underscore keys.
    assert set(ea._DEVICE_REGISTRY_CANONICAL.values()) <= set(ea.ALIASES)
    assert all("_" not in key for key in ea._DEVICE_REGISTRY_CANONICAL.values())


def test_no_registry_alias_base_collides_with_another_canonical_owner():
    owners: dict[str, str] = {}
    for key, variants in ea.ALIASES.items():
        for value in (key, *variants):
            base = ea._base(value)
            previous = owners.get(base)
            assert previous is None or previous == key, (base, previous, key, value)
            owners[base] = key


def test_unmapped_registry_companies_and_unknown_names_are_not_guessed():
    # Only the 11 companies that already had an event canonical key were merged this round.
    for value in ("Intuitive Surgical", "Baxter International", "COOK MEDICAL", "Some Unknown Device Co"):
        assert ea.is_known(value) is False, value
    assert ea.canonical("Some Unknown Device Co") != ea.canonical("某未知设备公司")
