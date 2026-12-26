"""Rarity, duration, competing record risk and post-exit outcomes."""
import numpy as np
import pandas as pd

from panel import BUCKETS, H, K, SIDES, write


def eff(months, weights=None):
    if not len(months):
        return 0, 0.0
    counts = np.bincount(months, weights=weights)
    return np.count_nonzero(counts), counts.sum()**2 / (counts @ counts)


def describe(values):
    return (np.quantile(values, [.5, .9]) if len(values) else [np.nan]*2)


def rarity(frame, market, klass, dates, run, side, spec):
    length, pct, rule = spec
    a, b, ok = run.starts, run.stops, run.complete
    ages = b-a
    cum = np.r_[0, np.cumsum(frame.is_proxy.to_numpy())]
    proxy = (cum[np.minimum(len(frame), run.confirmed + ok.astype(int))] > cum[a]) & (rule == "grace")
    recent = dates[a] >= "2000-01-01"
    median, p90 = describe(ages[ok])
    i = np.argmax(ages) if len(a) else 0
    months, neff = eff(frame.date.dt.year.to_numpy()[a]*12+frame.date.dt.month.to_numpy()[a])
    r = dict(market=market, asset_class=klass, side=SIDES[side], L=length, zone_pct=pct, rule=rule,
             first_close=dates[0], through=dates[-1], starts=len(a), months=months, effective_n=neff,
             proxy_stays=proxy.sum(), proxy_ended=proxy[ok].sum(),
             ended=ok.sum(), censored=(~ok).sum(), median_length=median, p90_length=p90,
             longest=ages[i] if len(a) else None, longest_start=dates[a[i]] if len(a) else None,
             longest_ended=bool(ok[i]) if len(a) else None)
    m2, p2 = describe(ages[ok & recent])
    r.update(start_year_2000=max(2000, int(dates[0][:4])), starts_2000=recent.sum(),
             ended_2000=(recent & ok).sum(), proxy_stays_2000=proxy[recent].sum(),
             median_length_2000=m2, p90_length_2000=p2,
             longest_2000=ages[recent].max() if recent.any() else None)
    for k in (21, 41, 45):
        long = a[ages >= k]
        hit = run.entries(k)
        r[f"reached{k}"] = len(long)
        r[f"eligible{k}"] = len(hit)
        r[f"reached{k}_2000"] = (recent & (ages >= k)).sum()
        r[f"eligible{k}_2000"] = (dates[run.start[hit]] >= "2000-01-01").sum()
        if rule == "grace" and pct == 10:
            r[f"starts{k}"] = " ".join(dates[long])
            r[f"elapsed_dates{k}"] = " ".join(dates[long+k-1])
            r[f"entry_dates{k}"] = " ".join(dates[hit])
    return r


def stay_rows(frame, market, klass, dates, run, side, length, returns):
    """Primary grace definition, all lengths. End and confirmation are distinct."""
    c = frame.close.to_numpy()*side
    v, sd = frame.value.to_numpy(), frame.vol.to_numpy()
    n = len(frame)
    block = frame.block.to_numpy()
    segment = frame.segment.to_numpy()
    proxy = frame.is_proxy.to_numpy()
    entries = {k: dict(zip(run.start[q], q)) for k in (5, 10, 20, 21, 41, 45)
               for q in [run.entries(k)]}
    for start, stop, known, exit_day in zip(run.starts, run.stops, run.complete, run.confirmed):
        x = start + c[start:stop].argmin()
        record = c[x]
        last = stop-1
        full = known and last+60 < n and block[last] == block[last+60]
        broken = np.flatnonzero(c[stop:stop+60] < record) if full else []
        row = dict(market=market, asset_class=klass, side=SIDES[side], L=length, segment=segment[start],
                   start=dates[start], end=dates[last] if known else "", last_inside=dates[last],
                   confirmed_on=dates[exit_day] if known else "", age=stop-start,
                   closes_outside=stop-start-int(run.zone[start:stop].sum()),
                   proxy_atr=int(proxy[start:exit_day+int(known)].any()),
                   end_type="third_beyond_margin" if known else ("source_change" if exit_day < n and block[exit_day] != block[start] else ("flat_window" if exit_day < n else "open")),
                   record_date=dates[x], days_in_zone=run.zone[start:stop].sum(),
                   lasting60=int(not len(broken)) if full else np.nan,
                   new_record_date60=dates[stop+broken[0]] if len(broken) else "")
        for k, lookup in entries.items():
            row[f"first{k}"] = dates[lookup[start]] if start in lookup else ""
        for h in H:
            row[f"start_s{h}"] = returns["r"+str(h)][start]
            row[f"end_s{h}"] = returns["r"+str(h)][last] if known else np.nan
            row[f"confirmed_s{h}"] = returns["r"+str(h)][exit_day] if known else np.nan
        for h in (20, 60):
            row[f"from_record_s{h}"] = (
                side*(v[last+h]-v[x])/(sd[last]*np.sqrt(h))
                if known and last+h < n and block[last] == block[last+h] and np.isfinite(v[x:last+h+1]).all() else np.nan)
        yield row


def at_entry(frame, run, side, mode):
    """All dated outcome fields indexed by entry session, before any pooling."""
    n = len(frame)
    c = side * frame.close.to_numpy()
    v, sd = frame.value.to_numpy(), frame.vol.to_numpy()
    t = np.arange(n)
    block = frame.block.to_numpy()
    out = {}
    rec = np.full(n, np.nan)
    end, confirmation, observed, follow = (np.full(n, np.nan) for _ in range(4))
    beyond, further = (np.full(n, np.nan) for _ in range(2))
    for a, b, complete, confirm in zip(run.starts, run.stops, run.complete, run.confirmed):
        record = np.minimum.accumulate(c[a:b])
        rec[a:b] = record
        final = b-1 if mode == "grace" else b
        observed[a:b] = final
        follow[a:b] = confirm
        if not complete:
            continue
        end[a:b] = final
        confirmation[a:b] = confirm
        # Magnitude beyond the running record as of entry at its final break.
        x = a + c[a:b].argmin()
        at = a + np.maximum.accumulate(np.where(
            np.r_[True, np.diff(record) < 0], np.arange(b-a), 0))
        yes = record > c[x]
        further[a:b] = yes
        beyond[a:b] = np.where(yes, side*(v[at]-v[x]) /
                                (sd[a:b]*np.sqrt(np.maximum(1, x-t[a:b]))), 0)
        beyond[a:b][~np.isfinite(sd[a:b])] = np.nan
    out["further"] = further
    out["beyond"] = beyond
    for h in (5, 10, 20, 60):
        # If no end has yet been confirmed, observing a later *inside*
        # close after the horizon also resolves survival through that horizon.
        available = np.isfinite(end) | (observed > t+h)
        out[f"end{h}"] = np.where(available, end <= t+h, np.nan)
        out[f"confirmed{h}"] = np.where((t+h < n) & np.isfinite(rec) &
                                        (np.isfinite(confirmation) | (follow > t+h)),
                                        confirmation <= t+h, np.nan)
        if h in (5, 10):
            future = np.lib.stride_tricks.sliding_window_view(c[1:], h).min(axis=1)
            new = np.full(n, np.nan)
            new[:-h] = np.where(np.isfinite(rec[:-h]) & (block[h:] == block[:-h]), future < rec[:-h], np.nan)
            out[f"new{h}"] = new
            # Common comparator for off-zone controls where no stay exists.
            out[f"past_entry{h}"] = np.r_[future < c[:-h], np.full(h, np.nan)]
    return out


def age_risk(run, side, market, klass, dates):
    """Risk to the last inside close. Count intervening bounces in exposure."""
    for period in ("all", "since_2000"):
        sel = (dates[run.starts] >= ("2000-01-01" if period == "since_2000" else "1900-01-01"))
        ages = (run.stops-run.starts)[sel]
        done = run.complete[sel]
        for name, a, b in zip(BUCKETS, (1, 6, 11, 21, 41), (5, 10, 20, 40, 10**8)):
            exposed = np.maximum(0, np.minimum(b, ages-(~done).astype(int))-a+1)
            exited = (ages >= a) & (ages <= b) & done
            yield dict(market=market, asset_class=klass, side=SIDES[side], bucket=name, period=period,
                       reached=(ages >= a).sum(), exposure=exposed.sum(), exits=exited.sum())


def duration_tables(stays, risk, rarity_rows):
    r = pd.DataFrame(rarity_rows)
    main = (r.rule == "grace") & (r.zone_pct == 10)
    write(r[main], "rarity.csv")
    write(r[~main].dropna(axis=1, how="all"), "sensitivity_rarity.csv.gz")
    s = pd.DataFrame(stays)
    write(s, "stays.csv")
    rows = []
    pool = pd.concat([s.assign(period="all"), s[s.start >= "2000-01-01"].assign(period="since_2000")],
                     ignore_index=True)
    levels = pd.concat([pool, pool.assign(asset_class="All")], ignore_index=True)
    for (klass, side, length, period), g in levels.groupby(["asset_class", "side", "L", "period"]):
        complete = g.end != ""
        med, p90 = describe(g.age[complete])
        longest = g.loc[g.age.idxmax()]
        row = dict(asset_class=klass, side=side, L=length, period=period, starts=len(g), proxy_n=g.proxy_atr.sum(),
                   ended=complete.sum(), median_length=med, p90_length=p90,
                   longest=g.age.max(), longest_market=longest.market, longest_start=longest.start)
        for k in (21, 41, 45):
            row[f"reached{k}"] = (g.age >= k).sum()
            row[f"eligible{k}"] = (g[f"first{k}"] != "").sum()
        rows.append(row)
    write(pd.DataFrame(rows), "class_rarity.csv")
    closed = levels.loc[(levels.end != "") & (levels.L == 252)].copy()
    closed["bucket"] = pd.cut(closed.age, [0, 5, 10, 20, 40, np.inf], labels=BUCKETS)
    rows = []
    for (klass, side, period), g in closed.groupby(["asset_class", "side", "period"]):
        for label, f in [("all", g), ("21+", g[g.age >= 21]), ("45+", g[g.age >= 45]),
                         *g.groupby("bucket", observed=True)]:
            row = dict(asset_class=klass, side=side, period=period, age=label, ended=len(f), proxy_n=f.proxy_atr.sum(),
                       full60=f.lasting60.count(), lasting60=f.lasting60.mean())
            for h in (20, 60):
                z = f["from_record_s"+str(h)]
                row.update({f"n{h}": z.count(), f"mean_s{h}": z.mean(), f"median_s{h}": z.median()})
            rows.append(row)
    write(pd.DataFrame(rows), "after_end.csv")
    risk = pd.DataFrame(risk)
    agg = pd.concat([risk, risk.assign(asset_class="All")]).groupby(
        ["asset_class", "side", "bucket", "period"], sort=False)[["reached", "exposure", "exits"]].sum().reset_index()
    agg["exit_hazard"] = agg.exits / agg.exposure
    write(agg, "hazard.csv")
