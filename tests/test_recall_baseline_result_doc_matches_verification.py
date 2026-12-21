"""The result document's primary-source section is a claim about an artifact; this keeps the two together.

`docs/radar/RECALL_BASELINE_V0_RESULT.md` §五 quotes five verdict counts, one row per sample event with
its verdict, sample date, nearest primary-source date, signed drift and witness record id, and the
headline 「日期的分母只有 N/M 被一手来源确认」. Every one of those numbers comes from
`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json` (`tools/ops/recall_baseline_verify.py`).

A stale section reads exactly like a regenerated one - the numbers have the same shape either way.
Regenerating the artifact after a sample edit moves the counts and the rows; without this test the
document keeps calling the old verdicts current, which is the same failure
`test_recall_baseline_verify_primary_source.py` guards for the sample sha256 one artefact further out.
"""
from __future__ import annotations

import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_RESULT_FILE = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0_RESULT.md"
_ARTIFACT_FILE = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0_VERIFICATION.json"

_VERDICTS = ("confirmed", "drifted", "not_found", "unverifiable", "error")
_NULL = "—"


def _drift_cell(days: int) -> str:
    """How the §五 table prints a signed day count: "+104 天" / "-19 天", and "0 天" with no sign.

    Zero carries no direction, so the table writes it bare; a nonzero drift must show its sign, because the
    whole point of the column is which side of the sample date the primary source sits on.
    """
    return "0 天" if days == 0 else f"{days:+d} 天"


def _artifact() -> dict:
    return json.loads(_ARTIFACT_FILE.read_text(encoding="utf-8"))


def _section() -> str:
    text = _RESULT_FILE.read_text(encoding="utf-8")
    assert "## 五、" in text, "the result document lost its primary-source verification section"
    return text[text.index("## 五、") :]


def _rows() -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    for line in _section().splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == "事件" or set(cells[0]) == {"-"}:
            continue
        assert cells[0] not in rows, f"the table prints {cells[0]} twice"
        rows[cells[0]] = cells
    return rows


def test_the_summary_line_is_the_artifacts_verdict_counts():
    summary = _artifact()["summary"]
    line = " · ".join(f"{verdict} {summary[verdict]}" for verdict in _VERDICTS)
    assert line in _section(), (
        f"the document does not print the counts the artifact reports ({line}); "
        "regenerate §五 from docs/radar/RECALL_BASELINE_V0_VERIFICATION.json"
    )


def test_the_headline_fraction_is_the_artifacts_confirmed_over_total():
    summary = _artifact()["summary"]
    fraction = f"{summary['confirmed']}/{summary['events']}"
    heading = next(line for line in _section().splitlines() if line.startswith("## 五、"))
    assert fraction in heading, f"the §五 heading should say {fraction}, the artifact's confirmed/total"


def test_every_table_row_matches_the_artifact():
    artifact = _artifact()
    rows = _rows()
    events = {event["id"]: event for event in artifact["events"]}
    assert set(rows) == set(events), "the §五 table and the artifact do not cover the same events"

    for event_id, event in events.items():
        cells = rows[event_id]
        assert len(cells) == 6, f"{event_id}: expected 6 columns, got {cells}"
        _, verdict, sample_date, witness_date, drift, witness_cell = cells
        assert verdict == event["verdict"], f"{event_id}: document says {verdict}, artifact {event['verdict']}"
        assert sample_date == event["sample_date"], f"{event_id}: sample date disagrees with the artifact"

        witness = event.get("witness")
        if witness is None:
            assert (witness_date, drift, witness_cell) == (_NULL, _NULL, _NULL), (
                f"{event_id}: no witness in the artifact, but the row prints {cells[3:]}"
            )
            continue

        assert witness_date == witness["date"], f"{event_id}: witness date disagrees with the artifact"
        assert drift == _drift_cell(event["drift_days"]), (
            f"{event_id}: drift should print as {_drift_cell(event['drift_days'])}, got {drift!r}"
        )
        prefix = f"{witness['record_id']} · "
        assert witness_cell.startswith(prefix), (
            f"{event_id}: the witness cell must start with {prefix!r} (record id is the thing a reader re-fetches)"
        )
        snippet = witness_cell[len(prefix) :]
        assert witness["text"].startswith(snippet), (
            f"{event_id}: the printed device description is not a prefix of the artifact's witness text"
        )
