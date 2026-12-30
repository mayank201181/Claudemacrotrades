"""Offline verification of the published D06 report. No network or raw market cache required."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

import numpy as np
import pandas as pd
from PIL import Image

from sources import CODE, CHARTS, END, HOSTS, CHECKSUM, TASK, verify

TOPICS = [f"t{i:02d}" for i in range(1, 13)]
TODAY = str(END.date())
HOSTS_USED = HOSTS | {"github.com", "codeload.github.com", "api.github.com",
                      "www.bis.org", "www.rba.gov.au", "www.bankofengland.co.uk",
                      "datafeed.dukascopy.com", "indexes.nikkei.co.jp"}
FEATURES = {"w", "m", "zw", "zm", "ma50", "ma200", "net", "pctile", "change", "rv", "y5", "y21"}


def read(name):
    return pd.read_csv(CODE / (name + ".csv"), low_memory=False)


def sources():
    """Receipts should name only the public source, never a signed download redirect."""
    total = 0
    for file in sorted(CODE.glob("*_sources.csv")):
        d = pd.read_csv(file)
        assert d.sha256.str.fullmatch("[0-9a-f]{64}").fillna(False).all(), file
        time = next(col for col in ("fetched_utc", "retrieved_utc") if col in d)
        dates = pd.to_datetime(d[time], utc=True, format="mixed")
        assert dates.notna().all() and (dates.dt.strftime("%Y-%m-%d") == "2026-12-20").all(), file
        for url in d.url:
            parsed = urlsplit(url)
            assert parsed.scheme == "https" and parsed.hostname in HOSTS_USED, (file, parsed.hostname)
            assert not parsed.username and not parsed.password and not parsed.port
            assert not re.search("(?i)token=|key=|secret=|signature=|sig=", parsed.query), file
            if parsed.hostname in {"raw.githubusercontent.com", "codeload.github.com"}:
                assert re.search(r"/[a-f0-9]{40}(?:/|$)", parsed.path), (file, parsed.path)
        total += len(d)
    cov = read("market_coverage")
    assert cov.asset.is_unique and cov.n.gt(0).all()
    assert cov.sha256.str.fullmatch("[0-9a-f]{64}").all()
    assert (cov.stale_days == (END - pd.to_datetime(cov.end)).dt.days).all()
    assert not cov.stale_days.lt(0).any()
    assert set(cov.loc[cov.stale_days > 0, "asset"]) == {"JP2Y", "JP10Y"}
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
        for ref in (f"charts/{stem}.png", f"code/{stem}_states.md"):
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
                    assert u.fragment in {s.lower().replace(" ", "-") for s in headings}, dest
        assert "/workspace/" not in content and "file://" not in content
    return len(leads)


def headlines():
    """Reconstruct the key figures from event rows independently of the editorial ranking."""
    ns = [row["n"] for row in json.loads(Path("codex_research.json").read_text())]
    cnh = read("t01_cnh")
    panel = read("t01_events")
    below = panel[(panel.asset == "USDCNH") & (panel.level < panel.mean200)]
    assert ns[0] == len(cnh) == len(below) == 8 and cnh.dec.lt(0).all() and cnh.high.gt(0).all()
    np.testing.assert_allclose(below.Dec, cnh.dec)
    assert (round(cnh.dec.median(), 2), round(cnh.high.median(), 2)) == (-.22, .16)
    assert cnh.dec.gt(-.02).sum() == 2 and cnh.dxy_dec.lt(0).sum() == 6
    assert (cnh.loc[cnh.dxy_dec > 0, "dec"] * 100).round(2).tolist() == [-7.09, -.32]
    assert below.level.lt(below.mean50).all() and below.m.lt(0).all()
    friday = read("t01_targets").set_index("asset").loc["USDCNH"]
    assert friday.mean50 < friday.level < friday.mean200 and friday.m > 0
    assert round(friday.next_ma_cross, 5) == 6.75363 and friday.next_21_start == "2026-11-20"
    assert round(friday.next_50_cross, 5) == 6.67450 and friday.next_50_cross < friday.next_21_base
    assert round(100 * (friday.next_50_cross / friday.level - 1), 2) == -.54
    eq = read("t01_equity").query("kospi_above == 0 and nifty_above == 1")
    assert len(eq) == 4 and eq.nifty.gt(eq.kospi).all()

    demands = read("t02_calls")
    posts = demands[demands.post.str.startswith("P", na=False)]
    for subset, expected in ((demands, (62, 47, 13)), (posts, (35, 28, 7))):
        s = subset.status
        assert (len(s), s.isin(["Y", "M", "N"]).sum(), (s == "Y").sum()) == expected
    fx = read("t02_events")
    fx = fx[fx.retained]
    down = fx[fx.D1 < 0]
    assert len(fx) == ns[1] == 33 and len(down) == 14 and down.D10.ge(0).sum() == 9
    assert (fx.D1 * fx.D10 <= 0).sum() == 16 and (fx.D0 * fx.D9 <= 0).sum() == 11

    kr = read("t03_months")
    assert len(kr) == ns[2] == 119 and (kr.raw_pp * kr.day_pp < 0).sum() == 37
    assert kr.paired.sum() == 9 and (kr.reported_pp * kr.reported_day_pp < 0).sum() == 4
    assert round((1.834 * 15.5 / 16.5 - 1) * 100, 1) == 72.3

    pce = read("t04_events")
    joint = pce.query("asset == 'US2Y' and hike_pct > 70 and w > 0")
    small = joint[joint.priced_bp <= 25]
    assert len(joint) == ns[3] == 15 and len(small) == 7 and small.z.gt(0).sum() == 1
    for cohort, slope in ((joint, 1.82), (small, -.53)):
        z, y = cohort.z, cohort.D0
        assert round(z.cov(y) / z.var(), 2) == slope
    cov = (joint.z - joint.z.mean()) * (joint.D0 - joint.D0.mean())
    assert round(cov[joint.event == "2023-02-24"].sum() * 100 / cov.sum()) == 86
    soft = joint.loc[joint.z < 0, "event"]
    eur = pce[(pce.asset == "EURUSD") & pce.event.isin(soft)]
    assert len(eur) == 3 and eur.D0.gt(0).sum() == 1
    assert read("t04_targets").set_index("asset").loc["EURUSD", "pctile"] < 1

    brent = read("t05_events")
    move = read("t05_targets").w.item()
    strikes = brent[brent.w >= move]
    gains = strikes[strikes.FriMon > 0]
    assert round(move, 2) == 6.19 and len(strikes) == ns[4] == 8 and len(gains) == 3
    assert strikes.pre.str.startswith("2026").sum() == 6 and strikes.faded5.sum() == 5
    assert gains.touched5.sum() == 3 and gains.faded5.sum() == 2 and strikes.ends_across5.sum() == 1
    assert round((87.80 / 90.02 - 1) * 100, 2) == -2.47

    holds = read("t06_events").query("asset == 'USDCNH'")
    assert len(holds) == ns[5] == 31 and holds.D0.lt(0).sum() == 25
    assert holds.groupby(holds.stronger.ge(3)).D0.median().round(2).tolist() == [-.09, -.09]

    fx = read("t07_events").query("period == '21–24 Dec'")
    assert ns[6] == 5 and fx.groupby("asset").size().tolist() == [5] * 5
    assert fx.pre.str.endswith("-12-21").all() and fx.end.str.endswith("-12-24").all()
    assert fx.sessions.eq(3).all() and fx.end_pct.abs().lt(1.2).all()
    assert fx.loc[fx.high_pct >= 1.2, "asset"].tolist() == ["AUDUSD", "AUDUSD"]
    assert fx.loc[fx.low_pct <= -1.2, "asset"].tolist() == ["USDCAD"]
    aud = fx.query("asset == 'AUDUSD' and entry_lag_min <= 15 and exit_lag_min <= 15")
    assert len(aud) == 4 and aud.high_pct.ge(1.2).sum() == 1

    sgd = read("t08_events").query("group == 'Below'")
    assert len(sgd) == ns[7] == 20 and sgd.m1_bp.gt(0).sum() == 19
    assert sgd.m1_to_15_bp.gt(0).sum() == 9 and sgd.D0_pct.gt(0).sum() == 11
    mx = read("t09_dates").query("clock == 'NY daily label' and included")
    high = mx[mx.high52 == "yes"]
    assert len(mx) == 6 and len(high) == ns[8] == 1 and high.event.item() == "2026-11-25"
    assert high.MXN_20.isna().all() and high.MEXBOL_20.isna().all()
    assert (round(high.MXN_5.item(), 2), round(high.MEXBOL_5.item(), 2)) == (.38, .99)

    rallies = read("t10_dates")
    prior = rallies[rallies.event < TODAY]
    divergent = prior[prior.buckets_wider >= 2]
    assert len(prior) == 73 and prior.vix_close.min() > rallies.loc[rallies.event == TODAY, "vix_close"].item()
    assert len(divergent) == ns[9] == 22 and divergent.spx10.gt(0).sum() == 16
    assert (rallies.loc[rallies.event == TODAY, "status"] == "pending").all()

    india = read("t11_events")
    both = india[india["sample"].str.startswith("Both conditions")]
    assert len(both) == 6 and set(both.event) == {"2026-11-23", "2026-12-02"}
    assert both.deficit_tn.gt(0).all() and both.spread_bp.gt(0).all()
    assert both[["plus20", "plus60"]].count().sum() == ns[10] == 0

    notices = read("t12_notice_fx").dropna(subset=["exact_week_pct"])
    closes = read("t12_events").query("asset == 'USDJPY' and cohort == 'Notice'")
    assert len(notices) == len(closes) == ns[11] == 3
    assert notices.m60_bp.lt(0).all() and notices.exact_week_pct.gt(0).sum() == 2 and closes.week.gt(0).all()


def check_states(frame):
    """No state from after the pre-close. Empty TFF and missing controls stay empty."""
    assert frame.pre.notna().all() and frame.pre.le(TODAY).all()
    for field in ("ydate", "report", "released", "w_start", "m_start"):
        valid = frame[field].notna()
        assert frame.loc[valid, field].le(frame.loc[valid, "pre"]).all(), field
    r = frame[frame.released.notna()]
    assert (r.report < r.released).all()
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


def neighbour_check(ledger, target, closest, names):
    """Reconstruct C12-style equal-block distances independent of the reporting functions."""
    assert len(closest) <= 7 and closest.pre.lt(target.pre).all()
    assert closest.distance.is_monotonic_increasing
    assert closest.blocks.ge(3).all() and closest[names].notna().all().all()
    groups = (("w", "m", "zw", "zm"), ("ma50", "ma200"), ("y5", "y21"),
              ("net", "pctile", "change"), ("rv", "dxy5"))
    losses, measured = [], []
    for group in groups:
        if group[0] == "y5" and target.asset == "US2Y":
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
    order = eligible.sort_values(["distance", "pre"], ascending=[True, False], kind="stable").head(7)
    np.testing.assert_allclose(closest.distance, order.distance, rtol=2e-6, atol=2e-6)
    assert Counter(closest.pre) == Counter(order.pre)
    for r in closest.itertuples():
        same = ledger[ledger.pre == r.pre]
        assert (same[names].to_numpy() == np.array([getattr(r, key) for key in names])).all(axis=1).any()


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
            neighbour_check(ledger, target, closest, names)
        except Exception as exc:
            raise AssertionError(f"{stem} · {sample}") from exc
    result = (len(targets), len(events), len(splits), len(near))
    print(stem, "samples / rows / cells / nearest", *result)
    return result


def main():
    assert __debug__, "Run without -O"
    assert sha256(Path("../../", TASK).read_bytes()).hexdigest() == CHECKSUM
    verify()
    entries = sources()
    leads = documents()
    headlines()
    counts = np.sum([ledger_check(stem) for stem in TOPICS], axis=0)
    print(f"{len(TOPICS)} topics, {leads} ranked items, {entries} retrieval records")
    print("Total samples / event rows / cells / nearest", *counts)


if __name__ == "__main__":
    main()
