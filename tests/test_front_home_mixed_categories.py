"""SEARCH-UNIFICATION-001B: homepage business lane must show product/company/regulatory, not only PMA rows."""
from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from medradar.radar.front import first_screen

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node runs the emitted browser module")


def test_homepage_keeps_product_company_and_regulatory_visible():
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
const item = (type,title,importance,source) => ({
  event_type:type, label:type, title, url:'https://example.org/'+encodeURIComponent(title),
  importance, confidence:0.8, detected_at:'2026-12-20T04:00:00Z', date:'2026-12-20',
  source_published_at:'2026-12-20', source:source || 'openfda'
});
const items = [
  item('regulatory_approval','REGULATORY APPROVAL ONE',0.65),
  item('regulatory_approval','REGULATORY APPROVAL TWO',0.65),
  item('regulatory_approval','REGULATORY APPROVAL THREE',0.65),
  item('product_launch','PRODUCT LAUNCH ONE',0.35,'medtech'),
  item('product_launch','PRODUCT LAUNCH TWO',0.35,'medtech'),
  item('product_launch','PRODUCT LAUNCH THREE',0.35,'medtech'),
  item('product_launch','PRODUCT LAUNCH FOUR',0.35,'medtech'),
  item('corporate_change','CORPORATE CHANGE ONE',0.5,'medtech'),
  item('corporate_change','CORPORATE CHANGE TWO',0.5,'medtech'),
  item('safety_event','SAFETY EVENT ONE',0.6,'openfda')
];
globalThis.fetch = async url => {
  if (url.includes('/feed')) return {ok:true,json:async()=>({total:0,items:[]})};
  return {ok:true,json:async()=>({total:items.length,by_type:{product_launch:4,corporate_change:2,regulatory_approval:3,safety_event:1},
    items})};
};
"""
    checks = r"""
await new Promise(resolve=>setImmediate(resolve));
const lead = nodes.get('[data-front-lead]').innerHTML;
assert.match(lead,/PRODUCT LAUNCH/);
const events = nodes.get('[data-col="events"] .slot').innerHTML;
assert.match(events,/PRODUCT LAUNCH/);
assert.match(events,/CORPORATE CHANGE/);
assert.match(events,/REGULATORY APPROVAL/);
assert.match(events,/SAFETY EVENT/);
"""
    result = subprocess.run(["node", "--input-type=module"], input=harness + module.group(1) + checks,
                            text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
