"""Forward-clock, revision and quote guards. Offline, no market data or scoring."""
import contextlib
import io
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

import calendar_data as cal
from design import CUTOFF, EVENTS

AS_OF = cal.stamp(CUTOFF)


def rows(at=AS_OF, days=14, offline=True):
    return cal.calendar_events(at, days, offline)


class CalendarTests(unittest.TestCase):
    def test_frozen(self):
        data = rows()
        self.assertEqual(len(data), 18)
        self.assertEqual(len({r["event"] for r in data}), 18)
        self.assertEqual(sum(r["consensus"] is not None for r in data), 14)
        self.assertEqual(sum(r["consensus_timing"] == "pre_release" for r in data), 10)
        json.dumps(data, allow_nan=False)
        for r in data:
            self.assertIn(r["event"], EVENTS)
            if r["release_utc"]:
                self.assertLessEqual(AS_OF, cal.stamp(r["release_utc"]))
                self.assertLess(cal.stamp(r["release_utc"]), AS_OF + timedelta(days=14))
            if r["capture_utc"]:
                capture = cal.stamp(r["capture_utc"])
                commit = cal.stamp(r["consensus_commit_utc"])
                self.assertLessEqual(capture.replace(microsecond=0), commit)
                self.assertLessEqual(commit, AS_OF)
                if r["consensus_timing"] == "pre_release":
                    self.assertLessEqual(cal.stamp(r["release_utc"]) - capture, timedelta(days=7))
        by = {r["event"]: r for r in data}
        self.assertEqual(by["US_RETAIL"]["consensus"], 0)
        self.assertEqual(by["AU_EMP"]["consensus"], 20.5)
        self.assertEqual(by["AU_EMP"]["consensus_alternatives"][0]["consensus"], 25)
        self.assertEqual(by["EA_ECB"]["consensus"], 2.90)
        self.assertEqual(by["EA_ECB"]["poll_history"][0]["measure"], "deposit_facility")
        self.assertEqual(by["EA_ECB"]["poll_history"][0]["rate_pct"], 2.75)
        self.assertEqual(by["GB_PAY"]["consensus"], 3.4)
        self.assertEqual(by["GB_SERVICES"]["consensus"], 3.8)
        self.assertEqual(by["JP_TOKYO_CPI"]["local_date"], "2026-12-25")
        self.assertEqual(by["JP_TOKYO_CPI"]["release_utc"], "2026-12-24T23:30:00Z")
        self.assertEqual(by["JP_BOJ"]["press_conference_utc"], "2026-12-18T06:30:00Z")
        for event in ("JP_BOJ", "ID_BI", "PH_BSP"):
            self.assertIsNone(by[event]["release_utc"])
            self.assertEqual(len(by[event]["indicative_utc"]), 2)
        self.assertNotIn("EA_HICP", by)  # December final is a different target.

    def test_horizon_and_dates(self):
        with self.assertRaises(ValueError):
            rows(datetime(2026, 12, 15))
        with self.assertRaises(ValueError):
            rows(days=0)
        at = cal.stamp("2026-12-15T07:00:00Z")
        self.assertEqual({r["event"] for r in rows(at, 1)}, {"GB_PAY", "GB_UNEMP", "ID_BI"})
        self.assertEqual({r["event"] for r in rows(at + timedelta(seconds=1), 1)},
                         {"GB_CPI", "GB_SERVICES", "ID_BI"})
        jan = rows(cal.stamp("2027-01-01T00:00:00Z"))
        self.assertTrue({"CN_CPI", "CN_PPI", "US_CPI", "US_CORE_CPI", "CN_TRADE"} <= {r["event"] for r in jan})
        self.assertEqual({r["release_utc"] for r in jan if r["event"] in {"US_CPI", "US_CORE_CPI"}},
                         {"2027-01-13T13:30:00Z"})
        self.assertEqual(len({(r["event"], r["release_date"]) for r in jan}), len(jan))

    def test_units(self):
        for event, value in (("JP_BOJ", "<1.50%"), ("US_NFP", "90"), ("US_CORE_CPI", "0.2"),
                             ("GB_PAY", "3.4K"), ("CN_TRADE", "5M"), ("US_NFP", "1.2%")):
            self.assertIsNone(cal.number(event, value, "ff"))
        self.assertEqual(cal.number("CN_TRADE", "60B", "ff"), 60)
        self.assertEqual(cal.number("US_NFP", "-1.1M", "ff"), -1100)
        self.assertEqual(cal.number("US_NFP", 90, "tv"), 90)
        self.assertEqual(cal.number("US_RETAIL", 0, "tv"), 0)

    def test_actual_prior_and_title(self):
        pin = cal.pins()["myfx"]
        item = dict(id="1", title="Average Earnings excl. Bonus (3Mo/Yr) (Oct)", country="GBP",
                    datetime="2026-12-15T07:00:00Z", actual="", consensus="3.4%", previous="3.5%")
        def parse(**updates):
            feed = dict(updated_at=pin["commit_utc"], events=[dict(item, **updates)])
            return list(cal.parse_feed("myfx", json.dumps(feed), pin))
        self.assertEqual(parse()[0]["consensus"], 3.4)
        self.assertIsNone(parse(consensus="")[0]["consensus"])
        self.assertFalse(parse(actual="3.9%"))
        self.assertFalse(parse(actual=0))
        self.assertFalse(parse(title="Average Earnings incl. Bonus (3Mo/Yr) (Oct)"))
        self.assertFalse(parse(title="Average Earnings excl. Bonus (3Mo/Yr) (Sep)"))
        self.assertFalse(parse(title="Inflation Rate YoY (Nov)", country="EUR"))
        self.assertFalse(parse(datetime=pin["commit_utc"]))
        self.assertIsNone(cal._quote_info(parse()[0], pin, AS_OF, "2026-12-15T07:01:00Z"))

    def test_change_across_horizon(self):
        pin = dict(cal.pins()["gov"], commit_utc="2026-12-15T00:05:00Z")
        at = cal.stamp("2026-12-15T00:15:00Z")
        new = dict(event="US_CORE_PCE", release_utc="2026-12-30T13:30:00Z", source="https://www.bea.gov/news/")
        with patch.object(cal, "live_feeds", return_value=[(new, pin)]):
            self.assertNotIn("US_CORE_PCE", {r["event"] for r in rows(at, 14, False)})
            selected = [r for r in rows(at, 16, False) if r["event"] == "US_CORE_PCE"]
            self.assertEqual(len(selected), 1)
            self.assertEqual(selected[0]["previous_release_utc"], "2026-12-23T13:30:00Z")
            self.assertIsNone(selected[0]["consensus"])

    def test_updated_quote_and_conference(self):
        at = cal.stamp("2026-12-16T06:00:00Z")
        pin = dict(cal.pins()["myfx"], commit_utc=cal.iso(at))
        payload = dict(updated_at=cal.iso(at), events=[
            dict(id="1", country="AUD", title="Employment Change (Nov)", datetime="2026-12-17T00:30:00Z",
                 actual="", consensus="18K"),
            dict(id="2", country="EUR", title="ECB Press Conference", datetime="2026-12-17T14:00:00Z",
                 actual=""),
        ])
        feed = [(q, pin) for q in cal.parse_feed("myfx", json.dumps(payload), pin, include_updates=True)]
        with patch.object(cal, "live_feeds", return_value=feed):
            selected = {r["event"]: r for r in rows(at, 14, False)}
            self.assertEqual(selected["AU_EMP"]["consensus"], 18)
            self.assertEqual(selected["AU_EMP"]["consensus_alternatives"][0]["consensus"], 20.5)
            self.assertEqual(selected["EA_ECB"]["release_utc"], "2026-12-17T13:15:00Z")
            self.assertEqual(selected["EA_ECB"]["press_conference_utc"], "2026-12-17T14:00:00Z")
            before = {r["event"]: r for r in rows(at - timedelta(seconds=1), 14, False)}
            self.assertEqual(before["AU_EMP"]["consensus"], 20.5)

    def test_date_only_actual(self):
        at = cal.stamp("2026-12-18T04:05:00Z")
        pin = dict(cal.pins()["myfx"], commit_utc=cal.iso(at))
        payload = dict(updated_at=cal.iso(at), events=[
            dict(id="1", country="JPY", title="BoJ Interest Rate Decision", datetime="2026-12-18T03:00:00Z",
                 actual="1.5%", consensus="1.5%")])
        feed = [(q, pin) for q in cal.parse_feed("myfx", json.dumps(payload), pin, include_updates=True)]
        self.assertIn("JP_BOJ", {r["event"] for r in rows(at)})
        with patch.object(cal, "live_feeds", return_value=feed):
            self.assertNotIn("JP_BOJ", {r["event"] for r in rows(at, 14, False)})

    def test_corrected_publication_already_elapsed(self):
        at = cal.stamp("2026-12-22T16:00:00Z")
        pin = dict(cal.pins()["gov"], commit_utc=cal.iso(at))
        payload = dict(events=[dict(key="us_pce", status="confirmed", verification="live",
                                    verified_at="2026-12-21T10:00:00Z", datetime="2026-12-22T13:30:00Z",
                                    source_url="https://www.bea.gov/news/")])
        feed = [(q, pin) for q in cal.issuer_updates(json.dumps(payload), pin, include_elapsed=True)]
        with patch.object(cal, "live_feeds", return_value=feed):
            self.assertNotIn("US_CORE_PCE", {r["event"] for r in rows(at, 14, False)})
        payload["events"][0]["status"] = "estimated"
        self.assertFalse(list(cal.issuer_updates(json.dumps(payload), pin, include_elapsed=True)))

    def test_stale_duplicate_source(self):
        at = cal.stamp("2027-01-26T00:00:00Z")
        # Latest calendar confirms the provisional month-end date. A stale
        # source that disagrees cannot insert a second print or move that date.
        feed = []
        for i in (1, 0):
            pin = dict(cal.pins()["myfx"], commit_utc=cal.iso(at - timedelta(days=i)))
            q = dict(event="CN_PMI", quote_event_utc=f"2027-01-{31-i}T01:30:00Z", capture_utc=pin["commit_utc"],
                     capture_basis="updated_at", locator="abc", key="myfx", consensus=50.5 + i)
            feed.append((q, pin))
        with patch.object(cal, "live_feeds", return_value=feed):
            seen = [r for r in rows(at, 14, False) if r["event"] == "CN_PMI"]
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0]["release_date"], "2027-01-31")
        self.assertEqual(seen[0]["consensus"], 50.5)

    def test_disconnected(self):
        with patch.object(cal, "get_bytes", side_effect=OSError), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rows(offline=False), rows())
        with patch.object(cal, "get_bytes", return_value=b"not json"), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rows(offline=False), rows())
        with self.assertRaises(ValueError):
            cal.get_bytes("http://raw.githubusercontent.com/owner/repo/")


if __name__ == "__main__":
    unittest.main()
