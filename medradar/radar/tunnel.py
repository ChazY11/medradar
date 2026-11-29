"""What the public tunnel is doing, read from the files the tunnel script writes.

The relay rotates its subdomain and answers 502 for the old address during a reconnect. A reader who hits
that window sees "bad gateway" and has no way to tell it from the service being down, so the state the
script already records is shown next to the data-coverage page.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def state(url_file: Path, history_file: Path, *, limit: int = 5) -> dict[str, Any]:
    """Current address and the last few rotations.

    Files rather than a database: the tunnel runs under /bin/sh and must not need the Python venv to record
    what it did. Absence of either file is reported as `available: False` rather than as an empty address.
    """
    out: dict[str, Any] = {"available": False, "url": "", "history": [], "history_file": str(history_file)}
    try:
        url = url_file.read_text(encoding="utf-8").strip()
    except OSError:
        return out
    if not url:
        return out
    out["available"] = True
    out["url"] = url
    try:
        lines = history_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    events = []
    for line in lines:
        if "\t" not in line:
            continue
        stamp, _, address = line.partition("\t")
        if address.strip():
            events.append({"at": stamp.strip(), "url": address.strip()})
    out["history"] = events[-limit:][::-1]  # newest first
    out["rotations"] = len(events)
    return out

#: The second endpoint: a Cloudflare quick tunnel. Different relay, different reachability, so the page must
#: not present the two as one thing. Measured 2026-11-29: localhost.run answers from the operator's network in
#: China (401 in 0.67 s); trycloudflare resolves to anycast addresses that the same network could not reach.
ENDPOINTS = (
    {"key": "localhost_run", "label": "localhost.run",
     "reach": "中国境内可达（2026-11-24 实测 401）",
     "note": "出站 ssh；免费档会周期性换子域，换的瞬间旧地址回 502。"},
    {"key": "cloudflare_quick", "label": "Cloudflare quick tunnel",
     "reach": "海外可达；中国境内实测不可达",
     "note": "account-less quick tunnel，无 uptime 保证；同样会换子域。"},
)


def endpoints(radar_dir: Path, *, limit: int = 3) -> list[dict[str, Any]]:
    """Both public addresses, each with the network it was verified from.

    Two endpoints existed for days with only one of them on the page: the Cloudflare one was running, answered 401
    without the gate and 200 with it, and nobody could see that it existed. A reader abroad needs exactly that
    address, so hiding it was the wrong half of the choice.
    """
    out: list[dict[str, Any]] = []
    for spec in ENDPOINTS:
        name = "public_url" if spec["key"] == "localhost_run" else "cloudflare_url"
        state_one = state(radar_dir / f"{name}.txt", radar_dir / f"{name}_history.tsv", limit=limit)
        out.append({"key": spec["key"], "label": spec["label"], "reach": spec["reach"],
                    "note": spec["note"], **state_one})
    return out

