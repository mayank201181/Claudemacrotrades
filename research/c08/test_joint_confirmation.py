"""Synthetic regressions for the joint desk comparison. No study cache required."""
from fractions import Fraction
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import joint_confirmation as jc


def tape(n):
    dates = pd.bdate_range(end=jc.desk.END, periods=n)
    values = np.arange(n) + 100.0
    return pd.DataFrame(dict(close=values, available=dates), index=dates)


def reports(releases, signs):
    return {side: releases if not side else releases[signs == side] for side in (0, 1, -1)}


@pytest.mark.parametrize("tenor", jc.TENORS)
def test_close_eligibility_and_delayed_publication(tenor):
    data = tape(tenor+1)
    data.loc[data.index[-1], "close"] = 105.0
    w = jc.market(data, tenor, False)
    assert w.move[0] == w.threshold == 5
    data.loc[data.index[-1], "close"] = 100.25
    w = jc.market(data, tenor, True)
    assert w.move[0] == w.threshold == .25
    data.loc[data.index[-1], "available"] += pd.Timedelta(days=7)
    w = jc.market(data, tenor, True)
    assert w.maturity[0] == w.end[0]+7
    data.loc[data.index[-1], "available"] += pd.Timedelta(days=1)
    assert len(jc.market(data, tenor, True).start) == 0
    data = tape(tenor+1)
    data.loc[data.index[8], "available"] = pd.NaT
    assert len(jc.market(data, tenor, False).start) == 0
    data = tape(tenor+1)
    data.loc[data.index[0], "close"] = 0.0
    assert len(jc.market(data, tenor, True).start) == 0
    data = tape(tenor+9)
    data = data.drop(data.index[1:9])
    assert len(jc.market(data, tenor, True).start) == 0
    assert len(jc.market(tape(tenor), tenor, True).start) == 0


@pytest.mark.parametrize("tenor", jc.TENORS)
def test_lead_entry_is_open_expiry_is_inclusive(tenor):
    m = jc.market(tape(tenor+1), tenor, False)
    s, e = m.start[0], m.end[0]
    n = 1 if tenor == 21 else 2
    def history(stamps, signs):
        return jc.History(m, reports(np.array(stamps), np.array(signs)), tenor, 1, 1)
    assert not len(history([s,e+1], [1,1]).start)
    assert not len(history([s,e+1] if n == 1 else [e], [1,1] if n == 1 else [1]).start)
    z = history([s, *range(e-n+1, e+1), e+1], [1, *([0]*n), 1])
    assert list(z.b) == [0]
    z = history(list(range(e-n+1,e+1)), [0]*(n-1)+[1])
    assert list(z.b) == [1]


def test_integer_attribution_preserves_exact_ties():
    # Hand-constructed counts with genuinely different marginals.
    full = [[100, 20, 20, 4], [100, 20, 20, 4], [100, 20, 20, 4], [100, 30, 20, 6]]
    recent = [[50, 10, 10, 4], [50, 20, 10, 4], [50, 15, 10, 4], [50, 10, 10, 2]]
    assert list(jc.classify(full, recent)) == [1, -1, 0, 0]
    r = jc.desk.rng_for("joint_synthetic_fractions")
    for _ in range(100):
        n, m = r.integers(500, 50000), r.integers(100, 400)
        observations = r.integers(0, 2, size=(2, n))
        def counts(z):
            return np.array([z.shape[1], *z.sum(axis=1), z.prod(axis=0).sum()])
        f, c = counts(observations), counts(observations[:, -m:])
        den, dj, legs, excess = jc.contributions(f, c)
        joint = Fraction(int(c[3]), int(m)) - Fraction(int(f[3]), int(n))
        ind = Fraction(int(c[1]*c[2]), int(m*m)) - Fraction(int(f[1]*f[2]), int(n*n))
        assert Fraction(int(dj), int(den)) == joint
        assert Fraction(int(legs), int(den)) == ind
        assert Fraction(int(excess), int(den)) == joint - ind


@pytest.mark.parametrize("tenor", jc.TENORS)
def test_prefix_invariance_and_maturity(tenor):
    n = 1200
    data = tape(n)
    d = jc.desk.dayno(data.index)
    data.close = 150 + 20*np.sin(np.arange(n)/19)
    delayed = 800
    data.loc[data.index[delayed], "available"] += pd.Timedelta(days=5)
    days = d[delayed:delayed+10]
    ann = jc.appointment(days)
    pub = d[::14]
    rel = reports(pub, np.sign(np.sin(np.arange(len(pub))/5)))
    h = jc.History(jc.market(data, tenor, False), rel, tenor, 1, 1)
    ok, s, e = h.bounds(days, ann)
    assert ok.all() and (h.ready[e-1] < days).all() and (h.ready[e] >= days).all()
    for i, day in enumerate(days):
        released = data.loc[data.index < pd.Timestamp(np.datetime64(int(day), "D"))]
        old = {k: x[x < day] for k, x in rel.items()}
        g = jc.History(jc.market(released, tenor, False), old, tenor, 1, 1)
        _, ss, ee = g.bounds(days[i:i+1], ann[i:i+1])
        assert (ss[0], ee[0]) == (s[i], e[i])
        assert g.changes(ss, ee)[0] == h.changes(s, e)[i]
    snapshot = h.snapshot(s[-1], e[-1])
    assert snapshot["J_full"] == np.mean(h.a[:e[-1]] * h.b[:e[-1]])
    assert snapshot["J_cond"] == np.mean(h.a[s[-1]:e[-1]] * h.b[s[-1]:e[-1]])
    assert np.isclose(snapshot["dJ"]*100, snapshot["legs_pp"] + snapshot["correl_pp"])


def test_matched_success_midrank_and_v1_replay():
    dates = np.arange(0, 1000, 2)
    known = np.array([67, 67, 210, 540, 545, 700, 900])
    strata = dates % 7
    for mask in [dates % 6 == 0, dates >= 0, dates < 0, dates % 22 == 0]:
        v1 = jc.desk.placebo(dates, known, strata, mask, jc.desk.rng_for("joint_synth"))
        v2 = jc.matched(dates, known, strata, mask, jc.desk.rng_for("joint_synth"))
        np.testing.assert_allclose(v2[:4], v1, atol=0, rtol=0)
        if mask.all():
            assert v2[-1] == 50 and v2[-2] == 0
        elif mask.any():
            assert 0 <= v2[-1] <= 100
        else:
            assert np.isnan(v2[-1])


def test_twin_support_and_no_credit_at_same_day():
    base = SimpleNamespace(economy="XXX", family="equity10", instrument="EQ", event="peak",
                           proxy="EQ", period="2018+", desk="MA5", series="synthetic",
                           n_target_gap=0, n_phase_gap=0, n_release_gap=0)
    d = jc.desk.dayno(tape(2400).index)
    sessions = d[1200::4]
    n = len(sessions)
    fired = np.arange(n) % 3 == 0
    known = sessions[::36]
    pub = d[::16]
    rng = jc.desk.rng_for("desk_joint_test")
    tape_ = tape(2400)
    tape_.close = 100 + 12*np.sin(np.arange(len(d))/13)
    r = reports(pub, rng.choice([-1, 0, 1], size=len(pub)))
    h = jc.History(jc.market(tape_, 21, False), r, 21, 1, 1)
    sess = jc.Session(sessions, jc.appointment(sessions), fired, np.full(n, "risk"), known)
    x, y = jc.score(base, sess, r, 1, h, check_v1=False)
    assert x["n"] == y["n"] == int(fired.sum())
    assert x["n_hit"] == y["n_hit"] == sum(any(day < k <= day+63 for k in known) for day in sessions[fired])
    assert x["n_plus"] + y["n_plus"] <= x["n"]
    assert x["n_events"] == y["n_events"] == len(known)-1
    for ret in [x, y]:
        assert ret["hit_rate_plus"] <= ret["hit_rate"]
        assert ret["n_plus"] > 0 and ret["dJ"] > 0



def reference_windows(row, publications):
    """An independent clock from release stamps, rolling completeness and explicit publication scans."""
    import redteam
    source = next(key for key in ("markets", "fx", "fx_other") if row.proxy in redteam.tape(key))
    price = redteam.tape(source)[row.proxy].dropna()
    dates = price.index
    observed = dates.to_series()
    when = (pd.to_datetime(redteam.tape("markets_available")[row.proxy].reindex(dates))
            if source == "markets" else observed)
    t = row.tenor
    prior = observed.shift(t)
    elapsed = (when-observed).dt.days
    ok = elapsed.between(0, 7).rolling(t+1).sum().eq(t+1)
    ok &= observed.diff().dt.days.rolling(t).max().le(7)
    ok &= price.ne(0) & price.shift(t).ne(0)
    cal = np.busday_count(dates[:-t].to_numpy(dtype="datetime64[D]"),
                          dates[t:].to_numpy(dtype="datetime64[D]")+1)
    ok.iloc[t:] &= (t+1) >= .8*cal
    maturity = (when-pd.Timestamp(0)).dt.days.rolling(t+1).max()
    start = prior[ok].to_numpy(dtype="datetime64[D]")
    end = observed[ok].to_numpy(dtype="datetime64[D]")
    sign = -row.direction if row.proxy.startswith("USD") and len(row.proxy) == 6 else row.direction
    arrived = np.zeros(len(start), dtype=int)
    aligned = np.zeros(len(start), dtype=bool)
    for r in publications.itertuples():
        present = (start < np.datetime64(r.available, "D")) & (end >= np.datetime64(r.available, "D"))
        arrived += present
        if r.direction == sign:
            aligned |= present
    keep = arrived >= (1 if t == 21 else 2)
    if row.proxy.endswith("2Y"):
        hit = row.direction*price.diff(t) >= .25 - 1e-15
    else:
        hit = row.direction*price.diff(t)/price.shift(t).abs()*100 >= 5
    return (start[keep], np.maximum.accumulate(maturity[ok].to_numpy()[keep]).astype("datetime64[D]"),
            hit[ok].to_numpy()[keep], aligned[keep])


def audit():
    """Run explicitly after scoring. Check random matched cells against independent dated calculations."""
    import hashlib
    import json
    import panel
    import redteam
    from joint_freeze import verify_v2
    verify_v2()
    base = jc.CACHE / "joint"
    data = pd.read_csv(base/"desk.csv", low_memory=False)
    sample = data[data.n_plus.gt(0) & data.n_free.gt(0) & data.n_events.gt(0)].sort_values(
        ["rho_id", "tenor", "arm"]).reset_index(drop=True)
    sample = sample.iloc[jc.desk.rng_for("v2_desk_audit").choice(len(sample), size=25, replace=False)]
    leads = pd.read_csv(jc.ROOT/"lead_calendar.csv.gz", parse_dates=["available"])
    phases = pd.read_csv(jc.ROOT/"phase_changes.csv.gz", parse_dates=["date"], keep_default_na=False)
    events = panel.read_all()
    ledger = []
    for row in sample.itertuples(index=False):
        tag = (row.economy, row.family, row.instrument, row.event)
        support = panel.support(*tag, known=True).iloc[::-1].rolling(64).sum().eq(64)
        start, stop = jc.desk.ERAS[row.period]
        candidates = redteam.actions(row.proxy, row.desk).loc[start:stop-63*panel.DAY]
        candidates = candidates[support.reindex(candidates.index, fill_value=False)]
        labels = phases[phases.economy.eq(row.economy)].set_index("date").phase.sort_index()
        phase = labels.reindex(candidates.index - panel.DAY, method="ffill", fill_value="").to_numpy()
        news = leads[leads.series.eq(row.series) & leads.eligible.eq(1)]
        lags = redteam.day_gap(candidates.index, news.available)
        valid = (phase != "") & (((lags >= 30) & (lags <= 270)).sum(axis=1) >= 7)
        market_start, ready, a, b = reference_windows(row, news)
        earlier = (candidates.index-pd.DateOffset(years=1)).to_numpy(dtype="datetime64[D]")
        n_full = np.searchsorted(ready, candidates.index.to_numpy(dtype="datetime64[D]"))
        n_old = np.searchsorted(market_start, earlier)
        valid &= (n_old >= 2*row.tenor) & (n_full - n_old >= 2*row.tenor)
        fired = candidates.to_numpy()[valid] == row.direction
        days = candidates.index[valid]
        assert (len(days), int(fired.sum())) == (row.n_eligible, row.n)
        hit = np.zeros(len(days), dtype=bool)

        def rates(mask):
            return (int(mask.sum()), int(a[mask].sum()), int(b[mask].sum()), int((a[mask]&b[mask]).sum()))

        for i in np.flatnonzero(fired):
            before = ready < np.datetime64(days[i], "D")
            recent = before & (market_start >= np.datetime64(days[i]-pd.DateOffset(years=1), "D"))
            n, m, u, j = rates(before)
            k, v, w, r = rates(recent)
            assert min(k, n-k) >= 2*row.tenor
            d = Fraction(r,k)-Fraction(j,n)
            legs = Fraction(v*w,k*k)-Fraction(m*u,n*n)
            x = d - legs
            hit[i] = x > abs(legs) if row.arm == "excess" else legs > abs(x)
            if hit[i]:
                for suffix, mask in [("full", before), ("cond", recent)]:
                    jts = (a[mask]&b[mask]).astype(float)
                    p = jts.mean()
                    counts = rates(mask)
                    n = len(jts)
                    if 0 < p < 1:
                        weights = np.convolve(jts-p, np.ones(row.tenor))
                        eff = min(n, n**2*row.tenor*p*(1-p)/(weights @ weights))
                    else:
                        eff = np.nan
                    if str(days[i].date()) == row.asof:
                        assert counts == (row.n_full if suffix=="full" else row.n_windows,
                                          getattr(row,"a_"+suffix), getattr(row,"b_"+suffix),
                                          getattr(row,"j_"+suffix))
                        np.testing.assert_allclose(eff, row.neff_full if suffix=="full" else row.neff,
                                                   atol=1e-8, equal_nan=True)
        known = events[(events.economy==row.economy) & (events.family==row.family)
                       & (events.instrument==row.instrument) & (events.event==row.event)
                       & events.eligible.eq(1)].known.sort_values()
        span = redteam.day_gap(known, days)
        successes = (span > 0) & (span <= 63)
        seen = successes.any(axis=1)
        assert (int(hit.sum()), int(seen.sum()), str(days[hit][-1].date())) == (row.n_plus,row.n_events,row.asof)
        for include, n, coverage in [(fired, row.n_hit, row.hit_rate), (hit, row.n_plus_hit, row.hit_rate_plus)]:
            assert int(successes[:, include].any(axis=0).sum()) == n
            assert int(successes[:, include].any(axis=1).sum()) == round(coverage*row.n_events)
        strata = np.unique(phase[valid],return_inverse=True)[1]*12 + days.month.to_numpy()-1
        args = (*tag, row.proxy, row.period, row.desk, row.series, "joint", row.tenor, row.arm, "fires")
        placement = jc.desk.placebo(jc.desk.dayno(days[fired]), jc.desk.dayno(known[seen]),
                                    strata[fired], hit[fired], jc.desk.rng_for(*args))
        np.testing.assert_allclose(placement, [row.placebo_precision, row.placebo_hit, row.p, row.n_free],
                                   atol=1e-13, rtol=0)
        ledger.append((row.rho_id, row.tenor, row.arm, row.n, row.n_plus))
    report = dict(cells=len(ledger), decisions=sum(x[3] for x in ledger), filtered=sum(x[4] for x in ledger),
                  sha256=hashlib.sha256(json.dumps(ledger).encode()).hexdigest())
    print("PASS", report)
    return report


if __name__ == "__main__":
    audit()
