r"""Audit follow-up 352 - 117 tools, no index, and now a generated one that CI keeps honest.

Round 15 measured the gap: `tools/*.py` **117**, an index **none**, and the two tools this branch added reachable only
by name. This round closes it with a generated index rather than a hand-kept one, because a hand-kept list of 117
entries drifts the first time a file is renamed.

    $ python tools/governance/gen_tool_index.py
    wrote tools/README.md (13590 bytes)
    -> 117 tools, **77 named** by a document or a test, **40 named by nothing**

**The 40 are listed anyway, with 「否」 in that column.** A row that says 「unreferenced」 is a reading; a row that says
nothing is a decoration - and the whole audit has been about the difference.

    $ python tools/governance/gen_tool_index.py --check
    tools/README.md is current                                    exit 0
    (append one line to tools/README.md)
    tools/README.md is stale - run: …                              exit 1

**And this one goes into CI**, which gate 14 could not: `governance.yml` gains a `tool-index` job that runs
`--check`. It needs nothing but the checkout - no 3.74 GB store, no network. Jobs in that workflow are now eight:
`state · views · frozen · licence · links · tool-index · rule-audit · kernel`.

**The distinction worth keeping between the two new gates**: gate 14 is local because the data is not on a runner;
this is in CI because it needs nothing. Writing both down with the reason is what stops either being counted as
coverage it does not provide.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "tools" / "governance" / "gen_tool_index.py"
INDEX = ROOT / "tools" / "README.md"
WORKFLOW = ROOT / ".github" / "workflows" / "governance.yml"


def _run(*args: str) -> tuple[int, str]:
    result = subprocess.run([sys.executable, "-X", "utf8", str(GEN), *args],
                            capture_output=True, text=True, cwd=str(ROOT))
    return result.returncode, (result.stdout or "") + (result.stderr or "")


def test_the_index_exists_and_says_it_is_generated():
    text = INDEX.read_text(encoding="utf-8")
    assert "这份文件是生成的，不要手改" in text
    assert "gen_tool_index.py" in text


def test_the_index_lists_every_tool():
    text = INDEX.read_text(encoding="utf-8")
    files = sorted(p.name for p in (ROOT / "tools").glob("*.py") if p.name != "__init__.py")
    missing = [name for name in files if f"| `{name}` |" not in text]
    assert missing == [], missing


def test_the_index_is_current():
    code, out = _run("--check")
    assert code == 0, out


def test_drift_is_detected():
    """The property that makes it fittable into CI: a stale file fails."""
    original = INDEX.read_text(encoding="utf-8")
    try:
        INDEX.write_text(original + "\n「漂移」\n", encoding="utf-8")
        code, out = _run("--check")
        assert code == 1, out
    finally:
        INDEX.write_text(original, encoding="utf-8")


def test_the_unreferenced_count_is_printed():
    """40 of 117 named by nothing - the number that makes the index worth having."""
    text = INDEX.read_text(encoding="utf-8")
    assert re.search(r"`tools/\*\.py` \*\*\d+\*\* 个，其中 \*\*\d+\*\* 个被某份文档或某个测试点名", text)


def test_ci_runs_the_check():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "tool-index:" in text
    assert "gen_tool_index.py --check" in text


def test_the_workflow_now_has_eight_jobs():
    text = WORKFLOW.read_text(encoding="utf-8")
    jobs = re.findall(r"^  ([a-z-]+):$", text, re.M)
    assert len(jobs) == 8, jobs
    assert "tool-index" in jobs


def test_the_two_new_gates_are_kept_distinct():
    """Gate 14 is local because the store is not on a runner; this is in CI because it needs nothing."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "no 3.74 GB store, no network" in source
    assert "local because the data is not on a runner" in source


def test_a_bytecode_cache_directory_does_not_make_the_gate_red():
    """The gate was red on every pull request, including ones that never touched `tools/`.

    Measured 2026-12-08: `gen_tool_index.py --check` exited 1 on a detached worktree at
    `origin/main` `8fe0bb12` with no local changes, and on the branch of an outside contributor's
    first PR. Cause: the subdirectory enumeration accepted "any directory that is not dot-prefixed",
    so the index committed on `main` carried a bullet for `__pycache__/` that a bytecode-free CI
    checkout never regenerates.

    This test reproduces the condition rather than the file: create the cache directory, and the
    check must still pass. Before the fix it would have failed here, which is the point.
    """
    cache = ROOT / "tools" / "__pycache__"
    created_here = not cache.exists()
    junk = cache / "junk_for_this_test.cpython-312.pyc"
    try:
        cache.mkdir(exist_ok=True)
        junk.write_bytes(b"B")
        code, out = _run("--check")
        assert code == 0, out
        assert "`__pycache__/`" not in INDEX.read_text(encoding="utf-8")
    finally:
        # Leave the tree exactly as found. In a full-suite run the directory already exists and
        # holds real bytecode, so a plain rmdir() fails on a non-empty directory - which is how
        # this test first passed alone and failed in the suite. Only remove what this test added.
        junk.unlink(missing_ok=True)
        if created_here:
            try:
                cache.rmdir()
            except OSError:
                pass


def test_every_listed_subdirectory_actually_holds_a_module():
    """The rule behind the fix: a subdirectory counts only if it carries a `.py` of its own."""
    text = INDEX.read_text(encoding="utf-8")
    listed = re.findall(r"^- `([A-Za-z0-9_]+)/`$", text, re.M)
    assert listed, "the index lists no subdirectories at all"
    for name in listed:
        assert any((ROOT / "tools" / name).glob("*.py")), name
    for path in (ROOT / "tools").iterdir():
        if path.is_dir() and not path.name.startswith(".") and any(path.glob("*.py")):
            assert path.name in listed, f"{path.name} holds modules but is missing from the index"
