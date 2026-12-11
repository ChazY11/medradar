"""The autonomous loop's gates, pinned by tests.

Why this file exists
--------------------
`tools/ops/evo/evo_loop.py` runs unattended for hundreds of rounds: it writes code, runs
tests, opens pull requests and deploys. Every promise it makes about *not* doing something
is therefore a promise nobody is watching. These tests are the watcher.

Each one names the measurement that made it necessary (rounds 3-38 of the autonomous run
on 2026-12-11), so a future reader can tell a real gate from a decorative one.
"""

from __future__ import annotations

import ast
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOOP = ROOT / "tools" / "ops" / "evo" / "evo_loop.py"


def _module():
    spec = importlib.util.spec_from_file_location("evo_loop_for_tests", LOOP)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _source() -> str:
    return LOOP.read_text(encoding="utf-8")


def test_the_loop_parses_and_keeps_its_bounded_default():
    ast.parse(_source())
    module = _module()
    assert module.MAX_TOTAL_ROUNDS == 1000


def test_a_removal_of_a_test_function_is_refused():
    """Round 5: the first guard treated *any* `--- a/tests/...` as a deletion, so it also
    refused legitimate test edits. The rule now looks at what is actually lost."""
    module = _module()
    refusal = module.guard_edits({"edits": [
        {"path": "tests/test_x.py", "find": "def test_a():\n    assert 1\n", "replace": ""},
    ]})
    assert refusal, "removing a test function must be refused"


def test_dropping_assertions_is_refused():
    module = _module()
    refusal = module.guard_edits({"edits": [
        {"path": "tests/test_x.py", "find": "assert a\nassert b\n", "replace": "assert a\n"},
    ]})
    assert "断言" in refusal


def test_writing_a_credential_file_is_refused():
    module = _module()
    for path in (".env", "ops/.deepseek", "x/.ghtoken"):
        assert module.guard_edits({"edits": [{"path": path, "create": "secret"}]}), path


def test_an_edit_whose_find_is_empty_or_identical_is_refused():
    module = _module()
    assert module.guard_edits({"edits": [{"path": "a.py", "find": "", "replace": "x"}]})
    assert module.guard_edits({"edits": [{"path": "a.py", "find": "same", "replace": "same"}]})


def test_a_legitimate_test_addition_passes_the_guard():
    """The other half of round 5: an over-strict guard stalls the loop on valid work."""
    module = _module()
    assert module.guard_edits({"edits": [
        {"path": "tests/test_new.py", "create": "def test_x():\n    assert True\n"},
    ]}) == ""


def test_apply_edits_requires_a_unique_anchor(tmp_path, monkeypatch):
    """Round 8: a `find` that matches 0 or 2 times must be refused, not guessed."""
    module = _module()
    target = tmp_path / "sample.py"
    target.write_text("value = 1\nvalue = 2\n", encoding="utf-8")
    monkeypatch.setattr(module, "REPO", tmp_path)
    ok, detail = module.apply_edits({"edits": [
        {"path": "sample.py", "find": "value = ", "replace": "value = 9\nvalue = "},
    ]})
    assert not ok and "命中" in detail
    ok2, _ = module.apply_edits({"edits": [
        {"path": "sample.py", "find": "value = 2\n", "replace": "value = 3\n"},
    ]})
    assert ok2 and target.read_text(encoding="utf-8") == "value = 1\nvalue = 3\n"


def test_the_prompt_carries_the_cooldown_and_the_done_list():
    """Rounds 27-28: the same already-failed task was retried twice with the same result.
    Rounds 9-11: the model re-proposed changes that were already merged into main."""
    source = _source()
    assert "冷却名单" in source
    assert "已经做完的事" in source
    assert "failure_block" in source


def test_the_loop_never_pushes_main_and_always_opens_a_pr():
    source = _source()
    assert 'BRANCH_PREFIX = "evo/round-"' in source
    assert '"/pulls"' in source
    assert "merge_method" in source
    # A direct push to main would appear as a push whose ref is main; the only push in the
    # file must name the round branch.
    pushes = [line.strip() for line in source.splitlines() if '"push"' in line]
    assert pushes, "the loop must push somewhere"
    assert all("branch" in line or "-u" in line for line in pushes), pushes


def test_deploy_is_retried_because_the_link_drops():
    """Rounds 31-37: `scp: Connection closed` on a 28 MB tarball, while the same command by
    hand succeeded minutes later. That is a link blip, not a code defect."""
    source = _source()
    assert 'run(["ssh", "tc", "true"]' in source
    assert "for attempt in (1, 2, 3)" in source
