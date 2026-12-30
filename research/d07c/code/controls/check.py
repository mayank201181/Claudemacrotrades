"""Offline verification of the UK controls from dated, published rows."""
from itertools import combinations
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import t as student


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "controls"


def close(a, b):
    np.testing.assert_allclose(a, b, atol=2e-9, rtol=2e-9, equal_nan=True)


def read(name):
    return pd.read_csv(OUT / name, keep_default_na=True)


def test_calendar():
    d = read("ca.csv")
    assert len(d) == 79 and d.quarter.is_unique and d.date.is_monotonic_increasing
    assert (d.era.eq("main") == d.date.ge("2008")).all()
    close(d.revision_pp, d.final_qoq - d.prior_qoq)
    close(d.surprise_pp, d.final_qoq - d.archived_fc)
    for source in ("ca", "ff"):
        close(d[source + "_surprise_bn"], d[source + "_actual_bn"] - d[source + "_forecast_bn"])
    assert d[d.ca_surprise_bn.isna()].date.tolist() == ["2011-10-05", "2021-12-22"]
    assert d[d.quarter_end.ne(d.weekday_end)].date.tolist() == ["2018-03-29", "2024-03-28"]
    assert d.loc[d.revision_pp.gt(0), "current_account_row"].all()
    assert list(d.loc[d.revision_pp.gt(0) & d.date.ge("2021"), "ca_surprise_bn"]) == [
        6.7, 7., 10.3, 10., 15.1, -3.3, 4.768]
    news = read("large_news.csv")
    assert not d.revision_pp.eq(.2).any()
    cols = list(d.columns.intersection(news.columns))
    pd.testing.assert_frame_equal(news[cols], d.loc[d.revision_pp.ge(.3), cols].reset_index(drop=True))
    assert len(news) == 6 and news.clock.eq("07:00").all()
    assert news.inv_clock.between("07:00", "07:29").all()
    close(news.inv_actual, news.check_actual)
    overlap = news.check_forecast.notna()
    assert overlap.sum() == 3
    close(news.inv_forecast[overlap], news.check_forecast[overlap])
    close(news.inv_surprise_pp, news.inv_actual - news.inv_forecast)
    assert news.inv_surprise_pp.ge(0).all()
    assert news.both_news_conditions.equals(news.ca_surprise_bn.gt(0))
    assert news.both_news_conditions.equals(news.ff_surprise_bn.gt(0))
    assert news.loc[news.both_news_conditions, "date"].tolist() == [
        "2021-03-31", "2021-09-30", "2022-03-31", "2022-09-30"]
    h = read("early_months.csv")
    assert len(h) == 32 and not h.verified_release_day.any()
    close(h.subsequent_pp - h.prior_pp, h.change_pp)
    assert h[h.change_pp.gt(0) & h.minute_era].quarter.tolist() == ["2006Q1"]
    returns = read("finals.csv.gz")
    calendar = read("calendar.csv.gz")
    assert not calendar.date.isin(d.date).any()
    assert calendar[calendar.role.eq("quarter") & calendar.clock.eq("07:00") &
                    calendar.summer].date.tolist() == ["2025-03-31"]
    f = returns[returns.feed.eq("direct")].copy()
    for feed, rows in returns.groupby("feed"):
        assert rows.date.tolist() == d.date.tolist()
        assert rows[rows.net.isna()].date.tolist() == ["2010-07-12"]
        assert rows[rows.net.isna()].ny_lag.item() == 57
        assert rows[rows.net.notna()].entry_lag.eq(1).all()
        assert rows[rows.net.notna()].ny_lag.between(1, 5).all()
        valid = rows[rows.net.notna()]
        seg = valid[["pre_1540", "to_1600", "to_1620", "post_1620"]].sum(axis=1, min_count=4)
        close(seg, valid.gross)
        close(valid.gross - valid.cost, valid.net)
    x = pd.read_csv(ROOT / "uk" / "events.csv")
    assert x.date.tolist() == f[f.revision_pp.gt(0)].date.tolist()
    close(x.net, f[f.revision_pp.gt(0)].net)
    close(x.proxy_net, returns[returns.feed.eq("cross") & returns.revision_pp.gt(0)].net)
    return f, calendar


def test_monthly(f):
    m = read("monthly.csv.gz")
    assert len(m) == 1200 and not m.duplicated(["item", "date"]).any()
    assert m[m.conflict].net.isna().all() and m.conflict.sum() == 20
    assert m.loc[m.date.ge("2026-12-01"), "net"].isna().all()
    assert m[m.net.eq(0)].date.tolist() == ["2012-12-20", "2019-05-24", "2025-12-17"]
    assert m.loc[m.item.eq("cpi"), "revision"].dropna().eq(0).all()
    has_second = m.mirror_rev.notna()
    assert has_second.sum() == 1189
    close(m.revision[has_second], m.mirror_rev[has_second])
    for name, x in m.groupby("item"):
        s = -1 if name in ("claims", "unemp") else 1
        assert x.date.is_monotonic_increasing
        close(x["first"], x.actual.shift())
        close(x.previous - x.actual.shift(), x.revision)
        close(x.gbp_rev, s * x.revision)
        close(x.gbp_news, s * (x.actual - x.forecast))
        close(x.net, x.gross - x.cost)
        if name == "unemp":
            continue
        for row in f.itertuples():
            prior = x[x.date.lt(row.date)].iloc[-1]
            assert prior.date == getattr(row, name + "_date")
            assert 0 < (pd.Timestamp(row.date) - pd.Timestamp(prior.date)).days <= 45
            close(getattr(row, name), prior.gbp_news if name == "cpi" else prior.gbp_rev)
    v = read("vintage_check.csv.gz")
    close(v.archive_previous.round(1)-v.archive_first.round(1), v.archive_change)
    close(v.ff_previous - v.ff_first, v.ff_change)
    assert v.groupby("item").sign_agrees.sum().to_dict() == {
        "claims": 170, "cpi": 161, "retail": 233, "unemp": 168}
    assert v.sign_agrees.eq(np.sign(v.ff_change).eq(np.sign(v.archive_change))).all()
    return m


def test_directional(f, cal, monthly):
    v = read("variants.csv.gz")
    assert len(v) == 65 and v.variant.is_unique
    assert v.direction.eq(-1).all() and v.unit.eq("%").all()
    assert not v.primary.any() and not v.neighbor.any()
    for row in v.itertuples():
        label = row.variant.split("_")[1]
        if label == "final":
            x = f[f.era.eq("main")]
        elif label == "calendar":
            x = cal[cal.date.ge("2008") & cal.role.ne("ca_only_vs_gdp")]
        else:
            x = monthly[monthly.item.eq(label) & monthly.revision.notna()]
        if row.n_all == 0:
            assert row.n == 0 and row.p_for_bh == 1 and pd.isna(row.mean)
            continue
        dates = row.all_dates.split("|")
        ordered = x[x.date.isin(dates)].sort_values("date")
        assert ordered.date.tolist() == dates and len(dates) == row.n_all
        assert ordered.net.notna().all()
        assert row.n == int(np.ceil(.3*row.n_all))
        held = ordered.tail(row.n)
        assert held.date.tolist() == row.held_dates.split("|")
        assert (pd.to_datetime(held.date).diff().dt.days.dropna() > 7).all()
        assert row.hits_all == ordered.net.gt(0).sum() and row.hits == held.net.gt(0).sum()
        close([row.mean_all, row.median_all, row.mean, row.median],
              [ordered.net.mean(), ordered.net.median(), held.net.mean(), held.net.median()])
        test_t = held.net.mean() / held.net.sem() if row.n >= 2 else np.nan
        close(row.t, test_t)
        close(row.p_for_bh, student.sf(test_t, row.n - 1) if row.n >= 3 else 1.)


def test_conditionals():
    """Brute-force all 11,440 labels, independently of the grouped convolution."""
    d = read("finals.csv.gz")
    results = read("conditional.csv")
    assert len(results) == 20
    for feed, x in d[d.date.ge("2021") & d.quarter_end & d.summer & d.clock.eq("07:00")].groupby("feed"):
        assert len(x) == 16 and x.net.notna().all()
        upgrade = x.revision_pp.gt(0).to_numpy()
        assert upgrade.sum() == 7
        combos = np.array(list(combinations(range(16), 7)))
        means = x.net.to_numpy()[combos].mean(axis=1)
        months = pd.to_datetime(x.date).dt.month.to_numpy()
        for r in results[results.feed.eq(feed)].itertuples():
            cell = months.copy() if "month" in r.condition else np.zeros(len(x), int)
            if r.condition.endswith(("sign", "size")):
                ca = x.ff_surprise_bn if "_ff_" in r.condition else x.ca_surprise_bn
                assert ca.notna().all() and not ca.eq(0).any()
                cell += 100 * ca.gt(0).to_numpy(int)
                if r.condition.endswith("size"):
                    cell += 100 * ca.ge(5).to_numpy(int)
            keep = (np.sort(cell[combos], axis=1) == np.sort(cell[upgrade])).all(axis=1)
            chosen = means[keep]
            assert len(chosen) == r.assignments
            obs = x.net[upgrade].mean()
            assert (chosen >= obs - 1e-11).sum() == r.ge
            close(r.exact_p, r.ge / r.assignments)
            close([r.observed, r.null_mean, r.excess], [obs, chosen.mean(), obs-chosen.mean()])


def test_models():
    r = read("regressions.csv")
    g = read("finals.csv.gz")
    m = read("monthly.csv.gz")
    for (feed, category, model), rows in r.groupby(["feed", "category", "model"]):
        if category == "GDP":
            x = g[g.feed.eq(feed) & g.era.eq("main")].copy()
            if model in ("calendar", "raw_common"):
                x = x[x.ca_surprise_bn.notna()].copy()
            if model == "no_large":
                x = x[x.revision_pp.lt(.2)].copy()
            x["ca_10"] = x.ca_surprise_bn / 10
            x["ff_10"] = x.ff_surprise_bn / 10
            x["surprise"] = x.surprise_pp.gt(0)
            x["upgrade"] = x.revision_pp.gt(0)
        else:
            x = m[m.item.eq(category) & m.revision.notna()].copy()
            x["upgrade"] = x.gbp_rev.gt(0)
        x["early"] = x.clock.eq("07:00")
        x["intercept"] = 1.
        cols = ["intercept", *rows.terms.iloc[0].split()]
        x = x[[*cols, "net"]].dropna()
        assert len(x) == rows.n.iloc[0]
        if not rows.status.eq("ok").all():
            assert category in ("cpi", "unemp") and x.upgrade.sum() <= 1
            continue
        A = x[cols].to_numpy(dtype=float)
        y = x.net.to_numpy()
        beta = np.linalg.lstsq(A, y, rcond=None)[0]
        close(rows.beta, beta)
        # An HC3 estimate is the sum of squared perturbations in deletion fits.
        shifts = [np.linalg.lstsq(np.delete(A, i, axis=0), np.delete(y, i), rcond=None)[0] - beta
                  for i in range(len(x))]
        se = np.linalg.norm(shifts, axis=0)
        close(rows.hc3, se)
        close(rows.high - rows.low, 2 * student.ppf(.975, len(y)-len(cols)) * se)


def run():
    for name in ["sources.csv", "history_search.csv"]:
        ledger = read(name)
        assert ledger.sha256.str.fullmatch(r"[0-9a-f]{64}").all()
        assert ledger.status.eq(200).all() and ledger.key.is_unique
        assert ledger.retrieved_utc.str.startswith("2026-12-21T").all()
        for url in ledger.url:
            assert urlparse(url).netloc in ("raw.githubusercontent.com", "api.github.com")
    f, c = test_calendar()
    m = test_monthly(f)
    test_directional(f, c, m)
    test_conditionals()
    test_models()
    with Image.open(ROOT / "charts" / "controls.png") as chart:
        assert chart.width > 1500
        chart.verify()
    print("UK controls verified: releases, 65 rules, 20 conditional tails and HC3 deletion checks")


if __name__ == "__main__":
    run()
