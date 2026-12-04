"""A digest of `tests/`, so a deployment can prove its test suite belongs to its code.

Round 54 of the 200-round programme. `check sensitivity` asks "does any test prove this check can actually fail", and it refused to answer on the
deployment with a good reason: the release may ship **no** tests, or an **old copy** - and both look like a measurement. Measured: a release with no
`tests/` reported 6/16 from nothing; one carrying a stale copy reported 6/16 from tests that no longer describe the code.

The digest makes that answerable without git on the box: the deploy writes the digest of the `tests/` it packed, the deployment recomputes it from
the extracted directory, and if the two agree then these are exactly the tests shipped with this code.

Definition - both sides must compute it identically, so it lives here and nowhere else:

    sha256 over the lines "<relative posix path>\\0<sha256 of file bytes>\\n", files sorted by path, only files under tests/

Nothing about the definition is clever on purpose: it does not depend on timestamps, on git, or on the order the filesystem returns entries.
"""
from __future__ import annotations

import hashlib
from pathlib import Path


def tests_digest(root: str | Path) -> str:
    """Digest every regular file under `<root>/tests`, or "" when there is no test directory."""
    # Round 54, last one: the digest depended on **how the root was passed**. `tests_digest(".")` and `tests_digest("/abs/path")` produced
    # different relative paths for the same file (`./tests/x.py` versus `tests/x.py`), so the pack (called with ".") and the deployment (called
    # with an absolute ROOT) could never agree - while every per-file hash matched, which is what made this look like a content problem for three
    # rounds of checking. Resolve both sides before subtracting.
    base = Path(root).resolve()
    tests = base / "tests"
    if not tests.is_dir():
        return ""
    lines: list[str] = []
    for path in sorted(tests.rglob("*")):
        if not path.is_file():
            continue
        # Round 54, after a digest that would not match no matter how often I deployed: the walk included `__pycache__/*.pyc`, which are build
        # artifacts. My working tree had 211 of them, the deployment regenerated its own, and the digests could never agree. A receipt must cover
        # what a person wrote, not what an interpreter produced.
        if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        relative = path.resolve().relative_to(base).as_posix()
        lines.append(f"{relative}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n")
    if not lines:
        return ""
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="tests_digest", description="Print the digest of tests/ (see tools/tests_digest.py)")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    digest = tests_digest(args.root)
    print(digest or "说不了：没有 tests/ 目录")
    return 0 if digest else 3


if __name__ == "__main__":
    raise SystemExit(main())
