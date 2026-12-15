"""Independent diagnostic replication from dated private inputs and public scenarios.

Rebuild the signal transformations, publication clock, early observations,
subgroup tables and plotted values. No generator imports or forecast tests.
This checks dated source files, not the availability of a vintage omitted
from those files. Revised and estimated-release inputs remain estimates.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view as windows
from pandas.tseries.holiday import USFederalHolidayCalendar


BREADTH = "SPX NDX SX5E DAX N225 HSI TAIEX KOSPI ASX200".split()
PAIRS = dict(ndx="NDX SPX", sox="SOX SPX", banks="BKX SPX", rut="RUT SPX", ew="SPXEW SPX",
             xlu="XLU SPX", em="EEM SPX", tech="XLK XLU", credit="HYG LQD")
STEPS = (1, 3, 5, 10)
PERCENT = set("spx sox banks ndx ew rut em credit tech usd aj copper".split())
UNITS = {k: "%" for k in PERCENT}
UNITS.update(vix="vol points", term="vol points", breadthshort="of 9", two="bp", ten="bp", cp="bp", curve="bp")
CASES = dict(r="Rebound", c="Continue", w="Worse", fall=None)
NA = np.nan
NODAY = -999999


def read(path, **options):
    return pd.read_csv(path, float_precision="round_trip", **options)


def days(a):
    return pd.DatetimeIndex(pd.to_datetime(a, utc=True, format="mixed")).tz_localize(None).to_numpy(
        "datetime64[D]").astype(int)


def iso(day):
    return "" if day == NODAY else str(np.datetime64(int(day), "D"))


def text(s):
    return "" if pd.isna(s) else s


class Audit:
    def __init__(self):
        self.count = Counter()
        self.bad = Counter()
        self.detail = defaultdict(list)
        self.note = {}

    def check(self, name, ok, where=""):
        self.count[name] += 1
        if not ok:
            self.bad[name] += 1
            if self.bad[name] < 5:
                self.detail[name].append(str(where))

    def compare(self, name, actual, target, where):
        for k, v in target.items():
            a = actual[k]
            if pd.isna(v):
                valid = pd.isna(a)
            elif isinstance(v, str):
                valid = text(a) == v
            elif isinstance(v, (float, np.floating)):
                valid = not pd.isna(a) and abs(a-v) <= 1e-9
            else:
                valid = v == a
            self.check(name, valid, "" if valid else f"{where} {k} {a} vs {v}")

    def save(self, work):
        rows = []
        for name, n in self.count.items():
            detail = f"{n:,} checks. " + self.note.get(name, "")
            if self.bad[name]:
                detail += f" {self.bad[name]:,} failed. " + " | ".join(self.detail[name])
            rows.append((name, "FAIL" if self.bad[name] else "PASS", detail.strip()))
        pd.DataFrame(rows, columns=["check", "status", "detail"]).to_csv(work / "diagnostic_checks.csv", index=False)
        return not self.bad


def pad(x, n):
    return np.r_[np.full(n, NA), x]


def roll(x, n, op):
    return pad(op(windows(x, n), axis=1), n-1)


def change(x, k=1, pct=True):
    z = x[k:] - x[:-k]
    return pad(z*100/x[:-k] if pct else z, k)


def rank(x, n):
    z = windows(x, n)
    low = (z < z[:, -1:]).sum(1)
    same = (z == z[:, -1:]).sum(1)
    score = 100*(low + (1+same)/2)/n
    return pad(np.where(np.isfinite(z).all(1), score, NA), n-1)


def paired(x, y, n, slope=False):
    a, b = windows(x, n), windows(y, n)
    a = a - a.mean(1, keepdims=True)
    b = b - b.mean(1, keepdims=True)
    numerator = (a*b).sum(1)
    denominator = (b*b).sum(1)
    if not slope:
        denominator = np.sqrt(denominator * (a*a).sum(1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return pad(numerator / denominator, n-1)


def usable(dates, changes, cap=7):
    return pad(np.max(windows(np.diff(dates), changes), axis=1), changes) <= cap


def stamp(ref, released, values, session, expiry):
    """At each SPX date, look up the highest reference index already released.

    Include observations carrying a missing transformation so earlier dates
    cannot fill across a gap. A late older observation never reverses time.
    """
    assert np.all(np.diff(ref) >= 0) and (ref <= released).all()
    order = released.argsort(kind="stable")
    pos = np.searchsorted(released[order], session, side="right") - 1
    i = np.maximum.accumulate(order)[pos]
    valid = (pos >= 0) & np.isfinite(values[i]) & (session-ref[i] <= expiry)
    return tuple(np.where(valid, x[i], miss) for x, miss in [(values, NA), (ref, NODAY), (released, NODAY)])


class Rebuild:
    def __init__(self, work, audit, clock):
        self.work = work
        self.audit = audit
        self.cutoff = pd.Timestamp((work/"core/as_of.txt").read_text().strip())
        self.market = {}
        self.inputs = {}
        self.watch = {}
        self.ages = {}
        self.t = self.join("SPX")[0]
        self.changes = Counter()
        audit.check("US clock and freeze", iso(self.t[-1]) == clock["spx_close"]
                    and self.cutoff == pd.Timestamp(clock["as_of_utc"]))

    def tape(self, asset):
        if asset not in self.market:
            p = next(f for f in (self.work/folder/"bars"/(asset+".csv") for folder in ("core", "wide")) if f.exists())
            a = read(p).dropna(subset=["close"])
            observed = days(a.date)
            releases = pd.to_datetime(a.get("available_utc", a.cut_utc), utc=True, format="mixed")
            self.audit.check("Source clocks and order", releases.le(self.cutoff).all()
                             and (np.diff(observed) > 0).all() and (days(releases) >= observed).all(), asset)
            b = a.set_index(observed)
            b["known"] = days(releases)
            self.market[asset] = b
        return self.market[asset]

    def join(self, *symbols):
        sources = [self.tape(u) for u in symbols]
        idx = sources[0].index
        for t in sources[1:]:
            idx = idx.intersection(t.index)
        pub = np.max([b.loc[idx, "known"].to_numpy() for b in sources], axis=0)
        return idx.to_numpy(), pub, *(s.loc[idx, "close"].to_numpy(float) for s in sources)

    def add(self, key, ref, pub, value, days_old=3, lookback=0, watch=None):
        # Force ALL window constituents to have been available. This matters
        # across transitions between publication schedules.
        stamp_day = pub.copy()
        if lookback and (np.diff(pub) < 0).any():
            stamp_day[lookback:] = windows(pub, lookback+1).max(1)
            self.changes[key] = int((stamp_day != pub).sum())
        series = stamp(ref, stamp_day, value, self.t, days_old)
        if key:
            assert key not in self.inputs
            self.inputs[key] = series
            self.ages[key] = days_old
        if watch:
            self.watch[watch] = series

    def price(self):
        t, pub, x = self.join("SPX")
        s = self.tape("SPX")
        ma = roll(x, 5, np.mean)
        slow = roll(x, 35, np.mean)
        scale = np.maximum(1, np.maximum(abs(ma), abs(slow)))
        bias = np.where(abs(ma-slow) <= 1e-12*scale, 0, np.sign(ma-slow))
        hi = shift(roll(s.high.to_numpy(float), 5, np.max))
        lo = shift(roll(s.low.to_numpy(float), 5, np.min))
        valid = np.isfinite(hi+lo) & (abs(bias) == 1) & usable(t, 34)
        aligned = (x-ma)*bias >= -1e-12*np.maximum.reduce([x, ma, np.ones(len(ma))])
        broken = np.where(bias < 0, x > hi, x < lo)
        state = np.where(aligned, 0, np.where(broken, 2, 1))
        self.state = np.where(valid, np.char.add(np.where(bias < 0, "Down M", "Up M"), state.astype(str)), "Unassigned")
        self.add(None, t, pub, x, watch="spx")
        metrics = {"trend": (ma-slow)*100/slow}
        for code, denominator in [
            ("ma5", ma), ("ma200", roll(x, 200, np.mean)), ("high252", roll(x, 252, np.max)),
            ("fivehigh", shift(roll(x, 5, np.max))), ("fivelow", shift(roll(x, 5, np.min)))
        ]:
            metrics[code] = (x-denominator)*100/denominator
        logret = np.log(x[1:] / x[:-1])
        rv = {n: pad(windows(logret, n).std(1, ddof=1)*100*np.sqrt(252), n) for n in (21, 63)}
        metrics.update(mom5=change(x, 5), mom20=change(x, 20), mom5turn=change(change(x, 5), 5, False),
                       rv=rv[21], rvslope=rv[21]-rv[63], rvpct=rank(rv[21], 1260),
                       m0down=np.where(valid, (bias < 0) & (state == 0), NA),
                       downbreak=np.where(valid, (bias < 0) & (state == 2), NA))
        for key, v in metrics.items():
            self.add(key, t, pub, v)
        for symbol, names in {
            "VIX": {"vix": 0, "vix5": 5}, "DXY": {"usd": 5, "usd21": 21}, "AUDJPY": {"aj": 5},
            "EURUSD": {"eur": 5}, "USDJPY": {"uj": 5}, "GBPUSD": {"gbp": 5}, "COPPER": {"copper": 20},
            "BRENT": {"brent": 20}, "US2Y": {"two": 5}, "US10Y": {"ten": 5},
            "US2Y10Y": {"curve": 0, "curve20": 20}
        }.items():
            d, k, v = self.join(symbol)
            for key, lag in names.items():
                percentage = symbol not in ("VIX", "US2Y", "US10Y", "US2Y10Y")
                y = v if not lag else np.where(usable(d, lag), change(v, lag, percentage), NA)
                self.add(key, d, k, y, 4, lag)
                if key in UNITS:
                    self.add(None, d, k, v, days_old=4 if key in ("vix", "two", "ten", "curve") else 3, watch=key)
        d, k, v, u = self.join("VIX", "VIX3M")
        self.add("term", d, k, v-u, watch="term")
        d, k, v, _ = self.join("VIX", "SPX")
        self.add("ivrv", d, k, v-rv[21][np.searchsorted(t, d)])
        for name, syms in PAIRS.items():
            d, k, a, b = self.join(*syms.split())
            if name in UNITS:
                self.add(None, d, k, a/b, watch=name)
            for n in (5, 20):
                self.add(name+str(n), d, k, np.where(usable(d, n), change(a/b, n), NA), lookback=n)

    def beta_and_breadth(self):
        for name, sym in dict(ndx="NDX", usd="DXY", ten="US10Y", cu="COPPER").items():
            d, k, x, v = self.join("SPX", sym)
            for n in (20, 60, 252):
                rho = paired(change(x), change(v, pct=sym != "US10Y"), n)
                self.add(f"rho{name}{n}", d, k, np.where(usable(d, n), rho, NA), 4, n)
        for code, pair, max_day, expiry in [("usdres", ("DXY", "US2Y"), 7, 4),
                                            ("ujres", ("USDJPY", "US2Y", "JP2Y"), 14, 6)]:
            d, k, x, y, *j = self.join(*pair)
            z = y-j[0] if j else y
            coef = paired(change(x), change(z, pct=False), 120, True)
            error = change(x, 21)-shift(coef, 21)*change(z, 21, False)
            self.add(code, d, k, np.where(usable(d, 141, max_day), error, NA), expiry, 141)
        total = np.zeros((2, len(self.t)))
        for sym in BREADTH:
            d, k, v = self.join(sym)
            eligible = usable(d, 34)
            fast = roll(v, 5, np.mean)
            slow = roll(v, 35, np.mean)
            for j, test in enumerate([v > fast, fast > slow]):
                total[j] += stamp(d[eligible], k[eligible], test[eligible], self.t, 3)[0]
        self.add("breadthshort", self.t, self.t, total[0], watch="breadthshort")
        self.add("breadthtrend", self.t, self.t, total[1])


def shift(x, n=1):
    return pad(x[:-n], n)


def positions(r, ledger):
    """Recalculate midranks from original contracts, including unreleased warm-up rows."""
    work, audit = r.work, r.audit
    cut = r.cutoff.strftime("%Y%m%dT%H%M%SZ")
    weekly = work / "history_cftc"
    issued = read(weekly / "calendar.csv").set_index("date")
    tff = read(weekly / "tff.csv", dtype={"code":str})
    for dataset, symbols in {
        "TFF": dict(SPX="13874+", NDX="20974+", EUR="099741", JPY="097741", DXY="098662"),
        "legacy": dict(SPX="13874+", NDX="20974+", VIX="1170E1", UST2="042601", UST10="043602"),
        "disagg": dict(WTI="067651", COPPER="085692", GOLD="088691")
    }.items():
        folder = "history_cftc" if dataset == "TFF" else "desk_history"
        base = work / "raw" / folder / cut
        if not (base/(dataset+".gz")).exists():
            base = max(p.parent for p in base.parent.glob("*/"+dataset+".gz") if p.parent.name <= cut)
        raw = read(base/(dataset+".gz"), dtype={"cftc_contract_market_code": str})
        raw.columns = ["date", "symbol", "long", "short", "interest"]
        raw["date"] = raw.date.str[:10]
        for name, code in symbols.items():
            a = raw[raw.symbol == code].sort_values("date")
            actual = a.long.to_numpy()-a.short.to_numpy()
            dates = days(a.date)
            if dataset == "TFF":
                b = tff[(tff.asset == name) & tff.full_3y]
                key = "tff"+name
                ref, pub = b.report_date, days(b.known_utc)
                counts, values = b.n_3y.to_numpy(), b.pct_3y.to_numpy()
                audit.check("TFF eligibility and contracts", (counts == 156).all() and (b.code == code).all(), name)
            else:
                b = ledger[ledger.code == "COT_"+name+"_PCT"]
                key = "cot"+name
                ref, pub = b.observed, days(b.date)
                counts, values = b.window_n.to_numpy(int), b.close.to_numpy()
                local = pd.to_datetime(b.known_utc, utc=True).dt.tz_convert("America/New_York")
                close_cut = days(local.dt.tz_localize(None)) + ((local.dt.hour*60 + local.dt.minute) > 16*60)
                audit.check("Legacy and disaggregated after-close lag", (pub == close_cut).all(), name)
            when = pd.to_datetime(b.known_utc, utc=True)
            audit.check("Weekly publication chronology", when.is_monotonic_increasing and when.le(r.cutoff).all()
                        and (days(ref) <= days(when)).all() and (days(when) <= pub).all(), key)
            common = issued.reindex(ref).known_utc
            yes = common.notna().to_numpy() & (issued.reindex(ref).release_method != "backfilled").to_numpy()
            audit.check("Weekly published calendar or earlier proxy", np.array_equal(
                pd.to_datetime(common[yes], utc=True).to_numpy(), when[yes].to_numpy()), key)
            j = dates.searchsorted(days(ref))
            first = dates.searchsorted(days(b.date_from))
            audit.check("CFTC report spans and net positions", np.array_equal(dates[j], days(ref))
                        and np.array_equal(dates[first], days(b.date_from)) and np.array_equal(j-first+1, counts)
                        and np.array_equal(actual[j], b.net) and counts.min() > 52 and counts.max() <= 156, key)
            vals = []
            for start, end in zip(first, j):
                order = np.sort(actual[start:end+1])
                low = order.searchsorted(actual[end], "left")
                high = order.searchsorted(actual[end], "right") - 1
                vals.append(round(50*(low+high)/(end-start), 1))
            audit.check("CFTC raw midranks", np.array_equal(values, vals), key)
            r.add(key, days(ref), pub, np.asarray(vals), 14)


def slower(r):
    w = r.work
    ledger = read(w/"desk_history/ledger.csv")
    positions(r, ledger)
    for code in ("BROKER_CREDIT ETF_US_EQ MF_US_EQ MMF_FLOW ROW_US_EQ ROW_US_TSY JP_EQ_FLOW "
                 "JP_BOND_FLOW IN_PORTF_OUT KR_PORTF_OUT US_REAL_POLICY US_DEBT_SERVICE").split():
        g = ledger[ledger.code == code].sort_values("observed")
        d, p = days(g.observed), days(g.date)
        r.audit.check("Flow and country order", (np.diff(d) > 0).all() and (np.diff(p) > 0).all(), code)
        x = g.close.to_numpy(float)
        if code in ("US_REAL_POLICY", "US_DEBT_SERVICE"):
            r.add(code, d, p, x, 110 if code == "US_REAL_POLICY" else 310)
        else:
            weekly = code.startswith("JP_")
            n = 156 if weekly else 20
            r.add(code, d, p, rank(x, n), 21 if weekly else 235, n-1)
    for code in "growth_us growth_global unemp_gap ip cpi_yoy".split():
        a = read(w/"core/macro"/(code+".csv")).sort_values("reference")
        rel = days(a.available_utc)
        r.audit.check("C01 lag respects release and edition", (days(a.release) <= rel).all()
                      and (days(a.edition+"-01") <= rel).all() and (np.diff(rel) >= 0).all(), code)
        r.add(code, days(a.reference), rel, a.value.to_numpy(), 125)
    extra = w/"history/macro_extra"
    stamp_meta = read(extra/"metadata.csv").set_index("asset")
    for code in ("GZ_SPREAD", "EBP"):
        a = read(extra/(code+".csv")).dropna(subset=["close"])
        d = days(pd.PeriodIndex(a.date, freq="M").end_time)
        p = d + 15
        latest = pd.Timestamp(stamp_meta.at[code, "source_updated_utc"])
        if not pd.isna(latest) and latest <= r.cutoff and days([latest])[0] >= d[-1]:
            p[-1] = days([latest])[0]
        x = a.close.to_numpy()
        r.add(code, d, p, x, 75)
        r.add(code+"3", d, p, change(x, 3, False), 75, 3)
    for code in ("AA_CP_BILL_3M", "EFFR_IORB", "SOFR_IORB"):
        a = read(w/"funding/daily"/(code+".csv")).dropna(subset=["close"])
        d = days(a.date)
        # Conservative admission at the next US federal business day.
        # Build a weekday calendar excluding observed holidays. Find the
        # following open day directly, including long weekends.
        holidays = USFederalHolidayCalendar().holidays(iso(d[0]), iso(d[-1]+14)).to_numpy("datetime64[D]")
        dates = d.astype("datetime64[D]")
        business = days(pd.bdate_range(iso(d[0]), iso(d[-1]+14)).difference(pd.DatetimeIndex(holidays)))
        p = business[np.searchsorted(business, d, side="right")]
        r.audit.check("Funding holidays and positive lag", (p > d).all() and not np.isin(
            p, holidays.astype(int)).any(), code)
        if code == "AA_CP_BILL_3M":
            r.cp_span = dict(zip(d[5:], d[5:]-d[:-5]))
            r.cp_weekday = stamp(d, np.busday_offset(dates, 1, roll="backward").astype(int),
                                 a.close.to_numpy(), r.t, 7)
        r.add(code, d, p, a.close.to_numpy(), 7, watch="cp" if code == "AA_CP_BILL_3M" else None)
        r.add(code+"5", d, p, change(a.close.to_numpy(), 5, False), 7, 5)


def groups(phase, r, h):
    source = read(phase/"scenarios.csv")
    lookup, labels = {}, {}
    values = r.watch["spx"][0]
    for name, flag in (("CORE", "core"), ("EXTENDED", "wider")):
        df = source[source[flag] == "Keep"].sort_values("match")
        weak = [i for i in df.session if values[i] < min(values[i-5], values[i-20])]
        labels[name] = list(df.session)
        labels[name+"_WEAK"] = weak
        for a in df.itertuples():
            lookup.setdefault(a.session, a)
    for name in ("DROP", "SHOCK", "BOTH"):
        df = source[source.lens == name].sort_values("match")
        labels[name] = list(df.session)
        for a in df.itertuples():
            lookup.setdefault(a.session, a)
    for i, a in lookup.items():
        s = values[i-60:i+1]
        vol = np.std(np.diff(s)/s[:-1], ddof=1) * np.sqrt(h)
        ret = (values[i+h]-values[i])/values[i]
        outcome = "Rebound" if ret >= 0 else ("Continue" if ret > -vol else "Worse")
        r.audit.check("SPX labels and sample clocks", a.match == iso(r.t[i]) and a.scenario == outcome
                      and a.through == iso(r.t[i+h]) and abs(100*ret-a.final) <= 1e-9, i)
    return {k:v for k,v in labels.items() if v}, lookup


def compare_inputs(phase, r, group, rows):
    a = r.audit
    for archive, copy in [("metadata", "flow_sources"), ("branch_audit", "desk_coverage")]:
        a.check("Report provenance files", (phase/(copy+".csv")).read_bytes()
                == (r.work/"desk_history"/(archive+".csv")).read_bytes(), copy)
    current = read(phase/"diagnostic_now.csv")
    a.check("Current metric coverage", set(current.metric) == r.inputs.keys() and current.metric.is_unique)
    a.note["Current metric coverage"] = f"{len(r.inputs)} recomputed inputs."
    a.check("Watch series coverage", set(r.watch) == UNITS.keys())
    for entry in current.to_dict("records"):
        k = entry["metric"]
        x, d, p = r.inputs[k]
        valid = np.flatnonzero(np.isfinite(x))
        a.compare("Current estimates and ages", entry, dict(value=x[-1], reference=iso(d[-1]),
                  available=iso(p[-1]), max_age_days=r.ages[k]), k)
        a.compare("First valid publication and SPX use", entry, dict(
            first_known=iso(p[valid[0]]) if len(valid) else "",
            first_usable_spx=iso(r.t[valid[0]]) if len(valid) else ""), k)
        a.check("Clock bounds and transition windows", ((d[valid] <= p[valid]) & (p[valid] <= r.t[valid])
                & (r.t[valid]-d[valid] <= r.ages[k])).all(), k)
    a.note["Clock bounds and transition windows"] = (
        f"{sum(r.changes.values())} rolling reference dates across {len(r.changes)} measures required "
        "a later release because an earlier input became available after the last one."
    )
    previous = read(phase/"diagnostic_matches.csv.gz")
    a.check("Unique and complete diagnostic panel", len(previous) == len(rows)*len(r.inputs)
            and not previous.duplicated(["metric", "match"]).any() and set(previous.metric) == r.inputs.keys()
            and set(previous.match) == {row.match for row in rows.values()})
    a.note["Unique and complete diagnostic panel"] = (
        f"{len(previous):,} historical cells on {len(rows)} SPX dates in {len(group)} overlapping groups."
    )
    slots = {v.match:i for i,v in rows.items()}
    membership = {i:" ".join(name for name, inds in group.items() if i in inds) for i in rows}
    for entry in previous.to_dict("records"):
        i, k = slots[entry["match"]], entry["metric"]
        x, d, p = r.inputs[k]
        a.compare("Past readings and release dates", entry, dict(value=x[i], reference=iso(d[i]),
                  available=iso(p[i])), (entry["match"], k))
        a.compare("Past memberships, trend state and chart keys", entry, dict(samples=membership[i],
                  scenario=rows[i].scenario, technical_state=r.state[i], spx=rows[i].figure), (entry["match"], k))
    return current.set_index("metric").to_dict("index")


def aggregate(z):
    """Linear-interpolated quartiles from order statistics."""
    v = sorted(q for q in z if np.isfinite(q))
    if not v:
        return NA, NA, NA
    result = []
    for j in (1, 2, 3):
        pos, rem = divmod(j*(len(v)-1), 4)
        result.append(v[pos]+(v[pos+1]-v[pos])*rem/4 if rem else v[pos])
    return tuple(result)


def buckets(members, rows):
    return {k:[i for i in members if (rows[i].scenario == label if label else rows[i].scenario != "Rebound")]
            for k,label in CASES.items()}


def distribution(z, classes):
    stats = {}
    for column, idx in classes.items():
        a = z[idx]
        stats["n_"+column] = int(np.isfinite(a).sum())
        for tag, v in zip(("lo", "med", "hi"), aggregate(a)):
            stats[tag+"_"+column] = v
    return stats


def label(current, stats):
    if not np.isfinite(current):
        return "Missing", ""
    if min(stats["n_r"], stats["n_fall"]) < 3:
        return "Thin", ""
    delta = abs(current-stats["med_fall"]) - abs(current-stats["med_r"])
    near = "Tied" if abs(delta) < 1e-9 else "Rebound" if delta > 0 else "Falling"
    within = [stats["lo_"+key] <= current <= stats["hi_"+key] for key in ("r", "fall")]
    iqr = ("Neither", "Rebound", "Falling", "Both")[within[0]+2*within[1]]
    return near, iqr


def coverage(dat, cols, names, a, label):
    keys = [tuple(v) for v in dat[cols].to_numpy()]
    a.check(label+" coverage", Counter(keys) == Counter(names))
    a.note[label+" coverage"] = f"{len(keys):,} rows."
    return dict(zip(keys, dat.to_dict("records")))


def context(phase, r, group, rows, now):
    a = r.audit
    values = r.watch["spx"][0]
    summary = coverage(read(phase/"diagnostic_summary.csv"), ["sample","metric"],
                       ((g, k) for g in group for k in r.inputs), a, "Group diagnostics")
    states = coverage(read(phase/"technical_states.csv"), ["sample","trend","state"],
                      ((g, t, "M"+str(s)) for g in group for t in ("Up","Down") for s in range(3)), a, "Technical cells")
    source = read(phase/"scenarios.csv")
    for name, members in group.items():
        if name.startswith("CORE"):
            choice = source.core == "Keep"
        elif name.startswith("EXTENDED"):
            choice = source.wider == "Keep"
        else:
            choice = source.lens == name
        links = dict(zip(source.loc[choice, "session"], source.loc[choice, "figure"]))
        cases = buckets(members, rows)
        for key, (v, d, _) in r.inputs.items():
            row = summary[name, key]
            stats = distribution(v, cases)
            near, iqr = label(v[-1], stats)
            rec = now[key]
            a.compare("All diagnostic medians, quartiles and counts", row, stats, (name, key))
            a.compare("Comparisons to current readings", row, dict(
                current=v[-1], block=rec["block"], name=rec["title"], unit=rec["unit"],
                reference=iso(d[-1]), nearer=near, inside_iqr=iqr), (name, key))
        for trend in ("Down", "Up"):
            for state in ("M0", "M1", "M2"):
                desc = trend+" "+state
                match = [i for i in members if r.state[i] == desc]
                count = Counter(rows[i].scenario for i in match)
                nxt = [(values[i+5]-values[i])*100/values[i] for i in match]
                target = dict(current=r.state[-1] == desc, n=len(match), rebound=count["Rebound"],
                              continued=count["Continue"], worse=count["Worse"], median5=aggregate(nxt)[1],
                              median=aggregate([rows[i].final for i in match])[1],
                              examples=" ".join(links[i] for i in match))
                a.compare("Six trend and momentum states", states[name, trend, state], target, (name, desc))
    return summary, states


def early_dates(r, rows, h):
    flags, moves = {}, {}
    prices = r.watch["spx"][0]
    for day in STEPS:
        for i in rows:
            j = i+day
            data = {}
            for key, (x, ref, pub) in r.watch.items():
                if ref[i] == NODAY or ref[j] <= ref[i]:
                    data[key] = NA
                    continue
                r.audit.check("Initial change available at stated endpoints",
                              pub[i] <= r.t[i] and pub[j] <= r.t[j], (i, day, key))
                data[key] = (x[j]-x[i]) * 100/x[i] if key in PERCENT else x[j]-x[i]
            moves[day, i] = data
            previous = prices[i-4:i+1]
            follow = prices[i+1:j+1]
            recent = prices[j-4:j+1]
            tests = {}
            for code, move in data.items():
                name = "up" if code == "spx" else code
                direction = -1 if code in {"vix", "term", "usd", "cp"} else 1
                tests[name] = float(move*direction > 0) if np.isfinite(move) else NA
            tests.update(
                reclaim=prices[j] > recent.mean(), ma5rise=recent.sum() > prices[j-5:j].sum(),
                breakout=prices[j] > max(previous), low=min(follow) >= min(previous),
                higherlow=prices[j] > prices[i+1] if day > 1 else NA,
                vixcurve=r.watch["term"][0][j] < 0 if np.isfinite(data["term"]) else NA,
                ratesusd=(data["usd"] > 0 and data["ten"] < 0) if np.isfinite(data["ten"]+data["usd"]) else NA)
            for name, fields in dict(both="up vix", leaders="banks sox", div="ew banks", fin="vix credit",
                                     heal="reclaim vix", flat="reclaim vixcurve", carry="usd aj").items():
                pair = [tests[k] for k in fields.split()]
                tests[name] = all(pair) if all(np.isfinite(pair)) else NA
            flags[day, i] = {k:float(v) for k,v in tests.items()}
            if day == 5:
                r.audit.check("Day-five trend identity", tests["up"] == tests["ma5rise"], i)
    return flags, moves


def early(phase, r, group, rows, h):
    a = r.audit
    flags, moves = early_dates(r, rows, h)
    # Quantify where the federal business day clock changes endpoints
    # relative to simple weekdays. This is a timing audit only.
    old_x, old_ref, _ = r.cp_weekday
    revised = unavailable = affected = 0
    for (step, i), values in moves.items():
        j = i+step
        if old_ref[i] != r.watch["cp"][1][i] or old_ref[j] != r.watch["cp"][1][j]:
            affected += 1
            old = old_x[j]-old_x[i] if old_ref[j] > old_ref[i] else NA
            if not np.isclose(old, values["cp"], equal_nan=True):
                revised += 1
                unavailable += int(not np.isfinite(values["cp"]))
    spans = [r.cp_span[d] for i in rows if (d := r.inputs["AA_CP_BILL_3M5"][1][i]) != NODAY]
    a.check("Funding comparison print spacing", min(spans) >= 5)
    a.note["Funding comparison print spacing"] = (
        f"Five available CP prints span {min(spans)} to {max(spans)} calendar days. "
        f"{sum(v > 14 for v in spans)} of {len(spans)} span more than two weeks."
    )
    a.note["Funding holidays and positive lag"] = (
        f"{affected} observation pairs use a different CP reference than the simple weekday clock, "
        f"{revised} changes differ and {unavailable} become unavailable."
    )
    concepts = list(next(iter(flags.values())))
    published = coverage(read(phase/"early_by_date.csv.gz"), ["day","session"], flags.keys(), a, "Early endpoints")
    price = r.watch["spx"][0]
    after = {}
    for (day, i), rec in published.items():
        x = moves[day, i]
        v = (price[i+h]-price[i+day])*100/price[i+day]
        after[day,i] = v
        a.compare("Dates and residual returns excluding initial change", rec,
                  dict(match=iso(r.t[i]), through=iso(r.t[i+day]), spx_first=x["spx"], after=v,
                       scenario=rows[i].scenario, figure=rows[i].figure), (day,i))
        a.check("Return recomposition", abs(x["spx"]+v+x["spx"]*v/100-rows[i].final) <= 1e-9, (i, day))
        a.compare("Every initial cross-market move", rec, {"move_"+k:y for k,y in x.items()}, (day,i))
        a.compare("Individual and joint flags, missing retained", rec, flags[day, i], (day,i))

    splits = [(day, variant) for day in STEPS for variant in
              (("All","Positive","Nonpositive") if day == 5 else ("All",))]
    cond = coverage(read(phase/"early_conditions.csv"), ["sample","day","initial_spx","flag"],
                    ((g, d, v, f) for g in group for d,v in splits for f in concepts), a, "Condition tables")
    changes = coverage(read(phase/"early_moves.csv"), ["sample","day","metric"],
                       ((g, d, m) for g in group for d in STEPS for m in UNITS), a, "Move summaries")
    for name, members in group.items():
        for day, split in splits:
            use = [i for i in members if split == "All" or (split == "Positive") == (price[i+day] > price[i])]
            sets = buckets(use, rows)
            if split == "All":
                # Evaluate quartiles on the actual local values of this group.
                for code in UNITS:
                    values = {i:moves[day, i][code] for i in use}
                    stats = {}
                    for bucket, idx in sets.items():
                        z = [values[i] for i in idx if np.isfinite(values[i])]
                        stats["n_"+bucket] = len(z)
                        for stat, value in zip(("lo","med","hi"), aggregate(z)):
                            stats[stat+"_"+bucket] = value
                    a.compare("Initial group moves and units", changes[name,day,code], dict(**stats, unit=UNITS[code]),
                              (name,day,code))
            for flag in concepts:
                states = {i:flags[day,i][flag] for i in use}
                valid = {i for i,v in states.items() if np.isfinite(v)}
                yes = {i for i in valid if states[i] == 1}
                target = dict(n=len(valid), missing=len(use)-len(valid))
                for tag, select in [("yes", yes), ("no", valid-yes)]:
                    target[tag] = len(select)
                    target["median_"+tag] = aggregate(after[day,i] for i in select)[1]
                    target["first_"+tag] = aggregate(moves[day,i]["spx"] for i in select)[1]
                    target["up_"+tag] = sum(after[day,i] > 0 for i in select)
                for bucket, idx in sets.items():
                    target["n_"+bucket] = len(valid.intersection(idx))
                    target["yes_"+bucket] = len(yes.intersection(idx))
                key = (name, day, split, flag)
                a.compare("Conditional counts and remaining returns", cond[key], target, key)
    return published, cond, changes


def payload(path):
    text = re.search(r'<script [^>]*application/json[^>]*>([^<]+)</script>', path.read_text())[1].strip()
    return json.loads(gzip.decompress(base64.b64decode(text[5:])) if text.startswith("gzip:") else text)


def charts(phase, r, rows, h, published, changes):
    audit = r.audit
    pages = payload(phase/"diagnostic_paths.html")["pages"]
    plots = {p["key"]:p for p in pages}
    spx = {p["key"]:{line["end"] for line in p["lines"][1:]}
           for p in payload(phase/"scenarios.html")["pages"]}
    for record in rows.values():
        audit.check("Scenario link to correct historical close",
                    record.match in spx[record.figure.split("#")[1]], record.figure)
    planned = {}
    links = {}
    now = len(r.t)-1
    first = {}
    for code, (x, dates, publication) in r.watch.items():
        bounds = {}
        for i in [*rows, now]:
            take = np.arange(i-60, min(i+h+1, len(x)))
            finite = take[np.isfinite(x[take])]
            if not np.isfinite(x[i]) or finite[0] > i-5 or (i != now and finite[-1] <= i):
                continue
            bounds[i] = finite[0], finite[-1]
        if now not in bounds:
            continue
        for case in ("Rebound", "Continue", "Worse"):
            selected = sorted((i for i in rows if rows[i].scenario == case and i in bounds), reverse=True)
            for ix, i in enumerate(selected):
                name = f"{code}-{case}-{ix//5+1}"
                links[code, i] = "diagnostic_paths.html#"+name
                first.setdefault(code, links[code,i])
                planned.setdefault(name, [(code, now, *bounds[now])]).append((code, i, *bounds[i]))
    audit.check("Complete plot book", plots.keys() == planned.keys() and len(pages) == len(plots),
                planned.keys() ^ plots.keys())
    audit.note["Complete plot book"] = f"{len(plots)} pages with {len(links):,} distinct historical overlays."
    index = coverage(read(phase/"diagnostic_charts.csv"), ["chart","rank"],
                     ((name,i) for name, seq in planned.items() for i in range(len(seq))), audit, "Chart index")
    for (day, i), entry in published.items():
        audit.compare("Every early observation links to its date where plottable", entry,
                      {"path_"+code: links.get((code, i), "") for code in UNITS}, (day,i))

    maxdiff, points, holes = np.zeros(2), 0, 0
    titles = {v["metric"]:v["name"] for v in changes.values()}
    for name, items in planned.items():
        page = plots[name]
        code = items[0][0]
        x, dates, pub = r.watch[code]
        audit.check("Correct chart count, units and titles", len(page["lines"]) == len(items) <= 6 and
                    page["unit"] == f"Change from match ({UNITS[code]})" and page["title"] == titles[code]
                    and page["clock"] == "Months from comparison", name)
        for n, (_, i, start, end) in enumerate(items):
            line = page["lines"][n]
            label = "Current" if i == now else rows[i].lens
            meta = dict(start=iso(r.t[start]), through=iso(r.t[end]), label=label)
            audit.compare("Dated live and historical overlays", line,
                          dict(**meta, zero=i-start, end=iso(r.t[i])), (name,n))
            audit.compare("Chart index labels, dates and links", index[name,n], dict(
                **meta, match=iso(r.t[i]), role="current" if n == 0 else "historical", title=page["title"],
                clock=page["clock"], category=page["category"], figure="diagnostic_paths.html#"+name), (name,n))
            span = np.arange(start, end+1)
            a = (r.t[span]-r.t[i])*12/365.2425
            b = x[span]-x[i]
            if code in PERCENT:
                b = b*100/x[i]
            expected = np.array([a, b])
            shown = np.array([line["x"],line["y"]], float)
            audit.check("Path lengths, zeros and break masks", expected.shape == shown.shape
                        and np.array_equal(np.isnan(shown), np.isnan(expected)), (name,n))
            ok = np.isfinite(b)
            audit.check("Publication no later than plotted session", (pub[span][ok] <= r.t[span][ok]).all(), (name,n))
            diff = np.nanmax(abs(shown-expected), axis=1)
            maxdiff = np.maximum(maxdiff, diff)
            audit.check("Every plotted path value", max(diff) <= 5.00001e-6, (name,n,diff))
            points += int(sum(ok))
            holes += int(sum(~ok))
    audit.note["Every plotted path value"] = (
        f"{points:,} finite coordinates, {holes:,} internal gaps. Maximum deviations "
        f"{maxdiff[0]:.7g} and {maxdiff[1]:.7g} with five-place rounding."
    )
    design = {k for k in planned if k.split("-")[0] in ["term","credit","cp","usd","breadthshort"]
              and k.endswith(("-Rebound-1","-Worse-1"))}
    snapshots = {p.stem for p in (phase/"diagnostic_charts").glob("*.png")
                 if p.read_bytes().startswith(bytes.fromhex("89504e470d0a1a0a"))}
    audit.check("PNG inventory", design == snapshots, design ^ snapshots)
    return first, plots


def rounded(v, signed=False, suffix=""):
    if pd.isna(v):
        return "—"
    return (format(v, "+.2f" if signed else ".2f")+suffix).replace("-", "−")


def fraction(a, b):
    return f"{int(a)}/{int(b)}" if b else "—"


def report(phase, r, group, summary, states, conds, changes, clock, first, plots):
    a = r.audit
    main, early = [(phase/(k+".md")).read_text() for k in ("diagnostics", "early")]
    for link in re.findall(r"\]\(([^)]+)\)", main+early):
        path, _, anchor = link.partition("#")
        if not path.startswith("https://"):
            a.check("Markdown links and diagnostic plot anchors", (phase/path).is_file() and
                    (not anchor or (path=="diagnostic_paths.html" and anchor in plots)), link)
    focus = next(x for x in ("BOTH","EXTENDED_WEAK","EXTENDED") if x in group)
    quantities = [clock["spx_close"], r.state[-1], f'({len(group[focus])} dates)',
                  f'{len(group["EXTENDED"])} chart', f'{clock["sessions"]} sessions',
                  f'{r.inputs["breadthshort"][0][-1]:.0f} of nine']
    quantities.extend(rounded(r.inputs[k][0][-1], True, "%") for k in ("ma5","trend"))
    for point in quantities:
        a.check("Diagnostic lead and group sizes", point in main[:1000], point)
    tables = [tuple(c.strip() for c in line[1:-1].split("|")) for line in main.splitlines() if line.startswith("|")]
    for key, state in states.items():
        if state["current"]:
            wanted = tuple(str(state[k]) for k in ("sample","n","rebound","continued","worse"))
            wanted += tuple(rounded(state[k], True, "%") for k in ("median5","median"))
            a.check("Every current-state markdown row", wanted in tables, key)
    for code in r.inputs:
        rec = summary[focus, code]
        wanted = (f'{rec["name"]} ({rec["unit"]})', rounded(rec["current"]), text(rec["reference"]) or "—")
        wanted += tuple(f'{rounded(rec["med_"+k])} ({rec["n_"+k]})' for k in ("r","fall"))
        wanted += (rec["nearer"], text(rec["inside_iqr"]) or "—", summary["EXTENDED",code]["nearer"])
        a.check("All diagnostic markdown values and classifications", wanted in tables, code)
    for condition in ("breakout","low"):
        col = conds[focus,5,"All",condition]["condition"]
        a.check("Matched close included in five-price reference", "ending at match" in col, col)
    base = conds[focus,5,"All","reclaim"]
    wide = conds["EXTENDED",5,"All","reclaim"]
    headline = [fraction(base["yes_"+k], base["n_"+k]) for k in ("r", "fall")]
    headline += [rounded(v["median_"+s], True, "%") for v in (base,wide) for s in ("yes","no")]
    headline += [clock["first_five"], str(clock["sessions"]), clock["through"]]
    for needle in headline:
        a.check("Early report lead, denominators and return horizons", needle in early[:950], needle)
    lines = Counter(line for line in early.splitlines() if line.startswith("|"))
    wanted = []
    for name in dict.fromkeys([focus, "EXTENDED"]):
        for step in STEPS:
            for test in ("up","reclaim","low","vix","cp","credit","carry"):
                rec = conds[name, step, "All", test]
                values = [str(step), rec["condition"]]
                values += [fraction(rec["yes_"+q], rec["n_"+q]) for q in ("r","c","w")]
                values += [rounded(rec["median_"+s], True, "%")+" · "+fraction(rec["up_"+s],rec[s])
                           for s in ("yes","no")]
                wanted.append("|"+"|".join(values)+"|")
        for test in ("reclaim","low","vix","cp","credit","carry","sox"):
            rec = conds[name, 5, "Positive", test]
            v = [name, rec["condition"]]
            for s in ("yes","no"):
                v.extend([str(rec[s]), rounded(rec["median_"+s], True, "%")])
            wanted.append("|"+"|".join(v)+"|")
        for k, units in UNITS.items():
            rec = changes[name, 5, k]
            title = rec["name"]
            if k in first:
                title = f"[{title}]({first[k]})"
            v = [f"{title} ({units})", name]
            for bucket in ("r","c","w"):
                n = rec["n_"+bucket]
                v.append(rounded(rec["med_"+bucket], True)+f" ({n})" if n else "—")
            wanted.append("|"+"|".join(v)+"|")
    for line, count in Counter(wanted).items():
        a.check("Every early report table cell and linked series", lines[line] == count, line)
    a.note["Every early report table cell and linked series"] = f"{len(wanted)} printed data rows."

def run(work: Path, phase: Path) -> bool:
    work, phase = Path(work), Path(phase)
    clock = json.loads((phase/"clock.json").read_text())
    a = Audit()
    r = Rebuild(work, a, clock)
    r.price()
    r.beta_and_breadth()
    slower(r)
    h = clock["sessions"]
    group, rows = groups(phase, r, h)
    current = compare_inputs(phase, r, group, rows)
    summary, states = context(phase, r, group, rows, current)
    measured, conditions, changes = early(phase, r, group, rows, h)
    first, plots = charts(phase, r, rows, h, measured, changes)
    report(phase, r, group, summary, states, conditions, changes, clock, first, plots)
    return a.save(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", type=Path, nargs="?", default=Path(__file__).resolve().parents[1]/"phase5")
    args = parser.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
