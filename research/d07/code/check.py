"""Offline verification of the published D07 report. No network or raw market cache required."""
import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

import numpy as np
import pandas as pd
from PIL import Image

# The default verifier reads only committed files. Original payload checks are opt-in.
os.environ.setdefault("D07_WORK", str(Path.cwd().parent.parent.parent / ".d07-offline"))
from sources import CACHE, CODE, CHARTS, END, HOSTS, CHECKSUM, TASK, verify, BASE, WORK, read_git

TOPICS = [f"t{i:02d}" for i in range(1, 13)]
TODAY = str(END.date())
HOSTS_USED = HOSTS | {"github.com", "codeload.github.com", "api.github.com",
                      "www.bis.org", "www.rba.gov.au", "www.bankofengland.co.uk",
                      "datafeed.dukascopy.com", "indexes.nikkei.co.jp", "www.twse.com.tw",
                      "www.nber.org", "fred.stlouisfed.org", "alfred.stlouisfed.org",
                      "data.bis.org", "query2.finance.yahoo.com", "cdn.cboe.com",
                      "www.aqr.com", "sdmx.oecd.org", "stooq.com", "publicreporting.cftc.gov"}
FEATURES = {"w", "m", "zw", "zm", "ma50", "ma200", "net", "pctile", "change", "rv", "y5", "y21"}


def read(name):
    return pd.read_csv(CODE / (name + ".csv"), low_memory=False, dtype={"outcome": str})


def payload_check():
    """Optional byte-for-byte audit against the input cache from 21 December."""
    checked = {}
    for file in sorted(CODE.glob("*_sources.csv")):
        group = "cache" if file.stem == "market_sources" else file.stem[:3]
        for r in pd.read_csv(file).itertuples():
            if r.url == f"{BASE}:scripts/scanner/scanner.py":
                continue
            assert Path(r.file).name == r.file
            for path in (WORK / group / r.file, CACHE / r.file):
                if path.is_file():
                    if path not in checked:
                        with path.open("rb") as stream:
                            checked[path] = file_digest(stream, "sha256").hexdigest()
                    if checked[path] == r.sha256:
                        break
            else:
                raise AssertionError(f"{file.name} original bytes unavailable for {r.file}")
    print(f"{len(checked)} archived public files match original receipts")


def sources():
    """Receipts should name only the public source, never a signed download redirect."""
    total = 0
    assert {p.stem for p in CODE.glob("*_sources.csv")} == {
        f"{s}_sources" for s in ["market", *TOPICS]
    }
    for file in sorted(CODE.glob("*_sources.csv")):
        d = pd.read_csv(file)
        assert len(d) > 0 and d.file.is_unique and d.file.notna().all(), file
        assert d.sha256.str.fullmatch("[0-9a-f]{64}").fillna(False).all(), file
        time = next(col for col in ("fetched_utc", "retrieved_utc") if col in d)
        dates = pd.to_datetime(d[time], utc=True, format="mixed")
        assert dates.notna().all() and (dates.dt.strftime("%Y-%m-%d") == "2026-12-21").all(), file
        for row in d.itertuples():
            url = row.url
            if url == f"{BASE}:scripts/scanner/scanner.py":
                assert row.sha256 == sha256(read_git(BASE, "scripts/scanner/scanner.py")).hexdigest()
                continue
            parsed = urlsplit(url)
            assert parsed.scheme == "https" and parsed.hostname in HOSTS_USED, (file, parsed.hostname)
            assert not parsed.username and not parsed.password and not parsed.port
            assert not re.search("(?i)token=|key=|secret=|signature=|sig=", parsed.query), file
            if parsed.hostname in {"raw.githubusercontent.com", "codeload.github.com"}:
                assert re.search(r"/[a-f0-9]{40}(?:/|$)", parsed.path), (file, parsed.path)
        total += len(d)
    cov = pd.concat([read("market_coverage"), read("reference_coverage")], ignore_index=True)
    assert cov.asset.is_unique and cov.n.gt(0).all()
    assert cov.sha256.str.fullmatch("[0-9a-f]{64}").all()
    assert (cov.stale_days == (END - pd.to_datetime(cov.end)).dt.days).all()
    assert not cov.stale_days.lt(0).any()
    assert set(cov.loc[cov.stale_days > 0, "asset"]) == {"JP2Y", "UK2Y", "CA2Y", "EU2Y", "AU2Y"}
    assert re.fullmatch(r"[0-9a-f]{64}  positions.csv\n", (CODE / "positions.sha256").read_text())
    return total


def documents():
    """Check PM copy, chart files, digest schema and local evidence paths."""
    report = Path("stands_out.md").read_text()
    digest = json.loads(Path("codex_research.json").read_text())
    pieces = report.split("\n## ")
    assert len(pieces) == 14 and pieces[-1].startswith("Sources wanted")
    leads = re.findall(r"^(\d+)\. (.+)$", pieces[0], re.M)
    assert 1 <= len(leads) <= 10
    for i, (number, line) in enumerate(leads, 1):
        assert str(i) == number and re.search(r"\bn=\d+", line), line
    assert len(digest) == len({d["topic"] for d in digest}) == 12
    assert set(CHARTS.iterdir()) == {CHARTS / (stem + ".png") for stem in TOPICS}
    for k, (stem, d) in enumerate(zip(TOPICS, digest, strict=True), 1):
        assert set(d) == {"topic", "headline", "n", "caveat", "assets", "as_of"}
        assert d["as_of"] == TODAY and type(d["n"]) is int and d["n"] >= 0
        assert all(isinstance(d[f], str) and d[f].strip() for f in ("topic", "headline", "caveat"))
        assert isinstance(d["assets"], list) and d["assets"] and len(set(d["assets"])) == len(d["assets"])
        section = pieces[k]
        assert d["topic"] in section.splitlines()[0], stem
        assert re.search(r"^\| .+\|$", section, re.M) and section.count("![") == 1, stem
        refs = [f"charts/{stem}.png", f"code/{stem}_sources.csv"]
        if stem != 't10':
            refs.append(f"code/{stem}_states.md")
        for ref in refs:
            assert f"]({ref})" in section, (stem, ref)
        with Image.open(CHARTS / f"{stem}.png") as img:
            assert img.format == "PNG" and img.width >= 1100 and img.height >= 420
            rgb = img.convert("RGB")
            ink = np.asarray(rgb.resize((400, 200))).min(axis=2)
            assert (ink < 145).mean() > .004 and (ink > 246).mean() > .3
        assert (CODE / (stem + ".py")).is_file()
    for path in [Path("stands_out.md"), *sorted(CODE.glob("*.md"))]:
        content = path.read_text()
        for dest in re.findall(r"\]\(([^()\n]+)\)", content):
            u = urlsplit(dest)
            if u.scheme:
                assert u.scheme == "https", (path, dest)
            elif u.path:
                target = (path.parent / unquote(u.path)).resolve()
                assert target.is_relative_to(Path.cwd()) and target.is_file(), (path, dest)
                if u.fragment:
                    headings = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
                    slugs = {re.sub(r"[^\w -]", "", s.lower()).replace(" ", "-") for s in headings}
                    assert unquote(u.fragment) in slugs, (path, dest)
        assert "/workspace/" not in content and "file://" not in content
    return len(leads)


def headlines():
    """Independently recompute the short-list denominators, direction and effect sizes."""
    d = json.loads(Path("codex_research.json").read_text())
    a = read("t01_events")
    z = a[a["sample"].eq("USDCNH · D06 year-end calendar")]
    target = read("t01_targets").iloc[0]
    assert target.pre == TODAY and target.state_200_50_21 == "BAU"
    assert round(target.level, 5) == 6.71082 and round(target.cross50, 5) == 6.67450
    assert target.cross50 < target.base21 < target.level < target.cross200
    assert len(z) == d[0]["n"] == 15 and z.year.tolist() == list(range(2011, 2026))
    assert z.pre.str.slice(5, 10).lt("12-22").all() and z.Dec_end.str.slice(5, 10).le("12-30").all()
    assert not (z.ma200.eq(0) & z.ma50.eq(1) & z.m.gt(0)).any()
    both = z[(z.ma200 == 0) & (z.ma50 == 0) & (z.m < 0)]
    assert len(both) == 8 and both.Dec.lt(0).all() and both.Dec_high.gt(0).all()
    assert round(both.Dec.median(), 2) == -.22 and round(both.Dec_high.median(), 2) == .16
    wider = a[a["sample"].str.contains("broader language")]
    assert len(wider) >= 6 and wider.m.lt(0).all()
    strict = wider[wider.decision.eq("bank")]
    assert len(strict) == 1 and strict.iloc[0].event == "2010-12-30"
    assert strict.iloc[0][["Plus5", "Plus20"]].astype(float).round(2).tolist() == [-.41, -.60]

    q = read("t02_events")
    old = q[q["sample"].eq("TAIEX · Before 21 Dec")].sort_values("pre")
    scan = q[q["sample"].eq("TAIEX · Scanner")].sort_values("pre")
    assert len(old) == len(scan) == d[1]["n"] == 15
    assert old.pre.str.slice(0, 4).astype(int).tolist() == list(range(2011, 2026))
    assert (old.pre.str.slice(5, 10) < "12-21").all() and (scan.pre.str.slice(5, 10) >= "12-21").all()
    assert scan.end_20.str.slice(5, 7).eq("01").all() and list(old["first"]) == list(scan.pre)
    assert list(old.fixed_exit) == list(scan.end_20) and list(old.through_dec) == list(scan.through_dec)
    for group, col, wins, median in [(old, "December %", 14, 1.68), (scan, "December %", 12, 1.52),
                                    (scan, "+20 %", 13, 2.46)]:
        assert group[col].gt(0).sum() == wins and round(group[col].median(), 2) == median
    r = q[q["sample"].eq("TAIEX · Tightening")]
    assert len(r) == 39 and r.late_december.eq(True).sum() == 1
    assert not (r.ma200.eq(0) & r.ma50.eq(0) & r.m.gt(0)).any()
    b = r[r.ma200.eq(0)].D0
    assert len(b) == 12 and b.gt(0).sum() == 4 and round(b.median(), 2) == -1.04
    live = read("t02_live").set_index("asset")
    assert live.loc["TAIEX", ["ma200", "ma50"]].eq(0).all()
    assert round(live.at["TAIEX", "m"], 3) == 0.027 and pd.isna(live.at["TAIEX", "D0"])

    dates = read("t03_episodes")
    k = read("t03_events")
    x = k[k["sample"].eq("KOSPI · sale 11") & k.ma50.eq(0) & k.ma200.eq(0)]
    assert len(x) == d[2]["n"] == 16 and x["+60"].gt(0).sum() == 14
    assert round(x["+60"].median(), 2) == 6.20 and (x.worst_close_1_to_60 <= -5).sum() == 5
    assert len(dates.loc[dates.venue.eq("KRX")]) == 38
    p = read("t04_reports")
    r = p[p.position.eq("2026-12-16") & p["code"].ne("20974+")]
    assert len(r) == 9 and (r.posted == TODAY).all() and (r.rank_n == 157).all()
    assert set(r.loc[~r.percentile.between(5, 95), "market"]) == {"EUR", "Nasdaq-100"}
    e = read("t04_events")
    y = e[e.asset.eq("EURUSD") & (e.event_rank <= 5) & (e.pre4_pct < 0)].dropna(subset=["+4w %"])
    assert len(y) == d[3]["n"] == 47 and y["+4w %"].lt(0).sum() == 31
    assert round(y["+4w %"].median(), 2) == -1.30 and y.episode.nunique() == 15
    assert (y.run_week == 3).sum() == 7 and round(y.loc[y.run_week == 3, "+4w %"].median(), 2) == .01
    assert round(y.loc[y.run_week == 3, "post_4w_pct"].median(), 2) == -.83
    assert pd.to_datetime(y.event).dt.weekday.eq(1).all() and (y.post_entry > y.posted).all()

    o = read("t05_events")
    x = o[o["sample"].eq("Brent · export facilities")]
    assert len(x) == 46 and x["pre"].is_unique
    assert np.all(x["pre"] < x.end1) and np.all(x.end1 < x.end5) and np.all(x.end5 < x.end20)
    assert x.end20.le(TODAY).all()
    for key, med in [("+1", .58), ("+5", .32), ("+20", -1.86)]:
        assert round(x[key].median(), 2) == med
        if key != "+1":
            assert (np.sign(x["+1"]) * np.sign(x[key]) > 0).sum() == 28
    assert x["+1"].ne(0).sum() == 45
    rise = x[x["+1"] > 0]
    assert len(rise) == 28 and (rise["+20"] >= rise["+1"]).sum() == 9
    eia = o[o["sample"].eq("WTI · EIA 18–31 Dec")]
    assert eia.event.is_unique and eia.event.str.slice(5, 10).between("12-18", "12-31").all()
    first = eia[eia.event.str.slice(5, 10) <= "12-24"]
    late = eia[eia.event.str.slice(5, 10) > "12-24"]
    assert len(first) == d[4]["n"] == 14 and first.D0.gt(0).sum() == 12
    assert round(first.D0.median(), 2) == 1.29 and len(late) == 16 and late.D0.gt(0).sum() == 9
    assert len(first[first.w > 0]) == 8 and first.loc[first.w > 0, "D0"].gt(0).sum() == 6

    cal = read("t05_calendar")
    assert cal.event.is_unique and set(cal.event) == set(eia.event)
    a = cal[cal.early & cal.commercial_surprise.lt(0)]
    assert a.WTI_D0.gt(0).sum() == len(a) == 6
    assert cal.loc[~cal.early, "WTI_first_affected"].gt(0).sum() == 8
    joint = first[(first.w > 0) & (first.wti_pctile <= 10)]
    assert len(joint) == 3 and joint.D0.gt(0).all() and round(joint.D0.median(), 2) == 1.80

    joint_late = late[(late.w > 0) & (late.wti_pctile <= 10)]
    assert len(joint_late) == 3 and joint_late.D0.gt(0).sum() == 1
    assert round(joint_late.D0.median(), 2) == -3.16

    highs = read("t06_highs")
    assert highs.event.is_unique and highs.high52.sum() == 215
    assert highs.high52.equals(highs.DXY >= highs.prior_52w_high)
    np.testing.assert_allclose(highs.spread_bp - highs.spread_start_bp, highs.change_bp, atol=2e-8)
    np.testing.assert_allclose(100 * (highs.DXY / highs.dxy_start - 1), highs.gain_pct, atol=2e-8)
    np.testing.assert_allclose(100 * highs.beta_pp_per_bp * highs.change_bp / highs.gain_pct,
                               highs.share_pct, atol=2e-8)
    assert (highs.fit_after < highs.first_fit).all() and (highs.last_fit <= highs.month_start).all()
    assert highs.qualified.equals(highs.high52 & (highs.gain_pct > 0) & (highs.share_pct < 25))
    hit = highs[highs.qualified]
    assert len(hit) == 126 and hit.run_start.nunique() == 27
    assert hit.event.iloc[-1] == "2026-12-16" and hit.month_start.iloc[-1] == "2026-11-16"
    assert round(hit.share_pct.iloc[-1], 1) == 18.1 and hit.fit_n.iloc[-1] == 753
    recent = hit.loc[hit.run_start == "2026-11-11", "DXY +10"].dropna()
    assert len(recent) == 7 and (recent > 0).all()
    near = read("t06_nearest")
    assert (near.loc[near.asset == "DXY", "DXY +10"] < 0).sum() == 7
    for n in (10, 20):
        for asset in ("DXY", "EURUSD"):
            np.testing.assert_allclose(100 * (hit[f"{asset}_close{n}"] / hit[asset] - 1),
                                       hit[f"{asset} +{n}"], atol=5e-7)
        np.testing.assert_allclose(100 * (hit[f"DXY_close{n}"] / hit.day2_close - 1),
                                   hit[f"from2_to{n}"], atol=5e-7)
    lower = hit[hit.to2.lt(0)].dropna(subset=["from2_to10"])
    assert len(lower) == d[5]["n"] == 64 and lower.run_start.nunique() == 26
    assert lower.from2_to10.lt(0).sum() == 37 and round(lower.from2_to10.median(), 2) == -.36
    assert (lower.peak3_to10 > lower.DXY).sum() == 25 and lower.from2_to20.count() == 63
    marks = read("t06_clock").set_index("date")
    for field, gross in [("NY17", 3.5), ("DXY", 1.1)]:
        aim, stop, last = marks.loc[["2026-12-14", "2026-12-16", TODAY], field]
        assert aim < last < stop and round((last - aim) / (stop - last), 1) == gross
    assert marks.NY17.round(3).iloc[[0, 2, 4]].tolist() == [105.916, 106.592, 106.441]

    bi = read("t07_events")
    dec = bi[bi["sample"].eq("USDIDR · late December")]
    assert len(dec) == d[6]["n"] == 21 and dec.Dec.lt(0).sum() == 18 and round(dec.Dec.median(), 2) == -.31
    m = dec.dropna(subset=["jis_ret"])
    assert len(m) == 13 and m.jis_ret.lt(0).sum() == 11 and m.Dec.lt(0).sum() == 11
    assert (np.sign(m.jis_ret) != np.sign(m.Dec)).sum() == 4
    live = bi[bi.cohort.eq("Defence")]
    assert live.fx_21_pct.gt(0).all() and live.policy_bp.gt(0).all()
    assert set(live.event[live.event.str.slice(5, 7) == "12"]) == {"2026-12-16"}
    for symbol, n, above, center in [("USDIDR", 26, 17, .69), ("ID10Y", 24, 14, 22.09)]:
        x = live.loc[live.asset.eq(symbol), "+20"].dropna()
        assert len(x) == n and x.gt(0).sum() == above and round(x.median(), 2) == center

    asia, variants, decisions = read("t08_events"), read("t08_windows"), read("t08_decisions")
    assert asia.groupby("event").asset.nunique().eq(9).all()
    assert (asia.pre < asia.event).all() and (asia.first_at_or_after >= asia.event).all()
    basket = asia[asia.asset == "Asia"].set_index("event")
    assert basket.index[-1] == "2026-12-17" and basket.banks.iloc[-1] == 4
    assert basket.banks.iloc[:-1].eq(3).all() and basket.iloc[-1][["+20", "+60"]].isna().all()
    for horizon in (20, 60):
        key = f"+{horizon}"
        np.testing.assert_allclose(100 * (asia[f"level{horizon}"] / asia.level - 1), asia[key], atol=1e-6)
        q = asia.pivot(index="event", columns="asset", values=key).dropna()
        assert len(q) == d[7]["n"] == 19 and (q.Asia * q.DXY < 0).sum() == 16
    for width, size, center in [(14, 7, -2.08), (15, 10, .61)]:
        w = variants[variants.calendar_dates.eq(width) & variants.reset & variants.dxy_above50.eq(1)]
        assert w.Asia60.count() == size and round(w.Asia60.median(), 2) == center
    assert decisions.bank.tolist() == ["RBI", "BI", "BSP", "CBC", "BoT"]
    assert decisions.surprise_bp.dropna().tolist() == [25, 25, 0, 0]
    np.testing.assert_allclose(100 * (decisions.actual - decisions.pre_forecast), decisions.surprise_bp)

    rupee, auctions, bounds = read("t09_events"), read("t09_auctions"), read("t09_bounds")
    assert rupee.signal.all() and (rupee.entry > rupee.previous_high).all()
    assert (rupee.rv20_pct < rupee.q25_pct).all() and (rupee.high_to == rupee.pre).all()
    for n in (5, 20):
        np.testing.assert_allclose(100 * (rupee[f"price{n}"] / rupee.entry - 1),
                                   rupee[f"+{n} %"], atol=5e-7)
    closing = rupee[rupee["sample"].eq("USDINR · Closing marks")]
    assert len(closing) == d[8]["n"] == 189 and closing.spaced.sum() == 66
    assert round(closing["+20 %"].median(), 2) == 0
    for r in rupee.itertuples():
        previous = auctions[auctions.date.between(r.rbi_from, r.rbi_to)]
        test = {(True, True): "Both", (True, False): "Injection only",
                (False, True): "Absorption only", (False, False): "No match"}
        assert r.context == test[previous["add"].any(), previous.drain.any()]
        assert (pd.Timestamp(r.event) - pd.Timestamp(r.rbi_from)).days == 7
        assert (pd.Timestamp(r.event) - pd.Timestamp(r.rbi_to)).days == 1
    injection = closing[closing.context.eq("Injection only")]
    assert len(injection) == 27 and injection.spaced.sum() == 9
    assert injection["+20 %"].gt(0).sum() == 6 and round(injection["+20 %"].median(), 2) == -.37
    assert auctions.loc[auctions.date.ge("2026-12-14"), "injection_crore"].sum() == 306509
    unwind = read("t09_reversals")
    known = unwind.dropna(subset=["result"])
    assert known.reversal.tolist() == [f"2026-12-{day}" for day in (22, 28, 30, 31)]
    assert known.allotted_crore.sum() == 406525 and known.allotted_crore.iloc[1:].sum() == 306509
    assert known.allotted_crore.max() == 183708
    assert unwind.iloc[-1].notified_crore == 100000 and pd.isna(unwind.iloc[-1].allotted_crore)
    h = bounds.marks
    step = np.maximum(bounds.sum_log / (20 - h), np.log(bounds.remaining_high / bounds.spot) / h)
    ss = bounds.sum_squared_log + h * step**2 - (bounds.sum_log + h * step)**2 / 20
    np.testing.assert_allclose(100 * np.sqrt(252 * ss / 19), bounds.min_breakout_rv_pct)
    np.testing.assert_allclose((bounds.rv_rank63 + 3 * bounds.rv_rank64) / 4, bounds.q25_cap_pct)
    assert bounds.excluded.equals(bounds.min_breakout_rv_pct >= bounds.q25_cap_pct)
    assert bounds.excluded.equals(h <= 5) and (bounds.example_rv_pct[h == 6] < bounds.example_q25_pct[h == 6]).all()
    fifth = bounds[(bounds["sample"] == "Closing marks") & h.eq(5)].iloc[0]
    assert round(fifth.min_breakout_rv_pct, 2) == 4.40 and round(fifth.q25_cap_pct, 2) == 4.23

    tw, my = read("t10_taiwan"), read("t10_malaysia")
    assert tw.iloc[-1].release_date == "2026-12-22" and tw.iloc[-1].release_sgt == "16:00"
    assert my.iloc[-1].release_date == TODAY and my.iloc[-1].actual == 1.9
    assert tw.iloc[-1][["actual", "calendar_forecast"]].isna().all()
    assert tw.iloc[-1].low_yoy == 57.6 and tw.iloc[-1].high_yoy == 62.7
    assert d[9]["n"] == 102
    for frame, fields, target, size, mae in [
            (tw, ["lag_orders", "exports", "korea_20d", "sox_yoy"], "actual", 102, (4.942, 6.393)),
            (my, ["basket_mom", "ron97_mom"], "index_mom", 53, (.106, .103))]:
        assert frame.reference_month.is_unique and frame.reference_month.is_monotonic_increasing
        assert frame.iloc[-1].reference_month == "2026-11" and frame.iloc[-2].reference_month == "2026-10"
        x = np.column_stack([np.ones(len(frame)), frame[fields]])
        beta = np.linalg.lstsq(x[:-1], frame[target][:-1].to_numpy(), rcond=None)[0]
        fit = x @ beta
        if target == "index_mom":
            fit = 100 * (frame.previous_index * (1 + fit/100) / frame.year_ago_index - 1)
        np.testing.assert_allclose(fit, frame.model, atol=2e-6, rtol=1e-6)
        historical = frame.iloc[:-1].dropna(subset=["actual", "calendar_forecast", "model"])
        assert len(historical) == size
        errors = historical[["calendar_forecast", "model"]].sub(historical.actual, axis=0).abs()
        assert tuple(errors.mean().round(3)) == mae
        prior = frame[frame.prior_forecast.notna()]
        assert (pd.to_datetime(prior.prior_saved_utc, utc=True) <= pd.to_datetime(prior.prior_cut_utc, utc=True)).all()
    assert round(tw.iloc[-1].model, 1) == 64.9 and round(tw.iloc[-1].without_lag, 1) == 49.8
    assert round(my.iloc[-1].model, 2) == 1.91

    gold = read("t11_events")
    assert gold.year.tolist() == list(range(2000, 2026)) and (gold.real_date < gold.pre).all()
    assert gold.pre.str.slice(5, 10).lt("12-22").all() and gold.dec_end.str.slice(5, 7).eq("12").all()
    assert gold.jan_end.str.slice(5, 7).eq("01").all()
    for n in (21, 63):
        np.testing.assert_allclose(100 * (gold.real_pct - gold[f"real{n}_base"]), gold[f"real{n}_bp"],
                                   atol=2e-7)
    for key, start, end, wins, center in [("Dec", "level", "dec_level", 10, .95),
                                         ("ThroughJan", "level", "jan_level", 14, 5.70),
                                         ("Jan", "dec_level", "jan_level", 13, 5.10),
                                         ("first_jan_to_jan", "first_jan_level", "jan_level", 13, 4.15)]:
        np.testing.assert_allclose(100 * (gold[end] / gold[start] - 1), gold[key], atol=5e-7)
        strong = gold.loc[gold.real63_bp > 0, key]
        assert len(strong) == d[10]["n"] == 15 and strong.gt(0).sum() == wins
        assert round(strong.median(), 2) == center
    match = gold[(gold.real21_bp < 0) & (gold.real63_bp > 0)]
    assert len(match) == 4 and (match.w.gt(0) & match.m.gt(0) & match.ma50.eq(1)).all()
    assert read("t11_targets").iloc[0][["w", "m"]].lt(0).all()
    archive = gold.loc[gold.year == 2009].iloc[0]
    assert archive["report"] == "2009-12-15" and archive.released == "2009-12-18"
    assert archive.net == 208088 and archive.change == 277 and archive.rank_n == 14 and pd.isna(archive.pctile)
    later = gold.loc[gold.year >= 2006].groupby(np.sign(gold.real63_bp)).ThroughJan.median()
    assert round(later[-1], 2) == 5.47 and round(later[1], 2) == 5.68

    uk, rba, bars = read("t12_uk"), read("t12_rba"), read("t12_intraday")
    assert uk.event.is_unique and rba.event.is_unique and len(uk) == 75 and len(rba) == 200
    np.testing.assert_allclose(uk.final_qoq - uk.prior_qoq, uk.revision_pp, atol=1e-8)
    assert (uk.loc[uk.revision_pp > 0, "current_account_row"]).all()
    assert uk.current_account_row.sum() == 74
    x = bars[bars.complete]
    for end, start, key in [("after", "before", "first_30m"), ("level0", "after", "after30_to_ny"),
                            ("level5", "after", "after30_to_5")]:
        np.testing.assert_allclose(100 * (x[end] / x[start] - 1), x[key], atol=3e-7)
    euro = x[x.asset.eq("EURGBP")]
    higher, tenth = euro[euro.revision_pp > 0], euro[euro.revision_pp == .1]
    assert len(higher) == d[11]["n"] == 23 and higher.after30_to_ny.lt(0).sum() == 18
    assert round(higher.after30_to_ny.median(), 3) == -.121
    assert len(tenth) == 17 and tenth.after30_to_ny.lt(0).sum() == 12 and tenth.after30_to_5.lt(0).sum() == 8
    assert round(tenth.after30_to_ny.median(), 3) == -.078
    assert rba.action.eq("hold").sum() == 146
    aud = x[x.asset.eq("AUDUSD") & x.action.eq("hold")]
    for tag, n, up in [("hawk", 28, 14), ("dove", 35, 16)]:
        z = aud.loc[aud.tag.eq(tag), "first_30m"]
        assert len(z) == n and z.gt(0).sum() == up


def check_states(frame):
    """No state from after the pre-close. Empty TFF and missing controls stay empty."""
    assert frame.pre.notna().all() and frame.pre.le(TODAY).all()
    for field in ("ydate", "report", "released", "w_start", "m_start"):
        valid = frame[field].notna()
        assert frame.loc[valid, field].le(frame.loc[valid, "pre"]).all(), field
    r = frame[frame.released.notna()]
    assert (r.report < r.released).all()
    early = r[r.asset.isin(["DXY", "WTI", "Brent", "Gold"])]
    assert (early.released < early.pre).all()
    assert frame.net.notna().equals(frame.report.notna())
    assert frame.pctile.dropna().between(0, 100).all()
    for n in (50, 200):
        mean, binary = frame[f"mean{n}"], frame[f"ma{n}"]
        compare = mean.notna() & ~np.isclose(frame.level, mean, rtol=2e-9, atol=1e-10)
        assert (binary[compare] == (frame.level[compare] > mean[compare])).all()
    assert frame.rv.dropna().ge(0).all()
    assert (frame.window.str.len() > 15).all()


def masks(x, f):
    threshold = {"rv": 1, "pctile": 50}.get(f, 0)
    base = {">": x > threshold, "<=": x <= threshold}
    if f in ("w", "m"):
        base.update({"=": x == 0, "<": x < 0})
    if f in ("zw", "zm"):
        base.update({"<-1": x < -1, "-1..+1": (x >= -1) & (x <= 1), ">+1": x > 1})
    return base


def split_check(ledger, cells):
    """Compute each published n, sign count, mean and median from rounded event rows."""
    names = list(cells.outcome.unique())
    c = cells.set_index(["feature", "bucket", "outcome"], verify_integrity=True)
    assert set(cells.feature) == FEATURES and set(names).issubset(ledger.columns)
    values = ledger[names].to_numpy(dtype=float)
    covered = 0
    for f in FEATURES:
        for label, test in masks(ledger[f].to_numpy(dtype=float), f).items():
            for i, name in enumerate(names):
                row = c.loc[(f, label, name)]
                y = values[test, i]
                y = y[np.isfinite(y)]
                assert len(y) == row.n and row.up == (y > 0).sum()
                assert row.flat == (y == 0).sum() and row.down == (y < 0).sum()
                expected = [np.mean(y), np.median(y)] if len(y) else [np.nan, np.nan]
                np.testing.assert_allclose(row[["mean", "median"]].to_numpy(dtype=float),
                                           expected, rtol=3e-8, atol=2e-8, equal_nan=True)
                covered += 1
    assert covered == len(c)
    return names


def neighbour_check(ledger, target, closest, names, k):
    """Reconstruct C12-style equal-block distances independent of the reporting functions."""
    assert len(closest) <= k and closest.pre.lt(target.pre).all()
    assert closest.distance.is_monotonic_increasing
    assert closest.blocks.ge(3).all() and closest[names].notna().all().all()
    groups = (("w", "m", "zw", "zm"), ("ma50", "ma200"), ("y5", "y21"),
              ("net", "pctile", "change"), ("rv", "dxy5"))
    losses, measured = [], []
    for group in groups:
        if group[0] == "y5" and target.asset in {"US2Y", "UK2Y"}:
            continue
        terms = []
        for col in group:
            x = ledger[col].astype(float)
            if pd.isna(target[col]) or not (x.std() > 1e-10):
                continue
            terms.append(((x - target[col]) / x.std()) ** 2)
        if terms:
            z = pd.concat(terms, axis=1)
            measured.append(z.notna().any(axis=1))
            losses.append(z.fillna(1).mean(axis=1))
    if not losses:
        assert closest.empty
        return
    active = pd.concat(measured, axis=1).sum(axis=1)
    distance = np.sqrt(pd.concat(losses, axis=1).mean(axis=1))
    valid = active.ge(3) & ledger.pre.lt(target.pre) & ledger[names].notna().all(axis=1)
    eligible = ledger.loc[valid].assign(distance=distance[valid])
    order = eligible.sort_values(["distance", "pre"], ascending=[True, False], kind="stable").head(k)
    np.testing.assert_allclose(closest.distance, order.distance, rtol=2e-6, atol=2e-6)
    assert Counter(closest.pre) == Counter(order.pre)
    for _, r in closest.iterrows():
        same = ledger[ledger.pre == r.pre]
        assert (same[names].to_numpy() == r[names].to_numpy()).all(axis=1).any()


def ledger_check(stem):
    tables = {k: read(stem + "_" + k) for k in ("events", "nearest", "splits", "targets")}
    events, near, splits, targets = tables.values()
    assert set(events["sample"]) == set(splits["sample"]) == set(targets["sample"])
    assert set(near["sample"]).issubset(set(targets["sample"])) and targets["sample"].is_unique
    for frame in (events, near, targets):
        check_states(frame)
    for sample, ledger in events.groupby("sample", sort=False):
        try:
            cells = splits[splits["sample"] == sample]
            target = targets[targets["sample"] == sample].iloc[0]
            closest = near[near["sample"] == sample]
            assert ledger.asset.eq(target.asset).all() and cells.asset.eq(target.asset).all()
            names = split_check(ledger, cells)
            neighbour_check(ledger, target, closest, names, 10 if stem == "t03" else 7)
        except Exception as exc:
            raise AssertionError(f"{stem} · {sample}") from exc
    result = (len(targets), len(events), len(splits), len(near))
    print(stem, "samples / rows / cells / nearest", *result)
    return result


def main():
    assert __debug__, "Run without -O"
    assert sha256(Path("../../", TASK).read_bytes()).hexdigest() == CHECKSUM
    verify()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", action="store_true", help="Also verify the exact 21 Dec public inputs in D07_WORK.")
    args = parser.parse_args()
    entries = sources()
    if args.cache:
        payload_check()
    leads = documents()
    headlines()
    counts = np.sum([ledger_check(stem) for stem in TOPICS if stem != "t10"], axis=0)
    print(f"{len(TOPICS)} topics, {leads} ranked items, {entries} retrieval records")
    print("Total samples / event rows / cells / nearest", *counts)


if __name__ == "__main__":
    main()
