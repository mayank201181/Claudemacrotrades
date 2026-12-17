"""Reconcile the 17 Dec scan, using only the dated ledgers. No network I/O."""
from datetime import date
from pathlib import Path
import json
import re

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CUT = "2026-12-16"
TODAY = "2026-12-17"


def read(name):
    return pd.read_csv(HERE / name)


def hikes():
    h = read("t1_events.csv")
    assert len(h) == 230 and h.bank.nunique() == 7
    assert h.passes.equals(h.priced_pct.ge(70))
    for row in h.loc[h.price_date.notna()].itertuples():
        assert row.price_date < row.decision <= CUT
    q = h.loc[h.passes]
    assert not q.duplicated(["bank", "decision"]).any()
    for leg in ("fx", "y2", "noon_fx"):
        for n in (0, 1, 5):
            d = q[f"{leg}_{n}_date"].dropna()
            assert (q.loc[d.index, f"{leg}_pre_date"] < d).all() and d.max() <= CUT
    known = q[q.press_date.notna()]
    delta = pd.to_datetime(known.press_date) - pd.to_datetime(known.decision)
    assert delta.dt.days.eq(1).all() and known.press_src.notna().all()
    uk = q.loc[(q.bank == "BoE") & (q.reference == "BoE OIS 1m − SONIA")]
    assert (h.priced_pct.count(), len(q), len(known)) == (221, 173, 43)
    assert known.press.isin(["dovish", "hawkish"]).sum() == 34
    assert len(uk) == 15 and uk.fx_1_pct.lt(0).sum() == 12
    assert round(uk.fx_1_pct.median(), 2) == -.89
    assert round(uk.fx_0_to_1_pct.median(), 2) == -.46
    assert uk.gbpeur_1_pct.lt(0).sum() == 13 and uk.fx_0_to_1_pct.lt(0).sum() == 11
    assert np.allclose(uk.fx_0_to_1_pct, 100 * ((100 + uk.fx_1_pct)/(100 + uk.fx_0_pct) - 1))
    band = uk[uk.priced_pct.le(100)]
    assert len(band) == 9 and band.fx_1_pct.lt(0).all()
    assert round(band.priced_pct.min(), 1) == 79.3
    quarter = uk[uk.hike_bp.eq(25)]
    separate = uk[~uk.decision.isin(h.loc[h.bank.eq("ECB"), "decision"])]
    for g, n, counts, medians in [(quarter, 10, [7, 8], [-.59, -.19]),
                                 (separate, 13, [10, 11], [-.64, -.32])]:
        legs = g[["fx_1_pct", "gbpeur_1_pct"]]
        assert len(legs) == n and legs.lt(0).sum().tolist() == counts
        assert legs.median().round(2).tolist() == medians
    jp = q.loc[(q.bank == "BoJ") & q.decision.ge("2025")]
    assert len(jp) == 4 and jp.y2_5_bp.gt(0).all() and jp.fx_5_pct.lt(0).sum() == 3
    assert np.isclose(jp.y2_5_bp.median(), 4.65)
    print("1  Hikes screened / priced / qualifying / next-day reports",
          len(h), h.priced_pct.count(), len(q), len(known))


def asia():
    a = read("t2_events.csv")
    now = a[a.date.eq(TODAY)].set_index("bank")
    assert now.move_bp.to_dict() == {"BSP": 25, "CBC": 12.5} and now.surprise_bp.eq(0).all()
    prior = a[a.date.lt(TODAY) & a.date.notna()]
    assert not prior.duplicated(["bank", "date"]).any()
    assert len(prior) == 200 and prior.median_bp.count() == 16 and prior.surprise_bp.abs().gt(0).sum() == 5
    assert (100 * (now.eq_0 / now.eq_prior - 1)).round(2).to_dict() == {"BSP": .68, "CBC": 3.80}
    known = a[a.median_bp.notna()]
    assert known.poll_source.notna().all()
    assert np.allclose(known.surprise_bp, known.move_bp - known.median_bp)
    for k in ("fx", "eq"):
        for n in (1, 5):
            move = f"{k}_{n}_pct"
            assert a.loc[~a.index.isin(prior.index), move].isna().all()
            assert np.allclose(prior[move], 100 * (prior[f"{k}_{n}"]/prior[f"{k}_prior"] - 1),
                               atol=0.000002)
    h = prior[(prior.bank == "BSP") & (prior.move_bp > 0)]
    joint = h.fx_5_pct.gt(0) & h.eq_5_pct.lt(0)
    assert joint.groupby(h.date.str.startswith("2026")).sum().to_dict() == {False: 6, True: 4}
    assert h.date.str.startswith("2026").sum() == 4 and len(h) == 23
    assert len(h[h.move_bp == 25]) == 14 and round(h[h.move_bp == 25].eq_5_pct.median(), 2) == .68
    print("2  Past decisions / dated / poll medians / surprises",
          len(a) - len(now), len(prior), prior.median_bp.count(), prior.surprise_bp.abs().gt(0).sum())


def oil():
    b = read("t3_brent.csv")
    u = b[b.session_weight.eq(1)]
    assert (len(b), len(u), u.positive_d0.sum()) == (145, 101, 65)
    assert u.d0_date.is_unique and u.d0_date.max() == CUT
    assert u.positive_d0.eq(u.d0_usd > u.prior_usd).all()
    for n in (0, 1, 5, 20):
        x = b.dropna(subset=[f"d{n}_pct"])
        assert np.allclose(x[f"d{n}_pct"], 100 * (x[f"d{n}_usd"]/x.prior_usd - 1), atol=1.e-6)
        assert x[f"d{n}_date"].max() <= CUT
    for n in (5, 20):
        complete = u.positive_d0.eq(1) & u[f"d{n}_pct"].notna()
        last, ever = u[f"reversed_at_{n}"], u[f"reversed_by_{n}"]
        assert last.notna().equals(complete) and ever.notna().equals(complete)
        assert last[complete].eq(u.loc[complete, f"d{n}_usd"] <= u.loc[complete, "prior_usd"]).all()
        assert (last[complete] <= ever[complete]).all()
        expected = {5: (63, 33, 26), 20: (55, 39, 26)}
        assert (complete.sum(), ever.sum(), last.sum()) == expected[n]
        print(f"3  Report sessions {len(u)}, positive complete / by +{n} / at +{n}",
              int(complete.sum()), int(ever.sum()), int(last.sum()))
    x = u.loc[u.d0_date.eq("2026-12-15")].iloc[0]
    assert (x.prior_usd, x.d0_usd, x.d1_usd, x.positive_d0) == (84.78, 83.17, 86.18, 0)


def chips():
    a = read("t4_episodes.csv")
    assert a.low.le(a.peak * .80 + 1.e-9).all()
    assert a.signal_close.ge(a.low * 1.05 - 1.e-9).all()
    assert (a.oas_to < a.signal).all() and (a.end_or_cut <= CUT).all()
    assert (a.signal.iloc[1:].to_numpy() > a.end_or_cut.iloc[:-1].to_numpy()).all()
    done = a[a.outcome != "open"]
    assert len(done) == 85 and done.outcome.eq("lower_low").sum() == 50
    assert a.iloc[-1].outcome == "open" and a.iloc[-1].sessions == 16
    comparable = done[done.oas_change_bp.gt(0) & done.sessions.gt(a.iloc[-1].sessions)]
    assert len(comparable) == 14 and comparable.outcome.eq("lower_low").sum() == 8
    print("4  Resolved / still open / wider HY and survived through +16", len(done), len(a)-len(done), len(comparable))


def expiry():
    all_years = read("t5_windows.csv")
    a = all_years[all_years.year < 2026]
    assert a.year.tolist() == list(range(2000, 2026))
    assert np.allclose(a.both_spx_pct, (1 + a.week1_spx_pct/100)*(100 + a.week2_spx_pct) - 100)
    assert np.allclose(a.both_vix_pts, a.week1_vix_pts + a.week2_vix_pts)
    assert a.below_sma50.eq(a.gap_pct.lt(0)).all()
    assert all_years.iloc[-1].gap_pct < a.gap_pct.min()
    x = a[a.below_sma50]
    assert (len(x), x.week1_spx_pct.gt(0).sum(), x.both_spx_pct.gt(0).sum()) == (6, 2, 5)
    assert a.loc[~a.below_sma50, "week1_spx_pct"].gt(0).sum() == 16
    print("5  Completed expiries / below 50-session average", len(a), len(x))


def dollar():
    a = read("t6_annual.csv")
    assert a.groupby("entry_year").USD_vs_or_index.nunique().eq(10).all()
    assert len(a) == 210 and set(a.entry_year) == set(range(2005, 2026))
    for key in ("entry", "dec_last", "jan_10"):
        assert a.groupby("entry_year")[key].nunique().eq(1).all()
    assert (a.entry <= a.entry_year.astype(str) + "-12-17").all()
    gaps = a.USD_vs_or_index.eq("CNH") & a.entry_year.lt(2011)
    r = a[["usd_to_dec_last_pct", "usd_to_jan_10_pct"]]
    assert r[gaps].isna().all().all() and r[~gaps].notna().all().all()
    jan = a.groupby("USD_vs_or_index").usd_to_jan_10_pct
    assert (jan.get_group("AUD").lt(0).sum(), jan.get_group("DXY").lt(0).sum()) == (17, 10)
    assert round(jan.get_group("AUD").median(), 2) == -1.01
    print("6  Instrument-years / realised spot returns", len(a), int(r.count().sum()))


def rates():
    signals, meetings = read("t7_signals.csv"), read("t7_meetings.csv")
    assert signals.dy2_prior5.le(-15).all() and signals.shape[0] == meetings.n_signals.sum() == 330
    assert (signals.signal < signals.next_fomc).all()
    assert (signals.next_bp.gt(0).sum(), signals.next_bp.count()) == (104, 329)
    first = signals.drop_duplicates("next_fomc").dropna(subset=["next_bp"])
    post = first[first.prev_bp > 0]
    assert (len(post), post.next_bp.gt(0).sum()) == (25, 18)
    assert (post.dy2_20.median(), post.dslope_20.median()) == (10, -4)
    assert post.dslope_20.lt(0).sum() == 18
    assert (post.dslope_20.lt(0) & post.next_bp.gt(0)).sum() == 15
    span = post[post.start_5 < post.prev_fomc]
    assert (len(span), span.next_bp.gt(0).sum(), span.dslope_20.median()) == (11, 7, -7)
    print("7  Signals / scored FOMCs with signals / previous vote hiked", len(signals), len(first), len(post))


def orders():
    a = read("t8_monthly.csv").set_index("month")
    for start, n, now in [("2017-01", 118, 49.9), ("2024-08", 27, 72.3)]:
        z = a.loc[start:"2026-11"]
        cols = ["tw_exports_yoy", "kr_1_20_yoy", "sox_yoy"]
        x = np.column_stack([np.ones(n+1), z[cols].values])
        y = z.tw_orders_yoy.values
        assert len(y) == n+1 and np.isnan(y[-1]) and not np.isnan(y[:-1]).any()
        m = x[:-1]
        beta = np.linalg.solve(m.T @ m, m.T @ y[:-1])
        rmse = np.sqrt(np.mean((m @ beta - y[:-1])**2))
        assert round(x[-1] @ beta, 1) == now
        assert round(rmse, 1) == (9.6 if n == 118 else 8.2)
        print("8  Start / fitted months / estimate / in-sample RMSE", start, n, now, round(rmse, 1))


def files():
    root = HERE.parent
    digest = json.loads((root / "codex_research.json").read_text())
    assert len(digest) == len({row["topic"] for row in digest}) == 8
    for row in digest:
        assert set(row) == {"topic", "headline", "n", "caveat", "assets", "as_of"}
        assert all(row.values()) and type(row["n"]) is int and row["n"] > 0
        assert isinstance(row["assets"], list) and row["as_of"] in (CUT, TODAY)
        date.fromisoformat(row["as_of"])
    text = (root / "stands_out.md").read_text()
    sections = re.split(r"(?m)^## [1-8]\. ", text)
    assert len(sections) == 9 and 1 <= sections[0].count("\n- ") <= 8
    for i, part in enumerate(sections[1:], 1):
        assert f"](charts/t{i}_" in part and "\n|---" in part
    assert "## Sources wanted" in text
    for f in (root / "stands_out.md", HERE / "README.md"):
        for path in re.findall(r"\]\((?!https?://)([^)]+)\)", f.read_text()):
            local = path.split("#")[0]
            if local:
                assert (f.parent / local).is_file(), path
    print("Eight digest entries, eight illustrated sections and all internal exhibit links checked.")


if __name__ == "__main__":
    for check in [hikes, asia, oil, chips, expiry, dollar, rates, orders, files]:
        check()
