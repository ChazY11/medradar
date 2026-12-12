"""R112: 「静默」是三种不同的事故，处理方式相反 - and the run history says which is which.

R111 flagged 7 sources. Reading every `sync_run` row (all statuses, not just OK) and the failure kinds separates them into
three causes that need opposite responses:

```
draeger_official  failing:ACCESS_REFUSED  运行 7/8 次   ← 局里明确拒绝，不该再打
openalex          failing:RATE_LIMITED    运行 1/2 次   ← 限速，该降频
europepmc         failing:HTTP_ERROR      运行 26/27 次 ← 503 瞬时故障
news_medcity      never-scheduled         运行 0/0 次   ← 从来没被调度过
health_canada     never-scheduled         运行 0/0 次   ← 同上
openfda_maude     stopped-scheduled       运行 2/2 次   ← 调度停了
openfda_recall    stopped-scheduled      运行 21/21 次  ← 调度停了
```

**Treating these as one 「静默」 would have sent the next round to fix the wrong thing**: `news_medcity` needs a schedule
entry, `draeger_official` needs to stop being retried, and `openfda_recall` needs its timer re-armed - three different
files, three different fixes.
"""
from __future__ import annotations

from tools.ops.source_silence_audit import cause


def test_a_source_that_never_ran_has_no_schedule_not_a_failure():
    assert cause(verdict_label="silent", runs_total=0, last_status=None,
                 failure_kind=None) == "never-scheduled"


def test_a_refusal_is_named_with_its_kind():
    assert cause(verdict_label="silent", runs_total=8, last_status="FAILED",
                 failure_kind="ACCESS_REFUSED") == "failing:ACCESS_REFUSED"


def test_a_rate_limit_is_named_with_its_kind():
    assert cause(verdict_label="silent", runs_total=2, last_status="PARTIAL",
                 failure_kind="RATE_LIMITED") == "failing:RATE_LIMITED"


def test_a_failure_without_a_kind_is_still_a_failure():
    assert cause(verdict_label="silent", runs_total=3, last_status="FAILED",
                 failure_kind=None) == "failing:unknown"


def test_a_source_with_past_success_and_no_failure_has_a_stopped_schedule():
    assert cause(verdict_label="stale-history", runs_total=21, last_status="OK",
                 failure_kind=None) == "stopped-scheduled"


def test_healthy_and_disabled_sources_have_no_cause():
    assert cause(verdict_label="ok", runs_total=99, last_status="OK", failure_kind=None) == "none"
    assert cause(verdict_label="disabled", runs_total=0, last_status=None,
                 failure_kind=None) == "none"
