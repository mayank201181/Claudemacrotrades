"""Offline verification of the published D09 report. No network or raw market cache required."""
import argparse
from collections import Counter
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

import numpy as np
import pandas as pd
from PIL import Image

# The default verifier reads only committed files. Original payload checks are opt-in.
os.environ.setdefault("D09_WORK", str(Path.cwd().parent.parent.parent / ".d09-offline"))
from sources import CACHE, CODE, CHARTS, END, HOSTS, WORK, verify

TOPICS = [f"t{i:02d}" for i in range(1, 11)]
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
    """With the original external cache, independently re-hash all acquired files."""
    by_digest = {}
    done = {}
    for file in sorted(CODE.glob("*_sources.csv")):
        group = "cache" if file.stem == "market_sources" else file.stem[:3]
        for r in pd.read_csv(file).itertuples():
            assert not Path(r.file).is_absolute() and ".." not in Path(r.file).parts
            paths = [WORK / group / r.file, CACHE / r.file]
            if r.sha256 in by_digest:
                continue
            for path in paths:
                if path.is_file():
                    if path not in done:
                        with path.open("rb") as stream:
                            done[path] = file_digest(stream, "sha256").hexdigest()
                    if done[path] == r.sha256:
                        by_digest[r.sha256] = path
                        break
            else:
                raise AssertionError(f"{file.name} original bytes unavailable for {r.file}")
    print(f"{len(by_digest)} distinct public payloads match the frozen receipts")


def sources():
    """Check publication dates and permitted receipt origins. No network needed."""
    total = 0
    for file in sorted(CODE.glob("*_sources.csv")):
        d = pd.read_csv(file)
        assert len(d) > 0 and d.file.is_unique and d.file.notna().all(), file
        assert d.sha256.str.fullmatch("[0-9a-f]{64}").fillna(False).all(), file
        time = next(col for col in ("fetched_utc", "retrieved_utc") if col in d)
        dates = pd.to_datetime(d[time], utc=True, format="mixed")
        assert dates.notna().all() and (dates.dt.strftime("%Y-%m-%d") == "2026-12-23").all(), file
        for row in d.itertuples():
            parsed = urlsplit(row.url)
            assert parsed.scheme == "https" and parsed.hostname in HOSTS_USED, (file, parsed.hostname)
            assert not parsed.username and not parsed.password and not parsed.port
            assert not re.search(r"(?i)(?:^|&)(?:token|key|secret|signature|sig|x-amz-credential)=", parsed.query), file
        total += len(d)
    cov = read("market_coverage")
    assert cov.asset.is_unique and cov.n.gt(0).all()
    assert cov.sha256.str.fullmatch("[0-9a-f]{64}").all()
    assert (cov.stale_days == (END - pd.to_datetime(cov.end)).dt.days).all()
    assert not cov.stale_days.lt(0).any()
    assert re.fullmatch(r"[0-9a-f]{64}  positions.csv\n", (CODE / "positions.sha256").read_text())
    checks = read("close_check").set_index("asset")
    assert checks.date.eq(cov.set_index("asset").loc[checks.index, "end"]).all()
    np.testing.assert_allclose(checks.mark, cov.set_index("asset").loc[checks.index, "last"])
    tff = read("position_check")
    assert (tff.long - tff.short == tff.net).all()
    assert (tff.report < tff.released).all() and tff.released.le(TODAY).all()
    assert ((END - pd.to_datetime(tff.report)).dt.days == tff.age_days).all()
    print(f"{total:,} source receipts across {len(list(CODE.glob('*_sources.csv')))} manifests")
    return total


def documents():
    """Check PM copy, chart files, digest schema and local evidence paths."""
    report = Path("stands_out.md").read_text()
    digest = json.loads(Path("codex_research.json").read_text())
    pieces = report.split("\n## ")
    assert len(pieces) == 12 and pieces[-1].startswith("Sources wanted")
    leads = re.findall(r"^(\d+)\. (.+)$", pieces[0], re.M)
    assert 1 <= len(leads) <= 8
    for i, (number, line) in enumerate(leads, 1):
        assert str(i) == number and re.search(r"\bn=\d+", line), line
    assert len(digest) == len({d["topic"] for d in digest}) == 10
    assert set(CHARTS.iterdir()) == {CHARTS / (stem + ".png") for stem in TOPICS}
    for k, (stem, d) in enumerate(zip(TOPICS, digest, strict=True), 1):
        assert set(d) == {"topic", "headline", "n", "caveat", "assets", "as_of", "base_rate", "why_rejected"}
        assert d["as_of"] == TODAY and type(d["n"]) is int and d["n"] >= 0
        assert all(isinstance(d[f], str) and d[f].strip() for f in ("topic", "headline", "base_rate", "caveat"))
        assert isinstance(d["assets"], list) and d["assets"] and len(set(d["assets"])) == len(d["assets"])
        section = pieces[k]
        assert d["topic"] in section.splitlines()[0], stem
        assert re.search(r"^\| .+\|$", section, re.M) and section.count("![") == 1, stem
        refs = [f"charts/{stem}.png"]
        if (CODE / (stem + "_sources.csv")).exists():
            refs.append(f"code/{stem}_sources.csv")
        refs.append(f"code/{stem}_states.md")
        for ref in refs:
            assert f"]({ref})" in section, (stem, ref)
        with Image.open(CHARTS / f"{stem}.png") as img:
            assert img.format == "PNG" and img.width >= 1100 and img.height >= 420
            rgb = img.convert("RGB")
            ink = np.asarray(rgb.resize((400, 200))).min(axis=2)
            assert (ink < 145).mean() > .004 and (ink > 246).mean() > .3
        assert (CODE / (stem + ".py")).is_file()
    candidates = Path("confirm_candidates.md").read_text()
    assert 1 <= len(re.findall(r"^## [0-9]+[.] ", candidates, flags=re.M)) <= 3
    for path in [Path("stands_out.md"), Path("confirm_candidates.md"), *sorted(CODE.glob("*.md"))]:
        content = path.read_text()
        for dest in re.findall(r"\]\(([^()\n]+)\)", content):
            u = urlsplit(dest)
            if u.scheme:
                assert u.scheme == "https", (path, dest)
            elif u.path or u.fragment:
                target = (path.parent / unquote(u.path) if u.path else path).resolve()
                assert target.is_relative_to(Path.cwd()) and target.is_file(), (path, dest)
                if u.fragment:
                    headings = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
                    slugs = {re.sub(r"[^\w -]", "", s.lower()).replace(" ", "-") for s in headings}
                    assert unquote(u.fragment) in slugs, (path, dest)
        assert "/workspace/" not in content and "file://" not in content
    return len(leads)


def check_states(frame):
    """No state from after the pre-close. Empty TFF and missing controls stay empty."""
    assert frame.pre.notna().all() and frame.pre.le(TODAY).all()
    for field in ("ydate", "report", "released", "w_start", "m_start"):
        valid = frame[field].notna()
        assert frame.loc[valid, field].le(frame.loc[valid, "pre"]).all(), field
    r = frame[frame.released.notna()]
    assert (r.report < r.released).all()
    early = r[r.asset.isin(["DXY", "Brent", "US2Y", "US5Y", "US10Y", "USBE10"])]
    assert (early.released < early.pre).all()
    if 'event' in frame:
        day = pd.to_datetime(frame.event, errors='coerce')
        assert (day.isna() | pd.to_datetime(frame.pre).lt(day)).all(), "pre-close not before event"
    # A cross-currency reference keeps the release clock and the comparable rank.
    # Contract counts across different markets have incompatible units.
    omitted = (frame["sample"].eq("All banks · NZD reference") & frame.net.isna() &
               frame.pctile.notna() & frame.change.isna())
    assert (frame.net.notna() | omitted).equals(frame.report.notna())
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
    fields = ["base_n", "base_up", "base_down", "base_flat", "base_median"]
    assert (cells.groupby("outcome")[fields].nunique(dropna=False) == 1).all().all()
    assert (cells.base_n == cells.base_up + cells.base_down + cells.base_flat).all()
    assert (cells.base_n.gt(0) == cells.base_median.notna()).all()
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
            k = int(target.get("requested_neighbours", max(5, len(closest))))
            assert k == 5
            neighbour_check(ledger, target, closest, names, k)
        except Exception as exc:
            raise AssertionError(f"{stem} · {sample}") from exc
    result = (len(targets), len(events), len(splits), len(near))
    print(stem, "samples / rows / cells / nearest", *result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", action="store_true", help="also verify original external payloads")
    parser.add_argument("--topic", nargs="+", choices=TOPICS, help="audit selected ledger(s) only")
    args = parser.parse_args()
    verify()
    if not args.topic:
        sources()
        if args.cache:
            payload_check()
            from verify import verify_prices
            verify_prices()
        print(f"{documents()} ranked observations and 10 report sections checked")
        from verify import headlines
        headlines()
    totals = np.zeros(4, dtype=int)
    for stem in args.topic or TOPICS:
        totals += np.array(ledger_check(stem))
    print("Verified samples, event rows, conditional cells, nearest rows", *totals)


if __name__ == "__main__":
    main()
