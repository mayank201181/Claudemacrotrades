"""Legacy CFTC futures only, direct contracts and dated release adjustments for C01."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import requests

if __package__:
    from .cot_timing import calendar
else:
    from cot_timing import calendar

CUTOFF = pd.Timestamp("2026-12-14T14:50:24Z")
BASE = "https://www.cftc.gov"
MARKET = BASE + "/MarketReports/CommitmentsofTraders/"
URLS = {
    "about.html": MARKET + "AbouttheCOTReports/cot_about.html",
    "index2019.html": MARKET + "HistoricalViewable/cot122419",
    "faq.html": MARKET + "index.htm",
    "backlog2013.html": BASE + "/PressRoom/PressReleases/6745-13",
    "archives.html": MARKET + "HistoricalCompressed/index.htm",
    "notices.html": MARKET + "HistoricalSpecialAnnouncements/index.htm",
    "calendar.html": MARKET + "ReleaseSchedule/index.htm",
    "backlog2019.html": BASE + "/PressRoom/PressReleases/7864-19",
    **{f"deacot{year}.zip": f"{BASE}/files/dea/history/deacot{year}.zip"
       for year in range(2000, CUTOFF.year + 1)}
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources(root, mode):
    """An immutable snapshot per directory. Replay verifies local bytes offline."""
    index = root / "sources.csv"
    if mode == "replay":
        archive = pd.read_csv(index)
        if not archive.path.is_unique:
            raise ValueError("Duplicate raw path")
        base = archive[~archive.path.str.startswith("raw/weekly/")]
        if dict(zip(base.path, base.url)) != {f"raw/{k}": v for k, v in URLS.items()}:
            raise ValueError("Wrong source list")
        for row in archive.itertuples():
            if not Path(row.path).is_relative_to("raw") or ".." in Path(row.path).parts:
                raise ValueError("Unexpected source path")
            if digest(root / row.path) != row.sha256:
                raise ValueError(f"Wrong digest for {row.path}")
        return
    (root / "raw").mkdir(parents=True, exist_ok=True)

    def download(item):
        filename, url = item
        path = root / "raw" / filename
        if not path.exists():
            with requests.get(url, timeout=120) as response:
                response.raise_for_status()
                if filename.endswith(".zip") and not response.content.startswith(b"PK"):
                    raise ValueError(f"Expected ZIP from {url}")
                path.write_bytes(response.content)
        print(filename, path.stat().st_size, flush=True)
        return dict(path=path.relative_to(root).as_posix(), sha256=digest(path), url=url,
                    retrieved_utc=datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat())

    with ThreadPoolExecutor(3) as pool:
        pd.DataFrame(list(pool.map(download, URLS.items()))).to_csv(index, index=False)


def reports(root):
    frames = []
    for name in sorted(k for k in URLS if k.endswith(".zip")):
        path = root / "raw" / name
        with ZipFile(path) as archive:
            files = [f for f in archive.namelist() if f.lower().endswith((".txt", ".csv"))]
            if len(files) != 1:
                raise ValueError(f"Unexpected ZIP at {path.name}")
            with archive.open(files[0]) as f:
                frame = pd.read_csv(f, encoding="latin1", dtype=str, usecols=[0, 2, 3, 7, 8, 9])
        if list(frame.columns) != ["Market and Exchange Names", "As of Date in Form YYYY-MM-DD",
                                   "CFTC Contract Market Code", "Open Interest (All)",
                                   "Noncommercial Positions-Long (All)", "Noncommercial Positions-Short (All)"]:
            raise ValueError(f"Unrecognized specification for {path.name}")
        frame.columns = ["name", "report_date", "contract", "oi", "long", "short"]
        frame["report_date"] = pd.to_datetime(frame.report_date, format="%Y-%m-%d")
        frame["contract"] = frame.contract.str.strip()
        frame["name"] = frame.name.str.strip()
        frames.append(frame)
    data = pd.concat(frames, ignore_index=True)
    return data[data.report_date.between(pd.Timestamp(2000, 1, 1), CUTOFF.tz_localize(None))]


def inventory(root, data):
    summary = data.groupby(["contract", "name"]).report_date.agg(["min", "max", "size"])
    summary.to_csv(root / "inventory.csv")
    data.groupby("contract").report_date.agg(["min", "max", "size"]).to_csv(root / "contracts.csv")


# One direct contract per series. Long a CME currency future = long contract base.
CODES = {
    "099741": ("EURUSD", 1), "096742": ("GBPUSD", 1),
    "232741": ("AUDUSD", 1), "112741": ("NZDUSD", 1),
    "097741": ("USDJPY", -1), "090741": ("USDCAD", -1),
    "092741": ("USDCHF", -1), "082744": ("USDCNH", 1),
    "299741": ("EURGBP", 1), "399741": ("EURJPY", 1),
    "332661": ("AUDJPY", 1), "432661": ("AUDNZD", 1),
    "499661": ("EURCHF", 1), "399661": ("EURSEK", 1),
    "296661": ("GBPJPY", 1), "13874A": ("SPX", 1),
    "209742": ("NDX", 1), "240741": ("N225", 1),
    "042601": ("US2Y", -1), "043602": ("US10Y", -1),
    "067651": ("WTI", 1), "085692": ("COPPER", 1), "088691": ("GOLD_FUT", 1),
}


def capture_weekly(root, data, mode):
    """Bound releases using CME archive timestamps since the historical migration.

    Retain the HTTP Last-Modified date alongside the response. Earlier archives
    carry the bulk migration date and supply no independent timing evidence.
    """
    weekly = root / "raw" / "weekly"
    index = root / "sources.csv"
    days = sorted(data.loc[(data.contract == "099741") & (data.report_date.dt.year >= 2018)
                           & (data.report_date <= CUTOFF.tz_localize(None)), "report_date"])
    urls = {t: f"{BASE}/files/dea/cotarchives/{t.year}/futures/deacmesf{t:%m%d%y}.htm"
            for t in days}
    # In this case the archive actually uses the release date in the URL.
    official = (root / "raw" / "index2019.html").read_text()
    link = re.search(r'href="([^"]*deacmesf[0-9]+.htm)"', official)
    if link is None:
        raise ValueError("Missing historical release URL")
    label = re.search(r"cot([0-9]+)", URLS["index2019.html"])[1]
    urls[pd.to_datetime(label, format="%m%d%y")] = BASE + link[1]
    if mode == "replay":
        found = pd.read_csv(index)
        found = found[found.path.str.startswith("raw/weekly/")]
        expected = {f"raw/weekly/{t:%Y%m%d}.{ext}": url
                    for t, url in urls.items() for ext in ("htm", "json")}
        if dict(zip(found.path, found.url)) != expected:
            raise ValueError("Missing weekly cross-check source")
        return
    weekly.mkdir(exist_ok=True, parents=True)

    def download(item):
        day, url = item
        body = weekly / f"{day:%Y%m%d}.htm"
        header = weekly / f"{day:%Y%m%d}.json"
        if not header.exists():
            time.sleep(0.35)
            with requests.get(url, timeout=45) as response:
                if response.status_code not in (200, 404):
                    response.raise_for_status()
                body.write_bytes(response.content)
                obj = dict(url=url, status=response.status_code, modified=response.headers.get("Last-Modified"),
                         sha256=digest(body))
                header.write_text(json.dumps(obj, sort_keys=True, indent=2)+"\n")
        obj = json.loads(header.read_text())
        if obj["sha256"] != digest(body) or obj["url"] != url:
            raise ValueError(f"Weekly source inconsistency: {body}")
        if day.month == 1 and day.day <= 7:
            print("CME publication audit", day.date(), obj["status"], flush=True)
        return [dict(path=p.relative_to(root).as_posix(), sha256=digest(p), url=url,
                     retrieved_utc=datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat())
                for p in (body, header)]

    with ThreadPoolExecutor(2) as pool:
        rows = [row for result in pool.map(download, urls.items()) for row in result]
    base = pd.read_csv(index)
    base = base[~base.path.str.startswith("raw/weekly/")]
    pd.concat([base, pd.DataFrame(rows)], ignore_index=True).to_csv(index, index=False)


def build(root, data):
    """Only position stocks, source date, release bound and orientation."""
    p = data[data.contract.isin(CODES)].copy()
    if set(p.contract) != set(CODES):
        raise ValueError("Missing CFTC contract")
    p["asset"] = p.contract.map({k: v[0] for k, v in CODES.items()})
    p["orientation"] = p.contract.map({k: v[1] for k, v in CODES.items()})
    for col in ("long", "short", "oi"):
        p[col] = pd.to_numeric(p[col], errors="raise").astype("int64")
    if ((p.long > p.oi) | (p.short > p.oi) | (p.long < 0) | (p.short < 0)).any():
        raise ValueError("Impossible reported position")
    p["net"] = p.long - p.short
    timing, corrections = calendar(root / "raw", p.report_date.drop_duplicates().tolist())
    timing.to_csv(root / "releases.csv", index=False)
    p = p.merge(timing, on="report_date", how="left", validate="many_to_one")
    for start, stop, available, codes, tag in corrections:
        mask = p.report_date.between(start, stop)
        if codes is not None:
            mask &= p.contract.isin(codes)
        if not mask.any():
            raise ValueError(f"No data corresponding to notice {tag}")
        p.loc[mask, "quality"] += "+" + tag
        p.loc[mask, "release_date"] = p.loc[mask, "release_date"].clip(lower=available)
    p.sort_values(["asset", "report_date"], inplace=True)
    if p.duplicated(["asset", "week_end"]).any():
        raise ValueError("Duplicate aligned report")
    if p.groupby("asset").release_date.diff().dt.days.lt(0).any():
        raise ValueError("Reports out of issuance order")
    # Normal publication is 15:30 New York. Never use a cut-off day's release
    # without the entire day having elapsed. The study's first usable session
    # must also be strictly later than this release date.
    p = p[p.release_date < CUTOFF.tz_convert("America/New_York").tz_localize(None).normalize()]
    if p[["release_date", "week_end", "quality", "net"]].isna().any().any():
        raise ValueError("Missing clock or position")
    columns = ["asset", "report_date", "release_date", "net", "contract", "orientation", "quality", "week_end"]
    p[columns].to_csv(root / "positions.csv", index=False)
    metadata = []
    for asset, frame in p.groupby("asset"):
        changes = frame.week_end.diff().dt.days.ne(7).cumsum()
        longest = frame.groupby(changes).size().max()
        metadata.append(dict(asset=asset, contract=frame.contract.iloc[0],
                             orientation=frame.orientation.iloc[0],
                             market=frame.name.iloc[-1], first=frame.report_date.min(),
                             last=frame.report_date.max(), last_release=frame.release_date.max(),
                             reports=len(frame), max_consecutive_weeks=longest,
                             eligible_history=bool(longest >= 156)))
    pd.DataFrame(metadata).to_csv(root / "metadata.csv", index=False)
    print(f"{len(p):,} reports for {len(metadata)} distinct direct contracts")


def run(root, mode):
    if mode == "fetch" and (root / "sources.csv").is_file():
        old = pd.read_csv(root / "sources.csv")
        if old.path.str.startswith("raw/weekly/").any():
            # A completed snapshot is read-only even if fetch is invoked again.
            mode = "replay"
    sources(root, mode)
    data = reports(root)
    inventory(root, data)
    capture_weekly(root, data, mode)
    build(root, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--mode", choices=["fetch", "replay"], required=True)
    args = parser.parse_args()
    run(args.root, args.mode)
