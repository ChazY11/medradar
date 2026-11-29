"""Break a copy of the store, load every page in-process, and print what each one says.

Round 154 did this by hand: copy 2.7 GB, rename a column, start a second service on another port, curl ten
pages, read the HTML. It found that a moved `maude_failure_index.product_code` returned HTTP 500 on /device. That
kind of finding should not depend on me remembering the sequence.

This runs the whole thing in one process:

    python3 tools/live_breakage.py --reference /srv/medradar/reference_slim.db \
        --breakage maude_failure_index.product_code \
        --breakage specialty_stats.top_companies

The app is called through its ASGI interface directly, so there is no port, no systemd unit, and no dependency
beyond the standard library (`starlette`'s TestClient needs `httpx`, which this deployment does not install).

Exit code is the number of pages that failed hard (5xx): a soft, explained degradation is a pass; a crash is not.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, Sequence
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

#: The pages a reader can reach, with a query that makes each one answer with content rather than an empty form.
PAGES: tuple[tuple[str, str], ...] = (
    ("/", ""),
    ("/areas", ""),
    ("/area", "?name=Dental"),
    ("/device", "?query=K213506"),
    ("/company", "?q=Medtronic"),
    ("/compare", "?q=Medtronic,Stryker"),
    ("/sources", ""),
    ("/radar", ""),
    ("/map", ""),
    ("/preprints", ""),
    ("/paper", "?id=PMC13713206"),
)

#: Markers that show a page explained itself rather than printing a number it could not support.
#: Phrases that only appear when a page is accounting for a gap. Deliberately narrow: "没有数据" was tried and
#: matched the footer of every page, which made every page "honest" and the check meaningless.
EXPLAINS = ("读不出来", "读不到", "没有数据，原因", "未收录", "只有元数据",
            # The field page's own wording when a section is genuinely empty - distinct from "we could not read
            # it", which is checked above.
            "一条也没有匹配到", "这不等于")


def _copy(reference: Path) -> Path:
    """A private copy. `VACUUM INTO` is atomic and compact; a plain copy is the fallback."""
    handle, name = tempfile.mkstemp(suffix=".db", prefix="breakage-")
    os.close(handle)
    target = Path(name)
    try:
        conn = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=120)
        try:
            conn.execute("VACUUM INTO ?", (str(target),))
        finally:
            conn.close()
        return target
    except Exception:  # noqa: BLE001 - VACUUM needs room; a copy always works
        shutil.copyfile(reference, target)
        return target


def _break(target: Path, spec: str) -> str:
    """Rename `table.column`, which is a schema that moved - and unlike a dropped table it cannot be recreated."""
    table, _, column = spec.partition(".")
    if not table or not column:
        raise SystemExit(f"breakage must be table.column, got {spec!r}")
    conn = sqlite3.connect(target, timeout=120)
    try:
        conn.execute(f'ALTER TABLE "{table}" RENAME COLUMN "{column}" TO "{column}_moved"')
        conn.commit()
    finally:
        conn.close()
    return f"{table}.{column} -> {column}_moved"


async def _get(app: Any, path: str, query: str, auth: str) -> tuple[int, bytes]:
    """One ASGI request, no client library."""
    body = bytearray()
    status = {"code": 0}

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": (path + query).encode(),
        "query_string": query.lstrip("?").encode(),
        "root_path": "",
        "headers": [(b"host", b"127.0.0.1"),
                    (b"authorization", auth.encode()),
                    (b"accept", b"text/html")],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 80),
    }

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        if message["type"] == "http.response.start":
            status["code"] = int(message["status"])
        elif message["type"] == "http.response.body":
            body.extend(message.get("body") or b"")

    await app(scope, receive, send)
    return status["code"], bytes(body)


def _verdict(status: int, body: bytes, baseline: int | None = None) -> tuple[str, str]:
    if status >= 500:
        return "crash", f"HTTP {status}"
    text = body.decode("utf-8", "replace")
    explained = next((marker for marker in EXPLAINS if marker in text), "")
    size = len(body)
    if status != 200:
        return "odd", f"HTTP {status}"
    if explained:
        return "honest", f"explains: {explained}"
    # Comparison against the same page on a healthy copy: content that shrank by more than a twentieth and
    # says nothing is the defect class rounds 156-158 fixed one page at a time, and eyeballing byte counts is
    # not a method (the /paper case shrank 24% and still looked like a normal page).
    if baseline and size < baseline * 0.95:
        return "shrank", f"{size} B vs {baseline} B healthy ({100 - int(100 * size / baseline)}% smaller)"
    return "quiet", f"{size} B, no explanation markers"


def _run(reference: Path, breakages: Sequence[str], *, auth: str, data_dir: str, web_dir: str,
         radar_dir: str, baseline: dict[str, int] | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    """Load every page against one prepared copy and return the rows."""
    target = _copy(reference)
    applied: list[str] = []
    try:
        applied = [_break(target, spec) for spec in breakages]
        os.environ["MEDRADAR_REFERENCE_DB"] = str(target)
        from medradar.product.api import create_app

        app = create_app(data_dir=data_dir, web_dir=web_dir, radar_dir=radar_dir)
        rows = []
        for path, query in PAGES:
            status, body = asyncio.run(_get(app, path, query, auth))
            verdict, detail = _verdict(status, body, (baseline or {}).get(path))
            rows.append({"page": path, "query": query, "status": status,
                         "verdict": verdict, "detail": detail, "bytes": len(body)})
        return rows, applied
    finally:
        target.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--radar-dir", default="/srv/medradar/data/radar")
    parser.add_argument("--data-dir", default="/srv/medradar/data/fda")
    parser.add_argument("--web-dir", default="/srv/medradar/radar/app/web/dist")
    parser.add_argument("--breakage", action="append", default=[], metavar="TABLE.COLUMN")
    parser.add_argument("--password", default=os.environ.get("MEDRADAR_ALPHA_PASSWORD", "medradar-2026"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--baseline", action="store_true",
                        help="run the healthy copy too and report shrinkage (implied by --breakage)")
    args = parser.parse_args()

    source = Path(args.reference)
    if not source.is_file():
        raise SystemExit(f"no reference at {source}")
    os.environ.setdefault("MEDRADAR_RADAR_DIR", args.radar_dir)
    auth = "Basic " + base64.b64encode(f"alpha:{args.password}".encode()).decode()

    baseline: dict[str, int] = {}
    if args.baseline or args.breakage:
        # The healthy page sizes, so shrinkage can be judged instead of eyeballed.
        base_rows, _ = _run(source, [], auth=auth, data_dir=args.data_dir, web_dir=args.web_dir,
                            radar_dir=args.radar_dir)
        baseline = {row["page"]: row["bytes"] for row in base_rows}
        for row in base_rows:
            print(f"baseline {row['page']:12} {row['bytes']:>7} B", file=sys.stderr)

    rows, applied = _run(source, args.breakage, auth=auth, data_dir=args.data_dir,
                         web_dir=args.web_dir, radar_dir=args.radar_dir, baseline=baseline)
    for note in applied:
        print(f"broke {note}", file=sys.stderr)

    if args.json:
        print(json.dumps({"breakages": applied, "baseline": baseline, "rows": rows},
                         ensure_ascii=False, indent=2))
    else:
        print(f"{'page':12} {'status':6} {'verdict':8} detail")
        for row in rows:
            print(f"{row['page']:12} {row['status']:<6} {row['verdict']:8} {row['detail']}")
    bad = [row for row in rows if row["verdict"] in ("crash", "shrank", "odd")]
    print(f"\n{len(bad)} problem(s) of {len(rows)}", file=sys.stderr)
    return len(bad)


if __name__ == "__main__":
    raise SystemExit(main())
