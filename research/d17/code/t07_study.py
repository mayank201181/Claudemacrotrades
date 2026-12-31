"""Daily 1995–2026 metal lows. Rebuild from research/d17 with python code/t07_study.py."""

from functools import lru_cache

import numpy as np
import pandas as pd
from common import END, states
from scipy.stats import hypergeom
from t07_checks import checks
from t07_sources import LOOKBACKS, extrema, inputs, save

HORIZONS = [5, 21, 42, "LNY"]
SPLITS = ["metal", "era", "trend", "w5", "w21", "vix", "fed", "pmi"]


def close_time(t, zone):
    clock = {
        "CN": ("Asia/Shanghai", 15, 0),
        "UK": ("Europe/London", 16, 35),
        "US": ("America/New_York", 17, 0),
    }
    tz, h, m = clock[zone]
    return (t + pd.Timedelta(hours=h, minutes=m)).tz_localize(tz).tz_convert("UTC")


def triggers(groups, rates, lunar):
    rows = []
    now = []
    dec = []
    for group, metal_set in groups.items():
        for metal, series in metal_set.items():
            x = series.close
            st = states(x, early=True)
            times = close_time(x.index, series.zone)
            releases = rates.index.get_indexer(
                times, method="ffill", tolerance=pd.Timedelta(days=36)
            )
            for k in LOOKBACKS:
                prev, first_session = extrema(x, k)
                low = x.lt(prev).where(prev.notna() & x.notna())
                for i in np.flatnonzero(
                    (x.index.month == 12) & (x.index.day >= 15) & (x.index.year == 2026)
                ):
                    dec.append(
                        dict(
                            panel=group,
                            metal=metal,
                            k=k,
                            date=x.index[i],
                            price=x.iat[i],
                            prior_min=prev.iat[i],
                            low=low.iat[i],
                        )
                    )
                if x.index[-1] == END:
                    v = np.minimum(x.iat[-1], prev.iat[-1])
                    d20 = low.loc["2026-12-15":END]
                    hits = d20[d20.eq(True)].index
                    now.append(
                        dict(
                            panel=group,
                            metal=metal,
                            k=k,
                            asof=END,
                            close=x.iat[-1],
                            minimum=v,
                            pct_over=100 * (x.iat[-1] / v - 1),
                            unknown_days=d20.isna().sum(),
                            ytd_low=np.min(x.loc["2026":].to_numpy()),
                            hits=len(hits),
                            hit_dates=" ".join(hits.strftime("%Y-%m-%d")),
                        )
                    )
                months = set()
                for i in np.flatnonzero((low.eq(True) & (x.index.year >= 1995)).to_numpy()):
                    t = x.index[i]
                    month = t.to_period("M")
                    first = t.day >= 15 and month not in months
                    if first:
                        months.add(month)
                    rid = releases[i]
                    pmi = rates.iat[rid] if rid >= 0 else np.nan
                    regime = (
                        "unknown"
                        if pd.isna(pmi)
                        else "above"
                        if pmi > 50
                        else "below"
                        if pmi < 50
                        else "flat"
                    )
                    expiry = lunar[lunar.searchsorted(t, side="right")]
                    key = f"{group}_{metal}_{k}_{t:%Y%m%d}"
                    rows.append(
                        dict(
                            event=key,
                            path_id=f"{group}_{metal}_{t:%Y%m%d}",
                            panel=group,
                            metal=metal,
                            k=k,
                            signal=t,
                            price=x.iat[i],
                            contract=series.active.iat[i]
                            if series.active is not None
                            else series.label,
                            prior_min=prev.iat[i],
                            lookback_start=x.index[first_session[i]],
                            lookback_n=i - first_session[i] + 1,
                            dec=t.month == 12,
                            late=t.day >= 15,
                            first=first,
                            lny=expiry,
                            utc=times[i].isoformat(),
                            pmi_at=rates.index[rid].isoformat() if rid >= 0 else "",
                            pmi_level=pmi,
                            pmi=regime,
                            **st.iloc[i].to_dict(),
                        )
                    )
    events = (
        pd.DataFrame(rows).sort_values(["panel", "metal", "k", "signal"]).reset_index(drop=True)
    )
    assert events.event.is_unique
    save(events, "events")
    save(pd.DataFrame(now), "current")
    save(pd.DataFrame(dec), "december")
    return events


def select_link(event, asset, groups, links):
    if asset == "own":
        return groups[event.panel][event.metal]
    if asset == "AUDUSD" and event.signal.year < 1999:
        return links["AUD_noon"]
    if asset == "USDCLP":
        return links["CLP_13" if event.signal.year == 2026 else "CLP_BIS"]
    return links[asset]


def start(event, asset, series, zone):
    """Local entry, first eligible bar and horizon counting convention."""
    t = series.t
    if event.signal < t[0] or event.signal > t[-1]:
        return -1, "out of coverage"
    if asset == "SSE":
        return t.searchsorted(event.signal, side="right"), "next Shanghai open"
    if asset == "USDCLP" and series.label == "CLP_BIS":
        # The CLP fixing may reference the prior trading day. Skip the first
        # publication after the signal to rule out sampling pre-signal prices.
        return t.searchsorted(event.signal, side="right") + 1, "second subsequent BIS fix"
    if asset == "USDCLP":
        # Noon-to-13 New York is after London and Shanghai closes.
        return t.searchsorted(event.signal, side="right" if zone == "US" else "left"), "13 NY close"
    if asset == "AUDUSD":
        return t.searchsorted(
            event.signal
        ), "H.10 NY noon" if series.label == "AUD_noon" else "17 NY close"
    return t.searchsorted(event.signal), "signal close"


def leg(s, i, j, opening=False):
    if j < i:
        return 0.0
    v = s.growth(i, j)
    if opening:
        v *= s.close.iat[i] / s.opening.iat[i]
    return float((v - 1) * 100)


def details(event, asset, groups, links):
    s = select_link(event, asset, groups, links)
    zone = groups[event.panel][event.metal].zone
    i, rule = start(event, asset, s, zone)
    opening = asset == "SSE"
    t = s.t
    # Relative turns let a January–November control be split at its own month-end.
    # Also save actual 31 December splits for every control that spans the year.
    me = event.signal + pd.offsets.MonthEnd(0)
    ye = pd.Timestamp(event.signal.year, 12, 31)
    for h in HORIZONS:
        info = dict(
            path_id=event.path_id,
            asset=asset,
            series=s.label,
            entry_rule=rule,
            h=str(h),
            status="outside",
        )
        if not 0 <= i < len(t):
            yield info
            continue
        if h == "LNY":
            j = t.searchsorted(event.lny) - 1 if event.lny <= t[-1] else len(t)
        else:
            j = i + h - int(opening)
        info.update(start=t[i], start_mark=s.opening.iat[i] if opening else s.close.iat[i])
        if j < i or (j == i and not opening):
            info.update(status="no exposure")
            yield info
            continue
        if j < len(t):
            val = leg(s, i, j, opening)
            info.update(
                end=t[j],
                end_mark=s.close.iat[j],
                sessions=j - i + int(opening),
                ret_pct=val,
                status="complete" if np.isfinite(val) else "gap",
            )
        else:
            info.update(status="pending" if t[-1] == END else "archive ended")
        for prefix, end in [("year", ye), ("month", me)]:
            n = t.searchsorted(end, side="right") - 1
            if not 0 <= n < len(t) or (t[-1] < end and j >= len(t)):
                continue
            if j <= n:
                continue
            info[prefix + "_cut"] = t[n]
            info[prefix + "_first_pct"] = leg(s, i, n, opening)
            if j < len(t):
                info[prefix + "_last_pct"] = leg(s, max(i, n), j, opening and n < i)
        yield info


def paths(events, groups, links):
    # Save all dates including repeated lows and excluded early-December prints.
    unique = events.drop_duplicates("path_id")
    rows = [
        r
        for e in unique.itertuples()
        for a in ("own", "AUDUSD", "USDCLP", "SSE")
        for r in details(e, a, groups, links)
    ]
    paths = pd.DataFrame(rows)
    assert not paths.duplicated(["path_id", "asset", "h"]).any() and len(paths) == len(unique) * 16
    for prefix in ["year", "month"]:
        x = paths.dropna(subset=[prefix + "_first_pct", prefix + "_last_pct"])
        check = (1 + x[prefix + "_first_pct"] / 100) * (1 + x[prefix + "_last_pct"] / 100)
        assert np.allclose(check, 1 + x.ret_pct / 100, atol=1e-9)
    save(paths, "paths")
    expanded = paths.merge(events, on="path_id", how="left")
    assert len(expanded) == len(events) * 16
    return expanded


def stats(values, prefix):
    a = np.asarray(values, float)
    a = a[np.isfinite(a)]
    return {
        prefix + "n": len(a),
        prefix + "up": int((a > 0).sum()),
        prefix + "up_pct": (a > 0).mean() * 100 if len(a) else np.nan,
        prefix + "median_pct": np.median(a) if len(a) else np.nan,
    }


@lru_cache(None)
def tails(n, k, m, j):
    # Exact label shuffle conditional on total positive outcomes.
    a = hypergeom(n + m, k + j, n)
    return a.sf(k - 1), a.cdf(k)


def comparison(data, measure="ret_pct"):
    x = data.dropna(subset=[measure])
    a = x.loc[x.dec]
    b = x.loc[~x.dec]
    result = dict(
        **stats(a[measure], ""),
        **stats(b[measure], "base_"),
        years=a.signal.dt.year.nunique(),
        base_years=b.signal.dt.year.nunique(),
        flag="THIN" if len(a) < 10 or a.signal.dt.year.nunique() < 10 else "",
    )
    if len(a) and len(b):
        plus, minus = tails(len(a), result["up"], len(b), result["base_up"])
        result.update(p_ge=plus, p_le=minus, p_two=min(1.0, 2 * min(plus, minus)))
    return result


def summarize(data):
    rows = []
    data = data.assign(period=data.signal.dt.to_period("M"))
    by = ["panel", "k", "asset", "h"]
    for key, g in data.groupby(by, sort=True):
        tags = dict(zip(by, key))
        primary = g.loc[g["first"]]
        late10 = g[g.signal.dt.day >= 22].sort_values("signal")
        late10 = late10[~late10.duplicated(["metal", "period"])]
        for rule, cohort in [
            ("first_15_end", primary),
            ("first_22_end", late10),
            ("all_15_end", g[g.late]),
            ("all_vs_full_month", g[g.late | ~g.dec]),
        ]:
            rows.append(dict(**tags, rule=rule, split="all", level="all", **comparison(cohort)))
        for split in SPLITS:
            for level, chunk in primary.groupby(split):
                rows.append(
                    dict(**tags, rule="first_15_end", split=split, level=level, **comparison(chunk))
                )
        for legname in ("month_first_pct", "month_last_pct"):
            # Comparable relative month-end legs on completed paths only.
            block = primary[primary.status == "complete"]
            rows.append(
                dict(
                    **tags,
                    rule="first_15_end",
                    split="turn",
                    level=legname,
                    **comparison(block, legname),
                )
            )
    summary = pd.DataFrame(rows)
    save(summary, "splits")
    return summary


def duration_base(data, groups, links):
    """Pair each December exit with other-month lows of the same metal
    and the same asset-session duration. Controls can be reused across years.
    """
    episodes = data[(data["first"]) & (data.h == "LNY") & (data.status == "complete") & data.dec]
    controls = data[data["first"] & (data.h == "LNY") & ~data.dec]
    all_rows = []
    for e in episodes.itertuples():
        sub = controls[
            (controls.panel == e.panel)
            & (controls.metal == e.metal)
            & (controls.k == e.k)
            & (controls.asset == e.asset)
        ]
        for c in sub.itertuples():
            s = select_link(c, e.asset, groups, links)
            zone = groups[c.panel][c.metal].zone
            i, rule = start(c, e.asset, s, zone)
            opening = e.asset == "SSE"
            j = i + int(e.sessions) - int(opening)
            if i < 0 or j >= len(s.t):
                continue
            val = leg(s, i, j, opening)
            if not np.isfinite(val):
                continue
            r = dict(
                event=e.event,
                asset=e.asset,
                sessions=e.sessions,
                control=c.event,
                control_rule=rule,
                control_start=s.t[i],
                control_end=s.t[j],
                control_pct=val,
                dec_pct=e.ret_pct,
            )
            for prefix, end in [
                ("month", c.signal + pd.offsets.MonthEnd(0)),
                ("year", pd.Timestamp(c.signal.year, 12, 31)),
            ]:
                n = s.t.searchsorted(end, side="right") - 1
                if n >= j:
                    continue
                r[prefix + "_cut"] = s.t[n]
                r[prefix + "_first_pct"] = leg(s, i, n, opening)
                r[prefix + "_last_pct"] = leg(s, max(n, i), j, opening and n < i)
            all_rows.append(r)
    pairs = pd.DataFrame(all_rows)
    save(pairs, "duration_controls")
    by = []
    for (e, asset), g in pairs.groupby(["event", "asset"]):
        by.append(
            dict(
                event=e,
                asset=asset,
                sessions=int(g.sessions.iat[0]),
                ret_pct=g.dec_pct.iat[0],
                **stats(g.control_pct, "base_"),
            )
        )
    save(pd.DataFrame(by), "duration")
    return pairs


def main():
    groups, links, lunar, rates = inputs()
    events = triggers(groups, rates, lunar)
    data = paths(events, groups, links)
    summary = summarize(data)
    pairs = duration_base(data, groups, links)
    checks(data, groups, events, lunar)
    print("Rows", len(events), len(data), len(summary), len(pairs))
    print("Primary and sensitivity rows by lookback", events.k.value_counts().to_dict())


if __name__ == "__main__":
    main()
