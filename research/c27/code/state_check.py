"""Independent checks of vintages, measurements, ranks and thin-state counts."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from csv import DictReader
from datetime import date
import gzip
from math import isclose
from pathlib import Path
from statistics import mean, median


ROOT = Path(__file__).resolve().parents[1]


def rows(file):
    path = ROOT / file
    reader = gzip.open if path.suffix == ".gz" else open
    with reader(path, "rt", encoding="utf-8", newline="") as f:
        return list(DictReader(f))


def check_rates_and_prices(cases):
    series = defaultdict(list)
    for record in rows("inputs/state_daily.csv.gz"):
        for name in ["US2", "US10", "SPX", "VIX", "DXY"]:
            if record[name]:
                series[name].append((record["date"], float(record[name])))
        if record["US2"] and record["US10"]:
            series["slope"].append((record["date"], 100 * (float(record["US10"]) - float(record["US2"]))))
    for rec in rows("inputs/fx_daily.csv.gz") + rows("inputs/fx_europe.csv.gz"):
        if rec["clock"] in ("NY17", "BIS") and rec["EUR"] and rec["AUD"]:
            series[rec["clock"]].append((rec["date"], float(rec["EUR"]) / float(rec["AUD"])))
    for year, case in cases.items():
        anchor = f"{year}-12-24"
        assert case["anchor"] == anchor
        if case["entry"]:
            assert case["entry"] > anchor
        for name, native in series.items():
            if name in ("BIS", "NY17") and case["clock"] != name:
                continue
            vals = [x for x in native if x[0] <= anchor]
            if not vals:
                assert name == "VIX" and not case["vix_gap_pct"]
                continue
            when, last = vals[-1]
            var = {"BIS": "euraud", "NY17": "euraud", "US2": "curve", "slope": "curve"}.get(name, name.lower())
            assert case[var + "_date"] == when
            assert 0 <= (date.fromisoformat(anchor) - date.fromisoformat(when)).days <= 5

            def test(field, expected):
                actual = float(case[field])
                assert isclose(actual, expected, rel_tol=1e-8, abs_tol=1e-8), (year, field, actual, expected)

            if name == "US2":
                test("us2", last)
            elif name == "slope":
                test("curve_bp", last)
                test("curve_change63_bp", last - vals[-64][1])
                assert case["curve_63_date"] == vals[-64][0]
            elif name in ("BIS", "NY17"):
                test("euraud", last)
                for h in (5, 21):
                    test(f"euraud_{h}_pct", 100 * (last / vals[-1 - h][1] - 1))
                    assert case[f"euraud_{h}_date"] == vals[-1 - h][0]
            elif name == "VIX":
                test("vix", last)
                if len(vals) < 252:
                    assert not case["vix_gap_pct"]
                else:
                    test("vix_gap_pct", 100 * (last / median(p for d, p in vals[-252:]) - 1))
            else:
                ref = mean(p for d, p in vals[-50:])
                test(var, last)
                if name == "US10":
                    test("us10_gap_bp", 100 * (last - ref))
                else:
                    test(var + "_gap_pct", 100 * (last / ref - 1))


def check_cftc(cases):
    tff = {(r["currency"], r["position_date"]): r for r in rows("inputs/state_tff.csv.gz")}
    for pos in rows("tables/state_cftc.csv"):
        y, cc, group, when = int(pos["year"]), pos["currency"], pos["group"], pos["position_date"]
        assert y != 2025 and y >= 2010
        if y == 2026:
            assert when == "2026-12-21" and pos["scheduled_release_ny"] == "2026-12-23 15:30"
        else:
            assert when == max(d for c, d in tff if c == cc and d <= f"{y}-12-17")
        r = tff[cc, when]
        net = int(r[group + "_long"]) - int(r[group + "_short"])
        assert net == int(pos["net_contracts"])
        pct = 100 * net / int(r["open_interest"])
        for v in [pos["net_pct_oi"], cases[y][f"{cc}_{group}_pct_oi"]]:
            assert isclose(float(v), pct, abs_tol=1e-8, rel_tol=1e-8)
    assert not cases[2025]["position_date"]


def check_matching(cases):
    primary = ["spx_gap_pct", "dxy_gap_pct", "us10_gap_bp", "vix_gap_pct",
               "curve_bp", "euraud_5_pct", "euraud_21_pct"]
    tff = ["EUR_lev_pct_oi", "AUD_lev_pct_oi"]
    rankings = rows("tables/state_nearest.csv")
    for summary in rows("tables/state_comparison.csv"):
        design, era = summary["design"], summary["comparison"]
        features = primary + (tff if design == "tff_years_with_tff" else [])
        required = primary + (tff if design != "primary" else [])
        pool = {y: row for y, row in cases.items() if (y == 2026 or row["ret_pct"])
                and all(row[x] for x in required)}
        distances = defaultdict(float)
        for key in features:
            vals = sorted(float(row[key]) for row in pool.values())

            def midrank(y):
                v = float(pool[y][key])
                return (bisect_left(vals, v) + bisect_right(vals, v) + 1) / 2

            for y, row in pool.items():
                if y != 2026 and era in ("pooled", row["sample"]):
                    distances[y] += abs(midrank(y) - midrank(2026))
        order = sorted(distances, key=lambda y: (distances[y], y))
        subset = [x for x in rankings if x["design"] == design and x["comparison"] == era]
        assert order == [int(x["year"]) for x in subset]
        for y, record in zip(order, subset):
            assert isclose(float(record["distance"]), distances[y] / (len(pool) * len(features)),
                           rel_tol=1e-8, abs_tol=1e-8)
        k = int(summary["k"])
        for group, selected in [("near", order[:k]), ("rest", order[k:])]:
            outcomes = [float(pool[y]["ret_pct"]) for y in selected]
            assert len(selected) == int(summary[group + "_n"])
            assert sum(x < 0 for x in outcomes) == int(summary[group + "_lower"])
            assert isclose(median(outcomes), float(summary[group + "_median_pct"]), abs_tol=1e-8)
            assert [pool[y]["entry"] for y in selected] == summary[group + "_entry_dates"].split("|")
    for cell in rows("tables/state_cells.csv"):
        flags = dict(x.split("=") for x in cell["configuration"].split("|"))
        assert all(cases[2026][key] == v for key, v in flags.items())
        available = [r for r in cases.values() if r["ret_pct"] and cell["sample"] in ["pooled", r["sample"]]
                     and all(r[f] for f in flags)]
        dates = [r["entry"] for r in available if (cell["subset"] == "same") ==
                 all(r[f] == v for f, v in flags.items())]
        assert int(cell["available"]) == len(available)
        assert int(cell["n"]) == len(dates) and cell["entry_dates"] == "|".join(dates)


if __name__ == "__main__":
    cases = {int(r["year"]): r for r in rows("tables/state_cases.csv")}
    assert sorted(cases) == list(range(1985, 2027))
    check_rates_and_prices(cases)
    check_cftc(cases)
    check_matching(cases)
    print("State checks passed for all anchors, calendars, positions, ranks and cells.")
