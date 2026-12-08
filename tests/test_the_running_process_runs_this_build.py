r"""Is the running service running the code that is on disk?

Round 438. **This cost three rounds in one session**, each ending the same way: the build on disk was correct, the
tests were green, the deploy said it succeeded, `systemctl restart` came back fine - and the page served the previous
build.

Every check that was run answered a different question:

| check | what it actually says |
| --- | --- |
| `/proc/<pid>/root/.../pages.py` | what the file **on disk** contains |
| a fresh interpreter importing the module | what the file on disk contains |
| `systemctl is-active` | that *a* process is up, not which bytes it has |
| post-restart `curl` of the page | what the page says, which is the symptom, not the cause |

The check that would have caught it every time compares two timestamps: **the process started before the newest source
file was written, so it cannot be running it.**

`tools/deploy_freshness.py` is that check, and `deploy_release.sh` now runs it in `[5/5]` and fails the deploy when
the answer is "older build". Exit 2 ("cannot answer") is deliberately not a pass: an unanswerable check that reports
success is exactly how this defect survived three deploys.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_SPEC = importlib.util.spec_from_file_location("deploy_freshness_under_test", ROOT / "tools" / "deploy_freshness.py")
df = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(df)


def test_a_missing_unit_is_not_a_pass():
    """Exit 2, not 0: 「cannot tell」 must never read as 「fine」."""
    code, message = df.check(ROOT / "medradar", "definitely-not-a-unit.service")
    assert code == 2
    assert "no MainPID" in message


def test_it_finds_the_newest_source_and_ignores_tests():
    newest = df._newest_source(ROOT / "medradar")
    assert newest is not None
    mtime, name = newest
    assert name.endswith(".py")
    assert "tests" not in name.split("/")


def test_it_ignores_pycache():
    newest = df._newest_source(ROOT / "medradar")
    assert newest is not None
    assert "__pycache__" not in newest[1]


def test_the_deploy_script_runs_it():
    script = (ROOT / "tools" / "deploy_release.sh").read_text(encoding="utf-8")
    assert "deploy_freshness.py" in script
    assert "进程跑的不是刚部署的代码" in script


def test_the_message_names_what_to_do():
    """A check that says 「stale」 without saying 「restart the unit」 leaves the reader to work it out."""
    source = (ROOT / "tools" / "deploy_freshness.py").read_text(encoding="utf-8")
    assert "restart {unit} after the files are in place" in source
