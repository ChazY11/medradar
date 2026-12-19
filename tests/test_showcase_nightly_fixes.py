"""SHOWCASE-001 #1339: nightly specialty log filenames are sanitized and unreadable live files are not drift."""
from __future__ import annotations

import pathlib

import tools.deploy_drift as dd


def test_specialty_log_filename_is_sanitized():
    root = pathlib.Path(__file__).resolve().parents[1]
    body = (root / "deploy" / "preprint_nightly.sh").read_text(encoding="utf-8")
    assert "step_papers_$spec.log" not in body
    assert "_spec_file=$(printf '%s' \"$spec\" | tr -c 'A-Za-z0-9_.-' '_')" in body
    assert "_papers_log=\"$WORK/step_papers_${_spec_file}.log\"" in body


def test_unreadable_live_file_is_not_reported_as_drift(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "deploy" / "x.rules"
    target.parent.mkdir(parents=True)
    target.write_text("same", encoding="utf-8")
    live = tmp_path / "secret.rules"
    live.write_text("same", encoding="utf-8")
    monkeypatch.setattr(dd, "MANIFEST", {str(live): "deploy/x.rules"})
    real_read = dd._read
    def fake_read(path):
        if str(path) == str(live):
            raise PermissionError("root-only directory")
        return real_read(path)
    monkeypatch.setattr(dd, "_read", fake_read)
    rows = dd.compare(repo)
    assert rows[0]["state"] == "unreadable"
