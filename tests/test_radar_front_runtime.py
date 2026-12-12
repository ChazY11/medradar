"""Exercise what the browser runs. A 200 and matching copy hid a fatal JS parse error."""
import re
import shutil
import subprocess
import unittest

from medradar.radar.front import first_screen


class FrontRuntime(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is needed to run the inline module")
    def test_front_module_fills_each_slot_even_when_its_neighbour_fails(self):
        module, = re.findall(r'<script type="module">(.*?)</script>', first_screen(), re.S)
        # Keep the fake DOM tiny. Run the actual emitted module including its fetch calls.
        harness = r"""
import assert from 'node:assert/strict';
const nodes = new Map();
globalThis.window = globalThis;
globalThis.document = {
  getElementById() {return null},
  querySelector(key) {
    if (!nodes.has(key)) nodes.set(key, {busy:true, removeAttribute(k) {
      assert.equal(k, 'aria-busy'); this.busy=false;
    }});
    return nodes.get(key);
  }
};
const urls = [];
globalThis.fetch = async url => {
  urls.push(new URL(url, 'https://example.org'));
  if (url.includes('/feed')) return {ok:false,status:503};
  return {ok:true,json:async()=>({total:4,items:[
    {title:'A&B',url:'javascript:noop',identity:{kind:'510k',value:'K123456'}}]})};
};
"""
        checks = r"""
await new Promise(resolve=>setImmediate(resolve));
assert.equal(urls.length,2);
const papers = urls.find(u=>u.pathname.endsWith('/feed')).searchParams;
assert.equal(papers.get('scope'),'observed');
assert.equal(papers.get('tier'),'HIGH_RELEVANCE');
assert.equal(papers.get('admission_days'),'1');
const events = urls.find(u=>u.pathname.endsWith('/events')).searchParams;
assert.equal(events.get('days'),'1');
assert.equal(events.get('basis'),'detected');
const failed = nodes.get('[data-col="papers"] .slot');
const good = nodes.get('[data-col="events"] .slot');
assert.equal(failed.busy,false);
assert.equal(good.busy,false);
assert.match(failed.innerHTML,/503/);
// A single event becomes the lead rather than being duplicated in the lower stream.
const eventText = good.innerHTML + nodes.get('[data-front-lead]').innerHTML;
assert.match(eventText,/K 号 K123456/);
assert.match(eventText,/A&amp;B/);
assert.doesNotMatch(eventText,/javascript:/);
assert.match(nodes.get('[data-col="events"] .count').textContent,/1 \/ 4/);
assert.doesNotMatch(nodes.get('[data-col="papers"] .count').textContent,/载入中/);
"""
        result = subprocess.run(["node", "--input-type=module"], input=harness + module + checks,
                                encoding="utf-8", capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
