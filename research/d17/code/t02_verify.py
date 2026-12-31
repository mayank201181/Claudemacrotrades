"""Independent spot calculations, accounting checks and time-order tests for D17/2."""
import numpy as np
import pandas as pd

from common import D, END, daily
from t02_signals import signals, CLOCK, EQUITY, PRIMARY
from t02_stats import paths, randomise

CASES = D / "cases"


def load(key):
    return pd.read_csv(CASES / f"t02_{key}.csv")


def test_timing():
    # A high arms once, then a strict break consumes the arm. No future data
    # may be needed. The mirror run should be the exact opposite.
    t = pd.bdate_range("2025-11-26", periods=30)
    vals = np.r_[np.arange(80, 100), [100, 99, 97, 96, 95, 94, 93, 92, 91, 90]]
    x = pd.DataFrame(dict(open=vals, high=vals+.5, low=vals-.5, close=vals), index=t)
    hour = pd.Series(np.nan, index=t)
    buy = list(signals("SPX", x, hour))[0].side
    assert buy[buy == 1].index.tolist() == [t[22]]
    rev = (200 - x).rename(columns={"high": "low", "low": "high"})
    sell = list(signals("SPX", rev, hour))[0].side
    assert sell[sell == -1].index.tolist() == [t[22]]
    short = list(signals("SPX", x.iloc[:23], hour))[0].side
    assert buy.iloc[:23].equals(short)
    broken = x.copy()
    broken.at[t[21], "close"] = np.nan
    assert pd.isna(paths(broken, "close", [5]).loc[t[20], "ret5"])
    assert not (list(signals("SPX", broken, hour))[0].side == 1).any()
    # A gap uses only prior ATR and today's open, never the intraday range.
    a = list(signals("SPX", x, hour, gap=True))[0]
    changed = x.copy()
    changed.loc[t[-1], ["high", "low", "close"]] = [200, 1, 177]
    b = list(signals("SPX", changed, hour, gap=True))[0]
    assert a.side.equals(b.side)
    d = next(s for s in signals("SPX", x, hour) if s.rule == "d7")
    assert not d.side.abs().eq(1).any(), "NR7 ties do not count"
    # Global sign symmetry. Four positive independent contributions give
    # exactly 2/16 as the two-sided tail.
    prob, _, _, _ = randomise(np.array([[1., 1, 1, 1]]))
    assert prob[0] == .125


def test_accounting(tests, pool):
    assert len(tests) == 2514 and len(pool) == 404
    extra = load('earlier_hour')
    assert extra.groupby('market').size().to_dict() == {'NKY':204,'SPX':156}
    assert extra.overlap_abs_bp.count()==59 and extra.overlap_abs_bp.max()<.001
    assert len(tests[tests.rule=='b60_archive'])==24
    for market,z in extra.groupby('market'):
        raw = load("events_"+market)
        got = raw.loc[raw.rule.eq('b60_archive')].set_index('signal').side
        exp = z.loc[(z.day_bp*z.hour_bp)>0].set_index('signal').day_bp
        assert set(got.index)==set(exp.index)
        assert np.array_equal(got.reindex(exp.index).values, np.where(exp>0,'long','short'))
    assert not tests.duplicated(["market", "rule", "side", "question", "h"]).any()
    assert (tests.triggers == tests.n + tests.no_trend + tests.unpriced + tests.unmatched).all()
    for tab in [tests, pool]:
        assert tab.tests.eq(len(tests) + len(pool)).all()
        good = tab[tab.n > 0]
        assert good.p.between(0, 1).all()
        np.testing.assert_allclose(good.p_adj, np.minimum(good.tests * good.p, 1), atol=1e-8)
        np.testing.assert_allclose(good.net_bp-good.base_net_bp, good.added_bp, atol=2e-5)
        assert good.win_pct.between(0, 100).all() and good.base_win_pct.between(0, 100).all()
        assert tab[tab.n == 0].p.isna().all()
    for m in CLOCK:
        frame = tests[tests.market == m]
        assert set(PRIMARY) <= set(frame.rule)
        book = load("events_" + m)
        assert not book.duplicated(["signal", "rule"]).any()
        assert book.signal.max() <= str(END.date())
        for row in frame.itertuples():
            sel = (book.rule == row.rule)
            if row.side != "both":
                sel &= (book.side == row.side)
            assert int(sel.sum()) == row.triggers
            y = book.loc[sel, ("net_bp" if row.question == "signed" else "abs_less_cost_bp") + str(row.h)]
            assert y.isna().sum() == row.unpriced
            valid = y[book.loc[sel, "trend"] != "unknown"].dropna()
            assert len(valid) == row.n + row.unmatched
            if row.n and not row.unmatched:
                np.testing.assert_allclose(valid.mean(), row.net_bp, atol=2e-5)
                np.testing.assert_allclose((valid > 0).mean()*100, row.win_pct, atol=2e-6)
    for r in pool.itertuples():
        market_filter = tests.market.isin(EQUITY) == (r.universe == "index")
        m = tests[market_filter & (tests.rule == r.rule) & (tests.side == r.side)
                  & (tests.question == r.question) & (tests.h == r.h) & (tests.n > 0)]
        assert m.n.sum() == r.n and m.base_n.sum() == r.base_n and len(m) == r.markets
        np.testing.assert_allclose(m.added_bp.mean(), r.added_bp, atol=2e-5)
    turns = load("turns")
    assert (turns.entry <= turns.turn).all() and (turns.turn < turns.exit).all()
    assert (turns.entry.str[:4] == turns.turn.str[:4]).all()
    np.testing.assert_allclose((1+turns.entry_turn_bp/1e4)*(1+turns.turn_exit_bp/1e4),
                               1+turns.full_bp/1e4, atol=1e-7)
    split = load("splits")
    keys = ["market", "rule", "side", "question", "h"]
    expected = tests.set_index(keys).triggers.sort_index()
    for key in ["trend", "w5", "w21", "vix", "fed", "era"]:
        counts = split.loc[split.split == key].groupby(keys).triggers.sum()
        assert (counts.reindex(expected.index, fill_value=0) == expected).all()
    assert load("latest").as_of.eq("2026-12-30").all()
    assert load("coverage")["last"].eq("2026-12-30").all()


def independent_checks(tests):
    # Recompute ≥0.5 ATR Nikkei opening gaps independently using a max/min
    # true-range identity, then reweight four ordinary groups explicitly.
    d = daily("^N225")
    prev = d.close.shift()
    ok = (d.high > d.low) & d.close.between(d.low, d.high)
    tr = np.maximum.reduce([d.high-d.low, abs(d.high-prev), abs(d.low-prev)])
    atr = pd.Series(tr, index=d.index).where(ok).shift().rolling(14).mean()
    ratio = (d.open-prev)/atr
    ma = [prev.rolling(n).mean() for n in (50, 200)]
    state = ((prev > ma[0]).astype(int) + (prev > ma[1]).astype(int)*2).where(ma[1].notna())
    for h in (0, 2, 5):
        complete = d.close.rolling(h+1).count().shift(-h) == h+1
        for rule, start in [("c0.5", d.open), ("c0.5_close", d.close)]:
            if not h and rule == "c0.5_close":
                continue
            net = (d.close.shift(-h)/start - 1)*1e4 - 5
            sample = state.notna() & complete & net.notna()
            exposed = sample & (ratio >= .5)
            base = sample & (abs(ratio) < .5)
            weights = state[exposed].value_counts(normalize=True)
            mean = (weights * net[base].groupby(state[base]).mean()).sum()
            r = tests[(tests.market == "NKY") & (tests.rule == rule)
                      & (tests.side == "long") & (tests.h == h)].iloc[0]
            assert r.n == exposed.sum() and r.base_n == base.sum()
            np.testing.assert_allclose([mean, net[exposed].mean()],
                                       [r.base_net_bp, r.net_bp], atol=1e-6)
    # The two current S&P readings must be available on 30 Dec exclusively
    # from information public by that close.
    x = daily("^GSPC")
    rng = x.high - x.low
    assert rng.iloc[-2] < rng.iloc[-8:-2].min() and x.close.iloc[-1] < x.low.iloc[-2]
    record = x.close > x.close.shift().rolling(19).max()
    first = (x.close < x.low.shift().rolling(2).min()).loc[record[record].index[-1]:]
    assert first.sum() == 1 and first.iloc[-1]
    assert x.close.iloc[-1] < min(x.close.tail(n).mean() for n in (50, 200))
    tape = load("events_SPX")
    now = tape[tape.signal.eq("2026-12-30")].set_index("rule")
    assert now.loc["a20x2", "side"] == "long" and now.loc["d7","side"] == "short"
    assert now.net_bp5.isna().all()


if __name__ == "__main__":
    frame, pool = load("tests"), load("pools")
    test_timing()
    test_accounting(frame, pool)
    independent_checks(frame)
    print(f"OK: {len(frame)} market tests, {len(pool)} pools, all ledgers and trend matches, "
          "6 split families, turn compounding, Nikkei ATR and live S&P conflicts.")
