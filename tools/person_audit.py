#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit the person layer of the trial-officials collection.

Why this exists
---------------
Re-fetching a row proves the row matches the record. It cannot prove the row means what we think
it means: `overallOfficials.name` is free text entered by whoever registered the trial, and on the
first 940 collected rows three defects showed up in the picture that no source check would catch:

  1. an organisation in the name field - `Johnson & Johnson Pharmaceutical Research & Development,
     L.L.C.` was drawn as a person;
  2. one person under several spellings - `Kjeld Søballe, MD, Prof.` appeared three times against
     three spellings of one department, and string equality cannot tell "three people" from "one
     person, three ways";
  3. almost nobody recurs - 802 of 857 people appear in exactly one trial, which makes any
     "expert network" claim thin and has to be stated rather than implied.

Those are all statistics, not lookups. This file measures them, prints one line each, and exits
non-zero when a rate crosses the ceiling it is given, so CI answers "did the person layer get
worse" without a human reading the picture.

    python3 tools/person_audit.py officials.jsonl
    python3 tools/person_audit.py officials.jsonl --max-organisation-rate 0.02

Exit codes: 0 within budget, 1 over budget, 2 usage or input error.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys

#: Words that make a "name" look like an organisation rather than a person. Kept as suffixes and
#: full tokens instead of a substring match, because `Inc` inside `Lincoln` is not a company.
ORGANISATION_TOKENS = (
    "inc", "inc.", "llc", "l.l.c.", "ltd", "ltd.", "corp", "corp.", "corporation", "company",
    "gmbh", "ag", "sa", "s.a.", "bv", "b.v.", "nv", "plc", "pty", "sarl", "s.p.a.", "spa",
    "university", "universität", "universite", "hospital", "klinik", "klinikum", "clinic",
    "institute", "institut", "foundation", "center", "centre", "zentrum", "department", "dept",
    "division", "group", "holding", "holdings", "pharmaceuticals", "pharmaceutical",
    "orthopaedics", "orthopedics", "biotech", "medical", "research", "services", "systems",
)
#: Degrees and honorifics that mark the free text as a person. A token of this kind is strong
#: evidence *for* a person, and it outranks a weak organisation word such as `medical`.
PERSON_TOKENS = (
    "md", "m.d.", "phd", "ph.d.", "dds", "dmd", "do", "mbbs", "msc", "ms", "ma", "mph", "rn",
    "bsn", "bsc", "bs", "prof", "prof.", "dr", "dr.", "frsc", "facs", "faap", "mba", "bpharm",
    "pharmd", "dnp", "cnm", "cns", "pa-c", "np", "frcs", "facc", "md,", "phd,",
)


def tokens_of(name: str) -> list[str]:
    return [part for part in re.split(r"[\s,;()\[\]]+", name.strip().lower()) if part]


def looks_like_organisation(name: str, sponsor: str | None) -> str | None:
    """Return the reason a name is probably an organisation, or None if it reads like a person."""
    lowered = name.strip().lower()
    parts = tokens_of(name)
    person_hits = [token for token in parts if token in PERSON_TOKENS]
    if person_hits:
        return None
    # Being identical to the lead sponsor is only evidence when the sponsor itself reads like an
    # organisation. An investigator can sponsor their own trial, and then the two names match
    # because they are the same human being - measured 2026-12-05: "Ashley Burch" was flagged this
    # way, and without the guard below every self-sponsored trial would add a false positive.
    if sponsor:
        sponsor_lowered = sponsor.strip().lower()
        if lowered == sponsor_lowered and any(
                token in ORGANISATION_TOKENS for token in tokens_of(sponsor_lowered)):
            return "identical to the lead sponsor, which reads as an organisation"
    org_hits = [token for token in parts if token in ORGANISATION_TOKENS]
    if org_hits:
        return "organisation token %r" % org_hits[0]
    if "clinical trial" in lowered:
        # The registrar's own placeholder: a department filled its name plus "Clinical Trial".
        return "the registrar's '... Clinical Trial' placeholder"
    return None


def audit(rows: list[dict]) -> dict:
    people = collections.defaultdict(set)          # person -> affiliations
    person_trials = collections.defaultdict(set)   # person -> nct ids
    organisation_hits = []
    rows_per_person = collections.Counter()
    roles = collections.Counter()
    for row in rows:
        person = (row.get("person") or "").strip()
        if not person:
            continue
        people[person].add((row.get("affiliation") or "").strip())
        person_trials[person].add(row.get("nct_id"))
        rows_per_person[person] += 1
        roles[row.get("role") or "?"] += 1
        reason = looks_like_organisation(person, row.get("lead_sponsor"))
        if reason:
            organisation_hits.append((person, reason, row.get("nct_id")))

    names = list(people)
    single = sum(1 for name in names if len(person_trials[name]) == 1)
    # One person under several spellings shows up as one name with several affiliations, or as
    # several near-identical names. Neither is deduplicated here: this measures the ambiguity,
    # it does not guess at the answer.
    multi_affiliation = sum(1 for name in names if len(people[name]) > 1)
    normalised = collections.defaultdict(set)
    for name in names:
        key = re.sub(r"[^a-z ]", "", name.lower())
        key = " ".join(sorted(key.split()))
        normalised[key].add(name)
    collision_groups = {k: v for k, v in normalised.items() if len(v) > 1}

    organisation_names = {hit[0] for hit in organisation_hits}
    total_rows = sum(rows_per_person.values())
    organisation_rows = sum(count for name, count in rows_per_person.items()
                            if name in organisation_names)
    # A name identical to its trial's lead sponsor is either an investigator sponsoring their own
    # trial - normal, and "Ashley Burch" is exactly that - or a company written into the person
    # field, which is the defect. The occurrence count separates them: an individual does not
    # sponsor three trials under their own name, a department does. This exists because the word
    # list cannot see a pure brand: "Zimmer Biomet", "Stryker" and "DePuy" carry no suffix and no
    # dictionary token, so they would pass as people while holding hundreds of rows. Reported
    # rather than thresholded until the ratio has been watched for a few imports.
    sponsor_echo = collections.Counter()
    for row in rows:
        person = (row.get("person") or "").strip()
        sponsor = (row.get("lead_sponsor") or "").strip()
        if person and sponsor and person.lower() == sponsor.lower():
            sponsor_echo[person] += 1
    repeated_echo = {name: count for name, count in sponsor_echo.items() if count >= 3}
    # Headcount and weight are different questions and the headcount one is the flattering
    # answer. Measured 2026-12-05 on 1,143 rows: organisations were 1.6% of names but 7.8% of
    # rows and 45% of the twenty busiest entities - so the top of every "most active" ordering
    # was companies while the name-share budget read comfortably green.
    top_twenty = [name for name, _ in rows_per_person.most_common(20)]
    organisation_in_top = sum(1 for name in top_twenty if name in organisation_names)
    return {
        "rows": len(rows),
        "people": len(names),
        "trials": len({row.get("nct_id") for row in rows}),
        "single_trial_people": single,
        "single_trial_rate": single / float(len(names) or 1),
        "multi_affiliation_people": multi_affiliation,
        "multi_affiliation_rate": multi_affiliation / float(len(names) or 1),
        "spelling_collisions": len(collision_groups),
        "spelling_collision_examples": [sorted(v)[:3] for v in list(collision_groups.values())[:3]],
        "organisation_names": len(organisation_names),
        "organisation_rate": len(organisation_names) / float(len(names) or 1),
        "organisation_rows": organisation_rows,
        "organisation_row_rate": organisation_rows / float(total_rows or 1),
        "organisation_in_top_twenty": organisation_in_top,
        "organisation_top_twenty_rate": organisation_in_top / float(len(top_twenty) or 1),
        "sponsor_echo_names": len(sponsor_echo),
        "sponsor_echo_repeated": len(repeated_echo),
        "sponsor_echo_repeated_examples": [
            {"name": name, "rows": count}
            for name, count in sorted(repeated_echo.items(), key=lambda item: -item[1])[:5]],
        "organisation_examples": sorted(organisation_names)[:5],
        "roles": dict(roles),
    }


def read_jsonl(path: str) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def read_table(path: str) -> list[dict]:
    """Read `trial_official` from a store, read-only.

    Auditing the file only would leave the interesting question unanswered: whether what landed in
    the store is the same thing that was measured. Reading the table is the only way to compare.
    """
    import sqlite3

    connection = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(
            "SELECT nct_id, person, role, affiliation, lead_sponsor FROM trial_official")]
    finally:
        connection.close()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", nargs="?", help="officials JSONL")
    parser.add_argument("--db", help="reference store holding a `trial_official` table")
    # Ceilings are set from the measured baseline on 2026-12-05, not chosen round: see the module
    # docstring. A ceiling below the measured value would have failed on day one, which teaches
    # everybody to ignore it.
    parser.add_argument("--max-organisation-rate", type=float, default=0.05,
                        help="share of names that read as organisations (measured 0.016)")
    parser.add_argument("--max-organisation-row-rate", type=float, default=0.10,
                        help="share of ROWS held by organisation names (measured 0.078); the "
                             "figure that matters, because a wrong entity carries many trials")
    parser.add_argument("--max-organisation-top-rate", type=float, default=0.60,
                        help="share of the twenty busiest entities that read as organisations "
                             "(measured 0.45); above half the head of every ranking is fake")
    parser.add_argument("--max-multi-affiliation-rate", type=float, default=0.20,
                        help="share of names with more than one affiliation (ambiguity budget)")
    parser.add_argument("--json", action="store_true", help="print the raw numbers as JSON")
    args = parser.parse_args(argv)

    rows = []
    try:
        if args.db:
            rows = read_table(args.db)
        elif args.source:
            rows = read_jsonl(args.source)
        else:
            print("give either a JSONL path or --db", file=sys.stderr)
            return 2
    except (OSError, ValueError) as problem:
        print("cannot read the input: %s" % problem, file=sys.stderr)
        return 2
    if not rows:
        print("no rows to audit", file=sys.stderr)
        return 2

    result = audit(rows)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("rows=%d people=%d trials=%d" % (result["rows"], result["people"], result["trials"]))
        print("  single-trial people      %5d  (%.1f%%)"
              % (result["single_trial_people"], 100 * result["single_trial_rate"]))
        print("  more than one affiliation %5d  (%.1f%%)  budget %.1f%%"
              % (result["multi_affiliation_people"], 100 * result["multi_affiliation_rate"],
                 100 * args.max_multi_affiliation_rate))
        print("  names that read as an organisation %4d (%.1f%% of names, budget %.1f%%)"
              % (result["organisation_names"], 100 * result["organisation_rate"],
                 100 * args.max_organisation_rate))
        print("     ...but they hold %d rows (%.1f%% of rows, budget %.1f%%)"
              % (result["organisation_rows"], 100 * result["organisation_row_rate"],
                 100 * args.max_organisation_row_rate))
        print("     ...and %d of the 20 busiest entities (%.0f%%, budget %.0f%%)"
              % (result["organisation_in_top_twenty"],
                 100 * result["organisation_top_twenty_rate"],
                 100 * args.max_organisation_top_rate))
        if result["organisation_examples"]:
            for example in result["organisation_examples"]:
                print("     org? %s" % example)
        print("  spelling collisions      %5d" % result["spelling_collisions"])
        for example in result["spelling_collision_examples"]:
            print("     same letters, different text? %s" % " | ".join(example))
        print("  names identical to their trial's sponsor %d  (of which %d repeat 3+ times)"
              % (result["sponsor_echo_names"], result["sponsor_echo_repeated"]))
        for example in result["sponsor_echo_repeated_examples"]:
            print("     %-46s %d rows - a department, not a person?"
                  % (example["name"][:46], example["rows"]))
        print("  roles                    %s" % result["roles"])

    over = []
    if result["organisation_rate"] > args.max_organisation_rate:
        over.append("organisation name rate %.3f > %.3f"
                    % (result["organisation_rate"], args.max_organisation_rate))
    if result["organisation_row_rate"] > args.max_organisation_row_rate:
        over.append("organisation ROW rate %.3f > %.3f"
                    % (result["organisation_row_rate"], args.max_organisation_row_rate))
    if result["organisation_top_twenty_rate"] > args.max_organisation_top_rate:
        over.append("organisation share of the busiest 20 %.3f > %.3f"
                    % (result["organisation_top_twenty_rate"], args.max_organisation_top_rate))
    if result["multi_affiliation_rate"] > args.max_multi_affiliation_rate:
        over.append("multi-affiliation rate %.3f > %.3f"
                    % (result["multi_affiliation_rate"], args.max_multi_affiliation_rate))
    for problem in over:
        print("  FAIL %s" % problem)
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
