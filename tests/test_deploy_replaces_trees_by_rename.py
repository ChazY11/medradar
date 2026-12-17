from __future__ import annotations

from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "deploy_release.sh"


def test_deploy_swaps_trees_by_rename_instead_of_deleting_the_live_tree_first():
    text = SCRIPT.read_text(encoding="utf-8")
    assert 'rm -rf "$RELEASE/$tree"' not in text, "live tree must not be deleted before the staged move"
    assert 'OLD="$RELEASE/.old-$tree-$$"' in text
    assert 'mv "$RELEASE/$tree" "$OLD"' in text
    assert 'mv "$STAGE/$tree" "$RELEASE/$tree"' in text
    assert 'rm -rf "$OLD" 2>/dev/null || true' in text
