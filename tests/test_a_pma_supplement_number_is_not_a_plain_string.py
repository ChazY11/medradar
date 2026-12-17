"""The FDA writes PMA supplements concatenated — `P230035S008` — and the page said 「没有找到」.

Measured in production, 2026-12-14 (founder directive CONVERGENCE-001 §五.B names this exact record):

    /device?q=P230035S008   →  没有找到
    reference DB            →  pma_approval has (pma_number=P230035, supplement_number=S008,
                                                 Boston Scientific, decision 2026-11-13)

The record was in the database the whole time. `PMA_QUERY` only accepted a `:` or `/` between the base and the
supplement, so the official concatenated form fell through and was treated as a plain string. That is the
worst kind of miss: a precise regulatory identifier — the one kind of query that has exactly one right answer
— reported as "not found".
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

# 按文件路径加载，**不进包**：`medradar.radar.__init__` 会导入 fastapi，而离线 CI 套件没有它，
# 走包导入这条路会让本文件在离线套件里直接 ImportError（实测过一次）。
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "pma_number", ROOT / "medradar" / "radar" / "pma_number.py")
assert _spec and _spec.loader
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
pma_parts = _module.pma_parts
pma_record_url = _module.pma_record_url
pma_identifier = _module.pma_identifier


def test_the_concatenated_fda_form_is_parsed():
    assert pma_parts("P230035S008") == ("P230035", "S008")


def test_the_separated_forms_still_work():
    assert pma_parts("P230035:S008") == ("P230035", "S008")
    assert pma_parts("P230035/S008") == ("P230035", "S008")


def test_a_bare_pma_number_has_no_supplement():
    assert pma_parts("P230035") == ("P230035", None)


def test_case_is_normalised():
    assert pma_parts("p230035s008") == ("P230035", "S008")


def test_a_bare_supplement_digits_get_their_s():
    assert pma_parts("P230035:008") == ("P230035", "S008")


def test_a_k_number_is_not_a_pma():
    assert pma_parts("K160176") is None


def test_junk_after_the_number_is_rejected():
    assert pma_parts("P230035zzz") is None
    assert pma_parts("") is None


def test_the_fda_record_link_keeps_the_supplement():
    assert pma_record_url("P230035", "S008").endswith("pma.cfm?id=P230035S008")
    assert pma_record_url("P240009", "S006").endswith("pma.cfm?id=P240009S006")
    assert pma_record_url("P230035", "008").endswith("pma.cfm?id=P230035S008")
    assert pma_record_url("P230035", None).endswith("pma.cfm?id=P230035")
    assert pma_identifier("P230035", "S008") == "P230035S008"
    assert pma_identifier("P240009", "S006") == "P240009S006"
    assert pma_identifier("P230035", None) == "P230035"
