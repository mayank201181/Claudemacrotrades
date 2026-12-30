"""Pathwise evidence, full-expiry option marks and same-date transfers."""
from itertools import groupby
from math import log, sqrt

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import ndtr

from grid import register
from inputs import save, silver_cost
from t11 import DAY


def paths(px, annual):
    marks = []
    records = []
    for row in annual.itertuples():
        path = px.loc[row.entry:row.exit]
        wealth = path.to_numpy() / path.iat[0]
        returns = 100 * (wealth - 1)
        drawdown = 100 * (wealth / np.maximum.accumulate(wealth) - 1)
        one_day = 100 * (wealth[1:] / wealth[:-1] - 1)
        trough = int(returns.argmin())
        recoveries = np.flatnonzero((np.arange(len(path)) > trough) & (returns >= 0))
        dipped = bool(returns[trough] < 0)
        recovered = dipped and len(recoveries) > 0
        recovered_at = int(recoveries[0]) if recovered else None
        underwater = returns < 0
        longest = max((len(list(group)) for down, group in groupby(underwater) if down), default=0)
        assert row.sessions == len(path) - 1
        assert np.isclose(row.low_pct, returns[trough]) and np.isclose(row.gross, returns[-1])
        period = "holdout" if row.entry.year >= 2017 else "is"
        records.append(dict(
            year=row.entry.year, entry=row.entry, exit=row.exit, up=row.bp63 > 0,
            period=period, bp63=row.bp63, bp21=row.bp21, z21=row.z21, w5=row.w, ma50=row.ma50,
            ma200=row.ma200, sessions=row.sessions, gross=row.gross, cost=row.cost,
            net=row.gross-row.cost, mae=returns[trough], trough=path.index[trough],
            to_trough=trough, dipped=dipped, recovered=recovered, censored=dipped and not recovered,
            underwater_marks=int(underwater.sum()), longest_underwater=longest,
            recovery=path.index[recovered_at] if recovered else pd.NaT,
            to_recover=recovered_at-trough if recovered else np.nan,
            drawdown=drawdown.min(), worst_day=one_day.min(), worst_day_date=path.index[one_day.argmin()+1]))
        marks.extend(dict(year=row.entry.year, date=day, session=i, gross_pct=returns[i])
                     for i, day in enumerate(path.index))
    df = pd.DataFrame(records)
    save(df, "paths.csv")
    save(pd.DataFrame(marks), "path_marks.csv.gz")
    risk = []
    for label, keep in [("up", df.up), ("non_up", ~df.up), ("all", df.up.notna())]:
        for name, group in [("is", df.period == "is"), ("holdout", df.period == "holdout"),
                            ("all", df.period.notna())]:
            subset = df[keep & group]
            dd = subset[subset.dipped]
            rec = dd[dd.recovered].to_recover
            risk.append(dict(
                rule=label, period=name, n=len(subset), hits=int((subset.net > 0).sum()),
                mean_pct=subset.net.mean(), median_pct=subset.net.median(),
                mae_worst=subset.mae.min(), mae_q10=subset.mae.quantile(.1),
                mae_q25=subset.mae.quantile(.25), mae_median=subset.mae.median(),
                mae_q75=subset.mae.quantile(.75), dips=len(dd), down2=int((dd.mae <= -2).sum()),
                median_trough=dd.to_trough.median(), recovered=len(rec), censored=int(dd.censored.sum()),
                median_recovery=rec.median(), max_recovery=rec.max(),
                longest_underwater=subset.longest_underwater.max(), worst_dd=subset.drawdown.min(),
                median_dd=subset.drawdown.median(), worst_day=subset.worst_day.min()))
    save(pd.DataFrame(risk), "risk.csv")
    return df


def call_value(strike, vol_pct, days):
    """Black value in percentage points on a unit forward with zero discounting."""
    stdev = (vol_pct / 100) * sqrt(days / 365)
    d1 = -log(strike) / stdev + .5 * stdev
    return 100 * (ndtr(d1) - strike * ndtr(d1 - stdev))


def option_terms(panel, iv, entry, exit_):
    vol_date = iv.index.asof(entry - DAY)
    if pd.notna(vol_date) and (entry - vol_date).days <= 5:
        source, vol_pct = "GVZ", iv.at[vol_date]
    else:
        source = "RV20_plus_3pp"
        history = panel.loc[:entry-DAY].iloc[-21:]
        assert len(history) == 21
        vol_date = history.index[-1]
        vol_pct = np.log(history).diff().std() * sqrt(252) * 100 + 3
    assert vol_date < entry and vol_pct > 0
    days = (exit_ - entry).days
    model = call_value(1., vol_pct, days) - call_value(1.04, vol_pct, days)
    debit = model + .05
    assert 0 < model < debit < 4
    return dict(days=days, vol_source=source, vol_date=vol_date, vol_pct=vol_pct,
                model_pct=model, fee_pct=.05, debit_pct=debit, max_gain_pct=4-debit,
                max_r=(4-debit)/debit, within_limit=debit <= 4/3)


def options(panels, annual):
    records, rows = [], []
    for asset in ("Gold", "XAUUSD"):
        prices = panels[asset]
        for row in annual.itertuples():
            if row.entry < prices.index[0]:
                continue
            terms = option_terms(prices, panels["GVZ"], row.entry, row.exit)
            move = 100 * (prices.at[row.exit] / prices.at[row.entry] - 1)
            intrinsic = min(4., max(0., move))
            pnl = intrinsic - terms["debit_pct"]
            records.append(dict(asset=asset, year=row.entry.year, entry=row.entry, exit=row.exit,
                                up=row.bp63 > 0, **terms, move_pct=move, intrinsic_pct=intrinsic,
                                pnl_pct=pnl, net_r=pnl / terms["debit_pct"]))
    df = pd.DataFrame(records)
    save(df, "options.csv")
    summary = []
    for asset, subset in df.groupby("asset"):
        for label, mask in [("up", subset.up), ("all", subset.up.notna())]:
            frame = subset[mask]
            variant = f"gold_{asset}_call_{label}"
            record = register(variant, "option", asset, frame.year, frame.pnl_pct, comparison=label)
            rows.append(record)
            for scope, part in [("main", frame), ("own_holdout", frame.tail(record["n"])),
                                ("2017_25", frame[frame.year >= 2017])]:
                summary.append(dict(
                    variant=variant, era=scope, n=len(part), hits=int((part.pnl_pct > 0).sum()),
                    fallback=int((part.vol_source != "GVZ").sum()), mean_debit_pct=part.debit_pct.mean(),
                    median_debit_pct=part.debit_pct.median(), max_debit_pct=part.debit_pct.max(),
                    within_limit=int(part.within_limit.sum()), losses=int((part.intrinsic_pct == 0).sum()),
                    capped=int((part.intrinsic_pct == 4).sum()), mean_net_pct=part.pnl_pct.mean(),
                    median_net_pct=part.pnl_pct.median(), mean_net_r=part.net_r.mean(),
                    worst_net_r=part.net_r.min(), sum_pnl_over_sum_debit=part.pnl_pct.sum()/part.debit_pct.sum()))
    save(pd.DataFrame(summary), "option_summary.csv")
    return rows


def transfer(panels, annual, fee):
    """No substitute date for a missing close. Translate the metal into local currency."""
    pairs = {"EUR": "EURUSD", "JPY": "USDJPY", "AUD": "AUDUSD"}
    rows, ledger = [], []
    for record in annual.itertuples():
        entry, exit_ = record.entry, record.exit
        for instrument in ("SI", "PHLX", "Gold", "XAUUSD"):
            base = panels[instrument]
            if entry < base.index[0]:
                assert instrument == "XAUUSD" and entry.year < 2006
                continue
            x, y = base.at[entry], base.at[exit_]
            if instrument == "SI":
                cost = 100 * silver_cost() / x
            elif instrument == "PHLX":
                cost = .10
            else:
                cost = 100 * fee * (2 if instrument == "Gold" else 1) / x
            currencies = list(pairs) if instrument == "Gold" else ["USD"]
            if instrument == "XAUUSD":
                currencies += list(pairs)
            for ccy in currencies:
                fx_cost, fx_a, fx_b = 0., 1., 1.
                if ccy != "USD":
                    rates = panels[pairs[ccy]]
                    fx_a, fx_b = rates.at[entry], rates.at[exit_]
                    fx_cost = 100 * 1.2 * (.01 if ccy == "JPY" else .0001) / fx_a
                direction = 1 if ccy == "JPY" else -1
                gross = 100 * (y / x * (fx_b / fx_a) ** direction - 1)
                asset = instrument if ccy == "USD" else f"{instrument}_{ccy}"
                ledger.append(dict(
                    asset=asset, year=entry.year, entry=entry, exit=exit_, up=record.bp63 > 0,
                    underlying=instrument, start=x, end=y, currency=ccy,
                    pair=pairs.get(ccy, "identity"), fx_entry=fx_a, fx_exit=fx_b,
                    gross_pct=gross, asset_cost_pct=cost, fx_cost_pct=fx_cost, net_pct=gross - cost - fx_cost))
    data = pd.DataFrame(ledger)
    save(data, "transfers.csv.gz")
    summary = []
    for asset, panel in data.groupby("asset"):
        for condition, block in [("up", panel[panel.up]), ("all", panel)]:
            variant = f"gold_{asset}_{condition}"
            rec = register(variant, "transfer", asset, block.year, block.net_pct, comparison=condition)
            rows.append(rec)
            assert len(block.tail(rec["n"])) == rec["n"]
        # Same date ranges for comparing the active and unconditional windows.
        for era, sample in [("main", panel), ("2017_25", panel[panel.year >= 2017])]:
            up = sample[sample.up].net_pct
            all_returns = sample.net_pct
            other = sample[~sample.up].net_pct
            summary.append(dict(asset=asset, era=era, first=sample.year.min(), last=sample.year.max(),
                                n_all=len(sample), all_hits=int((all_returns > 0).sum()),
                                calendar=all_returns.mean(), n_signal=len(up), hits=int((up > 0).sum()),
                                signal=up.mean(), median=up.median(), non_up=other.mean(),
                                worst=up.min(), lift=up.mean()-all_returns.mean()))
    save(pd.DataFrame(summary), "transfer_summary.csv")
    return rows


def current(state, panels):
    assert state.pre.iat[0] == pd.Timestamp("2026-12-18")
    entry, expiry = pd.Timestamp("2026-12-21"), pd.Timestamp("2027-01-29")
    terms = option_terms(panels["Gold"], panels["GVZ"], entry, expiry)
    assert terms["vol_source"] == "GVZ" and terms["vol_date"] == state.pre.iat[0]
    frame = panels["GVZ"].loc[entry-pd.DateOffset(years=3):entry-DAY]
    percentile = 100 * ((frame < frame.iat[-1]).sum() + .5 * (frame == frame.iat[-1]).sum()) / len(frame)
    # Evaluate today's pricing hurdle only. There is no additional historical premium filter.
    days, vol = terms["days"], terms["vol_pct"]

    def over_limit(lower, upper):
        return call_value(1., lower, days) - call_value(1.04, upper, days) + terms["fee_pct"] - 4 / 3

    # The bull spread has two flat-vol roots globally. Restrict the quote to the lower,
    # positive-vega branch between 1 vol and the observed GVZ reading.
    flat = brentq(lambda s: over_limit(s, s), 1., vol)
    high = brentq(lambda s: over_limit(vol, s), vol, 100.)
    latest = state.assign(entry=entry, expiry=expiry, **terms, gvz_pctile3y=percentile,
                          gvz_n=len(frame), limit_pct=4 / 3, flat_target_vol=flat,
                          upper_target_vol=high, upper_minus_atm_vol=high-vol,
                          debit_above_limit_bp=100 * over_limit(vol, vol))
    save(latest, "current.csv")
