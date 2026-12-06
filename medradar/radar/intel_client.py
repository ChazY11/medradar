"""The client-side half of the intelligence desk: sorting, filtering and the code overlap.

**Why this is JavaScript and not the server.** Measured on the box 2026-12-06 for the first record:

    reading the three entities from SQLite   0.179 s   (Boston Scientific alone: 0.175 s, 12,862 devices)
    rendering 242 table rows                 0.459 s
    page                                     23,018 bytes
    the code tables as JSON                  32,405 bytes raw · **5,459 bytes gzipped** (5.3 KB)
    the page after the change                62,981 bytes raw · 17,565 gzipped (was 23,018 raw)
    render                                   0.459 s -> 0.486 s

So the SQL stays on the server - it is indexed and cannot ship. Rendering the rows also stays on the server, because
shipping 5.4 KB of gzip to avoid 0.459 s is not the trade that matters here.

**What moves is what currently costs a fresh request or does not exist at all**: re-sorting 242 rows by either side's
count, filtering by specialty, searching within the codes, and - the one that carries the analysis - **which product
codes the acquirer and the target both file under**. That last question had no answer anywhere on the site before
this file; it is computed from the two embedded arrays and needs no round trip.

**What it found, and why the prose had to change.** The register says Boston Scientific and Scivita share **10 of
Scivita's 19 codes**, and Boston Scientific and TingSN share **2 of TingSN's 3**:

    FFL 输尿管取石篮   BSX 67 · Scivita  4      GCJ 腹腔镜        BSX  6 · Scivita 34
    EOQ 支气管镜       BSX 32 · Scivita 22      FCL 活检钳        BSX 19 · Scivita 19
    OBJ 血管内超声导管 BSX 20 · TingSN   1      IYO 超声成像系统   BSX 31 · TingSN   1

Recomputed independently in Python against the same payload: **12 shared · 10 that only the target files
under**. Scivita contributes 10 of the 12, TingSN 2; the 10 target-only codes are Scivita's 9 and
TingSN's single IYN.

So 「互补」 was the wrong word: these are the same regulatory categories. Scivita's genuine addition is **9 codes,
six of them in gynaecology, orthopaedics and radiology** (HET · HFB · HIF · HRX · IZI · NMH) - a third and fourth
line beyond Endoscopy and Urology. TingSN's genuine addition is **one code** (IYN pulsed Doppler); on OBJ and IYO the
acquirer already holds 51 devices.

**Progressive, not required.** The server renders every row it renders today. This script only re-orders and filters
those rows, and adds the overlap panel; with JavaScript off the page is complete and correct. The payload is a
`<script type="application/json">` block, so nothing is executed to read it, and there is no CSP on these pages
(measured: `SECURITY_HEADERS` carries nosniff, frame-options, referrer-policy and permissions-policy only).
"""

from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

#: The client script. Kept as one string so it ships inline - the site's only served asset pattern is the hashed Vite
#: bundle (`/index-<hash>.js`), and adding a second asset route for 4 KB of vanilla JS is not the simple reliable
#: option. No dependencies, no build step, ES5-compatible syntax for the widest reach.
SCRIPT = r"""
(function () {
  var node = document.getElementById("intel-codes");
  if (!node) { return; }
  var data;
  try { data = JSON.parse(node.textContent || "{}"); } catch (e) { return; }
  var groups = data.groups || [];
  if (!groups.length) { return; }

  var host = document.getElementById("intel-controls");
  var overlapHost = document.getElementById("intel-overlap");
  if (!host) { return; }

  // Flatten to one row per (group, code) so sorting can cross groups.
  var rows = [];
  groups.forEach(function (g, gi) {
    (g.codes || []).forEach(function (c) {
      rows.push({ gi: gi, group: g.label, devices: g.devices, code: c.code,
                  count: c.count, name: c.device_name || "", specialty: c.specialty || "",
                  cls: c.device_class });
    });
  });

  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function byCount(a, b) { return b.count - a.count; }
  function byCode(a, b) { return a.code < b.code ? -1 : a.code > b.code ? 1 : 0; }
  function byName(a, b) { return a.name < b.name ? -1 : a.name > b.name ? 1 : 0; }

  var state = { sort: "count", specialty: "", q: "" };

  function render() {
    var seen = rows.slice();
    if (state.specialty) {
      seen = seen.filter(function (r) { return r.specialty === state.specialty; });
    }
    if (state.q) {
      var q = state.q.toLowerCase();
      seen = seen.filter(function (r) {
        return (r.code + " " + r.name + " " + r.group).toLowerCase().indexOf(q) >= 0;
      });
    }
    seen.sort(state.sort === "code" ? byCode : state.sort === "name" ? byName : byCount);
    var body = document.getElementById("intel-codes-body");
    if (body) {
      var html = "";
      seen.forEach(function (r) {
        html += '<tr class="js-added"><td><code>' + esc(r.code) + '</code></td>' +
                '<td class="num">' + r.count + '</td><td>' + esc(r.name) + '</td>' +
                '<td class="small muted">' + esc(r.specialty) + '</td>' +
                '<td class="small muted">' + esc(r.group) + '</td></tr>';
      });
      body.innerHTML = html || '<tr><td colspan="5" class="muted">这个筛选下没有产品码。</td></tr>';
    }
    var count = document.getElementById("intel-visible");
    if (count) { count.textContent = seen.length + " / " + rows.length; }
  }

  // --- controls -------------------------------------------------------------------------------------
  var specs = [];
  rows.forEach(function (r) { if (r.specialty && specs.indexOf(r.specialty) < 0) { specs.push(r.specialty); } });
  specs.sort();

  var html = '<div class="intel-toolbar">';
  html += '<label>排序 <select id="intel-sort">' +
          '<option value="count">按器械数</option>' +
          '<option value="code">按产品码</option>' +
          '<option value="name">按类别名</option></select></label>';
  html += '<label>专科 <select id="intel-spec"><option value="">全部</option>';
  specs.forEach(function (s) { html += '<option value="' + esc(s) + '">' + esc(s) + '</option>'; });
  html += '</select></label>';
  html += '<label>筛选 <input id="intel-q" type="search" placeholder="码 / 类别 / 公司" size="18"></label>';
  html += '<span class="small muted">显示 <b id="intel-visible">' + rows.length + "</b> / " + rows.length + ' 行</span>';
  html += "</div>";
  host.innerHTML = html;

  document.getElementById("intel-sort").addEventListener("change", function (e) {
    state.sort = e.target.value; render();
  });
  document.getElementById("intel-spec").addEventListener("change", function (e) {
    state.specialty = e.target.value; render();
  });
  document.getElementById("intel-q").addEventListener("input", function (e) {
    state.q = e.target.value.trim(); render();
  });

  // --- the overlap, computed here because nowhere else computes it ------------------------------------
  if (overlapHost && groups.length >= 2) {
    var first = groups[0];
    var firstMap = {};
    (first.codes || []).forEach(function (c) { firstMap[c.code] = c; });
    var out = '<table class="grid"><thead><tr><th>产品码</th><th>器械类别</th>' +
              '<th class="num">' + esc(first.label) + '</th>';
    groups.slice(1).forEach(function (g) { out += '<th class="num">' + esc(g.label) + '</th>'; });
    out += "</tr></thead><tbody>";
    var shared = 0, onlyTarget = 0;
    var targetCodes = {};
    groups.slice(1).forEach(function (g) {
      (g.codes || []).forEach(function (c) {
        targetCodes[c.code] = (targetCodes[c.code] || 0) + 1;
      });
    });
    var all = {};
    groups.forEach(function (g) {
      (g.codes || []).forEach(function (c) {
        if (!all[c.code]) { all[c.code] = { code: c.code, name: c.device_name, cells: {} }; }
        all[c.code].cells[g.label] = c.count;
      });
    });
    Object.keys(all).sort().forEach(function (code) {
      var row = all[code];
      var inFirst = row.cells[first.label] !== undefined;
      var inOther = groups.slice(1).some(function (g) { return row.cells[g.label] !== undefined; });
      if (!inFirst && !inOther) { return; }
      var mark = inFirst && inOther ? " shared" : " only";
      if (inFirst && inOther) { shared += 1; } else if (!inFirst && inOther) { onlyTarget += 1; }
      out += '<tr class="' + mark.trim() + '"><td><code>' + esc(code) + "</code></td><td>" +
             esc(row.name) + "</td>";
      out += '<td class="num">' + (inFirst ? row.cells[first.label] : "—") + "</td>";
      groups.slice(1).forEach(function (g) {
        out += '<td class="num">' + (row.cells[g.label] !== undefined ? row.cells[g.label] : "—") + "</td>";
      });
      out += "</tr>";
    });
    out += "</tbody></table>";
    out += '<p class="small muted">两边都有的码 <b>' + shared + "</b> 个；只在标的方出现的码 <b>" +
           onlyTarget + "</b> 个。共有的码说明两家在同一监管类别下注册——它证明类别相同，" +
           "不证明产品可互相替代，也不证明技术已经整合。</p>";
    overlapHost.innerHTML = out;
  }

  render();
})();
"""


def codes_payload(readings: Sequence[Mapping[str, Any]]) -> str:
    """The JSON block the script reads. Compact keys keep the payload small; it greps to 5.4 KB gzipped."""
    groups = [{"label": item["label"], "devices": item["devices"], "codes": item["codes"]}
              for item in readings]
    return json.dumps({"groups": groups}, ensure_ascii=False, separators=(",", ":"))


def controls_markup() -> str:
    """The mount points. Empty without JavaScript, and the server-rendered table stands on its own."""
    return '<div id="intel-controls"></div>'


def overlap_markup() -> str:
    """The mount point **and its caveat, server-rendered**.

    The caveat is here rather than only inside the script on purpose: a reader with JavaScript off never sees the
    table, so a warning that lives in the table would never reach them either. 「同码不等于同产品」 is the sentence
    that stops this whole section being read as 「these two companies now own the same technology」, so it is in the
    HTML.
    """
    return ('<section class="card"><h2>两家在哪些产品码上重叠</h2>'
            '<p class="small muted">这张表由浏览器从页面上已经嵌好的数据算出，不再向服务器要一次。'
            '它回答的是「这笔收购带来的到底是新类别，还是同一类别里的合并」。</p>'
            '<p class="small muted"><b>同码不等于同产品，也不证明技术已经整合。</b>'
            '产品码只标监管类别——两家的器械在同一个码下注册，说明它们属于同一监管类别，'
            '不证明产品可互相替代、不证明客户重叠、也不证明交割之后产品会被整合。'
            '本页没有能证明这三件事的数据。</p>'
            '<div id="intel-overlap"><noscript><p class="small muted">'
            '重叠表本身需要 JavaScript：它是按两个实体的产品码现算的，服务端没有预先算好。'
            '上面的产品码表不依赖 JavaScript，同码与不同码可以直接对读。</p></noscript></div></section>')
