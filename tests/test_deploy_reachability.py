"""Every file under `deploy/` must have a way to reach the box.

Three rounds in a row (80, 81, 82) found the same shape in different places:

    round 80   the health probe's spa_index check was wrong        -> fixed in the file
    round 81   the deploy loop globbed *.sh, so radar_health.py     -> never shipped
    round 82   deploy/ops also holds units, which no loop copied    -> never installed

Each time the fix was right and the delivery was missing. Nothing in the repository asked the question
"how does this file get to `/srv/medradar`", so the answer was nobody's job.

This test asks it. A file under `deploy/` must be either

* matched by a glob in `tools/deploy_release.sh`, or
* listed in the live-path map in `tools/deploy_drift.py`, or
* named in `DOCUMENTED_EXCEPTIONS` below with a reason.

The exception list is the point where a human writes down "this one is applied by hand" - which is at
least a decision, instead of an omission nobody can see.
"""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: `deploy/` entries that deliberately have no automated delivery. Each one needs a reason, and a
#: reason that stops being true should be moved out of here rather than left as a comment.
DOCUMENTED_EXCEPTIONS: dict[str, str] = {
    "deploy/systemd/pipeline.env.example": "a template a human fills in; never installed as-is",
    "deploy/ops/Caddyfile.radar":
        "applied through the Tencent console click; the drift map watches the copy under "
        "radar/app/deploy/ops/ but the /etc/caddy/Caddyfile edit is manual",
}

#: Files that reach the box as part of the release tree itself rather than by being copied out of it.
RELEASE_TREE = re.compile(r"^deploy/(intel|scripts)/")


def _globs() -> list[str]:
    """Every `$RELEASE/deploy/...` glob that deploy_release.sh iterates over."""
    text = (ROOT / "tools" / "deploy_release.sh").read_text(encoding="utf-8")
    # The shell writes `"$RELEASE"/deploy/ops/*.sh "$RELEASE"/deploy/ops/*.py;` - the glob can be
    # followed by a quote, a semicolon or a backtick depending on where it sits, and a pattern that
    # kept the punctuation matched nothing while looking fine. Strip all three.
    found = re.findall(r'(deploy/[^\s"`;]*)', text)
    return sorted({item for item in found if "*" in item})


def _drift_paths() -> set[str]:
    """The repo-relative side of every entry in deploy_drift.py's live-path map."""
    text = (ROOT / "tools" / "deploy_drift.py").read_text(encoding="utf-8")
    return set(re.findall(r'"(deploy/[^"]+)"', text))


def test_every_deploy_file_has_a_route_to_the_box():
    globs = _globs()
    assert globs, "deploy_release.sh should glob something under deploy/"

    drift = _drift_paths()
    unreachable: list[str] = []
    for path in sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "deploy").rglob("*")
                       if p.is_file() and "__pycache__" not in p.parts):
        if path in DOCUMENTED_EXCEPTIONS:
            continue
        if path in drift:
            continue
        if RELEASE_TREE.match(path):
            continue
        if any(fnmatch.fnmatch(path, pattern) for pattern in globs):
            continue
        unreachable.append(path)

    assert unreachable == [], (
        "these files sit under deploy/ with no way to reach the box - add a glob to "
        "deploy_release.sh, a live path to deploy_drift.py, or an entry to "
        "DOCUMENTED_EXCEPTIONS with a reason: %s" % unreachable)


def test_the_exception_list_does_not_outlive_its_files():
    """A stale exception hides the next file that needs one."""
    stale = [path for path in DOCUMENTED_EXCEPTIONS if not (ROOT / path).exists()]
    assert stale == [], "DOCUMENTED_EXCEPTIONS names files that no longer exist: %s" % stale


def test_the_globs_actually_match_something():
    """A glob that matches nothing is a copy step that silently does nothing."""
    import glob as _glob

    for pattern in _globs():
        matches = _glob.glob(str(ROOT / pattern))
        assert matches, "deploy_release.sh globs %r but it matches no file" % pattern
