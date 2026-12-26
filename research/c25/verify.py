"""Post-run integrity checks using only published artifacts, no refitting or private inputs."""
import argparse
from hashlib import sha256
import gzip
import json
import re
import subprocess
from io import BytesIO
from urllib.parse import quote

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control
from scipy.special import erfc

from config import ASOF, CACHE, CORE, DRAWS, ENTRIES, OUT, PERIODS, TICKER, UNIVERSE
from outcomes import PRIMARY
from reconcile import check_export
from tables import weight, quantile


def read(stem, **kwargs):
    file = OUT / stem
    kwargs.setdefault("low_memory", False)
    return pd.read_csv(file, **kwargs)


def same(left, right, tol=1e-7):
    np.testing.assert_allclose(np.array(left, float), np.array(right, float),
                               equal_nan=True, rtol=tol, atol=tol)


def raw_receipts():
    """Rehash local cached responses against versioned receipts, never against refreshed copies."""
    checked = 0
    for group in ["cash", "calendar", "curves", "fx"]:
        file = group + "_sources.csv"
        blob = subprocess.run(["git", "show", "HEAD:research/c25/" + file], cwd=OUT, capture_output=True)
        s = pd.read_csv(BytesIO(blob.stdout)) if not blob.returncode else read(file)
        for row in s.itertuples():
            path = CACHE / group
            if group == "calendar":
                body = (path / row.name).read_bytes()
            elif group == "curves":
                body = (path / "raw" / sha256(row.url.encode()).hexdigest()).read_bytes()
            elif group == "fx":
                body = (path / "raw" / row.file).read_bytes()
            elif "query1.finance.yahoo.com" in row.url:
                name = quote(row.source, safe="") + "-1d.json.gz"
                body = gzip.decompress((path / "yahoo" / ASOF / name).read_bytes())
            else:
                ending = ".xlsx" if row.source.endswith("chart") else ".raw"
                body = (path / (row.source + ending)).read_bytes()
            if sha256(body).hexdigest() != row.sha256:
                raise ValueError("Response differs from original snapshot " + row.url)
            checked += 1
    print(f"{checked} original response digests verified")


def sources():
    for name in ["calendar", "curves", "fx", "cash"]:
        s = read(name + "_sources.csv")
        assert s.sha256.str.fullmatch("[a-f0-9]{64}").all()
        assert s.url.notna().all()
        print(f"{name} receipts {len(s)}")
    x = read("coverage.csv")
    assert set(x.market) == set(UNIVERSE)
    assert (x["last"] <= ASOF).all()
    assert len(x.loc[x.tier.isin(["core", "extra"]) & x.ranges.gt(0)].market.unique()) >= 55
    assert x.loc[x.tier.eq("fixing"), "ranges"].sum() == 0
    assert (x.cost_floor_native >= 0).all() and x.range_factor.gt(0).all()
    y = read("years.csv")
    assert x.sessions.sum() == y.sessions.sum() == read("clocks.csv").sessions.sum()
    assert x.complete_scales.sum() == y.scorable.sum()
    assert x.floors.sum() == y.floors.sum()
    assert read("iv_coverage.csv").iv_index.nunique() >= 10
    a = read("rolls.csv")
    assert not a.duplicated(["market", "date"]).any()
    assert a.date.gt(a.prior).all() and a.date.gt(a.expiry).all()
    assert a.method.isin(["same-day F2","omit switch gap","reset, no open","dated leg"]).all()
    assert set(a.market) == {"NG", "COPPER", "WTI", "TTF", "BRENT"}
    f = read("fx_dating.csv")
    assert f.market.nunique() == 21 and (f.input == "Yahoo daily label").sum() == 42
    t = read("calendar_events.csv")
    assert (pd.to_datetime(t.earliest_utc, utc=True, format="mixed") <= pd.to_datetime(t.public_by_utc, utc=True, format="mixed")).all()
    assert t.action.isin([1,0,np.nan]).all()
    print(f"{x.sessions.sum():,} observations, {len(a):,} switches, {len(t):,} calendar entries")
    return y


def rotations_and_grades():
    s = read("rotations.csv.gz", index_col=0)
    assert s.shape == (DRAWS, 27) and not s.duplicated().any()
    for yr in s.columns:
        size = len(pd.bdate_range(yr+"-01-01", min(ASOF, yr+"-12-31")))
        assert s[yr].between(25, size-25).all()
    f = read("tests.csv")
    assert f.grade.isin(list("ABCD")).all() and f.entry.isin(ENTRIES).all()
    assert not f.duplicated(["cell","entry","test"]).any()
    assert set(f.test) == set(PRIMARY)
    assert f.loc[f.grade.isin(["C","D"]), "why"].str.len().fillna(0).ge(30).all()
    assert (f.loc[f.why.str.contains("misses the cut", na=False), "q_early"] > .10).all()
    opposed = f.why.str.contains("does not support the early direction", na=False)
    assert (f.loc[opposed, "q_early"] <= .10).all()
    assert (f.loc[opposed, "early"] * f.loc[opposed, "effect_early"] <= 0).all()
    assert f.loc[f.grade.eq("A"), ["passes","holds","beats"]].all(axis=None)
    assert (f.loc[f.grade.eq("B"), ["passes","holds","beats"]].sum(axis=1) == 2).all()
    assert f.loc[f.grade.eq("D"), "early"].mul(f.late).dropna().lt(0).all()
    for suffix in ("","_early","_late"):
        nm, count = f["n_match"+suffix], f["dates"+suffix]
        assert nm.le(count).all() and count.le(f["n"+suffix]).all()
        p, q = f["p"+suffix], f["q"+suffix]
        assert q.notna().eq(nm >= 20).all() and p.notna().eq(nm > 0).all()
        assert p.dropna().between(1/2001 - 1.e-10, 1).all()
        assert np.allclose((p.dropna()*2001).round(), p.dropna()*2001, atol=.000002, rtol=0.)
        assert f["draws"+suffix].between(0, DRAWS).all()
        same(q[nm >= 20], false_discovery_control(p[nm >= 20].to_numpy()), tol=3.e-7)
        print(f"BH {suffix or 'pooled'} family {q.count():,}, discoveries {(q <= .10).sum():,}")
    assert f.loc[f.kind.eq("level"),"dates"].eq(
        (f.dates_early+f.dates_late)[f.kind.eq("level")]).all()
    print("Grades", f.grade.value_counts().to_dict())
    m = read("markets.csv")
    assert set(m.market) == set(UNIVERSE) and len(m) == len(UNIVERSE)
    assert m.requested.sum() == len(CORE)
    d = read("donts.csv").dropna(subset=["selected"])
    assert d.market.nunique() == len(d) == 5
    assert d.n_early.ge(40).all() and d.gross_early.lt(0).all()
    v = read("stresses.csv.gz")
    assert len(v) == len(f)*8
    assert (v.groupby(["cell","entry","test"]).exclude.nunique() == 8).all()
    assert not v.loc[v.exclude.eq("best-two"),"years"].isna().any()
    return f


def paths_and_payoffs():
    d = read("directions.csv.gz")
    assert set(d.h) == {1, 2, 5, 10}
    same(d.same + d.fade + d.flat, 1)
    same(d.net_follow, d["mean"] - d.cost)
    same(d.net_fade, -d["mean"] - d.cost)
    assert d.dates.le(d.n).all() and d.cost.gt(0).all()
    g = read("entry_gap.csv.gz")
    same(g.from_close - g.from_open, g.gap)
    p = read("paths.csv.gz")
    assert (p.half >= p.full).all() and (p.rw_half >= p.rw_full).all()
    for k in ("full", "half"):
        same(p["one_before_"+k] + p[k+"_before_one"] + p["ambiguous_"+k] + p["neither_"+k], 1.)
        assert (p["rw_one_before_"+k]+p["rw_"+k+"_before_one"] <= 1.000001).all()
    for k in ("full","half","one"):
        assert p[k].between(0,1).all() and p["rw_"+k].between(0,1).all()
        assert p["median_day_"+k].dropna().between(0,10).all()
        assert (p["gap_"+k] <= p[k]+1e-8).all()
    loss = read("losses.csv.gz")
    assert p[["entry","cell","period","n","dates"]].equals(loss[["entry","cell","period","n","dates"]])
    for habit in ("follow","fade"):
        fields = [habit+"_"+suffix for suffix in ("median", "p90","worst_tenth","worst")]
        assert (np.diff(loss[fields].to_numpy(), axis=1) >= -1.e-7).all()
    v = read("volatility.csv.gz")
    assert set(v.h) == {5, 10, 21}
    same(v.iv_n, v.iv_observable + v.iv_unavailable_at_entry)
    same(v.iv_ratio - 1 - v.cost_over_iv, v.net_buy_over_iv)
    same(1 - v.iv_ratio - v.cost_over_iv, v.net_sell_over_iv)
    assert v.quieter.between(0, 1).all()
    assert v.iv_n.fillna(0).ge(0).all()
    print(f"Direction {len(d):,}, paths and excursions {len(p):,}, volatility {len(v):,}")


def sparse(f):
    t = read("thin.csv")
    labels = ["entry","cell","period","measure"]
    assert t.n.between(3,9).all() and t.warning.str.contains("descriptive").all()
    assert t.raw_shift_p.between(0,1).all()
    assert not t.duplicated(labels + ["date"]).any()
    n = t.groupby(labels).size()
    assert n.eq(t.groupby(labels).n.first()).all()
    singles = f.loc[f.market.notna() & f.kind.eq("level")]
    for j, suff in enumerate(["", "_early", "_late"]):
        small = singles.loc[singles["n"+suff].between(3,9)]
        counts = small.set_index(["entry","cell","test"])["n"+suff].sort_index()
        got = n.xs(PERIODS[j], level="period").sort_index()
        assert list(counts.index) == list(got.index)
        assert np.array_equal(got.values, counts.values)
    print(f"Thin cells {len(n):,}, case rows {len(t):,}")


def events_and_today(y, tests):
    e = read("events.csv.gz", low_memory=False)
    assert len(e) == y.events.sum()*2
    assert not e.duplicated(["market", "date", "entry"]).any()
    assert (e.z.abs() >= 2-1.e-8).all() and (e.z * e.sign > 0).all()
    assert e.cost.gt(0).all()
    stamp = pd.to_datetime(e.close_utc, utc=True, format="mixed")
    available = pd.to_datetime(e.available_utc, utc=True, format="mixed")
    assert (available >= stamp).all()
    for name in ("vix_high","evz_high","move_high","fxrv_high"):
        mark = pd.to_datetime(e[name+"_utc"], utc=True, format="mixed")
        assert ((mark <= stamp) | mark.isna()).all()
    assert e.loc[available.gt(stamp) & e.entry.eq("close"), "finish"].isna().all()
    for name in ("match1","match2","match3"):
        matched = e.loc[e[name].notna()]
        assert (matched[name] < matched.date).all()
        assert (matched[name].lt("2019") == matched.date.lt("2019")).all()
    close, opening = [e.loc[e.entry.eq(k)].reset_index(drop=True) for k in ENTRIES]
    assert close[["date","market","z"]].equals(opening[["date","market","z"]])
    for h in [1,2,5,10]:
        k = f"mean_{h}"
        mask = opening[k].notna()
        same((close[k] - opening[k])[mask], close.open_gap[mask])
        assert (close.loc[close[k].notna(), "date_"+str(h)].gt(
            close.loc[close[k].notna(), "date"])).all()
        for t in [close, opening]:
            a = t.loc[t[k].notna()]
            same((a[k]>0).astype(int), a["same_"+str(h)])
            same((a[k]<0).astype(int), a["fade_"+str(h)])
    for clock, events in [("close", close), ("open", opening)]:
        for k in ["full","half","one","race_full","race_half"]:
            same(close[k], opening[k])
        core = events.loc[events.tier.eq("core")]
        for suff, sub in (("",core), ("_early", core.loc[core.date.lt("2019")]),
                          ("_late", core.loc[core.date.ge("2019")])):
            target = tests.loc[tests.entry.eq(clock) & tests.cell.eq("All/both/all")].set_index("test")
            for k in PRIMARY:
                s = sub[[k, "date"]].dropna()
                if len(s):
                    val = (s.groupby("date")[k].mean().mean() if not k.startswith(("t_", "median_"))
                           else quantile(s[k].values, weight(s.date.values)))
                    same(val, target.loc[k,"raw"+suff])
                    assert s.date.nunique() == target.loc[k,"dates"+suff]
    now = json.loads((OUT / "today.json").read_text())
    assert set(c["market"] for c in now["coverage"]) == set(UNIVERSE)
    dates = {(a["market"], d) for a in now["coverage"] for d in a["dates_screened"]}
    assert len(dates) == 5*len(UNIVERSE)
    expected = set(zip(close.market, close.date)) & dates
    assert {(a["market"], a["date"]) for a in now["signals"]} == expected
    assert len(expected) == sum(a["hits"] for a in now["coverage"])
    event_by_key = e.set_index(["market", "date", "entry"])
    for a in now["signals"]:
        shock = event_by_key.loc[a["market"], a["date"], "close"]
        same(shock.z, a["z"], 1.e-6)
        assert all(c["date"] < a["date"] for c in a["nearest"])
        assert 0 <= len(a["nearest"]) <= 5 and abs(a["z"]) >= 2.
        item = a["ten_sessions_from_big_close"]
        for b in ("one","half","full"):
            assert item[b]["hits"] <= item["n"]
            assert 0 <= item[b]["walk_at_current_z"] <= 1
        for case in a["nearest"]:
            for clock, name in (("close", "close"), ("open", "next_open")):
                old = event_by_key.loc[a["market"], case["date"], clock]
                same(old.z, case["z"], 1.e-6)
                assert np.sign(old.z) == np.sign(shock.z) and old.tier == shock.tier
                assert old.date_10 < a["date"]
                for h, value in case[name]["signed_N"].items():
                    same(old["mean_" + h], value, 1.e-6)
                for target, hit in case[name]["hit"].items():
                    same(old[target], hit)
                same(1 + old.rv_prior_10, case[name]["rv10_to_prior"], 1.e-6)
        # The three screened signals use single-clock histories with observable daily ranges.
        if item["monitoring"] == "OHLC" and shock.tier in ("core", "extra"):
            prior = close.loc[close.market.eq(a["market"]) & close.tier.eq(shock.tier)
                              & close.sign.eq(shock.sign) & close.date_10.lt(a["date"])
                              & close.mean_10.notna() & close.full.notna()]
            band = prior.loc[prior.band.eq(shock.band)]
            eligible = band if len(band) >= 20 else prior
            assert len(eligible) == item["n"] and len(band) == item["band_n"]
            for name, fraction in (("one", 0.), ("half", .5), ("full", 1.)):
                leg = item[name]
                assert int(eligible[name].sum()) == leg["hits"]
                same(eligible[name].mean(), leg["rate"], 1.e-6)
                now_distance = abs(shock.z) * fraction if fraction else 1.
                cohort_distance = eligible.z.abs() * fraction if fraction else 1.
                same(erfc(now_distance / np.sqrt(20.)), leg["walk_at_current_z"], 1.e-6)
                same(np.mean(erfc(cohort_distance / np.sqrt(20.))), leg["walk_on_same_cases"], 1.e-6)
    headline = close.loc[close.tier.eq("core") & close.band.eq("4+") & close.full.notna()]
    record = json.loads((OUT / "codex_research.json").read_text())
    assert headline.date.nunique() == record["n"]
    assert set(record["assets"]) == {TICKER[m] for m in headline.market.unique()}
    same(headline.groupby("date").rw_full.mean().mean(), record["base_rate"])
    for name in ["full", "rw_full", "rvwalk_full"]:
        assert f"{headline.groupby('date')[name].mean().mean():.1%}" in record["headline"]
    assert record["grade"] == tests.loc[(tests.entry == "close") & tests.cell.eq("All/both/4+")
                                          & tests.test.eq("full"), "grade"].item()
    print(f"{len(close):,} events, {len(expected)} recent big moves, {len(dates)} screening slots")


def publication():
    names = {"topic", "headline", "n", "base_rate", "caveat", "assets", "as_of",
             "grade", "why_rejected"}
    record = json.loads((OUT / "codex_research.json").read_text())
    assert set(record) == names and record["grade"] in "ABCD"
    assert record["as_of"] == "2026-12-26" and 0 < record["base_rate"] < 1
    assert record["n"] > 0 and len(record["assets"]) > 0
    verdict = (OUT / "verdict.md").read_text().splitlines()
    assert len(verdict) <= 200 and all(verdict[:5]) and not verdict[5].strip()
    assert len(list(OUT.glob("*.png"))) == 3
    for fig in OUT.glob("*.png"):
        assert fig.read_bytes().startswith(b"\x89PNG") and fig.stat().st_size > 20000
    prior = read("prior_research.csv")
    assert prior.does_our_result_agree.notna().all() and not prior.does_our_result_agree.eq("Pending").any()
    for doc in OUT.glob("*.md"):
        content = doc.read_text()
        assert not re.search("@[A-Z]+@", content)
        for link in re.findall(r"\]\(([^)]+)\)", content):
            if link.startswith(("https://", "http://", "#")):
                continue
            if not (OUT / link.split("#")[0]).is_file():
                raise ValueError(f"Broken document link in {doc.name} to {link}")
    print(f"{len(verdict)} verdict lines, 3 figures, local document links and research JSON verified")


def main():
    publication()
    y = sources()
    f = rotations_and_grades()
    paths_and_payoffs()
    sparse(f)
    events_and_today(y, f)
    check_export(read("independent_check.csv"))
    for csv in OUT.glob("*.csv*"):
        headers = read(csv.name, nrows=0).columns
        assert not set(headers).intersection({"open","high","low","close","native_close","adjclose","price"})
        assert csv.stat().st_size < 100_000_000
    print("Aggregate, calendar, independent and file checks passed")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--raw", action="store_true", help="Only check response digests in the external cache")
    if args.parse_args().raw:
        raw_receipts()
    else:
        main()
