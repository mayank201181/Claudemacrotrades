"""Price diagnostics and strict as-of implied-volatility inputs."""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.special import ndtr
from scipy.stats import norm

from design import CLASS, COST, COST_REFS, HORIZONS, PERIODS, SIGNALS, WORK, era, save, tagged
from luck import DATES, day_means, fdr, hac, matched
from sessions import calendar, stamp_rows

# Long histories and exact cash marks have separate evidence rows. For the
# common-panel IV model only, use the latest available 30d reading per market.
IV_LABELS = {
    "VIX": "SPX option strip", "VIX9D": "SPX nine-day strip",
    "VIX1D": "next SPX PM expiry after the cash bell",
    "VXN": "NDX options", "EVZ": "FXE options vs EURUSD",
    "GVZ": "GLD options vs gold", "OVX": "USO options vs WTI",
    "VXSLV": "SLV options vs silver", "VXUNG": "UNG options vs gas",
    "VVIX": "VIX options on forward vs spot VIX", "MOVE": "Treasury basket vs one yield",
    "VSTOXX": "Euro Stoxx 50 options", "INDIAVIX": "Nifty options",
    "NKVI": "Nikkei options", "CNH1M": "CNH one-month vol",
}
FACTOR = np.sqrt(2 / np.pi)


def premium(annual, h, is_yield=False, one_day_minutes=None):
    """ATM-forward straddle approximation in bp of price or yield."""
    fraction = h / 252 if one_day_minutes is None else one_day_minutes / 102060
    if is_yield:
        return FACTOR * annual * np.sqrt(fraction)
    term = annual / 100 * np.sqrt(fraction)
    return 1e4 * (4 * ndtr(term / 2) - 2)


def read_iv():
    x = pd.read_csv(WORK / "iv.csv")
    if x.duplicated(["market", "index", "date"]).any() or (x.iv <= 0).any():
        raise ValueError("Ambiguous implied-vol inputs")
    x["stamp"] = stamp_rows(pd.to_datetime(x.date), x.cut.str[:5], x.zone)
    x["date"] = pd.to_datetime(x.date)
    return x.sort_values("stamp")


def attach(t, m, index, rows, post=False):
    """A one-day observation expires next session. Never carry it forward."""
    rows = rows.sort_values("stamp").copy()
    rows["rank"] = rows.iv.rolling(253, min_periods=253).rank(pct=True)
    rows["high"] = rows.iv.shift(1).rolling(252).quantile(.90)
    rows["iv_high"] = np.where(rows.high.notna(), (rows.iv > rows.high).astype(float), np.nan)
    tenor = int(rows.tenor.mode().iat[0])
    left = t[["date", "cut_utc"]].copy()
    boundary = left.cut_utc + pd.Timedelta(minutes=15) if post else left.cut_utc
    pos = pd.DatetimeIndex(rows.stamp).searchsorted(boundary, "right") - 1
    sel = rows.iloc[np.maximum(0, pos)].set_axis(t.index)
    valid = (pos >= 0) & ((boundary - sel.stamp) <= pd.Timedelta(days=4))
    if tenor == 1 or index.endswith("_CASH"):
        valid &= sel.date == t.date
    if not post and (sel.stamp[valid] > left.cut_utc[valid]).any():
        raise AssertionError("IV after the forecast cut")
    obj = t[valid].copy()
    for key in ["stamp", "iv", "iv_high", "rank", "basis"]:
        obj["iv_" + key if not key.startswith("iv") else key] = sel.loc[valid, key]
    obj["iv_index"] = index
    obj["iv_tenor"] = tenor
    one_day_minutes = None
    if tenor == 1:
        one_day_minutes = np.where(obj.planned_1.isin(calendar("XNYS").early_closes), 225, 405)
        if post:
            one_day_minutes -= 15
    sig = obj.iv / np.sqrt(252) * (1 if CLASS[m] == "rates" else 100)
    if one_day_minutes is not None:
        sig *= np.sqrt(one_day_minutes / 405.)
    obj["daily_bp"] = sig
    obj["iv_ratio"] = (sig / obj.scale).replace([np.inf, -np.inf], np.nan)
    obj["iv_rich"] = np.where(obj.iv_ratio.notna(), obj.iv_ratio > 1.25, np.nan)
    obj["iv_match"] = np.minimum(2., np.floor(obj.iv_rank * 3)).fillna(3).astype(int)
    for h in HORIZONS:
        if tenor == 1 and h != 1:
            continue
        proxy = premium(obj.iv, h, CLASS[m] == "rates", one_day_minutes)
        obj[f"premium{h}"] = proxy
        obj[f"cost{h}"] = COST[m] + .10 * proxy
        # Same-contract, strictly measurable, scheduled horizons. No roll P&L.
        obj[f"abs{h}"] = obj[f"terminal{h}"].abs().where(
            obj[f"hit{h}"].notna() & obj[f"exact{h}"])
        obj[f"net{h}"] = obj[f"abs{h}"] - proxy - obj[f"cost{h}"]
        obj[f"vol_ratio{h}"] = obj[f"sq{h}"].div(h).pow(.5).div(sig)
    return obj


def horizon_check(t, a, m, index):
    """Inspect the variance proxy at a comparable tenor on complete paths."""
    if a.empty:
        return []
    tenor = int(a.iv_tenor.iat[0])
    h = 1 if tenor == 1 else max(1, round(tenor * 252 / 365))
    x = t.move.pow(2).rolling(h).mean().shift(-h)
    ok = (t["roll"].rolling(h).sum().shift(-h) == 0) & (t.available.shift(-h) <= pd.Timestamp(
        "2026-12-24 22:00"))
    ok &= ~((t.year < 2019) & (t.year.shift(-h) >= 2019))
    daily = a.daily_bp
    ratio2 = x.where(ok).reindex(a.index) / daily.pow(2)
    result = []
    for p in PERIODS:
        series = ratio2[era(a, p)].dropna()
        if len(series):
            result.append(dict(market=m, index=index, period=p, n=len(series),
                               tenor_days=tenor, sessions=h,
                               realised_variance_over_implied=series.mean(),
                               median_realised_vol_over_implied=series.pow(.5).median(),
                               fraction_above=(series > 1).mean()))
    return result


def price_summary(part, market, index, event, h, phase="strict"):
    """Figures are sample averages, in the quantity's native bp. No index levels."""
    out = []
    for period in PERIODS:
        t = part.loc[era(part, period)]
        if not len(t):
            continue
        a = t[f"abs{h}"]
        p = t[f"premium{h}"]
        c = t[f"cost{h}"]
        net = a - p - c
        short = p - a - c
        d = DATES.get_indexer(t.date)
        sl = hac(day_means(d, net.to_numpy()))
        ss = hac(day_means(d, short.to_numpy()))
        label = ("thin" if len(t) < 10 else "above after costs" if net.mean() > 0 else
                 "below after costs" if short.mean() > 0 else "inside the cost band")
        def tail(x, se):
            return (norm.sf(x.mean() / se) if len(x) >= 30 and se > 0 else 1.)
        out.append(dict(market=market, index=index, event=event, horizon=h, period=period,
                        cut=phase, first_date=t.date.min(), last_date=t.date.max(),
                        tenor=int(t.iv_tenor.iat[0]), n=len(t), normalised_hit=t[f"hit{h}"].mean(),
                        avg_abs_bp=a.mean(), implied_abs_bp=p.mean(), gross_bp=(a - p).mean(),
                        round_trip_bp=COST[market], extra_cost_bp=(.1 * p).mean(),
                        total_cost_bp=c.mean(), mean_net_bp=net.mean(),
                        median_net_bp=net.median(), positive_net_share=(net > 0).mean(),
                        mean_short_bp=short.mean(), median_short_bp=short.median(),
                        double_cost_long_bp=(net-c).mean(), double_cost_short_bp=(short-c).mean(),
                        fraction_short_above_zero=(short > 0).mean(),
                        long_se_bp=sl, short_se_bp=ss, p_long=tail(net, sl), p_short=tail(short, ss),
                        long_95_low=net.mean()-1.96*sl, long_95_high=net.mean()+1.96*sl,
                        short_95_low=short.mean()-1.96*ss, short_95_high=short.mean()+1.96*ss,
                        cost_reference=COST_REFS.get(CLASS[market], COST_REFS["other"]),
                        mean_realised_vol_over_implied=t[f"vol_ratio{h}"].mean(),
                        realised_to_implied_abs=a.mean() / p.mean(),
                        iv_median_age_hours=(t.cut_utc - t.iv_stamp).dt.total_seconds().median()/3600,
                        unit="yield bp" if CLASS[market] == "rates" else "bp of price",
                        reading=label, basis=IV_LABELS.get(index.removesuffix("_CASH"), index)))
    return out


def iv_data(panel):
    inputs = read_iv()
    frames, monthly, checks = {}, defaultdict(list), []
    for (m, idx), g in inputs.groupby(["market", "index"]):
        t = panel.loc[panel.market == m]
        if t.empty:
            continue
        # The last daily VIX1D print is generally 15 minutes after cash closes.
        # Keep it as an explicitly later anchor and out of all strict tests.
        a = attach(t, m, idx, g, post=(idx == "VIX1D"))
        if a.empty:
            continue
        frames[(m, idx)] = a
        if idx != "VIX1D":
            checks.extend(horizon_check(t, a, m, idx))
        if a.iv_tenor.iat[0] in (30, 31):
            monthly[m].append(a[["market", "date", "iv_stamp", "iv_index",
                                 "iv_ratio", "iv_rank", "iv_high", "iv_rich"]])
    if not monthly:
        raise ValueError("No eligible one-month IV")
    combined = pd.concat([pd.concat(x).sort_values("iv_stamp").drop_duplicates(
        ["market", "date"], keep="last") for x in monthly.values()]).sort_index()
    import os
    temporary = WORK / f"monthly.{os.getpid()}.pkl"
    combined.to_pickle(temporary)
    temporary.replace(WORK / "monthly.pkl")
    save(pd.DataFrame(checks), "tenor_check.csv")
    return frames, combined

def absolute_tests(table):
    """Auxiliary level test, distinct from the primary calendar premium test."""
    k = (table.period == "all") & (table.cut == "strict")
    q = fdr(np.r_[table.p_long[k], table.p_short[k]])
    table.loc[k, "q_long"], table.loc[k, "q_short"] = np.split(q, 2)
    return table


def paired_strip(frames):
    """One underlying, one economic clock, three tenors on exactly the same days."""
    one = frames[("SPX", "VIX1D_CASH")]
    a = one[one.net1.notna()].copy()
    for tenor, name in [("nine", "VIX9D_CASH"), ("month", "VIX_CASH")]:
        other = frames[("SPX", name)]
        a[tenor] = other.premium1.reindex(a.index)
        a = a[a[tenor].notna()]
        if not (other.iv_stamp.reindex(a.index) == a.iv_stamp).all():
            raise AssertionError("Intraday strip must be contemporaneous")
    rows = []
    for tag in ("all",) + SIGNALS:
        key = tagged(tag, 1)
        t = a if tag == "all" else a[a[key].notna()]
        exposed = np.ones(len(t), dtype=bool) if tag == "all" else t[key].to_numpy() == 1
        if not exposed.any():
            continue
        c = t[exposed]
        row = dict(event=tag, n=len(c), first=c.date.min(), last=c.date.max(),
                   hit=c.hit1.mean(), realised_bp=c.abs1.mean(),
                   day_bp=c.premium1.mean(), nine_bp=c.nine.mean(), month_bp=c.month.mean(),
                   day_less_nine_bp=(c.premium1-c.nine).mean(),
                   day_less_month_bp=(c.premium1-c.month).mean(),
                   gross_day_bp=(c.abs1-c.premium1).mean(),
                   round_trip_bp=COST["SPX"], extra_cost_bp=.10*c.premium1.mean(),
                   long_after_cost_bp=c.net1.mean(),
                   short_after_cost_bp=(c.premium1-c.abs1-c.cost1).mean(),
                   cost_reference=COST_REFS["other"])
        group = (((t.year - 2000) * 5 + t.dow) * 4 + t.match_bin).to_numpy()
        for col, label in [("abs1", "realised"), ("premium1", "day"), ("nine", "nine"),
                           ("month", "month"), ("net1", "long_net")]:
            x = t[col].to_numpy()
            other = matched(x, group, exposed)
            paired = np.isfinite(other)
            row["matched_n"] = int(paired.sum())
            if paired.any():
                row[label + "_increment_bp"] = (x[exposed][paired] - other[paired]).mean()
        rows.append(row)
    save(pd.DataFrame(rows), "spx_strip.csv")


if __name__ == "__main__":
    iv_data(pd.read_pickle(WORK / "panel.pkl"))
