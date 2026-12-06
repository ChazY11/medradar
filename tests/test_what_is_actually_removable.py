r"""What is actually removable, measured - and what is not.

Round 398, 20-round page-performance block, the 「删点部分代码」 strand. The founder's wording was 删点部分代码, so the
round started by measuring how much there is, rather than assuming a 12,776-line file is full of waste.

**Duplicated function bodies across `pages.py`:** 296 functions, and **2** pairs whose bodies are byte-identical -
`_epoch` and `_recency_pct`, each defined twice inside different parent functions. Those are closures serving two
callers, not dead code; deleting either would break a caller. **8 lines, none removable.**

**An earlier attempt reported 「4 个重名函数」 and was wrong about its subject:** it walked the whole `ast` and compared
names, which conflates same-named helpers in different functions. At module level there are **zero** duplicates.

**Unused imports:** across six files, the only genuinely unused names were `hashlib` and `timezone` in
`tools/voices_collect.py`. `from __future__ import annotations` appears in the same scan and is **not** an unused import -
it is a compiler directive, and removing it would change how every annotation in those files is evaluated. The scan
reports it, the fix must not touch it.

**Module-level private functions defined and never called anywhere in the repo (939 `.py` files scanned, occurrence
count == 1):** `_absent_only` (4 lines) and `_attachment` (16), both deleted in round 391.

So the total genuinely removable code found across this block is **20 lines of dead functions plus 2 unused imports**.
That is the honest answer to 删点部分代码: the file is long because it does many things, not because it repeats itself.
"""

from __future__ import annotations

import ast
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PAGES = ROOT / "medradar" / "radar" / "pages.py"
VOICES = ROOT / "tools" / "voices_collect.py"


def test_pages_has_no_module_level_duplicate_function_names():
    """The measurement that corrected an earlier report of 「4 个重名函数」."""
    tree = ast.parse(PAGES.read_text(encoding="utf-8"))
    names = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    assert len(names) == len(set(names)), "a module-level function is defined twice"


def test_the_two_identical_bodies_are_closures_and_must_stay():
    """`_epoch` and `_recency_pct` are each defined twice, inside different parents; both callers need theirs."""
    source = PAGES.read_text(encoding="utf-8")
    for name in ("_epoch", "_recency_pct"):
        # Any positive indent means nested; zero means module level. Asserting a specific width would break the day
        # someone re-indents, without saying anything about whether the closure is needed.
        spots = re.findall(rf"^(\s*)def {name}\(", source, re.M)
        assert len(spots) >= 2, f"{name} should have two definitions"
        assert all(len(indent) > 0 for indent in spots), f"{name} must not be module level"


def test_voices_collect_has_no_unused_standard_library_imports():
    text = VOICES.read_text(encoding="utf-8")
    assert "import hashlib" not in text
    assert "timezone" not in text.split("from datetime")[1].split("\n")[0]


def test_the_future_import_is_not_treated_as_unused():
    """A scan that reports it is playing a part; a fix that removes it breaks every annotation in the file."""
    assert VOICES.read_text(encoding="utf-8").startswith("#!/usr/bin/env python3")
    assert "from __future__ import annotations" in VOICES.read_text(encoding="utf-8")


def test_the_two_dead_functions_from_round_391_are_still_gone():
    text = PAGES.read_text(encoding="utf-8")
    assert "def _absent_only(" not in text
    assert "def _attachment(" not in text
