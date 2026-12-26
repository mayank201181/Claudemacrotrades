"""Independent low-side checks. Counts only. Never choose thresholds by agreement."""
from __future__ import annotations

import numpy as np
import pandas as pd

from atr import components
from panel import ROOT, WORK, load, EPS


def manual(frame, scale, margin, reset, cold=False):
    """Independent scalar walk. Date an episode at the final hit, confirm later."""
    inside = []
    records = []
    last_segment = None
    age = 0
    strikes = 0
    ready = not reset
    close = list(frame.close)
    days = [str(d.date()) for d in frame.date]
    for i, (basis, atr) in enumerate(zip(frame.segment, scale)):
        if basis != last_segment:
            last_segment = basis
            ready, strikes, inside = not reset, 0, []
            start_basis = i
        begin = i-251
        if begin < 0 or (cold and begin < start_basis):
            continue
        window = close[begin:i+1]
        low, high = min(window), max(window)
        position = (close[i]-low)/(high-low)
        if position <= .1+EPS:
            if ready:
                inside.append(i)
            strikes = 0
        elif not margin or position > .1 + margin*atr/(high-low) + EPS:
            strikes += 1
            if strikes == 3:
                ready = True
                if inside:
                    age = inside[-1]+1-inside[0]
                    records.append(dict(segment=basis, start=days[inside[0]], end=days[inside[-1]],
                                        confirmed=days[i], age=age, closes_outside=age-len(inside),
                                        closed=True))
                    inside = []
        else:
            strikes = 0
    if inside:
        age = inside[-1]+1-inside[0]
        records.append(dict(segment=last_segment, start=days[inside[0]], end=days[inside[-1]],
                            confirmed="", age=age, closes_outside=age-len(inside), closed=False))
    return pd.DataFrame(records)


def raw_quotes(market, cleaned):
    """Same public series before removing repeated non-trading marks."""
    from source_fetch import yahoo, TICKERS
    result = yahoo(TICKERS[market])
    idx = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(
        "America/New_York").tz_localize(None).normalize()
    raw = pd.DataFrame(result["indicators"]["quote"][0], index=idx)
    raw = raw[raw.close.gt(0) & (raw.index.weekday < 5)].loc[:"2026-12-24"]
    raw = raw[~raw.index.duplicated(keep="last")]
    raw["segment"] = "Yahoo"
    raw["date"] = raw.index
    result = pd.concat([cleaned.loc[cleaned.segment == "LBMA"], raw], ignore_index=True)
    result["block"] = result.segment.ne(result.segment.shift()).cumsum()
    return result


def checks():
    meta = pd.read_csv(ROOT/"data_sources.csv").set_index("market")
    all_cases, summaries = [], []
    for market in ("GOLD_FUT", "SILVER_FUT", "XAUUSD", "XAGUSD"):
        frame = load(market, meta.loc[market])
        cal = pd.read_csv(WORK/"atr"/(market+".csv"))
        assert list(cal.date) == list(frame.date.dt.strftime("%Y-%m-%d"))
        # Use the exact §7 calibration for each comparison. A separate diagnostic
        # admits all nonblank weekday quotes and the first observation after warmup.
        specs = [("study", frame, cal.atr, True, False),
                 ("proxy_only", frame, cal.proxy_atr, True, False)]
        if market.endswith("_FUT"):
            raw = raw_quotes(market, frame)
            mad = components(raw)[1]
            proxy = mad*cal.ratio.iat[0]
            specs += [("all_weekday_marks", raw, proxy, True, False),
                      ("observed_first_entry", raw, proxy, False, False),
                      ("restart_range_on_switch", raw, proxy, False, True)]
            if market == "SILVER_FUT":
                only = raw.loc[raw.segment == "Yahoo"].reset_index(drop=True)
                specs.append(("Yahoo_only", only, proxy.loc[raw.segment == "Yahoo"].reset_index(drop=True),
                              False, True))
        for variant, data, scale, reset, cold in specs:
            for margin in (0., .5, 1.):
                records = manual(data, scale, margin, reset, cold)
                records["market"] = market
                records["basis"] = variant
                records["margin"] = margin
                records["source_start"] = str(data.date.iat[0].date())
                all_cases.append(records)
                active = records[(~records.closed) & (records.end == "2026-12-24")]
                for threshold in (1975, 2000):
                    done = records[records.closed & (records.start >= str(threshold))]
                    if not len(done):
                        continue
                    item = dict(market=market, basis=variant, margin=margin,
                                start_year=max(threshold, data.date.iat[0].year),
                                source="/".join(data.segment.unique()), observed_from=str(data.date.iat[0].date()),
                                window="all" if threshold == 1975 else "since_2000",
                                proxy_ratio=cal.ratio.iat[0], finished=len(done), longest=done.age.max(),
                                longest_start=done.loc[done.age.idxmax(), "start"],
                                today_start=active.start.iloc[0] if len(active) else "",
                                today_age=active.age.iloc[0] if len(active) else None,
                                closes_outside=active.closes_outside.iloc[0] if len(active) else None)
                    for k in (21, 40, 41, 45):
                        item[f"before{k}"] = (done.age < k).sum()
                        item[f"reached{k}"] = (done.age >= k).sum()
                    summaries.append(item)
    pd.DataFrame(summaries).to_csv(ROOT/"metals_counts.csv", index=False, float_format="%.8g")
    pd.concat(all_cases).to_csv(ROOT/"metals_dates.csv.gz", index=False,
                                compression=dict(method="gzip", mtime=0))


if __name__ == "__main__":
    checks()
