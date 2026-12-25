"""Public inputs and observation-only parsers used in the C08 alt panel.

The live URLs can be read via normal HTTP or public indexed text. Store downloaded
observations only in the ignored research/c08/.cache/alt directory. The tab itself
publishes a small chart window, so the panel prefers full publisher histories.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
from altdata import registry
from altdata.sources import portwatch

BASE = Path(__file__).resolve().parent / ".cache" / "alt"
END = dt.date(2026, 12, 16)


def portwatch_plan():
    plan = {}
    # Read the same public ArcGIS series as A69. Bound each response to one
    # text page to avoid cutting a row in a source-reader pagination boundary.
    for iso in registry.EXPORTS:
        fields = "date,import,export" if iso in registry.IMPORTS else "date,export"
        size = 500 if iso in registry.IMPORTS else 640
        for n in range(0, 3000, size):
            q = dict(where=f"ISO3='{iso}'", outFields=fields, orderByFields="date ASC",
                     resultOffset=n, resultRecordCount=size, returnGeometry="false", f="json")
            plan[f"pw_{iso}_{n}.json"] = portwatch.BASE.format(svc="Daily_Trade_Data_REG") + "?" + urlencode(q)
    for name, key, _ in registry.CHOKE:
        for n in range(0, 3000, 620):
            q = dict(where=f"portname='{name}'", outFields="date,n_total", orderByFields="date ASC",
                     resultOffset=n, resultRecordCount=620, returnGeometry="false", f="json")
            plan[f"pw_{key}_{n}.json"] = portwatch.BASE.format(svc="Daily_Chokepoints_Data") + "?" + urlencode(q)
    return plan


def portwatch_data():
    result = {}
    for name, url in portwatch_plan().items():
        p = BASE / name
        if not p.exists():
            continue
        assert Path(str(p) + ".url").read_text() == url, name
        payload = json.loads(p.read_text())
        fields = pd.DataFrame([v["attributes"] for v in payload["features"]])
        dates = fields.pop("date")
        t = (pd.to_datetime(dates, unit="ms") if pd.api.types.is_numeric_dtype(dates)
             else pd.to_datetime(dates))
        assert t.is_monotonic_increasing and t.is_unique
        fields.index = pd.DatetimeIndex(t)
        key = name.split("_")[1]
        for c in fields:
            label = {"export": "exp", "import": "imp", "n_total": "cp"}[c]
            result.setdefault(f"pw_{label}_{key.lower()}", []).append(fields[c])
    for k, parts in result.items():
        x = pd.concat(parts).sort_index().dropna().astype(float)
        assert x.index.is_unique and (x >= 0).all(), k
        result[k] = x
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", choices=["portwatch"])
    args = parser.parse_args()
    if args.requests:
        print(json.dumps(portwatch_plan()))
    else:
        for k, s in portwatch_data().items():
            print(k, len(s), s.index.min().date(), s.index.max().date(), s.index.to_series().diff().max().days)


def dol_urls():
    """Generate documents from the publisher directory, covering the pre-ALFRED years."""
    source = (BASE / "dolindex.txt").read_text()
    docs = {}
    for chunk in source.split("URL: ")[1:]:
        src = chunk.splitlines()[0]
        for day, ext in re.findall(r"(?m)^- (\d{6})\.(html|asp)$", chunk):
            stamp = dt.datetime.strptime(day, "%m%d%y").date()
            assert src.endswith(f"/{stamp.year}/")
            docs[f"dol{day}.txt"] = src + day + "." + ext
    return dict(sorted(docs.items()))


AEMO = "https://raw.githubusercontent.com/sweetluvz/Collectdata/149d0ba38ff4b4efa069440c345cb52b027f08c7"
AEMO_FOLDER = BASE / "aemo"


def aemo_plan():
    months = pd.date_range("1998-12-01", END, freq="MS")
    return {n: f"{AEMO}/data/energy/aemo/price_demand/{n}" for n in
            (m.strftime("%Y-%m.csv") + (".gz" if m < pd.Timestamp("2026-10-01") else "") for m in months)}


def get_direct(url, path, tries=3):
    import requests
    import time
    if path.exists():
        assert Path(str(path) + ".url").read_text() == url
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    for i in range(tries):
        try:
            r = requests.get(url, timeout=40)
            if r.status_code in (401, 403, 404):
                r.raise_for_status()
            elif r.status_code == 429:
                time.sleep(int(r.headers.get("Retry-After", "60")))
            r.raise_for_status()
            assert r.content
            path.write_bytes(r.content)
            Path(str(path) + ".url").write_text(url)
            return path
        except requests.RequestException:
            if i + 1 == tries or ('r' in locals() and r.status_code in (401, 403, 404)):
                raise
            time.sleep(2 ** i)


def aemo_fetch():
    from concurrent.futures import ThreadPoolExecutor
    def load(pair):
        name, url = pair
        try:
            return get_direct(url, AEMO_FOLDER / name)
        except Exception as exc:
            print(name, type(exc).__name__, flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(load, aemo_plan().items()))


def aemo_data():
    frames = []
    for name, url in aemo_plan().items():
        path = AEMO_FOLDER / name
        if path.exists():
            assert Path(str(path) + ".url").read_text() == url
            frames.append(pd.read_csv(path, usecols=["timestamp", "NSW1_demand"]))
    raw = pd.concat(frames).dropna().sort_values("timestamp")
    end = pd.to_datetime(raw.timestamp, utc=True).dt.tz_localize(None) + pd.Timedelta(hours=10)
    assert end.is_unique
    # Any nonpositive interval makes the day incomplete. Do not fill it.
    raw.loc[raw.NSW1_demand <= 0, "NSW1_demand"] = float("nan")
    # AEMO interval convention from A69. Date belongs to the start of the interval.
    day = (end - pd.Timedelta(seconds=1)).dt.normalize()
    mins = (day < pd.Timestamp("2021-10-01")).map({True: 30, False: 5})
    assert ((end - day).dt.total_seconds() % (60 * mins) == 0).all()
    days = raw.NSW1_demand.groupby(day).agg(["count", "mean"])
    needed = 1440 // mins.groupby(day).first()
    return days.loc[days["count"] == needed, "mean"]


def dts_plan():
    from altdata.sources import dts
    files = {}
    for name, table, flt, amt, pages in (
        ("old", "federal_tax_deposits", "tax_deposit_type:eq:Withheld Income and Employment Taxes", "tax_deposit_today_amt", 9),
        ("new", "deposits_withdrawals_operating_cash", "transaction_catg:eq:Taxes - Withheld Individual/FICA", "transaction_today_amt", 2),
    ):
        for i in range(1, pages + 1):
            # Some mirrors cap page numbers. Continue with an explicit date bound.
            second = name == "old" and i > 6
            filt = flt + (",record_date:gte:2017-09-09" if second else "")
            params = {"fields": f"record_date,{amt}", "filter": filt, "sort": "record_date",
                      "page[size]": 500, "page[number]": i - 6 if second else i}
            files[f"dts_{name}_{i}.json"] = dts.API + table + "?" + urlencode(params)
    return files


def oecd_plan():
    areas = "+".join(sorted(set(registry.EXPORTS) | {"IRL", "ESP"}))
    base = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_KEI@DF_KEI,/"
    return {f"oecd_{label}.csv": f"{base}{areas}.{key}?startPeriod=1980-01&format=csvfile"
            for label, key in {
                "trade": "M.EX+IM.GR..Y.GY",
                "volume": "Q.P6_Q+P7_Q+B1GQ_Q.GR._T.Y.GY",
                "labor": "M+Q.EMP+UNEMP.PS+PT_LF._T.Y._Z",
                "retail": "M+Q.TOVM+CP.GR...GY",
            }.items()}


INDEED_REF = "783e77fd9dde68e3144043dbc051fd327e05fe4c"
INDEED_RAW = "https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/"
INDEED_API = "https://api.github.com/repos/hiring-lab/job_postings_tracker/commits"
INDEED_FOLDER = BASE / "indeed"


def indeed_file(code):
    return f"{code}/aggregate_job_postings_{code}.csv"


def indeed_releases(code, fetch=False):
    records = []
    for page in range(1, 8):
        args = urlencode(dict(path=indeed_file(code), sha=INDEED_REF, per_page=100, page=page))
        url = INDEED_API + "?" + args
        path = INDEED_FOLDER / f"commits_{code}_{page}.json"
        if fetch:
            get_direct(url, path)
        payload = json.loads(path.read_text())
        for e in payload:
            d = pd.Timestamp(e["commit"]["committer"]["date"]).date()
            if d <= END:
                records.append((d, e["sha"]))
        if len(payload) < 100:
            break
    return sorted(records)


def indeed_plan(code):
    """One dated archive each month, plus the most recent eligible update."""
    releases = {}
    for stamp, sha in indeed_releases(code):
        if stamp < END:
            releases.setdefault((stamp.year, stamp.month), (stamp, sha))
            last = stamp, sha
    return dict.fromkeys([*releases.values(), last])


def indeed_fetch():
    from concurrent.futures import ThreadPoolExecutor
    def fetch(pair):
        code, sha = pair
        try:
            return get_direct(INDEED_RAW + sha + "/" + indeed_file(code), INDEED_FOLDER / f"{code}_{sha}.csv")
        except Exception as exc:
            print(code, sha, type(exc).__name__, flush=True)
    plan = [(r["country"], sha) for r in registry.SERIES if r["id"].startswith("indeed_")
            for stamp, sha in indeed_plan(r["country"])]
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(fetch, plan))


def eia_plan():
    return {code + ".xls": f"https://www.eia.gov/dnav/pet/hist_xls/{code}.xls"
            for code in ("WKJUPUS2w", "WGFUPUS2w", "MKJUPUS2m", "MGFUPUS2m")}


def eia_data(code):
    name = code + ".xls"
    path = get_direct(eia_plan()[name], BASE / name)
    f = pd.read_excel(path, sheet_name="Data 1", skiprows=2).iloc[:, :2].dropna()
    x = f.set_index(f.columns[0]).iloc[:, 0]
    assert x.index.is_unique and (x > 0).all(), name
    return x.astype(float)


def eia_release_plan(fetch=False):
    """EIA's release-date archive. Only the table issued for the latest week."""
    folder = BASE / "weekly_eia"
    root = "https://www.eia.gov/petroleum/supply/weekly/archive/"
    directory = folder / "archive.html"
    if fetch:
        get_direct(root, directory)
    plan = {}
    for y, stamp in re.findall(r"/archive/(\d{4})/(\d{4}_\d{2}_\d{2})/wpsr_", directory.read_text()):
        d = dt.datetime.strptime(stamp, "%Y_%m_%d").date()
        if d <= END:
            suffix = "download/overview.pdf" if stamp >= "2026_10_21" else "pdf/table1.pdf"
            plan[d] = f"{root}{y}/{stamp}/{suffix}"
    return plan


def eia_archive_fetch():
    from concurrent.futures import ThreadPoolExecutor
    folder = BASE / "weekly_eia"
    def fetch(pair):
        stamp, href = pair
        try:
            return get_direct(href, folder / f"{stamp}.pdf")
        except Exception:
            return None
    urls = eia_release_plan(fetch=True)
    print(len(urls), min(urls), max(urls), flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        paths = list(pool.map(fetch, sorted(urls.items(), reverse=True)))
    print(sum(v is not None for v in paths), "archived EIA files", flush=True)
