"""Regression: a patent backlog must not hide a current product change on the front page."""
from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from medradar.radar.front import first_screen


pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node runs the emitted browser module")


def test_product_change_leads_and_patent_identity_uses_the_correct_event_url():
    module = re.search(r'<script type="module">(.*?)</script>', first_screen(), re.S)
    assert module is not None
    harness = r"""
import assert from 'node:assert/strict';
const nodes = new Map();
globalThis.window = globalThis;
globalThis.document = {
  getElementById() { return {textContent: ''}; },
  querySelector(key) {
    if (!nodes.has(key)) nodes.set(key, {innerHTML:'', textContent:'', removeAttribute() {}});
    return nodes.get(key);
  }
};
const patent = {
  event_type:'patent', label:'专利', title:'Old patent',
  url:'https://patents.google.com/patent/US11457905B2',
  identity:{kind:'patent',value:'US11457905B2',url:'https://patents.google.com/patent/USUS11457905B2'},
  importance:0.6, detected_at:'2026-12-12T08:00:00Z', date:'2022-10-04'
};
const product = {
  event_type:'product_launch', label:'产品动态', title:'Stryker clearance',
  url:'https://example.org/product', importance:0.35,
  detected_at:'2026-12-12T07:00:00Z', date:'2026-12-11', source_published_at:'2026-12-12'
};
globalThis.fetch = async url => {
  if (url.includes('/feed')) return {ok:true,json:async()=>({total:0,items:[]})};
  return {ok:true,json:async()=>({total:22,by_type:{patent:21,product_launch:1},
    items:[...Array.from({length:21},()=>patent),product]})};
};
"""
    checks = r"""
await new Promise(resolve=>setImmediate(resolve));
const lead = nodes.get('[data-front-lead]').innerHTML;
assert.match(lead,/Stryker clearance/);
assert.doesNotMatch(lead,/Old patent/);
const events = nodes.get('[data-col="events"] .slot').innerHTML;
assert.doesNotMatch(events,/USUS11457905B2/);
assert.match(events,/https:\/\/patents.google.com\/patent\/US11457905B2/);
assert.match(events,/来源日期 2022-10-04/);
assert.match(events,/首次发现/);
assert.match(lead,/发布 2026-12-12/);
assert.match(nodes.get('[data-front-event-summary]').textContent,/产品动态 1/);
"""
    result = subprocess.run(["node", "--input-type=module"], input=harness + module.group(1) + checks,
                            text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr


def test_research_paths_and_date_semantics_are_in_the_server_shell():
    page = first_screen()
    assert '<h1 id="front-title">把一个器械问题，<span>变成可核对的研究结论。</span></h1>' in page
    for href in ("/daily", "/research", "/device", "/compare", "/map", "/flagship", "/demo"):
        assert f'href="{href}' in page
    assert "按首次发现归栏" in page
    assert "来源日期可能更早" in page
    assert 'data-front-lead' in page
    assert "limit=200" in page
    assert page.count('class="home-product-card"') == 3
    assert '/flagship/assets/intellivue-mx850-official.jpg' in page
    assert '/flagship/assets/farawave-31mm-flower.jpg' in page
    assert '/flagship/assets/evita-v800-official.jpg' in page
    assert "进入产品档案" in page and "下载技术报告 PDF" in page
    assert page.count('class="home-task"') == 6
    assert 'class="home-stat"' in first_screen(counters=[("设备注册", 1)])
