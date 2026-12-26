"""Offline C23 evidence checks. Synthetic inputs only, no downloaded positions."""
import datetime as dt
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import cot_clock
import evidence as e
import positioning as p


def tape(n=4100):
    x = np.random.default_rng(23).normal(size=n).cumsum()
    c = pd.Series(x)
    return pd.DataFrame(dict(date=pd.bdate_range("2000-01-03", periods=n),
                             close=c, value=c, vol=c.diff().rolling(60).std(),
                             start=0, peers=1.0))


class Gates(unittest.TestCase):
    def test_both_horizons_contradiction_thresholds_and_side(self):
        d = dict(season10_n=20, season10_up=13, season10_down=7, season10_median=.25,
                 season20_n=10, season20_up=6, season20_down=4, season20_median=.30,
                 analog_n=5, analog_up=5, analog_down=0, momentum_change=.1,
                 ma_gap=.2, cftc_rank=10, vol_ratio=1.1, width_ratio=.8, peers=0)
        facts = pd.DataFrame([
            d, d, {**d, "season20_up": 3, "season20_down": 7, "season20_median": -.25,
                   "analog_up": 4, "analog_down": 1, "peers": 4, "vol_ratio": .9},
            {**d, "season20_n": 9, "analog_n": 4, "analog_up": 4, "cftc_rank": np.nan,
             "width_ratio": np.nan, "peers": np.nan},
            {**d, "season10_median": .24999, "cftc_rank": 90, "vol_ratio": 1},
            d, {**d, "season10_up": 0, "season10_down": 20, "season10_median": -.6,
                "analog_up": 0, "analog_down": 5}])
        f = e.flags(facts, [1, -1, 1, 1, -1, 0, -1])
        self.assertEqual(set(f), set(e.FAMILIES))
        np.testing.assert_equal(f["season_for"], [1, 0, 0, np.nan, 0, np.nan, 1])
        np.testing.assert_equal(f["season_against"], [0, 1, 0, np.nan, 0, np.nan, 0])
        np.testing.assert_equal(f["season10_for"], [1, 0, 1, 1, 0, np.nan, 1])
        self.assertEqual(f["season20_against"][2], 1)
        np.testing.assert_equal(f["analog_for"], [1, 0, 0, np.nan, 0, np.nan, 1])
        np.testing.assert_equal(f["analog_against"], [0, 1, 0, np.nan, 1, np.nan, 0])
        for name in ["mom_improving", "gap_for"]:
            np.testing.assert_equal(f[name], [1, 0, 1, 1, 0, np.nan, 0])
        np.testing.assert_equal(f["crowd_for"], [1, 0, 1, np.nan, 1, np.nan, 0])
        np.testing.assert_equal(f["crowd_against"], [0, 1, 0, np.nan, 0, np.nan, 1])
        np.testing.assert_equal(f["vol_high"], [1, 1, 0, 1, 0, np.nan, 1])
        np.testing.assert_equal(f["vol_low"], [0, 0, 1, 0, 0, np.nan, 0])
        np.testing.assert_equal(f["narrowing"], [1, 1, 1, np.nan, 1, np.nan, 1])
        np.testing.assert_equal(f["alone"], [1, 1, 0, np.nan, 1, np.nan, 1])
        np.testing.assert_equal(f["company"], [0, 0, 1, np.nan, 0, np.nan, 0])

    def test_strictly_past_annual_season_including_leap_day(self):
        df = tape()
        idx = df.index[df.date == "2012-02-29"][0]
        # A missing session inside a historical window invalidates that window.
        df.loc[df.date == "2008-03-05", "value"] = np.nan
        result = e.features("TEST", df, [idx]).iloc[0]
        for h in (10, 20):
            z = []
            for year in range(2000, 2012):
                target = pd.Timestamp(year, 2, 1)+pd.Timedelta(days=28)
                i = df.date.searchsorted(target)
                prices = df.value.iloc[i:i+h+1]
                if prices.isna().any() or not np.isfinite(df.vol.iat[i]):
                    continue
                z.append((prices.iloc[-1]-prices.iloc[0]) / (df.vol.iat[i]*np.sqrt(h)))
            self.assertEqual(result[f"season{h}_n"], len(z))
            self.assertEqual(result[f"season{h}_up"], sum(x > 0 for x in z))
            self.assertAlmostEqual(result[f"season{h}_median"], np.median(z))

    def test_no_future_or_unavailable_data(self):
        df = tape()
        q = np.array([1, 280, 299, 690, 2702, 3283, 3900])
        facts = e.features("TEST", df, q)
        for i in q:
            prefix = e.features("TEST", df.iloc[:i+1], [i])
            pd.testing.assert_frame_equal(prefix, facts.loc[[i]], check_dtype=False)
        self.assertEqual(facts.at[280, "analog_n"], 0)
        self.assertEqual(facts.at[299, "analog_n"], 1)
        for side in (1, -1):
            np.testing.assert_equal(e.seasonal_support(df, q, side),
                                    e.flags(facts, side)["season_for"])
        df[["value", "vol"]] = np.nan
        missing = e.features("TEST", df, q)
        for k in ("analog_for", "season_for", "vol_high", "mom_improving"):
            self.assertTrue(np.isnan(e.flags(missing, 1)[k]).all())
        self.assertTrue(missing.cftc_rank.isna().all())
        self.assertTrue(e.features("TEST", df, []).empty)

    def test_no_window_crosses_a_source_join(self):
        df = tape()
        df["segment"] = "A"
        df.loc[2000:, "segment"] = "B"
        df.loc[3700:, "segment"] = "A"
        q = np.array([3701, 3754, 3802, 3820, 4000])
        row = e.features("TEST", df, q)
        self.assertEqual(row.loc[3802, "analog_n"], 0)
        self.assertTrue(np.isnan(row.loc[3754, "ma_gap"]))
        self.assertTrue(np.isnan(row.loc[3701, "momentum_change"]))
        self.assertTrue(np.isnan(row.loc[3820, "vol_ratio"]))
        self.assertTrue(np.isfinite(row.loc[4000, "vol_ratio"]))
        self.assertTrue(row.width_ratio.isna().all())
        for day in row.loc[4000, "analog_dates"].split():
            end = df.date.searchsorted(day)
            self.assertEqual(df.segment.iloc[end-119:end+61].nunique(), 1)
        self.assertEqual(row.loc[4000, "analog_n"], 5)
        # Move a source break inside the most recent seasonal outcome.
        idx = df.date.searchsorted(df.date.iloc[-1] - pd.DateOffset(years=1))
        df["segment"] = "A"
        old = e.features("TEST", df, [len(df)-1]).iloc[0]
        df.loc[idx+13:, "segment"] = "B"
        new = e.features("TEST", df, [len(df)-1]).iloc[0]
        self.assertEqual(old.season10_n, new.season10_n)
        self.assertEqual(old.season20_n-1, new.season20_n)

    def test_nearest_shapes_exclude_both_windows(self):
        df = tape(2400)
        i = len(df)-1
        row = e.features("TEST", df, [i]).iloc[0]
        c = df.close.to_numpy()

        def zscore(x):
            return (x-x.mean())/x.std()

        query = zscore(c[-120:])
        order = sorted((np.linalg.norm(zscore(c[j-119:j+1])-query), -j)
                       for j in range(119, i-179))
        end = []
        for _, neg_j in order:
            j = -neg_j
            if all(abs(j-k) >= 180 for k in end):
                end.append(j)
            if len(end) == 5:
                break
        self.assertEqual(row.analog_dates.split(), list(df.date.iloc[end].dt.strftime("%Y-%m-%d")))
        self.assertEqual(row.analog_up, sum(c[j+60] > c[j] for j in end))
        self.assertEqual(row.analog_n, 5)
        # Candidate one session closer would overlap the query or another block.
        self.assertTrue(all(j+60 < i-119 for j in end))
        self.assertEqual(e._choose(np.ones(901)), [0, 180, 360, 540, 720])

    def test_vol_width_gap_and_momentum_use_completed_closes(self):
        df = tape(620)
        df["start"] = 580
        facts = e.features("TEST", df, [598, 619])
        row, c = facts.loc[619], df.close
        v = c.diff().rolling(20).std()
        self.assertAlmostEqual(row.vol_ratio, v.iloc[-1]/v.iloc[-253:-1].median())
        self.assertTrue(np.isnan(facts.at[598, "width_ratio"]))
        self.assertAlmostEqual(row.width_ratio, np.ptp(c.iloc[-10:].values)/np.ptp(c.iloc[580:590].values))
        self.assertAlmostEqual(row.ma_gap, (c.iloc[-20:].mean()-c.iloc[-100:].mean()) /
                               (c.diff().iloc[-60:].std()*np.sqrt(20)))
        move = c.iloc[-1]-c.iloc[-21]-(c.iloc[-6]-c.iloc[-26])
        self.assertAlmostEqual(row.momentum_change, move / (df.vol.iloc[-1]*np.sqrt(20)))


class Calendar(unittest.TestCase):
    def test_release_clock_and_sign(self):
        frame = pd.DataFrame(dict(position=["2026-12-16", "2026-12-21"],
                                  release=["2026-12-18", "2026-12-23"],
                                  rank=[11., 96.], n=[156, 156], timing="mock"))
        dates = np.array(["2026-12-17", "2026-12-22", "2026-12-23", "2026-12-24",
                          "2027-01-02"], dtype="datetime64[D]")
        with patch.object(p, "reports", return_value={code: frame for code in p.CODES}):
            for ticker in ["XAGUSD", "SILVER_FUT", "N225"]:
                np.testing.assert_equal(p.positions(ticker, dates)["cftc_rank"],
                                        [np.nan, 11., 11., 96., np.nan])
            np.testing.assert_equal(p.positions("USDJPY", dates, ["FX"]*5)["cftc_rank"],
                                    [np.nan, 89., 4., 4., np.nan])
            np.testing.assert_equal(p.positions("US10Y", dates)["cftc_rank"],
                                    [np.nan, 89., 89., 4., np.nan])
            with patch.object(p, "half_days", return_value=set()):
                self.assertEqual(p.positions("SPX", dates)["cftc_rank"][2], 96.)
            with patch.object(p, "half_days", return_value={"2026-12-23"}):
                self.assertEqual(p.positions("SPX", dates)["cftc_rank"][2], 11.)

    def test_weekly_rank_does_not_rewrite_monday_when_wednesday_arrives(self):
        weeks = pd.date_range(end="2026-12-08", periods=156, freq="W-TUE")
        d = list(weeks.strftime("%Y-%m-%d")) + ["2026-12-14", "2026-12-16"]
        # The archived Veterans Day observation was Monday Nov 10. A
        # synthetic Nov 11 inside the shutdown has no release timestamp.
        d[d.index("2025-11-11")] = "2025-11-10"
        frame = pd.DataFrame({p.CODE: "TEST", p.DATE: d, p.LONG: [10]*156+[20, 2], p.SHORT: 0})
        data = p.ranks(frame)["TEST"]
        self.assertTrue(np.isnan(data["rank"].iloc[154]))
        np.testing.assert_equal(data["rank"].iloc[-3:].values, [50, 100, 0])
        np.testing.assert_equal(data.n.iloc[-3:].values, [156, 156, 156])
        self.assertEqual(p.ranks(frame.iloc[:-1])["TEST"]["rank"].iloc[-1], 100)

    def test_publication_overrides_and_early_staging(self):
        self.assertEqual(p.release_date("2026-12-21"), "2026-12-23")
        self.assertEqual(p.release_date("2026-12-23"), "2026-12-30")
        self.assertEqual(p.release_date("2025-09-30"), "2025-11-19")
        self.assertEqual(p.release_date("2023-01-31"), "2023-02-24")
        self.assertIsNone(p.release_date("2013-10-01"))
        stamp = cot_clock.clock_entry("2026-12-21", "2026-12-23T15:28:09-05:00")
        self.assertEqual(stamp.time(), dt.time(15, 30))
        self.assertIsNone(cot_clock.clock_entry("2016-05-03", "2018-01-17T15:30:19-05:00"))


if __name__ == "__main__":
    unittest.main()
