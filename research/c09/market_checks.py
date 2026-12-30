"""Audit fixed US source measurements without changing any market, horizon or timing.

Compare the two archives on their own rolling calendars and on the original
VIX dates. A terminal sign can be checked only at the two original closes.
Never substitute a later quote or recompute a condition on the second tape.
"""
from __future__ import annotations

from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date
from functools import lru_cache
import json
import math
from pathlib import Path
from statistics import mean
import subprocess

from fed_timing import digest, phase
from run_history import encode
from turn_attribution import HERE, DAY, CUT, rows

SERIES = {"VIX": ("VIXCLS", 1987), "SPX": ("SP500", 2012), "NDX": ("NASDAQ100", 1982),
          "US2Y": ("DGS2", 1972), "US10Y": ("DGS10", 1972)}
LAUNCH = date(2003, 9, 22)
GUIDE = "https://cdn.cboe.com/resources/indices/governance/Volatility_Index_Methodology_Cboe_Volatility_Index.pdf"
GUIDE_HASH = "5e0e8dd278a5e4c2e0315ff573b60a314d31946841e6fc67eac784dfba729622"


def read_inputs(work, folder):
    guide = folder/"methodology.pdf"
    assert digest(guide) == GUIDE_HASH
    page = subprocess.check_output(["pdftotext", "-layout", "-f", "8", "-l", "8", guide, "-"]).decode()
    assert "January 1990" in page and "September 22, 2003" in page
    files = [dict(file=guide.name, series="VIX", first="", last="", observations="",
                  url=GUIDE, sha256=GUIDE_HASH)]
    staged, archive = defaultdict(dict), defaultdict(dict)
    src = work/"inputs"/"cash.csv"
    assert digest(src) == json.loads((HERE/"grid.json").read_text())["input_hashes"][src.name]
    with src.open() as f:
        for r in csv.DictReader(f):
            d = date.fromisoformat(r["date"])
            for s in SERIES:
                if r[s] and (1976 if s.startswith("US") else 1970) <= d.year and d <= CUT:
                    assert d not in staged[s] and math.isfinite(float(r[s]))
                    staged[s][d] = float(r[s])
    for s, (code, start) in SERIES.items():
        for year in range(start, CUT.year+1, 5):
            a, b = date(year, 1, 1), min(date(year+4, 12, 31), CUT)
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}&cosd={a}&coed={b}"
            file = folder/f"{code}-{year}.csv"
            with file.open() as f:
                reader = csv.reader(f)
                assert next(reader) == ["observation_date", code]
                days = []
                for ds, amount in reader:
                    day = date.fromisoformat(ds)
                    assert a <= day <= b
                    if amount in ("", ".") or (s.startswith("US") and day.year < 1976):
                        continue
                    assert day not in archive[s] and math.isfinite(float(amount))
                    days.append(day)
                    archive[s][day] = float(amount)
            assert days == sorted(days) and len(days) > 0
            files.append(dict(file=file.name, series=code, first=min(days), last=max(days),
                              observations=len(days), url=url, sha256=digest(file)))
    return files, staged, archive


def audit_daily(original, alternate):
    for symbol in SERIES:
        a, b = original[symbol], alternate[symbol]
        first, last = max(min(a), min(b)), min(max(a), max(b))
        da, db = [{d for d in source if first <= d <= last} for source in (a, b)]
        both = da & db
        # The one-basis-point test applies to proportional index discrepancies only.
        rates = symbol.startswith("US")
        yield dict(symbol=symbol, series=SERIES[symbol][0], first=first, last=last, shared=len(both),
                   original_only=len(da-db), comparison_only=len(db-da),
                   same=sum(a[d] == b[d] for d in both),
                   over_1bp="" if rates else sum(abs(a[d]/b[d]-1) > 1e-4 for d in both),
                   over_10bp="" if rates else sum(abs(a[d]/b[d]-1) > 1e-3 for d in both))


def high(values):
    """Rank the last value against exactly 252 earlier ones. Ties are low."""
    assert len(values) == 253
    previous = sorted(values[:-1])
    return int(values[-1] > previous[200]+.8*(previous[201]-previous[200]))


def indicator(path, kind):
    if kind == "bull":
        return int(path[-1] > mean(path))
    if kind == "vix":
        return high(path)
    assert kind == "rv" and len(path) == 273
    moves = [math.log(b/a) for a, b in zip(path, path[1:])]
    return high([vol(moves[i:i+20]) for i in range(253)])


def vol(values):
    centre = math.fsum(values)/len(values)
    return math.sqrt(math.fsum((x-centre)**2 for x in values)/(len(values)-1))


class Tape:
    def __init__(self, values):
        self.values = values
        self.days = sorted(values)
        self.high_date = {}
        for k, d in enumerate(self.days):
            if k == 0 or (d-self.days[k-1]).days > 7 or values[d] >= values[peak]:
                peak = d
            self.high_date[d] = peak

    def window(self, decision, n, grace=0):
        stop = bisect_right(self.days, decision)
        if stop < n or (decision-self.days[stop-1]).days > grace:
            return []
        days = self.days[stop-n:stop]
        if any((b-a).days > 7 for a, b in zip(days, days[1:])):
            return []
        return days

    def on_dates(self, days, kind):
        if not days or any(d not in self.values for d in days):
            return None
        return indicator([self.values[d] for d in days], kind)

    def drawdown(self, decision):
        if decision not in self.values:
            return None
        return int(1-self.values[decision]/self.values[self.high_date[decision]] >= .10-1e-12)

    @lru_cache(None)
    def flag(self, day, kind, grace=0):
        n = {"bull": 200, "vix": 253, "rv": 273}[kind]
        return self.on_dates(self.window(day, n, grace), kind)


def releases(tape):
    """Both curves use the same frozen H.15 information lag."""
    schedule = {}
    for d in sorted(tape["US10Y"].keys() & tape["US2Y"].keys()):
        availability = d + (14 if d.year < 1990 else 1)*DAY
        if schedule:
            availability = max(availability, previous)
        schedule[availability] = d, int(tape["US10Y"][d] > tape["US2Y"][d])
        previous = availability
    return sorted(schedule), schedule


def slope(tape, day):
    dates, calendar = tape
    i = bisect_right(dates, day)-1
    if i < 0 or (day-dates[i]).days > 7:
        return None, None, None
    d, sign = calendar[dates[i]]
    return d, dates[i], sign


def vintage(window):
    if not window:
        return "missing"
    if window[-1] < LAUNCH:
        return "prelaunch"
    return "mixed" if window[0] < LAUNCH else "postlaunch"


def decisions(original, comparison):
    """One calendar for the six US condition inputs in the dated check."""
    kept = {("bull", "USA", "1970"): "spx_bull", ("dd10", "USA", "1970"): "spx_dd10",
            ("high_rv", "SPX", "1970"): "spx_high_rv", ("above_ma", "NDX", "1970"): "ndx_above_ma",
            ("high_vix", "USA", "1970"): "vix_high", ("slope_pos", "USA", "1976"): "slope_pos"}
    sealed = defaultdict(dict)
    for r in rows("state_clocks.csv.gz"):
        key = r["state"], r["symbol"], r["start"]
        if key in kept:
            sealed[date.fromisoformat(r["date"])][kept[key]] = int(r["value"])
    uses = defaultdict(list)
    for r in rows("turn_attribution.csv"):
        if r["sample"] == "discovery":
            uses[date.fromisoformat(r["decision"])].append(r["id"])
    fed = sorted((date.fromisoformat(r["published"]), int(r["direction"])) for r in rows("fed_statements.csv"))
    x, y = [{s: Tape(a[s]) for s in ("SPX", "NDX", "VIX")} for a in (original, comparison)]
    curves = [releases(a) for a in (original, comparison)]
    assert len(sealed) == 683 and CUT not in sealed and uses.keys() <= sealed.keys()
    for d in [*sorted(sealed), CUT]:
        names = sorted(uses[d])
        last, regime = phase(fed, d)
        output = dict(date=d, partial=int(d == CUT), n_onsets=len(names), onsets="|".join(names),
                      fed=regime, latest_change=last)
        for tag, src, curve in (("", x, curves[0]), ("fred_", y, curves[1])):
            tr, pub, sign = slope(curve, d)
            dd = src["SPX"].drawdown(d)
            if tag and x["SPX"].high_date[d] < src["SPX"].days[0]:
                # A shorter secondary series cannot verify the earlier peak.
                dd = None
            values = dict(spx_bull=src["SPX"].flag(d, "bull"), spx_dd10=dd,
                          spx_high_rv=src["SPX"].flag(d, "rv"),
                          ndx_above_ma=src["NDX"].flag(d, "bull", 7),
                          vix_high=src["VIX"].flag(d, "vix"), slope_pos=sign)
            for k, v in values.items():
                if not tag and d < CUT:
                    assert sealed[d].get(k, -1) == (-1 if v is None else v), (d, k)
                output[tag+k] = v
            output[tag+"slope_close"], output[tag+"slope_available"] = tr, pub
        dates = x["VIX"].window(d, 253)
        other = y["VIX"].window(d, 253)
        output.update(vix_history=vintage(dates), vix_window_first=dates[0] if dates else None,
                      vix_extra_dates=len(set(other)-set(dates)) if dates and other else None,
                      fred_vix_same_dates=y["VIX"].on_dates(dates, "vix"))
        yield output


def endpoint_audit(staged, other):
    """Validate only the printed signs on fixed dates. Entry and end cannot move."""
    targets = {r["target"]: (r["instrument"], int(r["horizon"])) for r in rows("targets.csv")
               if r["mode"] == "forward" and r["sign"] == "1"
               and r["instrument"] in ("SPX", "NDX", "US2Y", "US10Y")}
    assert len(targets) == 12
    assigned = defaultdict(list)
    for r in rows("odds_episodes.csv"):
        if r["sample"] == "discovery" and r["market"] in ("SPX", "NDX"):
            assigned[r["market"], int(r["horizon"]), date.fromisoformat(r["decision"])].append(r)
    days = {s: sorted(path) for s, path in staged.items()}
    checks, records, differences = defaultdict(Counter), [], defaultdict(list)
    for r in rows("market_signs.csv.gz"):
        if r["target"] not in targets or not r["end"]:
            continue
        sym, h = targets[r["target"]]
        d, end = date.fromisoformat(r["date"]), date.fromisoformat(r["end"])
        entry_index = bisect_right(days[sym], d)
        entry = days[sym][entry_index]
        assert d < entry <= d+7*DAY and days[sym][entry_index+h] == end
        sign = int(r["sign"])
        x, y = staged[sym], other[sym]
        assert sign == int(x[end] > x[entry])-int(x[end] < x[entry])
        cmp_sign = None
        count = checks[sym, h]
        count["pairs"] += 1
        if entry in y and end in y:
            count["checked"] += 1
            cmp_sign = int(y[end] > y[entry])-int(y[end] < y[entry])
            if cmp_sign != sign:
                differences[sym, h].append(str(d))
        for a in assigned.pop((sym, h, d), []):
            assert str(entry) == a["entry"] and str(end) == a["end"]
            assert (sign == int(a["sign"])) == (a["hit"] == "True")
            delta = 100*(x[end]/x[entry]-1)
            assert math.isclose(delta, float(a["change"]), abs_tol=1e-10)
            gap = None
            count["mapped"] += 1
            if cmp_sign is not None:
                count["mapped_checked"] += 1
                count["mapped_different"] += sign != cmp_sign
                gap = abs(delta-100*(y[end]/y[entry]-1))
            records.append(dict(id=a["id"], decision=d, symbol=sym, horizon=h, entry=entry, end=end,
                                direction=sign, comparison=cmp_sign, absolute_gap_pp=gap))
    assert not assigned
    summary = []
    for key in targets.values():
        c = checks[key]
        changed = sorted(differences[key])
        summary.append(dict(symbol=key[0], horizon=key[1], measured=c["pairs"], checked=c["checked"],
                            different=len(changed), disagreement_dates="|".join(changed),
                            mapped=c["mapped"], mapped_checked=c["mapped_checked"],
                            mapped_different=c["mapped_different"]))
    return summary, sorted(records, key=lambda x: (x["id"], x["decision"]))


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    files, staged, alternate = read_inputs(args.work, args.source)
    daily = list(audit_daily(staged, alternate))
    summary, checks = endpoint_audit(staged, alternate)
    monthly = list(decisions(staged, alternate))
    for name, records in (("market_inputs", files), ("market_overlap", daily),
                          ("state_review", monthly), ("endpoint_audit", summary),
                          ("endpoint_uses", checks)):
        path = HERE/(name+".csv")
        if args.check:
            assert path.read_bytes() == encode(records)
        else:
            path.write_bytes(encode(records))
    print("US onsets", Counter({k: sum(r["n_onsets"] for r in monthly if r["vix_history"] == k)
                                for k in ("prelaunch", "mixed", "postlaunch", "missing")}))
    for col in ("spx_bull", "spx_dd10", "spx_high_rv", "ndx_above_ma", "vix_high", "slope_pos"):
        both = [r for r in monthly if r[col] is not None and r["fred_"+col] is not None]
        print(col, len(both), [str(r["date"]) for r in both if r[col] != r["fred_"+col]])
    print("Endpoint comparisons", sum(r["checked"] for r in summary), sum(r["different"] for r in summary),
          "mapped uses", sum(r["mapped_checked"] for r in summary))


if __name__ == "__main__":
    main()
