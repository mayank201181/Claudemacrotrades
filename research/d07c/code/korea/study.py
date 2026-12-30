"""D07c Korea. Run from research/d07c with D07b and D07 on PYTHONPATH."""
from __future__ import annotations

import numpy as np
import pandas as pd

from inference import evaluate
from kgrid import PRIMARY, anchors, key, neighborhood, sweep, write
from panels import START, RAW, horizon, korea


def risk_paths(s, ohlc, events, delay):
    """Close paths are gross and include entry. Recovery beyond +60 is diagnostic only."""
    records, paths = [], []
    for e in events.itertuples():
        px = s.price.loc[e.entry:]
        x = px.iloc[:61]
        assert len(x) == 61 and x.index[-1] == e.exit and x.iloc[0] == e.entry_level
        assert abs(100 * (x.iloc[-1] / e.entry_level - 1) - e.gross) < 1e-9
        dd = 100 * (x / x.cummax() - 1)
        ret = 100 * (x / e.entry_level - 1)
        trough = int(dd.argmin())
        peak = int(x.iloc[:trough+1].argmax())
        bottom = int(x.argmin())

        def recover(level, low):
            hits = np.flatnonzero(px.ge(level).to_numpy()[low:])
            return int(hits[0]) if len(hits) else np.nan

        to_entry = recover(e.entry_level, bottom)
        to_peak = recover(x.iloc[peak], trough)
        # The alternate daily panel has three calendar holes. Reject an incomplete intraday check.
        daily = ohlc.reindex(x.index[1:])
        valid = (daily.close.sub(x.iloc[1:]).abs().le(.01) & daily.low.gt(0) & daily.low.le(daily.close))
        adverse = 100 * min(daily.low.min() / e.entry_level - 1, 0) if valid.all() else np.nan
        records.append(dict(date=e.date, mae_pct=ret.iloc[bottom], low=x.index[bottom],
                            day_low=bottom, low_to_entry=to_entry, back_day=bottom + to_entry,
                            back_by_60=bottom + to_entry <= 60,
                            back_date=px.index[bottom + int(to_entry)] if np.isfinite(to_entry) else pd.NaT,
                            peak=x.index[peak], peak_day=peak, trough=x.index[trough],
                            trough_day=trough, max_drawdown_pct=dd.iloc[trough], trough_to_peak=to_peak,
                            peak_back_by_60=trough + to_peak <= 60, worst_from_entry_pct=ret.iloc[1:].min(),
                            low_coverage=int(valid.sum()), intraday_mae_pct=adverse))
        paths.append(pd.DataFrame(dict(date=e.date, delay=delay, session=np.arange(61),
                                       mark=x.index, gross_pct=ret.values, drawdown_pct=dd.values)))
    return pd.DataFrame(records).set_index("date"), pd.concat(paths, ignore_index=True)


def describe_risk(events):
    for sample in ("pre", "is", "holdout", "main"):
        g = events[events.era.eq("main") if sample == "main" else events["sample"].eq(sample)]
        if g.empty:
            continue
        recovered = g[g.day_low.gt(0) & g.back_by_60]
        yield dict(variant=g.variant.iloc[0], sample=sample, n=len(g),
                   underwater=int(g.day_low.gt(0).sum()), back_by_60=len(recovered),
                   no_recovery=int((~g.back_by_60).sum()), no_peak_recovery=int((~g.peak_back_by_60).sum()),
                   median_low_to_entry=recovered.low_to_entry.median(),
                   max_low_to_entry=recovered.low_to_entry.max(), median_low_day=g.day_low.median(),
                   mae_median=g.mae_pct.median(), mae_p25=g.mae_pct.quantile(.25),
                   mae_p10=g.mae_pct.quantile(.10), mae_worst=g.mae_pct.min(),
                   mae_loss5=int(g.mae_pct.le(-5).sum()), mae_loss10=int(g.mae_pct.le(-10).sum()),
                   dd_median=g.max_drawdown_pct.median(), dd_worst=g.max_drawdown_pct.min(),
                   dd_loss5=int(g.max_drawdown_pct.le(-5).sum()), dd_loss10=int(g.max_drawdown_pct.le(-10).sum()),
                   intraday_n=g.intraday_mae_pct.count(), intraday_median=g.intraday_mae_pct.median(),
                   intraday_worst=g.intraday_mae_pct.min())


def positioning(s):
    """KOSPI 200 monthly regular-session put/call ratios, previous 252 sessions for context."""
    assert 'OPTIONS_PRODUCT = "코스피200 옵션"' in (RAW / "contracts.txt").read_text()
    assert all(v in (RAW / "calculations.txt").read_text() for v in (
        'options["session"] == REGULAR', 'put_call_ratio(k200, "volume")', 'put_call_ratio(k200, "open_interest")'))
    q = pd.read_csv(RAW / "futures_options.csv").tail(253)
    dates = pd.to_datetime(q.date.astype(str), format="%Y%m%d")
    assert pd.DatetimeIndex(dates).equals(s.loc[:dates.iloc[-1]].index[-253:])
    prior, mark = q.iloc[:-1], q.iloc[-1]
    report = (RAW / "report_20261218.md").read_text()
    assert all(v in report for v in ("코스피200 F 202703", "풋 19,960 / 콜 48,271", "790.88", "782.55"))
    assert abs(mark.pcr_volume - 19960 / 48271) < 1e-12
    output = dict(date=dates.iloc[-1], prior_first=dates.iloc[0], prior_last=dates.iloc[-2], n=len(prior),
                  k200=mark.futures_close-mark.basis, march=mark.futures_close, basis=mark.basis)
    for metric in ("pcr_volume", "pcr_open_interest"):
        assert prior[metric].notna().all()
        output[metric] = mark[metric]
        output[metric + "_prior_median"] = prior[metric].median()
        output[metric + "_prior_lower"] = int(prior[metric].lt(mark[metric]).sum())
    write([output], "positioning.csv")


def now(s):
    """Include the qualifying date and later marks, even if the foreign sequence resets."""
    signal = s.index[s.age.eq(10) & s.weak][-1]
    start = s.index[s.index.get_loc(signal)-9]
    today = s.loc[start:, ["date", "price", "flow", "turnover", "pre", "prior", "avg50", "avg200",
                          "last2", "prev2", "age", "slowing", "weak"]].copy()
    today["age"] = today.age.where(today.flow.notna())
    today["slowing"] = today.slowing.astype("boolean").where(today.flow.notna())
    today["net_since_start_tn"] = today.flow.cumsum(skipna=False) / 1e4
    today["turnover_tn"] = today.turnover.cumsum(skipna=False)
    today["share_sold_pct"] = -100 * today.net_since_start_tn / today.turnover_tn
    today["low_close"] = today.price.cummin()
    today["trigger"] = today.date.eq(signal)
    today["ma50_today"] = s.price.rolling(50).mean()
    today["ma200_today"] = s.price.rolling(200).mean()
    today["sessions"] = np.arange(-9, len(today) - 9)
    today["gross_from_signal"] = (100 * (today.price / s.price.at[signal] - 1)).where(today.sessions.ge(0))
    write(today, "state.csv")


def main_events(s, ohlc):
    results, risks, paths, counts, by_clock = [], [], [], [], {}
    for delay in (0, 1):
        frame = horizon(s, delay)
        frame["era"] = np.where(frame.date.lt(START), "pre", "main")
        frame["sale_tn"] = frame.sale10 / 1e4
        frame["turnover_tn"] = s.turnover.rolling(10).sum()
        frame["share_pct"] = 100 * frame.sale_tn / frame.turnover_tn
        frame = frame[frame.weak & s.flow.notna() & frame.gross.notna()].copy()
        # Pre-sample controls must have completed before the main panel began.
        frame = frame[frame.date.ge(START) | frame.exit.lt(START)]
        events = frame[frame.age.eq(10)]
        controls = frame[frame.age.lt(10)]
        damage, trail = risk_paths(s, ohlc, events, delay)
        events = events.join(damage, validate="one_to_one")
        paths.append(trail)
        for slow in (False, True):
            v = key(10, delay, 60, slowing=slow)
            used = events[events.slowing] if slow else events
            desc = f"Long KOSPI sale 10, delay {delay}, 60 sessions" + (", sales easing" if slow else "")
            result = evaluate(v, used.rename_axis(None), controls.rename_axis(None), direction=1, lag_days=100, description=desc)
            results.append(result)
            risks.extend(describe_risk(result.events))
            if not slow:
                by_clock[delay] = result.events.sort_values("date").copy()
            counts.append(dict(variant=v, controls=int(controls.era.eq("main").sum()),
                               pre_controls=int(controls.era.eq("pre").sum())))
    write(results[0].summary, "primary.csv")
    write(results[0].robustness, "robustness.csv.gz")
    for kind in ["summary", "cells", "events"]:
        write(pd.concat([getattr(r, kind) for r in results], ignore_index=True), kind + ".csv.gz")
    write(counts, "control_counts.csv")
    write(risks, "path_risk.csv")
    write(pd.concat(paths, ignore_index=True), "paths.csv.gz")
    return by_clock


def main():
    from publication import audit
    from options import spreads
    from peers import transfers
    s, ohlc = korea(publish=True)
    now(s)
    positioning(s)
    audit(s)
    events = main_events(s, ohlc)
    choices = anchors(s)
    write(choices, "sweep_inputs.csv.gz")
    grid = sweep(choices)
    write(list(neighborhood(choices, grid)), "neighborhood.csv.gz")
    extra = spreads(s, events) + transfers()
    variants = pd.concat([grid, pd.DataFrame(extra)], ignore_index=True)
    assert variants.variant.is_unique and variants.primary.sum() == 1
    assert variants.loc[variants.primary, "variant"].item() == PRIMARY
    write(variants, "variants.csv.gz")


if __name__ == "__main__":
    main()
