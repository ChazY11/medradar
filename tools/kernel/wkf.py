#!/usr/bin/env python3
"""wkf — workflow kernel.

Turn every rule into something a machine can check.

The kernel is a chain, not a filing cabinet:

    real failure -> a measured number -> a rule that cites it
                 -> a gate that exits non-zero -> a ratchet that only rises
                 -> an archaeology note that keeps the wrong answer

Break any link and the rest degrades into documents that drift.

Subcommands
    init      create a minimal skeleton (new projects start with zero rules)
    bind      every rule in CONSTITUTION must cite a real, existing failure
    drift     declared state must agree with the repo and with itself
    ledger    a resolved issue keeps its evidence and its before -> after
    ratchet   a gate threshold may only go up
    measure   record the conditions a number was measured under
    check     bind + drift + ledger + ratchet

Exit codes: 0 all pass, 1 at least one FAIL, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"

# Files that declare *current* state. History files are excluded on purpose:
# LEARNINGS / KNOWN_ISSUES / CHANGELOG are full of before/after pairs and
# comparing their old numbers against today's is a guaranteed false positive.
DECL_FILES = [
    "STATE.yaml",
    "PROJECT_STATE.yaml",
    "GATES.md",
    "QUALITY_GATES.md",
    "AGENTS.md",
    "README.md",
    "README.zh-CN.md",
    "PRODUCT_VISION.md",
]

CONST_NAMES = ["CONSTITUTION.md"]
LEDGER_NAMES = ["LEDGER.md", "KNOWN_ISSUES.md"]
LEARN_NAMES = ["LEARNINGS.md"]

# A rule that scales with the codebase needs a bound; unbounded scans are the
# classic first false positive, so the metric regex demands >= 3 digits.
# [ \t] not \s: a newline between "collected: 1160" and the next line's "passed:"
# once fused two different counts into one false conflict.
# The metric set is deliberately narrow. `rows` and `events` are excluded because
# two tables' row counts are different quantities with the same word, and a check
# that cries wolf gets switched off.
METRIC_RE = re.compile(r"(?<![\w.])(\d[\d,]{2,})[ \t]+(passed|collected|skipped|tests)\b", re.I)
YAML_METRIC_RE = re.compile(r"(?m)^[ \t]*(passed|collected|skipped|tests)[ \t]*:[ \t]*(\d[\d,]*)[ \t]*$", re.I)
# Only prefixes that are unambiguously branches. `docs/`, `research/`, `governance/`
# are far more often directory names, and treating them as branches produced 55 false
# warnings on the first real repository.
BRANCH_RE = re.compile(r"\b((?:feat|fix|hotfix|perf|chore|release)/[A-Za-z0-9][\w.\-/]*[A-Za-z0-9])")
FILE_EXT_RE = re.compile(r"\.(?:md|py|json|ya?ml|svg|png|jpe?g|html|txt|sql|sh|ts|tsx|js|css|toml|cfg|ini|csv|db)$", re.I)
REQUIRE_RE = re.compile(r"--require[\s=]+(\d+)")
REQUIRED_MARK = "WKF:REQUIRED"


@dataclass
class Finding:
    level: str
    rule: str
    message: str
    where: str = ""

    def line(self) -> str:
        w = f"  [{self.where}]" if self.where else ""
        return f"[{self.level}] {self.rule}: {self.message}{w}"


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)

    def add(self, level: str, rule: str, message: str, where: str = "") -> None:
        self.findings.append(Finding(level, rule, message, where))

    def count(self, level: str) -> int:
        return sum(1 for f in self.findings if f.level == level)

    def emit(self, title: str) -> int:
        print(f"\n=== {title} ===")
        if not self.findings:
            print("[PASS] nothing to report")
            return 0
        for f in self.findings:
            print(f.line())
        p, w, x = self.count(PASS), self.count(WARN), self.count(FAIL)
        print(f"-- {p} pass / {w} warn / {x} fail")
        return 1 if x else 0


# --------------------------------------------------------------------- io


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def repo_root(start: Path | None = None) -> Path:
    p = (start or Path.cwd()).resolve()
    for cand in [p, *p.parents]:
        if (cand / ".git").exists():
            return cand
    return p


def git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, timeout=20
        )
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def first_existing(root: Path, names: list[str]) -> Path | None:
    for n in names:
        p = root / n
        if p.exists():
            return p
    return None


def skill_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for base in (root / ".dsh" / "skills", root / "skills"):
        if base.is_dir():
            out.extend(base.rglob("*.md"))
    return out


def strip_fences(text: str) -> str:
    """Blank out fenced code blocks, keeping line numbers intact.

    A template shows the *shape* of a rule inside a fence. Parsing that as a real
    rule makes every fresh project open with a phantom violation, so the parser
    must look at prose only while still reporting true line numbers.
    """
    out: list[str] = []
    fence: str | None = None
    for line in text.splitlines(keepends=True):
        opener = re.match(r"^\s*(`{3,}|~{3,})", line)
        if fence is None and opener:
            fence = opener.group(1)[0]
            out.append("\n")
            continue
        if fence is not None:
            if re.match(rf"^\s*{re.escape(fence)}{{3,}}\s*$", line):
                fence = None
            out.append("\n")
            continue
        out.append(line)
    return "".join(out)


def md_sections(text: str, level: int = 2) -> list[tuple[str, str]]:
    """Split markdown into (heading, body) on headings of the given level."""
    text = strip_fences(text)
    pat = re.compile(rf"(?m)^{'#' * level}\s+(.+)$")
    marks = list(pat.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((m.group(1).strip(), text[m.end():end]))
    return out


# ------------------------------------------------------------------- bind


SOURCE_RE = re.compile(r"(?im)^\s*(?:\*\*)?(?:source|出处|来源)(?:\*\*)?\s*[:：]\s*(.+)$")
REF_PATTERNS = [
    re.compile(r"\bL-\d{1,4}\b"),
    re.compile(r"\bK-\d{1,4}\b"),
    re.compile(r"\bD-\d{1,4}\b"),
    re.compile(r"\b[0-9a-f]{7,40}\b"),
    re.compile(r"\bhttps?://\S+"),
    re.compile(r"\b[\w\-./]+\.(?:py|md|yml|yaml|json|ts|sh|sql)(?::\d+)?"),
]


def cmd_bind(root: Path, rep: Report) -> None:
    """The one check that separates a borrowed workflow from a grown one."""
    const = first_existing(root, CONST_NAMES)
    if const is None:
        rep.add(FAIL, "bind", "no CONSTITUTION.md — there is no rule set to bind")
        return

    text_raw = read(const)
    text = strip_fences(text_raw)
    sections = md_sections(text_raw)
    if REQUIRED_MARK in text_raw:
        rep.add(WARN, "bind", f"template placeholder {REQUIRED_MARK} still present", const.name)

    rules = [(h, b) for h, b in sections if re.match(r"^\d+\.", h)]
    if not rules:
        rep.add(WARN, "bind", "constitution declares no numbered rules (fine for a new project)")
        return

    ledger_text = ""
    for name in LEDGER_NAMES + LEARN_NAMES:
        p = root / name
        if p.exists():
            ledger_text += read(p)

    unbound = 0
    for heading, body in rules:
        m = SOURCE_RE.search(body)
        label = heading.split(".")[0] + ". " + heading.split(".", 1)[-1].strip()[:60]
        if not m:
            rep.add(
                FAIL,
                "bind",
                f"rule has no Source: line — it protects nothing you can point at ({label})",
                const.name,
            )
            unbound += 1
            continue
        ref = m.group(1).strip()
        if REQUIRED_MARK in ref:
            rep.add(FAIL, "bind", f"rule still carries the template marker ({label})", const.name)
            unbound += 1
            continue
        if not any(p.search(ref) for p in REF_PATTERNS):
            rep.add(
                FAIL,
                "bind",
                f"Source does not look like an identifier, commit, path or URL: {ref[:60]!r}",
                const.name,
            )
            unbound += 1
            continue
        # An ID-shaped source must actually exist in the ledger.
        for tok in re.findall(r"\b[LK]-\d{1,4}\b", ref):
            if not re.search(rf"\b{re.escape(tok)}\b", ledger_text):
                rep.add(
                    FAIL,
                    "bind",
                    f"Source cites {tok} but no such entry exists in the ledger",
                    const.name,
                )
                unbound += 1
                break

    if unbound == 0:
        rep.add(PASS, "bind", f"{len(rules)} rule(s), every one cites an existing failure")


# ------------------------------------------------------------------ drift

MAX_AGE_DAYS = 7


def latest_declared_date(text: str) -> str:
    dates = re.findall(r"(?<!\d)(20\d{2}-\d{2}-\d{2})(?!\d)", text)
    return max(dates) if dates else ""


def cmd_drift(root: Path, rep: Report, max_age_days: int = MAX_AGE_DAYS, strict_age: bool = False) -> None:
    state = first_existing(root, ["STATE.yaml", "PROJECT_STATE.yaml"])
    head_date = git(root, "log", "-1", "--format=%cs")
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")

    # 1. Is the state file still alive?
    # Age is a WARNING, not a failure. A state file may legitimately describe a
    # different ref than the checked-out branch (the medradar repository records
    # facts about origin/main while work happens on a feature branch), and a merge
    # must not fail because a description lags. Severity is a design decision, and
    # getting it wrong here is what turns a gate into noise.
    state_ref = ""
    if state is None:
        rep.add(FAIL, "drift", "no STATE.yaml / PROJECT_STATE.yaml — nothing declares what is true")
    else:
        st = read(state)
        m_ref = re.search(r"(?m)^\s*ref\s*:\s*(\S+)", st)
        state_ref = m_ref.group(1).strip() if m_ref else ""
        declared = latest_declared_date(st)
        if not declared:
            rep.add(WARN, "drift", "state file declares no date, so staleness cannot be judged", state.name)
        elif head_date:
            from datetime import date

            def parse(d: str):
                y, m, dd = (int(x) for x in d.split("-"))
                return date(y, m, dd)

            try:
                age = (parse(head_date) - parse(declared)).days
            except ValueError:
                age = -1
            if age > max_age_days:
                level = FAIL if strict_age else WARN
                rep.add(
                    level,
                    "drift",
                    f"state is {age} days behind HEAD ({declared} vs {head_date}) — "
                    "refresh it, or record in DECISIONS.md that it describes another ref",
                    state.name,
                )
            elif age >= 0:
                rep.add(PASS, "drift", f"state is {age} day(s) behind HEAD")

    # 2. Do the current-state files agree with each other?
    # Only within one tree. If the state file names a ref that is not checked out,
    # its numbers describe a different tree and comparing them with this branch's
    # files manufactures a conflict that does not exist.
    skip_files: set[str] = set()
    # A detached HEAD (how CI checks out a pull request) is never the ref the state
    # file describes, so cross-tree comparison must be skipped there too rather than
    # silently comparing a PR head against facts about main.
    current_ref = branch if branch not in ("", "HEAD") else "HEAD (detached)"
    cross_ref = bool(state_ref) and state_ref != current_ref
    if cross_ref:
        skip_files.add(state.name)  # type: ignore[union-attr]
        # A generated view is not an independent claim: it is a rendering of the
        # state file. Comparing it against another tree's gate manufactures a
        # conflict nobody can resolve without editing generated output by hand.
        gen = re.search(
            r"(?ms)^generated_views:[ \t]*\n((?:[ \t]*-[ \t]*\S+[ \t]*\n)+)", read(state)  # type: ignore[arg-type]
        )
        for line in (gen.group(1).splitlines() if gen else []):
            skip_files.add(line.strip().lstrip("-").strip())
        rep.add(
            WARN,
            "drift",
            f"state describes '{state_ref}' while '{branch}' is checked out — "
            "cross-tree metric comparison skipped; they are different trees by design",
            state.name if state else "",
        )

    seen: dict[str, dict[str, list[str]]] = {}
    for name in DECL_FILES:
        if name in skip_files:
            continue
        p = root / name
        if not p.exists():
            continue
        body = read(p)
        pairs = [(value, metric) for value, metric in METRIC_RE.findall(body)]
        pairs += [(value, metric) for metric, value in YAML_METRIC_RE.findall(body)]
        for value, metric in pairs:
            key = metric.lower()
            seen.setdefault(key, {}).setdefault(value.replace(",", ""), []).append(name)

    for metric, values in sorted(seen.items()):
        if len(values) < 2:
            continue
        rendered = "; ".join(f"{v} in {', '.join(sorted(set(f)))}" for v, f in values.items())
        rep.add(
            FAIL,
            "drift",
            f"'{metric}' has {len(values)} different values across current-state files: {rendered}",
        )

    # 3. Branch names mentioned in prose vs the branch actually checked out.
    if branch and branch != "HEAD":
        wrong: dict[str, set[str]] = {}
        for p in [root / n for n in DECL_FILES] + skill_files(root):
            if not p.exists():
                continue
            for b in BRANCH_RE.findall(read(p)):
                b = b.rstrip(".,;:)")
                if FILE_EXT_RE.search(b):
                    continue
                if b != branch and not branch.startswith(b) and not b.startswith(branch):
                    wrong.setdefault(b, set()).add(p.name)
        for b, files in sorted(wrong.items()):
            rep.add(
                WARN,
                "drift",
                f"mentions branch '{b}' while '{branch}' is checked out",
                ", ".join(sorted(files)),
            )

    if not any(f.rule == "drift" and f.level == FAIL for f in rep.findings):
        rep.add(PASS, "drift", "declared state is internally consistent")


# ----------------------------------------------------------------- ledger


def cmd_ledger(root: Path, rep: Report) -> None:
    resolved_words = re.compile(r"(resolved|corrected|closed|已解决|已修正|已关闭)", re.I)
    evidence_arrow = re.compile(r"(->|→|before:|after:|before\s|改为|从.*到)")
    checked = 0

    for name in LEDGER_NAMES:
        p = root / name
        if not p.exists():
            continue
        for lineno, raw in enumerate(strip_fences(read(p)).splitlines(), 1):
            line = raw.strip()
            if not line.startswith("|") or set(line) <= set("|-: "):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 3 or cells[0].lower() in ("#", "id", "项"):
                continue
            ident, what, evidence = cells[0], cells[1], cells[2]
            checked += 1
            if not evidence or evidence in ("—", "-"):
                rep.add(FAIL, "ledger", f"{ident} has no Evidence cell", f"{name}:{lineno}")
                continue
            if resolved_words.search(what) and not evidence_arrow.search(line):
                # A correction may express its pair as "75.3 / 73.6 ms" rather than
                # "a -> b"; two numbers on a resolved row is the same claim.
                if len(re.findall(r"\d[\d,.]*", line)) < 2:
                    rep.add(
                        FAIL,
                        "ledger",
                        f"{ident} is marked resolved but carries no before -> after, so the wrong "
                        "answer is not preserved for the next session",
                        f"{name}:{lineno}",
                    )

    for name in LEARN_NAMES:
        p = root / name
        if not p.exists():
            continue
        for heading, body in md_sections(read(p)):
            if not re.search(r"(?i)prevent|预防|guardrail|lesson", body):
                rep.add(
                    FAIL,
                    "ledger",
                    f"lesson '{heading[:50]}' has no Prevention section — a story without a "
                    "mechanism will recur",
                    name,
                )

    if checked and not any(f.rule == "ledger" for f in rep.findings):
        rep.add(PASS, "ledger", f"{checked} ledger row(s) carry evidence, no resolved item lost its number")


# ---------------------------------------------------------------- ratchet


def ratchet_file(root: Path, create: bool = False, store: str | None = None) -> Path:
    """Where the ratchet floor lives.

    A floor is a commitment the repository makes, not a local cache: CI has to be
    able to see the highest value ever declared. If your `.gitignore` covers the
    default `.wkf/` directory, pass `--store` a tracked path instead.
    """
    path = (root / store) if store else (root / ".wkf" / "ratchet.json")
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path


def ratchet_floor_from_git(root: Path, gates: Path, current: dict[str, int]) -> dict[str, int]:
    """Recover the highest threshold ever declared, from history rather than a file.

    A floor is a fact about the past, so the past is the source: every `--require N`
    that has ever been committed to the gate file is a value somebody declared, and
    the highest one is the floor. This needs no state file, cannot be gitignored,
    is visible to CI by construction, and cannot be silently reset by deleting a
    cache directory.
    """
    try:
        rel = gates.relative_to(root).as_posix()
    except ValueError:
        return {}
    text = git(root, "log", "-p", "--follow", "--", rel)
    if not text:
        return {}
    floors: dict[str, int] = {}
    for line in text.splitlines():
        m = REQUIRE_RE.search(line)
        if not m:
            continue
        tool = re.search(r"tools/[\w.\-]+\.py", line)
        key = tool.group(0) if tool else "require"
        floors[key] = max(floors.get(key, 0), int(m.group(1)))
    # A gate present today but never lowered anywhere in history has its own value
    # as the floor; anything higher that existed under another key is ignored.
    return floors


def cmd_ratchet(root: Path, rep: Report, update: bool = True, store: str | None = None) -> None:
    gates = first_existing(root, ["GATES.md", "QUALITY_GATES.md"])
    if gates is None:
        rep.add(WARN, "ratchet", "no GATES.md — no thresholds to ratchet")
        return
    store_path = ratchet_file(root, create=update, store=store)
    store: dict[str, int] = {}
    if store_path.exists():
        try:
            store = json.loads(read(store_path) or "{}")
        except json.JSONDecodeError:
            store = {}

    gate_text = read(gates)
    current: dict[str, int] = {}
    for i, m in enumerate(REQUIRE_RE.finditer(gate_text), 1):
        line_start = gate_text.rfind("\n", 0, m.start()) + 1
        line_end = gate_text.find("\n", m.end())
        row = gate_text[line_start: line_end if line_end != -1 else len(gate_text)]
        tool = re.search(r"tools/[\w.\-]+\.py", row)
        key = tool.group(0) if tool else f"require#{i}"
        current[key] = int(m.group(1))
    if not current:
        rep.add(WARN, "ratchet", "no --require thresholds declared")
        return

    floors = ratchet_floor_from_git(root, gates, current)

    for gate, value in sorted(current.items()):
        prev = store.get(gate)
        historical = floors.get(gate, floors.get("require", 0))
        floor = max(prev or 0, historical or 0)
        if floor and value < floor:
            rep.add(
                FAIL,
                "ratchet",
                f"--require {value} is below a floor of {floor} already declared in this "
                "repository's history — a ratchet never goes down",
                gates.name,
            )
        elif floor:
            rep.add(PASS, "ratchet", f"--require {value} holds the floor {floor} from history")
        else:
            rep.add(PASS, "ratchet", f"--require {value} is the first value ever declared")
        if update:
            store[gate] = max(value, floor)

    if update:
        store_path.write_text(json.dumps(store, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- measure


def read_load1() -> float | None:
    try:
        return os.getloadavg()[0]
    except (AttributeError, OSError):
        pass
    try:
        import psutil  # type: ignore

        return float(psutil.getloadavg()[0])
    except Exception:
        return None


def cpu_busy_sample() -> float | None:
    try:
        import psutil  # type: ignore

        return float(psutil.cpu_percent(interval=0.4))
    except Exception:
        return None


PERF_HINTS = ("perf", "latency", "bench", "measure", "sweep")


def cmd_measure(root: Path, argv: list[str], quiet_max: float) -> int:
    """Run a command with its measurement conditions recorded beside the number."""
    if not argv:
        print("usage: wkf measure --quiet-max 1.0 -- <command...>", file=sys.stderr)
        return 2

    out_dir = root / "evidence"
    out_dir.mkdir(exist_ok=True)
    before_load, before_busy = read_load1(), cpu_busy_sample()
    started = time.time()
    proc = subprocess.run(argv, cwd=root)
    elapsed = time.time() - started
    after_load, after_busy = read_load1(), cpu_busy_sample()

    looks_perf = any(h in " ".join(argv).lower() for h in PERF_HINTS)
    contaminated = None
    if looks_perf:
        probe = after_load if after_load is not None else (after_busy / 100 if after_busy is not None else None)
        if probe is None:
            contaminated = "unknown"
        elif probe > quiet_max:
            contaminated = True

    record = {
        "command": argv,
        "exit_code": proc.returncode,
        "elapsed_s": round(elapsed, 3),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(started)),
        "host": os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "unknown",
        "git_sha": git(root, "rev-parse", "HEAD")[:12],
        "git_dirty": bool(git(root, "status", "--porcelain")),
        "load1_before": before_load,
        "load1_after": after_load,
        "cpu_percent_after": after_busy,
        "perf_relevant": looks_perf,
        "verdict": (
            "clean" if contaminated is False
            else "contaminated" if contaminated is True
            else "unknown_conditions" if contaminated == "unknown"
            else "not_applicable"
        ),
        "quiet_max": quiet_max,
    }
    stamp = time.strftime("%Y%m%dT%H%M%S", time.localtime(started))
    name = f"{stamp}-{Path(argv[0]).stem or 'cmd'}.json"
    path = out_dir / name
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    print(f"\n[wkf measure] {record['verdict']}  ({record['elapsed_s']}s)")
    print(f"  load1 before/after: {before_load} / {after_load}   cpu%: {after_busy}")
    print(f"  evidence: {path}")
    if record["verdict"] == "contaminated":
        print("  REFUSED: the box was not quiet, so this number cannot be quoted as a baseline")
        return 1
    if record["verdict"] == "unknown_conditions":
        print("  WARNING: no load condition available on this host — the number travels without its context")
    return proc.returncode


# ---------------------------------------------------------------- init


def cmd_init(target: Path, project: str) -> int:
    here = Path(__file__).resolve().parent.parent / "templates"
    if not here.is_dir():
        print(f"templates not found beside wkf.py ({here})", file=sys.stderr)
        return 2
    target.mkdir(parents=True, exist_ok=True)
    created = []
    for src in sorted(p for p in here.iterdir() if p.is_file()):
        dest = target / src.name
        if dest.exists():
            continue
        body = read(src).replace("{{PROJECT}}", project).replace("{{DATE}}", time.strftime("%Y-%m-%d"))
        dest.write_text(body, encoding="utf-8")
        created.append(dest.name)
    print(f"initialised {target} — {len(created)} file(s): {', '.join(created) or 'none (already present)'}")
    print("A new project starts with ZERO rules on purpose. Add the first one the day a real")
    print("failure teaches you something, and cite that failure in its Source: line.")
    return 0


# ----------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="wkf", description="workflow kernel")
    ap.add_argument("--root", default=None, help="repository root (default: nearest .git)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="create a minimal skeleton")
    p_init.add_argument("target", nargs="?", default=".")
    p_init.add_argument("--project", default=Path.cwd().name)

    p_drift = sub.add_parser("drift", help="declared state vs the repo and itself")
    p_drift.add_argument("--max-age-days", type=int, default=MAX_AGE_DAYS)
    p_drift.add_argument(
        "--strict-age",
        action="store_true",
        help="treat a stale state file as a failure (default: warning)",
    )

    sub.add_parser("bind", help="every rule cites an existing failure")
    sub.add_parser("ledger", help="resolved issues keep evidence and before/after")
    p_rat = sub.add_parser("ratchet", help="thresholds only go up")
    p_rat.add_argument("--no-update", action="store_true")
    p_rat.add_argument(
        "--store",
        default=None,
        help="tracked path for the floor (default .wkf/ratchet.json); use this when "
        "the default directory is gitignored so CI can still see the floor",
    )

    p_meas = sub.add_parser("measure", help="run a command with its conditions recorded")
    p_meas.add_argument("--quiet-max", type=float, default=1.0)
    p_meas.add_argument("cmdline", nargs=argparse.REMAINDER)

    p_check = sub.add_parser("check", help="bind + drift + ledger + ratchet")
    p_check.add_argument("--max-age-days", type=int, default=MAX_AGE_DAYS)
    p_check.add_argument(
        "--strict-age",
        action="store_true",
        help="treat a stale state file as a failure (default: warning)",
    )
    p_check.add_argument("--store", default=None, help="tracked path for the ratchet floor")

    args = ap.parse_args(argv)
    root = Path(args.root).resolve() if args.root else repo_root()

    if args.cmd == "init":
        return cmd_init(Path(args.target).resolve(), args.project)
    if args.cmd == "measure":
        rest = [a for a in args.cmdline if a != "--"]
        return cmd_measure(root, rest, args.quiet_max)

    print(f"wkf @ {root}")
    rep = Report()
    if args.cmd in ("bind", "check"):
        cmd_bind(root, rep)
    if args.cmd in ("drift", "check"):
        cmd_drift(
            root,
            rep,
            getattr(args, "max_age_days", MAX_AGE_DAYS),
            getattr(args, "strict_age", False),
        )
    if args.cmd in ("ledger", "check"):
        cmd_ledger(root, rep)
    if args.cmd in ("ratchet", "check"):
        # `check` is read-only on purpose: a gate wired into CI must not mutate the
        # repository it is judging. Only an explicit `ratchet` run records the floor.
        cmd_ratchet(
            root,
            rep,
            update=(args.cmd == "ratchet" and not getattr(args, "no_update", False)),
            store=getattr(args, "store", None),
        )
    return rep.emit(f"wkf {args.cmd}")


if __name__ == "__main__":
    raise SystemExit(main())
