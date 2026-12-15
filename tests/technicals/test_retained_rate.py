"""Last-audited sovereign-rate cells across fresh, unavailable and replayed releases."""

import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np
import pandas as pd

from technicals.audit import audit_output
from technicals.publish import encoded, publish


GOOD = "2025-02-21"
OUTAGE = "2025-02-24"
FROZEN = Path(__file__).resolve().parents[2] / "technicals/base_rates.csv"
HEADER = "asset,asset_class,source,first,last,rows,status,reason,expected,last_week\n"


def write_coverage(private, day, fresh=False, dates=None):
    if fresh:
        rate = f"US10Y,Rates,fixture,{dates[0].date()},{day},{len(dates)},fresh,,{day},{day}\n"
    else:
        rate = f"US10Y,Rates,,,,0,unavailable,timeout,{day},\n"
    fx = f"EURUSD,FX G10,,,,0,unavailable,timeout,{day},\n"
    (private / "coverage.csv").write_text(HEADER + fx + rate)


def load(path):
    return json.loads(path.read_bytes())


def metadata(out, asset):
    return next(row for row in load(out / "indicators.json")["assets"] if row["id"] == asset)


def run(private, out, day):
    return publish(private, out, FROZEN, day, f"{day}T23:00:00+00:00")


class RetainedRate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        base = Path(cls.temp.name)
        cls.seed, cls.initial = base / "seed", base / "first-release"
        (cls.seed / "bars").mkdir(parents=True)
        dates = pd.bdate_range(end=GOOD, periods=340)
        step = np.arange(len(dates))
        close = 250 + 0.07 * step + np.sin(step / 8)
        pd.DataFrame(
            {"date": dates, "open": close - 0.2, "high": close + 1.0, "low": close - 1.0, "close": close}
        ).to_csv(cls.seed / "bars/US10Y.csv", index=False)
        write_coverage(cls.seed, GOOD, fresh=True, dates=dates)
        run(cls.seed, cls.initial, GOOD)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.private = self.base / "private"
        shutil.copytree(self.seed, self.private)
        self.cache = self.private / "indicator-history/US10Y.json"
        self.assertTrue(
            self.cache.is_file(), "a successful sovereign-rate release must retain an audited record"
        )
        (self.private / "bars/US10Y.csv").unlink()
        write_coverage(self.private, OUTAGE)

    def assert_unavailable(self, out):
        meta = metadata(out, "US10Y")
        self.assertFalse(meta.get("retained", False))
        self.assertEqual((meta["daily"], meta["weekly"], meta["weeklySession"]), (None, None, None))
        self.assertEqual((meta["status"], meta["weeklyStatus"]), ("unavailable", "unavailable"))
        rsi = load(out / "indicator-assets/US10Y.json")["rows"]["rsi"]
        self.assertIsNone(rsi["D"][0])
        self.assertIsNone(rsi["W"][0])

    def test_outage_only_retains_derived_indicators_and_observation_dates(self):
        out = self.base / "release"
        shutil.copytree(self.initial, out)
        initial = metadata(out, "US10Y")
        initial_card = load(out / "indicator-assets/US10Y.json")["rows"]
        self.assertFalse(initial.get("retained", False))
        self.assertEqual((initial["status"], initial["weeklyStatus"]), ("fresh", "fresh"))
        for tf in ("D", "W"):
            self.assertIsNotNone(initial_card["rsi"][tf][0])
        run(self.private, out, OUTAGE)
        audit_output(out)
        retained = metadata(out, "US10Y")
        self.assertIs(retained.get("retained"), True)
        self.assertEqual((retained["status"], retained["weeklyStatus"]), ("stale", "stale"))
        for key in ("daily", "weekly", "weeklySession"):
            self.assertEqual(retained[key], initial[key])
            self.assertLess(retained[key], OUTAGE)
        self.assertEqual(retained["last_bar_date"], initial["daily"])
        self.assertEqual(retained["as_of"], OUTAGE)
        self.assertEqual(retained["sessions_behind"], 1)
        self.assertIsNone(load(out / "assets/US10Y.json")["last_bar_date"])
        self.assertEqual(load(out / "indicator-assets/US10Y.json")["rows"], initial_card)
        idx = load(out / "indicators.json")
        for tf, lists in idx["leaders"].items():
            self.assertGreater(idx["confluence"][tf]["US10Y"]["available"], 0)
            self.assertTrue(all("US10Y" not in ids for ids in lists.values()))
        self.cache.unlink()
        no_history = self.base / "no-history"
        run(self.private, no_history, OUTAGE)
        self.assert_unavailable(no_history)
        for key in (
            "brief.json",
            "index.json",
            "site/vercel.json",
            "assets/US10Y.json",
            "assets/EURUSD.json",
        ):
            self.assertEqual((out / key).read_bytes(), (no_history / key).read_bytes(), key)

    def test_corrupt_altered_and_obsolete_records_are_unavailable(self):
        original = load(self.cache)
        altered = {**original, "rows": {}}
        obsolete = {**original, "spec": "obsolete-indicator-definition"}
        unsigned = {key: value for key, value in obsolete.items() if key != "sha256"}
        obsolete["sha256"] = hashlib.sha256(encoded(unsigned)).hexdigest()
        for label, payload in (
            ("corrupt", b"{"),
            ("altered", encoded(altered)),
            ("obsolete", encoded(obsolete)),
        ):
            with self.subTest(case=label):
                self.cache.parent.mkdir(parents=True, exist_ok=True)
                self.cache.write_bytes(payload)
                out = self.base / label
                run(self.private, out, OUTAGE)
                self.assert_unavailable(out)

    def test_earlier_asof_cannot_use_future_retention(self):
        prior = "2025-02-20"
        write_coverage(self.private, prior)
        out = self.base / "older-asof"
        run(self.private, out, prior)
        self.assert_unavailable(out)

    def test_same_date_requires_a_strictly_earlier_known_cutoff(self):
        write_coverage(self.private, GOOD)
        for label, stamp in (
            ("unknown", None),
            ("earlier", f"{GOOD}T22:59:59+00:00"),
            ("equal", f"{GOOD}T23:00:00+00:00"),
        ):
            with self.subTest(case=label):
                out = self.base / label
                publish(self.private, out, FROZEN, GOOD, stamp)
                self.assert_unavailable(out)
        later = self.base / "later"
        publish(self.private, later, FROZEN, GOOD, f"{GOOD}T23:00:01+00:00")
        self.assertTrue(metadata(later, "US10Y").get("retained"))

    def test_nonsovereign_asset_cannot_publish_a_retained_marker(self):
        out = self.base / "release"
        run(self.private, out, OUTAGE)
        idx = load(out / "indicators.json")
        eurusd = next(x for x in idx["assets"] if x["id"] == "EURUSD")
        eurusd["retained"] = True
        (out / "indicators.json").write_bytes(encoded(idx))
        with self.assertRaisesRegex(ValueError, "retain|sovereign"):
            audit_output(out)


if __name__ == "__main__":
    unittest.main()
