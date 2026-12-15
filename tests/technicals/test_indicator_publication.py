"""Exercise the public boundary with fabricated, offline inputs."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from technicals.audit import audit_output
from technicals.indicator_publish import confluence, has_history_warning, leaders
from technicals.indicators import CATALOG
from technicals.publish import encoded, publish


class IndicatorPublication(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name)
        self.private, self.out = path / "private", path / "out"
        self.private.mkdir()
        (self.private / "coverage.csv").write_text(
            "asset,asset_class,source,first,last,rows,status,reason,expected,last_week\n"
            "EURUSD,FX G10,,,,0,unavailable,timeout,2025-01-07,\n"
        )
        self.rates = Path(__file__).resolve().parents[2] / "technicals/base_rates.csv"
        self.run_publisher()

    def run_publisher(self, **kwargs):
        return publish(self.private, self.out, self.rates, "2025-01-07", **kwargs)

    def load(self, name):
        return json.loads((self.out / name).read_bytes())

    def save(self, name, obj):
        (self.out / name).write_bytes(encoded(obj))

    def test_migration_preserves_legacy_bytes_and_never_accepts_incomplete_new_output(self):
        legacy = {name: (self.out / name).read_bytes() for name in (
            "index.json", "assets/EURUSD.json", "brief.json", "site/vercel.json"
        )}
        (self.out / "indicators.json").unlink()
        with self.assertRaises(ValueError):
            audit_output(self.out, allow_legacy=True)
        for directory in ("indicator-studies", "indicator-assets"):
            shutil.rmtree(self.out / directory)
        audit_output(self.out, allow_legacy=True)
        with self.assertRaises(ValueError):
            audit_output(self.out)
        self.run_publisher()
        audit_output(self.out)
        self.assertEqual(legacy, {name: (self.out / name).read_bytes() for name in legacy})

    def test_hidden_level_series_flags_and_age_bounds(self):
        name = "indicator-assets/EURUSD.json"
        for offset, value in (
            (0, [1.0, 1.1]), (0, 101), (0, True), (1, "high"),
            (2, ["made-up"]), (2, ["above70"]), (3, [0, None]), (4, "Last price 123.45"),
            (3, [1_000_001, None]), (5, 1),
        ):
            with self.subTest(offset=offset, value=value):
                card = self.load(name)
                previous = card["rows"]["rsi"]["D"][offset]
                card["rows"]["rsi"]["D"][offset] = value
                self.save(name, card)
                with self.assertRaises(ValueError):
                    audit_output(self.out)
                card["rows"]["rsi"]["D"][offset] = previous
                self.save(name, card)

    def test_transposition_and_generation_are_checked(self):
        name = "indicator-studies/rsi.json"
        file = self.load(name)
        for key, value in (("build_id", "00000000000000000000"), ("rows", {}), ("close", 1.0)):
            with self.subTest(key=key):
                self.save(name, {**file, key: value})
                with self.assertRaises(ValueError):
                    audit_output(self.out)
        self.save(name, file)
        idx = self.load("indicators.json")
        idx["confluence"]["D"]["EURUSD"]["net"] = 1
        self.save("indicators.json", idx)
        with self.assertRaises(ValueError):
            audit_output(self.out)

    def test_specific_vendor_history_warning_requires_actual_evidence(self):
        ds = pd.bdate_range(end="2025-12-16", periods=23)
        bars = pd.DataFrame({"close": 4.0, "high": 4.0}, index=ds)
        self.assertFalse(has_history_warning("USDCNH", bars))
        bars.loc["2025-12-15", "high"] = 13.0
        self.assertTrue(has_history_warning("USDCNH", bars))
        self.assertFalse(has_history_warning("USDHKD", bars))
        self.assertFalse(has_history_warning("USDCNH", bars.tail(3)))
        self.assertFalse(has_history_warning("USDCNH", None))
        bars.loc[pd.Timestamp("2031-01-02")] = [4.0, 4.0]
        self.assertFalse(has_history_warning("USDCNH", bars))
        dates = pd.to_datetime(["2025-03-03", "2025-08-26"])
        aud = pd.DataFrame({"open": [4.0, 4.0], "high": [4.1, 4.2]}, index=dates)
        self.assertFalse(has_history_warning("AUDCNH", aud))
        aud.iloc[0, 1] = 13.0
        self.assertTrue(has_history_warning("AUDCNH", aud))
        aud.loc[pd.Timestamp("2031-01-02")] = [4.0, 4.0]
        self.assertFalse(has_history_warning("AUDCNH", aud))
        for invalid in (True, 1, "true"):
            idx = self.load("indicators.json")
            idx["assets"][0]["historyWarning"] = invalid
            self.save("indicators.json", idx)
            with self.assertRaisesRegex(ValueError, "invalid history warning"):
                audit_output(self.out)

    def test_failed_audit_retains_previous_build(self):
        previous = {p: p.read_bytes() for p in self.out.rglob("*.json")}
        with patch("technicals.indicator_publish.write_indicator_files", return_value="not-a-release"):
            with self.assertRaises(ValueError):
                self.run_publisher()
        self.assertEqual(previous, {p: p.read_bytes() for p in self.out.rglob("*.json")})
        with self.assertRaisesRegex(ValueError, "expected live universe"):
            self.run_publisher(expected_assets={"EURUSD", "USDJPY"})

    def test_fresh_window_counts_flags_from_the_previous_bar_only(self):
        rows = self.load("indicator-assets/EURUSD.json")["rows"]
        for sid in rows:
            for tf in ("D", "W"):
                rows[sid][tf][2] = []
                rows[sid][tf][3] = [None] * len(rows[sid][tf][3])
        study = next(s for s in CATALOG if s["flags"])
        cell = rows[study["id"]]["D"]
        cell[3][0] = 1
        counts = confluence(rows, "D")
        self.assertEqual((counts["fresh"], counts["fresh_studies"]), (1, [study["id"]]))
        cell[3][0] = 2
        self.assertEqual(confluence(rows, "D")["fresh"], 0)
        directional = next(s for s in CATALOG if len({f["side"] for f in s["flags"].values()} & {"bull", "bear"}) == 2)
        kinds = list(directional["flags"])
        bull = kinds.index(next(k for k in kinds if directional["flags"][k]["side"] == "bull"))
        cell[3][0] = None
        d = rows[directional["id"]]["D"]
        d[3][bull] = 1
        d[1] = "bull"
        self.assertEqual(confluence(rows, "D")["fresh"], 1)
        d[1] = "bear"  # reversed: now in the opposite state
        self.assertEqual(confluence(rows, "D")["fresh"], 0)

    def test_one_and_three_bar_windows(self):
        rows = self.load("indicator-assets/EURUSD.json")["rows"]
        for sid in rows:
            for tf in ("D", "W"):
                rows[sid][tf][2] = []
                rows[sid][tf][3] = [None] * len(rows[sid][tf][3])
        study = next(s for s in CATALOG if s["flags"] and not ({f["side"] for f in s["flags"].values()} & {"bull", "bear"}))
        cell = rows[study["id"]]["D"]
        for age, want in ((1, (0, 1, 1)), (2, (0, 0, 1)), (3, (0, 0, 0))):
            cell[3][0] = age
            c = confluence(rows, "D")
            self.assertEqual((c["fresh1"], c["fresh"], c["fresh3"]), want)
        cell[3][0] = None
        cell[2] = [next(iter(study["flags"]))]
        c = confluence(rows, "D")
        self.assertEqual((c["fresh1"], c["fresh"], c["fresh3"]), (1, 1, 1))

    def test_study_level_strength_and_five_bar_window(self):
        rows = self.load("indicator-assets/EURUSD.json")["rows"]
        for sid in rows:
            for tf in ("D", "W"):
                rows[sid][tf][1] = None
                rows[sid][tf][2] = []
                rows[sid][tf][3] = [None] * len(rows[sid][tf][3])
        ids = [s["id"] for s in CATALOG]
        for sid in ids[:3]:
            rows[sid]["D"][1] = "bull"
        rows[ids[3]]["D"][1] = "bear"
        c = confluence(rows, "D")
        self.assertEqual((c["bull_raw"], c["bear_raw"], c["strength"]), (3, 1, 50.0))
        study = next(s for s in CATALOG if s["flags"] and not ({f["side"] for f in s["flags"].values()} & {"bull", "bear"}))
        rows[study["id"]]["D"][3][0] = 4  # fired 4 bars ago: only the 5-bar window sees it
        c = confluence(rows, "D")
        self.assertEqual((c["fresh_s1"], c["fresh_s2"], c["fresh_s3"], c["fresh_s5"], c["fresh5"]), (0, 0, 0, 1, 1))

    def test_family_cap_and_opposing_evidence_and_stale_exclusion(self):
        rows = self.load("indicator-assets/EURUSD.json")["rows"]
        trend = [s for s in CATALOG if s["family"] == "trend"]
        first, second = trend[:2]
        first_cell, second_cell = rows[first["id"]]["D"], rows[second["id"]]["D"]
        first_cell[1] = second_cell[1] = "bull"
        flag = next(f for f, spec in first["flags"].items() if spec["side"] == "bear")
        first_cell[2] = [flag]
        counts = confluence(rows, "D")
        self.assertEqual((counts["net"], counts["bull"], counts["bear"], counts["fresh"]), (0, 1, 1, 1))
        self.assertEqual(counts["bull_studies"], [first["id"], second["id"]])
        self.assertEqual(counts["bear_studies"], [first["id"]])
        current_and_stale = [
            {"id": "EURUSD", "status": "fresh", "weeklyStatus": "stale"},
            {"id": "USDJPY", "status": "stale", "weeklyStatus": "fresh"},
        ]
        tied = {asset["id"]: dict(counts, net=1) for asset in current_and_stale}
        self.assertEqual(leaders(current_and_stale, tied, "D")["bull"], ["EURUSD"])
        self.assertEqual(leaders(current_and_stale, tied, "W")["fresh"], ["USDJPY"])


if __name__ == "__main__":
    unittest.main()
