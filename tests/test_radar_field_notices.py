"""Offline contracts for the three regulator listings. All references are synthetic."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from medradar.intelligence.events.field_notices import BFARM, FDA_LIST, UK_SEARCH, collect, fda, mhra_week
from medradar.intelligence.events.scan_notices import scan
from medradar.radar.ledger import ObservationLedger

NOW = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)


def feed(lang, refs):
    title = {"en": "Urgent Field Safety Notice for Pump by Example",
             "de": "Dringende Sicherheitsinformation zu Pumpe von Beispiel"}[lang]
    date = "10" if lang == "de" else "11"
    items = "".join(
        f"<item><title>{title}</title><link>https://www.bfarm.de/SharedDocs/Kundeninfos/"
        f"{lang.upper()}/12/2026/{ref}_kundeninfo_{lang}.html</link>"
        f"<pubDate>Thu, {date} Dec 2026 09:00:00 +0100</pubDate></item>" for ref in refs)
    return f"<rss><channel>{items}</channel></rss>".encode()


def table(status="Early Alert – FDA collecting information", day="12/07/2026", href="/medical-devices/a"):
    return (f'<tr><td>{day}</td><td><a href="{href}" data-entity-uuid="id1">An &amp; B</a></td>'
            f'<td>Example</td><td>{status}</td></tr>').encode()


class Listings(unittest.TestCase):
    def test_table_preserves_date_precision_and_status(self):
        notice, = fda(table())
        self.assertEqual(notice.published, "2026-12-07")
        self.assertEqual(notice.quote, "An & B")
        self.assertEqual(notice.kind, "早期警示")
        self.assertIsNone(notice.event(now=NOW).event_date)
        self.assertEqual(fda(table("Recall Confirmed"))[0].kind, "召回确认通告")
        for body in [b"challenge", table("unseen status"), table(href="//example.org/x")]:
            with self.assertRaises(ValueError):
                fda(body)

    def test_week_is_a_container_and_attachments_are_not_extra_notices(self):
        path = "/drug-device-alerts/field-safety-notices-7-december"
        body = ('<h2 id="a">Example: A</h2><p>MHRA reference: <a>12345678</a> - FSN</p>'
                '<p>MHRA reference: 12345678 - Patient letter</p>'
                '<h3 id="b">Example: B</h3><p>MHRA reference: 87654321</p>')
        index = {"results": [{"public_timestamp": "2026-12-10T01:00:00Z", "link": path},
                             {"link": "//example.org/field-safety-notices-bad"}]}
        page = {"base_path": path, "first_published_at": "2026-12-08T14:00:00Z", "details": {"body": body}}
        files = {UK_SEARCH: json.dumps(index), "https://www.gov.uk/api/content" + path: json.dumps(page)}
        items = collect("mhra_fsn", now=NOW, days=10, get=files.__getitem__)
        self.assertEqual([i.reference for i in items], ["12345678", "87654321"])
        self.assertTrue(items[0].url.endswith("#a"))
        self.assertEqual(items[0].published, "2026-12-08T14:00:00+00:00")
        self.assertNotEqual(items[0].event(now=NOW).event_id, items[1].event(now=NOW).event_id)
        with self.assertRaises(ValueError):
            mhra_week(json.dumps(dict(page, withdrawn_notice={"date": "2026-12-11"})), path)

    def test_two_editions_one_event_and_one_version_until_a_real_change(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "radar.db"
            files = {BFARM["de"]: feed("de", ["12345-26", "12346-26"]),
                     BFARM["en"]: feed("en", ["12345-26"])}
            first = scan("bfarm_fsn", now=NOW, days=21, get=files.__getitem__, db=db)
            self.assertEqual((first["editions"], first["inserted"]), (3, 2))
            files[BFARM["de"]] = feed("de", ["12346-26"])
            again = scan("bfarm_fsn", now=NOW.replace(day=15), days=21, get=files.__getitem__, db=db)
            self.assertEqual(again["verified"], 2)
            with ObservationLedger(db) as ledger:
                self.assertEqual(len(ledger.raw("SELECT * FROM observation_version")), 2)
                event = ledger.one("SELECT * FROM intel_event WHERE json_array_length(evidence_json)=2")
                self.assertEqual(event["first_detected_at"], NOW.isoformat())
                self.assertEqual(event["source_published_at"], "2026-12-10T08:00:00+00:00")
                self.assertEqual(len(ledger.raw("SELECT * FROM sync_run WHERE status='OK'")), 2)

    def test_fda_revision_and_failure_are_both_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "radar.db"
            def run(body):
                return scan("fda_device_alerts", now=NOW, days=21, get={FDA_LIST: body}.__getitem__, db=db)
            self.assertEqual(run(table())["inserted"], 1)
            self.assertEqual(run(table("Recall Confirmed", "12/11/2026"))["updated"], 1)
            with self.assertRaises(ValueError):
                run(b"<html>no rows</html>")
            with ObservationLedger(db) as ledger:
                self.assertEqual(len(ledger.raw("SELECT * FROM intel_event")), 1)
                self.assertEqual(len(ledger.raw("SELECT * FROM observation_version")), 2)
                self.assertIn("召回确认通告", ledger.one("SELECT title FROM intel_event")["title"])
                self.assertEqual(len(ledger.raw("SELECT * FROM sync_run WHERE status='FAILED'")), 1)
                self.assertEqual(ledger.get_source_state("fda_device_alerts")["consecutive_failures"], 1)

    def test_the_timer_reaches_each_source(self):
        from medradar.radar.source_health import NETWORKS
        script = (Path(__file__).resolve().parents[1] / "deploy/intel/scan_events.sh").read_text(encoding="utf8")
        for name in ("bfarm_fsn", "mhra_fsn", "fda_device_alerts"):
            self.assertIn(name, NETWORKS["C 监管"])
            self.assertIn(f'step {name} "$PY" -m medradar.intelligence.events.scan_notices {name} --store "$DB"', script)

    def test_a_moving_failure_streak_names_the_ledger_and_the_last_attempt(self):
        from medradar.radar.pages import sources_page
        from tools.number_census import audit

        for number in [594, 1234]:
            item = {"source_id": "example", "status": "BLOCKED_BY_ACCESS_POLICY",
                    "consecutive_failures": number, "last_failure_at": "2026-12-12T01:00"}
            html = sources_page(meta={}, coverage={"health": {"sources": [item]}})
            self.assertIn("source_state.consecutive_failures", html)
            self.assertIn(f"连续失败 {number} 次", html)
            self.assertIn("最近一次 2026-12-12T01:00", html)
            self.assertNotIn(str(number), [i["value"] for i in audit([("sources", html)])["findings"]])
