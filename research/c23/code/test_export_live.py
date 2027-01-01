"""Software checks for the C23 live export. No network or tape cache required."""

import csv
import gzip
import json
import math
import unittest
from collections import defaultdict
from datetime import date, timedelta
from statistics import median, stdev

import export_live as live


class ReplayTests(unittest.TestCase):
    def test_first_inside_after_age_and_short_stay_supplement(self):
        # The third close is outside. Entry waits until the fifth, even though
        # the first two closes were both inside. Only five more are observable.
        stay = {
            "s": "old",
            "n": 5,
            "z": "11001",
            "d": list(range(10)),
            "a": [0, 1, 2, 3, 4, 5, 6, 7, 8, 14],
            "r": ["aan"] * 4 + ["xbn"],
        }
        market = {
            "high": [{"s": "shorter", "n": 2}, stay, {"s": "recent", "n": 3}],
            "at_cut": {
                "side": "high",
                "s": "now",
                "z": "101",
                "delta": {},
                "extra": {"recent": [10, "nai", -0.5, 0]},
            },
        }
        card = live.replay({"cut": "now", "markets": {"A": market}})["markets"]["A"]
        self.assertEqual((card["finished"], card["reached"], card["ended_before"]), (3, 2, 1))
        self.assertEqual((card["age"], card["closes_outside"]), (3, 1))
        self.assertEqual(
            card["5"],
            {
                "n": 2,
                "up": 1,
                "down": 1,
                "flat": 0,
                "median": 0.25,
                "median_up": 1,
                "median_down": -0.5,
                "mean": 0.25,
                "worst": 1,
            },
        )
        self.assertEqual((card["10"]["n"], card["10"]["flat"], card["10"]["median_up"]), (1, 1, None))
        self.assertEqual(card["regime"]["vix"]["just crossed"], 1)
        self.assertEqual(card["regime"]["curve_level"]["no curve reading"], 1)

    def test_units_adjustments_and_censoring(self):
        self.assertEqual(live.path_move({"a": [0, -12]}, 0, 1), -1.2)
        self.assertEqual(live.path_move({"a": [0, 2000], "q": [100000, 102000]}, 0, 1), 2)
        self.assertEqual(live.path_move({"a": [0, 1000], "q": [100000, 102000], "f": 50000}, 0, 1), 2)
        self.assertEqual(live.path_move({"a": [0, -101000, -100000], "q": [100000, -1000, 1]}, 1, 1), 100)
        self.assertIsNone(live.path_move({"a": [0, 12], "cut": True}, 0, 2))
        self.assertEqual(live.summarize([1, -2, 0, None], "low")["worst"], -2)
        self.assertIsNone(live.summarize([], "high")["median"])

    def test_ties_and_small_histories(self):
        rows = [{"start": str(i).zfill(2), "age": 12} for i in range(31)]
        self.assertEqual(live.selected(rows), {r["start"] for r in rows[-10:]})
        self.assertEqual(len(live.selected(rows[:15])), 8)
        self.assertEqual(len(live.selected(rows[:4])), 4)

    def test_pack_has_no_clock_or_filename(self):
        data = {"cut": live.CUT, "markets": {}}
        payload = live.pack(data)
        self.assertEqual(payload[3:8], bytes(5))
        self.assertEqual(payload, live.pack(data))
        self.assertEqual(json.loads(gzip.decompress(payload)), data)


class CalendarTests(unittest.TestCase):
    def test_leap_year_holidays_feed_breaks_and_unfinished_pairs(self):
        import numpy as np

        # Independent date loop with a holiday gap, a source change between
        # horizons and a final year in which December has no forward pair.
        days = [date(2010, 1, 1) + timedelta(days=i) for i in range(6200)]
        days = [
            d
            for d in days
            if d.weekday() < 5
            and d <= date(2026, 12, 24)
            and not date(2017, 2, 28) <= d <= date(2017, 3, 10)
        ]
        values = [100 + math.sin(i / 13) + math.cos(i / 27) for i in range(len(days))]
        block = [int(d >= date(2020, 3, 23)) for d in days]
        result, available = live.calendar(
            np.array(days, dtype="datetime64[D]"), np.array(values), np.array(block)
        )
        self.assertEqual(days[available.argmax()].year, 2020)
        self.assertEqual(len(result), 366)
        for md in ("01-01", "02-29", "03-01", "11-30", "12-24", "12-31"):
            m, day = map(int, md.split("-"))
            samples = {10: [], 20: []}
            for year in range(2010, 2027):
                target = date(year, m, 1) + timedelta(days=day - 1)
                i = next((k for k, d in enumerate(days) if d >= target), len(days))
                if (
                    i < 60
                    or i + 20 >= len(days)
                    or days[i] - target > timedelta(days=7)
                    or block[i - 60] != block[i + 20]
                ):
                    continue
                sd = stdev(values[j] - values[j - 1] for j in range(i - 59, i + 1))
                for h, xs in samples.items():
                    xs.append((values[i + h] - values[i]) / (sd * math.sqrt(h)))
            expected = [len(samples[10])]
            for xs in samples.values():
                expected.extend([sum(x > 0 for x in xs), round(median(xs), 2)])
            self.assertEqual(result[md], expected, md)


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = live.ROOT / "live"
        cls.payload = (cls.folder / "history.json.gz").read_bytes()
        cls.history = json.loads(gzip.decompress(cls.payload))
        cls.markets = cls.history["markets"]

    def test_replay_published_snapshot(self):
        self.assertLess(len(self.payload), 6_000_000)
        self.assertEqual(self.payload[3:8], bytes(5))
        check = live.replay(self.history)
        self.assertEqual(check, json.loads((self.folder / f"check_{live.CUT}.json").read_text()))
        self.assertEqual(sum(m["reached"] for m in check["markets"].values()), 1084)
        self.assertEqual(
            sum(len(m["at_cut"]["extra"]) for m in self.markets.values() if "at_cut" in m), 374
        )
        live.verify(self.history, check, json.loads((live.ROOT / "today.json").read_text()))

    def test_all_stays_and_only_the_longest_paths(self):
        rows = defaultdict(list)
        with (live.ROOT / "stays.csv").open(newline="") as f:
            for row in csv.DictReader(f):
                if row["L"] == "252" and row["end_type"] == "third_beyond_margin":
                    self.assertEqual(float(row["margin"]), 0.5)
                    rows[row["market"], row["side"]].append(
                        (
                            row["start"],
                            row["last_inside"],
                            row["confirmed_on"],
                            int(row["age"]),
                            int(row["closes_outside"]),
                            bool(int(row["proxy_atr"])),
                        )
                    )
        self.assertEqual(len(self.markets), 170)
        self.assertEqual(sum(map(len, rows.values())), 20270)
        basic = {"s", "e", "c", "n", "out", "b5", "bc", "a5", "px"}
        for key, m in self.markets.items():
            self.assertIn(m["unit"], ("%", "bp"))
            self.assertGreater(m["atr_ratio"], 0)
            self.assertEqual(len(m["season"]), 366)
            for side in live.SIDES:
                stays = m[side]
                expected = sorted(rows.pop((key, side), []))
                self.assertEqual(
                    [tuple(s[k] for k in ("s", "e", "c", "n", "out", "px")) for s in stays], expected
                )
                take = max(8, math.ceil(len(expected) * 0.3))
                paths = {r[0] for r in sorted(expected, key=lambda r: (r[3], r[0]))[-take:]}
                for s in stays:
                    self.assertLess(s["e"], s["c"])
                    self.assertLessEqual(s["c"], live.CUT)
                    if s["s"] not in paths:
                        self.assertEqual(set(s), basic)
                        continue
                    self.assertLessEqual(set(s), basic | {"d", "r", "z", "q", "a", "cut", "f"})
                    n, d = s["n"], s["d"]
                    self.assertEqual((d[0], d[n - 1]), (s["s"], s["e"]))
                    self.assertEqual(d, sorted(set(d)))
                    self.assertLessEqual(d[-1], live.CUT)
                    self.assertEqual(len(s["a"]), len(d))
                    self.assertEqual(s["a"][0], 0)
                    self.assertTrue(all(type(x) is int for x in s["a"]))
                    self.assertEqual(s.get("cut", False), len(d) < n + 10)
                    self.assertLessEqual(len(d), n + 10)
                    self.assertEqual("q" in s, m["unit"] == "%")
                    if "q" in s:
                        self.assertEqual((s["q"][0], len(s["q"])), (100000, len(d)))
                        self.assertTrue(all(type(x) is int for x in s["q"]))
                    if "f" in s:
                        self.assertEqual(m["asset_class"], "Fund")
                    self.assertEqual((len(s["z"]), s["z"].count("0"), len(s["r"])), (n, s["out"], n))
                    self.assertRegex(s["z"], r"^1(?:[01]*1)?$")
                    self.assertRegex("".join(s["r"]), r"^(?:[abxn][abxn][ifsn])+$")
        self.assertFalse(rows)

    def test_corrected_metals_and_source_break(self):
        silver = self.markets["SILVER_FUT"]
        self.assertIn("2000-08-30", silver["source"])
        stay = next(s for s in silver["low"] if s["s"] == "2014-09-02")
        i = stay["d"].index("2014-10-28")
        for h, pct in [(2, -4.6), (5, -7.3), (10, -8.9)]:
            self.assertAlmostEqual(live.path_move(stay, i, h), pct, places=1)
        switch = next(s for s in self.markets["EURNOK"]["high"] if s["s"] == "2003-05-05")
        self.assertTrue(switch["cut"])
        self.assertEqual(switch["d"][-1], "2003-08-01")
        self.assertIsNotNone(switch["b5"])
        self.assertIsNone(switch["a5"])

    def test_first_hit_coverage_and_joint_dates(self):
        counts = defaultdict(int)
        for m in self.markets.values():
            for side, ev in m["evidence"].items():
                for name in live.SIGNALS:
                    seen = set()
                    for d, _, _ in ev[name]:
                        (stay,) = [s for s in m[side] if s["s"] <= d <= s["e"]]
                        self.assertGreaterEqual(int(d[:4]), ev["since"][name])
                        self.assertNotIn(stay["s"], seen)
                        self.assertGreaterEqual(stay["n"], 21)
                        if "d" in stay:
                            i = stay["d"].index(d)
                            self.assertGreaterEqual(i, 20)
                            self.assertEqual(stay["z"][i], "1")
                        seen.add(stay["s"])
                    counts[name] += len(seen)
        self.assertEqual(counts, {"crowd": 524, "season": 2246, "both": 150})
        # The first usable CFTC and season dates predate their first overlap.
        self.assertEqual(
            self.markets["IWM"]["evidence"]["low"]["since"], {"crowd": 2005, "season": 2010, "both": 2020}
        )
        ev = self.markets["AUDUSD"]["evidence"]["low"]
        self.assertIn("2015-03-19", {d for d, *_ in ev["both"]})
        self.assertNotIn("2015-03-19", {d for d, *_ in ev["crowd"] + ev["season"]})


if __name__ == "__main__":
    unittest.main()
