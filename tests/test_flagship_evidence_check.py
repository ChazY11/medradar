r"""FLAGSHIP-001 evidence gate: every citation that names a source must resolve.

`docs/flagship-001/CONTROL.md` §8 states the rule the flagship dossiers rest on: 「所有事实有来源与
核验状态；无来源不写成事实」. `tools/flagship_evidence_check.py` turns that sentence into a check that
runs in one second on every JSON file under `docs/data/flagship/` (3 when the gate was written,
11 on 2026-12-19 - the output below is the first run, kept as the record of what it said then):

    $ python tools/flagship_evidence_check.py
    docs/data/flagship/02-MICRA-AV2.json   sources=13 … graded=21  schema=10/28
      warn W004 6 provenance field(s) are prose, not ids, and were not resolved
      warn W002 … missing: indications, system_components, …
      warn W003 … not in SCHEMA.md v0.1: clinical_evidence_status, postmarket, udi, …
    docs/data/flagship/FARAWAVE-01.json    sources=25 … graded=64  schema=28/28
      warn W004 8 provenance field(s) are prose, not ids, and were not resolved
    docs/data/flagship/candidates-02-10.json  kind=candidates  sources=0  candidates=9
    3 file(s), 0 fail, 5 warn                              exit 0

The first run of the gate reported 7 warns, because FARAWAVE's NAV component cited
`"S06 S003/S007"` - a source id mixed with two PMA supplement numbers. That citation was **fixed
in the data, not in the gate** (2026-12-19): `source` is now `S06` and the supplement numbers live
in the component's `role` prose, where they are evidence rather than a dangling citation. The
W001 rule itself is unchanged and still pinned by a synthetic file below, so fixing the data did
not buy silence for the next mis-shaped citation.

Two numbers in that output were wrong when the tool first ran (both fixed here, both measured):

* `candidates=9`, `graded=21`, `schema=10/28` were **absent**: `check_file` set the helpers'
  counters on `report.counts` and then overwrote the dict with `report.counts = counts`, so only
  the warning text carried the numbers. A summary that drops its own counters is the kind of
  quiet lie the gate exists to catch.
* `candidates-02-10.json` failed `F004` for having no `sources` list — but `sources` is a
  SCHEMA.md v0.1 **product** section, and the candidates screen states its queries in one prose
  `source` line. The rule was applied to a file the schema never required it of. A candidates
  file that *does* declare `sources` is still validated.

A third gap was found the same day: eight ``connected_with*`` coverage rows (3 Micra, 5 Farawave)
claimed a connected result and named **no** source ids - the lane label (``"openFDA UDI"``) was
prose and the row resolved nothing. Those rows now carry ``source_ids`` read off their own
``result`` line, the gate fails such a row as **F009**, and a lane label that a row backs with
``source_ids`` is no longer counted as unresolved prose (W004). The same exemption applies to an
``evidence`` narrative beside its own citation list. ``source_ids`` values are still resolved:
a dangling id inside one is **F006**.

A fourth gap was found once the directory grew to eleven files (**W005**): four product dossiers
(05-VOLUSON-SIGNATURE-20 4 sources, 06-INTELLIVUE-MX850 3, 09-HARMONIC-1100 5, 10-MASIMO-ROOT 2)
carried a well-formed ``sources`` table that **no field in the file cites** - ``citation-lists=0``
- and the gate still printed "0 fail". Every id in those tables resolves, so nothing is dangling;
what is missing is the citation itself, and 「所有事实有来源」 cannot be checked on an empty set.
W005 says so per file without failing them, because the sources are real and the fix is to cite
them, not to delete them. 2026-12-19 measured: **4 of 11** files, **14** sources in those tables.

A fifth gap was found the same evening, when the flagship-002 frontend companions merged (four
``*.media-index.json`` and four ``*.research-package-v1.json`` files, #1463–#1469): they declare
their family in ``schema`` (``flagship-002.media-index.v1`` / ``flagship-002.research-package.v1``)
rather than ``schema_version``, and the gate's F002 list only knew the four flagship-001 kinds. The
live run printed **8 fail** on a directory that should not have a single one. The fix recognises the
two companion families by an explicit ``schema`` pattern - not a wildcard - so
``flagship-002.mystery.v1`` is still F002, and the shared header checks (F003) plus a ``sources``
table (when a companion declares one) are still validated. 2026-12-19 measured: **21 file(s), 0 fail**
after, **21 file(s), 8 fail** before.

The tests below pin both the live dossiers and the fail/warn boundaries with synthetic files, so a
future edit to the gate cannot pass by declaring everything a warning.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "flagship_evidence_check.py"
LIVE = ROOT / "docs" / "data" / "flagship"


def _run(*args: str) -> tuple[int, str]:
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL), *args],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    return result.returncode, (result.stdout or "") + (result.stderr or "")


def _run_json(directory: Path) -> tuple[int, dict]:
    code, out = _run("--dir", str(directory), "--json")
    return code, json.loads(out)


def _product(**overrides):
    doc = {
        "schema_version": "flagship-001.product.v1",
        "product_id": "FLAGSHIP-001-99",
        "generated_at": "2026-12-19T00:00:00Z",
        "title_zh": "测试产品",
        "title_en": "Test product",
        "identity": {"manufacturer": "Example", "source": "S01"},
        "sources": [
            {
                "id": "S01",
                "title": "openFDA PMA",
                "url": "https://api.fda.gov/device/pma.json",
                "publisher": "FDA",
                "type": "pma_registry",
                "evidence_grade": "A",
            }
        ],
    }
    doc.update(overrides)
    return doc


def _write(directory: Path, name: str, doc) -> Path:
    path = directory / name
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _live_files() -> list[Path]:
    """The live dossiers, read off disk: the directory grows every round (3 files when the gate
    was written, 11 on 2026-12-19), so no test may freeze its length."""
    return sorted(LIVE.glob("*.json"))


def _graded_counts(path: Path) -> tuple[int, int]:
    """Count graded / unrated grade strings in a dossier without importing the tool.

    The live graded counter is *derived* rather than pinned: every merge that adds a graded
    citation moves it (64 -> 65 on #1443, -> 67 on #1444), and a frozen number goes red for a
    reason that says nothing about the gate. The expected value is read off the file here with
    an independent walk, so a tool that silently stops counting still fails this test.
    """
    markers = {"pending", "unknown", "unrated", "n/a", "na", "tbd", "—", "-", ""}
    letter = re.compile(r"\b[A-E]\b")
    graded = unrated = 0

    def walk(node) -> None:
        nonlocal graded, unrated
        if isinstance(node, dict):
            for key, value in node.items():
                if key in {"grade", "evidence_grade"} and isinstance(value, str):
                    text = value.strip()
                    if text.lower() in markers:
                        unrated += 1
                    elif letter.search(text):
                        graded += 1
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(json.loads(path.read_text(encoding="utf-8")))
    return graded, unrated


# --------------------------------------------------------------------------- live dossiers


def test_the_live_dossiers_pass_the_gate_with_the_real_counters():
    code, out = _run()
    assert code == 0, out
    live = _live_files()
    assert live, f"no dossier under {LIVE} - the gate would be checking an empty directory"
    # The count is derived, not frozen: the frozen "3 file(s)" said nothing about the gate and
    # went red the moment the eight new dossiers merged (2026-12-19, 3 -> 11 files).
    assert f"{len(live)} file(s), 0 fail" in out, out.splitlines()[-1]
    for path in live:
        assert str(path.relative_to(ROOT)) in out, path
    # The counters that check_file used to throw away, *derived* rather than frozen for the same
    # reason: MICRA's graded count was 21 when this line was written and 36 by the end of
    # 2026-12-19 (schema 10/28 -> 13/28), so the frozen literal went red because a dossier got
    # better, not because the gate broke. Every product line must still carry both counters.
    assert "schema=28/28" in out
    graded, unrated = _graded_counts(LIVE / "FARAWAVE-01.json")
    assert graded > 0, "FARAWAVE has graded citations; a zero counter means the walk broke"
    assert f"graded={graded}  unrated={unrated}" in out, out
    graded, unrated = _graded_counts(LIVE / "02-MICRA-AV2.json")
    assert graded > 0, "MICRA has graded citations; a zero counter means the walk broke"
    assert f"graded={graded}  unrated={unrated}" in out, out
    lines = out.splitlines()
    product_rows = [
        lines[i] + "\n" + lines[i + 1]
        for i, line in enumerate(lines[:-1])
        if line.replace("\\", "/").startswith("docs/data/flagship/") and "kind=product" in line
    ]
    assert len(product_rows) >= 10, out
    for row in product_rows:
        assert "graded=" in row and re.search(r"schema=\d+/28", row), row
    assert "candidates=9" in out
    # The rolled-up index merged from main is a known kind, not an F002 failure.
    assert "PORTFOLIO.json  kind=portfolio" in out, out
    # SCHEMA-AUDIT.json (#1450) is the other roll-up: it tabulates section presence and
    # declares flagship-001.schema-audit.v1. Before it was a known kind the live gate printed
    # "13 file(s), 1 fail" and this test went red (2026-12-19).
    assert "SCHEMA-AUDIT.json  kind=schema-audit" in out, out


def test_the_live_report_names_micras_gaps_and_no_miscoded_citation():
    """Micra's missing sections and drift are still warns; no live citation is mis-shaped.

    The second half is a ratchet. When the gate was written the live report carried
    ``W001 .system_components[5].source: token 'S003'`` and ``'S007'`` because FARAWAVE's NAV
    component cited ``"S06 S003/S007"``. That data was fixed the same day, so the live dossiers
    must report **no** W001 token warning - the rule itself is still pinned by
    ``test_a_supplement_number_in_a_citation_list_warns_W001_and_does_not_fail``.
    """
    code, out = _run()
    assert code == 0
    assert "W001" not in out, out
    assert "W002 schema coverage 10/28 sections" in out
    assert "W003 top-level keys not in SCHEMA.md v0.1: clinical_evidence_status" in out


def test_the_farawave_nav_component_cites_a_resolvable_id_and_keeps_the_supplement_numbers():
    """The fix moved the PMA supplement numbers to prose - it did not delete them."""
    doc = json.loads((LIVE / "FARAWAVE-01.json").read_text(encoding="utf-8"))
    nav = [c for c in doc["system_components"] if "NAV" in str(c.get("component", ""))]
    assert len(nav) == 1, nav
    assert nav[0]["source"] == "S06", nav[0]
    assert "S06" in {s["id"] for s in doc["sources"]}, "the cited id must resolve in this file"
    # the two supplement numbers are evidence: they must still be recorded, in prose
    assert "S003" in nav[0]["role"] and "S007" in nav[0]["role"], nav[0]["role"]
    assert {"S003", "S007"} <= {s["s"] for s in doc["regulatory"]["key_supplements"]}


# --------------------------------------------------------------------------- F00x failures


def test_a_product_dossier_without_sources_fails_F004(tmp_path):
    doc = _product()
    del doc["sources"]
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F004" in out and "sources is NoneType" in out


def test_a_candidates_file_is_not_failed_for_having_no_source_id_table(tmp_path):
    doc = {
        "schema_version": "flagship-001.candidates.v1",
        "generated_at": "2026-12-19T07:40:00Z",
        "source": "openFDA PMA/510(k) queries",
        "candidates": [{"id": "02", "name": "Example", "status": "regulatory_anchor_locked"}],
    }
    _write(tmp_path, "c.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 0, out
    assert "FAIL" not in out
    assert "candidates=1" in out


def test_a_portfolio_index_is_a_known_kind_and_not_failed_for_product_sections(tmp_path):
    """docs/data/flagship/PORTFOLIO.json declares flagship-001.portfolio.v1 and rolls up the
    ten product dossiers: it has rows, not sources or a product_id (merged from #1440)."""
    doc = {
        "schema_version": "flagship-001.portfolio.v1",
        "generated_at": "2026-12-19T10:15:00Z",
        "count": 1,
        "rows": [{"id": "FLAGSHIP-001-01", "file": "FARAWAVE-01", "title_zh": "示例"}],
    }
    _write(tmp_path, "PORTFOLIO.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 0, out
    assert "FAIL" not in out
    assert "kind=portfolio" in out


def test_a_schema_audit_rollup_is_a_known_kind_and_not_failed_for_product_sections(tmp_path):
    """docs/data/flagship/SCHEMA-AUDIT.json (merged from #1450) declares
    ``flagship-001.schema-audit.v1``; like PORTFOLIO.json it is a roll-up over the ten dossiers
    and carries neither ``sources`` nor ``product_id``."""
    doc = {
        "schema_version": "flagship-001.schema-audit.v1",
        "generated_at": "2026-12-19T10:35:00Z",
        "dimensions": ["identity", "indications"],
        "products": [{"file": "FARAWAVE-01", "product_id": "FLAGSHIP-001-01"}],
    }
    _write(tmp_path, "SCHEMA-AUDIT.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 0, out
    assert "FAIL" not in out
    assert "kind=schema-audit" in out


def test_a_schema_audit_rollup_still_has_to_carry_an_iso_generated_at(tmp_path):
    """Recognising the kind must not switch off the header checks it shares with every file."""
    doc = {
        "schema_version": "flagship-001.schema-audit.v1",
        "generated_at": "yesterday",
        "dimensions": ["identity"],
        "products": [],
    }
    _write(tmp_path, "SCHEMA-AUDIT.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F003" in out


def test_a_flagship_002_media_index_is_a_known_kind(tmp_path):
    """``*.media-index.json`` (merged 2026-12-19) declares its family in ``schema``, not
    ``schema_version``, and carries no product ``sources`` table. Before the companion pattern
    existed the live gate printed "21 file(s), 8 fail" on these files (F002)."""
    doc = {
        "schema": "flagship-002.media-index.v1",
        "product_id": "FLAGSHIP-001-06",
        "generated_at": "2026-12-19T12:45:00Z",
        "rules": ["no third-party images copied into repository"],
        "assets": [],
    }
    _write(tmp_path, "06-INTELLIVUE-MX850.media-index.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 0, out
    assert "kind=media-index" in out
    assert "FAIL" not in out


def test_a_flagship_002_research_package_is_a_known_kind(tmp_path):
    """``*.research-package-v1.json`` is the other flagship-002 companion family."""
    doc = {
        "schema": "flagship-002.research-package.v1",
        "contract_compatibility": {"contract_version": "flagship-001.contract.v1"},
        "product_id": "FLAGSHIP-001-06",
        "generated_at": "2026-12-19T12:45:00Z",
    }
    _write(tmp_path, "06-INTELLIVUE-MX850.research-package-v1.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 0, out
    assert "kind=research-package" in out
    assert "FAIL" not in out


def test_an_unknown_flagship_002_companion_kind_still_fails_F002(tmp_path):
    """Recognition is an explicit list, not a wildcard: ``flagship-002.<anything>.v1`` fails."""
    doc = {"schema": "flagship-002.mystery.v1", "generated_at": "2026-12-19T12:45:00Z"}
    _write(tmp_path, "x.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F002" in out


def test_a_flagship_002_companion_still_has_to_carry_an_iso_generated_at(tmp_path):
    """Recognising the companion family must not switch off the shared header checks."""
    doc = {
        "schema": "flagship-002.research-package.v1",
        "product_id": "FLAGSHIP-001-06",
        "generated_at": "yesterday",
    }
    _write(tmp_path, "06.research-package-v1.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F003" in out


def test_a_flagship_002_companion_that_declares_sources_still_has_them_validated(tmp_path):
    """The companions carry no ``sources`` table; if one declares it, F004 still applies."""
    doc = {
        "schema": "flagship-002.media-index.v1",
        "product_id": "FLAGSHIP-001-06",
        "generated_at": "2026-12-19T12:45:00Z",
        "sources": [{"id": "S01"}, {"id": "S01"}],
    }
    _write(tmp_path, "06.media-index.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F004 duplicate source ids: S01" in out


def test_the_live_flagship_002_companions_are_recognised_and_do_not_fail():
    """Ratchet on the real files: every live companion is reported by its own kind, none F002.

    The count is derived from disk, not frozen, because the directory grows every round.
    """
    companions = []
    for path in _live_files():
        doc = json.loads(path.read_text(encoding="utf-8"))
        schema = doc.get("schema")
        if isinstance(schema, str) and schema.startswith("flagship-002."):
            kind = schema.rsplit(".v", 1)[0].split(".", 1)[1]
            companions.append((path, kind))
    assert len(companions) >= 8, companions  # 4 media-index + 4 research-package, 2026-12-19
    code, out = _run()
    assert code == 0, out
    for path, kind in companions:
        rel = str(path.relative_to(ROOT))
        assert f"{rel}  kind={kind}" in out, (rel, kind)
    assert "FAIL F002" not in out, out


def test_an_unknown_schema_version_kind_still_fails_F002(tmp_path):
    doc = {"schema_version": "flagship-001.portfolio.v1", "generated_at": "2026-12-19T10:15:00Z"}
    doc["schema_version"] = "flagship-001.mystery.v1"
    _write(tmp_path, "x.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F002" in out


def test_a_candidates_file_that_declares_sources_still_has_them_validated(tmp_path):
    doc = {
        "schema_version": "flagship-001.candidates.v1",
        "generated_at": "2026-12-19T07:40:00Z",
        "sources": [{"id": "S01"}, {"id": "S01"}],
        "candidates": [{"id": "02", "name": "Example", "status": "regulatory_anchor_locked"}],
    }
    _write(tmp_path, "c.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F004 duplicate source ids: S01" in out


def test_a_candidate_without_id_name_or_status_fails_F008(tmp_path):
    doc = {
        "schema_version": "flagship-001.candidates.v1",
        "generated_at": "2026-12-19T07:40:00Z",
        "candidates": [
            {"id": "02", "name": "Example", "status": "locked"},
            {"id": "03", "name": "No status"},
        ],
    }
    _write(tmp_path, "c.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F008 candidates[1] has no status" in out


def test_a_citation_shaped_like_a_source_id_but_absent_fails_F006(tmp_path):
    doc = _product(
        specifications=[{"parameter": "sheath length", "value": "74 cm", "source": "S02"}]
    )
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F006 .specifications[0].source" in out
    assert "'S02'" in out


def test_a_dangling_citation_points_at_the_file_that_defines_the_id(tmp_path):
    _write(tmp_path, "a.json", _product())
    _write(
        tmp_path,
        "b.json",
        _product(
            product_id="FLAGSHIP-001-98",
            sources=[{"id": "S02", "title": "SSED", "evidence_grade": "A"}],
            specifications=[{"parameter": "p", "value": "v", "source": "S01"}],
        ),
    )
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "(that id exists in a.json)" in out


def test_a_grade_without_an_A_to_E_letter_fails_F007(tmp_path):
    doc = _product(identity={"manufacturer": "Example", "grade": "strong", "source": "S01"})
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F007 .identity.grade" in out
    assert "carries no A-E letter" in out


def test_an_honest_unrated_marker_is_counted_and_not_failed(tmp_path):
    doc = _product(
        identity={"manufacturer": "Example", "grade": "pending", "source": "S01"},
        specifications=[{"parameter": "p", "value": "v", "grade": "B/C", "source": "S01"}],
    )
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    grades = payload["files"][0]["counts"]["grades"]
    assert grades == {"graded": 2, "unrated": 1}, grades  # sources[0].evidence_grade A + spec "B/C"


def test_duplicate_source_ids_fail_F004(tmp_path):
    doc = _product(
        sources=[
            {"id": "S01", "title": "a", "evidence_grade": "A"},
            {"id": "S01", "title": "b", "evidence_grade": "B"},
        ]
    )
    del doc["identity"]
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F004 duplicate source ids: S01" in out


def test_the_same_product_id_in_two_files_fails_F005(tmp_path):
    _write(tmp_path, "a.json", _product())
    _write(tmp_path, "b.json", _product())
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F005 product_id 'FLAGSHIP-001-99' is declared by 2 files" in out


def test_a_file_that_is_not_json_fails_F001(tmp_path):
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F001" in out
    assert "not readable JSON" in out


def test_a_non_object_top_level_fails_F001(tmp_path):
    (tmp_path / "list.json").write_text("[1, 2, 3]", encoding="utf-8")
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F001 top level is list, not an object" in out


def test_a_bad_schema_version_and_timestamp_fail_F002_and_F003(tmp_path):
    doc = _product(schema_version="flagship-001.product.v9.beta", generated_at="yesterday")
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F002" in out
    assert "FAIL F003" in out


def test_a_connected_lane_without_source_ids_fails_F009(tmp_path):
    """A lane that claims a result must name the source ids that back it.

    ``coverage_matrix[].source`` is a lane *label* under SCHEMA.md v0.1 ("openFDA UDI"), not a
    citation - so "openFDA UDI" resolved nothing. Before F009 a row could say
    ``connected_with_results`` and leave the reader to guess which of the file's 25 sources
    produced the number. Both live dossiers did exactly that (8 rows).
    """
    doc = _product(
        coverage_matrix=[
            {"source": "openFDA UDI", "status": "connected_with_results", "grade": "A"}
        ]
    )
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F009 .coverage_matrix[0] status 'connected_with_results'" in out
    assert "declares no source_ids" in out


def test_an_empty_source_ids_list_also_fails_F009(tmp_path):
    """``"source_ids": []`` and ``"source_ids": ["  "]`` name nothing - they are not a citation."""
    doc = _product(
        coverage_matrix=[
            {"source": "openFDA UDI", "status": "connected_with_results", "source_ids": []},
            {"source": "openFDA PMA", "status": "connected_with_results", "source_ids": ["  "]},
        ]
    )
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F009 .coverage_matrix[0]" in out
    assert "FAIL F009 .coverage_matrix[1]" in out


def test_a_lane_that_declares_no_result_may_omit_source_ids(tmp_path):
    """Honest emptiness is not a dangling citation: ``not_yet_retrieved`` needs no ids."""
    doc = _product(
        coverage_matrix=[
            {"source": "FDA SSED/IFU", "status": "not_yet_retrieved"},
            {"source": "MAUDE", "status": "manual_verification_needed"},
        ]
    )
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 0, out
    assert "FAIL" not in out


def test_an_empty_source_ids_list_does_not_silence_the_lane_label(tmp_path):
    """Only a non-empty id list backs the label; ``[]`` leaves the prose counted as W004."""
    doc = _product(
        identity={"manufacturer": "Example", "source": "S01"},
        coverage_matrix=[
            {"source": "FDA SSED/IFU", "status": "not_yet_retrieved", "source_ids": []},
        ],
    )
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    assert payload["files"][0]["counts"]["provenance"]["files"] == 1, payload


def test_a_dangling_id_inside_source_ids_is_still_F006(tmp_path):
    """F009 is about *naming* ids; whether they exist is F006, on the same value."""
    doc = _product(
        coverage_matrix=[
            {
                "source": "openFDA UDI",
                "status": "connected_with_results",
                "source_ids": ["S02"],
            }
        ]
    )
    _write(tmp_path, "p.json", doc)
    code, out = _run("--dir", str(tmp_path))
    assert code == 1, out
    assert "FAIL F006 .coverage_matrix[0].source_ids" in out
    assert "'S02'" in out
    assert "FAIL F009" not in out, out


def test_every_live_connected_lane_names_source_ids_that_resolve():
    """Ratchet on the real dossiers: the 8 connected lanes name ids, and every id exists.

    Measured 2026-12-19, before the fix: 3 rows in 02-MICRA-AV2.json and 5 in FARAWAVE-01.json
    declared ``connected_with*`` with no ``source_ids`` (8 F009). The ids added were read off the
    lane's own ``result`` line and each one's source title, not invented - this test only proves
    they resolve, which is as far as a structural gate can go.
    """
    claimed = 0
    for name in ("02-MICRA-AV2.json", "FARAWAVE-01.json"):
        doc = json.loads((LIVE / name).read_text(encoding="utf-8"))
        ids = {s["id"] for s in doc["sources"]}
        for index, row in enumerate(doc["coverage_matrix"]):
            if not str(row.get("status", "")).lower().startswith("connected_with"):
                continue
            claimed += 1
            declared = row.get("source_ids")
            assert isinstance(declared, list) and declared, (name, index, row)
            missing = sorted(set(declared) - ids)
            assert not missing, (name, index, missing)
    assert claimed == 8, claimed  # 3 Micra + 5 Farawave


# --------------------------------------------------------------------------- warn boundaries


def test_a_supplement_number_in_a_citation_list_warns_W001_and_does_not_fail(tmp_path):
    """The shape FARAWAVE used to carry: ``S01 S003`` - S003 is a PMA supplement, not a source id."""
    doc = _product(
        system_components=[{"component": "NAV catheter", "source": "S01 S003/S007", "grade": "B"}]
    )
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    warns = payload["files"][0]["warns"]
    w001 = [w for w in warns if w["code"] == "W001"]
    assert len(w001) == 2, w001
    assert any("'S003'" in w["message"] for w in w001)
    assert payload["fails"] == 0


def test_prose_provenance_is_counted_not_resolved(tmp_path):
    doc = _product(
        identity={"manufacturer": "Example", "source": "openFDA UDI"},
        coverage_matrix=[{"source": "FDA PMA registry", "status": "covered", "grade": "A"}],
    )
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    prov = payload["files"][0]["counts"]["provenance"]
    assert prov["files"] == 2, prov  # identity.source + coverage_matrix[0].source
    assert any(w["code"] == "W004" for w in payload["files"][0]["warns"])


def test_blank_provenance_is_counted_separately(tmp_path):
    doc = _product(identity={"manufacturer": "Example", "source": "—"})
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    assert payload["files"][0]["counts"]["provenance"]["blank"] == 1


def test_schema_coverage_and_drift_are_reported_not_judged(tmp_path):
    doc = _product(udi={"di": "00763000078645"}, postmarket={"maude": 1})
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    file = payload["files"][0]
    sections = file["counts"]["schema_sections"]
    assert sections["total"] == 28, sections
    assert sections["present"] == 7, sections  # schema_version, product_id, generated_at, title_zh, title_en, identity, sources
    assert sorted(sections["extra"]) == ["postmarket", "udi"], sections
    codes = {w["code"] for w in file["warns"]}
    assert {"W002", "W003"} <= codes


def test_a_lane_label_backed_by_source_ids_is_not_counted_as_prose(tmp_path):
    """The label is prose, but the row already resolves its own citation - so it is not W004."""
    doc = _product(
        identity={"manufacturer": "Example", "source": "openFDA UDI"},
        coverage_matrix=[
            {
                "source": "openFDA UDI",
                "status": "connected_with_results",
                "source_ids": ["S01"],
                "grade": "A",
            }
        ],
    )
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    prov = payload["files"][0]["counts"]["provenance"]
    assert prov["files"] == 1, prov  # identity.source only; the lane label is backed by S01
    assert any(w["code"] == "W004" for w in payload["files"][0]["warns"])


def test_an_evidence_narrative_beside_its_own_citation_is_not_counted_as_prose(tmp_path):
    doc = _product(
        premarket_verification={
            "evidence": "SSED text extracted; 706 enrolled",
            "source_ids": ["S01"],
        }
    )
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    prov = payload["files"][0]["counts"]["provenance"]
    assert prov["files"] == 0, prov  # identity.source is an id; evidence has its own citation
    assert not any(w["code"] == "W004" for w in payload["files"][0]["warns"])


def test_an_evidence_narrative_without_any_citation_is_still_counted(tmp_path):
    doc = _product(premarket_verification={"evidence": "SSED text extracted; 706 enrolled"})
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    assert payload["files"][0]["counts"]["provenance"]["files"] == 1, payload


def test_a_sources_table_that_nothing_cites_warns_W005_and_does_not_fail(tmp_path):
    """Four live dossiers were in this shape while the gate printed "0 fail" (2026-12-19).

    The ``sources`` table is present and every id in it is well formed, so no F-code fires - but
    no field in the file cites any of them, which means 「所有事实有来源」 has nothing to check.
    """
    doc = _product(identity={"manufacturer": "Example"})
    _write(tmp_path, "p.json", doc)
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    file = payload["files"][0]
    assert file["counts"]["sources"] == 1, file["counts"]
    assert file["counts"]["provenance"]["id_lists"] == 0, file["counts"]
    w005 = [w for w in file["warns"] if w["code"] == "W005"]
    assert len(w005) == 1, file["warns"]
    assert "sources=1" in w005[0]["message"] and "0 citation lists" in w005[0]["message"]
    assert payload["fails"] == 0


def test_one_resolved_citation_silences_W005(tmp_path):
    """The warning is about an empty set of citations, not about prose-only provenance.

    A file whose only citations are prose still resolves nothing (W004), so it keeps W005; the
    default fixture cites ``S01`` and must not carry it.
    """
    _write(tmp_path, "resolved.json", _product(identity={"manufacturer": "Example", "source": "S01"}))
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    file = payload["files"][0]
    assert file["counts"]["provenance"]["id_lists"] == 1, file["counts"]
    assert not any(w["code"] == "W005" for w in file["warns"]), file["warns"]

    prose_dir = tmp_path / "prose"
    prose_dir.mkdir()
    _write(prose_dir, "prose.json", _product(identity={"manufacturer": "Example", "source": "openFDA UDI"}))
    code, payload = _run_json(prose_dir)
    assert code == 0, payload
    file = payload["files"][0]
    assert file["counts"]["provenance"]["id_lists"] == 0, file["counts"]
    assert any(w["code"] == "W005" for w in file["warns"]), file["warns"]


# --------------------------------------------------------------------------- usage / exit codes


def test_no_json_in_the_directory_exits_2(tmp_path):
    code, out = _run("--dir", str(tmp_path))
    assert code == 2, out
    assert "no JSON dossier" in out


def test_a_missing_directory_exits_2(tmp_path):
    code, out = _run("--dir", str(tmp_path / "nope"))
    assert code == 2, out
    assert "not a directory" in out


def test_json_mode_and_text_mode_agree_on_the_live_counts():
    code, out = _run()
    assert code == 0
    code_json, payload = _run_json(LIVE)
    assert code_json == 0
    assert payload["fails"] == 0, payload["fails"]
    # "agree" is the property under test, so the warn count is recomputed from the per-file
    # records instead of being pinned to the number the directory happened to have.
    live = _live_files()
    assert [f["file"] for f in payload["files"]] == [str(p.relative_to(ROOT)) for p in live]
    warns = sum(len(f["warns"]) for f in payload["files"])
    assert payload["warns"] == warns, payload["warns"]
    assert f"{len(live)} file(s), 0 fail, {warns} warn" in out, out.splitlines()[-1]


def test_auxiliary_paper_association_schema_is_recognised(tmp_path):
    _write(tmp_path, "paper-associations-v1.json", {"schema": "medradar.flagship.paper-associations.v1", "generated_at": "2026-12-20", "papers": []})
    code, payload = _run_json(tmp_path)
    assert code == 0, payload
    assert payload["fails"] == 0, payload
    file = payload["files"][0]
    assert file["kind"] == "paper-associations"
    assert not any(f["code"] == "F002" for f in file["fails"])


def test_auxiliary_patent_paper_schema_is_recognised_and_bad_schema_fails(tmp_path):
    good = tmp_path / "good"; good.mkdir()
    _write(good, "patent-paper-links-v1.json", {"schema": "medradar.flagship.patent-paper-links.v1", "generated_at": "2026-12-20", "links": []})
    code, payload = _run_json(good)
    assert code == 0 and payload["fails"] == 0, payload
    bad = tmp_path / "bad"; bad.mkdir()
    _write(bad, "paper-associations-v1.json", {"schema": "medradar.flagship.paper-associations-bad.v1", "generated_at": "2026-12-20"})
    code, payload = _run_json(bad)
    assert code == 1, payload
    assert any(f["code"] == "F002" for f in payload["files"][0]["fails"]), payload
