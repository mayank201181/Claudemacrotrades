"""CFTC release-dated net positions and the public DTCC implied-volatility marks."""
from __future__ import annotations

import argparse
import ast
import base64
import gzip
import json

import numpy as np
import pandas as pd

from snapshots import CACHE, ROOT, REPO, END, blob, stage

COT = CACHE / "cot"
D = pd.Timedelta(days=1)
WINDOW = 156
FX = ("DXY EURUSD USDJPY GBPUSD AUDUSD NZDUSD USDCAD USDCHF USDKRW USDTWD "
      "USDCNH USDINR USDSGD USDIDR USDTHB EURJPY AUDJPY EURGBP").split()
CROSS = ["EURJPY", "AUDJPY", "EURGBP"]


def specs():
    """Reuse only the contract specifications, without running any live-job code."""
    tree = ast.parse((REPO / "scripts/marketpack/marketpack.py").read_text())
    spec, = [ast.literal_eval(node.value) for node in tree.body
             if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "CFTC_FX"]
    if len(spec) != 7:
        raise ValueError("Unexpected contract basket")
    return spec


def capture(weekly=False):
    stage()
    import cot
    from cftc_live import build
    if not (COT / "sources.csv").exists():
        cot.sources(COT, "fetch")
    cot.sources(COT, "replay")
    if not (COT / "tff.csv").exists():
        build.SINCE = "2000-01-01"
        codes = [c for c, (sym, _) in cot.CODES.items() if len(sym) == 6 and sym.isalpha()]
        build.fetch("tff", codes + ["098662"]).to_csv(COT / "tff.csv", index=False)
    if weekly:
        cot.capture_weekly(COT, cot.reports(COT), "fetch")


def reports():
    stage()
    import cot
    import cot_timing as ct
    from cftc_live.schedule import SEMIWEEKLY_FROM, release_utc
    from cftc_live.build import DATE, CODE, GROUPS
    mapping = {k: v for k, v in cot.CODES.items() if v[0] in FX}
    mapping["098662"] = ("DXY", 1)
    old = cot.reports(COT)
    old = old[old.contract.isin(mapping)].copy()
    old["net"] = old.long.astype(int) - old.short.astype(int)
    old["group"] = "nc"
    old["oi"] = old.oi.astype(int)
    legacy = old[["report_date", "contract", "oi", "group", "net"]]
    tff = pd.read_csv(COT / "tff.csv", dtype={CODE: str}, parse_dates=[DATE])
    tff = tff[tff[CODE].isin(mapping)]
    pieces = [legacy]
    for group in ("lev", "am"):
        _, long, short, _ = GROUPS[group]
        pieces.append(pd.DataFrame(dict(report_date=tff[DATE], contract=tff[CODE],
                                        oi=tff.open_interest_all, group=group,
                                        net=tff[long] - tff[short])))
    data = pd.concat(pieces, ignore_index=True)
    assert (data.oi > 0).all() and (data.net.abs() <= data.oi).all()
    # The annual online schedule now contains only Dec 2026 and 2027. Use the
    # C01 holiday/exception machinery and never infer a release from a later year.
    saved = ct.schedule_annual
    ct.schedule_annual = lambda raw: {}
    try:
        times, corrections = ct.calendar(COT / "raw", data.report_date.drop_duplicates().tolist())
    finally:
        ct.schedule_annual = saved
    for i, r in times.iterrows():
        if r.report_date.date() >= SEMIWEEKLY_FROM:
            published = release_utc(r.report_date.date())
            if published is None:
                raise ValueError(r.report_date)
            times.loc[i, ["release_date", "quality"]] = [pd.Timestamp(published.date()), "twice_weekly"]
    data = data.merge(times, on="report_date", validate="m:1")
    for start, stop, clock, codes, tag in corrections:
        cond = data.report_date.between(start, stop)
        if codes is not None:
            cond &= data.contract.isin(codes)
        data.loc[cond, "release_date"] = data.loc[cond, "release_date"].clip(lower=clock)
        data.loc[cond, "quality"] += "+" + tag
    bulletin = ct.one(ct.article(COT / "raw" / "notices.html"), "historical Traders in Financial Futures-COT")
    first_public = ct.dates(bulletin)[0]
    data.loc[data.group != "nc", "release_date"] = data.loc[data.group != "nc", "release_date"].clip(lower=first_public)
    data["asset"] = data.contract.map({k: v[0] for k, v in mapping.items()})
    data["sign"] = data.contract.map({k: v[1] for k, v in mapping.items()})
    data = data.sort_values(["asset", "group", "report_date"])
    assert not data.duplicated(["asset", "group", "report_date"]).any()
    data["release_date"] = data.groupby(["asset", "group"]).release_date.cummax()
    assert (data.release_date > data.report_date).all()
    data.to_csv(COT / "contracts.csv", index=False)
    # Use the public branch on exact matches and explicitly count any disagreements.
    desk = json.loads(blob("cftc-data", "hist.json"))
    assets = {code: key for key, code, *_ in specs()} | {"098662": "DXY"}
    checks = []
    for code, key in assets.items():
        recent = pd.DataFrame(desk[key]).set_index("d")
        for group in ("nc", "lev", "am"):
            subset = data[(data.contract == code) & (data.group == group)]
            dates = subset.report_date.dt.strftime("%Y-%m-%d")
            snap = recent[group].reindex(dates).to_numpy()
            same = subset.net.to_numpy() == snap
            match = same & pd.notna(snap)
            diff = ~same & pd.notna(snap)
            # Conflicts are unusable. Never overwrite an observation with a different net.
            data.loc[subset.index[match], "net"] = snap[match]
            data.loc[subset.index[diff], "net"] = np.nan
            checks.append((key, group, int(match.sum()), int(diff.sum()), len(recent)))
    pd.DataFrame(checks, columns=["market", "class", "matched", "excluded", "branch_weeks"]).to_csv(
        ROOT / "cot_overlap.csv", index=False)
    times.to_csv(COT / "timing.csv", index=False)
    data.dropna(subset=["net"]).to_csv(COT / "clean.csv", index=False)
    print("COT", data.shape, data.release_date.max(), np.sum(np.array(checks, dtype=object)[:, 2:4], axis=0))


def indicators(q):
    """Percentile includes current observation. No missing week is filled."""
    q = q.sort_values("report_date").drop_duplicates("week_end", keep="last").copy()
    q["available"] = q.release_date + D
    segments = (q.week_end.diff() != 7 * D).cumsum()
    w = q.net.groupby(segments).rolling(WINDOW)
    q["percentile"] = (w.rank(method="average").to_numpy() - 1) / (WINDOW - 1)
    q["sigma"] = w.std(ddof=1).to_numpy()
    # Historical records in a launch or delayed release can inform today's
    # percentile. Only the newest record in a timely batch changes state.
    q = q[(q.release_date - q.report_date <= 14 * D) & (q.available <= END)].copy()
    q = q.drop_duplicates("available",keep="last").copy()
    sd = q.sigma.to_numpy()
    restart = q.week_end.diff().ne(7*D).to_numpy()
    # First move of half a prior-window SD from the most recent running extreme.
    # An alert is rearmed only by a fresh entry into the zone.
    state = 0
    unwind = np.zeros(len(q), dtype=int)
    prev = np.nan
    for i, (pct, net) in enumerate(zip(q.percentile, q.net)):
        if restart[i]:
            state, prev = 0, np.nan
        if not np.isfinite(pct) or not sd[i] > 0:
            state, prev = 0, np.nan
            continue
        zone = 1 if pct > .90 else -1 if pct < .10 else 0
        if zone and zone != prev:
            state, top, sigma, armed = zone, net, sd[i], i
        if state and (i - armed > 6 or (state * (net - top) > 0)):
            if i - armed > 6:
                state = 0
            else:
                top, sigma = net, sd[i]
        if state and state * (net - top) <= -.5 * sigma:
            unwind[i], state = state, 0
        prev = zone
    q["unwind"] = unwind
    return q


def mapped():
    """Aggregate 7 FX contracts at New York closes, preserving all availability bounds."""
    contracts = pd.read_csv(COT / "clean.csv", dtype={"contract": str},
                            parse_dates=["week_end", "report_date", "release_date"])
    fx = pd.read_csv(CACHE / "fx.csv", index_col="date", parse_dates=True)
    result = []
    for group, q in contracts.groupby("group"):
        basket = []
        legs = {}
        for key, code, size, _, usd_per_unit in specs():
            base = q[q.contract == code].copy().set_index("report_date")
            pair = base.asset.iloc[0]
            close = fx[pair].dropna().reindex(base.index, method="ffill", tolerance=4*D)
            base["usd"] = -base.net * size * (close if usd_per_unit else 1 / close)
            basket.append(base)
            legs[key] = base
        z = pd.concat(basket).reset_index()
        agg = z.groupby("report_date").agg(net=("usd", lambda x: x.sum(min_count=7)),
                                           release_date=("release_date", "max"), week_end=("week_end", "max"))
        agg["basis"] = "G10_USD"
        result.append(indicators(agg.dropna().reset_index()).assign(asset="USD7", group=group))
        for pair in FX:
            if pair in CROSS:
                a, b = legs[pair[:3]], legs[pair[3:]]
                cross = pd.concat([a.net / a.oi - b.net / b.oi,
                                   pd.concat([a.release_date, b.release_date], axis=1).max(axis=1),
                                   a.week_end], axis=1)
                cross.columns = ["net", "release_date", "week_end"]
                row = cross.dropna().reset_index().assign(basis="relative_OI")
            else:
                row = q[q.asset == pair].copy()
                if row.empty:
                    continue
                row["net"] *= row.sign
                row["basis"] = "direct"
            result.append(indicators(row).assign(asset=pair, group=group))
    r = pd.concat(result, ignore_index=True)
    cols = ["asset", "group", "basis", "report_date", "release_date", "available", "percentile", "unwind"]
    r[cols].to_csv(CACHE / "positions.csv", index=False)
    summary = r.dropna(subset=["percentile"]).groupby(["asset", "group", "basis"]).available.agg(["min", "max", "size"])
    summary.to_csv(ROOT / "cot_coverage.csv")
    print("COT usable populations", len(summary))


def implied():
    out = []
    for symbol in FX:
        packed = json.loads(blob("vol-data", f"assets/{symbol}.json"))
        source = packed["tenors"]["21"]["iv_info"].get("provider") or ""
        if "DTCC" not in source:
            continue
        chart = packed["chart"]
        assert chart["codec"] == "gzip+base64+json"
        rows = json.loads(gzip.decompress(base64.b64decode(chart["data"])))
        q = pd.DataFrame(rows, columns=chart["columns"])
        q = q[(q.tenor == 21) & q.iv.notna()].copy()
        q["ref"] = pd.to_datetime(q.iv_date, unit="D")
        q["month"] = pd.to_datetime(q.month.astype(str), format="%Y%m")
        q["available"] = q.month + pd.offsets.MonthBegin(1)
        q = q[(q.available <= END) & (q.ref < q.available) & ((q.available-q.ref).dt.days <= 14)]
        q = q.drop_duplicates("ref")
        q["cut"] = q.iv.shift(1).rolling(12).quantile(.80)
        q["symbol"] = symbol
        out.append(q[["symbol", "available", "ref", "iv", "cut"]])
    v = pd.concat(out, ignore_index=True)
    v.to_csv(CACHE / "iv.csv", index=False)
    v.groupby("symbol").agg(first=("ref", "min"), last=("ref", "max"), marks=("ref", "size"),
                            ranked=("cut", "count")).to_csv(ROOT / "iv_coverage.csv")
    print("IV marks / ranked", len(v), v.cut.count())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["capture", "weekly", "reports", "mapped", "implied"])
    a = p.parse_args()
    if a.step == "weekly":
        capture(True)
    else:
        globals()[a.step]()
