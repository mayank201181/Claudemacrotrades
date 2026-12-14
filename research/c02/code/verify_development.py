"""Independent development-only reconstruction from frozen definitions & public files.
No model imports. Date key 12*year + zero-based month. No holdout.
"""

import argparse
import calendar
import csv
import gzip
import json
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
from math import exp, isfinite, log, sqrt
from pathlib import Path
from statistics import mean, median

import numpy as np
from dateutil.easter import easter


def check_development(data: Path, ledger: Path, code: Path):
    START = 2012 * 12
    END = 2024 * 12
    nan = float("nan")

    def ordinal(year, month):
        return int(year) * 12 + int(month) - 1

    def parse(when):
        return ordinal(when[:4], when[5:7])

    def label(n):
        return f"{n // 12}-{n % 12 + 1:02d}"

    def monthly(raw):
        return re.fullmatch(r"[0-9]{4} [A-Z]{3}", raw)

    def ons(filename, cols):
        m = {k: {} for k in cols}
        a = {k: {} for k in cols}
        with gzip.open(data / filename, "rt", encoding="utf-8-sig") as f:
            csvdata = csv.reader(f)
            next(csvdata)
            ids = next(csvdata)
            locs = {c: ids.index(c) for c in cols}
            for row in csvdata:
                q = row[0]
                if monthly(q):
                    yr = int(q[:4])
                    if yr >= 2024:
                        break
                    if yr < 1970:
                        continue
                    k = ordinal(
                        yr,
                        "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split().index(q[5:]) + 1,
                    )
                    target = m
                elif re.fullmatch(r"[0-9]{4}", q) and 1990 <= int(q) < 2024:
                    k = int(q)
                    target = a
                else:
                    continue
                for name, i in locs.items():
                    if row[i]:
                        target[name][k] = float(row[i])
        return m, a

    # Only the frozen CPI mapping and contemporaneous Bank register are shared.
    cmap = list(csv.DictReader((code / "cpi_map.csv").open(encoding="utf-8-sig")))
    assert len(cmap) == 85
    baskets = dict(
        cpi=("D7BT", "D7G7", "D7OE"),
        core=("DKC6", "DKO8", "DKI7"),
        services=("D7F5", "D7NN", "D7MV"),
        goods=("D7F4", "D7NM", "D7MU"),
    )
    cols = (
        [c[x] for c in cmap for x in ("index_cdid", "weight_cdid")]
        + [x for triples in baskets.values() for x in triples]
        + "KYHJ KYHK KYHN KYHO L7FQ L8BK L8BJ L8BL".split()
    )
    P, W = ons("mm23.csv.gz", cols)
    L, _ = ons(
        "lms.csv.gz",
        "KAI7 KAI8 KAI9 KAJ2 KAJ3 KAJ4 KAJ5 K5DO K5DU K5DX K5E2 AP2Y MGSC S2PO MGRZ S2PN".split(),
    )
    Y = {
        key + "_" + s: P[triple[pos]]
        for key, triple in baskets.items()
        for pos, s in [(1, "yoy"), (2, "mom")]
    }
    for key, _cd in [("whole", "KAI"), ("private", "KAJ")]:
        levels, single, three = (
            ("KAI7", "KAI8", "KAI9") if key == "whole" else ("KAJ2", "KAJ3", "KAJ4")
        )
        Y["awe_" + key + "_1m"] = L[single]
        Y["awe_" + key + "_latest"] = L[three]
        Y["awe_" + key + "_3m"] = L[three].copy()
    for rec in csv.DictReader((code / "boe_private.csv").open(encoding="utf-8-sig")):
        if rec["reference_end"] >= "2024-01" or rec["status"] != "use":
            continue
        assert rec["ons_release"] <= rec["boe_date"] < rec["next_release"]
        Y["awe_private_3m"][parse(rec["reference_end"])] = float(rec["regular_private_3m_yoy_pct"])
    Y.update(unemployment={}, claimant_change={}, paye_revised_proxy={}, paye_flash={})
    pubs = {}
    for rec in csv.reader((data / "gb_events.csv").open(encoding="utf-8-sig")):
        if rec[1] != "GBP" or rec[3] not in (
            "Average Earnings Index 3m/y",
            "Unemployment Rate",
            "Claimant Count Change",
        ):
            continue
        t = parse(rec[0]) - (1 if rec[3] == "Claimant Count Change" else 2)
        if t >= END:
            continue
        if rec[3] == "Average Earnings Index 3m/y":
            pubs[t] = rec[0][:10]
        else:
            k = "unemployment" if rec[3] == "Unemployment Rate" else "claimant_change"
            Y[k][t] = float(rec[4].rstrip("K%"))
    for source in ["calendar-2013.csv", "calendar-2014.csv", "regular.csv"]:
        for rec in csv.DictReader((data / source).open(encoding="utf-8-sig")):
            tstamp = (rec.get("DateTime") or rec["Date"]).replace("/", "-")[:10]
            t = parse(tstamp) - 2
            if not parse("2013-04") <= t < END or t == parse("2020-06"):
                continue
            if (t >= parse("2014-11")) != (source == "regular.csv"):
                continue
            if (rec.get("Cur.") or rec.get("Currency")) != "GBP" or not rec["Event"].startswith(
                "Average Earnings ex Bonus"
            ):
                continue
            assert pubs[t] == tstamp
            Y["awe_whole_3m"][t] = float(rec["Actual"][:-1])
    for t in range(parse("2022-12"), END):
        file = data / ("calendar-" + label(t + 1) + ".json")
        pairs = json.load(file.open(encoding="utf-8-sig"))["body"]["result"]
        ev = next(
            x
            for x in pairs
            if x["country"] == "GB" and x["indicator"].strip("* ") == "HMRC Payrolls Change"
        )
        assert parse(ev["date"]) == t + 1 and ev["scale"] == "K"
        Y["paye_flash"][t] = float(ev["actual"])
    N = Y["paye_revised_proxy"]
    series = json.load((data / "paye-2026-11.json").open(encoding="utf-8-sig"))["series"]
    for rec in next(row["data"] for row in series if row["id"] == "ukpypemc"):
        t = parse(rec["date"])
        if t < END:
            N[t] = float(rec["value"]) / 1000
    R = defaultdict(dict)
    for row in csv.DictReader((data / "paye-regions.csv").open(encoding="utf-8-sig")):
        t = parse(row["period"])
        if t < END:
            R[row["region_code"]][t] = float(row["payrolled_employees"]) / 1000
    assert len(R) == 9

    @lru_cache(None)
    def rg6(t):
        """Sum ten median changes, leaving reconciliation in the tenth category."""
        vals = []
        for j in range(t - 6, t):
            diffs = [v[j] - v[j - 1] for v in R.values()]
            vals.append(diffs + [N[j] - sum(diffs)])
        return sum(map(median, zip(*vals)))

    def numpred(key, t):
        """Use the three-month survey end month and the appropriate extra lag for claims."""
        if key == "claimant_change":
            x = Y[key]
            return [
                x.get(t - 1, nan),
                (x.get(t - 2, nan) + x.get(t - 3, nan)) / 2,
                L["AP2Y"].get(t - 2, nan) - L["AP2Y"].get(t - 5, nan),
                stock("U", t - 2) - stock("U", t - 5),
                stock("E", t - 2) - stock("E", t - 5),
            ]
        return [stock(key, t - i) - stock(key, t - i - 1) for i in (1, 2, 3, 6, 9, 12)] + [
            L["AP2Y"].get(t - 1, nan) - L["AP2Y"].get(t - 4, nan)
        ]

    @lru_cache(None)
    def stock(which, t):
        """Each raw centre month describes a three-month window ending one month later."""
        alt = parse("2023-08") <= t <= parse("2023-11")
        original, experimental = ("MGSC", "S2PO") if which == "U" else ("MGRZ", "S2PN")
        return L[experimental if alt else original].get(t - 1, nan)

    @lru_cache(None)
    def regress(which, t):
        def pair(d):
            y = (
                Y[which].get(d, nan)
                if which == "claimant_change"
                else (stock(which, d) - stock(which, d - 1))
            )
            return [*numpred(which, d), y]

        rows = np.array([pair(d) for d in range(t - 180, t)])
        rows = rows[np.isfinite(rows).all(axis=1)]
        now = np.array(numpred(which, t))
        if len(rows) < 48 or not np.isfinite(now).all():
            return Y[which][t - 1] if which == "claimant_change" else 0.0
        med = np.median(rows, axis=0)
        mad = np.median(abs(rows - med), axis=0) * 1.4826
        scale = np.where(mad == 0, rows.std(axis=0), mad)
        scale[scale == 0] = 1
        z = np.clip((rows - med) / scale, -3, 3)
        x = np.c_[np.ones(len(rows)), z[:, :-1]]
        # Augmented least squares, unpenalised constant.
        design = np.vstack([x, np.diag([0] + [sqrt(60)] * len(now))])
        betas = np.linalg.lstsq(design, np.r_[z[:, -1], np.zeros(design.shape[1])], rcond=None)[0]
        score = np.r_[1, np.clip((now - med[:-1]) / scale[:-1], -3, 3)]
        return med[-1] + scale[-1] * np.dot(betas, score)

    def wages(k, t, model):
        """Anchor the new 3m rate on the two retained single-month rates."""
        private = k.startswith("awe_private")
        level, single = ("KAJ2", "KAJ3") if private else ("KAI7", "KAI8")

        def slope(c):
            return median((log(L[c][t - 1]) - log(L[c][t - 1 - j])) / j for j in (3, 6, 12))

        d = (2 * slope("KAJ2") + median(slope(x) for x in ("K5DO", "K5DU", "K5DX", "K5E2"))) / 3
        if not private:
            d = (4 * d + slope("KAJ5")) / 5
        incoming = 100 * (
            sum(w * L[level][t - j] * exp(d * j) for j, w in enumerate([0.60, 0.25, 0.15], 1))
            / L[level][t - 12]
            - 1
        )
        if k.endswith("_1m"):
            return incoming
        if model == "pay_carry":
            incoming = L[single][t - 1]
        prior = [L[level][t - 12 - j] for j in range(3)]
        return (incoming * prior[0] + sum(prior[j] * L[single][t - j] for j in [1, 2])) / sum(prior)

    quotes = {}
    for fname in ("fuel_2003_2017.csv", "fuel_2018on.csv"):
        for row in list(csv.reader((data / fname).open(encoding="utf-8-sig")))[1:]:
            dt = datetime.strptime(row[0], "%d/%m/%Y").date()
            if dt.year < 2024:
                quotes[dt] = [float(row[1]), float(row[2])]
    days = sorted(quotes)
    caps = {
        "2019-04": 1254 / 1137,
        "2019-10": 1179 / 1254,
        "2020-04": 1162 / 1179,
        "2020-10": 1042 / 1126,
        "2021-04": 1138 / 1042,
        "2021-10": 1277 / 1138,
        "2022-04": 1971 / 1277,
        "2022-10": 2500 / 1971,
        "2023-07": 2074 / 2500,
        "2023-10": 1923 / 2074,
    }

    def week_date(y, m, target_day, weekday):
        choices = [
            date(y, m, d)
            for d in range(1, calendar.monthrange(y, m)[1] + 1)
            if date(y, m, d).weekday() == weekday
        ]
        return min(choices, key=lambda d: abs(d.day - target_day))

    @lru_cache(None)
    def season_days(t):
        y, m = t // 12, t % 12 + 1
        e = easter(y)
        half = [week_date(y, 2, 16, 0), week_date(y, 5, 31, 0), week_date(y, 10, 26, 0)]
        e_days = sum((e + timedelta(days=i)).month == m for i in range(-7, 8))
        h_days = sum((d + timedelta(days=i)).month == m for d in half for i in range(-2, 7))
        return e_days, h_days

    def travel_match(d):
        return season_days(d) + season_days(d - 1)

    def fuel(d):
        tue = week_date(d // 12, d % 12 + 1, 15, 1)
        before = days[bisect_right(days, tue) - 1]
        assert (tue - before).days <= 7
        return quotes[before]

    @lru_cache(None)
    def change(c, t):
        x = P[c].get(t, nan)
        y = P[c].get(t - 1, nan)
        return 100 * (x - y) / y if x > 0 and y > 0 else nan

    def season(c, t):
        m = [change(c, j) for j in range(t - 180, t, 12)]
        return mean([x for x in m if isfinite(x)] or [0])

    @lru_cache(None)
    def cpi(t):
        """Pre-2024 releases have no active excise steps under the frozen schedule."""
        year = t // 12 - int(t % 12 < 2)
        prev = t - 1

        def update(c, w):
            return W[w][year] * P[c][prev] / P[c][year * 12]

        driver = {}
        for k in ["D7EH", "D7FN"]:
            distance = sumv = 0.0
            for dt in range(t - 180, t, 12):
                v = change(k, dt)
                if not isfinite(v):
                    continue
                w = 7 / (7 + sum(abs(x - y) for x, y in zip(travel_match(t), travel_match(dt))))
                distance += w
                sumv += w * v
            if distance:
                driver[k] = sumv / distance
        private = mean([change("KYHJ", j) for j in range(t - 3, t)])
        nonp = season("KYHK", t)
        prw = P["KYHN"][prev]
        npw = P["KYHO"][prev]
        driver["D7CE"] = (prw * private + npw * nonp) / (prw + npw)
        if label(t) >= "2019-04":
            driver["D7DT"] = driver["D7DU"] = 100 * (caps.get(label(t), 1) - 1)
        prices = [100 * (x / y - 1) for x, y in zip(fuel(t), fuel(t - 1))]
        fuel_mix = (
            [2, 1, 0] if t < parse("2017-03") else [W[k][year] for k in ("L8BK", "L8BJ", "L8BL")]
        )
        prices.append(season("L7FQ", t))
        driver["D7EC"] = np.average(prices, weights=fuel_mix)
        mv = {}
        for item in cmap:
            c = item["index_cdid"]
            level = season(c, t)
            vals = [change(c, dt) for dt in range(t - 180, t)]
            valid = [x for x in vals if isfinite(x)]
            extra = (
                (mean(vals[-12:]) - mean(valid)) / 2
                if len(valid) >= 60 and all(map(isfinite, vals[-12:]))
                else 0.0
            )
            mv[c] = {
                "seasonal_mean": level,
                "drivers": driver.get(c, level),
                "drivers_trend": driver.get(c, level + extra),
            }
        ans = {}
        for b, (combined, _a, _m) in baskets.items():
            subset = [
                item
                for item in cmap
                if b == "cpi" or item["sector"] == b or b == "core" and item["core"] == "1"
            ]
            weights = [update(item["index_cdid"], item["weight_cdid"]) for item in subset]
            for method in ["seasonal_mean", "drivers", "drivers_trend"]:
                predicted = [mv[c["index_cdid"]][method] for c in subset]
                monthly = sum(w * x for w, x in zip(weights, predicted)) / sum(weights)
                ans[b + "_mom", method] = monthly
                ans[b + "_yoy", method] = (100 + monthly) * P[combined][t - 1] / P[combined][
                    t - 12
                ] - 100
        return ans

    ar_fallbacks = set()

    def predict(target, model, t):
        if not START <= t < END:
            raise AssertionError("Non-development origin")
        y = Y[target]
        if model == "rw":
            return y[t - 1]
        if model == "seasonal_rw":
            return y.get(t - 12, nan)
        if model == "ar1":
            train = [(y[d - 1], y[d]) for d in range(t - 179, t) if d - 1 in y and d in y]
            if len(train) < 3 or len({v[0] for v in train}) < 2:
                ar_fallbacks.add((t, target))
                return y[t - 1]
            a, b = np.array(train).T
            coef, intercept = np.polyfit(a, b, 1)
            return y[t - 1] * coef + intercept
        if model in ["drivers", "drivers_trend", "seasonal_mean"]:
            return cpi(t)[target, model]
        if model == "lf_flows":
            u = stock("U", t - 1)
            e = stock("E", t - 1)
            du = regress("U", t)
            de = regress("E", t)
            return y[t - 1] + 100 * ((u + du) / (u + du + e + de) - u / (u + e))
        if model == "claim_flows":
            return regress("claimant_change", t)
        if model in ["pay_bridge", "pay_carry"]:
            return wages(target, t, model)
        if model in ["RG6", "RG6F"]:
            return rg6(t - int(model == "RG6F"))
        raise ValueError((target, model))

    errors = defaultdict(float)
    seen = set()
    blanks = 0
    targets = Counter()
    with ledger.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            t = parse(row["origin"])
            if label(t) != row["origin"] or not START <= t < END:
                raise AssertionError("Supply only January 2012 through December 2023")
            k = row["target"]
            model = row["model"]
            key = (t, k, model)
            if key in seen:
                raise AssertionError(f"Duplicate row {key}")
            seen.add(key)
            targets[k] += 1
            own = predict(k, model, t)
            if int(row["ar_fallback"]) != int(model == "ar1" and (t, k) in ar_fallbacks):
                raise AssertionError(f"Wrong persistence fallback for {key}")
            if not row["forecast"]:
                blanks += 1
            for field, value in [
                ("forecast", own),
                ("previous", Y[k][t - 1]),
                ("actual", Y[k][t]),
                ("error", own - Y[k][t]),
            ]:
                if not row[field] and not isfinite(value):
                    continue
                supplied = float(row[field])
                gap = abs(value - supplied)
                if not gap < 1e-9:
                    raise AssertionError(f"{label(t)} {k} {model} {field} discrepancy {gap!r}")
                errors[field] = max(errors[field], gap)
    if (len(seen), len(targets), blanks, len(ar_fallbacks)) != (10944, 18, 11, 3):
        raise AssertionError(
            f"Unexpected development coverage {len(seen)}, {len(targets)}, {blanks}, {len(ar_fallbacks)}"
        )
    print(
        f"PASS | {len(seen)} rows | {len(targets)} targets | {blanks} missing seasonal payroll benchmarks | {len(ar_fallbacks)} AR fallbacks"
    )
    print("Maximum absolute differences", dict(errors))
    return len(seen), blanks, len(ar_fallbacks), max(errors.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Directory with previously verified raw inputs")
    parser.add_argument("development", type=Path, help="Development-only forecast CSV")
    parser.add_argument(
        "--code-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Directory containing cpi_map.csv and boe_private.csv (defaults to this script's directory)",
    )
    args = parser.parse_args()
    check_development(args.cache, args.development, args.code_dir)
