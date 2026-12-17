from __future__ import annotations

from medradar.radar.documents import SECTION_PARSER_VERSION, split_sections


def test_ocr_style_product_description_with_roman_numbering_is_split():
    text = (
        "VI. Product Description\n"
        "The CD HORIZON Spinal System consists of rods, hooks, screws and connecting components "
        "that can be locked into configurations for spinal fixation.\n"
        "Indications for Use\n"
        "The system is indicated for spinal fusion procedures in skeletally mature patients.\n"
    )
    sections = split_sections(text)
    assert sections.get("device_description"), sections
    assert "rods, hooks, screws" in sections["device_description"]
    assert sections.get("indications"), sections
    assert SECTION_PARSER_VERSION >= 5


def test_lowercase_roman_i_ocr_heading_is_accepted():
    text = (
        "Vi. Product Description\n"
        "The device is a spinal fixation system with rods and screws for stabilization.\n"
    )
    sections = split_sections(text)
    assert sections.get("device_description"), sections


def test_ocr_roman_heading_without_a_period_is_accepted():
    text = (
        "vi Product Description\n"
        "The CD HORIZON Spinal System has rods, hooks, screws and connecting components "
        "for posterior spinal fixation.\n"
    )
    sections = split_sections(text)
    assert sections.get("device_description"), sections
    assert SECTION_PARSER_VERSION >= 6
