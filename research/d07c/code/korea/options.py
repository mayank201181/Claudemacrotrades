"""A 60-session mark model and a distinct listed front-month check. All P&L in % of spot."""
from __future__ import annotations

from math import log, sqrt

import numpy as np
import pandas as pd
from scipy.special import ndtr

from kgrid import external_variant, write
from panels import RAW, table

ALLOWANCE = .10  # assumed all-in crossing and execution allowance, percentage points of spot


def debit(sigma):
    """100/110 vertical per 100 spot, flat annualized vol entered as a decimal."""
    v = sigma * sqrt(60 / 252)

    def call(strike):
        d = log(100 / strike) / v + .5 * v
        return 100 * ndtr(d) - strike * ndtr(d - v)

    return float(call(100.) - call(110.))


def payout(spot, lower, upper, premium, final):
    cap = 100 * (upper - lower) / spot
    value = 100 * np.clip(final - lower, 0, upper - lower) / spot
    risk = premium + ALLOWANCE
    assert 0 < premium < cap and risk < cap
    return dict(spot=spot, lower=lower, upper=upper, terminal=final, width=cap, premium=premium,
                allowance=ALLOWANCE, risk=risk, max_gain=cap - risk, max_R=cap / risk - 1,
                breakeven=lower + spot * risk / 100, payoff=value,
                net=value - risk, realized_R=value / risk - 1)


def contracts():
    """Use only regular-day closes. The source supplies one front contract per day."""
    q = pd.read_csv(RAW / "vk6_0_KOSPI200OptionPrice.zip", thousands=",", low_memory=False)
    assert list(q.columns[[0, 2, 3, 8, 10]]) == ["일자", "종목명", "종가", "내재변동성", "거래량"]
    q.columns = ["date", "code", "name", "close", "chg", "open", "high", "low", "iv",
                 "next", "volume", "value", "oi"]
    q = q.loc[q.date.str.endswith(" (주간)") & q.name.str.contains(" C |콜옵션")].copy()
    q["date"] = pd.to_datetime(q.date.str[:10], format="%Y/%m/%d")
    parts = q.name.str.replace(",", "").str.extract(r"(?:\sC\s|콜옵션\s+)(\d{4,6})\s+(\d+\.\d+)$")
    assert parts.notna().all().all()
    q["ym"] = parts[0].where(parts[0].str.len().eq(6), "20" + parts[0])
    q["strike"] = parts[1].astype(float)
    assert not q.duplicated(["date", "strike"]).any() and q.groupby("date").ym.nunique().max() == 1
    q["last"] = q.groupby("ym").date.transform("max")
    return q.sort_values(["date", "strike"])


def nearest(chain, target):
    # Sorted ascending. Absolute-distance ties resolve to the lower strike.
    return chain.iloc[int(np.argmin((chain.strike - target).abs().round(9).to_numpy()))]


def listed(e, cash, chains):
    """Nearest in-range strikes only. No alternate month or liquidity substitution."""
    base = dict(instrument="K200_front", entry=e.entry, date=e.date, slowing=e.slowing, era=e.era)
    if e.entry not in cash.index or e.entry not in chains:
        return dict(**base, reason="no K200 cash" if e.entry not in cash.index else "no regular chain")
    spot, strip = cash.at[e.entry], chains[e.entry]
    ym = strip.ym.iat[0]
    month = pd.to_datetime(ym, format="%Y%m")
    second_thu = month + pd.Timedelta(days=(3 - month.weekday()) % 7 + 7)
    expiry = cash.index[cash.index.searchsorted(second_thu, side="right")-1]
    assert strip["last"].iat[0] == expiry and e.entry <= expiry
    successor = cash.index[cash.index.get_loc(expiry)+1]
    assert chains[successor].ym.iat[0] != ym
    base.update(spot=spot, ym=ym, exit=expiry, next_contract=chains[successor].ym.iat[0],
                sessions=cash.index.get_loc(expiry)-cash.index.get_loc(e.entry),
                lowest=strip.strike.min(), highest=strip.strike.max())
    if expiry == e.entry:
        return dict(**base, reason="same-day expiry")
    if strip.strike.min() > spot or strip.strike.max() < 1.10 * spot:
        return dict(**base, reason="target outside listed range")
    lower, upper = nearest(strip, spot), nearest(strip, 1.10 * spot)
    base.update(long_code=lower.code, short_code=upper.code,
                long_close=lower.close, short_close=upper.close,
                long_volume=lower.volume, short_volume=upper.volume,
                long_iv=lower.iv, short_iv=upper.iv)
    if not all(x > 0 for x in [lower.close, upper.close, lower.volume, upper.volume]):
        return dict(**base, reason="untraded or no closing mark")
    if not 0 < lower.close - upper.close < upper.strike - lower.strike:
        return dict(**base, reason="invalid debit")
    base.update(payout(spot, lower.strike, upper.strike,
                       100 * (lower.close - upper.close) / spot, cash.at[expiry]))
    return dict(**base, reason="ok")


def model(e, calendar, vk, cash, chains, hist):
    """Use only a prior observation for pricing. No ex-post reconstruction of early VKOSPI."""
    prior = calendar[calendar.get_loc(e.entry)-1]
    aux = {}
    if prior in vk.index:
        source, vol = "VKOSPI", vk.at[prior]
    elif prior in cash.index and prior in chains and chains[prior]["last"].iat[0] > prior:
        row = nearest(chains[prior], cash.at[prior])
        assert row.volume > 0 and row.iv > 0 and row.close > 0
        source, vol = "K200_front_call", row.iv
        aux.update(iv_underlying=cash.at[prior], iv_strike=row.strike, iv_expiry=row["last"],
                   iv_code=row.code, iv_volume=row.volume)
    else:
        source, vol = "RV20x1.20", 1.20 * hist.at[prior]
    assert prior < e.entry and 0 < vol < 200
    return dict(instrument="KOSPI_model", entry=e.entry, date=e.date, slowing=e.slowing,
                era=e.era, exit=e.exit, sessions=60, reason="ok", source=source,
                vol_day=prior, rv20=hist.at[prior], vol=vol, **aux,
                **payout(e.entry_level, e.entry_level, e.entry_level * 1.10,
                         debit(vol / 100), e.exit_level))


def option_marks(s):
    vk = table("vkospi_18.csv").vkospi
    archive = table("vk6_0_VKOSPIData.csv").iloc[:, 0]
    both = pd.concat([vk, archive], axis=1, join="inner")
    assert len(both) == 4098 and both.iloc[:, 0].eq(both.iloc[:, 1]).all()
    cash = table("k200c_9_KOSPI200.csv").iloc[:, 0]
    assert cash.index.equals(s.loc[cash.index[0]:cash.index[-1]].index)
    hist = np.log(s.price).diff().rolling(20).std(ddof=1) * sqrt(252) * 100
    # Live illustration, not an additional return test. One prior close for every mark.
    quotes = []
    for day in s.index[s.date.ge("2026-12-17")]:
        prev = s.index[s.index.get_loc(day)-1]
        if prev not in vk.index:
            continue
        iv = vk.at[prev]
        premium = debit(iv / 100)
        previous = vk.loc[:prev].iloc[-253:-1]
        assert len(previous) == 252
        quotes.append(dict(date=day, spot=s.price[day], vol_day=prev, vkospi=iv,
                           vk_prior252_median=previous.median(), vk_prior252_lower=int(previous.lt(iv).sum()),
                           rv20=hist.at[prev], debit=premium, allowance=ALLOWANCE,
                           risk=premium + ALLOWANCE, max_gain=10-premium-ALLOWANCE,
                           max_R=10 / (premium + ALLOWANCE) - 1, one_third_before_cost=premium <= 10/3,
                           one_third_after_cost=premium + ALLOWANCE <= 10/3,
                           breakeven=s.price[day] * (1 + (premium+ALLOWANCE)/100)))
    return vk, cash, hist, pd.DataFrame(quotes)


def spreads(s, events):
    vk, cash, hist, live_marks = option_marks(s)
    # Keep only event, prior and first session after expiry chains in memory.
    quotes = contracts()
    entries = pd.concat([part.entry for part in events.values()])
    prior = s.index[s.index.get_indexer(entries)-1]
    need = quotes.date.isin(entries) | quotes.date.isin(prior)
    expiries = quotes.loc[need, "last"].unique()
    successors = cash.index[cash.index.searchsorted(expiries, side="right")]
    chains = {date: strip for date, strip in quotes[need | quotes.date.isin(successors)].groupby("date")}
    variants, ledger, summary = [], [], []
    for delay, sample in events.items():
        marks = [model(e, s.index, vk, cash, chains, hist) for e in sample.itertuples()]
        listed_marks = [listed(e, cash, chains) for e in sample.itertuples()]
        for rows, name, length in ((marks, "model", 60), (listed_marks, "front", 0)):
            live = s[(s.age == 10) & s.weak & s.date.ge("2005-01-03") & s.date.shift(-60-delay).isna()]
            for d, event in live.iterrows():
                rows.append(dict(instrument=rows[0]["instrument"], date=d,
                                 entry=s.date.shift(-delay).at[d], era="main", slowing=event.slowing,
                                 reason="open cash window" if length else "after last listed chain"))
            full = pd.DataFrame(rows).sort_values("date")
            full["delay"] = delay
            for slow in (False, True) if name == "model" else (False,):
                kept = full[full.slowing].copy() if slow else full.copy()
                v = f"i04_{name}_d{delay}" + ("_slowing" if slow else "")
                ok = kept[kept.reason.eq("ok") & kept.era.eq("main")]
                stats = external_variant(ok, v, "KOSPI" if length else "KOSPI200",
                                         full.instrument.iat[0], delay, length, slow,
                                         int(kept.era.eq("main").sum()) - len(ok))
                variants.append(stats)
                kept["variant"] = v
                kept["sample"] = np.where(kept.reason.eq("ok"), "pre", "excluded")
                kept.loc[kept.date.isin(live.index), "sample"] = "open"
                kept.loc[ok.index, "sample"] = "is"
                kept.loc[ok.tail(stats["n"]).index, "sample"] = "holdout"
                ledger.append(kept)
                for label in ("main", "is", "holdout", "pre"):
                    g = ok if label == "main" else kept[kept["sample"].eq(label)]
                    if g.empty:
                        continue
                    summary.append(dict(variant=v, sample=label, n=len(g), hits=int(g.net.gt(0).sum()),
                                        zero_payoff=int(g.payoff.eq(0).sum()),
                                        full=int(np.isclose(g.payoff, g.width).sum()),
                                        sessions_median=g.sessions.median(), cost_median=g.risk.median(),
                                        cost_max=g.risk.max(), net_mean=g.net.mean(), net_median=g.net.median(),
                                        max_R_median=g.max_R.median(), realized_R_mean=g.realized_R.mean(),
                                        realized_R_median=g.realized_R.median()))
    scored = pd.concat(ledger, ignore_index=True)
    for delay in (0, 1):
        cost = scored.loc[scored.variant.eq(f"i04_model_d{delay}") & scored.era.eq("main")
                          & scored.reason.eq("ok"), "risk"]
        live_marks[f"main_n_d{delay}"] = len(cost)
        live_marks[f"lower_debits_d{delay}"] = [int(cost.lt(x).sum()) for x in live_marks.risk]
    write(live_marks, "option_marks.csv")
    write(scored, "option_events.csv.gz")
    write(summary, "option_summary.csv")
    return variants
