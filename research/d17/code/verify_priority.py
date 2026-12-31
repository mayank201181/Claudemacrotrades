"""Independent price, path and publication checks on D17 claims 1–3."""
from hashlib import sha256
from itertools import product
import subprocess

import numpy as np
import pandas as pd

from common import D, END, daily

C = D / "cases"
TASK = 'astra_tasks/D17_daily_2026-12-31.md'
BASE = '817e782ee83be9af9166a3d0dcbe7ce2e2ea2fea'
DIGEST = '56839e01d35bf41a8bc4a9d42fbabc653d047f4dc0aa18fd4618a8e076ddca08'


def provenance():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=D)
    assert sha256(git("show", BASE + ":" + TASK)).hexdigest() == DIGEST
    rule = "research/d17/rules_frozen.md"
    freeze = git("rev-list", "--reverse", BASE + "..HEAD").splitlines()[0].decode()
    assert git("show", "--pretty=", "--name-only", freeze).decode().strip() == rule
    assert git("show", freeze + ":" + rule) == (D / "rules_frozen.md").read_bytes()
    assert all(x.startswith("research/d17/") for x in
               git("diff", "--name-only", BASE, "HEAD").decode().splitlines())


def independent_breakouts(s):
    """Partition at strict records. Find each stage by array search within a cycle."""
    x = s.to_numpy()
    hi = np.flatnonzero(x > np.r_[-np.inf, np.maximum.accumulate(x)[:-1]])
    hits = []
    for a, b in zip(hi, np.r_[hi[1:], len(x)]):
        y = x[a:min(b+1, len(x))]
        floor = np.minimum.accumulate(y)
        q = np.flatnonzero((floor <= y[0]*.90) & (y > (y[0]+floor)/2))
        if not len(q):
            continue
        low = y[:q[0]+1].argmin()
        under = np.flatnonzero((np.arange(len(y)) > q[0]) & (y < y[low]))
        if not len(under):
            continue
        top = q[0] + y[q[0]:under[0]].argmax()
        beyond = np.flatnonzero((np.arange(len(y)) > under[0]) & (y > y[top]))
        if not len(beyond):
            continue
        j = beyond[0]
        trough = under[0] + y[under[0]:j].argmin()
        hits.append(tuple(s.index[a+k].date().isoformat() for k in (0, low, top, trough, j)))
    return hits


def claim_one(s):
    f = pd.read_csv(C / 't01_cases.csv')
    q = f[(f.market == "SPX") & (f["mode"] == "C") & (f.fall == 10) & (f.bounce_rule == 50)]
    keys = ['peak', 'low1', 'bounce', 'low2', 'signal']
    assert sorted(q[keys].itertuples(index=False, name=None)) == sorted(independent_breakouts(s))
    done = q[(q['sample'] == '1950+') & q.high_first.notna()].sort_values('signal')
    assert len(done) == 9 and len(q) == 10
    for r in q.itertuples():
        pos = s.index.get_loc(r.signal)
        high, low, spot = s[r.peak], s[r.low2], s[r.signal]
        path = s.iloc[pos+1:]
        breach = path[(path > high) | (path < low)]
        if len(breach):
            assert r.high_first == int(breach.iloc[0] > high)
            assert r.last_observed == breach.index[0].date().isoformat()
        else:
            assert pd.isna(r.high_first)
        assert np.isclose(r.p_A, np.log(spot / low) / np.log(high / low))
        for h in (21, 63, 126, 252):
            expected = (s.iloc[pos+h] / spot - 1) * 100 - .05 if pos+h < len(s) else np.nan
            assert np.isclose(getattr(r, f'net_{h}_pct'), expected, equal_nan=True)
    # Exact enumeration without convolution.
    branch = np.array(list(product([0, 1], repeat=len(done))))
    probs = np.where(branch == 1, done.p_A.to_numpy(), 1-done.p_A.to_numpy()).prod(axis=1)
    p = probs[branch.sum(axis=1) >= 8].sum()
    tests = pd.read_csv(C / "t01_tests.csv")
    case = tests.query('market=="SPX" & mode=="C" & fall==10 & bounce_rule==50 & sample=="1950+" & method=="A"')
    assert np.isclose(case.p8of9_low.item(), p) and np.isclose(case.p8of9_high.item(), p)
    turns = pd.read_csv(C / "t01_year_legs.csv")
    g = turns.assign(growth=1+turns.leg_pct/100).groupby(['event_id', 'window'])
    assert np.allclose((g.growth.prod()-1)*100, g.full_pct.first(), atol=2e-5)
    print(f"Breakouts {len(q)}, resolved {len(done)}, E {done.p_A.sum():.5f}, p(8+) {p:.6f}")


def claim_two(s):
    """Recreate SPX NR7 using a second implementation and reprice all SPX cash events."""
    x = daily("^GSPC")
    c = x.close
    r = (x.high - x.low).where((x.high > x.low) & c.between(x.low, x.high))
    small = r.rolling(7).apply(lambda a: float(np.all(a[:-1] > a[-1])), raw=True).shift()
    nr = small.eq(1) & c.gt(x.high.shift())
    book = pd.read_csv(C / 't02_events_SPX.csv', parse_dates=['signal','entry'])
    sub = book[(book.rule == "d7") & (book.side == "long")]
    assert set(sub.signal) == set(c.index[nr])
    cash = book[(book.symbol == "^GSPC") & (book.clock == 'close')].copy()
    assert (cash.signal == cash.entry).all()
    for h in (1, 2, 5, 10, 21, 63):
        good = cash[cash[f"net_bp{h}"].notna()]
        f = (c.shift(-h)/c-1).reindex(good.signal).values
        expected = f * np.where(good.side == 'long', 1, -1) * 1e4 - good.cost_bp
        assert np.allclose(expected, good[f"net_bp{h}"], atol=5e-5)
    legs = pd.read_csv(C / 't02_turns.csv')
    calc = (1 + legs.entry_turn_bp/1e4) * (1 + legs.turn_exit_bp/1e4)
    assert np.allclose((calc-1)*1e4, legs.full_bp, atol=.001)
    print(f"Cash SPX signals {len(cash)}, NR7 up {len(sub)}, split paths {len(legs)}")


def claim_three(s):
    panel = pd.read_csv(C / 't03_monthly.csv', parse_dates=['entry', 'h6_release'])
    a = panel[panel.mode_id == 'archive_eom'].copy()
    assert a.iloc[-1].month == '2026-11' and pd.isna(a.iloc[-1].entry)
    assert ((a.entry >= a.h6_release) | a.entry.isna()).all()
    assert np.allclose(a.debit_usd_mn / (10 * a.m2_usd_bn), a.ratio_pct)
    f = pd.read_csv(C / 't03_windows.csv', parse_dates=['entry', 'exit'])
    g = f[f.status == "complete"]
    entry = s.index.get_indexer(g.entry)
    end = s.index.get_indexer(g.exit)
    assert min(entry) >= 0 and (end-entry == g.horizon).all()
    assert np.allclose(100*(s.to_numpy()[end]/s.to_numpy()[entry]-1)-.05, g.long_net_pct)
    assert np.allclose(g.long_net_pct+g.hedge_net_pct, -.10, atol=1e-5)
    leg = pd.read_csv(C/'t03_legs.csv')
    by = ['mode_id', 'month', 'horizon']
    gross = leg.assign(growth=1+leg.gross_pct/100).groupby(by).growth.prod()
    gross = gross.reindex(g.set_index(by).index).values
    assert np.allclose((gross-1)*100, g.gross_pct, atol=1e-5)
    # Reweight controls from scratch after each deletion under both entry clocks.
    for clock, file in [('archive_eom','t03_influence'),('archive_21d','t03_fast_influence')]:
        d = panel.loc[panel.mode_id==clock,['month','price_state','ratio_10']]
        t = g[g.mode_id==clock].merge(d.dropna(),on='month',validate='many_to_one')
        for r in pd.read_csv(C/(file+'.csv')).itertuples():
            pool = t[(t.horizon==r.horizon)&(t.month!=r.excluded_observation)]
            events = pool[pool.ratio_10==True]
            weights = events.price_state.value_counts(normalize=True)
            controls = pool[pool.price_state.isin(weights.index)]
            assert len(events)==r.n and len(controls)==r.matched_n and len(pool)==r.base_n
            for col in ['long_net_pct','worst_from_entry_pct']:
                recomputed = sum(w*controls.loc[controls.price_state==k,col].mean()
                                 for k,w in weights.items())
                assert np.isclose(recomputed,getattr(r,'matched_mean_'+col),atol=1e-6)
                assert np.isclose(events[col].mean(),getattr(r,'mean_'+col),atol=1e-6)
    bounds = pd.read_csv(C/'credit_release_bounds.csv')
    snapshots = pd.read_csv(C/'credit_snapshots.csv')
    merged = snapshots.merge(bounds,on='month',validate='many_to_one')
    assert len(merged)==12 and merged.different_months.eq(0).all()
    assert (pd.to_datetime(merged.archive_time_utc,utc=True) <
            pd.to_datetime(merged.h6_scheduled_utc,utc=True)).all()
    assert np.allclose(bounds.spx_entry,s.reindex(pd.to_datetime(bounds.entry_at_close)))
    assert bounds.loc[bounds.cross10,'entry_at_close'].tolist()==['2026-12-22']
    print(f"Monthly vintages {len(a)}, repriced {len(g)}, latest release {a.h6_release.max().date()}")


if __name__ == "__main__":
    provenance()
    sp = daily('^GSPC').close
    assert sp.index.max() == END
    claim_one(sp)
    claim_two(sp)
    claim_three(sp)
