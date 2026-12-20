r"""The FLAGSHIP-001 citation probe: a citation must *reproduce* the record it cites.

`tools/flagship_evidence_check.py` answers "does every citation that names a source resolve to a
source in this file". It cannot answer the next question - *open the cited URL: is the cited
record actually in the response?* On 2026-12-19, after four dossiers were given the citations that
silence **W005**, the answer was no for **three of eight** URLs:

    05 G02  device_name:Voluson+Signature     127 matches, limit 5   -> neither K233692 nor K262393
    09 H02  version_or_model_number:HAR1120  2 matches               -> the HAR1136 UDI DIs absent
    10 R02  device_name:Masimo+Root        2004 matches, limit 10    -> neither K151644 nor K142394

The ids were real and the sources were real; the URL was not a citation of them. An unquoted
``field:Word+Word`` in Lucene is not a phrase, so the second word is a free term and hundreds of
unrelated records push the cited one off the page. Fixed in the data (the three URLs are now pinned
to the identifiers: ``k_number:K233692+OR+k_number:K262393``, ...), and
`tools/flagship_citation_probe.py` was written so the next citation is measured instead of assumed.
Measured the same day against the live API: **60 cited identifiers checked, 6 not reproduced ->
0 not reproduced**.

The tests below are offline: the network is injected (``fetcher``), so every rule is pinned by
synthetic input rather than by whatever the API returns today. What the probe *measures* against
the live API is recorded above and in the two dossier notes; it is not asserted here, because a
test that needs api.fda.gov up would fail for the wrong reason.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.flagship_citation_probe import (  # noqa: E402
    attribute,
    endpoint_kinds,
    main,
    probe_file,
    token_kind,
)

DOSSIERS = ROOT / "docs" / "data" / "flagship"
K510 = "https://api.fda.gov/device/510k.json?search=k_number:K233692&limit=5"
UDI = "https://api.fda.gov/device/udi.json?search=version_or_model_number:HAR1120&limit=5"
MAUDE = "https://api.fda.gov/device/event.json?search=device.brand_name:%22Hugo%20RAS%22"


def write(path: Path, doc: dict) -> Path:
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return path


# --- token kind -------------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("token", "kind"),
    [("K233692", "k_number"), ("P230030", "pma"), ("Z-2026-0001", "recall"),
     ("00195278633804", "udi_di"), ("10705036026167", "udi_di")],
)
def test_identifier_tokens_are_classified(token, kind):
    assert token_kind(token) == kind


@pytest.mark.parametrize("token", ["G02", "S06", "HAR1120", "K2336921", "K23369", "", "12-2026-0001"])
def test_source_ids_dates_and_prose_are_not_identifiers(token):
    """A source id must never be mistaken for a cited record: it is in every dossier."""
    assert token_kind(token) is None


def test_endpoint_kinds_maps_each_openfda_endpoint_to_its_identifier():
    assert endpoint_kinds(K510) == frozenset({"k_number"})
    assert endpoint_kinds(UDI) == frozenset({"udi_di"})
    assert endpoint_kinds(MAUDE) == frozenset()


# --- attribution ------------------------------------------------------------------------------

def test_a_single_declared_source_owns_the_identifier_in_its_object():
    doc = {
        "sources": [{"id": "G01", "url": UDI}, {"id": "G02", "url": K510}],
        "identity": {"k_numbers": [{"k": "K233692", "source": "G02"}]},
    }
    attributed, skipped = attribute(doc)
    assert attributed == {("G02", "k_number"): {"K233692"}}
    assert skipped == []


def test_declared_source_ids_are_filtered_by_the_endpoint_that_serves_the_identifier():
    """``source_ids: [R01, R02]`` on a node holding a K number must pick R02, not both."""
    doc = {
        "sources": [{"id": "R01", "url": UDI}, {"id": "R02", "url": K510}],
        "identity": {"k_numbers": [{"k": "K233692"}], "source_ids": ["R01", "R02"]},
    }
    attributed, skipped = attribute(doc)
    assert attributed == {("R02", "k_number"): {"K233692"}}
    assert skipped == []


def test_a_file_with_one_source_for_that_kind_attributes_to_it_without_a_declaration():
    doc = {"sources": [{"id": "G02", "url": K510}], "identity": {"k": "K233692"}}
    attributed, skipped = attribute(doc)
    assert attributed == {("G02", "k_number"): {"K233692"}}
    assert skipped == []


def test_two_sources_for_the_same_kind_without_a_declaration_is_skipped_not_guessed():
    doc = {
        "sources": [{"id": "A01", "url": K510}, {"id": "A02", "url": K510 + "&x=1"}],
        "identity": {"k": "K233692"},
    }
    attributed, skipped = attribute(doc)
    assert attributed == {}
    assert skipped == ["K233692"]


def test_a_declared_source_that_is_not_in_the_file_is_skipped_not_attributed():
    doc = {
        "sources": [{"id": "G01", "url": UDI}],
        "identity": {"k": "K233692", "source": "G99"},
    }
    attributed, skipped = attribute(doc)
    assert attributed == {}
    assert skipped == ["K233692"]


def test_a_maude_source_serves_no_identifier_so_nothing_is_attributed_to_it():
    doc = {
        "sources": [{"id": "U03", "url": MAUDE}, {"id": "U02", "url": K510}],
        "postmarket": {"k": "K233692"},
    }
    attributed, skipped = attribute(doc)
    assert attributed == {("U02", "k_number"): {"K233692"}}
    assert skipped == []


# --- the probe itself -------------------------------------------------------------------------

def test_a_reproduced_identifier_is_not_missing(tmp_path):
    doc = {
        "sources": [{"id": "G02", "url": K510}],
        "identity": {"k_numbers": [{"k": "K233692", "source": "G02"}]},
    }
    path = write(tmp_path / "d.json", doc)
    result = probe_file(path, fetcher=lambda url: "... K233692 ...")
    assert (result["checked"], result["missing"]) == (1, 0)
    assert result["sources"][0]["missing"] == []


def test_an_identifier_absent_from_the_body_is_reported_by_token(tmp_path):
    """This is exactly what 05 G02 did: the page returned 5 real 510(k)s, none of them cited."""
    doc = {
        "sources": [{"id": "G02", "url": K510}],
        "identity": {"k_numbers": [{"k": "K233692", "source": "G02"},
                                   {"k": "K262393", "source": "G02"}]},
    }
    path = write(tmp_path / "d.json", doc)
    result = probe_file(path, fetcher=lambda url: "K233692 only")
    assert (result["checked"], result["missing"]) == (2, 1)
    assert result["sources"][0]["missing"] == ["K262393"]


def test_the_body_is_matched_case_insensitively(tmp_path):
    doc = {"sources": [{"id": "G02", "url": K510}], "identity": {"k": "k233692", "source": "G02"}}
    path = write(tmp_path / "d.json", doc)
    result = probe_file(path, fetcher=lambda url: "K233692")
    assert result["missing"] == 0


def test_an_http_error_is_reported_and_not_counted_as_reproduced(tmp_path):
    doc = {"sources": [{"id": "G02", "url": K510}], "identity": {"k": "K233692", "source": "G02"}}

    def boom(url):
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", None, None)

    result = probe_file(write(tmp_path / "d.json", doc), fetcher=boom)
    assert result["sources"][0]["error"] == "HTTP 429"
    assert result["missing"] == 1


def test_a_non_http_failure_is_named_rather_than_swallowed(tmp_path):
    doc = {"sources": [{"id": "G02", "url": K510}], "identity": {"k": "K233692", "source": "G02"}}

    def timeout(url):
        raise TimeoutError("timed out")

    result = probe_file(write(tmp_path / "d.json", doc), fetcher=timeout)
    assert result["sources"][0]["error"] == "TimeoutError: timed out"
    assert result["missing"] == 1


def test_a_source_with_no_url_is_an_error_not_a_pass(tmp_path):
    doc = {"sources": [{"id": "G02", "url": ""}], "identity": {"k": "K233692", "source": "G02"}}
    result = probe_file(write(tmp_path / "d.json", doc), fetcher=lambda url: "K233692")
    assert result["sources"][0]["error"] == "source has no url"
    assert result["missing"] == 1


def test_only_the_sources_that_own_a_cited_identifier_are_fetched(tmp_path):
    fetched: list[str] = []
    doc = {
        "sources": [{"id": "H01", "url": K510}, {"id": "H03", "url": "https://example.invalid/ifu"}],
        "identity": {"k": "K233692", "source": "H01"},
    }

    def fetcher(url):
        fetched.append(url)
        return "K233692"

    probe_file(write(tmp_path / "d.json", doc), fetcher=fetcher)
    assert fetched == [K510]


# --- the live dossiers, offline ---------------------------------------------------------------

#: Same explicit kind list ``tools/flagship_evidence_check.py`` F004 recognises - not a wildcard.
_KIND_RE = re.compile(r"\Aflagship-001\.(product|candidates|portfolio|schema-audit)\.v[0-9]+\Z")
#: The flagship-002 documents declare their family in ``schema`` instead of ``schema_version``
#: and carry no ``sources`` table: four ``*.media-index.json`` + four
#: ``*.research-package-v1.json`` (merged 2026-12-19 #1463-#1469) plus the two roll-ups
#: ``FLAGSHIP-002.portfolio-index-v1.json`` and ``FLAGSHIP-002.real-product-images-v1.json``
#: (FLAGSHIP-002 rounds 10-14). Recognised by an explicit pattern, not a wildcard, exactly as
#: ``tools/flagship_evidence_check.py`` does - before this list the loop below failed on the first
#: companion with "unrecognised schema_version None".
#:
#: This copy drifted once already: the gate learned the two roll-ups and this list did not, so the
#: loop below went red on ``FLAGSHIP-002.portfolio-index-v1.json`` while the gate printed 0 fail
#: (2026-12-19). The list stays explicit - a wildcard would stop the test from noticing an
#: unrecognised kind - and ``test_the_companion_kind_list_here_matches_the_gate`` below makes the
#: drift itself a failure with a message that says which side is wrong.
_COMPANION_KINDS = ("media-index", "research-package", "portfolio-index", "real-product-images")
_COMPANION_KIND_RE = re.compile(r"\Aflagship-002\.(%s)\.v[0-9]+\Z" % "|".join(_COMPANION_KINDS))
_AUX_KINDS = ("paper-associations", "patent-paper-links")
_AUX_SCHEMA_RE = re.compile(r"\Amedradar\.flagship\.(%s)\.v[0-9]+\Z" % "|".join(_AUX_KINDS))


def test_the_companion_kind_list_here_matches_the_gate():
    """Two copies of one list is how the loop below went red on a green gate (2026-12-19).

    Not a restatement of the gate's rule: it asserts the *lists agree*, so a third companion kind
    added on one side only fails here first, naming both sides, instead of failing inside the
    loop with "unrecognised schema_version None".
    """
    from tools.flagship_evidence_check import COMPANION_KINDS, COMPANION_SCHEMA_RE

    assert tuple(_COMPANION_KINDS) == tuple(COMPANION_KINDS), (
        f"citation probe knows {_COMPANION_KINDS}, the gate knows {tuple(COMPANION_KINDS)}"
    )
    for kind in COMPANION_KINDS:
        schema = f"flagship-002.{kind}.v1"
        assert _COMPANION_KIND_RE.match(schema), (kind, _COMPANION_KIND_RE.pattern)
        assert COMPANION_SCHEMA_RE.match(schema), (kind, COMPANION_SCHEMA_RE.pattern)
    # Neither side may become a wildcard without failing here.
    for kind in ("mystery", "media-index-2"):
        schema = f"flagship-002.{kind}.v1"
        assert not _COMPANION_KIND_RE.match(schema), schema
        assert not COMPANION_SCHEMA_RE.match(schema), schema


def test_every_identifier_in_the_live_product_dossiers_is_attributed_to_a_source():
    """A UDI DI or K number that no source can be shown to serve is coverage, not a pass.

    Measured 2026-12-19 after the provenance round: ``skipped`` 0 for all ten product dossiers,
    74 identifiers attributed, and against the live API 74 checked / 0 not reproduced
    (``python tools/flagship_citation_probe.py``).

    Attribution is asserted for kind ``product`` only, because a roll-up is not a dossier with
    citations. ``PORTFOLIO.json`` tabulates the ten dossiers (14 identifier tokens lifted from
    them - ``primary_id``/``regulatory``/``recall``) and ``candidates-02-10.json`` screens
    candidates (34); neither carries a ``sources`` table, so ``attribute()`` has nothing to
    resolve an identifier *against* and every token necessarily comes back ``skipped``. The
    flagship-002 documents (media-index / research-package / portfolio-index /
    real-product-images) are skipped the same way: they
    declare ``schema`` rather than ``schema_version`` and carry no ``sources`` table. The
    exclusion is guarded below: any file that is not kind ``product`` but *does* carry a
    ``sources`` table is a product dossier in disguise and fails, and the loop must still have
    measured the ten dossiers rather than none.
    """
    product_files = 0
    for path in sorted(DOSSIERS.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        kind_match = _KIND_RE.match(str(doc.get("schema_version", "")))
        if not kind_match:
            kind_match = _COMPANION_KIND_RE.match(str(doc.get("schema", "")))
        if not kind_match:
            kind_match = _AUX_SCHEMA_RE.match(str(doc.get("schema", "")))
        assert kind_match, (
            f"{path.name}: unrecognised schema_version {doc.get('schema_version')!r} "
            f"and schema {doc.get('schema')!r}"
        )
        kind = kind_match.group(1)
        if kind != "product":
            assert not doc.get("sources"), (
                f"{path.name}: a {kind} roll-up must carry no sources table; it has one, so its "
                "identifiers have to be attributed like a product dossier"
            )
            continue
        product_files += 1
        attributed, skipped = attribute(doc)
        assert skipped == [], f"{path.name}: unattributed identifier(s) {skipped}"
        assert attributed, f"{path.name}: no citation could be attributed at all"
    assert product_files == 10, f"expected the ten product dossiers, checked {product_files}"


def _bare_free_text_searches(url: str) -> bool:
    """Is this openFDA query the shape that lost the cited record: one unquoted multi-word value?

    ``device_name:Voluson+Signature`` is not a phrase in Lucene - ``+`` is space, so ``Signature``
    is matched as a free term over the whole corpus. A query is safe when it (a) names an
    identifier (``k_number:``/``pma_number:``/``version_or_model_number:``/``product_res_number:``
    /``identifiers.id:``), (b) joins its field terms with ``AND``/``OR``, or (c) quotes its value
    (``%22Hugo%20RAS%22`` is a phrase). Anything else is the free-text shape.
    """
    search = url.split("search=", 1)[1].split("&", 1)[0] if "search=" in url else ""
    if not search:
        return False
    if any(k in search for k in ("k_number:", "pma_number:", "version_or_model_number:",
                                 "product_res_number:", "identifiers.id:")):
        return False
    if "+AND+" in search or "+OR+" in search:
        return False
    return "%22" not in search and "+" in search


def test_no_live_dossier_adds_a_new_bare_free_text_openfda_search():
    """The shape behind all three broken citations, as a ratchet.

    Three of the eight URLs examined on 2026-12-19 were this shape and none of them returned the
    record they were cited for. The three are now pinned. One remains - ``08 U02``
    ``device_name:Hugo+RAS&limit=10`` - and it was measured to reproduce all nine of its cited
    identifiers (probe 2026-12-19: 08 checked=9 missing=0), so it is exempt **by name** rather than
    by the rule. A new free-text query fails here until it is pinned or listed with its probe
    result in this test.
    """
    exempt = {("08-HUGO-RAS.json", "U02")}
    found: set[tuple[str, str]] = set()
    for path in sorted(DOSSIERS.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for entry in doc.get("sources") or []:
            if not isinstance(entry, dict) or not isinstance(entry.get("url"), str):
                continue
            url = entry["url"]
            if "api.fda.gov/device/" in url and _bare_free_text_searches(url):
                found.add((path.name, str(entry.get("id"))))
    assert found == exempt, (
        "bare free-text openFDA search(es) changed: pin the query to the identifiers the dossier "
        f"cites, or record the probe result and add to `exempt`: {sorted(found ^ exempt)}"
    )


# --- usage ------------------------------------------------------------------------------------

def test_a_directory_with_no_json_exits_2(tmp_path):
    assert main(["--dir", str(tmp_path)]) == 2


def test_a_missing_directory_exits_2(tmp_path):
    assert main(["--dir", str(tmp_path / "nope")]) == 2


def test_aux_kind_list_here_matches_the_gate():
    from tools.flagship_evidence_check import AUX_KINDS
    assert tuple(_AUX_KINDS) == tuple(AUX_KINDS)
    for kind in ("paper-associations", "patent-paper-links"):
        assert _AUX_SCHEMA_RE.match("medradar.flagship." + kind + ".v1")
    assert not _AUX_SCHEMA_RE.match("medradar.flagship.paper-associations-bad.v1")
