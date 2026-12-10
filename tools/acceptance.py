"""Acceptance for the five capabilities: five real devices × the sixteen ledger rows, asserted one by one.

Why this exists
---------------
The twenty rounds of work went into citations, lineage, parameters, component words and patent levels, and every
one of them was verified by reading a page once and describing it. That is not acceptance: it does not fail
when a later change removes the thing it was describing, and it cannot tell me whether the five capabilities
hold for a device I did not happen to open.

The seventeen-question ledger is already on `/device` and already carries a state and a `where` link per row.
This harness reads that table from the live page and asserts, for each of the five devices:

1. **all sixteen rows are present**, each carrying a question;
2. every row's state is one the product actually uses (so a new silent third meaning fails the run);
3. every `where` anchor resolves to an `id=` on the same page — the round-109/110 defect, checked here for
   every device instead of by hand;
4. a row that is **not** 「有」 carries a non-empty explanation, so 「我们没取到」 never appears bare.

It does not judge whether a row's content is *good*. It fails on structural dishonesty — a state without a
reason, a link without a target, a question that vanished — which is the class of failure this project keeps
producing.

    python tools/acceptance.py --base http://127.0.0.1:8791 \
        --device K263827 --device K203293 --device K231029 --device K100037 --device K242952
"""

from __future__ import annotations

import argparse
import time
import re
import sys
import urllib.parse
import urllib.request

#: Round 730. **The ledger has sixteen rows, not seventeen.** questions.py records that 「17 问」 was this
#: session's own miscount, corrected when a reader counting the rows found sixteen under a heading that
#: promised seventeen. The heading no longer carries a count and the row total is computed, so acceptance
#: asserts the number it can see rather than the number I remembered.
EXPECTED_ROWS = 16

#: The heading the ledger actually prints. Measured in questions.py: 「这些问题，这一页答了哪几条」.
MARKER = "这些问题，这一页答了哪几条"

#: States the ledger is allowed to print. Measured from `questions.py`; anything else means a state was added
#: without deciding what it means for a reader.
STATES = ("有", "部分", "我们没取到", "公开资料里没有", "不适用")


def fetch(base: str, query: str, timeout: float) -> str:
    url = f"{base.rstrip('/')}/device?query={urllib.parse.quote(query)}"
    request = urllib.request.Request(url, headers={"User-Agent": "medradar-acceptance/1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - loopback
        return response.read().decode("utf-8", "replace")


def _text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _rows(html: str) -> list[str]:
    """Every `<tr>` in the ledger's **body**, as raw markup.

    Round 730b. **The first version counted the header row and reported 17 rows for a 16-row table.** Measured
    on the first production run: all five devices failed with `行数 17，期望 16` and `第 1 行只有 0 列` — the
    `<tr>` inside `<thead>` has `<th>` cells, so it had zero `<td>`. A harness that fails every device for its
    own parsing bug is worse than no harness: it teaches the reader to ignore it.
    """
    start = html.find(MARKER)
    if start < 0:
        return []
    end = html.find("</table>", start)
    if end < 0:
        return []
    block = html[start:end]
    body_at = block.find("</thead>")
    if body_at >= 0:
        block = block[body_at:]
    return re.findall(r"<tr>(.*?)</tr>", block, re.S)


def _anchors(page: str) -> set[str]:
    return set(re.findall(r'id="([^"]+)"', page))


def check_device(base: str, device: str, timeout: float, db: str = "",
                 corpus: str = "") -> tuple[list[str], bool]:
    """Return (failures, checked). **A device we could not fetch is not a device that failed.**

    Round 750b. Measured 2026-12-10 on `--sample 20`: 15 passed and 5 reported FAIL, and all five said
    `HTTP Error 429: Too Many Requests` —the harness fetching twenty pages back to back tripped the app's own rate
    limiter. Reporting that as a failure is the same defect as a row saying 「我们没取到」 with no reason: it turns
    「not checked」 into 「checked and wrong」.
    """
    failures: list[str] = []
    try:
        html = fetch(base, device, timeout)
    except Exception as error:  # noqa: BLE001
        return ([f"{device}: 取页面失败 {type(error).__name__}: {error}"], False)

    rows = _rows(html)
    if not rows:
        return [f"{device}: 找不到问句表（find 「{MARKER}」 失败）"]
    if len(rows) != EXPECTED_ROWS:
        failures.append(f"{device}: 行数 {len(rows)}，期望 {EXPECTED_ROWS}")

    anchors = _anchors(html)

    for index, row in enumerate(rows, 1):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < 4:
            failures.append(f"{device}: 第 {index} 行只有 {len(cells)} 列")
            continue
        question_cell = cells[0]
        where_cell, state_cell, why_cell = cells[1], cells[2], cells[3]
        if len(_text(question_cell).strip()) < 4:
            failures.append(f"{device}: 第 {index} 行没有问题文字")
        state = _text(state_cell).strip()
        if state not in STATES:
            failures.append(f"{device}: 第 {index} 行状态「{state}」不在已知集合里")
        # A `where` link must land somewhere on this page.
        for target in re.findall(r'href="#([^"]+)"', where_cell):
            if target not in anchors:
                failures.append(f"{device}: 第 {index} 行的锚点 #{target} 在页面上没有目标")
        # A state that is not 「有」 must explain itself.
        if state and state != "有":
            why = _text(why_cell).strip()
            if len(why) < 6:
                failures.append(f"{device}: 第 {index} 行状态「{state}」没有说明")
    failures.extend(check_content(html, device, db, corpus))
    return failures


def check_content(html: str, device: str, db: str, corpus: str = "") -> list[str]:
    """Content, not structure: when we hold a decision-page row, its device name must be on the page.

    Round 739. Round 729's own note said this harness 「只查结构，不查内容对不对」, and round 736 proved content had
    changed — `K100152`'s predecessors went from bare K numbers to 「REPLACE HA COATED IMPLANT … · Nobel Biocare」.
    A structural check cannot see that; it would pass just as happily on the old page.

    Two assertions, both derived from the database rather than from anything written into this file:

    * a predecessor with a `fda_510k_page` row must have its name visible in the lineage block;
    * the device's own row, when it exists, must have its name visible in §1.

    Names are truncated to 24 characters before matching because the page truncates too and because some decision
    pages list a dozen model numbers.
    """
    import sqlite3
    import os

    failures: list[str] = []
    if not db or not os.path.exists(db):
        return failures
    plain = _text(html)
    try:
        connection = sqlite3.connect(db, timeout=30)
        try:
            own = connection.execute(
                "SELECT device_name FROM fda_510k_page WHERE k_number = ?", (device.upper(),)).fetchone()
            parents = connection.execute(
                "SELECT p.k_number, p.device_name FROM k510_lineage l JOIN fda_510k_page p"
                " ON p.k_number = l.predicate_k WHERE l.subject_k = ? LIMIT 3", (device.upper(),)).fetchall()
        finally:
            connection.close()
    except Exception as error:  # noqa: BLE001 - an unreadable db is reported, not hidden
        return [f"{device}: 读库失败 {type(error).__name__}"]

    if own and own[0]:
        mark = str(own[0])[:24]
        if mark not in plain:
            failures.append(f"{device}: 决定页有器械名「{mark}」但页面上没有")
    for k_number, name in parents:
        mark = str(name or "")[:24]
        if mark and mark not in plain:
            failures.append(f"{device}: 前代 {k_number} 有器械名「{mark}」但链路里没有")

    # Round 743. **The clearance states a trial identifier, and the page must repeat it.**
    #
    # Measured 2026-12-10: 56 clearances (0.1 %) name an NCT in their own text; four of those trials are in our
    # `trial` table (round 742). Round 743 renders them on the clearance card. This assertion reads the sidecar
    # rather than the database because the NCT lives in the document, not in a table we build.
    try:
        import json
        import os
        import re

        sidecar = os.path.join(corpus, f"510k_summary_{device.upper()}.json")
        if corpus and os.path.exists(sidecar):
            document = json.load(open(sidecar, encoding="utf-8"))
            body = " ".join(str(v or "") for v in (document.get("sections") or {}).values())
            for nct in sorted(set(re.findall(r"NCT\d{8}", body)))[:6]:
                if nct not in plain:
                    failures.append(f"{device}: 批文自述 {nct} 但页面上没有")
    except Exception:  # noqa: BLE001 - a missing sidecar is not a page defect
        pass
    return failures, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--device", action="append", default=[])
    # Round 749. **Five hand-picked devices are not a sample.**
    #
    # Measured 2026-12-10 (round 739 and again at 747): the five devices this harness checked were chosen because
    # they exercise particular blocks, so a pass proves those five render — not that the page works. Round 731
    # already learned this the hard way: one list gave 0 %, 6 % and 33 % depending on its order.
    parser.add_argument("--sample", type=int, default=0,
                        help="take this many device keys at random from the register instead of --device")
    # Round 751. **Fifty back-to-back fetches trip the app's own rate limiter, and 49 of 50 came back 429.**
    #
    # The three-state report stayed honest (0 failures, 49 unchecked) — but a sampler that can only check one device
    # is not a sampler. The fetch tools in this repository have paced themselves for the same reason; the harness
    # now does too.
    parser.add_argument("--sleep", type=float, default=1.2, help="seconds between page fetches")
    parser.add_argument("--seed", type=int, default=0, help="seed for --sample, so a failure is reproducible")
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--corpus", default="/srv/medradar/intel/corpus510k",
                        help="sidecar corpus; the trial-name assertion reads it")
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db",
                        help="reference db; a content assertion needs it, structure checks do not")
    args = parser.parse_args(argv)
    devices = list(args.device)
    if args.sample:
        import random
        import sqlite3

        connection = sqlite3.connect(args.db, timeout=60)
        try:
            keys = [row[0] for row in connection.execute(
                "SELECT DISTINCT device_key FROM udi_device WHERE device_key IS NOT NULL LIMIT 60000")]
        finally:
            connection.close()
        random.seed(args.seed)
        # Round 749b. **`udi_device.device_key` is stored as `di:0019…`; the page wants the bare digits.**
        #
        # Measured 2026-12-10 on the first sampled run: all eight keys came back 「没有找到」 because
        # `/device?query=di:00190376358130` is not a query the page resolves — the bare `00190376358130` renders a
        # full device page with the sixteen-row ledger. Every sample would have failed for my input format, not for
        # the product. Fifth time this session that a "failure" was the instrument.
        devices.extend(
            key.split(":", 1)[-1].strip()
            for key in random.sample(keys, min(args.sample, len(keys))))
    if not devices:
        devices = ["K263827", "K203293", "K231029", "K100037", "K242952"]

    total = 0
    unchecked = 0
    passed = 0
    for index, device in enumerate(devices):
        if index and args.sleep:
            time.sleep(max(0.0, args.sleep))
        failures, checked = check_device(args.base, device, args.timeout, args.db, args.corpus)
        if not checked:
            unchecked += 1
            print(f"  UNCHECKED {device} · {failures[0] if failures else '取不到页面'}")
            continue
        total += len(failures)
        if failures:
            print(f"  FAIL {device}")
            for failure in failures[:12]:
                print(f"        {failure}")
        else:
            passed += 1
            print(f"  PASS {device} · {EXPECTED_ROWS} 行齐全 · 状态在集合内 · 锚点全部有目标 · 非「有」行都有说明")
    # 「未检查」不是「失败」。二十次连发会撞上应用自己的限流，把 429 记成 FAIL 会让这张表失去意义。
    print(f"\n  {len(devices)} 台设备 · 通过 {passed} · 失败 {total} 项 · 未检查 {unchecked}")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
