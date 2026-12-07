"""Ten companies on one screen, drawn by the browser, with no composite score.

Round 305. Round 304 measured that the site has **zero graphs** and that `/map`'s prose describes one it cannot
draw. This is the first graph that actually exists, and it is built the way the brief asked for: the server
ships numbers, the browser draws.

**Why the browser draws it.** `/compare` is the only page on the site that computes live - 0.52 s for four
companies, about 0.15 s per uncached company (round 303). Layout is presentation, not query work, and the
numbers are already in the payload.

**Why there is no composite score.** Five quantities on three bases, three samples and three meanings - rounds
293, 294 and 295 each added a page note because compressing them into one number is the failure this programme
keeps finding. A bar at 100% here means *largest of these ten*, not *best*, and the page says so twice: once
above the chart and once under it.

**Why each metric is normalised separately.** Devices are counted in the millions and PMA approvals in the
hundreds. Putting them on one axis would make the PMA bar invisible, and ranking them together would assert a
trade-off nobody measured.

**Why the table survives.** The chart is an enhancement. With JavaScript disabled - or a crawler, or a text
browser - the table underneath is the page, and it carries every number the chart does plus the links.
"""

from __future__ import annotations

import json
import threading
from typing import Any, Mapping, Sequence

#: Each bar is scaled against the largest of the ten for that metric, never against another metric.
METRICS: tuple[tuple[str, str, str], ...] = (
    ("devices", "注册设备", "台"),
    ("clearances", "510(k) 批文", "个批文号"),
    ("pma", "PMA 高风险批准", "个批文号"),
    ("failures", "失效记录", "条"),
    ("studies", "在研试验", "个"),
)

#: The notes that must travel with the chart. Each was measured on a specific round and each fixes a reading a
#: reader would otherwise get wrong from a bar of the right length.
CAVEATS: tuple[str, ...] = (
    "条形长度是<b>十家之内的相对大小</b>，不是「更好」或「更差」。五个量<b>各自</b>归一化——器械以百万计、"
    "PMA 以百计数，画在同一根轴上 PMA 会看不见。条长用<b>对数刻度</b>：实测百特的 2,994 台器械是捷迈邦美 "
    "133,737 台的 2.2%，线性条只有三个像素，读者会看到八家和一道空隙。轴上写明了刻度，条尾的数字是原值。",
    "失效记录<b>不是故障率</b>，不能用来比谁更安全：MAUDE 的品牌字段是自由文本、上报自愿，"
    "我们表里最大的那行属于一家分销商（第 293 轮，按台摊 13 倍跨度）。",
    "专利在库里 <b>980 件这个样本之内</b>，其中 68% 是脊柱与骨科——一个 0 通常意味着这家不做那个赛道"
    "（第 294 轮）。",
    "510(k) 与 PMA <b>不可相加</b>：一个按法人 DUNS 匹配、一个按申请人名匹配，且是两个不同的上市通道"
    "（第 295 轮）。",
)


def payload(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The ten groups' numbers, shaped for the client. No conclusions - the browser draws, it does not decide.

    `rows` is one dict per group, each carrying `label`, `key` and the five quantities. Anything missing is
    `None` and draws no bar, which is a different picture from a bar of length zero.
    """
    series: list[dict[str, Any]] = []
    for row in rows:
        entry: dict[str, Any] = {"key": str(row.get("key") or ""), "label": str(row.get("label") or "")}
        for metric, _title, _unit in METRICS:
            value = row.get(metric)
            entry[metric] = None if value is None else int(value)
        series.append(entry)
    maxima = {
        metric: max([entry[metric] for entry in series if entry[metric] is not None] or [0])
        for metric, _title, _unit in METRICS
    }
    return {"series": series, "maxima": maxima,
            "metrics": [{"key": key, "title": title, "unit": unit} for key, title, unit in METRICS]}


#: Round 394, 20-round page-performance block. `/groups` renders ten groups, and it paid for **two** passes over the
#: store: `groups.summary` (memoised in round 390) and this one. Measured 2026-12-07 on the production store: ten
#: `product_codes` calls cost **1.833 s**, every render, on a page whose summary side had already been reduced to a
#: dict lookup.
#:
#: Same invalidation as the summary cache and for the same reason: the data only moves when a collection run writes
#: the store, so the file's mtime is the one event that can make a cached answer wrong. The key carries the path and the
#: group label; it deliberately does **not** carry the connection, because the web opens a fresh one per request and
#: that made every lookup a miss (measured in round 390).
_PRODUCT_CODE_CACHE: dict[tuple[str, int, str], frozenset[str]] = {}

#: Round 418. Serialises the computation, not just the cache write. `py-spy` caught two worker threads at the same
#: line inside `product_codes`; this is what stops the second one repeating the first one's twenty queries and, in the
#: worst case, exhausting the AnyIO worker pool for every other page.
_CODES_LOCK = threading.Lock()


def _cache_key(store: Any, group: Any) -> tuple[str, int, str] | None:
    try:
        row = store.conn.execute("PRAGMA database_list").fetchone()
        path = str(row[2] or "") if row else ""
        if not path:
            return None
        import os
        # Round 394: **rounded to the minute**, because a raw mtime never hits on a store that is being
        # written - measured 2026-12-07 the file moved 0.95 s between two renders and the cache MISSED both
        # times. The store is a reference snapshot refreshed by a collection run; sixty seconds of lag is
        # finer than the 300 s page cache in front of this page, so a reader never sees the difference.
        return (path, round(os.path.getmtime(path) / 60.0), str(getattr(group, "label", "")))
    except Exception:  # noqa: BLE001 - no key means no cache, never a wrong number
        return None


def product_codes(store: Any, group: Any) -> set[str]:
    """The product codes this group's registered devices carry.

    Round 309. **The patterns are not retyped here** - `groups._entities` owns them, and a copy would drift
    (round 262's rule: a check that retypes a definition cannot detect a wrong definition). `_entities` gives
    the DUNS set from `udi_company` in 0.10 s; this then reads `udi_device` by `labeler_duns`, which is indexed.

    Measured on the production store: ten groups in **2.6 s**, 77 codes for 百特 to 511 for 美敦力.
    """
    _key = _cache_key(store, group)
    if _key is not None:
        _hit = _PRODUCT_CODE_CACHE.get(_key)
        if _hit is not None:
            return set(_hit)

    # Round 418. **One computation per key, and only one.**
    #
    # A `py-spy dump` of the production process on 2026-12-07 caught the pile-up directly - two AnyIO worker threads
    # at the same time, both here:
    #
    #     Thread 875230 (idle): product_codes (medradar/radar/groups_chart.py:128)
    #     Thread 875585 (idle): product_codes (medradar/radar/groups_chart.py:128)
    #
    # The page's own `single_flight` guards the HTML, not this. So N concurrent readers each walked past the empty
    # cache, each ran the ten `product_codes` queries (measured cold: 2.045 s), and all of them serialised on the
    # store's single shared SQLite connection. One reader alone is ~9 s; ten queued behind each other is the 120 s
    # timeout - and ten threads held for 120 s is the AnyIO pool exhausted, which is why `/` started timing out too.
    #
    # The lock is held across the compute on purpose: they share one connection, so parallel computation would gain
    # nothing, and this way the second caller finds the cache filled instead of repeating the work.
    with _CODES_LOCK:
        if _key is not None:
            _hit = _PRODUCT_CODE_CACHE.get(_key)
            if _hit is not None:
                return set(_hit)

        from . import groups as _groups

        entities = _groups._entities(store, group)
        # `_entities` merges by upper-cased name and keeps **every** DUNS behind that name (round 72: a legal name
        # can hold more than one). Taking only `duns[0]` would drop the rest and quietly narrow the network.
        duns = [str(dun) for item in entities for dun in (item.get("duns") or []) if dun]
        if not duns:
            return set()
        marks = ",".join("?" for _ in duns)
        rows = store.conn.execute(
            f"SELECT DISTINCT je.value FROM udi_device d, json_each(d.product_codes) je "
            f"WHERE d.labeler_duns IN ({marks}) AND d.product_codes IS NOT NULL", duns).fetchall()
        _result = frozenset(str(row[0]) for row in rows if row and row[0])
        if _key is not None:
            _PRODUCT_CODE_CACHE[_key] = _result
        return set(_result)


def overlap(codes: Mapping[str, Sequence[str]]) -> dict[str, Any]:
    """The pairwise shared-product-code matrix, plus the codes three or more groups stand on.

    Round 308. `codes` maps a group label to the product codes its registered devices carry - read off
    `udi_device.product_codes` (a JSON array) joined to the DUNS set `groups.py` produces. Measured on the
    production store 2026-12-05: ten groups, 2.6 s, and the widest pair shares **176 codes** (捷迈邦美 × 史赛克).

    **What this measures is breadth, not competition, and the caller must say so.** A product code is an FDA
    regulatory category, not a market segment - `LLZ` is "System, Image Processing, Radiological", which holds
    everything from an AI reading aid to a surgical navigation console. Measured: the firms with the most
    devices under LLZ are MAZOR ROBOTICS (532) and BIOMET MICROFIXATION (297); the ten groups appear with a
    handful each. So a shared-code count says both sides reach into the same category, and nothing about who
    is winning in it.

    `codes_per_pair` is the count; `by_code` carries the groups present on each multi-party code so the page can
    show who, not just how many.
    """
    labels = [label for label in codes if codes[label]]
    sets = {label: {str(code) for code in codes[label] if code} for label in labels}
    matrix: dict[str, dict[str, int]] = {label: {} for label in labels}
    for left in labels:
        for right in labels:
            matrix[left][right] = len(sets[left] & sets[right])
    holders: dict[str, list[str]] = {}
    for label in labels:
        for code in sets[label]:
            holders.setdefault(code, []).append(label)
    shared = sorted(((len(who), code) for code, who in holders.items() if len(who) >= 3),
                    key=lambda item: (-item[0], item[1]))
    return {
        "labels": labels,
        "matrix": matrix,
        "codes_total": {label: len(sets[label]) for label in labels},
        "multi_party": [{"code": code, "groups": sorted(holders[code]), "count": count}
                        for count, code in shared],
        "multi_party_total": len(shared),
    }


#: The matrix is drawn as a table and coloured by the browser. Without script the numbers are still there - a
#: grid of integers is readable on its own, which is why this does not need a chart library to be useful.
OVERLAP_CAVEAT: str = (
    "「共享多少个产品码」量的是<b>广度</b>——一家伸手进了多少条监管分类——<b>不是竞争强度</b>。"
    "产品码是 FDA 的监管分类，不是市场：<code>LLZ</code> 是「放射影像处理系统」，从 AI 阅片软件到手术导航控制台"
    "都装得下。实测 <code>LLZ</code> 上真正占量的是 MAZOR ROBOTICS（532 台）、BIOMET MICROFIXATION（297）、"
    "Riverain Technologies（253）——这十家各自只有零星几台。"
    "<b>而且一条 1 台对 5,000 台的共享码，和一条 200 台对 180 台的，在这个数上分数相同</b>——"
    "这是本指标最大的失真处。要判断谁在哪儿争，得看那条码上各自的器械数，不在这里。"
)

_MATRIX_SCRIPT = """
(function () {
  var host = document.getElementById('overlap-matrix');
  if (!host) { return; }
  var data = JSON.parse(document.getElementById('overlap-data').textContent);
  if (!data || !data.labels || !data.labels.length) { return; }
  var cells = host.querySelectorAll('td[data-value]');
  var peak = 0;
  cells.forEach(function (cell) {
    var v = parseInt(cell.getAttribute('data-value'), 10) || 0;
    if (v > peak) { peak = v; }
  });
  cells.forEach(function (cell) {
    var v = parseInt(cell.getAttribute('data-value'), 10) || 0;
    var self = cell.getAttribute('data-self') === '1';
    // The diagonal is the group's own code count; colouring it would make it look like a comparison.
    if (self) { cell.style.background = 'transparent'; return; }
    var share = peak > 0 ? v / peak : 0;
    cell.style.background = 'rgba(70, 110, 200, ' + (0.06 + share * 0.5).toFixed(3) + ')';
  });
})();
"""


def _overlap_table(result: Mapping[str, Any]) -> str:
    labels = list(result.get("labels") or [])
    matrix = result.get("matrix") or {}
    if not labels:
        return ""
    head = "".join(f"<th>{_esc(label)}</th>" for label in labels)
    body = []
    for left in labels:
        row = [f"<th>{_esc(left)}</th>"]
        for right in labels:
            value = int((matrix.get(left) or {}).get(right) or 0)
            self_cell = "1" if left == right else "0"
            row.append(f'<td class="num" data-value="{value}" data-self="{self_cell}">{value}</td>')
        body.append("<tr>" + "".join(row) + "</tr>")
    # Round 309. **An 11-column grid does not fit a phone.** Measured at 390 px: the table is 611 px wide inside
    # a 343 px card, and because the page does not scroll horizontally, the rightmost four groups were
    # unreachable - present in the markup, absent from the screen.
    #
    # **And `overflow-x: auto` alone did not fix it.** Measured after adding it: `wrapperScrollWidth ===
    # wrapperClientWidth === 311`, because a table with automatic layout *shrinks* its cells to fit instead of
    # overflowing. Nothing was left to scroll and the columns were merely narrower. The table needs a
    # `min-width` so it refuses to compress below a readable column, and the wrapper needs the overflow to
    # serve it. Two properties, and only together do they work.
    return (f'<div class="card" id="overlap-matrix">'
            f'<div style="overflow-x:auto"><table style="min-width:560px">'
            f'<thead><tr><th>共享产品码</th>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>'
            '<p class="small muted">对角线是那家自己的产品码数，不是和他自己「共享」——所以不上色。'
            '手机上这张表可以左右滑动。</p></div>')


def _multi_party_list(result: Mapping[str, Any], *, limit: int = 12) -> str:
    rows = (result.get("multi_party") or [])[:limit]
    if not rows:
        return ""
    items = "".join(
        f'<li><code>{_esc(str(item["code"]))}</code> · <b>{item["count"]}</b> 家 · '
        f'{_esc("、".join(item["groups"]))}</li>'
        for item in rows)
    return (f'<div class="card"><h2>三家以上同时在场的产品码（共 {result.get("multi_party_total")} 个）</h2>'
            f'<ul class="small">{items}</ul></div>')


def overlap_payload(result: Mapping[str, Any]) -> dict[str, Any]:
    """Only what the browser needs to colour the grid: the labels, and the peak so the scale is shareable."""
    matrix = result.get("matrix") or {}
    peak = 0
    for left, row in matrix.items():
        for right, value in row.items():
            if left != right:
                peak = max(peak, int(value or 0))
    return {"labels": list(result.get("labels") or []), "peak": peak}


def per_entity_sentence(rows: Sequence[Mapping[str, Any]]) -> str:
    """The arithmetic said out loud - and it is about structure, not rank.

    Round 329. Read from the other line's `_per_entity_sentence` (their round 80), which had the insight and the
    caveat but computed it on `/compare`, where its rows carry neither `entities` nor `devices`. **Here the rows
    do**, so the division is possible: trials per legal entity and devices per legal entity say whether a group's
    totals come from wide registration or from depth.

    Their version also hard-codes 「三家里最高的」, which was true of a page that compared three. This one names the
    runner-up instead, so it cannot go stale when a fourth group exists.

    **The sentence never says better.** A high trial-per-entity or a low device-per-entity is a registration
    structure; the data cannot support a quality claim, so none is made.
    """
    usable = [row for row in rows
              if (row.get("entities") or 0) and isinstance(row.get("studies"), int)
              or (row.get("entities") or 0) and isinstance(row.get("devices"), int)]
    if len(usable) < 2:
        return ""

    def average(row: Mapping[str, Any], key: str) -> float | None:
        count = int(row.get("entities") or 0)
        value = row.get(key)
        if not count or not isinstance(value, int):
            return None
        return value / count

    trials = [(str(row.get("label") or row.get("key") or "?"), average(row, "studies")) for row in usable]
    trials = [pair for pair in trials if pair[1] is not None]
    devices = [(str(row.get("label") or row.get("key") or "?"), average(row, "devices")) for row in usable]
    devices = [pair for pair in devices if pair[1] is not None]
    if len(trials) < 2 or len(devices) < 2:
        return ""

    trials.sort(key=lambda pair: -pair[1])
    devices.sort(key=lambda pair: -pair[1])
    return (f'<p class="small">按法人平摊：<b>{_esc(trials[0][0])}</b> 每个法人平均 '
            f'<b>{trials[0][1]:,.0f}</b> 个试验（其次 {_esc(trials[1][0])} {trials[1][1]:,.0f}）；'
            f'<b>{_esc(devices[0][0])}</b> 每个法人平均 <b>{devices[0][1]:,.0f}</b> 台器械'
            f'（登记最分散，其次 {_esc(devices[1][0])} {devices[1][1]:,.0f}）。'
            '这是<b>登记结构</b>差异，不是优劣——注册多不等于产品线深，'
            '试验多也可能是同一款产品拆成多个多中心研究。</p>')


def depth_section(snapshot: Mapping[str, Any] | None, *, snapshot_at: str = "") -> str:
    """The threshold table and the widest codes - or an honest note that the snapshot is not there.

    Round 311. Measured: 208 of the 279 shared codes carry two groups with ≥10 devices each, 96 carry two with
    ≥100. That is what turns 「共享 279」 into something a reader can act on, and it comes from a 21.8 s scan, so
    it arrives as a snapshot rather than a computation.

    **An absent snapshot is stated.** A page that silently drops the section leaves the reader unable to tell
    「nothing overlaps」 from 「nobody ran the tool」 - the distinction this programme has spent rounds on.
    """
    if not snapshot:
        return ('<div class="card"><h2>重叠有多深</h2>'
                '<p class="small muted"><b>这个数还没算过。</b>'
                '它要扫一遍 520 万台器械（约 22 秒），所以不在请求里算，而是由 '
                '<code>tools/build_overlap_snapshot.py</code> 写成快照、夜间刷新。'
                '看不到这张表，意思是<b>还没有人跑过它</b>，不是「没有重叠」。</p></div>')

    thresholds = snapshot.get("thresholds") or []
    total = int(snapshot.get("multi_party") or 0)
    rows = "".join(
        f'<tr><td class="num">≥2 家各有 ≥{int(row.get("threshold") or 0)} 台</td>'
        f'<td class="num">{int(row.get("codes") or 0)}</td>'
        f'<td class="num">{100.0 * int(row.get("codes") or 0) / total:.0f}%</td></tr>'
        for row in thresholds) if total else ""
    when = f'<p class="small muted">快照：{_esc(snapshot_at)}</p>' if snapshot_at else ""

    widest = []
    for item in (snapshot.get("widest") or [])[:8]:
        devices = item.get("devices") or {}
        parts = "、".join(
            f'{_esc(str(label))} {int(n):,}'
            for label, n in sorted(devices.items(), key=lambda kv: -int(kv[1])))
        widest.append(f'<li><a href="/code?code={_quote(str(item.get("code") or ""))}">'
                      f'<code>{_esc(str(item.get("code") or ""))}</code></a> · '
                      f'{int(item.get("groups") or 0)} 家 · {parts}</li>')

    return ('<div class="card"><h2>重叠有多深</h2>'
            + when
            + f'<p class="small">三家以上同时在场的产品码共 <b>{total}</b> 个。'
              '下面按「有几家在那个码上各自登记了至少 N 台器械」分层——'
              '一层比一层接近真正的重叠。</p>'
            + f'<table><thead><tr><th>口径</th><th>码数</th><th>占 {total}</th></tr></thead>'
              f'<tbody>{rows}</tbody></table>'
            + '<h3>最宽的八条（每家在那个码上的器械数）</h3>'
            + f'<ul class="small">{"".join(widest)}</ul>'
            + '<p class="small muted"><b>每条码的器械数可以点开核对。</b>'
              '注意每条上各家的绝对量都不大：一个码全表几千台，十家里最多的也只占几个百分点——'
              '这些分类握在专业厂商手里。</p></div>')


def _fmt(value: Any) -> str:
    return "—" if value is None else f"{int(value):,}"


def _table(rows: Sequence[Mapping[str, Any]]) -> str:
    head = "".join(f"<th>{title}</th>" for _k, title, _u in METRICS)
    body = "".join(
        "<tr><td>"
        f'<a href="/company?q={_quote(str(row.get("key") or ""))}">{_esc(str(row.get("label") or ""))}</a>'
        "</td>"
        + "".join(f'<td class="num">{_fmt(row.get(m))}</td>' for m, _t, _u in METRICS)
        + "</tr>"
        for row in rows)
    return (f'<div class="card"><table><thead><tr><th>集团</th>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def _esc(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _quote(value: str) -> str:
    from urllib.parse import quote
    return quote(value)


#: Deliberately plain: no framework, no build step, ~50 lines. It reads the JSON block, sorts by the first
#: metric, and writes `<rect>` elements. A page with no JavaScript still shows the table.
_SCRIPT = """
(function () {
  var data = JSON.parse(document.getElementById('groups-chart-data').textContent);
  var host = document.getElementById('groups-chart');
  if (!host || !data || !data.series || !data.series.length) { return; }
  var NS = 'http://www.w3.org/2000/svg';
  // Round 306. `chartW` used to equal the whole drawing width, so the value label - placed at
  // `labelW + w + 4` - ran past the viewBox and got clipped. Measured in a real browser: every full-length bar
  // read 「98,」 「2,」 「1」 instead of its number. The bar and the label share the width now: `VALUE_W` is
  // reserved for the widest number the dataset can produce (seven digits plus commas at font-size 11).
  var rowH = 26, gap = 8, labelW = 92, chartW = 356, VALUE_W = 100, axisH = 18;

  data.metrics.forEach(function (metric) {
    var max = data.maxima[metric.key] || 0;
    var block = document.createElement('div');
    block.className = 'chart-block';
    var title = document.createElement('h3');
    title.textContent = metric.title + '（对数刻度，十家之内的相对大小，不是好坏）';
    block.appendChild(title);

    var svg = document.createElementNS(NS, 'svg');
    var h = data.series.length * rowH + axisH;
    svg.setAttribute('viewBox', '0 0 ' + (labelW + chartW + VALUE_W) + ' ' + h);
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', metric.title + '：十家相对大小（对数刻度）');

    // Sorted descending so the shape is readable; ties keep their order.
    var rows = data.series.slice().sort(function (a, b) {
      return (b[metric.key] || 0) - (a[metric.key] || 0);
    });
    // **Log scale, and this is the whole reason the chart is readable.** Linear bars over counts spanning two
    // to three orders of magnitude make nine of ten rows invisible: measured, 百特's 2,994 devices is 2.2% of
    // 捷迈邦美's 133,737, so the bar would be three pixels and the reader would see eight companies and a gap.
    // A log axis is the standard honest answer for magnitudes - it is labelled on the heading and again below.
    var top = Math.log(Math.max(1, max) + 1);
    rows.forEach(function (entry, i) {
      var y = i * rowH + 2;
      var label = document.createElementNS(NS, 'text');
      label.setAttribute('x', '0');
      label.setAttribute('y', y + 14);
      label.setAttribute('font-size', '11');
      label.textContent = entry.label;
      svg.appendChild(label);

      var value = entry[metric.key];
      if (value === null) {
        var dash = document.createElementNS(NS, 'text');
        dash.setAttribute('x', labelW + 4);
        dash.setAttribute('y', y + 14);
        dash.setAttribute('font-size', '11');
        dash.setAttribute('fill', '#888');
        dash.textContent = '— 未采集';
        svg.appendChild(dash);
        return;
      }
      var w = Math.max(1, (Math.log(value + 1) / (top || 1)) * chartW);
      var rect = document.createElementNS(NS, 'rect');
      rect.setAttribute('x', labelW);
      rect.setAttribute('y', y + 3);
      rect.setAttribute('width', w);
      rect.setAttribute('height', rowH - 10);
      rect.setAttribute('fill', 'currentColor');
      rect.setAttribute('opacity', '0.55');
      svg.appendChild(rect);

      var num = document.createElementNS(NS, 'text');
      num.setAttribute('x', labelW + w + 4);
      num.setAttribute('y', y + 14);
      num.setAttribute('font-size', '11');
      num.textContent = value.toLocaleString();
      svg.appendChild(num);
    });
    block.appendChild(svg);
    host.appendChild(block);
  });
  host.hidden = false;
})();
"""


def chart_page(*, rows: Sequence[Mapping[str, Any]], snapshot_at: str = "",
               overlap_result: Mapping[str, Any] | None = None,
               depth: Mapping[str, Any] | None = None,
               depth_at: str = "") -> str:
    """The whole page body: the five-metric chart, then the overlap matrix, then the notes.

    Round 309 added the matrix. Both sections answer 「比较各家」 and they answer different questions: the first
    is *how much of each thing* a group holds, the second is *how many regulatory categories it shares* with the
    others. Neither is a ranking, and the matrix's caveat exists because its number is the easier one to misread.
    """
    from .pages import esc, layout

    data = payload(rows)
    block = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    caveats = "".join(f"<li>{note}</li>" for note in CAVEATS)
    when = f'<p class="small muted">数据快照：{esc(snapshot_at)}</p>' if snapshot_at else ""
    body = (
        "<h1>前十家并排</h1>"
        '<p class="lede">同一把尺子量五件事，<b>各自归一化</b>。这张图不排名、不打分、不给结论——'
        "它只把数字放好，让形状能被看见。</p>"
        + when
        + '<div id="groups-chart" hidden></div>'
        + f'<script type="application/json" id="groups-chart-data">{block}</script>'
        + "<noscript><p class=\"small muted\">这张图需要 JavaScript；下面这张表是同样的数字，"
          "没有脚本也能读。</p></noscript>"
        + "<h2>数字（不依赖脚本）</h2>"
        + _table(rows)
        + '<div class="card"><h2>读这张图之前必须知道的四件事</h2>'
        + f'<ul class="small">{caveats}</ul></div>'
        + f"<script>{_SCRIPT}</script>")
    if overlap_result:
        matrix_block = json.dumps(overlap_payload(overlap_result), ensure_ascii=False).replace("</", "<\\/")
        body += ('<h2>谁和谁站在同一个产品码上</h2>'
                 '<p class="lede">格子里是<b>共享的产品码个数</b>。颜色越深越多，对角线是那家自己的码数。</p>'
                 + _overlap_table(overlap_result)
                 + f'<script type="application/json" id="overlap-data">{matrix_block}</script>'
                 + _multi_party_list(overlap_result)
                 + per_entity_sentence(rows)
                 + f'<div class="card"><h2>这个数不能当竞争强度读</h2>'
                   f'<p class="small">{OVERLAP_CAVEAT}</p></div>'
                 + f"<script>{_MATRIX_SCRIPT}</script>"
                 + depth_section(depth, snapshot_at=depth_at))
    body += '<p class="small muted"><a href="/">← 回到查询</a></p>'
    return layout(title="前十家并排 · MedRadar", body=body, active="company")
