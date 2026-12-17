"""Independent numerical review of the phase 4 investment-boom comparisons.

Run check_boom.py WORK PHASE. No imports from the production atlas. Rebuild
the dated anchors and market series from the private inputs and compare every
record and every ordinate with the public CSV and chart books. Only the audit
table WORK/boom_checks.csv is written.
"""
from __future__ import annotations

import argparse
import base64
import calendar
from collections import defaultdict
from dataclasses import dataclass
import gzip
from functools import cached_property
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import stdev
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd


# Episode definitions, including the two stories sharing one US market clock.
POWER = ("DOW SHILLER SPX US_RAIL_GOV_M RAIL_GOV CP_GOV US_LONG_M USH_CALL_M "
         "USDGBP_M CAPE EARN")
BASKETS = {
    "UK_RAIL": "BOE_SHARES_M UK_DISC_BANK_M BOE_CONSOL_M BOE_BANK_M GBPUSD_M",
    "US_RAIL": ("USH_RAIL_SHARES_M SHILLER USH_RAIL_BONDS_M US_RAIL_RAW_M US_CP_RAIL_M "
                "LONG USH_CALL_M USDGBP_M BOE_SHARES_M BOE_CONSOL_M"),
    "US_POWER_AUTO": POWER,
    "US_RADIO": POWER,
    "JP_PROPERTY": ("N225 JP_CD_TBILL_M JP10Y JP_CALL_M JP_DISCOUNT_M USDJPY_M SPX "
                    "GZ_SPREAD US10Y DXY"),
    "US_TELECOM": "NDX SPX SOX BKX GZ_SPREAD EBP CP_GOV US10Y US2Y10Y DXY VIX CAPE EARN",
    "CN_INFRA": ("SHCOMP HSCEI CN3M_IB_M CN_REPO7_M CN1Y_LOAN_M CN10Y_M USDCNY_M "
                 "SPX COPPER AUDUSD DXY GZ_SPREAD US10Y"),
    "US_SHALE": "XOP SPX XLE WTI BRENT GZ_SPREAD EBP CP_GOV HYG LQD US10Y US2Y10Y DXY CAPE EARN",
}
RANGES = {'UK_RAIL': (1840, 1849), 'US_RAIL': (1840, 1879), 'US_POWER_AUTO': (1920, 1929),
          'JP_PROPERTY': (1985, 1989), 'US_TELECOM': (1995, 2002), 'CN_INFRA': (2009, 2013),
          'US_SHALE': (2010, 2015)}
CURRENT = {
    "BOE_SHARES_M": "FTSE", "BOE_CONSOL_M": "UK10Y", "BOE_BANK_M": "BANK",
    "USH_RAIL_SHARES_M": "DJT", "USH_RAIL_BONDS_M": "LQD", "US_RAIL_RAW_M": "CORP_YIELD",
    "US_CP_RAIL_M": "CP_CORP", "USH_CALL_M": "EFFR", "US_RAIL_GOV_M": "GZ_SPREAD",
    "RAIL_GOV": "GZ_SPREAD", "US_LONG_M": "US10Y", "UK_DISC_BANK_M": "CP_GOV",
    "JP_CD_TBILL_M": "CP_GOV", "JP_DISCOUNT_M": "JP_CALL_M", "CN_REPO7_M": "CN3M_IB_M",
}
DAILY = ("DOW SPX NDX SOX N225 JP10Y SHCOMP HSCEI DXY XOP XLE BKX US10Y US2Y10Y "
         "VIX WTI BRENT HYG LQD COPPER AUDUSD").split()
BP = set(("BOE_BANK_M BANK UK_DISC_BANK_M BOE_CONSOL_M US_CP_RAIL_M US_RAIL_RAW_M "
          "US_RAIL_GOV_M RAIL_GOV US_LONG_M JP10Y JP_CALL_M JP_CD_TBILL_M JP_DISCOUNT_M "
          "USH_CALL_M LONG EFFR CP_GOV GZ_SPREAD EBP US10Y US2Y10Y UK10Y CN3M_IB_M "
          "CN1Y_LOAN_M CN10Y_M CN_REPO7_M CP_CORP CORP_YIELD").split())
M = (1, 3, 6, 12, 24, 36)
D = (5, 10, 20, 30, 60)
KEYS = (set(" ".join(BASKETS.values()).split()) | set(CURRENT.values()))
DATE_FMT = "%Y-%m-%d"


class Review:
    def __init__(self):
        self.notes = {}
        self.bad = defaultdict(list)
        self.n = defaultdict(int)
        self.metrics = defaultdict(int)

    def check(self, item, result, context):
        self.n[item] += 1
        if not result:
            self.bad[item].append(str(context))

    def write(self, path):
        rows = []
        for item, n in self.n.items():
            errors = self.bad.get(item, [])
            text = self.notes.get(item, f"Checked {n:,}")
            if errors:
                text += f". {len(errors)} failures. " + ", ".join(errors[:6])
            rows.append(dict(check=item, status="FAIL" if errors else "PASS", detail=text))
        result = pd.DataFrame(rows)
        result.to_csv(path, index=False)
        print(result.to_string(index=False), flush=True)
        return not self.bad


def read(path):
    return pd.read_csv(path, float_precision="round_trip", low_memory=False)


def unit(key):
    return "bp" if key in BP else {"CAPE": "turns", "VIX": "vol pts"}.get(key, "%")


def equal(a, b, tol=1e-9):
    return np.allclose(a, b, rtol=tol, atol=tol, equal_nan=True)


def iso(d):
    return d.strftime(DATE_FMT)


def month(marker):
    choices = {"year": "Y", "quarter": "Q", "day": "D", "month": "M"}
    return pd.Period(marker.period, freq=choices[marker.frequency]).asfreq("M", how="end")


def h15_cp(work):
    """Monthly average of all published AA financial paper quotes, basis points."""
    with ZipFile(work/"raw/macro/additional/raw/H15.zip") as z, z.open("H15_data.xml") as file:
        for _, element in ET.iterparse(file):
            if element.attrib.get("SERIES_NAME") == "RIFSPPFAAD90_N.B":
                obs = [(v.attrib["TIME_PERIOD"], float(v.attrib["OBS_VALUE"]))
                       for v in element if v.attrib.get("OBS_STATUS") == "A"]
                x = pd.Series([v for _, v in obs], index=pd.PeriodIndex([t for t, _ in obs], freq="M"))
                return x.groupby(level=0).mean()*100
            if element.tag.endswith("}Series"):
                element.clear()
    raise ValueError("Daily AA paper missing from H.15")


def british(work, inputs, review):
    """The BoE's official setting and its monthly average occupy distinct columns."""
    import openpyxl

    path = work/"staged/history/a-millennium-of-macroeconomic-data-for-the-uk.xlsx"
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    tab = next(t for t in wb if t.title.startswith("M9."))
    bank, spread = {}, {}
    for y, m, end, mean, _, _, bill in tab.iter_rows(min_row=8, max_col=7, values_only=True):
        if type(y) not in (int, float) or not isinstance(m, str) or m not in calendar.month_abbr:
            continue
        d = pd.Period(year=int(y), month=list(calendar.month_abbr).index(m), freq="M")
        if type(end) in (int, float):
            bank[d] = end*100
        if type(mean) in (int, float) and type(bill) in (int, float):
            spread[d] = (bill-mean)*100
    wb.close()
    for key, data in (("BOE_BANK_M", bank), ("UK_DISC_BANK_M", spread)):
        observed = inputs[key]
        review.check("BoE policy and bill clocks", len(data) == len(observed)
                     and equal(pd.Series(data).reindex(observed.index), observed), key)
    review.notes["BoE policy and bill clocks"] = (
        "M9 column C for month-end policy. G less D for the spread between monthly averages.")


def check_sources(work, cutoff, monthly, log):
    """Validate auxiliary FX conventions, policy units and the Chinese repo leg."""
    base = work/"raw/boom_extra/snapshots"/cutoff.strftime("%Y%m%dT%H%M%SZ")
    manifest = read(base/"sources.csv")
    for rec in manifest.itertuples():
        log.check("Supplementary receipt digests", sha256((base/rec.path).read_bytes()).hexdigest()
                  == rec.sha256, rec.path)
    fx, rates, policy = [read(base/f) for f in ("bis_fx", "financial", "bis_policy")]
    bound = pd.Period(cutoff.date(), freq="M")

    def match(key, raw, factor):
        values = raw.set_index(pd.PeriodIndex(raw.TIME_PERIOD, freq="M")).OBS_VALUE.dropna().sort_index()
        sample = values[values.index < bound]
        if key == "JP_DISCOUNT_M":
            sample = sample[:monthly[key].index[-1]]
        reference = 1/sample if factor == "invert" else sample*factor
        log.check("Native official series", reference.index.equals(monthly[key].index)
                  and equal(reference.to_numpy(), monthly[key].to_numpy(), 1.e-11), key)

    for key, code, kind, factor in [("USDJPY_M","JPY","E",1), ("USDCNY_M","CNY","E",1),
                                    ("USDGBP_M","GBP","A",1), ("GBPUSD_M","GBP","A","invert")]:
        match(key, fx.loc[(fx.CURRENCY == code) & (fx.COLLECTION == kind)], factor)
    for key, country, indicator in [("CN10Y_M","CHN","IRLT"), ("CN3M_IB_M","CHN","IR3TIB"),
                                    ("JP_CALL_M","JPN","IRSTCI")]:
        match(key, rates.loc[(rates.REF_AREA == country) & (rates.MEASURE == indicator)], 100)
    for key, area in [("JP_DISCOUNT_M","JP"), ("CN1Y_LOAN_M","CN")]:
        match(key, policy.loc[policy.REF_AREA == area], 100)
    from io import BytesIO
    with ZipFile(base/"rba_suppl_zip") as z:
        raw = pd.read_excel(BytesIO(z.read("Eviews_data.xlsx")), sheet_name="eviews",
                            usecols=["Dates", "r007"])
    match("CN_REPO7_M", raw.rename(columns={"Dates": "TIME_PERIOD", "r007": "OBS_VALUE"}), 100)
    log.notes["Native official series"] = (
        "BIS period-end CNY and JPY. Direct and inverted monthly-average sterling. "
        "BIS policy, OECD rates and RBA replication repo rates converted to bp.")
    segments = read(work/"history/macro_extra/cp_gov_segments.csv")
    return set(pd.PeriodIndex(segments["first"], freq="M"))


def inputs(work, cutoff, review):
    root = work/"history"
    current = pd.Period(cutoff.date(), freq="M")
    d, m, stamps = {}, {}, {}
    for k in set(DAILY) | {"FTSE", "DJT", "UK10Y"}:
        file = root/"daily/USH_DOW_D.csv" if k == "DOW" else work/"core/bars"/(k+".csv")
        if not file.is_file():
            file = work/"wide/bars"/(k+".csv")
        df = read(file)
        px = df.set_index(pd.DatetimeIndex(df.date)).close.dropna()
        valid = px.index.is_unique and px.index.is_monotonic_increasing and px.index[-1].date() <= cutoff.date()
        for clock in ("cut_utc", "available_utc"):
            if clock in df:
                known = pd.to_datetime(df[clock], utc=True, format="mixed")
                valid = valid and known.max() <= cutoff and pd.notna(known.iloc[-1])
        review.check("Daily timestamps", valid, k)
        d[k] = px
        monthly = px.groupby(px.index.to_period("M"))
        last = px.index.to_series().groupby(px.index.to_period("M")).max()
        sizes = monthly.size()
        allowed = []
        for period, close in last.items():
            horizon = min(period.end_time.date(), cutoff.date())
            lag = (horizon - close.date()).days
            if sizes.get(period, 0) < 10 and period.end_time.date() < cutoff.date():
                continue
            if lag > 7:
                if k != "SHCOMP" or lag > 14:
                    continue
                import exchange_calendars as xc
                xshg = xc.get_calendar("XSHG", start="1999-01-01")
                shared = xshg.sessions[xshg.sessions.to_period("M") == period]
                if len(shared) == 0 or shared[-1] != close:
                    continue
                review.metrics["shanghai"] += 1
            allowed.append(period)
        # The dates of monthly market points are actual traded sessions.
        m[k] = monthly.last().loc[allowed]
        stamps[k] = last.loc[allowed]
        review.check("Last traded month", len(m[k]) and m[k].index[-1] == current, k)

    def reference(file):
        raw = read(file)
        y = raw.set_index(pd.PeriodIndex(raw.date, freq="M")).close.dropna()
        assert y.index.is_unique and y.index.is_monotonic_increasing
        return y

    long = work/"raw/long"
    review.check("Shiller receipt", sha256((long/"data.csv").read_bytes()).hexdigest()
                 == json.loads((long/"receipt.json").read_text())["sha256"], "raw file")
    sh = read(long/"data.csv").set_index("Date")
    sh.index = pd.PeriodIndex(sh.index, freq="M")
    excluded=pd.Period(json.loads((root/"valuation_diagnostics.json").read_text())["excluded"],freq="M")
    last_available=max(sh.index[sh.SP500.gt(0)])
    sh = sh[(sh.index < min(current,excluded,last_available)) & sh.SP500.gt(0)]
    m.update(SHILLER=sh.SP500, LONG=sh["Long Interest Rate"]*100)
    for key, file in [("CAPE", "SHILLER_CAPE_M"), ("EARN", "SHILLER_E_M")]:
        m[key] = reference(root/"monthly"/(file+".csv"))
    for key in ("BOE_SHARES_M", "BOE_BANK_M", "BOE_CONSOL_M", "USH_RAIL_SHARES_M",
                "USH_RAIL_BONDS_M", "USH_CALL_M"):
        m[key] = reference(root/"monthly"/(key+".csv"))
    for key in ("CP_GOV", "GZ_SPREAD", "EBP", "RAIL_GOV"):
        m[key] = reference(root/"macro_extra"/(key+".csv"))
    meta = read(root/"boom_extra/metadata.csv")
    for row in meta.itertuples():
        if row.asset in KEYS:
            key = row.asset
            v = reference(root/"boom_extra"/(key+".csv"))
            review.check("Supplementary source counts", len(v) == row.n and unit(key) == row.unit
                         and str(v.index[0]) == row.first[:7] and str(v.index[-1]) == row.last[:7], key)
            m[key] = v
    m["USDGBP_M"] = m["GBPUSD_M"].pow(-1)
    british(work, m, review)
    for key, a, b in [("JP_CD_TBILL_M", "JP_CD3M_M", "JP_TBILL_M"),
                      ("US_CP_RAIL_M", "USH_CP_M", "US_RAIL_RAW_M"),
                      ("US_RAIL_GOV_M", "US_RAIL_RAW_M", "US_LONG_M")]:
        def leg(code):
            if code in m:
                return m[code]
            folder = "monthly" if code.startswith("USH") else "boom_extra"
            return reference(root/folder/(code+".csv"))
        value = (leg(a)-leg(b)).dropna()
        review.check("Native spread units", m[key].index.equals(value.index)
                     and equal(value.to_numpy(), m[key].to_numpy()), key)
    settings = read(work/"core/policy_extra.csv")
    s = settings.loc[settings.bank.eq("BoE")].sort_values("date")
    b = s.groupby(pd.PeriodIndex(s.date, freq="M")).rate.last()*100
    m["BANK"] = b.reindex(pd.period_range(b.index[0], current-1, freq="M"), method="ffill")

    def lagged(name):
        h = read(work/"core/macro"/(name+".csv"))
        known = pd.to_datetime(h.available_utc, utc=True, format="mixed") <= cutoff
        return h[known].set_index(pd.PeriodIndex(h.reference[known], freq="M")).value.dropna()*100

    m["EFFR"] = lagged("funds")
    m["CORP_YIELD"] = (lagged("nominal10")+m["GZ_SPREAD"]).dropna()
    m["CP_CORP"] = (h15_cp(work)-m["CORP_YIELD"]).dropna()
    for key in set(m) - set(stamps):
        x = m[key]
        review.check("Completed reference months", x.index[-1] < current and x.index.is_unique
                     and x.index.is_monotonic_increasing and np.isfinite(x).all(), key)
        stamps[key] = pd.Series(x.index.asfreq("D", "end").to_timestamp(), index=x.index)
    review.check("Market inventory", set(m) == KEYS, "coverage")
    review.notes["Last traded month"] = (
        f'{len(d)} series. {review.metrics["shanghai"]} long-holiday months separately verified against XSHG.')
    return d, m, stamps, meta


@dataclass
class Trace:
    key: str
    quotes: np.ndarray
    dates: pd.DatetimeIndex
    zero: int
    daily: bool = False

    @cached_property
    def values(self):
        v = self.quotes
        if unit(self.key) == "%":
            if v[self.zero] > 0:
                return (v/v[self.zero]-1)*100
            return (v-v[self.zero])*100/abs(v[self.zero])
        return v-v[self.zero]

    @cached_property
    def vol(self):
        k = max(0, self.zero-60) if self.daily else 0
        v = self.quotes[k:self.zero+1]
        changes = np.diff(v)
        if unit(self.key) == "%":
            changes *= 100/abs(v[:-1])
        x = stdev(changes.tolist())
        return x if self.daily or x > 1e-10 else np.nan

    def clock(self):
        if self.daily:
            return (self.dates-self.dates[self.zero]).days.to_numpy()*12/365.2425
        return np.arange(len(self.dates))-self.zero

    def dates3(self):
        return tuple(iso(self.dates[k]) for k in (0, self.zero, -1))

    def future(self, horizon):
        v = self.quotes[self.zero:self.zero+horizon+1]
        # Every valid earlier/later pair, including flat as a zero excursion.
        i, j = np.triu_indices(len(v))
        moves = (v[j]-v[i]).astype(float)
        if unit(self.key) == "%":
            moves *= 100/abs(v[i])
        from_start = moves[i == 0]
        return [from_start[-1], from_start[-1]/self.vol if self.vol > 0 else np.nan,
                min(from_start), max(from_start), min(moves), max(moves)]

    def verify(self, row, log, label):
        clock = "daily" if self.daily else "monthly"
        log.check(clock+" dates", (row.start, row.match, row.through) == self.dates3(), label)
        log.check(clock+" units", row.unit == unit(self.key) and row.frequency == clock, label)
        if self.daily:
            n, sd = row.pre_sessions, row.daily_sd
            log.check("Daily risk count", min(self.zero, 60) == row.sd_observations, label)
            fields = ("next", "sd", "trough", "peak", "drawdown", "runup")
        else:
            n, sd = row.pre_months, row.monthly_sd
            fields = ("next", "sd", "min", "max", "drawdown", "runup")
        log.check(clock+" lead and SD", n == self.zero and equal(sd, self.vol), label)
        for h in D if self.daily else M:
            suf = str(h)+clock[0]
            date = getattr(row, "end_"+suf)
            actual = np.array([getattr(row, f+"_"+suf) for f in fields])
            if h+self.zero >= len(self.quotes):
                log.check("Truncated continuations", pd.isna(date) and np.isnan(actual).all(), label)
                continue
            expected = np.asarray(self.future(h))
            err = np.nanmax(abs(actual-expected)/(1+abs(expected)))
            log.metrics["outcome_error"] = max(log.metrics["outcome_error"], err)
            log.check(clock+" horizons", iso(self.dates[self.zero+h]) == date, (label, h))
            log.check(clock+" forward and excursions", equal(expected, actual), (label, h))


def series_at(series, stamps, key, center, before, minimum, posts):
    """Contiguous native observations. Partial histories stop at available horizons."""
    x = series[key]
    lead = x.loc[center-before:center]
    if len(lead) < minimum + 1 or lead.index[-1] != center:
        return
    if lead.index[0].ordinal + len(lead)-1 != center.ordinal:
        return
    for horizon in posts:
        path = x.loc[lead.index[0]:center+horizon]
        if len(path) != len(lead)+horizon:
            continue
        dates = pd.DatetimeIndex(stamps[key].loc[path.index])
        return Trace(key, path.to_numpy(float), dates, len(lead)-1)


def current(series, stamps, key, before, minimum):
    return series_at(series, stamps, key, series[key].index[-1], before, minimum, [0])


def after_marker(dayseries, marker):
    if marker.frequency == "day":
        event = pd.Timestamp(marker.period)
        available = dayseries.index[dayseries.index > event]
        if len(available) and (available[0]-event).days <= 10:
            return dayseries.index.get_loc(available[0])
    else:
        limit = month(marker).end_time.normalize()
        available = dayseries.index[dayseries.index <= limit]
        if len(available) and (limit-available[-1]).days <= 10:
            return dayseries.index.get_loc(available[-1])
    return None


def session(daily, key, j, forward):
    series = daily[key]
    if j is None or j < 30 or j+forward >= len(series):
        return
    begin = max(j-120, 0)
    sample = series.iloc[begin:j+forward+1]
    if max(np.diff(sample.index.to_numpy(dtype="datetime64[D]")).astype(int)) > 14:
        return
    return Trace(key, sample.to_numpy(float), sample.index, j-begin, True)


class Book:
    def __init__(self, phase, stem, directory, log):
        source = (phase/("boom_"+stem+".html")).read_text()
        encoded = re.search(r'id="book">([^<]+)</script>', source)[1]
        if encoded.startswith("gzip:"):
            encoded = gzip.decompress(base64.b64decode(encoded[5:]))
        pages = json.loads(encoded)["pages"]
        self.label = stem
        self.filename = f"boom_{stem}.html"
        self.pages = {p["key"]: p for p in pages}
        self.lines = {(p["key"], i): line for p in pages for i, line in enumerate(p["lines"])}
        ix = read(phase/("boom_"+directory+"_map.csv"))
        self.log = log
        self.seen = set()
        log.check("Chart inventory", len(self.pages) == len(pages) and len(ix) == len(self.lines)
                  and not ix.duplicated(["chart", "rank"]).any()
                  and all(2 <= len(p["lines"]) <= 6 for p in pages), stem)
        for rec in ix.itertuples():
            item = self.lines[rec.chart, rec.rank]
            titles = self.pages[rec.chart]
            log.check("Chart directory", rec.label == item["label"]
                      and rec.role == ("historical" if rec.rank else "current")
                      and rec.figure == self.filename+"#"+rec.chart
                      and (rec.start, rec.match, rec.through) == (item["start"], item["end"], item["through"])
                      and (rec.title, rec.category, rec.clock) ==
                      (titles["title"], titles["category"], titles["clock"]), rec.figure)
        log.metrics["pages"] += len(pages)

    def inspect(self, chart, slot, path, *, scale=False, note=None, label=None):
        log = self.log
        pair = (chart, slot)
        if pair in self.seen:
            return
        self.seen.add(pair)
        line = self.lines[pair]
        edge = line["start"], line["end"], line["through"]
        log.check("Chart dates and role", path.dates3() == edge and path.zero == line["zero"]
                  and (slot == 0) == (len(line["y"]) == path.zero + 1), pair)
        z = path.values/path.vol if scale else path.values
        valid = len(z) == len(line["y"]) == len(line["x"])
        if valid:
            y_gap = max(abs(np.asarray(line["y"])-z))
            x_gap = max(abs(np.asarray(line["x"])-path.clock()))
            log.metrics["chart_err"] = max(log.metrics["chart_err"], x_gap, y_gap)
            valid = max(x_gap, y_gap) <= 5.000001e-6 and line["y"][path.zero] == 0
        log.check("Chart coordinates", valid, pair)
        log.metrics["points"] += len(z)
        if note is not None:
            log.check("Chart marker description", note in line["note"], pair)
        if label is not None:
            log.check("Chart label", line["label"] == label, pair)

    def done(self):
        self.log.check("All plotted lines reviewed", self.seen == set(self.lines), self.label)


def event_rows(phase, marker_table, m, stamps, cutoff, log):
    result = read(phase/"boom_outcomes.csv")
    gaps = read(phase/"boom_gaps.csv")
    book = Book(phase, "paths", "chart", log)
    records = {(row.marker_id, row.asset): row for row in result.itertuples()}
    failures = {(row.marker_id, row.series): row for row in gaps.itertuples()}
    expected = {(r.marker_id, s) for r in marker_table.itertuples()
                for s in BASKETS[r.episode_id].split()}
    log.check("Marker market grid", not (set(records) & set(failures))
              and set(records) | set(failures) == expected and len(result)+len(gaps) == len(expected),
              "all marker pairs")
    log.notes["Marker market grid"] = f"{len(expected)} requests, {len(records)} populated, {len(gaps)} gaps."
    primary = {}
    clock_links = {}
    for r in marker_table.itertuples():
        date = month(r)
        keys = BASKETS[r.episode_id].split()
        for key in keys:
            pair = r.marker_id, key
            present = CURRENT.get(key, key)
            live = current(m, stamps, present, 24, 6)
            old = series_at(m, stamps, key, date, 24, 2, (36, 24, 12, 6))
            reason = None
            if live is None or m[present].index[-1] < pd.Period(cutoff.date(), freq="M")-4:
                reason = "no contemporary comparator"
            elif date not in m[key].index:
                reason = "no measurement in marker month"
            elif old is None:
                reason = "no contiguous lead-in or six-month continuation"
            elif old.dates[-1].to_period("M") >= live.dates[0].to_period("M"):
                reason = "touches current history"
            if reason:
                log.check("Gap explanations", pair in failures and failures[pair].reason == reason
                          and failures[pair].period == r.period, pair)
                continue
            log.check("Monthly availability", pair in records, pair)
            if pair not in records:
                continue
            row = records[pair]
            log.check("Marker precision and role", (row.precision, row.role, row.period, row.marker,
                      row.episode_id, row.marker_month) == (r.frequency, r.role, r.period, r.marker,
                      r.episode_id, str(date)) and (row.category == "Equity") == (key == keys[0]), pair)
            log.check("Current comparator", row.current_asset == present and unit(key) == unit(present)
                      and (row.current_start, row.current_end) == live.dates3()[:2], pair)
            log.check("Historical separation", old.dates[-1] < live.dates[0], pair)
            old.verify(row, log, pair)
            log.check("Monthly link", row.figure == book.filename+"#"+row.chart, pair)
            book.inspect(row.chart, 0, live, label="Current")
            book.inspect(row.chart, row.slot, old, note=r.period+" · "+r.marker)
            clock_links[pair] = (row, old)
            if r.role == "main" and key == keys[0]:
                primary[r.episode_id] = row, old
    same = [primary[k] for k in ("US_POWER_AUTO", "US_RADIO")]
    log.check("Shared Dow window", same[0][0].marker_id != same[1][0].marker_id
              and same[0][1].dates.equals(same[1][1].dates)
              and equal(same[0][1].values, same[1][1].values), "Dow")
    live = current(m, stamps, "SPX", 24, 24)
    for k, key in enumerate(RANGES):
        title = "cross-"+str(k//4+1)
        book.inspect(title, 0, live)
        book.inspect(title, k%4+1, primary[key][1])
    book.done()
    log.notes["Shared Dow window"] = "The two corporate stories use one shared main Dow path."
    return primary, clock_links


def daily_rows(phase, markers, daily, clock_links, log):
    book = Book(phase, "sessions", "daily", log)
    table = read(phase/"boom_daily.csv")
    actual = {(r.marker_id, r.market): r for r in table.itertuples()}
    expected = set()
    for marker in markers.itertuples():
        for key in BASKETS[marker.episode_id].split():
            pair = marker.marker_id, key
            if key not in DAILY or pair not in clock_links:
                continue
            live = session(daily, key, len(daily[key])-1, 0)
            i = after_marker(daily[key], marker)
            history = session(daily, key, i, 60)
            if live is None or history is None or history.dates[-1] >= live.dates[0]:
                continue
            expected.add(pair)
            if pair not in actual:
                continue
            row = actual[pair]
            log.check("Session event date", iso(history.dates[history.zero]) == row.match
                      and row.period == marker.period and row.precision == marker.frequency
                      and row.marker == marker.marker and row.role == marker.role, pair)
            log.check("Session chart link", row.figure == book.filename+"#"+row.chart, pair)
            log.check("Session separation", history.dates[-1] < live.dates[0], pair)
            history.verify(row, log, pair)
            book.inspect(row.chart, 0, live, label="Current")
            book.inspect(row.chart, row.slot, history, note=row.period+" · "+row.marker)
    log.check("Session coverage", set(actual) == expected and len(table) == len(expected), "pairs")
    log.notes["Session event date"] = (f"{table.precision.eq('day').sum()} first strictly later closes. "
                                      f"{table.precision.ne('day').sum()} end-of-period observations.")
    book.done()

def normalized_rmse(near, reference):
    # Use only thirteen observations ending at the candidate month.
    a = near.quotes[:13]
    b = reference.quotes[:13]
    path_a = (a/a[-1]-1)*100/near.vol
    path_b = (b/b[-1]-1)*100/reference.vol
    return np.linalg.norm(path_a-path_b)/np.sqrt(13)


def stage_rows(phase, primary, m, stamps, log):
    book = Book(phase, "stage", "stage", log)
    ref = current(m, stamps, "SPX", 12, 12)
    previous = read(phase/"boom_stage_search.csv")
    results = read(phase/"boom_stage.csv")
    detail = read(phase/"boom_stage_outcomes.csv")
    other = {(r.episode_id, r.asset): r for r in detail.itertuples()}
    selected = {r.episode_id: r for r in results.itertuples()}
    log.check("Stage windows", set(previous.episode_id) == set(selected) == set(RANGES)
              and len(results) == len(RANGES), "stage")
    expected = set()
    positions = []
    for key, span in RANGES.items():
        sector = BASKETS[key].split()[0]
        main, _ = primary[key]
        target = pd.Period(main.marker_month, freq="M")
        ledger = previous[previous.episode_id == key]
        candidates = pd.period_range(f"{span[0]}-01", f"{span[1]}-12", freq="M")
        log.check("Every stage month", list(ledger.month) == list(candidates.astype(str))
                  and ledger.market.eq(sector).all(), key)
        pool = {}
        for row in ledger.itertuples():
            y = pd.Period(row.month, freq="M")
            test = series_at(m, stamps, sector, y, 12, 12, [36])
            if not test or not np.isfinite(test.vol):
                log.check("Missing stage windows", pd.isna(row.distance), (key, row.month))
                continue
            rms = normalized_rmse(test, ref)
            log.check("Stage distance", equal(rms, row.distance, 1.e-10), (key, row.month))
            pool[y] = rms
            log.metrics["stage_err"] = max(log.metrics["stage_err"], abs(rms-row.distance))
        winner = min(pool, key=lambda y: (pool[y], y))
        rec = selected[key]
        closest = series_at(m, stamps, sector, winner, 12, 12, [36])
        marker = series_at(m, stamps, sector, target, 12, 12, [36])
        marker_score = normalized_rmse(marker, ref)
        in_span = target in candidates
        log.check("Nearest eligible month", (rec.start_year, rec.end_year) == span
                  and rec.closest == str(winner) and rec.market == rec.asset == sector
                  and rec.eligible == len(pool) and rec.current == "SPX"
                  and equal(rec.distance, pool[winner], 1.e-10), key)
        log.check("Documented marker comparison", rec.marker == str(target)
                  and rec.months_from_marker == winner.ordinal-target.ordinal
                  and rec.marker_in_search == in_span and equal(marker_score, rec.marker_distance, 1.e-10)
                  and rec.figure == book.filename+"#"+key, key)
        ranks = sorted(pool, key=lambda d: (pool[d], d))
        if target in ranks:
            positions.append(f"{key} {ranks.index(target)+1}/{len(pool)}")
        else:
            positions.append(f"{key} outside")
        closest.verify(rec, log, key)
        book.inspect(key, 0, ref, scale=True, label="Current")
        book.inspect(key, 1, closest, scale=True, label="Closest")
        if winner != target:
            book.inspect(key, 2, marker, scale=True, label="Marker")
        for market in BASKETS[key].split():
            present = CURRENT.get(market, market)
            live = current(m, stamps, present, 12, 12)
            trace = series_at(m, stamps, market, winner, 12, 2, (36, 24, 12, 6))
            if live is None or trace is None:
                continue
            if live.dates[-1].to_period("M") < ref.dates[-1].to_period("M")-4:
                continue
            if trace.dates[-1].to_period("M") >= live.dates[0].to_period("M"):
                continue
            pair = key, market
            expected.add(pair)
            if pair not in other:
                continue
            item = other[pair]
            chart = key+"-"+market
            log.check("Same selected month", item.month == str(winner)
                      and item.selection == sector and item.current_asset == present
                      and item.figure == book.filename+"#"+chart
                      and unit(present) == unit(market), pair)
            trace.verify(item, log, pair)
            book.inspect(chart, 0, live, label="Current")
            book.inspect(chart, 1, trace, label="Closest")
    log.notes["Stage distance"] = (f'{previous.distance.notna().sum()} eligible of {len(previous):,} months '
                                   f'across {len(RANGES)} distinct windows. Largest absolute gap '
                                   f'{log.metrics["stage_err"]:.3g}.')
    log.notes["Documented marker comparison"] = (
        "Marker rank by path distance, 1 closest. " + ", ".join(positions)+".")
    log.check("Stage market coverage", len(detail) == len(expected) and set(other) == expected, "stage pairs")
    log.notes["Stage market coverage"] = (f"{len(detail)} synchronized comparisons, "
                                           f"{detail.pre_months.lt(12).sum()} with abbreviated leads.")
    book.done()
    return selected


def rounded(cells, values, u="%"):
    if len(cells) != len(values):
        return False
    for s, v in zip(cells, values):
        if pd.isna(v):
            if s != "—":
                return False
            continue
        if not s.endswith(u):
            return False
        displayed = float(s[:-len(u)].replace("−", "-"))
        allowance = .05 if u == "bp" else .005
        if abs(v-displayed) > allowance+1.e-8:
            return False
    return True


def check_report(phase, primary, selected, log):
    """Reconcile the numerical parts of the comparison tables, including units."""
    source = (phase/"boom_paths.md").read_text()
    links = {s for s in re.findall(r"\]\(([^)]+)\)", source)
             if not s.startswith(("http", "#"))}
    for link in links:
        file = phase/link.split("#")[0]
        log.check("Report file targets", file.is_file(), link)
    daily = read(phase/"boom_daily.csv")
    monthly = read(phase/"boom_outcomes.csv")
    main_daily = {r.figure: r for r in daily.itertuples() if r.role == "main"
                  and (r.category == "Equity" or r.market == "SPX") and r.episode_id != "US_RADIO"}
    main_monthly = {r.figure: r for r in monthly.itertuples() if r.role == "main"}
    seen = set()
    for line in source.splitlines():
        if not line.startswith("|"):
            continue
        cols = line.strip("|").split("|")
        urls = re.findall(r"\]\(([^)]+)\)", line)
        if not urls:
            continue
        href = urls[-1]
        if href.startswith("boom_charts/stage_"):
            k = href.split("stage_")[-1].split(".png")[0]
            s = selected[k]
            h = primary[k][0]
            ok = cols[1:3] == [s.marker, s.closest] and int(cols[3]) == s.months_from_marker
            ok = ok and int(cols[4]) == s.eligible and rounded(cols[5:], [s.next_1m, s.next_12m, h.next_12m])
        elif href.startswith("boom_charts/"):
            key = Path(href).stem
            h = primary[key][0]
            ok = cols[2] == h.match and rounded(cols[3:], [getattr(h, f"next_{z}m") for z in M]+[h.min_12m])
        elif href.startswith("boom_sessions.html#"):
            row = main_daily[href]
            ok = (cols[2] == row.match and rounded(cols[3:], [getattr(row, f"next_{z}d") for z in D]
                                                 +[row.trough_60d]))
        elif href.startswith("boom_paths.html#"):
            row = main_monthly[href]
            ok = cols[1] == row.category and cols[-1] == row.current_market
            ok = ok and rounded(cols[2:-1], [getattr(row, f"next_{z}m") for z in (1, 3, 6, 12, 36)], row.unit)
        else:
            continue
        log.check("Reported tables", ok and href not in seen, href)
        seen.add(href)
    expected = set(main_daily) | set(main_monthly)
    expected.update(f"boom_charts/stage_{key}.png" for key in selected)
    expected.update(f"boom_charts/{key}.png" for key in primary)
    log.check("Report coverage", seen == expected, "comparison tables")
    main = np.array([primary[k][0].next_12m for k in selected])
    near = np.array([selected[k].next_12m for k in selected])
    flips = int(np.sum((main > 0) != (near > 0)))
    observed = re.findall(r"(\d+) of (\d+) higher, median ([+−\-\d.]+%)", source)
    numbers = [main, near]
    log.check("Reported equity counts", len(observed) >= 2 and all(
        int(n) == (v > 0).sum() and int(count) == len(v) and rounded([shown], [np.median(v)])
        for (n, count, shown), v in zip(observed, numbers))
        and f"sign changes in {flips} of {len(near)}" in source, "opening paragraph")
    images = {p.stem for p in (phase/"boom_charts").glob("*.png")}
    expected = set(primary) | {"cross-1", "cross-2"} | {"stage_"+k for k in selected}
    expected.update(r.episode_id+"_daily" for r in daily.itertuples()
                    if r.role == "main" and r.category == "Equity")
    log.check("PNG inventory", images == expected, "covers")
    log.notes["PNG inventory"] = f"{len(images)} cover images. Numerical comparison uses all HTML coordinates."


def run(work: Path, phase: Path) -> bool:
    work, phase = Path(work), Path(phase)
    cutoff = pd.Timestamp((work/"core/as_of.txt").read_text().strip())
    log = Review()
    anchors = read(phase/"boom_anchors.csv")
    log.check("Marker inventory", set(anchors.episode_id) == set(BASKETS)
              and anchors.marker_id.is_unique and anchors.url.str.match(r"^https?://[^/]+/").all()
              and anchors.source_id.notna().all() and anchors.locator.notna().all()
              and anchors.role.isin(["main", "secondary", "context"]).all()
              and anchors.role.eq("main").groupby(anchors.episode_id).sum().eq(1).all(),
              "source register")
    log.notes["Marker inventory"] = (f"{len(anchors)} dated markers, {len(BASKETS)} narratives. "
                                      "Dates and precision verified against the supplied source register.")
    daily, monthly, stamps, meta = inputs(work, cutoff, log)
    transitions = check_sources(work, cutoff, monthly, log)
    supplied = read(phase/"boom_inputs.csv")
    log.check("Supplementary source register", supplied.equals(meta), "published metadata")
    primary, rows = event_rows(phase, anchors, monthly, stamps, cutoff, log)
    shock = pd.Period(primary["US_POWER_AUTO"][0].marker_month, freq="M")
    log.check("Paper tenor change", {shock+1, shock+4} <= transitions, "government leg")
    log.notes["Paper tenor change"] = (
        f"Government instrument changes from {shock+1} through {shock+3}. "
        "The two corporate clocks share these observations.")
    daily_rows(phase, anchors, daily, rows, log)
    winners = stage_rows(phase, primary, monthly, stamps, log)
    check_report(phase, primary, winners, log)
    log.notes.update({
        "Chart inventory": f'{log.metrics["pages"]} pages across the three chart books.',
        "Chart coordinates": f'{log.metrics["points"]:,} ordinates and time offsets. Maximum error {log.metrics["chart_err"]:.4g}.',
        "monthly forward and excursions": (f'{log.n["monthly forward and excursions"]:,} monthly and '
                                          f'{log.n["daily forward and excursions"]:,} daily horizons. '
                                          f'Worst error / (1 + |value|) {log.metrics["outcome_error"]:.3g}.'),
        "monthly lead and SD": "Single-month sample SD. Full available lead at the marker and twelve changes for price selection.",
        "daily lead and SD": "Sample SD using the latest sixty changes, or the entire available shorter prefix.",
        "Reported equity counts": f"One-year counts and medians across {len(winners)} distinct equity clocks."
    })
    return log.write(work/"boom_checks.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
