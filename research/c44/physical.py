"""Public US petroleum, gas, exports and survey inputs. No prices or payoffs.

Run python -m research.c44.physical --work /path/outside/the/checkout.
The receipt ledger and raw files stay under WORK/physical. See physical_sources.md.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from hashlib import sha256
import html
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import subprocess
from threading import local, Lock
from time import monotonic, sleep

import numpy as np
import pandas as pd
import requests
import xlrd

ROOT = Path(__file__).resolve().parents[2]
CUT = pd.Timestamp("2026-12-24")
EIA = "https://www.eia.gov/"
GH = "https://raw.githubusercontent.com/"
OIL = EIA + "petroleum/supply/weekly/archive/"
WEEKLY = EIA + "naturalgas/weekly/"
NGM = EIA + "naturalgas/monthly/archive/"
COLD = GH + "antoniomosca27/concurrent-cold/ad5569723599f348dcea0924c1560447d91749ce/"
# C25 calendar_input.py pins. Retain only the US releases we can date.
FF = GH + "amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv"
INV = GH + "yiyousiow000814/XAUUSD-Calendar-Agent/ae0ec72cdc79430b0e806a719496c33c7fded4a3/data/Economic_Calendar/"
TV_COMMIT = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
TV_PATH = "us_surveys/us_calendar_tradingview_20261226.csv"
TV = GH + "mayank201181/Claudemacrotrades/" + TV_COMMIT + "/" + TV_PATH
OIL_KEYS = {
    "crude": "WCESTUS1", "cushing": "W_EPC0_SAX_YCUOK_MBBL",
    "gulf": "WCESTP31",
    "gasoline": "WGTSTUS1", "distillate": "WDISTUS1",
    "crude_exports": "WCREXUS2", "runs": "WCRRIUS2",
}
GAS_KEY = "NW2_EPG0_SWO_R48_BCF"
LNG_KEY = "N9133US2"
LEASE_CODE = "W_EPC0_SAX_NUS_MBBL"
REBASE = pd.Timestamp("2016-10-13")
URLS = {
    "wpsr": OIL,
    "twip": EIA + "petroleum/weekly/",
    "gas_three": COLD + "data/frozen/eia_storage_three_region.csv",
    "supp_index": WEEKLY + "supplement/content/release_dates.json",
    "ff16": GH + "QuarkFX/forex-economic-calendar/9c25ec4257f06e4faa527120ceba71f12b96be22/output/forexfactory_21days.json",
    "ff26": GH + "QuarkFX/forex-economic-calendar/b465688a0e3763f8d195edf8a917c8875a2c4cc8/output/forexfactory_21days.json",
    "wpsr_schedule": EIA + "petroleum/supply/weekly/schedule.php",
    "lease": EIA + "dnav/pet/hist_xls/" + LEASE_CODE + "w.xls",
    "gulf_lease": EIA + "dnav/pet/hist_xls/W_EPC0_SAX_R30_MBBLw.xls",
    "rebase": EIA + "petroleum/weekly/archive/2016/161013/includes/analysis_print.php",
    "fix1": OIL + "2019/2019_07_03/pdf/table1.pdf",
    "fix4": OIL + "2019/2019_07_03/pdf/table4.pdf",
    "gas": EIA + "dnav/ng/hist_xls/" + GAS_KEY + "w.xls",
    "lng": EIA + "dnav/ng/hist_xls/" + LNG_KEY + "m.xls",
    "gas_dates": EIA + "dnav/ng/ng_stor_wkly_s1_w.htm",
    "ngwu": WEEKLY + "includes/archive.php",
    "ngm": NGM,
    "gas_original": COLD + "data/frozen/eia_storage_original.csv",
    "gas_exceptions": COLD + "data/frozen/eia_release_exceptions.csv",
    "gas_notes": COLD + "docs/DATA.md",
    "ff": FF, "tv": TV,
    **{k: EIA + "dnav/pet/hist_xls/" + v + "w.xls" for k, v in OIL_KEYS.items()},
    **{f"inv{y}": INV + f"{y}/{y}_calendar.csv" for y in range(2014, 2027)},
}


class Store:
    """C32-style content-checked receipts, including archive issue URLs."""

    def __init__(self, work, offline, folder="physical"):
        if folder not in {"physical", "external"}:
            raise ValueError("Unknown source folder")
        self.root = (Path(work) / folder).resolve()
        if self.root == ROOT or ROOT in self.root.parents:
            raise ValueError("Use an external cache")
        self.raw = self.root / "files"
        self.raw.mkdir(exist_ok=True, parents=True)
        self.offline = offline
        self.receipts = {}
        self.local = local()
        self.lock = Lock()
        self.last = 0.

    def _fetch(self, url):
        if url == TV:
            return 200, subprocess.check_output(["git", "show", TV_COMMIT + ":" + TV_PATH], cwd=ROOT)
        if not url.startswith((EIA, GH)):
            raise ValueError(url)
        if not hasattr(self.local, "session"):
            self.local.session = requests.Session()
            self.local.session.headers.update({"User-Agent": "Mozilla/5.0"})
        for retry in range(4):
            with self.lock:
                sleep(max(0., self.last + .55 - monotonic()))
                self.last = monotonic()
            try:
                r = self.local.session.get(url, allow_redirects=False, timeout=(10, 45))
                if r.status_code in (200, 404):
                    return r.status_code, r.content if r.ok else b""
                r.raise_for_status()
                raise ValueError(f"Unexpected redirect {url}")
            except requests.RequestException as exc:
                if retry == 3 or (exc.response is not None and exc.response.status_code in (401, 451)):
                    raise
                sleep(3 * 2**retry)

    def get(self, key, url=None):
        url = url or URLS[key]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", key):
            raise ValueError(key)
        path, meta = self.raw / key, self.raw / (key + ".json")
        if meta.exists():
            receipt = json.loads(meta.read_text())
            data = path.read_bytes()
            if receipt["url"] != url or receipt["sha256"] != sha256(data).hexdigest():
                raise ValueError("Archive cache mismatch for " + key)
        else:
            if self.offline:
                raise FileNotFoundError(path)
            status, data = self._fetch(url)
            receipt = dict(key=key, url=url, fetched_utc=datetime.now(timezone.utc).isoformat(),
                           sha256=sha256(data).hexdigest(), size=len(data), status=status)
            path.write_bytes(data)
            meta.write_text(json.dumps(receipt))
        self.receipts[key] = receipt
        if not data and key in URLS:
            raise ValueError("Missing primary input " + key)
        return data

    def log(self):
        with (self.root / "receipts.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["key", "url", "fetched_utc", "sha256", "size", "status"])
            writer.writeheader()
            writer.writerows(self.receipts[k] for k in sorted(self.receipts))


def visible(raw):
    return re.sub(r"<!--.*?-->", "", raw.decode("utf-8", errors="replace"), flags=re.S)


def oil_issues(index):
    """Use the posted date, including the *two* reports on a few dates."""
    pat = r'href="/petroleum/supply/weekly/archive/(\d{4}/(\d{4}_\d\d_\d\d)(?:_data)?)/wpsr_[^"]+">(\d+)</a>'
    for directory, ymd, day in sorted(set(re.findall(pat, visible(index)))):
        issued = pd.Timestamp(datetime.strptime(ymd, "%Y_%m_%d")).replace(day=int(day))
        if issued > CUT:
            continue
        key = ymd.replace("_", "")
        prefix = OIL + directory + "/"
        if issued >= pd.Timestamp("2026-12-09"):
            yield issued, "balance", "p1_" + key, prefix + "download/psw01.2.csv"
        else:
            subdir = "csv/" if issued < pd.Timestamp("2026-10-21") else "download/"
            for table in (1, 4):
                yield issued, "legacy", f"p{table}_" + key, prefix + subdir + f"table{table}.csv"


def weekly_issues(index):
    pat = r'href="/naturalgas/weekly/archivenew_ngwu/(\d{4}/\d\d_\d\d)/?\s*"'
    listed = set(re.findall(pat, visible(index)))
    # Two links use the Wednesday instead of the Thursday printed alongside.
    # Two issues missing from the index are dated in their archive headers.
    listed -= {"2004/04_14", "2004/12_15"}
    listed |= {"2003/11_20", "2004/04_15", "2004/04_29", "2004/12_16"}
    for directory in sorted(listed):
        day = pd.Timestamp(datetime.strptime(directory, "%Y/%m_%d"))
        if pd.Timestamp("2002-05-09") <= day <= CUT:
            yield day, "ngwu_" + day.strftime("%Y%m%d"), WEEKLY + "archivenew_ngwu/" + directory + "/"


def download(work):
    s = Store(work, offline=False)
    with ThreadPoolExecutor(3) as pool:
        try:
            list(pool.map(s.get, URLS))
            requests_ = [(k, u) for _, _, k, u in oil_issues(s.get("wpsr"))]
            requests_ += [(k, u) for d, k, u in weekly_issues(s.get("ngwu"))
                          if k != "ngwu_20040909"]
            requests_ += [(k, u) for _, k, u in early_issues(s.get("twip"))]
            for _, ym, page, pdf in monthly_issues(s.get("ngm")):
                requests_ += [("ngmd_" + ym, page), ("ngmp_" + ym, pdf)]
            for _, _, key, prefix in supplements(s.get("supp_index")):
                requests_ += [("supp_" + key, prefix + "bullets_storage_1.html"),
                              ("vessel_" + key, prefix + "bullets_lng_1.html")]
            for i, _ in enumerate(pool.map(lambda ku: s.get(*ku), requests_)):
                if i % 200 == 0:
                    print(i, "/", len(requests_), flush=True)
        finally:
            s.log()


def early_issues(index):
    pat = r'href="(/petroleum/weekly/archive/20\d\d/(\d{6})/twipprint.html)"'
    for path, ymd in sorted(set(re.findall(pat, visible(index)))):
        day = pd.Timestamp(datetime.strptime(ymd, "%y%m%d"))
        if day < pd.Timestamp("2011-08-01"):
            yield day, "tw_" + day.strftime("%Y%m%d"), EIA + path.lstrip("/")


def monthly_issues(index):
    # Archive indexes still carry .cfm links that 301 to the matching .php.
    pat = r'href="/naturalgas/monthly/archive/(20\d\d/(20\d\d_\d\d))/(ngm_20\d\d_\d\d)\.(?:php|cfm)"'
    for directory, ym, issue in sorted(set(re.findall(pat, visible(index)))):
        edition = pd.Timestamp(datetime.strptime(ym, "%Y_%m"))
        if pd.Timestamp("2012-03-01") <= edition <= CUT:
            base = NGM + directory + "/"
            yield edition, ym, base + issue + ".php", base + "pdf/table_05.pdf"


def supplements(index):
    data = json.loads(index)
    for record in [*reversed(data["past-publications"]), data]:
        release = pd.Timestamp(record["release-date"])
        ending = pd.Timestamp(record["data-week-ending"])
        if pd.Timestamp("2026-01-29") <= release <= CUT:
            prefix = WEEKLY + "supplement/"
            if record is not data:
                prefix += "archive/" + release.strftime("%Y/%m/%d") + "/"
            yield release, ending, release.strftime("%Y%m%d"), prefix + "content/"


def history(raw, code):
    """C13 countries._gasoline layout with C29's supply-series units."""
    with xlrd.open_workbook(file_contents=raw, logfile=StringIO()) as book:
        t = book.sheet_by_name("Data 1")
        if t.row_values(1) != ["Sourcekey", code]:
            raise ValueError(f"Unexpected EIA history {code}")
        pairs = [(xlrd.xldate_as_datetime(t.cell_value(i, 0), book.datemode), t.cell_value(i, 1))
                 for i in range(3, t.nrows) if t.cell_type(i, 0) == xlrd.XL_CELL_DATE
                 and t.cell_type(i, 1) == xlrd.XL_CELL_NUMBER]
    dates, values = zip(*pairs)
    out = pd.Series(values, index=pd.DatetimeIndex(dates), dtype=float)
    if not out.index.is_unique or not out.index.is_monotonic_increasing:
        raise ValueError("Repeated or unordered EIA observation")
    return out.loc[:CUT]


def number(value):
    return float(str(value).replace(",", "").strip())


def legacy_table(raw, key):
    """WPSR Table 4 has the stock detail, Table 1 the crude supply flows."""
    rows = list(csv.reader(raw.decode("cp1252", errors="replace").splitlines()))
    if rows[0][0] != "STUB_1" or rows[0][3] != "Difference":
        raise ValueError("Unexpected WPSR layout " + key)
    stamp = rows[0][1]
    fmt = "%m/%d/%Y" if len(stamp.split("/")[-1]) == 4 else "%m/%d/%y"
    week = pd.Timestamp(datetime.strptime(stamp, fmt))
    stocks = {"Commercial (Excluding SPR)": "crude", "Cushing": "cushing",
              "Total Motor Gasoline": "gasoline", "Distillate Fuel Oil": "distillate"}
    flows = {"Exports": "crude_exports", "Crude Oil Input to Refineries": "runs"}
    obs = {}
    for r in rows[1:]:
        if not r:
            continue
        if (key.startswith("p4_") and r[0].strip() == "Gulf Coast (PADD 3)"
                and "crude" in obs and "gasoline" not in obs and "gulf" not in obs):
            obs["gulf"] = (round(number(r[1]) * 1000), round(number(r[3]) * 1000))
        if key.startswith("p4_") and r[0].strip() in stocks:
            label = stocks[r[0].strip()]
            obs[label] = (round(number(r[1]) * 1000), round(number(r[3]) * 1000))
        if key.startswith("p1_") and r[0].strip() == "Crude Oil Supply":
            name = re.sub(r"^\(\d+\)\s*", "", r[1].strip())
            if name in flows:
                obs[flows[name]] = (number(r[2]), number(r[4]))
    return week, obs


def new_table(raw, issued):
    labels = {code: label for label, code in OIL_KEYS.items()}
    rows = {}
    week = issued - pd.offsets.Week(weekday=4)
    for r in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
        tag = labels.get(r["Sourcekey"])
        if not tag or r["Frequency"] not in ("Weekly", "Change from Prior Week"):
            continue
        if pd.Timestamp(r["Release_Date"]) != issued or r["Suppression_Flag"].strip():
            raise ValueError("Mismatched release or suppression flag")
        if pd.Timestamp(r["Date"]) != week or (tag, r["Frequency"]) in rows:
            raise ValueError("Mismatched or duplicate weekly observation")
        rows[tag, r["Frequency"]] = number(r["Value"])
    # The first machine-readable issue reported only levels.
    return week, {k: (rows[k, "Weekly"], rows.get((k, "Change from Prior Week"), np.nan))
                  for k in OIL_KEYS if (k, "Weekly") in rows}


def first_page(data):
    if not data.startswith(b"%PDF"):
        raise ValueError("Not a PDF")
    command = ["pdftotext", "-q", "-layout", "-f", "1", "-l", "1", "-", "-"]
    return subprocess.check_output(command, input=data, timeout=25).decode("utf-8")


def july_2019(text, src):
    """The 3 July 2019 CSVs repeat 21 June. Use the same issue's dated PDFs."""
    if "6/28/19" not in text:
        raise ValueError("Missing WPSR date")
    stocks = {"crude": r"Commercial \(Excluding SPR\)", "cushing": "Cushing",
              "gasoline": "Total Motor Gasoline", "distillate": "Distillate Fuel Oil"}
    flows = {"crude_exports": r"\(9\)\s+Exports", "runs": r"\(14\)\s+Crude Oil Input to Refineries"}
    obs = {}
    for k, name in (stocks if src == "fix4" else flows).items():
        match = re.search(rf"(?m)^\s*{name}\d*\s*\.+\s*([\d,.]+)\s+[\d,.]+\s+([-\d,.]+)", text)
        if not match:
            raise ValueError("Missing WPSR line " + k)
        obs[k] = tuple(round(number(v)*(1000 if k in stocks else 1)) for v in match.groups())
    return pd.Timestamp("2019-06-28"), obs


def plain(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).replace("−", "-").split())


def early_table(raw):
    body = plain(visible(raw))
    tail = body.rsplit("Stocks (Million Barrels)", 1)[-1]
    m = re.search(r"(\d{1,2}/\d{1,2}/\d\d) Week Year", tail)
    if not m:
        return None, {}
    week = pd.Timestamp(datetime.strptime(m[1], "%m/%d/%y"))
    obs = {}
    for name, label in [("Crude Oil", "crude"), ("Distillate", "distillate"), ("Gasoline", "gasoline")]:
        match = re.search(rf"\b{name} (\d+\.\d+) ([+-]?\d+\.\d+)", tail)
        if match:
            obs[label] = (round(number(match[1])*1000), round(number(match[2])*1000))
    return week, obs


FF_NAMES = {"Crude Oil Inventories": "crude", "Natural Gas Storage": "gas"}
INV_NAMES = {**FF_NAMES, "Cushing Crude Oil Inventories": "cushing",
             "Gasoline Inventories": "gasoline", "EIA Weekly Distillates Stocks": "distillate"}
TV_NAMES = {"EIA Crude Oil Stocks Change": "crude", "EIA Cushing Crude Oil Stocks Change": "cushing",
            "EIA Natural Gas Stocks Change": "gas", "EIA Gasoline Stocks Change": "gasoline",
            "EIA Distillate Stocks Change": "distillate"}


def scaled(s, key):
    if not s:
        return np.nan
    unit = "B" if key == "gas" else "M"
    if not s.endswith(unit):
        raise ValueError("Unknown release units " + s)
    return number(s[:-1]) * (1 if unit == "B" else 1000)


def ny(t, tz=None):
    stamp = pd.Timestamp(t)
    if tz:
        stamp = stamp.tz_localize(tz)
    return stamp.tz_convert("America/New_York").tz_localize(None)


def surveys(store):
    """Follow C25's release calendar, also retaining the contemporaneous poll."""
    data = {}

    def put(k, ts, actual, forecast, src):
        if ts.normalize() > CUT:
            return
        r = data.setdefault((k, ts.normalize()), (ts, actual, forecast, src))
        if np.isnan(r[2]) and np.isfinite(forecast):
            data[k, ts.normalize()] = (r[0], r[1], forecast, src)

    for r in csv.reader(StringIO(store.get("ff").decode("utf-8-sig"))):
        if r[1] == "USD" and r[3] in FF_NAMES and r[4]:
            k = FF_NAMES[r[3]]
            put(k, ny(r[0]), scaled(r[4], k), scaled(r[5], k), "ff")
    for key in ("ff16", "ff26"):
        for r in json.loads(store.get(key))["events"]:
            if r["country"] == "USD" and r["title"] in FF_NAMES and r["actual"]:
                k = FF_NAMES[r["title"]]
                put(k, ny(r["datetime"]), scaled(r["actual"], k), scaled(r["consensus"], k), key)
    for y in range(2014, 2027):
        src = f"inv{y}"
        for r in csv.DictReader(StringIO(store.get(src).decode("utf-8-sig"))):
            if r["Cur."] == "USD" and r["Event"] in INV_NAMES and r["Actual"] and r["Date"] < "2026-07":
                k = INV_NAMES[r["Event"]]
                ts = ny(r["Date"] + " " + r["Time"], "Asia/Singapore")
                if ts.hour < 8 or ts.hour > 18:
                    continue
                put(k, ts, scaled(r["Actual"], k), scaled(r["Forecast"], k), src)
    for r in csv.DictReader(StringIO(store.get("tv").decode("utf-8-sig"))):
        if r["actual"] and r["title"] in TV_NAMES:
            k = TV_NAMES[r["title"]]
            if r["scale"] != ("B" if k == "gas" else "M"):
                raise ValueError("Unexpected calendar scale")
            put(k, ny(r["date"]), scaled(r["actual"] + r["scale"], k),
                scaled(r["forecast"] + r["scale"] if r["forecast"] else "", k), "tv")
    return data


def available(release):
    """First calendar day eligible for the NYMEX settlement response."""
    # A truncated session around Christmas or Thanksgiving can settle at 13:30.
    cutoff = 13*60 + 30 if release.month in (11, 12) else 14*60 + 30
    late = release.hour*60 + release.minute >= cutoff
    return release.normalize() + (pd.offsets.BDay(1) if late else pd.Timedelta(0))


def row(obs, value, date, vintage, src, change=np.nan, record=None, later=False):
    ts, _, poll, survey = record or (pd.NaT, np.nan, np.nan, None)
    known = available(ts) if pd.notna(ts) else date
    if later:
        known = date + pd.offsets.BDay(1)
    return dict(date=obs, value=value, actual_change=change, forecast=poll, known=known,
                released=ts, release_date=date, vintage=vintage, source=src, survey=survey)


def frame(rows):
    out = pd.DataFrame(rows).set_index("date").sort_index()
    if not out.index.is_unique or not out.known.is_monotonic_increasing:
        raise ValueError("Duplicate observations or non-monotone releases")
    if (out.known <= out.index).any() or out.known.max() > CUT:
        raise ValueError("Invalid information date")
    out["co_release"] = out.release_date.duplicated(keep=False)
    # Polls are ambiguous if two reports were published simultaneously.
    out.loc[out.co_release, "forecast"] = np.nan
    return out


def oil_basis(store, crude, backcast):
    """Only after 13 Oct 2016 could a reader compare ex-lease history."""
    notice = plain(visible(store.get("rebase")))
    if "official backcasted data with today's WPSR release" not in notice:
        raise ValueError("Missing EIA historical revision announcement")
    key = "p4_20161013"
    raw = store.get(key, OIL + "2016/2016_10_13/csv/table4.csv")
    rows = list(csv.reader(raw.decode("cp1252").splitlines()))
    anchor = next(r for r in rows if r[0] == "Commercial (Excluding SPR)")
    for i in (2, 4, 6):
        week = pd.Timestamp(datetime.strptime(rows[0][i], "%m/%d/%y"))
        if round(number(anchor[i]) * 1000) != backcast[week]:
            raise ValueError("Ex-lease history fails contemporary anchor")
    crude["basis_now"] = crude.value.where(crude.known >= REBASE, backcast)
    crude["basis_known"] = crude.known.clip(lower=REBASE)
    if crude.basis_now.isna().any():
        raise ValueError("Missing ex-lease backcast")


def oils(store, polls):
    series = {k: history(store.get(k), c) for k, c in OIL_KEYS.items()}
    lease = history(store.get("lease"), LEASE_CODE)
    gulf_lease = history(store.get("gulf_lease"), "W_EPC0_SAX_R30_MBBL")
    books = {}
    for issued, key, url in early_issues(store.get("twip")):
        week, vals = early_table(store.get(key, url))
        # Two TWIP issues carry stale or forward-dated summary tables.
        friday = issued - pd.offsets.Week(weekday=4)
        books[friday] = (issued, {k: (v, key) for k, v in vals.items()} if friday == week else {})
    for issued, mode, key, url in oil_issues(store.get("wpsr")):
        data = store.get(key, url)
        if not data:
            continue
        week, vals = new_table(data, issued) if mode == "balance" else legacy_table(data, key)
        if issued == pd.Timestamp("2019-07-03") and week == pd.Timestamp("2019-06-21"):
            key = "fix" + key[1]
            week, vals = july_2019(first_page(store.get(key)), key)
        dated, items = books.setdefault(week, (issued, {}))
        if dated != issued:
            raise ValueError("Conflicting WPSR issue dates " + key)
        items.update({k: (v, key) for k, v in vals.items()})

    out = {k: [] for k in OIL_KEYS}
    for week, (issued, items) in sorted(books.items()):
        if week.weekday() != 4 or not 4 <= (issued - week).days <= 13:
            raise ValueError(f"Invalid WPSR observation {week} / {issued}")
        for k, s in series.items():
            source = k
            if k == "crude" and issued < REBASE:
                s, source = lease, "lease"
            if k == "gulf" and issued < REBASE:
                s, source = gulf_lease, "gulf_lease"
            if week not in s.index and k not in items:
                continue
            poll = polls.get((k, issued))
            if k in items:
                (value, delta), src = items[k]
                vintage = ("first TWIP rounded" if src.startswith("tw_") else
                           "first WPSR PDF rounded" if src == "fix4" else "first WPSR")
                if pd.isna(delta) and out[k][-1]["date"] == week - pd.Timedelta(7, "D"):
                    delta = value - out[k][-1]["value"]
            elif k == "cushing" and issued >= pd.Timestamp("2026-12-09") and poll:
                # Table 4 discontinued. Reconstruct from the 2 Dec WPSR
                # level and dated changes, and verify against the EIA ledger.
                value = out[k][-1]["value"] + poll[1]
                if not np.isclose(value, s[week], rtol=0):
                    raise ValueError("Cushing print mismatch")
                delta, src, vintage = poll[1], poll[3], "first WPSR plus calendar changes"
            else:
                value, src, vintage = s[week], source, "revised EIA"
                delta = value - s.get(week - pd.Timedelta(7, "D"), np.nan)
            clock = polls.get(("crude", issued))
            if not poll and clock:
                poll = (clock[0], np.nan, np.nan, None)
            out[k].append(row(week, value, issued, vintage, src, delta, poll))
    result = {k: frame(v) for k, v in out.items()}
    oil_basis(store, result["crude"], series["crude"])
    return result


def report_date(text):
    matches = re.findall(r"Release Date:\s*([a-zA-Z]+)\.?\s+([0-9]{1,2}),\s*([0-9]{4})", text, re.I)
    dates = [pd.Timestamp(datetime.strptime(f"{m[:3]} {d} {y}", "%b %d %Y")) for m, d, y in matches]
    # A re-issued PDF is not assumed visible before its correction.
    return max(dates), len(dates) > 1


def lng_value(text, period):
    """Latest month's volume from Natural Gas Monthly Table 5, first page only."""
    if not re.search(r"Table 5\. U\.S\. natural gas exports", text, re.I):
        raise ValueError("Unexpected LNG table")
    # February editions have Dec after the annual total. March has Jan first.
    m = re.search(r"Total[a-z]? LNG Exports(.*)", text, re.I)
    if not m:
        raise ValueError("LNG total absent")
    header = re.search(r"(?im)^\s*((?:YTD\s+){3}|Total\s+)?(" + period.strftime("%B") + r")\b", text[:m.start()])
    if not header:
        raise ValueError("LNG period absent")
    col = len((header[1] or "").split())
    return number(re.findall(r"\d[\d,]*", m[1])[col])


def lng(store):
    """Archived US exports, including re-exports, calendar-day basis."""
    def read_month(issue):
        edition, ym, page, pdf = issue
        src = "ngmp_" + ym
        data = store.get(src, pdf)
        issued, corrected = report_date(plain(visible(store.get("ngmd_" + ym, page))))
        if issued > CUT:
            return None
        if not 20 <= (issued-edition).days <= 62:
            raise ValueError("Unexpected monthly publication lag " + ym)
        period = edition - pd.offsets.MonthEnd(2)
        volume = lng_value(first_page(data), period)
        tag = "revised NGM correction" if corrected else "first NGM issue"
        return row(period, volume / 1000 / period.days_in_month, issued, tag, src, later=True)

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(read_month, monthly_issues(store.get("ngm"))))
    return frame([r for r in rows if r is not None])


def weekly_flows(text, issued):
    m = re.search(r"for week ending (\w+ \d{1,2},? \d{4})\s*\|\s*"
                  r"Release date: (\w+ \d{1,2},? \d{4})", text, re.I)
    if not m or pd.Timestamp(m[2]) != issued:
        raise ValueError(f"Missing publication header {issued}")
    end = pd.Timestamp(m[1])
    if end.weekday() != 2 or not 1 <= (issued - end).days <= 2:
        raise ValueError(f"Stale weekly publication {issued}")
    # "Pipeline deliveries" is the opposite direction. Missing cells stay missing.
    feed = re.search(r"\bLNG pipeline receipts ([\d.]+) [\d.]+", text, re.I)
    # Require a US total. Some early issues cover only Sabine Pass.
    capacity = re.search(r"\bcarrying capacity (?:of )?([\d.]+),? "
                         r"(?:Bcf|billion cubic feet(?: per)?(?: \(Bcf\)| \[Bcf\])?)[,)]* "
                         r"departed (?:the United States|U\.S\. ports)", text, re.I)
    return end, {k: number(m[1]) for k, m in [("feedgas", feed), ("vessels", capacity)] if m}


def supplement_capacity(text, end):
    m = (re.search(r"(\d+) Bcf of total LNG-carrying capacity departed U\.S\. ports", text)
         or re.search(r"capacity of vessels departing U\.S\. ports was (\d+) Bcf", text))
    if not m or end.strftime("%B %-d") not in text:
        raise ValueError(f"Missing departure or week ending {end}")
    return number(m[1])


def terminal_flows(store):
    flows = {"feedgas": [], "vessels": []}
    for issued, src, url in weekly_issues(store.get("ngwu")):
        if issued < pd.Timestamp("2016-01-01"):
            continue
        text = plain(visible(store.get(src, url)))
        end, observations = weekly_flows(text, issued)
        for k, v in observations.items():
            flows[k].append(row(end, v, issued, "first NGWU issue", src, later=True))
    for issued, end, key, prefix in supplements(store.get("supp_index")):
        src = "vessel_" + key
        text = plain(visible(store.get(src, prefix + "bullets_lng_1.html")))
        capacity = supplement_capacity(text, end)
        flows["vessels"].append(row(end, capacity, issued, "first WNGSR supplement", src, later=True))
    return {k: frame(v) for k, v in flows.items()}


def gas_week(published):
    """Holiday Wednesdays through Fridays and delays into the next week."""
    week = published - pd.offsets.Week(weekday=4)
    if (published-week).days < 5:
        week -= pd.Timedelta(7, "D")
    return week


def gas_dates(store, polls):
    """Key by observation week, never by a guessed holiday on the price index."""
    dates = {}
    for published, key, url in weekly_issues(store.get("ngwu")):
        if pd.Timestamp("2002-05-09") <= published < pd.Timestamp("2007-01-01"):
            week = gas_week(published)
            if key == "ngwu_20030918":
                continue  # No report. Hurricane Isabel closed the federal government.
            if key != "ngwu_20040909" and week.strftime("%B %-d") not in plain(visible(store.get(key, url))):
                raise ValueError("Missing NGWU reference period " + key)
            dates[week] = published
    for key, published in polls:
        if key != "gas":
            continue
        # The shutdown and Christmas closure moved one report into next week.
        week = gas_week(published)
        if week in dates and dates[week] != published:
            raise ValueError(f"Conflicting gas dates for {week}")
        dates[week] = published
    for r in csv.DictReader(StringIO(store.get("gas_exceptions").decode())):
        published = pd.Timestamp(r["release_date"])
        week = pd.Timestamp(r["week_ending"])
        if published > CUT:
            continue
        if dates.get(week) != published:
            raise ValueError(f"WNGSR exception not verified {week}")
    # The report after the 2023 system upgrade carried two weeks.
    double = plain(visible(store.get("ngwu_20231116", WEEKLY + "archivenew_ngwu/2023/11_16/")))
    if not all("For the week ending November " + d in double for d in ("3,", "10,")):
        raise ValueError("Missing maintenance release")
    dates[pd.Timestamp("2023-11-03")] = pd.Timestamp("2023-11-16")
    return dates


def issue_storage(text, week):
    """Read a dated national storage total and its reported change, when present."""
    if week.year <= 2003:
        pattern = (r"Total Lower 48 ([\d,]+) [\d,]+ [-\d.]+% (-?\d+) \*?([\d,]+)"
                   if week < pd.Timestamp("2003-10-03") else
                   r"Total Lower 48 ([\d,]+) ([\d,]+)(?: R)? (-?\d+) [\d,]+ [-\d.]+%")
        match = re.search(pattern, text)
        if match:
            value, a, b = map(number, match.groups())
            change, prior = (a, b) if week < pd.Timestamp("2003-10-03") else (b, a)
            if value - prior == change:
                return value, change
    if week.year >= 2011:
        m = re.search(r"Working gas in underground storage Stocks.{0,80}?Region (\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d\d)"
                      r".{0,290}?Total ([\d,]+)(?: [CR])? ([\d,]+)(?: [CR])? (-?[\d,]+) ", text, re.I)
        if m and pd.Timestamp(datetime.strptime(m[1], "%m/%d/%y" if "/" in m[1] else "%Y-%m-%d")) == week:
            value, prior, change = map(number, m.groups()[1:])
            if value - prior == change:
                return value, change
    if week.year <= 2015:
        text = re.sub(r'(?<=\d)\s+,\s+(?=\d)', ',', text)
        m = re.search(r"\bStorage:? (?:Working (?:natural )?gas|Estimated working gas|Total working gas|Natural gas)"
                      r".{0,70}?(\d,\d{3}|\d{3,4}) (?:Bcf|as of)", text, re.I)
        if m:
            value = number(m[1])
            rest = text[m.start():m.start()+680]
            c = re.search(r"implied net (injection|withdrawal)s? (?:[a-z-]+ ){0,8}(?:was |of |were )"
                          r"(\d+) Bcf\b", rest, re.I)
            if not c:
                c = re.search(r"(?:net |implied net inventory change was an )"
                              r"(addition|increase)s? (?:to storage |in inventories )?(?:was |of )"
                              r"(\d+) Bcf\b", rest, re.I)
            delta = (number(c[2]) * (-1 if c[1].lower() == "withdrawal" else 1)) if c else np.nan
            return value, delta if week.year < 2007 else np.nan
    return np.nan, np.nan


def archived_storage(store):
    """Read the EIA revisions ledgers, respecting the regional basis in force."""
    levels = {}
    for r in csv.DictReader(StringIO(store.get("gas_original").decode())):
        week = pd.Timestamp(r["week_ending"])
        if week < pd.Timestamp("2002-05-03"):
            continue  # The EIA report was launched on May 9, 2002.
        if (week < pd.Timestamp("2015-11-13")) != (r["structure"] == "three_region"):
            continue
        levels[week] = (number(r["lower48"]), "gas_original")
    # The old revisions workbook ends in Aug 2015. Check each bridge print
    # against the archived three-region history, avoiding the later allocation.
    three = pd.read_csv(BytesIO(store.get("gas_three")), index_col="week_ending", parse_dates=True)
    for issued, key, url in weekly_issues(store.get("ngwu")):
        if not pd.Timestamp("2015-09-10") <= issued <= pd.Timestamp("2015-11-12"):
            continue
        text = plain(visible(store.get(key, url)))
        match = re.search(r"Working gas in underground storage Stocks.{0,80}?Region (\d{4}-\d\d-\d\d)"
                          r".{0,250}?Total ([\d,]+) ", text, re.I)
        if not match:
            raise ValueError("No WNGSR bridge " + key)
        week, first = pd.Timestamp(match[1]), number(match[2])
        if first != three.loc[week, "lower48"] or not 5 <= (issued-week).days <= 7:
            raise ValueError("WNGSR bridge mismatch " + key)
        levels[week] = (first, key)
    for issued, _, key, prefix in supplements(store.get("supp_index")):
        if issued <= pd.Timestamp("2026-04-16"):
            continue
        src = "supp_" + key
        text = plain(visible(store.get(src, prefix + "bullets_storage_1.html")))
        m = re.search(r"Working (?:natural )?gas stocks totaled ([\d,]+) Bcf", text, re.I)
        week = issued - pd.offsets.Week(weekday=4)
        if not m or week.strftime("%B %-d") not in text:
            raise ValueError("WNGSR supplement mismatch " + key)
        levels[week] = (number(m[1]), src)
    return levels


def storage_issues(store, dates, levels, polls):
    """Prefer a contemporary issue over later revisions or reclassifications."""
    by_issue = {published: week for week, published in sorted(dates.items())}
    changes = {}
    for issued, key, url in weekly_issues(store.get("ngwu")):
        if issued not in by_issue or key == "ngwu_20040909":
            continue
        week = by_issue[issued]
        text = plain(visible(store.get(key, url)))
        level, change = issue_storage(text, week)
        if pd.isna(level):
            continue
        # This issue's table contains a later revision. The accompanying
        # narrative, calendar and archived originals agree on the first print.
        if key == "ngwu_20160218":
            original = levels[week][0]
            if f"working gas stocks to {original:,.0f} Bcf" not in text:
                raise ValueError("Missing first storage print in release text")
            continue
        if week.year >= 2007:
            poll = polls.get(("gas", issued))
            if np.isfinite(change) and poll and change != poll[1]:
                raise ValueError("Conflicting gas print " + key)
            if level != levels[week][0] and pd.isna(change):
                raise ValueError("Conflicting gas level without a reported change " + key)
        levels[week] = (level, key)
        if np.isfinite(change):
            changes[week] = change
    return changes


def gas(store, polls):
    dates = gas_dates(store, polls)
    levels = archived_storage(store)
    changes = storage_issues(store, dates, levels, polls)
    latest = history(store.get("gas"), GAS_KEY)
    rows = []
    for week, issued in sorted(dates.items()):
        if week in levels:
            value, src = levels[week]
            vintage = "first revisions ledger" if src == "gas_original" else "first EIA issue"
        elif week in latest:
            value, src, vintage = latest[week], "gas", "revised EIA"
            if week == latest.index[-1] and f"Release Date: {issued:%m/%d/%Y}" in visible(store.get("gas_dates")):
                vintage = "first latest issue"
        else:
            raise ValueError(f"No weekly gas observation {week}")
        poll = polls.get(("gas", issued))
        if week == pd.Timestamp("2023-11-03"):
            poll = (poll[0], np.nan, np.nan, None)
        # A revised prior level makes the current reported change different
        # from a difference of consecutive first levels.
        prior = levels.get(week - pd.Timedelta(7, "D"), (np.nan,))[0]
        if week in changes:
            change, origin = changes[week], src
        elif poll and np.isfinite(poll[1]):
            change, origin = poll[1], poll[3]
        else:
            change, origin = value-prior, "level difference"
        rows.append(dict(row(week, value, issued, vintage, src, change, poll), change_source=origin))
    return frame(rows)


def load(work: Path, offline=True):
    """Return observations, with information dates for point-in-time joins."""
    if not offline:
        download(work)
    source = Store(work, offline=True)
    polls = surveys(source)
    data = oils(source, polls)
    data["gas"] = gas(source, polls)
    data["gas_exports"] = lng(source)
    data.update(terminal_flows(source))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--offline", action="store_true", help="Verify and parse an existing download")
    args = parser.parse_args()
    for name, data in load(args.work, args.offline).items():
        print(name, len(data), data.index.min().date(), data.index.max().date(), data.known.max().date())
