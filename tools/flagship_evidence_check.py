#!/usr/bin/env python3
"""Evidence gate for the FLAGSHIP-001 machine-readable dossiers under ``docs/data/flagship/``.

Why this exists
---------------
``docs/flagship-001/CONTROL.md`` §8 states the truth rule the whole flagship line rests on:
「所有事实有来源与核验状态；无来源不写成事实」. Until this tool that rule was enforced by reading
alone, and the two product dossiers in ``docs/data/flagship/`` had already drifted apart:

* ``FARAWAVE-01.json`` declares ``schema_version = flagship-001.product.v1`` and carries the
  SCHEMA.md v0.1 top-level sections;
* ``02-MICRA-AV2.json`` declares the *same* ``schema_version`` but omits nine of those sections
  and adds seven of its own (``udi``, ``clinical_evidence_status``, ``postmarket``, ...), so
  "schema v0.1 compliant" was true of one file and quietly false of the other;
* one provenance value, ``system_components[5].source = "S06 S003/S007"``, mixed a **source id**
  (``S06`` = openFDA PMA P230030) with two **PMA supplement numbers** (``S003``/``S007``). A reader
  — or a future agent — cannot tell which is which, and it looks like a citation that resolves.

So this gate does not ask whether a dossier is *complete* (open items are honest and reported as
coverage, not as failure). It asks whether what is written is **resolvable**: every citation that
names a source resolves to a source in that file, every grade carries a grade, and schema drift is
printed instead of assumed away.

What it checks
--------------
FAIL (exit 1)
  F001  a file under the source directory does not parse, or is not a JSON object
  F002  ``schema_version`` missing or not ``flagship-001.<kind>.v1`` for a known kind
        (``product``, ``candidates``, ``portfolio`` or ``schema-audit``), and not a
        ``flagship-002.<kind>.vN`` companion (``media-index``, ``research-package``,
        ``portfolio-index`` or ``real-product-images``; the list is ``COMPANION_KINDS``, and
        the citation probe's own copy of it is asserted equal by a test)
  F003  ``generated_at`` missing or not ISO-8601
  F004  a product dossier has no ``sources`` list, or an entry has no ``id``, or ids repeat
        (a candidates file carries one prose ``source`` line and no id table; it is not
        failed for the section SCHEMA.md v0.1 defines for products only; a portfolio index
        is a roll-up of the ten product dossiers and carries neither sources nor a
        ``product_id``, so the product-only checks are not applied to it; ``SCHEMA-AUDIT.json``
        is the same shape of roll-up - it tabulates which sections each dossier has - and
        declares ``flagship-001.schema-audit.v1``, so it is a known kind rather than an F002
        failure. ``*.media-index.json`` and ``*.research-package-v1.json`` are the flagship-002
        companions each product dossier now ships; ``FLAGSHIP-002.portfolio-index-v1.json`` and
        ``FLAGSHIP-002.real-product-images-v1.json`` are the flagship-002 roll-ups (ten-dossier
        index, official-image registry). All four declare their family in ``schema`` (not
        ``schema_version``) and carry no ``sources`` table, so they are recognised as known
        kinds and the product-only checks do not apply to them - a companion that *does*
        declare ``sources`` still has it validated. Recognition is an explicit list, not a
        wildcard: ``flagship-001.mystery.v1`` is still F002)
  F005  ``product_id`` missing, or duplicated across files
  F006  a provenance value names a source id that does not exist in that file
  F007  a grade value carries no A-E letter and is not one of the stated unrated markers
  F008  a candidates file has no candidates, or a candidate has no id/name/status
  F009  a ``coverage_matrix`` row whose ``status`` starts ``connected_with`` declares no
        ``source_ids`` (a lane that claims a result must name at least one source id)

WARN (reported, never a failure)
  W001  a pure-id provenance value contains a token *shaped unlike* this file's source ids
        (e.g. ``S003`` in a file whose sources are ``S01``..``S25``) - usually a supplement,
        trial or product number that reads like a source id
  W002  the dossier covers N of M SCHEMA.md v0.1 top-level sections (missing names listed)
  W003  top-level keys that SCHEMA.md v0.1 does not define (schema drift)
  W005  a product dossier whose ``sources`` table is cited by **nothing**: 0 citation lists, so
        every citation the gate could resolve is a citation the file does not have. Four of the
        ten live dossiers were in this shape on 2026-12-19 (05-VOLUSON-SIGNATURE-20 4 sources,
        06-INTELLIVUE-MX850 3, 09-HARMONIC-1100 5, 10-MASIMO-ROOT 2 - all with
        ``citation-lists=0``) while the gate printed "0 fail". 「所有事实有来源」 cannot be
        checked on an empty set of citations, so the file has to say so.
  W004  provenance written as prose (``"openFDA UDI"``) - counted, not resolved, and said so.
        Two shapes are *not* counted, because the same object already names resolvable ids:
        ``coverage_matrix[].source`` (SCHEMA.md defines it as a lane label) when the row also
        declares ``source_ids``, and an ``evidence`` narrative field when the same entry has a
        citation list (``sources``/``source_ids``/...). ``source_ids`` themselves are resolved
        like every other citation - a dangling one is still F006.

Deliberately not checked: whether a cited fact is *true*. This is a structural gate; the A/B/C/D/E
evidence grades and the ``unknowns``/``open_items`` lists are what say how much is believed.

Usage:
    python tools/flagship_evidence_check.py
    python tools/flagship_evidence_check.py --json
    python tools/flagship_evidence_check.py --dir docs/data/flagship

Exit codes: 0 no FAIL, 1 any FAIL, 2 usage/configuration (no directory, or no JSON file in it).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs" / "data" / "flagship"

SCHEMA_VERSION_RE = re.compile(r"\Aflagship-001\.(product|candidates|portfolio|schema-audit)\.v[0-9]+\Z")
#: The flagship-002 documents (merged 2026-12-19 with the frontend research packages and the
#: portfolio/image registries) put their family in ``schema`` instead of ``schema_version``:
#: ``flagship-002.media-index.v1``, ``flagship-002.research-package.v1``,
#: ``flagship-002.portfolio-index.v1`` and ``flagship-002.real-product-images.v1``. They are
#: not flagship-001 product dossiers, so before the first list they failed F002 as "unknown" on
#: every run (8 files, 2026-12-19). ``portfolio-index`` and ``real-product-images`` (added by
#: FLAGSHIP-002 rounds 10-14) were missing from that first list and left the live gate at
#: "35 file(s), 2 fail" (exit 1) and four tests in ``tests/test_flagship_evidence_check.py``
#: red; measured 2026-12-19 on the real directory: 2 fail -> 0 fail, 11 red -> 7 red across the
#: six flagship test files (the 7 that remain are ``tests/test_flagship_engine.py``'s missing
#: seed directory, not this list, plus one in ``test_flagship_citation_probe.py`` which carried
#: its own copy of this list and is fixed beside it, guarded by a drift test).
#: Explicit kinds, not a wildcard.
#: The tuple is the single source: ``tests/test_flagship_citation_probe.py`` asserts that its
#: own copy of the kind list equals this one, because a second copy is what drifted last time.
COMPANION_KINDS = ("media-index", "research-package", "portfolio-index", "real-product-images")
COMPANION_SCHEMA_RE = re.compile(
    r"\Aflagship-002\.(%s)\.v[0-9]+\Z" % "|".join(COMPANION_KINDS)
)
#: Flagship auxiliary cross-product data (paper associations, patent-paper links) use the
#: MedRadar family prefix and are not product dossiers; recognise them explicitly rather
#: than treating them as unknown schemas. They must still carry generated_at.
AUX_KINDS = ("paper-associations", "patent-paper-links")
AUX_SCHEMA_RE = re.compile(r"\Amedradar\.flagship\.(%s)\.v[0-9]+\Z" % "|".join(AUX_KINDS))

#: Provenance-bearing keys. A citation written under one of these must resolve (when it is shaped
#: like an id); anything else is prose and is counted rather than judged.
PROVENANCE_KEYS = frozenset(
    {"source", "sources", "source_id", "source_ids", "spec_sources", "evidence", "basis", "provenance"}
)

#: Grade-bearing keys whose value must name at least one evidence grade.
GRADE_KEYS = frozenset({"grade", "evidence_grade"})

GRADE_LETTER_RE = re.compile(r"\b[A-E]\b")
#: Values that honestly say "there is no grade yet" instead of carrying one.
UNRATED_MARKERS = frozenset({"pending", "unknown", "unrated", "n/a", "na", "tbd", "—", "-", ""})

#: A value that is *only* ids (``S05``, ``S03/S05/S07``, ``S06 S003/S007``). Prose containing an
#: id-shaped word is not parsed as a citation list - see W004.
ID_LIST_RE = re.compile(r"\A[A-Za-z]{1,3}[0-9]{1,3}(?:[/,; ]+[A-Za-z]{1,3}[0-9]{1,3})*\Z")
ID_TOKEN_RE = re.compile(r"([A-Za-z]{1,3})([0-9]{1,3})")

#: SCHEMA.md v0.1 top-level sections, in its own order (``schema_version`` comes from the header
#: line of that document, not from the field table).
SCHEMA_V1_FIELDS: tuple[str, ...] = (
    "schema_version",
    "product_id",
    "generated_at",
    "title_zh",
    "title_en",
    "identity",
    "indications",
    "system_components",
    "specifications",
    "components_materials",
    "technology_principle",
    "workflow",
    "generation_evolution",
    "patent_candidates",
    "literature",
    "clinical_trials",
    "regulatory",
    "premarket_verification",
    "postmarket_maude",
    "recalls",
    "commercial",
    "competitors",
    "china_implications",
    "unknowns",
    "conflicts",
    "source_origin",
    "sources",
    "coverage_matrix",
)

CANDIDATE_REQUIRED = ("id", "name", "status")


class Report:
    """Failures and warnings for one file, plus the counters the summary prints."""

    def __init__(self, path: Path, rel: str, kind: str, product_id: str) -> None:
        self.path = path
        self.rel = rel
        self.kind = kind
        self.product_id = product_id
        self.fails: list[tuple[str, str]] = []
        self.warns: list[tuple[str, str]] = []
        self.counts: dict[str, Any] = {}

    def fail(self, code: str, message: str) -> None:
        self.fails.append((code, message))

    def warn(self, code: str, message: str) -> None:
        self.warns.append((code, message))

    def as_dict(self) -> dict[str, Any]:
        return {
            "file": self.rel,
            "kind": self.kind,
            "product_id": self.product_id,
            "counts": self.counts,
            "fails": [{"code": c, "message": m} for c, m in self.fails],
            "warns": [{"code": c, "message": m} for c, m in self.warns],
        }


def _walk(node: Any, path: str = "") -> Iterator[tuple[str, str, str, Any]]:
    """Yield (path, key, value) for every mapping entry, depth-first."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield path, str(key), f"{path}.{key}", value
            yield from _walk(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _walk(value, f"{path}[{index}]")


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [v for v in value if isinstance(v, str)]
    return []


def _id_shapes(ids: Iterable[str]) -> set[tuple[str, int]]:
    """The (letter-prefix, digit-count) shapes this file's source ids actually use."""
    shapes: set[tuple[str, int]] = set()
    for raw in ids:
        match = ID_TOKEN_RE.fullmatch(raw.strip())
        if match:
            shapes.add((match.group(1).upper(), len(match.group(2))))
    return shapes


def _shaped_like(token: str, shapes: set[tuple[str, int]]) -> bool:
    match = ID_TOKEN_RE.fullmatch(token.strip())
    if not match:
        return False
    return (match.group(1).upper(), len(match.group(2))) in shapes


def check_file(
    path: Path, rel: str, *, known_ids: dict[str, str] | None = None
) -> tuple[Report | None, str]:
    """Validate one dossier. Returns (report, error) - report is None when the file cannot be read."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        report = Report(path, rel, "unknown", "")
        report.fail("F001", f"not readable JSON: {type(exc).__name__}: {exc}")
        return report, f"{type(exc).__name__}: {exc}"
    if not isinstance(doc, dict):
        report = Report(path, rel, "unknown", "")
        report.fail("F001", f"top level is {type(doc).__name__}, not an object")
        return report, "top level is not an object"

    version = doc.get("schema_version")
    kind = "unknown"
    if isinstance(version, str):
        match = SCHEMA_VERSION_RE.match(version)
        if match:
            kind = match.group(1)
    if kind == "unknown":
        schema = doc.get("schema")
        if isinstance(schema, str):
            companion = COMPANION_SCHEMA_RE.match(schema)
            if companion:
                kind = companion.group(1)
                version = schema
            else:
                auxiliary = AUX_SCHEMA_RE.match(schema)
                if auxiliary:
                    kind = auxiliary.group(1)
                    version = schema
    product_id = doc.get("product_id") if isinstance(doc.get("product_id"), str) else ""
    report = Report(path, rel, kind, product_id)

    # ---- F002 schema_version -------------------------------------------------------------
    if kind == "unknown":
        report.fail(
            "F002",
            f"schema_version={version!r} is not "
            f"flagship-001.<product|candidates|portfolio|schema-audit>.vN "
            f"(nor a flagship-002 companion: schema=flagship-002.<{'|'.join(COMPANION_KINDS)}>.vN)",
        )

    # ---- F003 generated_at ---------------------------------------------------------------
    generated = doc.get("generated_at")
    if not isinstance(generated, str):
        report.fail("F003", f"generated_at missing or not a string ({generated!r})")
    else:
        try:
            dt.datetime.fromisoformat(generated.replace("Z", "+00:00"))
        except ValueError:
            report.fail("F003", f"generated_at={generated!r} is not ISO-8601")

    # ---- F004 sources --------------------------------------------------------------------
    # ``sources`` is a v0.1 **product** section (SCHEMA.md field table). The candidates screen
    # states the queries it ran in a single prose ``source`` line and has no per-row id table,
    # so failing it for a missing ``sources`` list would enforce a rule the schema never made.
    # When a candidates file *does* declare ``sources``, it is validated like a product one.
    sources = doc.get("sources")
    if sources is None and kind != "product":
        sources = []
    elif not isinstance(sources, list):
        report.fail("F004", f"sources is {type(sources).__name__}, expected a list")
        sources = []
    ids: list[str] = []
    for index, entry in enumerate(sources):
        if not isinstance(entry, dict):
            report.fail("F004", f"sources[{index}] is not an object")
            continue
        raw = entry.get("id")
        if not isinstance(raw, str) or not raw.strip():
            report.fail("F004", f"sources[{index}] has no id")
            continue
        ids.append(raw.strip())
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        report.fail("F004", f"duplicate source ids: {', '.join(duplicates)}")
    id_set = set(ids)
    shapes = _id_shapes(id_set)

    # ---- F005 product_id -----------------------------------------------------------------
    if kind == "product" and not product_id:
        report.fail("F005", "product_id missing or not a string")

    # Set the counters on the report *before* the helpers run: they add ``grades``,
    # ``schema_sections`` and ``candidates`` to ``report.counts``, and a later
    # ``report.counts = {...}`` assignment silently threw those three away (measured
    # 2026-12-19: the summary printed ``sources=13`` and no ``graded=``/``schema=``, so
    # the numbers existed only inside the warning text).
    report.counts = {"sources": len(sources)}
    if kind == "product":
        report.counts["provenance"] = _check_provenance(doc, report, id_set, shapes, known_ids or {})
        # ``id_lists`` is the number of provenance values the gate actually resolved as a
        # citation. Zero of them means the ``sources`` table is provenance in appearance only -
        # that is not a dangling citation (so not a FAIL) but it is the difference between a
        # dossier whose facts are cited and one whose facts merely sit next to a source list.
        if not report.counts["provenance"]["id_lists"]:
            report.warn(
                "W005",
                f"sources={len(sources)} but no provenance field cites any id (0 citation lists): "
                f"the source table resolves nothing",
            )
        _check_grades(doc, report)
        _check_coverage(doc, report)
    elif kind == "candidates":
        _check_candidates(doc, report)
    return report, ""


def _check_provenance(
    doc: dict[str, Any],
    report: Report,
    id_set: set[str],
    shapes: set[tuple[str, int]],
    known_ids: dict[str, str],
) -> dict[str, int]:
    """Resolve citation-shaped provenance values against this file's own source ids.

    A prose value is counted as unresolved (W004) unless its own object already carries a
    citation that resolves, or - for ``coverage_matrix`` rows - the row declares ``source_ids``:

    * ``coverage_matrix[].source`` is a *lane label* under SCHEMA.md v0.1 (e.g. "openFDA UDI");
      the ids that back the lane live in ``source_ids``. When the row declares ``source_ids`` the
      label is not a dangling citation; the ids themselves are resolved (dangling -> F006) and a
      ``connected_with*`` lane with no ids is F009 (see ``_check_coverage``).
    * an ``evidence`` field (SCHEMA.md defines it as narrative for ``premarket_verification`` and
      as an id list for ``generation_evolution``) is counted only when its entry has no resolving
      citation of its own.
    """
    counters = {"id_lists": 0, "files": 0, "blank": 0}
    entries: list[tuple[str, str, str]] = []  # (parent, key, where) for prose values
    resolved_parents: set[str] = set()
    declared_ids: set[str] = set()
    for parent, key, where, value in _walk(doc):
        if key == "source_ids":
            # An empty or blank list names nothing, so it must not silence the lane-label prose
            # (an empty list on a connected lane is F009; on a non-connected lane it is still W004).
            if isinstance(value, list) and any(isinstance(v, str) and v.strip() for v in value):
                declared_ids.add(parent)
        if key not in PROVENANCE_KEYS:
            continue
        # ``sources`` is the source table itself, not a citation; skip the array of objects.
        if key == "sources" and isinstance(value, list) and any(isinstance(v, dict) for v in value):
            continue
        for text in _strings(value):
            stripped = text.strip()
            if stripped in UNRATED_MARKERS or stripped.lower() in UNRATED_MARKERS:
                counters["blank"] += 1
                continue
            if not ID_LIST_RE.match(stripped):
                entries.append((parent, key, where))
                continue
            counters["id_lists"] += 1
            resolved_parents.add(parent)
            for token in re.split(r"[/,; ]+", stripped):
                if not token:
                    continue
                if token in id_set:
                    continue
                if _shaped_like(token, shapes):
                    elsewhere = known_ids.get(token)
                    hint = f" (that id exists in {elsewhere})" if elsewhere else ""
                    report.fail(
                        "F006",
                        f"{where}: citation {token!r} is shaped like a source id but is not in this "
                        f"file's sources {sorted(id_set)[:3]}..{hint}",
                    )
                else:
                    report.warn(
                        "W001",
                        f"{where}: token {token!r} in a citation list is not shaped like this file's "
                        f"source ids (e.g. {sorted(id_set)[:1]}); if it is a supplement/trial/product "
                        f"number it reads like a source id - move it to prose or a note field",
                    )
    prose_fields: set[str] = set()
    for parent, key, where in entries:
        if key == "source" and parent in declared_ids:
            continue  # coverage lane label backed by source_ids
        if key == "evidence" and parent in resolved_parents:
            continue  # narrative evidence whose entry cites resolvable ids
        prose_fields.add(where)
    counters["files"] = len(prose_fields)
    if prose_fields:
        report.warn(
            "W004",
            f"{len(prose_fields)} provenance field(s) are prose, not ids, and were not resolved"
            + f" (e.g. {sorted(prose_fields)[0]})",
        )
    return counters


def _check_grades(doc: dict[str, Any], report: Report) -> None:
    graded = 0
    unrated = 0
    for _parent, key, where, value in _walk(doc):
        if key not in GRADE_KEYS:
            continue
        texts = _strings(value)
        if not texts:
            report.fail("F007", f"{where}: grade is {type(value).__name__}, expected a string")
            continue
        text = " ".join(texts).strip()
        if text.lower() in UNRATED_MARKERS:
            unrated += 1
            continue
        if not GRADE_LETTER_RE.search(text):
            report.fail(
                "F007",
                f"{where}: grade {text!r} carries no A-E letter and is not one of "
                f"{sorted(m for m in UNRATED_MARKERS if m)}",
            )
            continue
        graded += 1
    report.counts["grades"] = {"graded": graded, "unrated": unrated}


def _check_coverage(doc: dict[str, Any], report: Report) -> None:
    matrix = doc.get("coverage_matrix")
    if isinstance(matrix, list):
        for index, row in enumerate(matrix):
            if not isinstance(row, dict):
                continue
            status = row.get("status")
            if not isinstance(status, str) or not status.strip().lower().startswith("connected_with"):
                continue
            ids = row.get("source_ids")
            named = [i for i in ids if isinstance(i, str) and i.strip()] if isinstance(ids, list) else []
            if not named:
                report.fail(
                    "F009",
                    f".coverage_matrix[{index}] status {status!r} claims a connected result but "
                    f"declares no source_ids; the lane label alone cannot be resolved",
                )
    present = [f for f in SCHEMA_V1_FIELDS if f in doc]
    missing = [f for f in SCHEMA_V1_FIELDS if f not in doc]
    extra = sorted(k for k in doc if k not in SCHEMA_V1_FIELDS)
    report.counts["schema_sections"] = {
        "present": len(present),
        "total": len(SCHEMA_V1_FIELDS),
        "missing": missing,
        "extra": extra,
    }
    report.warn(
        "W002",
        f"schema coverage {len(present)}/{len(SCHEMA_V1_FIELDS)} sections"
        + (f"; missing: {', '.join(missing)}" if missing else ""),
    )
    if extra:
        report.warn("W003", f"top-level keys not in SCHEMA.md v0.1: {', '.join(extra)}")


def _check_candidates(doc: dict[str, Any], report: Report) -> None:
    candidates = doc.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        report.fail("F008", "candidates missing, not a list, or empty")
        return
    seen: list[str] = []
    for index, entry in enumerate(candidates):
        if not isinstance(entry, dict):
            report.fail("F008", f"candidates[{index}] is not an object")
            continue
        for field in CANDIDATE_REQUIRED:
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                report.fail("F008", f"candidates[{index}] has no {field}")
        ident = entry.get("id")
        if isinstance(ident, str) and ident.strip():
            seen.append(ident.strip())
    duplicated = sorted({i for i in seen if seen.count(i) > 1})
    if duplicated:
        report.fail("F008", f"duplicate candidate ids: {', '.join(duplicated)}")
    report.counts["candidates"] = len(candidates)


def run(directory: Path) -> tuple[list[Report], int]:
    files = sorted(directory.glob("*.json"))
    if not files:
        return [], 2
    # First pass: every source id in every file, so a dangling citation can say where the id
    # it probably meant actually lives.
    known: dict[str, str] = {}
    for path in files:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict) and isinstance(doc.get("sources"), list):
            for entry in doc["sources"]:
                if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                    known.setdefault(entry["id"].strip(), path.name)
    reports: list[Report] = []
    for path in files:
        rel = str(path.relative_to(ROOT)) if ROOT in path.parents else path.name
        report, _error = check_file(path, rel, known_ids=known)
        if report is not None:
            reports.append(report)
    product_ids: dict[str, list[str]] = {}
    for report in reports:
        if report.kind == "product" and report.product_id:
            product_ids.setdefault(report.product_id, []).append(report.rel)
    for product_id, where in product_ids.items():
        if len(where) > 1:
            for report in reports:
                if report.rel in where:
                    report.fail("F005", f"product_id {product_id!r} is declared by {len(where)} files: {where}")
    return reports, 0


def render_text(reports: list[Report]) -> str:
    lines: list[str] = []
    for report in reports:
        counted = report.counts
        lines.append(f"{report.rel}  kind={report.kind}  product_id={report.product_id or '-'}")
        parts = [f"sources={counted.get('sources', 0)}"]
        prov = counted.get("provenance")
        if isinstance(prov, dict):
            parts.append(f"citation-lists={prov['id_lists']}")
            parts.append(f"prose-provenance={prov['files']}")
            parts.append(f"blank={prov['blank']}")
        grades = counted.get("grades")
        if isinstance(grades, dict):
            parts.append(f"graded={grades['graded']}")
            parts.append(f"unrated={grades['unrated']}")
        sections = counted.get("schema_sections")
        if isinstance(sections, dict):
            parts.append(f"schema={sections['present']}/{sections['total']}")
        if "candidates" in counted:
            parts.append(f"candidates={counted['candidates']}")
        lines.append("  " + "  ".join(parts))
        for code, message in report.fails:
            lines.append(f"  FAIL {code} {message}")
        for code, message in report.warns:
            lines.append(f"  warn {code} {message}")
    total_fails = sum(len(r.fails) for r in reports)
    total_warns = sum(len(r.warns) for r in reports)
    lines.append(f"{len(reports)} file(s), {total_fails} fail, {total_warns} warn")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="flagship_evidence_check.py",
        description="Evidence/citation gate for docs/data/flagship/*.json",
    )
    parser.add_argument("--dir", default=str(DEFAULT_DIR), help="dossier directory (default: docs/data/flagship)")
    parser.add_argument("--json", action="store_true", help="emit the report as JSON")
    args = parser.parse_args(argv)

    directory = Path(args.dir).resolve()
    if not directory.is_dir():
        print(f"not a directory: {directory}", file=sys.stderr)
        return 2
    reports, code = run(directory)
    if code == 2:
        print(f"no JSON dossier in {directory}", file=sys.stderr)
        return 2
    if args.json:
        payload = {
            "directory": str(directory),
            "files": [r.as_dict() for r in reports],
            "fails": sum(len(r.fails) for r in reports),
            "warns": sum(len(r.warns) for r in reports),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print(render_text(reports))
    return 1 if any(r.fails for r in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
