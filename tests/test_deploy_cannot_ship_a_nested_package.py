"""A layout mistake must fail the deploy, not take the site down for eight minutes.

2026-12-12 (round 313), measured on the host:

    medradar-radar-web: activating (crash loop) · curl http://127.0.0.1:8791/ → HTTP 000
    journal: /srv/medradar/radar-venv/bin/python: Error while finding module specification for
             'medradar.product.web' (ModuleNotFoundError)

The release tree held the package **one level too deep**:

    releases/intel-v4-.../medradar/medradar/__init__.py    ← actual
    releases/intel-v4-.../medradar/__init__.py             ← what the editable finder expects

Every scanner in that release also failed to import (`13 of 14 tools/ops/scan_*.py`), and the
ledger happily recorded `ok: false, found: 0` — so the *nightly* half of the product was down while
`deploy_release` printed 「已发布并通过校验」.

Two guards now live in `tools/deploy_release.sh`, and this test keeps them there:

1. **Flatten**: if the package arrived nested, move it up and say so.
2. **Import smoke**: `python -c "import medradar.product.web"` from the release root; on failure the
   script exits non-zero *before* restarting the service and *before* recording DEPLOY_SHA.
"""

from __future__ import annotations

import pathlib

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "tools" / "deploy_release.sh"


def _text() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def test_the_script_flattens_a_nested_package():
    text = _text()
    assert "medradar/medradar" in text
    assert "抬正" in text


def test_the_script_imports_the_web_module_before_restarting():
    text = _text()
    assert "import medradar.product.web" in text
    # 冒烟必须在 restart 之前
    smoke = text.index("import medradar.product.web")
    restart = text.index('systemctl restart "$SERVICE"')
    assert smoke < restart


def test_a_failed_smoke_stops_the_deploy():
    text = _text()
    i = text.index("import medradar.product.web")
    window = text[i:i + 700]
    assert "exit 3" in window or "exit 1" in window, window[-200:]


def test_the_flatten_guard_runs_before_the_import_smoke():
    text = _text()
    assert text.index("medradar/medradar") < text.index("import medradar.product.web")
