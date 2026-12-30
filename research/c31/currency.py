"""Contemporaneous price per USD bn, by year. These are associations only."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .inference import NA, slope_hac, mean
from .markets.pinned import readers
from .markets.cash import csv_archive, VND_FX
from .prices import Tape, GRID, YEAR, days, date_label, BOUNDARY


def reference_label(k):
    return {"USDPHP":"ECB EXR","USDVND":"VND archive"}.get(k, "Fed H10")


def references(work, primary):
    """Official noon or European FX references, separate from NY17. Never feed a signal."""
    r = readers(work)
    out = {}
    for k in ("USDKRW", "USDTWD", "USDINR", "USDPHP", "USDJPY", "USDHKD"):
        src, s = r.fx_sources.reference(k)
        q = pd.DataFrame({"close": s, "clock": src, "source": src}).loc["2000":"2026-12-24"]
        if src == "Fed H10":
            # H.10 data for a week normally appear the following Monday.
            # Allow two full weeks for an archived mark used by a diagnostic.
            q["available"] = q.index + pd.Timedelta(days=14)
        out[k] = Tape(k, q, primary[k].cost, reference=True)
    q = csv_archive(r.other_fetch.get, VND_FX, "%Y-%m-%d")
    q = q.assign(clock="VND archive", source="VND archive").loc["2000":"2026-12-24"]
    out["USDVND"] = Tape("USDVND", q, primary["USDVND"].cost, reference=True)
    return out


def moving_marks(tape, freq):
    """Dated return vector used by the placebo. Carry to a weekend only inside the null."""
    d = tape.d.searchsorted(GRID, side="right")-1
    loc = np.maximum(0, d)
    if freq == "daily":
        return np.where((d >= 0) & (GRID - tape.d[loc] <= 4), tape.change[loc], np.nan)
    if freq == "weekly":
        earlier = GRID-7
    else:
        dates = pd.date_range("2000-01-01", periods=len(GRID))
        earlier = days(dates - pd.DateOffset(months=1))
        eom = dates.is_month_end
        earlier[eom] = days(dates[eom] - pd.offsets.MonthEnd(1))
    j = tape.d.searchsorted(earlier, side="right")-1
    ok = (GRID - tape.d[loc] <= 7) & (earlier - tape.d[j.clip(min=0)] <= 7)
    return np.where(ok, tape.diff(j, d), np.nan)


def relationship(d, tape, mode, null):
    """Never fill a missing date with a zero. A flat, reported mark can be zero."""
    freq = d.line.freq
    x = d.amount/1000
    y = moving_marks(tape, freq)
    # Daily moves must correspond to the flow date itself. Weekly and monthly
    # endpoints use last marks by end of period, including a closed Friday.
    t = d.date
    ok = np.isfinite(y[t]) & np.isfinite(x)
    if freq == "daily":
        ok &= np.isin(t, tape.d)
    data = y[t]
    years = YEAR[t]
    lag = {"daily": 5, "weekly": 4, "monthly": 2}[freq]
    periods = [(str(i), years == i) for i in range(years.min(), years.max()+1)]
    periods += [("through2018", years < 2019), ("2019on", years >= 2019),
                ("2019_22", (years >= 2019) & (years <= 2022)),
                ("2023on", years >= 2023), ("2024_25", (years >= 2024) & (years < 2026)),
                ("all", years > 0)]
    meta = dict(line=d.key, frequency=freq, clock=mode, market=tape.name, unit="local log % per USD bn")
    rows, stats = [], {}
    for label, mask in periods:
        select = mask & ok
        n = int(select.sum())
        c, f, k = x[select], data[select], t[select]
        beta, se = slope_hac(c, f, lag)
        dist = null.slope(y, c, k)
        stats[label] = beta, dist, n
        p = null.chance(dist, beta)
        row = dict(**meta, period=label, n=n, first=date_label(k[0]) if n else "",
                   last=date_label(k[-1]) if n else "", beta=beta, hac_se=se,
                   low95=beta-1.96*se, high95=beta+1.96*se, p=p, valid_draws=int(np.isfinite(dist).sum()),
                   mean_abs_flow_bn=mean(np.abs(c)), mean_abs_fx=mean(np.abs(f)),
                   flow_sd_bn=np.std(c,ddof=1) if n>1 else NA, fx_sd=np.std(f,ddof=1) if n>1 else NA,
                   r=float(np.corrcoef(c,f)[0,1]) if n >= 3 and np.ptp(c) and np.ptp(f) else NA,
                   old_beta=NA, new_beta=NA, change_abs=NA,
                   omit_best_years="", drop2_beta=NA, no_crises_beta=NA)
        if n >= 3 and label == "all":
            # Year contribution to the signed pooled covariance. No re-fitting to pick a cutoff.
            contribution = (c-c.mean())*(f-f.mean())*np.sign(beta)
            yr = YEAR[k]
            best = sorted(np.unique(yr), key=lambda v: -contribution[yr == v].sum())[:2]
            keep = ~np.isin(yr, best)
            safe = ~np.isin(yr, (2008,2020))
            row.update(omit_best_years="|".join(map(str,best)),
                       drop2_beta=slope_hac(c[keep], f[keep], lag)[0],
                       no_crises_beta=slope_hac(c[safe], f[safe], lag)[0])
        rows.append(row)
    for before, after in [("through2018","2019on"), ("2019_22","2023on"), ("2024_25","2026")]:
        old, a, m = stats[before]
        new, b, n = stats.get(after, (NA, np.full(null.draws, NA), 0))
        draws = b-a
        change = new-old
        rows.append(dict(**meta, period=after+" minus "+before, n=m+n, old_n=m, new_n=n,
                         beta=change, old_beta=old, new_beta=new, change_abs=abs(new)-abs(old),
                         p=null.chance(draws, change), valid_draws=int(np.isfinite(draws).sum())))
    return rows


def currency_tables(designs, panel, reference, null):
    out = []
    for d in designs.values():
        if d.w != 1 or d.members:
            continue
        k = d.line.home[0]
        out.extend(relationship(d, panel[k], "NY17_asof", null))
        if k in reference:
            source = reference_label(k)
            out.extend(relationship(d, reference[k], source, null))
    return out
