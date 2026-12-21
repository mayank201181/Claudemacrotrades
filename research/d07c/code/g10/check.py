"""Independent offline check of the public G10 ledger. Optional raw quote replay."""
from __future__ import annotations

import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
from scipy.stats import t as student

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "g10"
REGIONS = {
    "JP": ("USDJPY", "Asia/Tokyo", "08:50", -1),
    "DE": ("EURUSD", "Europe/Berlin", "08:00", 1),
    "EA": ("EURUSD", "Europe/Brussels", "11:00", 1),
    "AU_prior": ("AUDUSD", "Australia/Sydney", "11:30", 1),
    "CA_prior": ("USDCAD", "America/Toronto", "08:30", -1),
    "CA_month": ("USDCAD", "America/Toronto", "08:30", -1),
    "US_AUD": ("AUDUSD", "America/New_York", "08:30", -1),
    "US_CAD": ("USDCAD", "America/New_York", "08:30", 1),
}


def close(x, y):
    np.testing.assert_allclose(x, y, atol=1e-10, rtol=1e-10, equal_nan=True)


def sources(e, use_cache):
    manifest = pd.read_csv(OUT / "sources.csv.gz").set_index("file", verify_integrity=True)
    required = set(pd.concat([e[k] for k in ["minute_source", "release_source", "prior_source"]]).dropna())
    assert required.issubset(set(manifest.index))
    for row in manifest.itertuples():
        url = urlsplit(row.url)
        assert url.scheme == "https" and row.bytes > 0 and row.Index == Path(row.Index).name
        assert re.fullmatch(r"[0-9a-f]{64}", row.sha256)
        assert row.cache in {"g10", "i01"}
        assert pd.Timestamp(row.fetched_utc).tz_convert("UTC").strftime("%Y-%m-%d") == "2026-12-21"
        if url.hostname == "raw.githubusercontent.com":
            assert re.match(r"^/[^/]+/[^/]+/[a-f0-9]{40}/", url.path)
        else:
            assert row.Index == "oecd.csv" and url.hostname == "sdmx.oecd.org"
        if use_cache:
            p = Path(os.environ["D07_WORK"]) / row.cache / "inputs" / row.Index
            assert p.stat().st_size == row.bytes and sha256(p.read_bytes()).hexdigest() == row.sha256
            if row.Index.endswith(".parquet"):
                check_raw(e[e.minute_source.eq(row.Index)], p)


def check_raw(events, path):
    # Independent integer search over raw OANDA seconds. The bar timestamp is
    # the start of the minute. Neither endpoint may use a bar crossing its cut.
    raw = pd.read_parquet(path)
    ts = raw.time.to_numpy()
    assert (np.diff(ts) > 0).all() and (ts % 60 == 0).all()
    for event in events.itertuples():
        first = int(event.entry_utc.timestamp()) - 60
        end = int(event.exit_utc.timestamp())
        i = int(ts.searchsorted(first))
        j = int(ts.searchsorted(end)) - 1
        if i == len(ts) or ts[i] != first:
            assert event.status == "no exact +30 minute"
            continue
        if j < 0 or end - ts[j] > 300:
            assert event.status == "absent or stale NY close"
            continue
        assert event.status == "used" and (end - ts[j]) / 60 == event.exit_bar_age
        bars = raw.iloc[[i, j]]
        assert (bars.low.gt(0) & bars.low.le(bars.close) & bars.close.le(bars.high) & bars.volume.gt(0)).all()
        a, b = bars.close
        pip = .01 if event.pair == "USDJPY" else .0001
        close([event.cost, event.gross, event.gross_pips],
              [120 * pip / a, 100 * (b - a) / a, (b - a) / pip])


def clocks(x):
    assert x.era.eq("pre").equals(x.date.lt(pd.Timestamp("2008-01-01")))
    assert x.prior_utc.lt(x.release_utc).all()
    close(x.revised - x.prior, x.revision_pp)
    assert (x.entry_utc - x.release_utc).eq(pd.Timedelta(minutes=30)).all()
    assert (x.exit_utc - x.entry_utc).between(pd.Timedelta(0), pd.Timedelta(days=1)).all()
    assert x.exit_utc.dt.tz_convert("America/New_York").dt.strftime("%F %H:%M").equals(
        x.date.dt.strftime("%F 17:00"))
    assert x.exit_bar_age.between(1, 5).all()
    assert x.cost.gt(0).all()
    close(x.gross, x.gross_pips * x.cost / 1.2)
    close(x.net, x.direction * x.gross - x.cost)
    assert (x.net.eq(0) | x.net.abs().ge(1e-10)).all()
    for k, r in x.groupby("market"):
        pair, tz, time, sign = REGIONS[k]
        assert r.direction.eq(sign).all() and r.pair.eq(pair).all()
        assert r.release_utc.dt.tz_convert(tz).dt.strftime("%F %H:%M").equals(
            r.date.dt.strftime("%F") + " " + time)
        if k in {"EA", "DE", "JP"}:
            assert r.current_actual.eq(r.revised).all()
            assert ((r.prior_utc.dt.tz_convert(tz).dt.tz_localize(None).dt.to_period("Q") - 1)
                    .astype(str).equals(r.reference))
        if k == "JP":
            assert r.release_utc.dt.strftime("%H:%M").eq("23:50").all()
            assert r.entry_utc.dt.strftime("%H:%M").eq("00:20").all()
        if k == "EA":
            assert r.stage.eq("Final - Revised").equals(r.reference.le("2014Q1"))
            assert r.stage.eq("Revised - Flash").equals(r.reference.ge("2014Q2"))
        if k.startswith("US_"):
            assert r.advance_utc.lt(r.prior_utc).all() and r.displayed_previous.eq(r.prior).all()
            assert r.prior_utc.dt.tz_convert(tz).dt.strftime("%H:%M").eq("08:30").all()
            assert r.entry_utc.dt.tz_convert(tz).dt.strftime("%H:%M").eq("09:00").all()
            assert r.advance_utc.dt.tz_localize(None).dt.to_period("Q").sub(1).astype(str).equals(r.reference)
        if k.endswith("_prior"):
            assert r.revised.eq(r.displayed_previous).all()
            prior_period = r.prior_utc.dt.tz_localize(None).dt.to_period("Q") - 1
            assert prior_period.astype(str).equals(r.reference)
        assert r.minute_source.equals(r.pair + "-" + r.date.dt.strftime("%Y-%m") + ".parquet")


def stats(x, v):
    assert len(v) == 2 * len(REGIONS) and set(v.variant) == set(x.variant)
    assert not v.primary.any() and not v.neighbor.any()
    for a in v.itertuples():
        sample = x.loc[x.variant.eq(a.variant)].sort_values("date")
        assert sample.market.eq(a.market).all() and sample.pair.eq(a.instrument).all()
        assert sample.direction.eq(a.direction).all() and a.delay == 30 and a.cut == "ny1700"
        assert sample.revision_pp.gt(0).eq(a.bucket == "up").all()
        main = sample[sample.era.eq("main")]
        n = int(np.ceil(.3 * len(main)))
        held = main.tail(n)
        train = main.iloc[:-n]
        earlier = sample[sample.era.eq("pre")]
        assert held["sample"].eq("holdout").all() and train["sample"].eq("is").all()
        assert earlier["sample"].eq("pre").all()
        assert a.first == held.date.min().strftime("%F") and a.last == held.date.max().strftime("%F")
        for data, suffix in [(held, ""), (train, "_train"), (main, "_all"), (earlier, "_pre")]:
            assert len(data) == getattr(a, "n" + suffix)
            assert data.net.gt(0).sum() == getattr(a, "hits" + suffix)
            close([data.net.mean(), data.net.median()],
                  [getattr(a, "mean" + suffix), getattr(a, "median" + suffix)])
        # All within-series releases are spaced over a week apart. D07b's
        # 7-day calendar HAC reduces to the ordinary small-sample t here.
        assert held.date.diff().dropna().dt.days.gt(7).all() and a.disjoint == n
        t = held.net.mean() / held.net.sem()
        close([t, held.net.sem(), student.sf(t, n - 1), held.net.nsmallest(n-1).mean()],
              [a.t, a.se, a.p_for_bh, a.drop_best])


def report(e, v):
    """Match the PM table and source-quality claims to the event ledger."""
    report = (OUT / "section.md").read_text()
    def pct(x):
        return f"{x:+.3f}%".replace("-", "−")
    for row in v[v.bucket.eq("up")].itertuples():
        peer, = v[v.market.eq(row.market) & v.bucket.eq("nonup")].itertuples()
        position = "Long" if row.direction == 1 else "Short"
        line = (f"| {position} {row.instrument} | {row.hits_all}/{row.n_all} · {pct(row.mean_all)} "
                f"| {row.hits}/{row.n} · {pct(row.mean)} | {pct(row.median)} | {pct(peer.mean)} ({peer.n}) |")
        assert report.count(line) == 1, line
    assert e.status.value_counts().to_dict() == {
        "used": 552, "off standard release clock": 9, "no earlier print": 6,
        "FXStreet prior field not identified as revised": 2, "no exact +30 minute": 1,
        "US incomplete three-print sequence": 4,
    }
    m = e[e.status.eq("used") & e.era.eq("main") & e.revision_pp.gt(0)]
    zero, = m[m.net.eq(0)].itertuples()
    assert zero.market == "EA" and zero.date.strftime("%F") == "2021-06-08"
    close(zero.gross_pips, 1.2)
    assert m.xau_clock_gap_min.fillna(0).ne(0).sum() == 2
    for market, count, matches in [("AU_prior", 41, 37), ("CA_prior", 9, 9)]:
        g = m[m.market.eq(market)]
        assert len(g) == count and g.oecd_revised_check.round(1).eq(g.revised).sum() == matches
        if market == "AU_prior":
            assert g.xau_previous_gap_pp.fillna(0).ne(0).sum() == 5


def main(cache):
    e = pd.read_csv(OUT / "events.csv.gz", parse_dates=["date", "prior_utc", "release_utc", "advance_utc",
                                                         "entry_utc", "exit_utc"])
    v = pd.read_csv(OUT / "variants.csv.gz")
    assert not e.duplicated(["market", "date"]).any()
    assert not e.duplicated(["market", "reference"]).any()
    assert e.status.eq("used").equals(e.net.notna()) and e.net.notna().equals(e["sample"].notna())
    x = e[e.status.eq("used")]
    sources(e, cache)
    clocks(x)
    stats(x, v)
    report(e, v)
    m = x[x.market.isin(["DE", "EA", "JP"]) & x.revision_pp.gt(0) & x.era.eq("main")]
    h = m[m["sample"].eq("holdout")]
    assert len(m) == 62 and round(m.net.mean(), 3) == .002
    assert len(h) == h.date.nunique() == 20 and h.net.gt(0).sum() == 8
    assert round(h.net.mean(), 3) == -.063 and h.current_actual.gt(h.current_forecast).sum() == 17
    assert h.loc[h.market.eq("JP"), "ff_joint_ca"].eq(True).sum() == 10
    c = x[x.market.eq("CA_month") & x["sample"].eq("holdout") & x.revision_pp.gt(0)]
    assert len(c) == 4 and c.current_actual.gt(c.current_forecast).all()
    us = x.loc[x.market.str.startswith("US_") & x["sample"].eq("holdout") & x.revision_pp.gt(0)]
    paired = us.pivot(index="date", columns="market", values="net")
    assert paired.shape == (12, 2) and paired.notna().all().all()
    assert paired.US_AUD.gt(0).equals(paired.US_CAD.gt(0)) and paired.US_AUD.gt(0).sum() == 7
    aud = us[us.market.eq("US_AUD")]
    assert aud.current_actual.gt(aud.current_forecast).sum() == 11
    assert aud.other_us.str.contains("Unemployment Claims").sum() == 9
    assert aud.us_before_entry.str.contains(r"\+2m Unemployment Claims", na=False).sum() == 1
    assert aud.other_us.str.contains("Core PCE Price Index").sum() == 2
    assert us[us.market.eq("US_CAD")].other_local.str.contains("GDP m/m", na=False).sum() == 1
    assert set(e[e.status.eq("US incomplete three-print sequence")].reference) == {"2018Q4", "2025Q3"}
    # Cross-check overlap against the parent UK release history where present.
    uk = OUT.parent / "uk" / "calendar_history.csv"
    if uk.exists():
        dates = pd.read_csv(uk, parse_dates=["date"])
        upgrades = dates[dates.era.eq("main") & dates.revision_pp.gt(0)].sort_values("date")
        finals = x.loc[x.market.eq("US_AUD"), "date"]
        assert len(upgrades) == 23 and upgrades.date.isin(finals).sum() == 8
        held_dates = set(upgrades.tail(7).date).intersection(aud.date)
        assert held_dates == {pd.Timestamp("2021-09-30"), pd.Timestamp("2026-09-30")}
    print(f"G10 checks passed for {len(x)} priced instrument rows, {len(e)-len(x)} exclusions and {len(v)} tests")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", action="store_true")
    main(parser.parse_args().cache)
