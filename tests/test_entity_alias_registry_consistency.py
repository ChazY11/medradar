"""Curated device-registry names/subsidiaries resolve to stable group identity keys."""
from __future__ import annotations

from medradar.config import load_companies
from medradar.intelligence.events import entity_alias as ea


def test_every_curated_registry_name_and_alias_resolves_to_its_group_key():
    by_key = {company["key"]: company for company in load_companies("device").all()}
    expected_keys = set()
    for registry_key, company in by_key.items():
        canonical_key = (ea._DEVICE_REGISTRY_CANONICAL.get(registry_key)
                         or ea._registry_name_key(company["name_en"]))
        expected_keys.add(canonical_key)
        assert canonical_key in ea.ALIASES
        variants = {canonical_key.lower(), *(str(v).strip().lower() for v in ea.ALIASES[canonical_key])}
        values = [company["name_en"], *company.get("aliases", [])]
        if registry_key not in ea._DEVICE_REGISTRY_CANONICAL:
            values.append(registry_key.replace("_", " "))
        for value in values:
            assert str(value).strip().lower() in variants, (registry_key, value)
            assert ea.canonical(value) == canonical_key, (registry_key, value)
            assert ea.is_known(value) is True
    assert len(by_key) == 51 and len(expected_keys) == 51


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


def test_additional_curated_registry_companies_and_subsidiaries_resolve_to_group_keys():
    assert ea.canonical("Intuitive Surgical Operations, Inc.") == "intuitive surgical"
    assert ea.canonical("Baxter Healthcare Corporation") == "baxter"
    assert ea.canonical("Tandem Diabetes Care") == "tandem diabetes care"
    assert ea.canonical("W. L. GORE") == "w l gore associates"
    assert ea.canonical("AESCULAP") == "b braun"
    assert ea.canonical("SMITHS MEDICAL") == "icu medical"
    assert ea.canonical("FRESENIUS KABI") == "fresenius medical care"
    assert ea.canonical("Smith & Nephew") == "smith nephew"


def test_unknown_names_are_not_guessed():
    for value in ("Some Unknown Device Co", "Uncharted Surgical Robotics Corporation", "Imaginary MedTech LLC"):
        assert ea.is_known(value) is False, value
    assert ea.canonical("Some Unknown Device Co") != ea.canonical("某未知设备公司")
