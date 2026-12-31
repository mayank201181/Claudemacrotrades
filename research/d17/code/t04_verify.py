"""Read-only checks against D16 and D17 outputs. Run from research/d17."""
from math import comb, prod
import json
import numpy as np
import pandas as pd
from t04_inputs import ALL, AUDIT, C, D, d16, move
from t04_diagnostics import read_cases


def read(name, **kwargs):
    return pd.read_csv(C / f"t04_{name}.csv", **kwargs)


def near(a, b):
    np.testing.assert_allclose(a, b, rtol=1e-7, atol=1e-7)


def verify_tails(x, result):
    """Integer count of admissible labelings independent of the test engine."""
    for label, hit in (("nonwiden", x.delta.le(0)), ("narrow", x.delta.lt(0))):
        n, k, j, observed = len(x), int(hit.sum()), int(x.jan.sum()), int(hit[x.jan].sum())
        ways = sum(comb(k, h)*comb(n-k, j-h) for h in range(observed, j+1))
        pooled = ways/comb(n, j)
        dist, sizes = [1], []
        for year in x.year[x.jan]:
            total, yes = int(x.year.eq(year).sum()), int(hit[x.year == year].sum())
            sizes.append(total)
            dist = [u*(total-yes)+v*yes for u, v in zip(dist+[0], [0]+dist)]
        assert sum(dist) == prod(sizes)
        conditional = sum(dist[observed:])/sum(dist)
        for key, p in (("pool", pooled), ("year", conditional)):
            near(result[f"{label}_{key}_p"], p)
            near(result[f"{label}_{key}_p_adjusted"], min(1, p*216))


def run():
    f = read_cases()
    assert not f.duplicated(["profile", "tenor", "month"]).any()
    dates = pd.to_datetime(f.start)
    for h in [1, 4, 5, 6]:
        assert (ALL[ALL.get_indexer(dates)+h] == pd.to_datetime(f[f"S{h}"])).all()
    assert f[f.jan].last_dec_close.eq(f[f.jan].start).all()
    assert f[f.jan & f.start_bp.notna()].to_turn_bp.eq(0).all()
    assert f[f.status == "pending"].bp5.isna().all()
    assert f[f.status == "pending"].d16_gate.isna().all()
    assert f[f.series.eq("No5y")].bp5.isna().all()
    ok = f.bp5.notna() & f.S1_S5_bp.notna()
    near(f.loc[ok, "bp1"]+f.loc[ok, "S1_S5_bp"], f.loc[ok, "bp5"])
    # An isolated blank invalidates endpoints on either side, even if both look valid.
    artificial = pd.Series([1, 2, np.nan, 3, 4, 5, 6, 7, 8])
    near(move(artificial, 5, [0, 1, 2, 3]), [np.nan, np.nan, np.nan, 5])
    paths = d16("paths")
    for n in [10, 30]:
        x = f[(f.profile == "D16_clock") & (f.tenor == n)]
        r = paths[(paths.asset == f"Swap{n}") & (paths.kind != "Labor")]
        for field in ["series", "month", "start", "S1", "S5", "jobs_5"]:
            assert list(x[field]) == list(r[field])
        near(x.bp5, r.bp5)
    x = f[(f.profile == "D16_clock") & f.tenor.eq(10) & f.d16_gate & f.bp5.notna()]
    assert list(x.loc[x.jan, "year"]) == [2002, 2005, 2007, 2010, 2011, 2013, 2016, 2017, 2018, 2021, 2023]
    assert [len(x), x.bp5.gt(0).sum(), len(x[~x.jan]), x[~x.jan].bp5.gt(0).sum()] == [125, 56, 114, 55]
    near(x[x.jan].bp5, [-10, -4, -2, -5, -1, 0, 0, -3.32, -1.85, .03, -1.15])
    assert read("prior_search").nonempty_January_tails.sum() == 992
    tests, costs = read("tests"), read("costs")
    assert len(tests) == 54 and len(costs) == 4*len(tests) and tests.bonferroni_tests.eq(216).all()
    assert tests.filter(like="_adjusted").min(axis=None) > .76
    for _, row in tests.iterrows():
        t, profile, field = int(row.tenor), row.profile, row.outcome
        if profile == "direct_CMT30":
            x = f[(f.tenor == 30) & (f.profile == "D16_clock") & ~f.proxy_30y]
        else:
            x = f[(f.tenor == t) & (f.profile == profile)]
        if row.gate != "ungated":
            w = 40 if row.gate == "MA40_jobs" else 60 if row.gate == "MA60_jobs" else 50
            offset = {"plus5_jobs": 5, "minus5_jobs": -5}.get(row.gate, 0)
            x = x[x[f"distance_10y_MA{w}_bp"] > offset]
            if row.gate != "UST_only":
                x = x[x.jobs_date.le(x.S5) & x.jobs_date.gt(x.start)]
        x = x[x[field].notna()].assign(delta=lambda v: v[field])
        assert x.jan.any()
        verify_tails(x, row)
        checks = costs[(costs.profile == profile) & (costs.tenor == t) &
                       (costs.gate == row.gate) & (costs.outcome == field)]
        assert sorted(checks.round_trip_bp.tolist()) == [0, .25, .5, 1]
        for prefix, values in (("jan", x[x.jan].delta), ("other", x[~x.jan].delta), ("all", x.delta)):
            assert row[prefix+"_n"] == len(values)
            assert row[prefix+"_narrower"] == (values < 0).sum()
            assert row[prefix+"_wider"] == (values > 0).sum()
            near(row[prefix+"_median_change_bp"], values.median())
            for _, r in checks.iterrows():
                net = -values-r.round_trip_bp
                near(r[prefix+"_net_mean_bp"], net.mean())
                near(r[prefix+"_net_median_bp"], net.median())
                assert r[prefix+"_net_wins"] == (net > 0).sum()
    audits = read("audit")
    for _, g in audits.groupby("market"):
        assert list(pd.to_datetime(g.date)) == list(AUDIT)
        assert (g.status.eq("observed") == g.value.notna()).all()
    assert read("5y_quality").duplicates_1m_3m_6m.sum() == 1286
    latest = read("today").iloc[-1]
    near([latest.y10_pct, latest.MA50_pct, latest.next_close_must_exceed_pct], [5.06, 4.9902, 4.98693878])
    t = read("deal_cases")
    w = read("deal_windows").set_index("month")
    near(t[t.corporate].groupby("month")["size"].sum()/1e9, w.observed_USD_bn)
    near(w.loc[["2025-01", "2026-01"], "observed_USD_bn"], [20.3, 23.0])
    assert read("issuance").in_S1_S5.eq(True).sum() == 4
    data = json.loads((D / "notes/t04_result.json").read_text())
    assert (data["topic"], data["n"], data["grade"]) == (4, 11, "D")
    assert (D / "charts/t04_entry.png").stat().st_size > 10000
    print("D17 topic 4 verified. D16 timing, 216 exact tests, costs, blanks, controls and issue sample.")


if __name__ == "__main__":
    run()
