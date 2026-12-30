"""A3. One opening of the fixed US comparisons and three geographic pools.

The joint holdout driver creates WORK/holdout.lock and calls main(lock).
Input builders retain the checks and clocks of each public source. Only
counts, probabilities, lags and uncertainty leave the private workspace.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from types import FunctionType

import numpy as np
import pandas as pd

import calendars as cal
from inference import pooled, uncertainty, weights
from primary import Sample, evaluate, standard, summary
from protocol import HERE, SPEC, WORK, digest, git, verify

# calendars places the pinned C08 snapshot on sys.path.
import fx_data
import leads as detector
import macro_data


EARLY = (pd.Timestamp("1953-04-01"), pd.Timestamp("1976-05-31"))
SPLIT = pd.Timestamp("1990-01-01")
COUNTRIES = {"L1": ("DEU", "JPN", "GBR", "KOR", "CHN", "TWN"),
             "L2": ("DEU", "JPN", "GBR", "CAN", "AUS"),
             "L3": ("JPN", "DEU", "GBR", "CAN", "AUS")}
COUNT = ("n_calendar", "n_reports_ok", "n_events", "n_episodes", "n_raw_hits",
         "n_raw_distinct_releases", "n_distinct_releases")


def source(name, series):
    x = pd.read_csv(cal.CACHE / (name + ".csv"), parse_dates=["date", "available"],
                    float_precision="round_trip")
    x = x.loc[x.series == series].copy()
    if (x.empty or not x.date.is_unique or not x.date.is_monotonic_increasing
            or not x.date.dt.is_month_end.all() or not np.isfinite(x.value).all()
            or not x.eligible.isin([0, 1]).all() or not x.available.between(x.date, cal.CUT).all()):
        raise ValueError("Incomplete input or invalid publication clock for " + series)
    return x.assign(vintage=np.where(x.eligible.eq(1), "first", "revised"))


def monthly(x, iso, series, strict=False):
    spec = pd.Series(dict(series=series, economy=iso, freq="M", transform="level", orientation=1))
    ledger = detector.monthly(x, spec)
    if ledger is None:
        raise ValueError("Missing source for " + series)
    return ledger[ledger.eligible if strict else ledger.usable].sort_values("available")


def curve(iso):
    key = "T10Y1YM" if iso == "USA" else "curve_" + iso
    value = cal.market("yields")[key]
    dates = pd.to_datetime(cal.market("yields_available")[key])
    if not value.isna().equals(dates.isna()):
        raise ValueError("Mismatched curve clock for " + key)
    x = pd.DataFrame(dict(value=value, available=dates)).dropna().reset_index()
    floor = x.date + pd.offsets.MonthEnd(0) + 7 * cal.DAY
    if not x.available.ge(floor).all():
        raise ValueError("Premature publication for " + key)
    if iso == "USA":
        if not x.available.eq(floor).all():
            raise ValueError("Wrong H.15 lag")
        x = x[x.date.ge(EARLY[0]) & x.available.le(EARLY[1])]
    return monthly(x.assign(vintage="revised", eligible=0), iso, key)


def quarterly(x):
    """Same signed MA3 test on actual quarters, with the 125-day release ceiling."""
    if not x.date.dt.is_quarter_end.all():
        raise ValueError("Expected quarter ends")
    q = x.set_index(x.date.dt.to_period("Q"))
    q = q.reindex(pd.period_range(q.index.min(), q.index.max(), freq="Q"))
    sm = q.value.rolling(3).mean().round(10)
    flank = pd.concat([sm.shift(i) for i in (0, 1, 3, 4)], axis=1)
    up = sm.shift(2) < flank.min(axis=1, skipna=False)
    down = sm.shift(2) > flank.max(axis=1, skipna=False)
    q["direction"] = up.astype(int) - down.astype(int)
    q["available"] = detector.rolling_release(q.available, 7)
    keep = (sm.rolling(5).count().eq(5) & q.available.le(q.date + 125 * cal.DAY)
            & q.available.le(cal.CUT))
    return q[keep].drop_duplicates("available", keep="last").sort_values("available")


def reports(x, lead):
    pub = pd.DatetimeIndex(x.available)
    return pub, pub[x.direction.eq(SPEC[lead][-1])]


def alfred(strict, ip):
    """The source builder pairs numerator and denominator inside each first issue."""
    if not ip.eligible.eq(1).all() or not ip.available.is_monotonic_increasing:
        raise ValueError("Unverified first issues")
    if strict.lead not in ("L1", "L3"):
        raise ValueError("IP first issues apply only to L1 and L3")
    if strict.lead == "L3":
        pub, sign = reports(monthly(ip, "USA", "IP_ALFRED", strict=True), "L3")
        return replace(strict, name="alfred", releases=pub, turns=sign)
    # L1 retains the C08 seven-print eligible ISM ledger, including neutral reports.
    rows, support = macro_data.turns(ip.assign(series="IP_USA", economy="USA", freq="M",
                                               source="ALFRED", clock="G.17 release week"))
    if rows.empty:
        rows = support.iloc[:0].assign(event="trough")
    frame = rows[rows.event.eq("trough") & rows.eligible.eq(1)]
    candidates = pd.DatetimeIndex(support.date[support.eligible.eq(1)])
    return replace(strict, name="alfred", frame=frame, dates=candidates)


def us_samples():
    ip = source("usmacro", "IP_ALFRED")
    for lead, (series, _, _, target, *_) in SPEC.items():
        strict = standard(lead, "strict", strict=True)
        yield strict, series, target, "C08 eligible releases, events and support"
        if lead == "L2":
            pub, sign = reports(curve("USA"), lead)
            early = standard(lead, "early", start=EARLY[0], end=EARLY[1])
            yield (replace(early, releases=pub, turns=sign), "T10Y1YM", target,
                   "Fed H.15 10y less 1y. C08 SPX calendar includes predecessor history")
            continue
        yield (alfred(strict, ip), series if lead == "L1" else "IP_ALFRED",
               "IP_ALFRED" if lead == "L1" else target,
               "Same-issue IP YoY. L1 redates troughs so this is a different event calendar"
               if lead == "L1" else "Same-issue IP YoY on the unchanged strict DXY calendar")
        for name, start, end in (("pre1990", cal.START, SPLIT - cal.DAY), ("1990plus", SPLIT, cal.CUT)):
            yield standard(lead, name, start=start, end=end), series, target, "C08 all, split by event date"


def peaks(neer, symbol):
    """Give the original C08 support reader a private binding, bypassing its FX cache."""
    closes = neer[symbol].dropna()
    if closes.empty:
        raise ValueError("Missing BIS series for " + symbol)
    events = fx_data.make_calendar(closes)
    fx_data.check_turns(closes, events)
    frame = pd.DataFrame(events, columns=["event", "date", "known"])
    frame["date"], frame["known"] = pd.to_datetime(frame.date), pd.to_datetime(frame.known)
    fn = cal.panel.fx_support.__wrapped__
    support = FunctionType(fn.__code__, dict(fn.__globals__, wide=lambda _: neer))
    return support(symbol)[0], frame[frame.event == "peak"]


def country_samples(lead):
    for iso in COUNTRIES[lead]:
        if lead == "L3":
            symbol = "EMU" if iso == "DEU" else iso
            target = "NEER_" + symbol
            dates, events = peaks(cal.market("neer"), symbol)
            series = "IP_" + iso
            if iso == "AUS":
                empty = pd.DatetimeIndex([])
                main = Sample("country", iso, lead, dates, events, empty, empty)
                yield main, series, target, "No monthly IP. Zero coverage in the main pool"
                pub, sign = reports(quarterly(source("oecd", series)), lead)
                yield (replace(main, name="quarterly", minimum=2, releases=pub, turns=sign),
                       series, target, "Quarterly IP, 125-day ceiling and two assessments. Excluded from monthly pool")
                continue
            tape = cal.leads()[series]
            note = "BIS broad nominal, appreciation positive"
            if iso == "DEU":
                note += ". Euro area basket, German IP and phase"
        else:
            if lead == "L1":
                target = "IP_" + iso
                key = (iso, "macro", target, "trough")
                if iso == "TWN":
                    series = "PMI_TWN"
                    tape = cal.leads()[series]
                    note = "Reuses the C08 Taiwan PMI and IP pair"
                else:
                    series = "BCI_" + iso
                    bci = source("bci", series)
                    if not bci.available.eq((bci.date.dt.to_period("M") + 4).dt.start_time).all():
                        raise ValueError("Wrong BCICP allowance")
                    tape = monthly(bci, iso, series)
                    note = "OECD BCICP revised. Three full months then day one"
            else:
                series = "curve_" + iso
                target = cal.panel.LOCAL[iso][1]
                key = (iso, "equity10", target, "stabilisation")
                tape = curve(iso)
                note = "Domestic government 10y less 2y. Later of month end +7 and publisher floor"
            dates, events = cal.support(key)[0], cal.event_frame(key)
        yield Sample("country", iso, lead, dates, events, *reports(tape, lead)), series, target, note


def inference_fields(test, episodes, common):
    ids = cal.blocks(episodes.event)
    se, t, _, lo, hi = uncertainty(test, ids, common)
    return dict(n_time_blocks=len(np.unique(ids)), se_pp=100*se, t=t,
                lo90_pp=100*lo, hi90_pp=100*hi)


def pool(lead, parts, common):
    """Pool country-qualified releases. Coincident events share a bootstrap block."""
    rows, tests, frames = zip(*parts, strict=True)
    ep = pd.concat(frames, ignore_index=True)
    test = pooled(tests)
    totals = {k: sum(r[k] for r in rows) for k in COUNT}
    lo, mid, hi = summary(ep.days.dropna())
    assert len(ep) == totals["n_episodes"] == len(test.actual)
    assert totals["n_distinct_releases"] == test.actual.sum()
    return dict(lead=lead, sample="pooled", economy="POOL", **totals, **test.properties(),
                lead_p25_days=lo, lead_median_days=mid, lead_p75_days=hi,
                **inference_fields(test, ep, common), label_test=lead in ("L1", "L3"),
                countries=len(rows), covered_countries=sum(r["n_episodes"] > 0 for r in rows),
                note="Equal episode weights, within-country controls, common 270-day blocks")


def score(sample, series, target, note, common):
    row, test, ep = evaluate(sample)
    row.update(series=series, target=target, label_test=sample.name == "early", note=note)
    if sample.name in ("country", "quarterly"):
        # Countries are context. Only the prespecified pools have geographic tests.
        del row["placebo_p"], row["mc_p"]
    else:
        row.update(inference_fields(test, ep, common))
    return row, test, ep


def _tables():
    common = weights("A3")
    us = pd.DataFrame([score(*item, common)[0] for item in us_samples()])
    original = pd.read_csv(HERE / "primary.csv").set_index("lead")
    for field in ("n_calendar", "n_events", "n_episodes"):
        us["c08_all_" + field] = us.lead.map(original[field])
    cross = []
    for lead in COUNTRIES:
        parts = []
        for item in country_samples(lead):
            result = score(*item, common)
            cross.append(result[0])
            if item[0].name == "country":
                parts.append(result)
        cross.append(pool(lead, parts, common))
    return us, pd.DataFrame(cross)


def check_opening(lock):
    if not __debug__ or Path(lock).resolve() != (WORK / "holdout.lock").resolve():
        raise ValueError("Require the joint holdout lock and enabled assertions")
    proof = json.loads(Path(lock).read_text())
    shortlist = digest(HERE / "shortlist.csv")
    if (proof["shortlist_sha256"] != shortlist or
            (HERE / "shortlist.sha256").read_text().split()[0] != shortlist):
        raise ValueError("Shortlist digest mismatch")
    for name, required in (("primary", {"primary.csv", "null_top3.csv"}),
                           ("shortlist", {"shortlist.csv"})):
        receipt = json.loads((HERE / (name + "_receipt.json")).read_text())
        if not required <= receipt["sha256"].keys() or pd.Timestamp(receipt["utc"]) > pd.Timestamp(proof["utc"]):
            raise ValueError("Invalid receipt for " + name)
        for path, expected in receipt["sha256"].items():
            body = git("show", receipt["commit"] + ":research/c09/" + path)
            if digest(HERE / path) != expected or sha256(body).hexdigest() != expected:
                raise ValueError("Changed receipt member " + path)
    if sha256(git("show", proof["commit"] + ":research/c09/shortlist.csv")).hexdigest() != shortlist:
        raise ValueError("Shortlist differs from opening revision")
    verify()


def main(lock):
    targets = [HERE / name for name in ("untouched.csv", "crosscountry.csv")]
    if any(path.exists() for path in targets):
        raise FileExistsError("A3 was already opened")
    check_opening(lock)
    # Reserve this opening before constructing any transfer sample.
    with targets[0].open("x") as us, targets[1].open("x") as cross:
        a, b = _tables()
        a.to_csv(us, index=False, float_format="%.15g")
        b.to_csv(cross, index=False, float_format="%.15g")
    return a, b
