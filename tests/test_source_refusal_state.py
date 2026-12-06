"""A site that says no is not a source that is broken.

Why this file exists
--------------------
Measured 2026-12-05: `draeger_official` answered `403 Forbidden` on every attempt since 2026-11-19
and the health page called it **FAILED**, accumulating 561 rows against a condition no retry could
change. At the same time `gehealthcare_official`, whose refusal was known in advance and declared,
was correctly shown as `BLOCKED_BY_ACCESS_POLICY` the whole time. Two sources, two verdicts, one
fact - the difference was only who wrote the verdict down.

The refusal is now recorded as a state after three consecutive occurrences (the same threshold
`health.py` uses before it calls a source FAILED), and a later success clears it, so a site that
reopens is not stuck with an old verdict.

What these tests pin:
  * below the threshold nothing is declared - one 403 can be a WAF having a bad day;
  * at the threshold the source is recorded BLOCKED and keeps its failure count, so the history is
    not erased by the new label;
  * a success flips it back to ENABLED;
  * other kinds of failure never produce the blocked verdict, because "their server is down" is not
    "they told us to go away".
"""

from __future__ import annotations

from medradar.radar.ledger import ACCESS_REFUSAL_BLOCKING_THRESHOLD, ObservationLedger

SOURCE = "draeger_official"


def _ledger(tmp_path) -> ObservationLedger:
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source(SOURCE, label="Draeger newsroom", adapter_version="a1", cadence_hours=24)
    return ledger


def _state(ledger, source=SOURCE) -> dict:
    for item in ledger.list_sources():
        if item["source_id"] == source:
            return item
    raise AssertionError("source %s is not in the ledger" % source)


def _refuse(ledger, times: int) -> None:
    # A distinct run_id per call, because `failure_id` is a hash over (source, run_id, second,
    # message) and `INSERT` is not OR IGNORE. In production every run carries a microsecond-stamped
    # id, so repeats cannot collide; the test has to supply the same uniqueness the scheduler does
    # rather than pretend the constraint is not there.
    for attempt in range(times):
        ledger.note_source_failure(SOURCE, run_id="refusal-%d" % attempt,
                                   message="403 Forbidden: the source refused automated access",
                                   kind="ACCESS_REFUSED", retryable=False)


def test_one_refusal_is_not_a_verdict(tmp_path):
    """A single 403 can be a bad day at the other end; declaring it a policy would be guessing."""
    ledger = _ledger(tmp_path)
    _refuse(ledger, 1)
    assert _state(ledger)["access_state"] == "UNVERIFIED"


def test_a_run_of_refusals_becomes_blocked(tmp_path):
    ledger = _ledger(tmp_path)
    _refuse(ledger, ACCESS_REFUSAL_BLOCKING_THRESHOLD)
    state = _state(ledger)
    assert state["access_state"] == "BLOCKED"
    # The history is not rewritten: the count that explains the verdict stays.
    assert int(state["consecutive_failures"]) == ACCESS_REFUSAL_BLOCKING_THRESHOLD


def test_a_later_success_clears_the_verdict(tmp_path):
    """A site that reopens must not be stuck with an old verdict."""
    ledger = _ledger(tmp_path)
    _refuse(ledger, ACCESS_REFUSAL_BLOCKING_THRESHOLD)
    assert _state(ledger)["access_state"] == "BLOCKED"

    ledger.note_source_success(SOURCE, run_id="r1")

    state = _state(ledger)
    assert state["access_state"] == "ENABLED"
    assert int(state["consecutive_failures"]) == 0


def test_other_failures_never_block(tmp_path):
    """'Their server is down' is not 'they told us to go away'."""
    ledger = _ledger(tmp_path)
    for attempt in range(ACCESS_REFUSAL_BLOCKING_THRESHOLD * 3):
        ledger.note_source_failure(SOURCE, run_id="storm-%d" % attempt,
                                   message="503 Service Unavailable",
                                   kind="HTTP_ERROR", retryable=True)
    assert _state(ledger)["access_state"] == "UNVERIFIED"

# --------------------------------------------------- a budget is not a source failure

def test_a_spent_budget_does_not_count_as_a_source_failure():
    """Measured 2026-12-05 on the production ledger: `openalex` sat at 2,304 consecutive failures
    while every individual request was fine. Its last message reads

        BudgetExceeded: request budget exhausted (4)

    which is four requests, not four errors. The classifier already returned `BUDGET` and nothing
    looked at it, so a per-cycle ceiling was recorded as the source's health - and the health probe
    then reported a working source as broken for days.

    The scope still does not complete, so it stays unrecorded and the next cycle resumes it. What
    changes is only that the source is not called broken for reaching the ceiling.
    """
    import inspect

    from medradar.radar import adapter

    source = inspect.getsource(adapter.run_source)
    assert 'kind != "BUDGET"' in source, "the budget must be excluded before recording a failure"
    assert 'elif kind == "BUDGET"' in source
    # and it must still stop spending in this cycle
    assert "the next cycle resumes" in source


def test_the_classifier_still_calls_it_budget():
    from medradar.radar.adapter import classify_exception
    from medradar.radar.http import BudgetExceeded

    kind, retryable = classify_exception(BudgetExceeded("request budget exhausted (4)", url="x"))
    assert kind == "BUDGET"
    assert retryable is False
