"""Offline checks of the published UK cells, calendar, clocks and note."""
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import t as student


def main():
    out = Path(__file__).resolve().parents[2] / "i01"
    x = pd.read_csv(out / "events.csv", parse_dates=["date", "entry", "exit", "pre"])
    d = pd.read_csv(out / "summary.csv")
    c = pd.read_csv(out / "minute_checks.csv")
    p = pd.read_csv(out / "payoff.csv")
    text = (out / "note.md").read_text()
    ids = {asset + "_" + cut + ca for asset in ("eurgbp", "gbpusd", "uk2y")
           for cut in ("up", "up1", "up2", "flat", "down", "down1", "down2")
           for ca in ("", "_ca", "_no_ca")}
    assert set(d.variant) == ids and len(d) == len(ids)*4
    assert not d.duplicated(["variant", "sample"]).any()
    assert not x.duplicated(["variant", "date"]).any()
    assert x.pre.lt(x.date).all() and x.exit.eq(x.date).all()
    assert x.current_account_row.eq(x.date.ne("2011-10-05")).all()
    assert (x.final_qoq-x.prior_qoq).round(1).eq(x.revision_pp).all()
    np.testing.assert_allclose(x.direction*x.gross-x.cost, x.net, atol=1e-9)
    assert x.variant.str.startswith("eurgbp_").eq(x.direction.eq(-1)).all()
    fx = x[x.unit.eq("%")]
    rates = x[x.unit.eq("bp")]
    assert rates.cost.eq(1.).all() and rates.entry.eq(rates.pre).all()
    assert fx.entry.eq(fx.exit).all()
    np.testing.assert_allclose(fx.gross*1.2, fx.gross_pips*fx.cost, atol=1e-9)
    for r in fx.drop_duplicates("date").itertuples():
        release = pd.Timestamp(f"{r.date:%F} {r.clock_sgt}", tz="Asia/Singapore")
        assert release.tz_convert("Europe/London").strftime("%H:%M") == r.stratum
        start = release + pd.Timedelta(minutes=30)
        assert start.tz_convert("UTC").strftime("%H:%M") == r.entry_utc
        close = pd.Timestamp(f"{r.date:%F} {r.exit_utc}", tz="UTC")
        assert close.tz_convert("America/New_York").strftime("%H:%M") == "17:00"
    for asset in ("EURGBP", "GBPUSD"):
        a = c[c.asset.eq(asset)]
        events = a[a.role.eq("event")]
        assert len(events) == 79 and events.loc[events.failure.notna(), "date"].tolist() == ["2010-07-12"]
        good = a[a.role.eq("control") & a.failure.isna()]
        assert len(good) == 1200 and not good.date.isin(events.date).any()
        assert good.gbp_bar_lag.between(1, 5).all()
        if asset == "EURGBP":
            assert good.eur_bar_lag.between(1, 5).all()
    for rec in d.itertuples():
        v = x[x.variant.eq(rec.variant)].sort_values("date")
        active = v[v.era.eq("main")]
        held = active.tail(int(np.ceil(len(active)*.3)))
        assert set(held.date) == set(v.loc[v["sample"].eq("holdout"), "date"])
        y = active if rec.sample == "main" else v[v["sample"].eq(rec.sample)]
        assert len(y) == rec.n and y.net.gt(0).sum() == rec.hits
        if not rec.n:
            assert np.isnan(rec.mean)
            continue
        np.testing.assert_allclose([y.net.mean(), y.net.median(), 100*rec.hits/rec.n],
                                   [rec.mean, rec.median, rec.hit_pct], atol=1e-9)
        if rec.n >= 2:
            # Separated quarters collapse the seven-day HAC to the usual mean SE.
            assert y.entry.diff().dropna().dt.days.min() > 7
            t = y.net.mean() / y.net.sem()
            np.testing.assert_allclose([y.net.sem(), t, student.sf(t, rec.n-1)],
                                       [rec.se, rec.t, rec.p], atol=1e-9)
        for method in ("matched", "shuffle"):
            assert getattr(rec, method+"_draws") == 1000
            lower = getattr(rec, method+"_below")
            ties = getattr(rec, method+"_tied")
            assert np.isclose(getattr(rec, method+"_rank"), (lower + .5*ties)/10)
            assert np.isclose(getattr(rec, method+"_p"), (1001-lower)/1001)
    held = d[d["sample"].eq("holdout")].set_index("variant")
    for asset in ("eurgbp", "gbpusd"):
        for bucket in ("up2", "up1", "flat", "down1", "down2"):
            row = held.loc[f"{asset}_{bucket}"]
            expected = f"{row.hits}/{row.n} · {row['median']:+.3f}%".replace("-", "−")
            assert expected in text, expected
    p1 = p[p.variant.eq("eurgbp_up1") & p["sample"].eq("holdout")].iloc[0]
    assert round(p1.gross_break_even, 2) == 6.18 and round(p1.payoff_ratio, 2) == .76
    u = x[x.variant.eq("eurgbp_up") & x["sample"].eq("holdout")]
    assert round(100*u.loc[u.revision_pp.gt(.1), "net"].sum()/u.net.sum(), 1) == 92.6
    assert (u.date == u.date + pd.offsets.BQuarterEnd(0)).all() and u.entry_utc.eq("06:30").all()
    with Image.open(out.parent / "charts/i01_gdp.png") as png:
        assert png.size == (1680, 879)
        png.verify()
    print("UK verified: 63 variants, 252 sample rows, both nulls, release clocks and note")


if __name__ == "__main__":
    main()
