"""C14 descriptive central-bank run-ups, isolated from Attention tag generation.

python -m research.c14.meetings --work /outside/cache --out /outside/results --fetch
"""
from __future__ import annotations

import argparse
import json
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

from research.c13.model import external
from research.c13.outcomes import GAP, RISK, change
from .calendar_events import PIN
from .calendar_markets import BANK as LABEL
from .meetings_sources import BANK, G10, LIBRARY, decisions, fetch, prices

HORIZONS = (2, 5, 10)
CLOCKS = ("inclusive", "after", "plus")


def state(x):
    """Trailing features only. The denominator uses completed returns through t."""
    one = pd.Series(change(x.values[:-1], x.values[1:], "%"), index=x.index[1:])
    gap = x.index.to_series().diff().dt.days.gt(GAP)
    ret = pd.Series(change(x.shift(5).values, x.values, "%"), index=x.index)
    sd20 = one.rolling(20).std().where(gap.rolling(20).max() == 0)
    sd60 = one.rolling(RISK).std().where(gap.rolling(RISK).max() == 0)
    z = ret / (sd20.where(sd20 > 1e-12) * sqrt(5))
    # Terciles at t use only information at t-1. A separate retrospective
    # tercile by bank across meetings is provided solely for tabulation.
    ref = z.abs().shift().rolling(756, min_periods=120)
    q1, q2 = ref.quantile(1/3), ref.quantile(2/3)
    tercile = pd.Series(np.select([z.abs() < q1, z.abs() < q2], [1, 2], default=3), index=x.index)
    return pd.DataFrame(dict(pre_pct=ret, sd20=sd20, sd60=sd60, pre_sd=z, q1=q1, q2=q2,
                             trailing_tercile=tercile.where(z.notna() & q1.notna())))


def window(marks, when, earliest=None):
    """A print within the possible release interval belongs to neither side."""
    pre = marks.searchsorted(when if earliest is None else earliest, side="left") - 1
    post = marks.searchsorted(when, side="right")
    if pre < RISK or (when - marks[pre]).days > 7:
        return None, None
    if post >= len(marks) or (marks[post] - when).days > 7:
        return pre, None
    return pre, post


def _path(x, start, post, h, risk, direction):
    if post is None or post + h > len(x) or not np.isfinite(risk) or risk <= 0:
        return {}
    stop = post + h
    days = x.index[start:stop].values.astype("datetime64[D]").astype(int)
    if np.diff(days).max() > GAP:
        return {}
    path = change(x.iloc[start], x.values[post:stop], "%")
    z = path / (risk * sqrt(h))
    result = {"end": str(x.index[stop-1].date()), "pct": path[-1], "sd": z[-1]}
    if direction:
        result.update(mfe=max(0, (z * direction).max()), mae=min(0, (z * direction).min()))
    return result


def measure(events, quotes):
    frames = []
    for bank, block in events.groupby("bank"):
        asset, x, zone, cut, clock = quotes[bank]
        marks = (x.index + pd.Timedelta(cut + ":00")).tz_localize(zone).tz_convert("UTC")
        features = state(x)
        for event in block.to_dict("records"):
            row = dict(event, asset=asset, clock=clock)
            frames.append(row)
            # Supplements with date only are announcements earlier that day
            # than their designated FX cut. No invented timestamp in the file.
            opening = pd.Timestamp(row["date"] + "T00:00Z")
            when = pd.Timestamp(row["release_utc"]) if row["release_utc"] else opening
            # C03's press timestamp here is an upper bound only. Exclude the
            # intervening same-day ECB fixing from both sides of the decision.
            uncertain = (bank, row["date"]) == ("BI", "2017-09-22")
            row["uncertain_release"] = uncertain
            pre, post = window(marks, when, opening if uncertain else None)
            if pre is None:
                continue
            s = features.iloc[pre]
            row.update(s.to_dict())
            row.update(pre_date=str(x.index[pre].date()), start_date=str(x.index[pre-5].date()))
            if post is None:
                continue
            row.update(day0=str(x.index[post].date()), skip_tie=marks[post-1] == when)
            side = np.sign(s.pre_pct)
            for h in HORIZONS:
                # Inclusive follows C12 +1 at 2d. 'plus' follows C12 +5 at 5d.
                cases = [(pre, post, h), (post, post+1, h), (pre, post, h+1)]
                for label, (start, first, n) in zip(CLOCKS, cases, strict=True):
                    values = _path(x, start, first, n, s.sd60, side)
                    row.update({f"{label}_{h}_{k}": v for k, v in values.items()})
    t = pd.DataFrame(frames).sort_values(["date", "bank"]).reset_index(drop=True)
    m = t.pre_sd.abs().where(t.pre_sd != 0)
    q1, q2 = [m.groupby(t.bank).transform("quantile", q=q) for q in (1/3, 2/3)]
    t["meeting_tercile"] = np.select([m < q1, m < q2, m.notna()], [1, 2, 3], default=np.nan)
    return t


def known_schedule(t, path=PIN):
    """Only an actual dated notice active at the pre-close confirms a known date.
    This sensitivity cannot supply any inputs to the separate C13 replay.
    """
    schedule = {}
    for cc, kind, start, when, label, source, retired in json.loads(path.read_text())["dates"]:
        # The Chinese policy series in the library is the 1-year LPR.
        # A PBoC announcement about a different facility cannot qualify it.
        decision = "LPR" if cc == "CN" else LABEL.get(cc)
        if kind == "meeting" and label == decision and source:
            schedule.setdefault((cc, when), []).append((start, retired))
    cc = {LIBRARY.get(x, x): x[:2] for x in BANK}
    return pd.Series([any(start <= r.pre_date and (not end or end > r.pre_date)
                          for start, end in schedule.get((cc[r.event], r.date), []))
                      if pd.notna(r.pre_date) else False for r in t.itertuples()], index=t.index)


def check(t, c12):
    """Independent timing, direction and return parity against existing results."""
    x = t[t.source == "C12"].merge(c12.assign(bank=c12.event.map(G10)), on=["date", "bank"],
                                   validate="one_to_one")
    assert len(x) == len(c12) and not x.duplicated(["date", "bank"]).any()
    for old, new in [("fx_pre_date", "pre_date"), ("fx_1_date", "inclusive_2_end"),
                     ("fx_5_date", "plus_5_end")]:
        assert x[old].fillna("").equals(x[new].fillna("")), (old, new)
    for old, new in [("fx_5d_pct", "pre_pct"), ("fx_1_pct", "inclusive_2_pct"),
                     ("fx_5_pct", "plus_5_pct")]:
        np.testing.assert_allclose(x[old], x[new], rtol=0, atol=1e-7, err_msg=old)


def _summary(x):
    """Sorted rows: date, pre, endpoint, endpoint SD, MFE and MAE."""
    n = len(x)
    if not n:
        return {"n": 0, "thin": True, "reversed": 0, "up": 0, "down": 0}
    raw = x[:, 2]
    signed = x[:, 3] * np.sign(x[:, 1])
    rev = signed < 0
    mid = x[:, 0].searchsorted(x[n//2, 0])
    out = dict(n=n, thin=n < 20, reversed=int(rev.sum()), reverse_pct=100*rev.mean(),
               up=int((raw > 0).sum()), down=int((raw < 0).sum()),
               mean_pct=raw.mean(), median_pct=np.median(raw), mean_sd=x[:, 3].mean(),
               median_sd=np.median(x[:, 3]), aligned_sd=np.median(signed),
               mfe_sd=np.median(x[:, 4]), mae_sd=np.median(x[:, 5]))
    for half, sl in (("first", slice(None, mid)), ("second", slice(mid, None))):
        out[half + "_n"] = len(signed[sl])
        out[half + "_reversed"] = int(rev[sl].sum())
        out[half + "_aligned_sd"] = np.median(signed[sl]) if len(signed[sl]) else None
    return out


def masks(t):
    full = np.ones(len(t), bool)
    g10 = t.bank.isin(G10.values()).to_numpy()
    banks = {"all": full, "G10": g10, "Asia_ex_JP": ~g10, "C12": t.source.eq("C12").to_numpy(),
             "NY17": t.clock.eq("NY 17").to_numpy(),
             **{b: t.bank.eq(b).to_numpy() for b in sorted(t.bank.unique())}}
    # These are ex-post strata only, never an input to the size calculation.
    strata = {"all": full, "dated_schedule": t.schedule_known.to_numpy(),
              **{a: t.action.eq(a).to_numpy() for a in ("hike", "hold", "cut")},
              "survey_miss": t.survey_bp.abs().gt(0).to_numpy(),
              "survey_match": t.survey_bp.eq(0).to_numpy(),
              "timed_miss": (t.survey_timing.eq("pre_release") & t.survey_bp.abs().gt(0)).to_numpy(),
              "timed_match": (t.survey_timing.eq("pre_release") & t.survey_bp.eq(0)).to_numpy(),
              "pricing_miss": t.market_bp.abs().ge(12.5).to_numpy(),
              "pricing_close": t.market_bp.abs().lt(12.5).to_numpy(),
              "D03_priced_hike": t.d03_hike.to_numpy()}
    prior = {"both": full, "rise": t.pre_pct.gt(0).to_numpy(), "fall": t.pre_pct.lt(0).to_numpy()}
    z = t.pre_sd.abs().to_numpy()
    sizes = {"all": full, "big": z >= 1.5 - 1e-12, "other": z < 1.5 - 1e-12,
             "daily_big": z * sqrt(5) >= 1.5, "daily_other": z * sqrt(5) < 1.5}
    for i in (1, 2, 3):
        sizes[f"T{i}"] = t.trailing_tercile.eq(i).to_numpy()
        sizes[f"meeting_T{i}"] = t.meeting_tercile.eq(i).to_numpy()
    return banks, strata, prior, sizes


def splits(t):
    banks, strata, prior, sizes = masks(t)
    dates = pd.to_datetime(t.date).to_numpy("datetime64[D]").astype(int)
    for clock in CLOCKS:
        for h in HORIZONS:
            data = np.column_stack([dates, t.pre_pct, *[
                t[f"{clock}_{h}_{k}"] for k in ("pct", "sd", "mfe", "mae")]])
            valid = np.isfinite(data).all(axis=1) & np.isfinite(t.pre_sd.to_numpy()) & (data[:, 1] != 0)
            for bank, keep in banks.items():
                for kind, filt in strata.items():
                    subset = keep & filt & valid
                    if not subset.any():
                        continue
                    for direction, sign in prior.items():
                        idx = np.flatnonzero(subset & sign)
                        if not len(idx):
                            continue
                        base = _summary(data[idx])
                        for size, sel in sizes.items():
                            row = dict(group=bank, clock=clock, h=h, stratum=kind, prior=direction, size=size)
                            row.update(_summary(data[idx[sel[idx]]]))
                            row.update({"base_"+k: base[k] for k in
                                        ("n", "thin", "reversed", "reverse_pct", "down", "median_sd", "aligned_sd")})
                            yield row


def save(t, out):
    out = external(out)
    out.mkdir(exist_ok=True, parents=True)
    t.to_csv(out / "meetings.csv", index=False, float_format="%.10g")
    u = t.assign(usable=t.pre_sd.notna() & t.pre_pct.ne(0))
    summary = u.groupby("bank").agg(
        asset=("asset", "first"), clock=("clock", "first"), first=("date", "min"),
        last=("date", "max"), meetings=("date", "size"), decisions_bp=("delivered_bp", "count"),
        survey=("survey_bp", "count"), pricing=("market_bp", "count"), usable=("usable", "sum"),
        dated_schedule=("schedule_known", "sum"),
        **{f"n{h}": (f"inclusive_{h}_mfe", "count") for h in HORIZONS})
    summary.to_csv(out / "meetings_coverage.csv")
    pd.DataFrame(splits(t)).to_csv(out / "meetings_splits.csv", index=False, float_format="%.8g")
    print(summary.to_string())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    work = fetch(args.work, online=args.fetch)
    events, c12 = decisions(work)
    t = measure(events, prices(work))
    t["schedule_known"] = known_schedule(t)
    check(t, c12)
    save(t, args.out)


if __name__ == "__main__":
    main()
