"""Streaming openFDA bulk collector for slow/expensive paged API environments.

The official export manifest points to the same public 510(k)/PMA records as the
paged API. ``ijson`` keeps memory bounded while reading the large ZIP member.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
import zipfile
from datetime import timedelta
from pathlib import Path
from typing import Any

from ...collect_device import (
    SOURCE_BY_KIND, _clean, _event_track, _keyword_index, normalize_510k, normalize_pma,
)
from ...config import DATA_DIR, load_companies, load_tracks
from ...util import add_months, iso, parse_date, read_json, today_utc, utc_now_iso, write_json
from ..storage import IntelligenceStore

MANIFEST = "https://api.fda.gov/download.json"
BULK_DIR = Path(os.environ.get("MEDRADAR_BULK_DIR", str(DATA_DIR / "bulk")))


def _export_meta_path(target: Path) -> Path:
    """Sidecar recording which openFDA export the cached archive came from.

    The partition filename is stable (``device-510k-0001-of-0001.json.zip``) while the
    contents move every export, so the filename cannot tell a fresh archive from a
    month-old one.  Measured 2026-12-19: ``/download.json`` reported ``export_date``
    2026-12-16 and 176,954 records while the cached archive was still the 2026-11-20
    export, and a re-run made **0 network calls** because ``target.exists()`` was the
    only test.  The export identity has to travel with the file.
    """
    return target.with_name(target.name + ".export.json")


def _valid_zip(path: Path) -> bool:
    try:
        with zipfile.ZipFile(path) as archive:
            return archive.testzip() is None
    except (OSError, zipfile.BadZipFile):
        return False


def _read_export_meta(path: Path) -> dict[str, Any] | None:
    meta = read_json(path)
    return meta if isinstance(meta, dict) else None


def _download(url: str, target: Path, *,
              expected: dict[str, Any] | None = None) -> tuple[Path, bool]:
    """Fetch ``url`` to ``target`` unless the cached ZIP is *this* export.

    Returns ``(path, reused)``.  Reuse requires intact bytes **and** a sidecar naming
    the same ``url`` / ``export_date`` / ``records``; anything else — including a
    legacy archive with no sidecar — is re-fetched, because an unprovable cache is
    how the dataset silently froze for a month.
    """
    wanted: dict[str, Any] = {"url": url, "export_date": None, "records": None}
    for key in ("url", "export_date", "records"):
        if expected and expected.get(key) is not None:
            wanted[key] = expected[key]
    target.parent.mkdir(parents=True, exist_ok=True)
    meta_path = _export_meta_path(target)
    partial = target.with_suffix(target.suffix + ".part")
    recorded = _read_export_meta(meta_path)
    same_export = recorded is not None and not recorded.get("stale") and all(
        recorded.get(key) == wanted[key] for key in ("url", "export_date", "records"))
    if target.exists() and same_export and recorded.get("complete") and _valid_zip(target):
        return target, True
    if not same_export:
        # A partial from an earlier export cannot be resumed into this one: the bytes
        # would be spliced together and the CRC would fail after a 238 MB download.
        partial.unlink(missing_ok=True)
    write_json(meta_path, {**wanted, "complete": False, "started_at": utc_now_iso()}, indent=0)
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"User-Agent": "MedRadar research (https://github.com/ChazY11/medradar)"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=120) as response:
        # A server ignoring Range must overwrite, not append a second full file.
        append = bool(offset and getattr(response, "status", None) == 206)
        with partial.open("ab" if append else "wb") as output:
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                output.write(block)
    partial.replace(target)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            meta_path.unlink(missing_ok=True)
            raise ValueError(f"corrupt ZIP member in {target}")
    write_json(meta_path, {**wanted, "complete": True, "downloaded_at": utc_now_iso(),
                           "bytes": target.stat().st_size}, indent=0)
    return target, False


def _manifest(fetcher: Any) -> dict[str, Any]:
    # `/download.json` is the only endpoint that says which export the archives
    # belong to, and its URL never changes.  A cached copy pins the run to the export
    # it first saw, so ask for a fresh one (offline replay still reads the fixture
    # because Fetcher.get_json checks `offline` before `refresh`).
    return fetcher.get_json(MANIFEST, refresh=True)


def collect(store: IntelligenceStore, fetcher: Any, *, months: int = 120,
            kinds: tuple[str, ...] = ("510k", "pma"), batch_size: int = 1000) -> dict[str, Any]:
    try:
        import ijson
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Install the bulk extra: pip install -e '.[bulk]'") from exc
    end = today_utc()
    start = add_months(end, -max(1, months))
    registry = load_companies("device")
    tracks = load_tracks("device")
    store.db.upsert_companies(registry.all())
    store.db.upsert_tracks(tracks.all())
    code_map = read_json(Path("config/product_code_tracks.json"), {})
    keyword_index = _keyword_index(tracks)
    manifest = _manifest(fetcher)
    stats: dict[str, Any] = {"retrieved_at": utc_now_iso(), "start": iso(start), "end": iso(end),
                             "method": "official_openfda_bulk_stream", "kinds": {}, "warnings": [
        "Bulk exports do not reconstruct historical first-publication timestamps; available_at uses decision_date+14d and timestamp_quality=estimated."
    ]}
    for kind in kinds:
        source = manifest["results"]["device"][kind]
        partition = source["partitions"][0]
        archive_path, reused = _download(
            partition["file"], BULK_DIR / Path(partition["file"]).name,
            expected={"export_date": source.get("export_date"),
                      "records": source.get("total_records")})
        seen = matched = mapped = 0
        batch = []
        started = time.monotonic()
        with zipfile.ZipFile(archive_path) as archive:
            member = next(name for name in archive.namelist() if name.endswith(".json"))
            with archive.open(member) as handle:
                for record in ijson.items(handle, "results.item"):
                    decision = parse_date(record.get("decision_date"))
                    if not decision or not start <= decision <= end:
                        continue
                    seen += 1
                    applicant = _clean(record.get("applicant"))
                    company_key, _confidence, _alias = registry.resolve(applicant)
                    track_id, _how = _event_track(kind, record, code_map, tracks, keyword_index)
                    normalizer = normalize_510k if kind == "510k" else normalize_pma
                    event = normalizer(record, company_key=company_key, track_id=track_id,
                                       track_zh=tracks.name_zh(track_id), as_of=iso(end))
                    if not event:
                        continue
                    available = iso(decision + timedelta(days=14))
                    event.update({"published_at": available, "available_at": available,
                                  "timestamp_quality": "estimated", "source": SOURCE_BY_KIND[kind] + "_bulk"})
                    batch.append(event)
                    matched += bool(company_key)
                    mapped += bool(track_id)
                    if len(batch) >= batch_size:
                        store.db.upsert_events(batch)
                        batch = []
        if batch:
            store.db.upsert_events(batch)
        stats["kinds"][kind] = {
            "export_date": source.get("export_date"), "source_records": source.get("total_records"),
            "in_window": seen, "company_resolved": matched, "track_mapped": mapped,
            "seconds": round(time.monotonic() - started, 2), "archive": str(archive_path),
            "archive_reused": reused,
        }
    return stats
