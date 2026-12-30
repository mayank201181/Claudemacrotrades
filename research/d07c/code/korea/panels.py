"""Frozen source readers, Korea and common transfer logic. Currency scales are explicit."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from kgrid import ROOT, states, COST, write

RAW = Path(os.environ["D07_WORK"]).resolve() / "korea" / "raw"
assert not RAW.resolve().is_relative_to(ROOT.parents[1])
START, OLD, CUT = pd.Timestamp("2005-01-03"), pd.Timestamp("2026-12-18"), pd.Timestamp("2026-12-21")


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(RAW / name, index_col=0, parse_dates=[0]).sort_index()


def raw_json(name):
    return json.loads((RAW / name).read_bytes())


def local_yahoo(name):
    bar = raw_json(name)["chart"]["result"][0]
    zone = bar["meta"]["exchangeTimezoneName"]
    dates = pd.to_datetime(bar["timestamp"], unit="s", utc=True).tz_convert(zone).tz_localize(None).normalize()
    series = pd.Series(bar["indicators"]["quote"][0]["close"], index=dates, name="close")
    assert series.index.is_monotonic_increasing and series.index.is_unique
    return series.dropna()


def horizon(s, delay, length=60):
    """Entry/exit marks are on the asset's own calendar, including sessions without flow data."""
    out = s[["date", "age", "weak", "slowing", "w", "ma50", "ma200",
             "pre", "prior", "avg50", "avg200", "last2", "prev2"]].copy()
    out["start"] = s.date.shift(9)
    out["sale10"] = -s.flow.rolling(10).sum()
    out["entry"] = s.date.shift(-delay)
    out["entry_level"] = s.price.shift(-delay)
    out["exit"] = s.date.shift(-delay - length)
    out["exit_level"] = s.price.shift(-delay - length)
    out["gross"] = 100 * (out.exit_level / out.entry_level - 1)
    out["cost"] = COST
    out["net"] = out.gross - out.cost
    return out


def verify_prior(price, flow, turnover, state):
    """Run D07 episodes, trend and outcomes on the original cutoff. Fail on a changed trigger."""
    import common
    import t03

    old = common.price("KOSPI")
    assert price.loc[old.index].equals(old)
    runs = t03.episodes("KRX", flow / 1e4, turnover)
    cols = {"fx_pre": "level", "fx_5d_pct": "w", "fx_21d_pct": "m",
            "above_50": "ma50", "above_200": "ma200", "ma_200": "mean200"}
    ks = common.fx.state(old)[list(cols)].rename(columns=cols)
    for age in (10, 11):
        d = t03.flow_rows(runs, age, ks)
        is_sale = state.age.eq(age) & state.date.between(START, OLD)
        assert d.index.equals(state.index[is_sale])
        dates = d.index[d.both_low]
        assert dates.equals(state.index[is_sale & state.weak])
        snapshot = t03.outcomes(old, dates)
        np.testing.assert_allclose(snapshot["+60"], horizon(state.loc[:OLD], 0).loc[dates, "gross"],
                                   atol=1e-10, equal_nan=True)


def korea(*, publish=False):
    # Through 18 Dec, retain D07 prices and 9000 + 9001 KRX-only selling exactly.
    price = table("kospi_long.csv").kospi.loc["1999":OLD]
    flow = table("kr_investors_krx.csv").query("market == 'kospi'").foreign.loc[:OLD]
    tv = table("trading_value.csv").kospi.loc[:OLD] / 1e6  # KRW million to tn
    ohlc = table("kr0104_0_kospi_ohlc.csv").loc[:OLD]
    assert flow.index.equals(price.loc[START:OLD].index)
    # KRX archive in KRW 100m. Never use the intraday 21 December row from the early snapshot.
    archive = table("kr0104_0_foreign_flow.csv").foreign_net_eok.loc[:OLD]
    pair = archive.reindex(flow.index)
    assert pair.notna().all() and (np.sign(pair) != np.sign(flow)).sum() == 1
    early = archive.loc[:'2004']
    assert price.loc[early.index.min():early.index.max()].index.difference(early.index).tolist() == [
        pd.Timestamp("2000-05-01")]
    assert early.iloc[-1] > 0 and flow.iloc[0] > 0
    # Update from final post-close receipts only.
    price, active, tv = supplement(price, flow, tv)
    state = states(price, pd.concat([early, active]))
    state["turnover"] = tv
    verify_prior(price, flow, tv, state)
    weak = state.age.eq(10) & state.weak
    diagnostic = []
    for label, f in (("early", early), ("overlap", pair)):
        g = state.loc[f.index[0]:f.index[-1]]
        signs = f.mul(flow).lt(0)
        diagnostic.append(dict(panel=label, first=f.index[0], last=f.index[-1],
                               flows=len(f), closes=len(g), missing=len(g)-len(f),
                               different_signs=int(signs.sum()) if label == "overlap" else np.nan,
                               mismatch=" ".join(signs.index[signs].strftime("%Y-%m-%d")),
                               sale10=int(g.age.eq(10).sum()), weak10=int(weak.loc[g.index].sum())))
    if publish:
        write(diagnostic, "krx_coverage.csv")
    return state, ohlc


def supplement(price, flow, turnover):
    """Append a single late KRX session without rewriting any of the D07 observations."""
    prices = table("kospi_close_21.csv").kospi
    foreign = table("krx_close_21.csv").query("market == 'kospi'").foreign
    volume = table("turnover_close_21.csv")
    assert prices.index[-1] == foreign.index[-1] == volume.index[-1] == CUT
    assert prices.loc[:OLD].reindex(price.index).equals(price)
    assert foreign.loc[:OLD].equals(flow)
    assert (volume.kospi.loc[:OLD] / 1e6).equals(turnover)
    assert np.isclose(prices.at[CUT], volume.kospi_idx.at[CUT], rtol=0, atol=.005)
    assert volume.kospi.at[CUT] > 0
    mark = local_yahoo("KOSPI_close_21.json").at[CUT]
    quote = raw_json("KOSPI_close_21.json")["chart"]["result"][0]
    regular = pd.Timestamp(quote["meta"]["regularMarketTime"], unit="s", tz="UTC")
    assert regular >= pd.Timestamp("2026-12-21T06:30:00Z")
    assert np.isclose(prices.at[CUT], mark, rtol=0, atol=.005)
    assert table("krx_check_kospi_ohlc.csv").close.at[CUT] == prices.at[CUT]
    other = table("krx_check_foreign_flow.csv").foreign_net_eok.at[CUT]
    assert np.sign(other) == np.sign(foreign.at[CUT])
    return (pd.concat([price, prices.loc[[CUT]]]),
            pd.concat([flow, foreign.loc[[CUT]]]),
            pd.concat([turnover, volume.kospi.loc[[CUT]] / 1e6]))
