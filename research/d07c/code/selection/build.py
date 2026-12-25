"""Reconstruct D07's archived search menu, including the 3 D07b rules.

Run from research/d07c after the shared D07b prices are staged in D07_WORK.
All previous-study code and input tables come from immutable Git objects.
No previous-study checkout is modified.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import importlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from unittest.mock import patch

import numpy as np
import pandas as pd

import archived_controls

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT.parents[1]
OUT = ROOT / "selection"
D07 = "f580dbf56997dcdec98ad019a99623f5df4f688e"
D07B = "a7d86398af3d2053e7af209682407a7fab6d71f4"
C12 = "ba4d863e9534369c48c5da76053eee7df9c95d18"
BRIEF = "astra_tasks/D07c_deeper_B_leads_2026-12-21.md"
CHECKSUM = "1f702504104a423e71fd6977f763ce756755b3af544f9c74033e3bfa9c5e9bc9"
BASE = "f8ebf403905e9e1d56259a158e1cffec18c4a4ae"
SOURCES = []
METRICS = ("n", "up", "down", "flat", "mean", "median")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)


def materialize(rev, *paths):
    data = git("archive", rev, *paths)
    with tarfile.open(fileobj=BytesIO(data)) as archive:
        for member in archive:
            if not member.isfile():
                continue
            dest = WORK / "refs" / member.name
            assert dest.resolve().is_relative_to(WORK / "refs")
            dest.parent.mkdir(exist_ok=True, parents=True)
            body = archive.extractfile(member).read()
            dest.write_bytes(body)
            SOURCES.append(dict(rev=rev, file=member.name, sha256=sha256(body).hexdigest()))


def read(file):
    df = pd.read_csv(CODE / (file + ".csv"), dtype={"outcome": str}, low_memory=False)
    if "event" in df:
        df["event"] = pd.to_datetime(df.event)
    return df


def stage():
    """Import only the original Python helpers for the observed-label calculations."""
    global WORK, CODE, shared, common, original, t02, t03, t04, t05, t06, t07, t12
    assert __debug__ and Path.cwd() == ROOT
    for data in (git("cat-file", "blob", f"{BASE}:{BRIEF}"), (REPO / BRIEF).read_bytes()):
        assert sha256(data).hexdigest() == CHECKSUM, "Brief mismatch. Stop."
    shared = Path(os.environ["D07_WORK"]).resolve()
    WORK = Path(os.environ.get("SEL_RUN", shared / "selection")).resolve()
    assert not WORK.is_relative_to(REPO) and WORK != shared
    for sub in ("cache", "prices", "refs"):
        (WORK / sub).mkdir(exist_ok=True, parents=True)
    materialize(D07, "research/d07/code", "research/d07/stands_out.md")
    materialize(D07B, *[f"research/d07b/i0{i}/events.csv" for i in (1, 3, 4)])
    materialize(C12, *[f"research/c12/code/{name}.py" for name in ("fx", "early_fx", "tff", "rates")])
    CODE = WORK / "refs/research/d07/code"
    os.environ["D07_WORK"] = str(WORK)
    sys.path.insert(0, str(CODE))
    import sources
    sources.CODE = CODE
    import common, markets, t02, t03, t04, t05, t06, t07, t12
    original = importlib.import_module("check")
    assert original.__file__ == str(CODE / "check.py")
    assert sources.C12 == WORK / "refs/research/c12/code"
    # Reuse D07b for the alternative DXY regressions and the CFTC middle controls.
    checks = pd.concat([read("market_coverage"), read("reference_coverage")])
    hashes = checks.set_index("asset").sha256.to_dict()
    hashes["positions"] = (CODE / "positions.sha256").read_text().split()[0]
    for name in (*t06.ALL, "DXY", "EURUSD", "positions"):
        raw = (shared / "prices" / f"{name}.csv").read_bytes()
        assert sha256(raw).hexdigest() == hashes[name], name
        (sources.OUTPUT / f"{name}.csv").write_bytes(raw)
    # One additional index for the Nasdaq-100 middle-rank reference in D07 T04.
    url = read("market_sources").set_index("file").at["NDX.json", "url"]
    receipt = sources.fetch(("NDX.json", url, None))
    series = markets.yahoo("NDX")
    f = sources.OUTPUT / "NDX.csv"
    series.rename_axis("date").rename("value").to_csv(f, float_format="%.12g")
    assert sha256(f.read_bytes()).hexdigest() == hashes["NDX"]
    if not (OUT / "ndx.csv").exists():
        pd.DataFrame([dict(**receipt, normalized=hashes["NDX"])]).to_csv(OUT / "ndx.csv", index=False)
    else:
        published = pd.read_csv(OUT / "ndx.csv").iloc[0]
        assert published.url == url and published.normalized == hashes["NDX"]
    print("Pinned D07 modules, market hashes and D07b comparisons available", flush=True)


def write_gzip(df, path):
    df.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0, "compresslevel": 6},
              float_format="%.17g")


def check_row(expected, actual):
    """Compare aggregate fields at D07 publication precision."""
    for field in METRICS:
        if field in expected:
            a, b = expected[field], actual[field]
            if field in METRICS[:4]:
                assert a == b, (field, a, b, actual)
            else:
                assert np.isclose(a, b, atol=2e-8, rtol=3e-8, equal_nan=True), (field, a, b, actual)


class Menu:
    """Retain every label, including inactive and identical cells. Dates identify blocks."""
    def __init__(self):
        self.cells, self.observations = [], []
        self.verified = Counter()
        self.slope_panels = []

    def add(self, origin, sample, bucket, field, d, expected=None, *, values=None,
            headline=0, lead="", exclude=""):
        key = len(self.cells)
        date = d.event.to_numpy(dtype="datetime64[D]")
        y = np.asarray(d[field] if values is None else values, dtype=float)
        keep = np.isfinite(y)
        assert len(date) == len(keep)
        date, y = date[keep], y[keep]
        assert not np.isnat(date).any() and (date <= np.datetime64("2026-12-18")).all()
        ordered = date.argsort(kind="stable")
        date, y = date[ordered], y[ordered]
        row = dict(id=key, topic=int(origin[1:3]), origin=origin, sample=sample,
                   condition=bucket, field=field, headline=headline, lead=lead, exclude=exclude,
                   n=len(y), up=(y > 0).sum(), down=(y < 0).sum(), flat=(y == 0).sum(),
                   mean=np.mean(y) if len(y) else np.nan, median=np.median(y) if len(y) else np.nan)
        if expected is not None:
            check_row(expected, row)
            self.verified[origin] += 1
        self.cells.append(row)
        self.observations.extend((key, str(t), x) for t, x in zip(date, y, strict=True))
        return key

    def many(self, origin, sample, bucket, fields, d):
        for field in fields:
            self.add(origin, sample, bucket, field, d)

    def publish(self):
        cells = pd.DataFrame(self.cells)
        obs = pd.DataFrame(self.observations, columns=["id", "date", "y"])
        assert not cells.duplicated(["origin", "sample", "condition", "field"]).any()
        assert set(cells.headline) == set(range(11)) and cells.headline.count() == len(cells)
        assert cells.headline.gt(0).sum() == 10
        assert not obs.duplicated(["id", "date"]).any()
        for lead, item, variant in (("EURGBP", 1, "eurgbp_up"), ("Gold", 3, "gold_up63"),
                                    ("KOSPI", 4, "i04_k10_h60")):
            key, = cells.id[cells.lead == lead]
            values = obs[obs.id == key]
            file = WORK / f"refs/research/d07b/i0{item}/events.csv"
            ref = pd.read_csv(file)
            df = ref[(ref.variant == variant) & (ref.era == "main")].sort_values("date")
            assert list(values.date) == list(df.date)
            np.testing.assert_allclose(values.y, df.gross, rtol=0, atol=5e-9)
            print(lead, "D07b events and gross returns match", len(df))
        write_gzip(cells, OUT / "menu.csv.gz")
        write_gzip(obs, OUT / "observations.csv.gz")
        audit = cells.groupby("origin").size().rename("rows").to_frame()
        audit["archived_aggregates_verified"] = pd.Series(self.verified).reindex(audit.index, fill_value=0)
        audit.to_csv(OUT / "coverage.csv")
        pd.DataFrame(SOURCES).to_csv(OUT / "inputs.csv", index=False)
        print(len(cells), "labels", len(obs), "response memberships", sum(self.verified.values()),
              "archived aggregate rows verified")


def standard(m, topic, d):
    """Exact C12 memberships, closest prior setups and unsplit comparisons."""
    stem = f"t{topic:02}"
    cells, near, targets = [read(stem + "_" + k) for k in ("splits", "nearest", "targets")]
    for s, x in d.groupby("sample", sort=False):
        c = cells[cells["sample"] == s]
        target = targets[targets["sample"] == s].iloc[0]
        closest = near[near["sample"] == s]
        names = original.split_check(x, c)
        original.neighbour_check(x, target, closest, names, 10 if topic == 3 else 7)
        for field in names:
            anchor = {(2, "TAIEX · Before 21 Dec", "December %"): 5,
                      (7, "USDIDR · late December", "Dec"): 8,
                      (9, "USDINR · Closing marks", "+20 %"): 6}.get((topic, s, field), 0)
            lead = "EURGBP" if s.startswith("EURGBP · UK upgrade") and field == "after30_to_ny" else ""
            m.add(stem + "_events", s, "all", field, x, headline=anchor, lead=lead)
            m.add(stem + "_nearest", s, "prior setups", field, closest)
        split_rows(m, stem + "_splits", s, x, c)
    assert m.verified[stem + "_splits"] == len(cells)


def split_rows(m, origin, s, x, c):
    masks = {k: original.masks(x[k].to_numpy(float), k) for k in c.feature.unique()}
    for r in c.to_dict("records"):
        f, b = r["feature"], r["bucket"]
        m.add(origin, s, f + " " + b, r["outcome"], x[masks[f][b]], r)


def t01_extra(m, d):
    c = d[d["sample"].str.contains("D06")]
    for bucket in ["BAU", "BBD", "ABD", "AAU"]:
        x = c[c.state_200_50_21.eq(bucket)]
        for h in ["Dec", "Jan"]:
            m.add("t01_calendar", "USDCNH", bucket, h, x,
                  headline=3 if bucket == "BBD" and h == "Dec" else 0)
    for s, x in d[d.D0.notna()].groupby("sample"):
        m.add("t01_speech", s, "all", "D0", x)


def t02_extra(m, d):
    q = d[d["sample"].str.endswith("All policy dates")]
    frames = {a: x.reset_index(drop=True) for a, x in q.groupby("asset")}
    for r in read("t02_by_index").fillna({"index": ""}).to_dict("records"):
        f, b, ix = r["feature"], r["bucket"], r["index"]
        z = t02.choose(frames[r["asset"]], r["group"])
        if ix:
            v = frames[ix].loc[z.index]
            assert v.event.equals(z.event)
            both = v.ma50.eq(0) & v.ma200.eq(0)
            if f in ("ma50", "ma200", "m"):
                keep = v[f].gt(0).eq(b == ">0")
            else:
                keep = (both if f == "at or below both" else both & v.m.gt(0)).eq(b == "yes")
            z = z[keep]
        elif f == "month_day":
            z = z[z.late_december.eq(b == "18–31 Dec")]
        else:
            assert f == "all"
        for h in t02.HORIZONS:
            expected = {k: r[f"{h}_{k}"] for k in METRICS if f"{h}_{k}" in r}
            m.add("t02_by_index", r["asset"] + " / " + r["group"], f"{ix} {f} {b}".strip(),
                  h, z, expected)
    alt = read("t02_clock_checks")
    for (clock, asset), changes in alt.groupby(["alternative", "asset"]):
        x = frames[asset].set_index("event")
        replacement = changes.set_index("event")[list(t02.HORIZONS)]
        x.loc[replacement.index, replacement.columns] = replacement
        x = x.reset_index()
        for group in ["All", "Tighter"]:
            m.many("t02_clock", asset + " / " + group, clock, t02.HORIZONS, t02.choose(x, group))


def t03_extra(m, d):
    live = read("t03_live")
    live = live[live.asset.eq("KOSPI")].set_index("day")
    by_key = read("t03_conditioning").set_index(["day", "asset", "bucket", "horizon"])
    for (age, asset), x in d.groupby(["day", "asset"]):
        ref = live.loc[age].copy()
        for field in ("w", "m", "ma50", "ma200"):
            ref["k_" + field] = live.at[age - 1, field]
        for label, use in t03.cohorts(x, ref).items():
            for h in (5, 20, 60):
                key = (age, asset, label, h)
                main = asset == "KOSPI" and label == "Both below" and h == 60
                m.add("t03_conditioning", f"{asset} sale {age}", label, f"+{h}", x[use],
                      by_key.loc[key].to_dict(), headline=10 if main and age == 11 else 0,
                      lead="KOSPI" if main and age == 10 else "")
        for prefix in (("next_+", "from_prior_to_") if asset == "KOSPI" else
                       ("krx_+", "ny17_+", "from_prior_to_")):
            for label, subset in [("all", x), ("both below", x[x.both_low])]:
                m.many("t03_clocks", f"{asset} sale {age}", label,
                       [prefix + str(h) for h in (5, 20, 60)], subset)
    for match, x in read("t03_friday").groupby("matched_on"):
        for asset in ["KOSPI", "USDKRW"]:
            m.many("t03_friday", asset, "nearest by " + match,
                   [asset + "_+" + str(k) for k in (5, 20, 60)], x)
    assert m.verified["t03_conditioning"] == len(by_key)


def t04_extra(m, d):
    w = (1, 2, 4)
    fields = [f"+{h}w %" for h in w]
    post = [f"post_{h}w_pct" for h in w]
    for s, x in d.groupby("sample", sort=False):
        for side in ["Fell", "Rose"]:
            z = x[x.prior.eq(side)]
            m.many("t04_prior", s, side, fields, z)
            m.many("t04_through", s, side, fields, x[x.through.eq(side)])
            m.add("t04_first", s, side, fields[-1], z[z.run_week.eq(1)])
            m.add("t04_post", s, side, post[-1], z)
            for h, field in zip(w, fields):
                exact = pd.to_datetime(z[f"end_{h}w"]).eq(z.event + pd.Timedelta(weeks=h))
                m.add("t04_exact", s, side, field, z[z.event.dt.weekday.eq(1) & exact])
    p = pd.read_csv(WORK / "prices/positions.csv", parse_dates=["released", "report"])
    for asset, n in (("EURUSD", 374), ("NDX", 224)):
        hist, target, middle = t04.marks(asset, t04.panel(asset, p))
        a = hist[hist["tail"].eq(target["tail"]) & hist.prior.eq(target.prior)]
        assert target.prior == "Fell" and middle[fields[-1]].count() == n
        m.many("t04_live", asset, "tail after decline", post[:2], a)
        m.many("t04_live", asset, f"tail week {target.run_week}", fields + post,
               a[a.run_week.eq(target.run_week)])
        m.many("t04_live", asset, "middle after decline", fields + post, middle)


def t05_extra(m, d):
    event = d[d.first_week.isna()].copy()
    for field in ("flow", "timed", "weekend_or_timed", "quarantined"):
        event[field] = event[field].astype(bool)
    for field in ("pre", "end5"):
        event[field] = pd.to_datetime(event[field])
    core = event[event["sample"].str.contains("export facilities")]
    extra = event[event["sample"].str.contains("additional")]
    sea = event[event["sample"].str.contains("shipping")]
    wide = pd.concat([core, extra]).sort_values("pre")
    assert wide.pre.is_unique and len(wide) == len(event) - len(sea)
    # Collect memberships where D07 computes each table row. Direct the legacy
    # emitter to scratch so that the original summary remains an independent check.
    check = read("t05_conditioning").set_index(["sample", "bucket", "horizon"])
    def collect(sample, label, z):
        for h in (1, 5, 20):
            r = check.loc[sample, label, h].to_dict()
            # A return containing the move used to define its own sign is circular.
            reason = "filters on own first move" if label.startswith("First close ") else ""
            m.add("t05_conditioning", sample, label, f"+{h}", z, r, exclude=reason)
            if h > 1:
                for side, mask in [("all", z["+1"].ne(0)), ("up", z["+1"].gt(0)),
                                   ("down", z["+1"].lt(0))]:
                    expected = {"n": r[side + "_n"], "median": r[side + "_first_to_end_median"]}
                    m.add("t05_after_first", sample, label + " / " + side, f"first_to_{h}",
                          z[mask], expected)
        return []
    with patch.object(t05, "stats", collect), patch.object(t05, "CODE", WORK):
        t05.breakdown(core, wide, extra, sea)
    assert m.verified["t05_conditioning"] == len(check)
    x = d[d.first_week.notna()].copy()
    for field in ("first_week", "non_wed"):
        x[field] = x[field].astype(bool)
    tables = {"Brent with WTI MM": t05.mm_frames(core, core.iloc[0])[0]}
    for asset, z in x.groupby("asset"):
        tables[f"{asset} EIA 18–24 Dec"] = z[z.first_week]
        tables[f"{asset} EIA 25–31 Dec"] = z[~z.first_week]
        for name, subset in t05.eia_periods(z).items():
            for h in (["D0", "Next"] if asset == "WTI" else ["D0"]):
                main = asset == "WTI" and name == "18–24 Dec" and h == "D0"
                m.add("t05_eia", asset, name, h, subset, headline=1 if main else 0)
    for key, c in read("t05_extra_splits").groupby("comparison"):
        split_rows(m, "t05_extra_splits", key, tables[key], c)
    for key, z in read("t05_extra_nearest").groupby("comparison"):
        fields = t05.OUT if key.startswith("Brent with") else ["D0", "Next"]
        m.many("t05_extra_nearest", key, "nearest", fields, z)
    for (asset, period), z in read("t05_calendar_controls").groupby(["asset", "sample"]):
        m.add("t05_calendar_controls", asset, period, "D0", z)
    for early, z in read("t05_calendar").groupby("early"):
        name = "18–24" if early else "25–31"
        legs = ["WTI_first_affected", "Brent_first_affected"]
        m.many("t05_calendar", name, "clock and contract", ["WTI_spot", "WTI_1", "WTI_2", *legs], z)
        for field in ("commercial", "gasoline", "distillates"):
            surprise = z[field + "_surprise"]
            m.many("t05_calendar", name, field + " below", legs, z[surprise.lt(0)])
            m.many("t05_calendar", name, field + " above", legs, z[surprise.gt(0)])
    m.many("t05_matched", "Brent", "alternative", ["alt_1", "alt_5", "alt_20"], read("t05_matched"))


def t06_extra(m, _):
    d, e = common.price("DXY"), common.price("EURUSD")
    rates, stamp, age = t06.marks(d)
    watch = t06.returns(d, e, t06.candidates(d))
    model, first = t06.regress(d, rates, watch)
    base = read("t06_highs").set_index("event", drop=False)
    base["seq"] = watch.seq
    assert base.index.equals(watch.join(model, how="inner").index)
    high = base[base.high52]
    qualified = base[base.qualified]
    original_aggregate = t06.aggregate
    def replay(file, func, *args):
        saved = read(file).set_index("group")
        def record(z, label):
            for h in (10, 20):
                for asset in ("DXY", "EURUSD"):
                    expected = {"n": saved.at[label, f"n{h}"]}
                    for f in ["up", "down", "mean", "median"]:
                        expected[f] = saved.at[label, f"{asset}_{f}{h}"]
                    m.add(file, asset, label, f"{asset} +{h}", z, expected)
            return original_aggregate(z, label)
        with patch.object(t06, "aggregate", record):
            func(*args)
        assert m.verified[file] == len(saved) * 4
    replay("t06_variants", t06.variants, d, rates, watch, base, high, qualified, first)
    replay("t06_profiles", t06.profiles, high, qualified)
    delayed = qualified[qualified.to2 < 0]
    for r in read("t06_delayed").to_dict("records"):
        z = delayed if r["group"] == "All" else delayed[delayed.hit == 1]
        m.add("t06_delayed", "DXY", r["group"], "from2_to" + str(r["exit"]), z, r,
              headline=2 if r["group"] == "All" and r["exit"] == 10 else 0)
    for (ref, asset), z in read("t06_distinct").groupby(["reference", "state_asset"]):
        m.many("t06_distinct", asset, "reference " + ref, t06.OUTCOMES, z)


def t07_extra(m, d):
    frame = d[d.cohort.notna()].copy()
    frame["instrument"] = frame.asset
    for k in ["pre", "end5", "end20", "end60"]:
        frame[k] = pd.to_datetime(frame[k])
    groups = t07.cuts(frame)
    for r in read("t07_breakdown").to_dict("records"):
        h = int(r["through"].split("+")[1])
        z = t07.subset(groups[r["group"]], r["instrument"])
        if r["group"] == "First non-overlapping":
            z = t07.first_only(z, h)
        key = ("+" if r["start"] == "pre" else "from2_to") + str(h)
        m.add("t07_breakdown", r["instrument"], r["group"], key, z, r)
    dec = d[d["sample"].eq("USDIDR · late December")]
    m.many("t07_december", "USDIDR", "alternate", ["jis_ret", "idr_per_php_pct"], dec)
    other = read("t07_other_months").rename(columns={"pre": "event"})
    m.add("t07_other_months", "USDIDR", "January–November", "ret", other)


def t08_extra(m, _):
    d = read("t08_windows")
    a, b = d[d.calendar_dates == 14], d[d.calendar_dates == 15]
    views = {"Primary": a[a.reset], "Crossings": a[a.crossing], "All completions": a,
             "Allow 14 elapsed days": b[b.reset], "Allow 14 elapsed days, crossings": b[b.crossing],
             "Allow 14 elapsed days, all": b, "Disjoint +60": a[a.reset & a.disjoint60.eq(True)]}
    for r in read("t08_trends").to_dict("records"):
        h = r["end"].split()[0]
        x = views[r["definition"]].dropna(subset=["end" + h])
        rules = {"All": x.index.notna(), "Above 50": x.dxy_above50.eq(1),
                 "At/below 50": x.dxy_above50.eq(0), "Above 200": x.dxy_above200.eq(1),
                 "At/below 200": x.dxy_above200.eq(0), "Above both": x.dxy_above50.eq(1) & x.dxy_above200.eq(1),
                 "21 up": x.dxy_21pct.gt(0), "21 down": x.dxy_21pct.lt(0), "21 flat": x.dxy_21pct.eq(0)}
        m.add("t08_trends", r["definition"], r["dxy_prior"], r["asset"] + h, x[rules[r["dxy_prior"]]], r)


def t09_extra(m, d):
    for r in read("t09_groups").to_dict("records"):
        x = d[d["sample"] == "USDINR · " + r["sample"]]
        if r["scope"] == "First in run":
            x = x[x.first_in_run]
        if r["scope"] == "Spaced":
            x = x[x.spaced]
        g = r["group"]
        if g == "Any matched":
            x = x[x.rbi_n > 0]
        elif g in ("No match", "Injection only", "Absorption only", "Both"):
            x = x[x.context == g]
        elif g.endswith(" 0"):
            f, op, _ = g.split()
            x = x[x[f].gt(0) if op == ">" else x[f].le(0)]
        elif g != "All":
            flags, *ops = g.split(" / ")
            assert flags in ("AA", "AB", "BA", "BB")
            x = x[x.ma50.eq(flags[0] == "A") & x.ma200.eq(flags[1] == "A")]
            if ops:
                x = x[x.context == ops[0]]
        m.add("t09_groups", r["sample"] + " / " + r["scope"], g, r["horizon"], x, r)


def t10_extra(m, _):
    # D07 compares forecasts on exactly the same reference months through October.
    for name in ("taiwan", "malaysia"):
        d = read("t10_" + name).rename(columns={"release_date": "event"})
        d = d[d.reference_month < "2026-11"]
        for label in ["calendar_forecast", "prior_forecast", "late_forecast"]:
            if label not in d:
                continue
            x = d.dropna(subset=[label, "actual", "model"])
            a, b = x.model - x.actual, x[label] - x.actual
            anchor = name == "taiwan" and label == "calendar_forecast"
            if anchor:
                assert len(x) == 102 and (round(a.abs().mean(), 3), round(b.abs().mean(), 3)) == (6.393, 4.942)
            for field, y in [("absolute error gap", a.abs() - b.abs()), ("model bias", a),
                             ("calendar bias", b)]:
                m.add("t10_" + name, name, label, field, x, values=y,
                      headline=7 if anchor and field == "absolute error gap" else 0)


def t11_extra(m, d):
    # Use the printed year lists as an independent check on the real-yield filters.
    d = d.assign(event=pd.to_datetime(d.pre))
    cuts = {"All": d.year.notna(), "21 up": d.real21_bp.gt(0), "21 down": d.real21_bp.lt(0),
            "63 up": d.real63_bp.gt(0), "63 down": d.real63_bp.lt(0), "63 flat": d.real63_bp.eq(0)}
    for r in read("t11_rate_splits").fillna({"entries": ""}).to_dict("records"):
        group, h = r["prior_real"], r["outcome"]
        subset = d[np.logical_and.reduce([cuts[k] for k in group.split(" / ")])]
        assert subset.year.tolist() == [int(y) for y in r["entries"].split()]
        main = group == "63 up" and h == "ThroughJan"
        m.add("t11_rate_splits", "GC=F", group, h, subset, r, headline=9 if main else 0,
              lead="Gold" if main else "")
    good = d[(d.dec_volume > 0) & ~d.dec_outside]
    others = read("t11_other_months").rename(columns={"pre": "event"})
    for sign, label in [(-1, "down"), (0, "flat"), (1, "up")]:
        for name, frame, col in [("calendar 1m", d, "cal1_bp"), ("calendar 3m", d, "cal3_bp"),
                                 ("GC date", d, "same_real63_bp"), ("CMT", d[d.year.ge(2003)], "real63_bp"),
                                 ("bar checks", good, "real63_bp")]:
            m.add("t11_marks", name, label, "ThroughJan", frame[np.sign(frame[col]) == sign])
        z = d[np.sign(d.real63_bp) == sign]
        other = others[np.sign(others.real63_bp) == sign]
        m.many("t11_other_months", "December 2004+", label, ["ThroughJan", "Jan"], z[z.year.ge(2004)])
        m.many("t11_other_months", "January–November", label, ["total", "next_month"], other)
        for prefix in ("april_", "spot_"):
            matched = z[z[prefix + "ThroughJan"].notna()]
            m.many("t11_crosscheck", prefix[:-1], label,
                   ["ThroughJan", "Jan", prefix + "ThroughJan", prefix + "Jan"], matched)
    up = d[d.real63_bp.gt(0)]
    matched = up[up.spot_ThroughJan.notna()]
    m.many("t11_crosscheck", "spot", "Jan start", ["first_jan_to_jan", "spot_first_jan_to_jan"], matched)
    for label, z in [("63 up", up), ("63 down", d[d.real63_bp.lt(0)]), ("up / Dec loss", up[up.Dec.lt(0)]),
                     ("up / Dec gain", up[up.Dec.gt(0)]), ("reset up", d[d.reset_real63_bp.gt(0)]),
                     ("reset down", d[d.reset_real63_bp.lt(0)])]:
        m.many("t11_january", "GC=F", label, ["Jan", "first_jan_to_jan"], z)
    weak = d[d.ma50.eq(0) & d.ma200.eq(0)]
    for label, z in [("both below", weak), ("both below, high RV", weak[weak.rv.gt(1)])]:
        m.many("t11_trend", "GC=F", label, ["Dec", "ThroughJan", "Jan"], z)


def t12_extra(m, d):
    # Capture D07's original prior-week cuts and check against all published
    # reaction and slope rows, including flat and unidentified comparisons.
    series = d[d["sample"].str.endswith(("All UK finals", "All minutes"))]
    panels = {asset: x for asset, x in series.groupby("asset", sort=False)}
    assert set(panels) == {"EURGBP", "GBPUSD", "UK2Y", "AUDUSD"}
    uk = read("t12_uk")
    direct = t12.prior_groups
    for origin, func, args in [("t12_reactions", t12.reactions, (panels,)),
                               ("t12_slopes", t12.revision_table, (panels, uk))]:
        groups = []
        def trace(frame):
            cuts = direct(frame)
            for group, z in cuts:
                groups.extend([(group, z)] * len(t12.H))
            return cuts
        with patch.object(t12, "prior_groups", trace), patch.object(t12, "save", lambda *_: None):
            result = func(*args)
        printed = read(origin)
        keys = ["asset", "sample", "prior5", "horizon", "n"]
        pd.testing.assert_frame_equal(printed[keys], result[keys])
        for r, (label, z) in zip(printed.to_dict("records"), groups, strict=True):
            assert label == r["prior5"] and z.asset.eq(r["asset"]).all() and len(z) == r["n"]
            h, sample = r["horizon"], r["asset"] + " / " + r["sample"]
            if origin == "t12_reactions":
                m.add(origin, sample, label, h, z, r)
            else:
                # The slope table also prints the unconditional directional
                # median for this exact subgroup. Preserve older IDs by appending.
                m.slope_panels.append((sample, label, h, z, {"n": r["n"], "median": r["median"]}))
                # Sum of these contributions equals the re-estimated OLS slope
                # under any sign flip. The regressor and intercept are fixed.
                x = z["surprise_pp" if r["sample"] == "calendar surprise" else "revision_pp"] * 10
                if x.nunique() < 2:
                    assert pd.isna(r["per_01pp"])
                    m.add(origin, sample, label, h, z.iloc[:0], exclude="unidentified slope")
                else:
                    x = x - x.mean()
                    y = x * z[h] / x.pow(2).sum()
                    assert np.isclose(y.sum(), r["per_01pp"], atol=2e-8, rtol=3e-8)
                    m.add(origin, sample, label, h, z, values=y)
                m.verified[origin] += 1
    intraday = read("t12_intraday")
    q = intraday[intraday.complete & intraday.asset.eq("EURGBP")]
    up, small = q[q.revision_pp.gt(0)], q[q.revision_pp.eq(.1)]
    clean = uk[~uk.next_diff & ~uk.prior_diff & uk.vintage.str.len().eq(10)]
    groups = [("upgrade", up), ("upgrade, prior up", up[up.w.gt(0)]),
              ("upgrade, prior down", up[up.w.lt(0)]), ("+0.1", small), ("+0.1, prior up", small[small.w.gt(0)]),
              ("+0.1, prior down", small[small.w.lt(0)]), ("+0.1, 07 London", small[small.event.ge("2020-01-01")]),
              ("+0.1, beat calendar", small[small.surprise_pp.gt(0)]), ("larger", up[up.revision_pp.gt(.1)]),
              ("unchanged", q[q.revision_pp.eq(0)]), ("downgrade", q[q.revision_pp.lt(0)])]
    for label, z in groups:
        for h in ("first_30m", "after30_to_ny", "after30_to_5"):
            m.add("t12_intraday", "EURGBP", label, h, z,
                  headline=4 if label == "+0.1" and h == "after30_to_ny" else 0)
    m.add("t12_intraday", "EURGBP", "upgrade, both OECD checks", "after30_to_ny",
          up[up.event.isin(clean.event)])
    aud = intraday[intraday.complete & intraday.asset.eq("AUDUSD") & intraday.action.eq("hold")]
    for tag in ("hawk", "neutral", "dove"):
        for label, z in direct(aud[aud.tag == tag]):
            if label != "flat":
                m.add("t12_intraday", "AUDUSD hold / " + tag, label, "first_30m", z)


def main():
    stage()
    m = Menu()
    for i, extra in enumerate((t01_extra, t02_extra, t03_extra, t04_extra, t05_extra, t06_extra, t07_extra,
                               t08_extra, t09_extra, t10_extra, t11_extra, t12_extra), start=1):
        x = None if i == 10 else read(f"t{i:02}_events")
        if i != 10:
            standard(m, i, x)
        extra(m, x)
        print("T%02d" % i, len(m.cells), "cumulative labels", flush=True)
    archived_controls.append(m, read, CODE, shared)
    archived_controls.asia(m, read, OUT)
    m.publish()


if __name__ == "__main__":
    main()
