"""Single-date SPX histories and fifth-close comparisons for the weekly atlas.

The weekly job takes completed public closes. The historical tab reads a small
snapshot packaged here. To reconstruct it from the released C04 phase 5 files
run python -m analogs.summary --archive PATH_TO_PHASE5. The offline brief
supplies the scaled overlays. clock.json supplies NYSE dates and the scale,
daily_cases.csv supplies the BOTH medians and early_conditions.csv the
fifth-close comparisons. Archive generation has no place in the weekly job.
"""
from __future__ import annotations

import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar


def _iso(day):
    return day.date().isoformat()


def _median(values):
    return round(float(np.median(values)), 5) if len(values) else None


def _choose(x, sd, five, twenty, h):
    """Apply all loss tests before spacing. Reserve 60 later and 61 current closes."""
    n = len(x)
    runs = np.cumsum(np.r_[0, np.diff(x.index.values.astype("datetime64[D]").astype(int)) > 14])
    falling = max(five[-1], twenty[-1]) < 0
    if falling:
        with np.errstate(invalid="ignore", divide="ignore"):
            ok = (sd > 0) & (five <= five[-1]) & (twenty <= twenty[-1])
            ok &= (five / sd <= five[-1] / sd[-1]) & (twenty / sd <= twenty[-1] / sd[-1])
        prev, keep = -60, []
        for i in np.flatnonzero(ok[:max(0, n-121)]):
            # An unusable risk or continuation window cannot reserve a slot.
            if i >= prev+60 and runs[i-60] == runs[i+max(h, 20)]:
                keep.append(i)
                prev = i
        if keep:
            return keep, "BOTH", ("Both 5- and 20-session losses were at least as large in percent "
                                  "and volatility units. First eligible dates at least 60 sessions apart.")
    # Only the SPX120 leg of the research reference set is available here.
    reason = "No joint matches." if falling else "At least one trailing window was flat or up."
    note = reason + " Using up to five 120-session SPX volatility matches, one reference lens."
    keep = []
    if n > 301 and runs[-121] == runs[-1]:
        idx = np.arange(120, n-181)
        idx = idx[(runs[idx-120] == runs[idx+60]) & (sd[idx] > 0)]
        a = x.to_numpy()
        def shape(k):
            return (a[k[:, None] + np.arange(-120, 0)] / a[k, None] - 1) / sd[k, None]
        distance = np.sum((shape(idx) - shape(np.array([n-1])))**2, axis=1)
        for i in idx[np.argsort(distance, kind="stable")]:
            if all(abs(i-j) >= 60 for j in keep):
                keep.append(i)
                if len(keep) == 5:
                    break
    return keep, "SPX120", note


def _tells(series, x, idx, left, final):
    """Report only subsequent SPX changes, with a separate denominator for each comparison."""
    rows = []
    def add(label, yes, valid=True, note=""):
        a, b = left[valid & yes], left[valid & ~yes]
        rows.append(dict(label=label, yes_n=len(a), no_n=len(b), yes=_median(a), no=_median(b),
                         up_yes=int((valid & yes & (final>=0)).sum()), up_n=int((valid & (final>=0)).sum()),
                         down_yes=int((valid & yes & (final<0)).sum()), down_n=int((valid & (final<0)).sum()),
                         note=note if len(a)+len(b) else "No eligible observations. "+note))

    def move(asset, base=None):
        # Anchor on US dates. Each leg needs a recent close and a fresh print by day five.
        a = series.get(asset, pd.Series(dtype=float))
        if base:
            a = a / series.get(base, pd.Series(dtype=float))
        funding = asset == "PAPER_BILL"
        a = a[np.isfinite(a) & (funding | (a > 0))]
        if a.empty:
            return np.full(len(idx), np.nan)
        ref = a.index.values.astype("datetime64[D]")
        dates = x.index.values.astype("datetime64[D]")
        known = ref
        if funding:
            # H.15 paper and bill observations are indexed by reference date.
            holidays = USFederalHolidayCalendar().holidays(a.index[0]-pd.Timedelta(days=15),
                                                          a.index[-1]+pd.Timedelta(days=15))
            known = np.busday_offset(ref, 1, roll="backward", holidays=holidays.values.astype("datetime64[D]"))
        aligned = np.searchsorted(known, dates, side="right") - 1
        aligned[dates-ref[aligned] > np.timedelta64(7 if funding else 3, "D")] = -1
        i, j = aligned[idx], aligned[idx+5]
        v = a.to_numpy()
        change = v[j]-v[i] if funding else v[j]/v[i]-1
        return np.where((i >= 0) & (j > i), change, np.nan)

    price = x.to_numpy()
    week = price[idx[:, None]+np.arange(1, 6)]
    floor = price[idx[:, None]+np.arange(-4, 1)].min(axis=1)
    add("SPX above its five-close mean", week[:, -1] > week.mean(axis=1))
    add("Prior five-close low held", week.min(axis=1) >= floor)
    gap = move("PAPER_BILL")
    detail = ("H.15, next federal business day, at most seven days old." if np.isfinite(gap).any() else
              "A wider gap can reflect funding pressure or scarce bills.")
    add("AA financial paper–bill gap narrows", gap < 0, np.isfinite(gap), detail)
    usd, carry = move("DXY"), move("AUDJPY")
    add("DXY lower", usd < 0, np.isfinite(usd))
    add("DXY down and AUDJPY up", (usd < 0) & (carry > 0), np.isfinite(usd) & np.isfinite(carry),
        "FX closes can follow the SPX close.")
    if {"BKX", "SOX"} <= series.keys():
        banks, chips = move("BKX", "SPX"), move("SOX", "SPX")
        add("Banks and semis beat SPX", (banks > 0) & (chips > 0), np.isfinite(banks) & np.isfinite(chips))
    if {"HYG", "LQD"} <= series.keys():
        credit = move("HYG", "LQD")
        add("HYG beats LQD", credit > 0, np.isfinite(credit), "ETF price ratio includes duration exposure.")
    return rows


def _rolling(series, now):
    """Use completed session dates. A timezone-aware cutoff is an instant, a naive date is inclusive."""
    now = pd.Timestamp(now)
    day = now.tz_convert("America/New_York").tz_localize(None) if now.tzinfo else now
    day = day.normalize()
    cal = xc.get_calendar("XNYS", start=day-pd.Timedelta(days=20), end=day+pd.Timedelta(days=75))
    last = (cal.schedule.loc[cal.schedule.close <= now].index[-1] if now.tzinfo
            else cal.date_to_session(day, direction="previous"))
    x = series.get("SPX", pd.Series(dtype=float)).dropna().astype(float)
    if len(x):
        x = x.loc[x.index <= last]
    summary = dict(as_of=_iso(x.index[-1]) if len(x) else None, through=None, first_five=None,
                   first_month_end=None, sessions=0, n=0, sample="Unavailable", note="No usable SPX history.",
                   prior_5=None, prior_20=None, threshold=None, median=None, low=None, cases=[], tells=[])
    if len(x) and x.index[-1] < last:
        summary["note"] = f"SPX stale by {(last-x.index[-1]).days} days. Comparison withheld."
        return summary, []
    if (len(x) < 61 or not x.index.is_monotonic_increasing or not x.index.is_unique or
            not np.isfinite(x).all() or (x <= 0).any() or
            x.index[-61:].to_series().diff().dt.days.max() > 14):
        return summary, []
    # Last NYSE session of this month and the next. Session zero is the current close.
    sessions = cal.sessions_in_range(last, (last.to_period("M")+1).to_timestamp("M"))
    h = len(sessions)-1
    m = int((sessions.month == last.month).sum())-1
    p = x.to_numpy()
    sd = x.pct_change(fill_method=None).rolling(60).std().to_numpy()*100
    if not np.isfinite(sd[-1]) or sd[-1] <= 0:
        return summary, []
    five, twenty = (100*x.pct_change(w, fill_method=None).to_numpy() for w in (5, 20))
    keep, sample, note = _choose(x, sd, five, twenty, h)
    summary.update(through=_iso(sessions[-1]), first_five=_iso(sessions[5]), first_month_end=_iso(sessions[m]),
                   sessions=h, n=len(keep), sample=sample, note=note+" Historical counts are not probabilities.",
                   prior_5=round(float(five[-1]), 5), prior_20=round(float(twenty[-1]), 5),
                   threshold=round(float(sd[-1]*np.sqrt(h)), 5))
    if not keep:
        return summary, []

    def scaled(i, extra):
        return (p[i-20:i+extra+1]/p[i]-1)*100/sd[i]

    def line(i, extra, label, note=""):
        return dict(label=label, start=_iso(x.index[i-20]), end=_iso(x.index[i]),
                    through=_iso(x.index[i+extra]), x=list(range(-20, extra+1)), zero=20,
                    dates=[_iso(d) for d in x.index[i-20:i+extra+1]],
                    y=scaled(i, extra).round(5).tolist(), note=note)

    today = scaled(len(p)-1, 0)
    idx = np.array(sorted(keep, key=lambda i: (np.sum((scaled(i, 0)-today)**2), i)))
    path = 100*(p[idx[:, None]+np.arange(h+1)] / p[idx, None]-1)
    final, low = path[:, -1], path.min(axis=1)
    # Use the same comparison dates. This cut is set by the VIX tape,
    # independent of what happened after the matches.
    vix = series.get("VIX")
    if vix is not None and len(vix) and sample == "BOTH":
        subset = final[x.index[idx] >= vix.index.min()]
        if 0 < len(subset) < len(idx):
            summary["recent"] = dict(n=len(subset), up=int((subset >= 0).sum()), median=_median(subset))
    after = 100*(p[idx+h]/p[idx+5]-1)
    summary.update(median=_median(final), low=_median(low), tells=_tells(series, x, idx, after, final))
    labels = (("Stabilise or rebound", "Keep falling", "Much worse") if sample == "BOTH"
              else ("Flat or higher", "Smaller loss", "Loss of at least one horizon SD"))
    outcome = np.where(final >= 0, 0, np.where(final <= -sd[idx]*np.sqrt(h), 2, 1))
    pages = []
    for k, code in enumerate(("Rebound", "Continue", "Worse")):
        group = np.flatnonzero(outcome == k)
        case = dict(id=code, label=labels[k], n=len(group), five=_median(path[group, 5]),
                    final=_median(final[group]), low=_median(low[group]), pages=[])
        summary["cases"].append(case)
        for j in range(0, len(group), 5):
            key = f"case-{code}-{j//5+1}"
            case["pages"].append(key)
            lines = [line(len(p)-1, 0, "Reference")]
            for rank, pos in enumerate(group[j:j+5], j+1):
                lines.append(line(idx[pos], h, f"#{rank}", f"SPX {final[pos]:+.2f}% by close {h}"))
            pages.append(dict(id=key, title=f"SPX · {labels[k]} · {j//5+1}/{(len(group)+4)//5}",
                              subtitle="Grouped by final move, ordered by prior 20-session distance.",
                              unit="Daily volatility units", clock="US sessions from match",
                              source=f"SPX closes · {sample} · 60-session volatility at each match", lines=lines))
    return summary, pages


BASELINE = Path(__file__).with_name("baseline.json")


def build(series: dict[str, pd.Series], now: pd.Timestamp) -> tuple[dict, list[dict]]:
    """The archive always has distinct chart IDs, even on a missing or stale weekly refresh."""
    summary, pages = _rolling(series, now)
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    summary["archive"] = baseline["summary"]
    return summary, pages + baseline["pages"]


def _archive(folder):
    """One-time export of derived public exhibits only. No price inputs or live queries."""
    import re
    clock = json.loads((folder/"clock.json").read_text())
    brief = (folder/"brief.html").read_text(encoding="utf-8")
    charts = json.loads(re.search(r'<script type="application/json" id="book">(.*?)</script>', brief, re.S)[1])
    cases = pd.read_csv(folder/"daily_cases.csv")
    recent = cases[(cases["sample"] == "BOTH_VIX") & (cases.scenario == "All")].iloc[0]
    cases = cases[cases["sample"] == "BOTH"].set_index("scenario")
    early = pd.read_csv(folder/"early_conditions.csv")
    early = early[(early["sample"] == "BOTH") & (early.day == 5) & (early.initial_spx == "All")].set_index("flag")
    summary = {k: clock[k] for k in ("through", "sessions", "first_five", "first_month_end", "prior_5", "prior_20")}
    summary.update(as_of=clock["spx_close"], sample="BOTH", n=int(cases.at["All", "n"]),
                   recent=dict(n=int(recent.n), up=int(recent.rebound), median=_median([recent.final])),
                   threshold=clock["one_horizon_sd_pct"], median=cases.at["All", "final"], low=cases.at["All", "min_pct"],
                   cases=[], tells=[], note="Archived C04 comparison. Both 5- and 20-session losses matched "
                   "in percent and volatility units. The outcomes describe earlier episodes only.")
    pages = []
    for code in ("Rebound", "Continue", "Worse"):
        r = cases.loc[code]
        group = [v for v in charts["pages"] if v["section"] == code]
        ids = []
        for v in group:
            lines = [{k: line[k] for k in ("label", "start", "end", "through", "zero", "note", "y")}
                     | {"x": list(map(int, line["x"]))} for line in v["lines"]]
            assert lines[0]["end"] == summary["as_of"]
            lines[0]["label"] = "Archive"
            ids.append("archive-"+v["key"])
            pages.append(dict(id=ids[-1], title=f"Archive · {v['title']} · {len(ids)}/{len(group)}",
                              subtitle=v["subtitle"], unit=v["unit"], clock=v["clock"], lines=lines,
                              source="C04 historical brief · SPX · "+summary["as_of"]))
        assert sum(len(v["lines"])-1 for v in group) == r.n
        summary["cases"].append(dict(id=code, label=group[0]["title"], n=int(r.n), five=r.next_5,
                                     final=r.final, low=r.min_pct, pages=ids))
    for flag in ("reclaim", "low", "cp", "usd", "carry", "leaders"):
        r = early.loc[flag]
        note = "Historical AA financial paper less Treasury bills." if flag == "cp" else ""
        summary["tells"].append(dict(label=r.condition, yes_n=int(r.yes), no_n=int(r.no),
                                      up_yes=int(r.yes_r), up_n=int(r.n_r), down_yes=int(r.yes_fall), down_n=int(r.n_fall),
                                     yes=r.median_yes, no=r.median_no, note=note))
    data = json.dumps(dict(summary=summary, pages=pages), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    BASELINE.write_text(data+"\n", encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    _archive(parser.parse_args().archive)
