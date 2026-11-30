"""An abstract for a record whose full text we could not get - and a label that says so.

285 records in the corpus have a title, an identifier and nothing to read: 137 blocked by rate limits, 86 failed, 62
whose JATS really carried no body. Until now the page said "no full text" and stopped, which is honest but not useful -
the question a reader has ("what is this paper about?") has an answer for most of them.

Two sources, both keyless and both free:

    PMC identifier   Europe PMC  /search?query=PMCID:PMC123&resultType=core  -> abstractText
    preprint DOI     bioRxiv/medRxiv  /details/<server>/<doi>                -> abstract

This is a **downgrade, not a substitute**: an abstract is the authors' summary, not the results, methods or numbers. The
page must show the level next to the text, and an abstract must never be presented as "the paper" - that distinction is
the whole reason this module returns `level` alongside `text`.
"""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

USER_AGENT = "MedRadar/0.5 (medical device intelligence; contact: operator)"
CACHE_NAME = "paper_abstracts.json"
CACHE_TTL_SECONDS = 30 * 24 * 3600

#: What each source gives, in words a reader understands. Kept next to the fetch so a new source cannot be added
#: without deciding how to label it.
LEVELS = {
    "europepmc": "摘要级（Europe PMC 提供的作者摘要，非全文）",
    "biorxiv": "摘要级（bioRxiv 预印本摘要，非全文）",
    "medrxiv": "摘要级（medRxiv 预印本摘要，非全文）",
}


def default_radar_dir() -> Path:
    """Where the caches live. `MEDRADAR_RADAR_DIR` is set by the web unit; the literal is the production path.

    Reading it here rather than taking it from the router's service object matters: `_bodyless_page` is a module-level
    function, so a `service.paths.radar` reference there is a NameError on every render - which a broad except turned
    into an empty cache, i.e. a feature that never worked and never complained.
    """
    return Path(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")


def cache_path(radar_dir: Path) -> Path:
    return Path(radar_dir) / CACHE_NAME


def load(radar_dir: Path) -> dict[str, Any]:
    path = cache_path(radar_dir)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(radar_dir: Path, cache: dict[str, Any]) -> Path:
    path = cache_path(radar_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


def _get_json(url: str, timeout: float = 25.0) -> dict[str, Any] | None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read(2_000_000).decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001 - a miss is recorded, not raised
        return None


def _clean(text: Any) -> str:
    """Plain text from the sources' markup, collapsed. Empty when there is nothing worth showing."""
    raw = str(text or "")
    for token in ("<jats:p>", "</jats:p>", "<p>", "</p>", "<title>", "</title>", "<italic>", "</italic>"):
        raw = raw.replace(token, " ")
    raw = " ".join(raw.split())
    return raw


def parse_identifier(identifier: str) -> tuple[str, str]:
    """(server, doi) encoded in a corpus identifier.

    The scan writes `medrxiv_10.64898_2026.11.05.26367345`, and **only 6 of the 285 rows carry separate `doi`/`server`
    fields** (measured 2026-11-30). Without this, 279 records looked like "no abstract available" when the source has
    one - a wrong reason, which is worse than no answer.
    """
    text = str(identifier or "").strip()
    lowered = text.lower()
    for server in ("biorxiv", "medrxiv"):
        if lowered.startswith(server + "_"):
            rest = text[len(server) + 1:]
            head, _, tail = rest.partition("_")
            if head.startswith("10.") and tail:
                return server, f"{head}/{tail}"
            return server, rest
    return "", ""


def fetch(identifier: str, *, doi: str = "", server: str = "") -> dict[str, Any] | None:
    """One record's abstract, from whichever source can answer. None when neither can."""
    key = str(identifier or doi or "").strip()
    if not key:
        return None
    if not doi:
        parsed_server, parsed_doi = parse_identifier(key)
        doi = parsed_doi
        server = server or parsed_server

    if key.upper().startswith("PMC"):
        payload = _get_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query="
                            + urllib.parse.quote(f"PMCID:{key.upper()}") + "&resultType=core&format=json")
        results = ((payload or {}).get("resultList") or {}).get("result") or []
        if results:
            text = _clean(results[0].get("abstractText"))
            if text:
                return {"identifier": key, "abstract": text, "chars": len(text),
                        "source": "europepmc", "level": LEVELS["europepmc"],
                        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        return None

    if doi:
        for candidate in ((server or "").strip().lower(), "biorxiv", "medrxiv"):
            if candidate not in ("biorxiv", "medrxiv"):
                continue
            payload = _get_json(f"https://api.biorxiv.org/details/{candidate}/{urllib.parse.quote(doi)}")
            collection = (payload or {}).get("collection") or []
            if collection:
                text = _clean(collection[0].get("abstract"))
                if text:
                    return {"identifier": key, "abstract": text, "chars": len(text),
                            "source": candidate, "level": LEVELS[candidate],
                            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    return None


def lookup(cache: dict[str, Any], *, identifier: str = "", doi: str = "", now: float | None = None) -> dict[str, Any] | None:
    """A cached abstract, ignoring entries past their TTL. Absence stays absence - never an empty string."""
    stamp = time.time() if now is None else float(now)
    for key in (str(identifier or "").strip(), str(doi or "").strip()):
        if not key:
            continue
        entry = cache.get(key)
        if not isinstance(entry, dict) or not entry.get("abstract"):
            continue
        fetched = float(entry.get("fetched_at_epoch") or 0.0)
        if fetched and stamp - fetched > CACHE_TTL_SECONDS:
            continue
        return entry
    return None
