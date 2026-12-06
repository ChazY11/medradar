r"""P0: `governance.yml` did not parse, so none of its jobs had ever run.

Found on the way to fixing a doc count. Measured 2026-12-06 with `gh` against the real repository:

    gh run list --limit 6
      name ".github/workflows/governance.yml"   conclusion **failure**   (every push, six in a row)
      name "ci"                                 conclusion success

    gh run view 47588515563 --json jobs
      conclusion: failure
      **jobs: 0**

**`jobs: 0` is the signature of a workflow GitHub could not load at all.** The run's name shows as the file path rather
than `governance`, which is what happens when `name:` is never read.

Root cause, one missing pair of quotes:

    line  38  - name: "Check out the repository (full history: the gate resolves origin/main)"    quoted ✓
    line 158  - name: Check out the repository (full history: drift resolves origin/main)          unquoted ✗

An unquoted `: ` inside a plain scalar is invalid YAML. Line 38 is the same sentence, quoted. Someone edited line 158
- changing 「the gate」 to 「drift」 - and dropped the quotes with the edit.

**So `state`, `views`, `frozen`, `licence`, `links`, `rule-audit` and `kernel` have not run in CI for at least ten
commits** (`git show HEAD~10:...` fails to parse too), and the `tool-index` job added in round 352 joined a dead file.

That is a P0 by the repository's own rule: 「A red pipeline is a P0, not a background annoyance」. After quoting the
line, all five workflows parse and `governance.yml` reports **8** jobs.

**And a correction to my own first reading**: `ci.yml` has **5** job keys but **7** jobs in a run, because the matrix
expands `test` into py3.10/3.11/3.12. So the 「7 jobs」 in `AGENTS.md` and gate 3 were right; only
`QUALITY_GATES.md`'s 「governance.yml runs seven jobs」 needed 8 and the new name in its list.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:  # 顶层 import 一个可选依赖，会让整个离线套件在缺 PyYAML 时 ImportError（CI 三个版本都这样红过）。
    import yaml  # noqa: F401
    _HAVE_YAML = True
except ModuleNotFoundError:  # pragma: no cover - 依赖缺失时的路径
    yaml = None
    _HAVE_YAML = False

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
GATES = ROOT / "QUALITY_GATES.md"


import pytest

_NEEDS_YAML = pytest.mark.skipif(
    not _HAVE_YAML,
    reason="PyYAML 未安装：这一项靠它解析 workflow；其余检查不需要 YAML 解析器，应当继续跑",
)


@pytest.mark.skipif(not _HAVE_YAML, reason="PyYAML 未安装：这一项靠它解析 workflow")
def test_every_workflow_parses_as_yaml():
    """This is the check that would have caught the P0: a file GitHub cannot load runs nothing."""
    broken = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        try:
            yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as error:  # noqa: BLE001 - any parse failure is the finding
            broken.append((path.name, str(error).splitlines()[0][:70]))
    assert broken == [], broken


def test_no_unquoted_name_contains_a_colon_space():
    """The exact shape that broke it, checked directly so the reason travels with the rule."""
    bad = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = re.match(r"^\s*(?:-\s+)?name:\s*(.+)$", line)
            if not match:
                continue
            value = match.group(1).strip()
            if value.startswith(("'", '"')):
                continue
            if ": " in value or value.endswith(":"):
                bad.append((path.name, number, line.strip()[:80]))
    assert bad == [], bad


def test_governance_reports_eight_jobs():
    data = yaml.safe_load((WORKFLOWS / "governance.yml").read_text(encoding="utf-8"))
    jobs = list((data.get("jobs") or {}).keys())
    assert len(jobs) == 8, jobs
    assert "tool-index" in jobs


def test_the_doc_count_matches_the_file():
    """`governance.yml runs eight jobs` and then names all eight."""
    text = GATES.read_text(encoding="utf-8")
    data = yaml.safe_load((WORKFLOWS / "governance.yml").read_text(encoding="utf-8"))
    jobs = list((data.get("jobs") or {}).keys())
    line = next(l for l in text.splitlines() if "runs eight jobs" in l or "runs seven jobs" in l)
    assert "eight" in line, line
    for job in jobs:
        assert f"`{job}`" in line, job


def test_the_ci_job_count_is_not_confused_with_its_yaml_keys():
    """`ci.yml` has 5 keys and 7 run-time jobs because the matrix expands `test` three ways."""
    data = yaml.safe_load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"))
    keys = list((data.get("jobs") or {}).keys())
    assert len(keys) == 5, keys
    matrix = ((data["jobs"]["test"].get("strategy") or {}).get("matrix") or {})
    versions = matrix.get("python-version") or []
    assert len(versions) == 3, versions
    assert len(keys) - 1 + len(versions) == 7


def test_the_measurement_including_jobs_zero_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "jobs: 0" in source
    assert "47588515563" in source
    assert "line 158" in source
