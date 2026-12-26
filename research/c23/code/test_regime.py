"""Synthetic C23 regime cases. No remote calls or writes to study outputs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import regime as r


def sample():
    dates = pd.bdate_range(end=r.ASOF, periods=80)
    i = np.arange(len(dates), dtype=float)
    frames = {}
    for name, clock in {"VIX": "US", "DXY": "US", "US2Y10Y": "US", "EAST": "ASIA",
                        "WEST": "US", "EU": "EUROPE", "SPOT": "FX"}.items():
        path = 100+i
        if name == "VIX":
            path[-1] = 1
        if name == "US2Y10Y":
            path = i-28
            path[-1] = -40
        frames[name] = pd.DataFrame(dict(date=dates, clock=clock, close=path))
    meta = pd.DataFrame({"unit": ["bp" if k == "US2Y10Y" else "native" for k in frames]},
                        index=list(frames))
    return frames, meta


def synthetic(frames, meta):
    vix = frames["VIX"].set_index("date").close
    curve = frames["US2Y10Y"].set_index("date").close
    dollar = frames["DXY"].set_index("date").close
    return dict(VIXCLS=vix, VIXCLS_end=vix.index[-2], VXOCLS=vix.copy(),
                T10Y2Y=curve, T10Y2Y_end=curve.index[-2], DXY=dollar, basket=200-dollar)


class RegimeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        for obj, val in [("WORK", self.folder), ("ROOT", self.folder / "a" / "b" / "c"),
                         ("inputs", synthetic)]:
            change = patch.object(r, obj, val)
            change.start()
            self.addCleanup(change.stop)
        r.ROOT.mkdir(parents=True)

    def test_own_clock_and_earlier_markets(self):
        frames, meta = sample()
        aligned, now = r.build_regimes(frames, meta)
        for name in ["EAST", "WEST", "EU"]:
            last = aligned[name].iloc[-1]
            self.assertEqual(last.vix, "above")
            self.assertEqual(last.dxy, "above")
            self.assertEqual(last.dollar, "below")
            self.assertEqual(last.curve_level, "flat")  # Exactly 50 bp
            self.assertEqual(last.curve_slope, "steeper")
            self.assertEqual(last.curve_base_date, frames["US2Y10Y"].date.iloc[-65].date().isoformat())
            for k in r.KEYS:
                self.assertEqual(last[k+"_date"], "2026-12-23")
                self.assertTrue(last[k+"_source"])
        spot = aligned["SPOT"].iloc[-1]
        self.assertEqual(spot.vix, "just crossed")
        self.assertEqual(spot.vix_date, r.ASOF)
        self.assertEqual(spot.dxy_date, "2026-12-23")
        self.assertEqual(spot.dollar_date, spot.dxy_date)
        self.assertEqual(spot.curve_level_date, "2026-12-23")
        self.assertEqual(aligned["DXY"].iloc[-1].dxy_date, "2026-12-23")
        for key in r.KEYS:
            self.assertEqual(now[key]["date"], r.ASOF)
            self.assertTrue(now[key]["source"])
        self.assertEqual(now["curve_level"]["state"], "inverted")
        self.assertEqual(now["curve_slope"]["state"], "flatter")
        self.assertEqual(now["vix"]["desk_date_check"]["state"], "above")
        self.assertEqual(now["vix"]["state"], "just crossed")
        self.assertEqual(now, json.loads((self.folder / "regimes" / "current.json").read_text()))
        for m, table in aligned.items():
            saved = pd.read_csv(self.folder / "regimes" / (m+".csv"), keep_default_na=False)
            pd.testing.assert_frame_equal(table, saved)
        diff = pd.read_csv(r.ROOT / "dollar_differences.csv")
        self.assertTrue(diff.both_settled.all())
        self.assertEqual(len(diff), 80-53)

    def test_warmup_ties_and_stale_withholding(self):
        frames, meta = sample()
        frames["DXY"]["close"] = 1.
        frames["US2Y10Y"]["close"] = 0.
        frames["VIX"] = frames["VIX"].iloc[:-6]
        aligned, now = r.build_regimes(frames, meta)
        self.assertEqual(now["dxy"]["state"], "just crossed")
        self.assertEqual(now["curve_slope"]["state"], "flat")
        self.assertEqual(now["curve_level"]["state"], "flat")
        self.assertEqual(now["vix"]["state"], "no VIX reading")
        self.assertEqual(aligned["SPOT"].vix.iloc[-1], "")
        self.assertEqual(aligned["SPOT"].vix_date.iloc[-1], "")
        self.assertEqual(aligned["SPOT"].vix.iloc[52], "")
        self.assertEqual(aligned["SPOT"].vix.iloc[53], "above")
        self.assertEqual(aligned["US2Y10Y"].curve_slope.iloc[62], "")
        self.assertEqual(aligned["US2Y10Y"].curve_slope.iloc[63], "flat")
        # A previous session may still be valid for an earlier local cut.
        frames, meta = sample()
        frames["DXY"] = frames["DXY"].iloc[:-1]
        aligned, now = r.build_regimes(frames, meta)
        self.assertEqual(now["dxy"]["state"], "no DXY reading")
        self.assertEqual(aligned["SPOT"].dxy.iloc[-1], "above")

    def test_later_revisions_do_not_enter_earlier_sessions(self):
        frames, meta = sample()
        aligned, now = r.build_regimes(frames, meta)
        for symbol in ("VIX", "DXY", "US2Y10Y"):
            frames[symbol].loc[70:, "close"] = -1000
        after, changed = r.build_regimes(frames, meta)
        self.assertNotEqual(now, changed)
        for m in frames:
            pd.testing.assert_frame_equal(aligned[m].iloc[:70], after[m].iloc[:70])
        pd.testing.assert_frame_equal(aligned["WEST"].iloc[:71], after["WEST"].iloc[:71])

    def test_fifth_daily_comparison_not_five_against_one_average(self):
        x = pd.Series([1.]*49 + [1.001, 4., 4., 4., 4.] + [.2]*5)
        labels = r._settled(x, "synthetic")
        self.assertEqual(labels.state.iloc[53:].tolist(),
                         ["above"] + ["just crossed"]*4 + ["below"])
        self.assertGreater(labels.average.iloc[53], x.iloc[49])
        band, _ = r._curve(pd.Series([-1, 0, 1, 50, 51], index=pd.bdate_range("2000-01-03", periods=5)), "test")
        self.assertEqual(band.state.tolist(), ["inverted", "flat", "flat", "flat", "steep"])

    def test_volatility_sources_have_distinct_warmups_and_unit_checks(self):
        frames, meta = sample()
        data = synthetic(frames, meta)
        old = pd.Series(np.arange(100), index=pd.bdate_range(end="1989-12-29", periods=100))
        vix = pd.Series(np.arange(100), index=pd.bdate_range("1990-01-02", periods=100))
        data.update(VXOCLS=old, VIXCLS=vix)
        tape = r._tapes(data)["vix"]
        self.assertIn("VXO", tape.source.iloc[99])
        self.assertTrue((tape.state.iloc[100:153] == "").all())
        self.assertEqual(tape.state.iloc[153], "above")
        self.assertIn("VIXCLS", tape.source.iloc[153])
        self.assertIn("backcast", tape.source.iloc[153])
        frames, meta = sample()
        meta.at["US2Y10Y", "unit"] = "pct"
        with self.assertRaises(ValueError):
            r.build_regimes(frames, meta)


if __name__ == "__main__":
    unittest.main()
