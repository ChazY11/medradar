"""Record when a relay address first answered after it was issued.

Round 149's page said, correctly, that this number did not exist: the history file is written when the URL changes, and nothing recorded
when the new URL first worked. This is that producer.

    python tools/entry_first_ok.py --once          # exit 0 recorded or already known, 3 cannot check

Run it from a timer every couple of minutes. It looks at the **newest** row of `public_url_history.tsv`; if that URL has no row in
`entry_first_ok.jsonl`, it probes once and writes `{url, issued_at, first_ok_at, seconds}` on success. Idempotent by URL, so repeated
runs cost one request per address at most.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = "/srv/medradar/data/radar"
AUTH = ("alpha", "medradar-2026")


def _read_history(radar: Path) -> list[tuple[str, str]]:
    path = radar / "public_url_history.tsv"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rows: list[tuple[str, str]] = []
    for line in lines:
        stamp, _, url = line.partition("\t")
        if stamp and url.strip():
            rows.append((stamp.strip(), url.strip()))
    return rows


def _known(log: Path) -> set[str]:
    try:
        return {str(json.loads(line).get("url") or "") for line in log.read_text(encoding="utf-8").splitlines()
                if line.strip()}
    except (OSError, ValueError):
        return set()


def _append(log: Path, row: dict) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _prune(log: Path, keep: int = 4000) -> None:
    """A two-minute timer writes ~720 rows a day; the file is small but not free, and old attempts stop being evidence."""
    try:
        lines = log.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    if len(lines) <= keep:
        return
    log.write_text("\n".join(lines[-keep:]) + "\n", encoding="utf-8")


def _seconds_between(issued: str, answered: str) -> float:
    from datetime import datetime

    def parse(text: str) -> datetime:
        return datetime.fromisoformat(text.strip().replace("Z", "+00:00"))

    try:
        return (parse(answered) - parse(issued)).total_seconds()
    except ValueError:
        return float("nan")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar", default=RADAR)
    parser.add_argument("--once", action="store_true", help="probe once and exit (the timer's mode)")
    parser.add_argument("--timeout", type=float, default=20.0)
    args = parser.parse_args(argv)

    radar = Path(args.radar)
    history = _read_history(radar)
    if not history:
        print(f"  说不了：{radar / 'public_url_history.tsv'} 没有地址记录")
        return 3
    issued, url = history[-1]
    log = radar / "entry_first_ok.jsonl"
    if url in _known(log):
        print(f"  这个地址已经记过首次应答：{url}")
        return 0

    token = base64.b64encode(f"{AUTH[0]}:{AUTH[1]}".encode()).decode()
    request = urllib.request.Request(url, headers={"Authorization": f"Basic {token}"})
    started = time.time()

    def _note_failure(reason: str) -> None:
        """Record the attempt even when it fails.

        Round 151: only successes were written, so 「首次可用 392 秒」 arrived with no way to see whether that was the first probe or the
        ninth. The failures are what make the wait legible - and they are also the only evidence that the probe was running at all
        during the six minutes before it answered.
        """
        row = {"url": url, "issued_at": issued,
               "attempt_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "ok": False, "reason": reason, "seconds": None}
        _append(log, row)
        _prune(log)

    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            if response.status != 200:
                _note_failure(f"status {response.status}")
                print(f"  还没有应答成功（{response.status}），下次再试")
                return 0
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        _note_failure(type(error).__name__)
        print(f"  还没有应答成功（{type(error).__name__}），下次再试")
        return 0

    answered = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    seconds = _seconds_between(issued, answered)
    row = {"url": url, "issued_at": issued, "first_ok_at": answered, "ok": True,
           "seconds": None if seconds != seconds else round(seconds, 1),
           "probe_seconds": round(time.time() - started, 2)}
    _append(log, row)
    _prune(log)
    print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
