#!/usr/bin/env python3
"""Materials and process statements a manufacturer actually wrote, quoted rather than parsed.

Round 661. Question 7 of the 17 — 「新材料/新结构/新算法/新工艺」 — was recorded as unreachable, on the
assumption that a 510(k) summary never states what a device is made of. Measured 2026-12-10 over the 45,929
summaries that have sections:

    含材料词   11,379  (24 %)     ← not rare
    含工艺词    1,340  ( 2 %)     ← genuinely rare

    titanium 3,679 · stainless 2,988 · coating 1,732 · silicone 1,715 · polymer 1,703
    polyurethane 1,098 · PEEK 1,079 · ceramic 739 · cobalt 671 · nitinol 550
    molded 702 · braided 479 · extruded 120 · annealed 61 · laser-cut 38

And the sentences are specific. `K100221` (a contact lens):

    The IntelliWave® Silicone Hydrogel Soft Contact Lenses are fabricated from efrofilcon A, which in the dry
    (unhydrated) state may be machined and polished.
    The lens material is composed of silicone monomers cross linked with other monomers.

**Why this returns sentences and not a table.** 「材料 = efrofilcon A」 is a fact only if the sentence says so;
「含硅」 extracted from 「silicone hydrogel」 into a field looks like a BOM entry and is not one. The discipline
forbids turning a keyword hit into a specification, so this module quotes the clause and names the term that
made it match. The reader decides what it means.

**What it will not do.** Nothing here infers a material from a device category, from a predicate device, or from
a patent. A summary that never says what the device is made of produces no rows — and that is the honest answer
to 「哪些技术信息仍未知」, not a gap to be filled by guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

#: Material terms. Grouped only so the page can say which kind of statement it is; a match is a match.
MATERIAL_TERMS: dict[str, str] = {
    "nitinol": "metal", "titanium": "metal", "stainless": "metal", "cobalt": "metal",
    "tantalum": "metal", "platinum": "metal", "gold": "metal", "silver": "metal",
    "silicone": "polymer", "polyurethane": "polymer", "polyethylene": "polymer",
    "polypropylene": "polymer", "polyester": "polymer", "ptfe": "polymer", "eptfe": "polymer",
    "peek": "polymer", "polymer": "polymer", "hydrogel": "polymer", "collagen": "biological",
    "gelatin": "biological", "alginate": "biological", "hyaluronic": "biological",
    "ceramic": "ceramic", "zirconia": "ceramic", "alumina": "ceramic", "hydroxyapatite": "ceramic",
    "biodegradable": "property", "bioresorbable": "property", "coating": "structure",
    "mesh": "structure", "braid": "structure", "stent": "structure",
}

#: Process terms. Much rarer in summaries (2 % of documents), kept separate so the page does not imply a
#: fabrication route that the document does not state.
PROCESS_TERMS: dict[str, str] = {
    "laser-cut": "cutting", "laser cut": "cutting", "machined": "machining", "polished": "finishing",
    "electropolish": "finishing", "annealed": "heat", "heat-treated": "heat", "molded": "molding",
    "injection molded": "molding", "extruded": "extrusion", "braided": "braiding", "woven": "weaving",
    "welded": "joining", "bonded": "joining", "cross linked": "curing", "crosslinked": "curing",
    "cured": "curing", "3d printed": "additive", "additive manufactur": "additive",
}

#: One message per document is enough for a reader to see the shape; 400 characters keeps a single sentence
#: from becoming a wall of text on a page that already has five sections.
MAX_QUOTE = 400
MAX_PER_TERM = 2

_SENTENCE_SPLIT = re.compile(r"(?<=[.;:])\s+")
_TERM_RE = {term: re.compile(rf"\b{re.escape(term)}", re.I)
            for term in list(MATERIAL_TERMS) + list(PROCESS_TERMS)}


@dataclass
class Mention:
    """One quoted clause and the term that made it match."""

    term: str
    kind: str          # "material" or "process"
    category: str      # metal / polymer / structure / cutting / ...
    section: str
    sentence: str

    def to_dict(self) -> dict[str, str]:
        return {"term": self.term, "kind": self.kind, "category": self.category,
                "section": self.section, "sentence": self.sentence}


@dataclass
class MaterialHistory:
    """What this summary says about composition and fabrication, quoted."""

    available: bool = False
    mentions: list[Mention] = field(default_factory=list)
    gap: str | None = None
    #: Terms that matched, in the order they first appeared — so a reader sees `silicone` before `coating`.
    terms: list[str] = field(default_factory=list)

    @property
    def materials(self) -> list[Mention]:
        return [m for m in self.mentions if m.kind == "material"]

    @property
    def processes(self) -> list[Mention]:
        return [m for m in self.mentions if m.kind == "process"]

    def to_dict(self) -> dict[str, Any]:
        return {"available": self.available, "gap": self.gap, "terms": self.terms,
                "mentions": [m.to_dict() for m in self.mentions]}


def materials_from_sections(identifier: str, sections: Mapping[str, str]) -> MaterialHistory:
    """Every clause that names a material or a process, with the term that matched.

    Reads `device_description` first because that is where a summary states composition, then
    `principles_of_operation` and `intended_use` — a device can describe its material in any of the three.
    """
    if not sections:
        return MaterialHistory(available=False, gap="no_sections_to_read")

    order = ("device_description", "principles_of_operation", "intended_use",
             "specifications", "technical_description")
    seen_terms: list[str] = []
    per_term: dict[str, int] = {}
    mentions: list[Mention] = []

    for section in order:
        body = sections.get(section) or ""
        if not body:
            continue
        for sentence in _SENTENCE_SPLIT.split(body):
            clause = sentence.strip()
            if len(clause) < 12:
                continue
            for term, table in ((t, MATERIAL_TERMS) for t in MATERIAL_TERMS):
                if not _TERM_RE[term].search(clause):
                    continue
                if per_term.get(term, 0) >= MAX_PER_TERM:
                    continue
                per_term[term] = per_term.get(term, 0) + 1
                if term not in seen_terms:
                    seen_terms.append(term)
                mentions.append(Mention(term=term, kind="material", category=table[term],
                                        section=section, sentence=clause[:MAX_QUOTE]))
            for term, table in ((t, PROCESS_TERMS) for t in PROCESS_TERMS):
                if not _TERM_RE[term].search(clause):
                    continue
                if per_term.get(term, 0) >= MAX_PER_TERM:
                    continue
                per_term[term] = per_term.get(term, 0) + 1
                if term not in seen_terms:
                    seen_terms.append(term)
                mentions.append(Mention(term=term, kind="process", category=table[term],
                                        section=section, sentence=clause[:MAX_QUOTE]))

    if not mentions:
        return MaterialHistory(available=True, gap="no_material_statement_in_summary")
    return MaterialHistory(available=True, mentions=mentions, terms=seen_terms)


#: Round 726. **Component nouns, and the line this must not cross.**
#:
#: The founder's third question is 「由哪些功能模块和关键部件组成」. A 510(k) summary names parts in prose
#: (「the catheter has a radiopaque tip and a single lumen shaft」) and never publishes a bill of materials.
#: So this table extracts **words the summary used**, each with the sentence it appeared in — it does not
#: produce a parts list, a part count, or a hierarchy. Two components joined by 「and」 in one sentence are
#: not thereby two components of one assembly; a part mentioned in a predicate comparison may belong to the
#: predicate, not this device.
#:
#: `questions.py` labels the result accordingly, and the page says 「这些是原文里出现的词，不是 BOM」.
COMPONENT_TERMS: dict[str, str] = {
    # delivery and access
    "handle": "handle", "hub": "hub", "shaft": "shaft", "sheath": "sheath", "catheter": "catheter",
    "guidewire": "guidewire", "guide wire": "guidewire", "dilator": "dilator", "introducer": "introducer",
    "cannula": "cannula", "needle": "needle", "trocar": "trocar", "obturator": "obturator",
    "stylet": "stylet", "guide": "guide", "lumen": "lumen", "tip": "tip", "port": "port",
    # active and sensing
    "balloon": "balloon", "valve": "valve", "pump": "pump", "electrode": "electrode",
    "sensor": "sensor", "transducer": "transducer", "motor": "motor", "battery": "battery",
    "cable": "cable", "connector": "connector", "circuit": "circuit", "processor": "processor",
    "display": "display", "housing": "housing", "membrane": "membrane", "reservoir": "reservoir",
    "syringe": "syringe", "plunger": "plunger", "adapter": "adapter", "filter": "filter",
    "coil": "coil", "anchor": "anchor", "clip": "clip", "clamp": "clamp",
    # implants and fixation
    "screw": "screw", "plate": "plate", "rod": "rod", "cage": "cage", "spacer": "spacer",
    "liner": "liner", "insert": "insert", "suture": "suture", "patch": "patch", "graft": "graft",
    # Round 741. **Ten words judged one by one against their own sentences, not by frequency.**
    #
    # Measured 2026-12-10 on 2,500 sidecars: the vocabulary covered 31.5 % of documents. These ten were the
    # highest-frequency candidates whose example sentence shows a real constituent —
    #   `strip` 108 「UTI Test Strips」 · `coating` 91 「Plasma Spray Coating」 · `adhesive` 68 「An adhesive
    #   combines the upper…」 · `chamber` 67 「humidification chamber」 · `mesh` 53 「Surgical mesh」 ·
    #   `cartridge` 32 「reagent cartridge」 · `lancet` 10 「test strip, lancet and lancing device」 ·
    #   `gasket` 1 「Gasket - The gasket maintains…」 — plus two functional modules the question asks about,
    #   `software` 383 and `algorithm` 59.
    #
    # **Four candidates with higher counts were rejected**, and the reason matters: `spring` 1,178 is 「Silver
    # Spring, MD」, the FDA address; `cap` 516 is 「scapula」; `seal` 137 is 「diaphyseal」; `bladder` 34 is
    # anatomy, not device. The first three came from a plain substring count in my measuring script — the
    # module's own matcher is `\b`-anchored at the start and never matched them. **A frequency table is not a
    # judgement; it is a list of words that occur.**
    "strip": "strip", "coating": "coating", "adhesive": "adhesive", "chamber": "chamber",
    "mesh": "mesh", "cartridge": "cartridge", "lancet": "lancet", "gasket": "gasket",
    "software": "software", "algorithm": "algorithm",
}


def _component_re() -> dict[str, re.Pattern[str]]:
    return {term: re.compile(rf"\b{re.escape(term)}", re.I) for term in COMPONENT_TERMS}


_COMPONENT_RE = _component_re()


def components_from_sections(identifier: str, sections: Mapping[str, str]) -> MaterialHistory:
    """Every clause that names a component, with the term that matched and the sentence it came from.

    Same shape as `materials_from_sections` on purpose: the page renders both with the same table, and a
    reader comparing 「材料」 and 「部件」 should not have to learn two layouts.

    What it is not: a bill of materials. See `COMPONENT_TERMS`.
    """
    if not sections:
        return MaterialHistory(available=False, gap="no_sections_to_read")

    order = ("device_description", "principles_of_operation", "technical_description",
             "specifications", "intended_use")
    seen_terms: list[str] = []
    per_term: dict[str, int] = {}
    mentions: list[Mention] = []

    for section in order:
        body = sections.get(section) or ""
        if not body:
            continue
        for sentence in _SENTENCE_SPLIT.split(body):
            clause = sentence.strip()
            if len(clause) < 12:
                continue
            for term in COMPONENT_TERMS:
                if not _COMPONENT_RE[term].search(clause):
                    continue
                if per_term.get(term, 0) >= MAX_PER_TERM:
                    continue
                if term not in seen_terms:
                    seen_terms.append(term)
                per_term[term] = per_term.get(term, 0) + 1
                mentions.append(Mention(term=term, kind="component",
                                        category=COMPONENT_TERMS[term],
                                        section=section, sentence=clause[:MAX_QUOTE]))

    if not mentions:
        return MaterialHistory(available=True, gap="no_component_word_in_summary")
    return MaterialHistory(available=True, mentions=mentions, terms=seen_terms)


__all__ = ["MaterialHistory", "Mention", "MATERIAL_TERMS", "PROCESS_TERMS", "COMPONENT_TERMS",
           "materials_from_sections", "components_from_sections"]
