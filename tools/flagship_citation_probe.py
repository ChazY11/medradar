#!/usr/bin/env python3
"""Does a dossier's citation *reproduce* the record it cites? (FLAGSHIP-001, network probe)

Why this exists
---------------
``tools/flagship_evidence_check.py`` answers "every citation that names a source resolves to a
source in this file". It runs offline and it cannot answer the next question: *when you open the
cited URL, is the cited record actually in it?*

On 2026-12-19 four dossiers (05, 06, 09, 10) were given the citations that silence **W005**
(``sources`` table was cited by nothing). Re-running each cited URL found that **three of the
eight** did not return the records they were cited for:

    05 G02  device_name:Voluson+Signature   127 matches, limit 5  -> neither K233692 nor K262393
    09 H02  version_or_model_number:HAR1120  2 matches             -> the HAR1136 UDI DIs absent
    10 R02  device_name:Masimo+Root        2004 matches, limit 10  -> neither K151644 nor K142394

The mechanism is Lucene, not a typo: an unquoted ``field:Word+Word`` search is not a phrase; the
second word is matched as a free term, so the query matches hundreds of unrelated records and the
cited one never reaches the 5- or 10-row page. The ids were real and the sources were real; the
URL just was not a citation of them. The fix is to pin the query to the identifiers the dossier
names (``search=k_number:K233692+OR+k_number:K262393``).

What it measures
----------------
For every identifier-shaped token the dossier cites *for a source* - K numbers (510(k)), P numbers
(PMA), 12-14 digit UDI DIs, recall numbers (``Z-2026-0001``) - this probe fetches that source's
URL and checks the token appears in the response. Attribution is by the enclosing object, and
only when it is unambiguous:

1. the object declares ``source`` naming exactly one of this file's source ids -> that source;
2. the object declares ``source_ids``/``spec_sources`` -> those ids **whose openFDA endpoint serves
   that token kind** (a ``K`` number belongs to ``/510k.json``, a UDI DI to ``/udi.json``);
3. otherwise, if the file has exactly one source whose endpoint serves that kind -> that source;
4. otherwise the token is **not** attributed and is counted separately as ``skipped`` (it is not a
   failure; the dossier simply does not say which source it came from).

So ``skipped`` is a coverage number, and ``missing`` is the actionable one.

Usage:
    python tools/flagship_citation_probe.py
    python tools/flagship_citation_probe.py --dir docs/data/flagship --json
    python tools/flagship_citation_probe.py --only 05-VOLUSON-SIGNATURE-20.json

Exit codes: 0 every attributed token reproduced, 1 at least one missing, 2 usage/configuration.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs" / "data" / "flagship"
UA = "medradar-flagship-citation-probe/1.0 (+https://medradar.icu)"

#: Token kind -> shape. Order matters: ``K123456`` must not be read as a UDI DI.
TOKEN_KINDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("k_number", re.compile(r"\AK[0-9]{6}\Z")),
    ("pma", re.compile(r"\AP[0-9]{6}\Z")),
    ("recall", re.compile(r"\AZ-[0-9]{4}-[0-9]{4}\Z")),
    ("udi_di", re.compile(r"\A[0-9]{12,14}\Z")),
)

#: Which openFDA device endpoint serves which token kind. ``event``/``classification`` serve no
#: identifier kind here, so nothing is ever attributed to them by rule 2 or 3.
ENDPOINT_KINDS: dict[str, frozenset[str]] = {
    "/510k.json": frozenset({"k_number"}),
    "/pma.json": frozenset({"pma"}),
    "/udi.json": frozenset({"udi_di"}),
    "/recall.json": frozenset({"recall"}),
}

#: Provenance-bearing keys (same set the evidence gate treats as citations).
PROVENANCE_KEYS = frozenset(
    {"source", "sources", "source_id", "source_ids", "spec_sources", "provenance"}
)
ID_LIST_RE = re.compile(r"\A[A-Za-z]{1,3}[0-9]{1,3}(?:[/,; ]+[A-Za-z]{1,3}[0-9]{1,3})*\Z")


def token_kind(token: str) -> str | None:
    text = token.strip().upper()
    for kind, pattern in TOKEN_KINDS:
        if pattern.match(text):
            return kind
    return None


def endpoint_kinds(url: str) -> frozenset[str]:
    for suffix, kinds in ENDPOINT_KINDS.items():
        if suffix in url:
            return kinds
    return frozenset()


def _source_id_tokens(value: Any) -> list[str]:
    texts = [value] if isinstance(value, str) else [v for v in value if isinstance(v, str)] if isinstance(value, list) else []
    out: list[str] = []
    for text in texts:
        if ID_LIST_RE.match(text.strip()):
            out.extend(t for t in re.split(r"[/,; ]+", text.strip()) if t)
    return out


def _walk(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def attribute(doc: dict[str, Any]) -> tuple[dict[tuple[str, str], set[str]], list[str]]:
    """Map ``(source id, token kind) -> cited tokens``; also return the unattributed tokens."""
    urls: dict[str, str] = {}
    for entry in doc.get("sources") or []:
        if isinstance(entry, dict) and isinstance(entry.get("id"), str) and entry["id"].strip():
            urls[entry["id"].strip()] = entry.get("url") if isinstance(entry.get("url"), str) else ""

    attributed: dict[tuple[str, str], set[str]] = {}
    skipped: list[str] = []
    for node in _walk(doc):
        tokens: set[str] = set()
        for value in node.values():
            if isinstance(value, str):
                tokens.add(value)
            elif isinstance(value, list):
                tokens.update(v for v in value if isinstance(v, str))
        cited = {t.strip() for t in tokens if token_kind(t)}
        if not cited:
            continue
        declared: list[str] = []
        for key in PROVENANCE_KEYS & set(node):
            declared.extend(_source_id_tokens(node[key]))
        for token in sorted(cited):
            kind = token_kind(token) or ""
            candidates: list[str] = []
            if len(declared) == 1 and declared[0] in urls:
                candidates = [declared[0]]
            elif declared:
                candidates = [s for s in declared if s in urls and kind in endpoint_kinds(urls[s])]
            else:
                same = [s for s, url in urls.items() if kind in endpoint_kinds(url)]
                candidates = same if len(same) == 1 else []
            if candidates:
                for source_id in candidates:
                    attributed.setdefault((source_id, kind), set()).add(token)
            else:
                skipped.append(token)
    return attributed, sorted(set(skipped))


def fetch(url: str, *, timeout: float = 30.0) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def probe_file(
    path: Path,
    *,
    fetcher: Callable[[str], str] = fetch,
    pause: float = 0.0,
) -> dict[str, Any]:
    """Probe one dossier. ``fetcher`` is injected so the logic is testable without the network."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    attributed, skipped = attribute(doc)
    urls = {
        e["id"].strip(): e.get("url", "")
        for e in (doc.get("sources") or [])
        if isinstance(e, dict) and isinstance(e.get("id"), str) and e["id"].strip()
    }

    bodies: dict[str, str | None] = {}
    errors: dict[str, str] = {}
    for source_id in sorted({s for s, _ in attributed}):
        url = urls.get(source_id, "")
        if not url:
            bodies[source_id] = None
            errors[source_id] = "source has no url"
            continue
        try:
            bodies[source_id] = fetcher(url).casefold()
        except urllib.error.HTTPError as exc:
            bodies[source_id] = None
            errors[source_id] = f"HTTP {exc.code}"
        except Exception as exc:  # network, DNS, timeout - reported, never swallowed as "ok"
            bodies[source_id] = None
            errors[source_id] = f"{type(exc).__name__}: {exc}"
        if pause:
            time.sleep(pause)

    sources: list[dict[str, Any]] = []
    missing_total = 0
    checked_total = 0
    for source_id in sorted({s for s, _ in attributed}):
        body = bodies.get(source_id)
        entry: dict[str, Any] = {
            "source_id": source_id,
            "url": urls.get(source_id, ""),
            "checked": 0,
            "missing": [],
        }
        if source_id in errors:
            entry["error"] = errors[source_id]
        for (sid, _kind), tokens in attributed.items():
            if sid != source_id:
                continue
            for token in sorted(tokens):
                entry["checked"] += 1
                checked_total += 1
                if body is None or token.casefold() not in body:
                    entry["missing"].append(token)
                    missing_total += 1
        sources.append(entry)

    return {
        "file": str(path),
        "checked": checked_total,
        "missing": missing_total,
        "skipped": skipped,
        "sources": sources,
    }


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", default=str(DEFAULT_DIR), help="dossier directory")
    parser.add_argument("--only", action="append", default=[], help="probe just this file name")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--timeout", type=float, default=30.0, help="per-request timeout (s)")
    parser.add_argument("--pause", type=float, default=0.4, help="pause between requests (s)")
    args = parser.parse_args(list(argv) if argv is not None else None)

    directory = Path(args.dir)
    if not directory.is_dir():
        print(f"not a directory: {directory}", file=sys.stderr)
        return 2
    files = sorted(p for p in directory.glob("*.json"))
    if args.only:
        wanted = set(args.only)
        files = [p for p in files if p.name in wanted]
    if not files:
        print(f"no JSON dossier in {directory}", file=sys.stderr)
        return 2

    results = [probe_file(p, fetcher=lambda u: fetch(u, timeout=args.timeout), pause=args.pause) for p in files]

    if args.json:
        print(json.dumps({"files": results,
                          "missing": sum(r["missing"] for r in results),
                          "checked": sum(r["checked"] for r in results)}, ensure_ascii=False, indent=1))
    else:
        for result in results:
            name = Path(result["file"]).name
            print(f"{name}  checked={result['checked']}  missing={result['missing']}  skipped={len(result['skipped'])}")
            for source in result["sources"]:
                if source["missing"] or source.get("error"):
                    detail = source.get("error") or ", ".join(source["missing"])
                    print(f"  {source['source_id']}  {source['url']}")
                    print(f"     NOT REPRODUCED: {detail}")
        missing = sum(r["missing"] for r in results)
        checked = sum(r["checked"] for r in results)
        print(f"{len(results)} file(s), {checked} cited identifier(s) checked, {missing} not reproduced")
    return 1 if any(r["missing"] for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
