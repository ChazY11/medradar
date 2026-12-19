"""SHOWCASE-001: off-topic generic newswire cannot lead the MedRadar front page."""
from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from medradar.radar.event_focus import classify_event
from medradar.radar.front import first_screen


def test_generic_newswire_health_pr_without_device_signal_is_off_topic():
    for title in (
        "PADCEV™ (enfortumab vedotin) in Combination with Keytruda® Approved in Japan",
        "EVS Launches AssureFaceMatch to Help Prevent Account Takeover Through Biometric Authentication",
        "ARMOUR Families Receives $200,000 Grant to Complete and Launch Shokarya: The Noble Grief",
        "Atlas Protocol Launches Clinician-Guided Platform for Peptide Care",
        "FirstComm Expands Cloud Communications Portfolio with Launch of NexHealth",
    ):
        result = classify_event({"source_id": "news_prnews_health", "title": title,
                                 "event_type": "product_launch"})
        assert result["focus"] == "off_topic", title


def test_device_signal_and_curated_sources_are_core():
    device = classify_event({"source_id": "news_prnews_health",
                             "title": "Medtronic launches a catheter with new sensor"})
    assert device["focus"] == "core" and "catheter" in device["reason"]
    fda = classify_event({"source_id": "openfda_recall", "title": "Ventilator correction"})
    assert fda["focus"] == "core"
    medtech = classify_event({"source_id": "news_medtechdive", "title": "Stryker launches imaging system"})
    assert medtech["focus"] == "core"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node runs the emitted browser module")
def test_off_topic_newswire_does_not_win_front_lead_over_core_product():
    module = re.search(r'<script type="module">(.*?)</script>', first_screen(), re.S)
    assert module is not None
    harness = r"""
import assert from 'node:assert/strict';
const nodes = new Map();
globalThis.window = globalThis;
globalThis.document = { getElementById(){return {textContent:''};}, querySelector(key){
  if(!nodes.has(key)) nodes.set(key,{innerHTML:'',textContent:'',removeAttribute(){}});
  return nodes.get(key);
}};
const chatter = {event_type:'product_launch', label:'上市', title:'EVS Launches Biometric Authentication',
  source:'news_prnews_health', focus:'off_topic', importance:0.35,
  detected_at:'2026-12-18T18:16:19Z', date:'2026-12-18'};
const product = {event_type:'product_launch', label:'产品动态', title:'Medtronic launches a catheter',
  source:'news_medtechdive', focus:'core', importance:0.8,
  detected_at:'2026-12-18T09:00:00Z', date:'2026-12-18'};
globalThis.fetch = async url => {
  if (url.includes('/feed')) return {ok:true,json:async()=>({total:0,items:[]})};
  return {ok:true,json:async()=>({total:2,by_type:{product_launch:2},items:[chatter,product]})};
};
"""
    checks = r"""
await new Promise(resolve=>setImmediate(resolve));
const lead = nodes.get('[data-front-lead]').innerHTML;
assert.match(lead,/Medtronic launches a catheter/);
assert.doesNotMatch(lead,/EVS Launches/);
const events = nodes.get('[data-col="events"] .slot').innerHTML;
assert.doesNotMatch(lead,/EVS Launches/);
assert.doesNotMatch(events,/EVS Launches/);
assert.doesNotMatch(events,/EVS Launches|Biometric Authentication/);
"""
    result = subprocess.run(["node", "--input-type=module"], input=harness + module.group(1) + checks,
                            text=True, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr


def test_generic_surgery_words_and_partnership_do_not_make_a_drug_core():
    # Full production PADCEV title includes the generic word "Surgery" (patient eligibility), not a device.
    padcev = "PADCEV (enfortumab vedotin) in Combination with Keytruda Approved in Japan as the First and Only Perioperative Treatment Option for Cisplatin-Ineligible Adults with Muscle-Invasive Bladder Cancer Who Are Not Eligible for Surgery"
    assert classify_event({"source_id": "news_prnews_health", "title": padcev})["focus"] == "off_topic"
    # "hip" must not match inside "partnership".
    assert classify_event({"source_id": "news_prnews_health", "title": "Mutual of America Foundation Announces Winners of the 2026 Community Partnership Award"})["focus"] == "off_topic"
    assert classify_event({"source_id": "news_prnews_health", "title": "New hip implant system receives FDA clearance"})["focus"] == "core"
