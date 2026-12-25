"""Daily sovereign observations and effective policy paths for C03.

Reads public tables, never event outcomes. Downloads stay in the caller's cache.
The light refresh_policy() entry point uses the standard library only.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import tarfile
import urllib.request
import warnings
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from design import COUNTRY, CUTOFF

HERE = Path(__file__).resolve().parent
FIRST = date(2010, 1, 1)
AS_OF = datetime.fromisoformat(CUTOFF)
LAST = AS_OF.date()
with (HERE / "rates_pins.csv").open(encoding="utf-8", newline="") as _f:
    PINS = {r["file"]: r for r in csv.DictReader(_f)}
URL = {key: r["url"] for key, r in PINS.items()}
FIXED = {"raw.githubusercontent.com", "codeload.github.com"}
HOSTS = FIXED | {
    "home.treasury.gov", "www.mof.go.jp", "www.rba.gov.au",
    "data-api.ecb.europa.eu", "data.bis.org",
}
LIVE_KEYS = ("biszip", "ecb_dfr", "rbap", "twpolicy")
POLICY_KEYS = (*LIVE_KEYS, "c01policy", "in1031", "in1113", "in1127", "inupdate",
               "incheck", "nzupdate", "policycheck", "twupdate")
# Final BIS dates in the research snapshot. Revised vintages must not add
# subsequent publications to the historical run. Live refresh has no cap.
BIS_END = {
    "CA": "2026-12-08", "CH": "2026-12-10", "CN": "2026-12-10",
    "GB": "2026-12-09", "ID": "2026-12-09", "IN": "2026-10-19",
    "JP": "2026-12-10", "KR": "2026-12-07", "NO": "2026-12-09",
    "NZ": "2026-12-04", "PH": "2026-12-04", "SE": "2026-12-10",
    "TH": "2026-12-03", "US": "2026-12-10",
}
# Dated observations independent of BIS. Check against the public evidence
# on rebuild. Serve these facts from code during the short daily refresh.
SUPPLEMENTS = (
    ("CA", "2026-12-10", 2.75, "c01policy"),
    ("IN", "2026-10-31", 5.5, "in1031"),
    ("IN", "2026-11-13", 5.5, "in1113"),
    ("IN", "2026-11-27", 5.5, "in1127"),
    ("IN", "2026-12-04", 6.0, "inupdate"),
    ("IN", "2026-12-14", 6.0, "policycheck"),
    ("NZ", "2026-12-10", 3.0, "nzupdate"),
)


def iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def save_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(key, timeout):
    u = urlsplit(URL[key])
    if u.scheme != "https" or u.netloc not in HOSTS:
        raise ValueError("Ineligible rates source for " + key)
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(URL[key], timeout=timeout) as response:
        if response.status != 200:
            raise ValueError(f"{key}: HTTP {response.status}")
        return response.read()


def verify_pin(key, digest):
    if urlsplit(URL[key]).netloc in FIXED and digest != PINS[key]["sha256"]:
        raise ValueError("Pinned archive mismatch: " + key)


class Cache:
    def __init__(self, folder, offline):
        self.root = folder / "rates"
        self.raw = self.root / "responses"
        self.raw.mkdir(exist_ok=True, parents=True)
        self.offline = offline

    def load_one(self, key):
        dst = self.raw / key
        info = self.raw / (key + ".meta")
        if not (dst.exists() and info.exists()):
            if self.offline:
                raise FileNotFoundError(dst)
            data = request(key, 180 if key == "id.tgz" else 90)
            record = dict(file=key, url=URL[key], sha256=sha256(data).hexdigest(),
                          retrieved_utc=iso(datetime.now(UTC)))
            verify_pin(key, record["sha256"])
            dst.write_bytes(data)
            info.write_text(json.dumps(record) + "\n", encoding="utf-8")
        record = json.loads(info.read_text(encoding="utf-8"))
        digest = sha256(dst.read_bytes()).hexdigest()
        if record["file"] != key or record["url"] != URL[key] or record["sha256"] != digest:
            raise ValueError("Cache provenance mismatch: " + key)
        verify_pin(key, digest)
        return {k: record[k] for k in ("file", "url", "sha256", "retrieved_utc")}

    def prepare(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(self.load_one, PINS))
        save_csv(self.root / "sources.csv", rows)

    def get(self, key):
        return (self.raw / key).read_bytes()


def stream(raw):
    return io.StringIO(raw.decode("utf-8-sig"), newline="")


def point(out, d, v):
    if str(v).strip() in ("", ".", "-", "..", "N/A", "#N/A", "NA", "None", "NaN"):
        return
    x = float(v)
    if not math.isfinite(x) or not -5 < x < 40:
        raise ValueError(f"Bad percent level on {d}: {v}")
    if out.setdefault(d, x) != x:
        raise ValueError(f"Conflicting observations on {d}")


def ecb(data, key):
    out = {}
    for r in csv.DictReader(stream(data)):
        if r["KEY"] == key and r["UNIT"] == "PCPA" and r["UNIT_MULT"] == "0":
            point(out, date.fromisoformat(r["TIME_PERIOD"]), r["OBS_VALUE"])
    if not out:
        raise ValueError("Missing ECB series: " + key)
    return out


def bis(data, through):
    """Unpack the BIS bulk file. Daily and monthly columns coexist."""
    out = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        with z.open("WS_CBPOL_csv_col.csv") as f:
            rows = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig"))
            header = next(rows)
            freq, area, key = map(header.index, ("FREQ", "REF_AREA", "Series"))
            indices = [(i, date.fromisoformat(s)) for i, s in enumerate(header)
                       if len(s) == 10 and FIRST.isoformat() <= s <= through.isoformat()
                       and re.fullmatch(r"\d{4}-\d\d-\d\d", s)]
            for r in rows:
                cc = r[area]
                if r[freq] != "D" or cc not in COUNTRY or cc in ("TW", "AU", "EA"):
                    continue
                if r[key] != "D:" + cc or cc in out:
                    raise ValueError("Unexpected WS_CBPOL series: " + r[key])
                out[cc] = {}
                for j, d in indices:
                    point(out[cc], d, r[j])
    if set(out) != set(COUNTRY) - {"TW", "AU", "EA"}:
        raise ValueError("Unexpected country set in WS_CBPOL")
    return out


def effective_steps(events, observed_to):
    """Only for complete change calendars. No extension past the evidence."""
    out = {}
    dates = sorted(events)
    for start, end in zip(dates, dates[1:] + [observed_to + timedelta(days=1)]):
        for n in range((end - start).days):
            d = start + timedelta(days=n)
            if FIRST <= d <= observed_to:
                point(out, d, events[start])
    return out


def rba_target(raw, as_of):
    # RBA table and row conventions as documented by C01 policy.py.
    table = raw.decode("utf-8").split('id="datatable"', 1)[1].split("</table>")[0]
    out = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.I | re.S):
        cells = [unescape(re.sub("<[^>]*>", "", c)).strip()
                 for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.I | re.S)]
        if len(cells) >= 3 and re.fullmatch(r"\d{1,2} [A-Za-z]+ \d{4}", cells[0]):
            d = datetime.strptime(cells[0], "%d %b %Y").date()
            if d.year >= FIRST.year - 1:
                point(out, d, cells[2])
    if len(out) < 100:
        raise ValueError("Incomplete RBA decision history")
    # RBA lists every scheduled decision, including holds, on this live page.
    # Carry the last effective value only through this retrieval.
    return effective_steps(out, min(as_of, datetime.now(UTC).date()))


def cbc_target(raw):
    data = json.loads(raw)
    series, = (s for s in data["series"] if s["id"] == "cbc-rediscount-rate")
    if series["unit"] != "%" or series["derived"] or series["cadence"] != "event":
        raise ValueError("Taiwan policy series definition changed")
    changes = {}
    for r in series["points"]:
        point(changes, date.fromisoformat(r["t"]), r["v"])
    return effective_steps(changes, date.fromisoformat(data["retrieved"]))


# These are definition changes, not policy news. Link at the break using the
# first new rate and the last old rate, so levels before the break never change.
BREAKS = {"ID": date(2016, 8, 19), "PH": date(2016, 6, 3), "CN": date(2019, 8, 20)}
POLICY_NAMES = {
    "US": "Fed funds target midpoint", "EA": "ECB deposit facility rate",
    "GB": "Bank Rate", "JP": "BoJ short-term target or range midpoint",
    "AU": "RBA cash target", "NZ": "RBNZ OCR", "CA": "BoC overnight target",
    "CH": "SNB range midpoint, then policy rate", "NO": "Norges deposit rate",
    "SE": "Riksbank repo or policy rate", "KR": "BoK base rate",
    "CN": "Official 1Y lending rate, then 1Y LPR", "IN": "RBI repo",
    "ID": "BI rate, then 7-day reverse repo", "PH": "BSP RRP",
    "TH": "BoT 1-day repo", "TW": "CBC rediscount rate",
}


def check_updates(raw):
    """Verify the supplemental dates, rates and units in independent published archives."""
    for cc, ds, value, key in SUPPLEMENTS:
        if key == "c01policy":
            ca, = (r for r in csv.DictReader(stream(raw[key]))
                   if r["code"] == cc and r["effective_date"] == ds)
            ok = ca["quality"] == "official_extension" and float(ca["extension_bp"]) == 25
        elif key == "inupdate":
            h = {x["guid"]: x["headline"] for x in json.loads(raw["incheck"])}
            ok = (b"raised the policy repo rate by 50 basis points to 6.00 percent" in raw[key]
                  and b"prid=64116" in raw[key] and "50 basis points" in h["9879388"]
                  and "6.00%" in h["9879389"])
        elif key == "nzupdate":
            r, = (x for x in json.loads(raw[key])["events"] if x["id"] == "ff_148870")
            nz, = (x for x in json.loads(raw["policycheck"])["banks"] if x["code"] == cc)
            ok = (r["country"] == "NZD" and r["title"] == "Official Cash Rate"
                  and r["date"] == nz["decision"]["announced"] == "2026-12-09"
                  and r["actual"] == "3.00%" and nz["rate"] == value)
        else:
            r, = (x for x in json.loads(raw[key])["banks"] if x["code"] == cc)
            ok = (r["as_of"] == ds and r["rate"] == value and not r["manual"]
                  and r["instrument"] == "Policy Repo Rate")
        if not ok:
            raise ValueError("Inconsistent recent policy source: " + key)
    tw = json.loads(raw["twupdate"])
    if "2026/12/13" not in tw["asof"] or "重貼現率 2%，已連 10 次不變" not in str(tw):
        raise ValueError("Unexpected Taiwan policy confirmation")


def policy_rows(raw, as_of, first=FIRST, *, live=False):
    """Available path only. No cash yield enters a decision surprise."""
    last = as_of.astimezone(UTC).date()
    panel = bis(raw["biszip"], last)
    if not live:
        check_updates(raw)
        for cc, series in panel.items():
            end = date.fromisoformat(BIS_END[cc])
            panel[cc] = {d: v for d, v in series.items() if d <= end}
    keys = {cc: "biszip" for cc in panel}
    readers = {
        "EA": ("ecb_dfr", lambda b: ecb(b, "FM.D.U2.EUR.4F.KR.DFR.LEV")),
        "AU": ("rbap", lambda b: rba_target(b, last)),
        "TW": ("twpolicy", cbc_target),
    }
    for cc, (key, parse) in readers.items():
        if key in raw:
            try:
                panel[cc] = parse(raw[key])
                keys[cc] = key
            except (KeyError, IndexError, ValueError, csv.Error):
                if not live:
                    raise
                warnings.warn(f"Policy archive unavailable: {cc}")
    # Append known points only until a new BIS path spans those dates.
    extras = {}
    for cc, ds, rate, src in SUPPLEMENTS:
        d = date.fromisoformat(ds)
        if max(panel[cc]) < d <= last:
            if cc == "CA" and panel[cc][max(panel[cc])] != rate - 0.25:
                raise ValueError("Check the BoC supplemental change")
            point(panel[cc], d, rate)
            extras[cc, d] = src
    # CBC change log through 10 Nov, then dated evidence explicitly says
    # unchanged through 13 Dec. Do not project past that report.
    if "TW" in panel:
        tw = panel["TW"]
        if tw[max(tw)] != 2.0:
            raise ValueError("Check the final CBC setting")
        day = max(tw) + timedelta(days=1)
        while day <= min(last, date(2026, 12, 13)):
            point(tw, day, 2.0)
            extras["TW", day] = "twupdate"
            day += timedelta(days=1)
    rows = []
    for cc, series in sorted(panel.items()):
        offset = 0.0
        previous = None
        for d, level in sorted(series.items()):
            # BIS has an isolated BoT downtick on 6 May 2020, reversed on
            # 7 May. Leave the inconsistent day out. The cut is on 20 May.
            if cc == "TH" and d == date(2020, 5, 6):
                continue
            if d == BREAKS.get(cc) and previous is not None:
                offset += previous - level
            previous = level
            if not first <= d <= last:
                continue
            t = datetime.combine(d, time(21, 0), UTC)
            if t > as_of:
                continue
            key = extras.get((cc, d), keys[cc])
            rows.append(dict(asset=cc + "_POLICY", obs_utc=iso(t), value=level,
                             source=URL[key], cycle_value=round(level + offset, 8)))
    return rows


def refresh_policy(as_of: datetime, days: int = 220, timeout: int = 40) -> list[dict]:
    """Read a rolling path without writing files or opening the research cache.

    Returns the five fields needed for policy rows in rates.csv. UTC-date endpoints are
    inclusive. No output for a stale market beyond its last evidenced day.
    """
    if as_of.tzinfo is None or days < 1 or timeout < 1:
        raise ValueError("Expected an aware as_of, positive days and timeout")
    pool = ThreadPoolExecutor(max_workers=len(LIVE_KEYS))
    jobs = {pool.submit(request, k, max(1, timeout - 2)): k for k in LIVE_KEYS}
    done, pending = wait(jobs, timeout=timeout)
    pool.shutdown(wait=False, cancel_futures=True)
    raw = {}
    for job in done:
        key = jobs[job]
        try:
            body = job.result()
            verify_pin(key, sha256(body).hexdigest())
            raw[key] = body
        except (OSError, ValueError) as exc:
            warnings.warn(f"{key}: {exc}")
    if "biszip" not in raw:
        raise RuntimeError("BIS policy path unavailable")
    first = as_of.astimezone(UTC).date() - timedelta(days=days)
    try:
        return policy_rows(raw, as_of, first=first, live=True)
    except (IndexError, KeyError, ValueError, zipfile.BadZipFile, csv.Error) as exc:
        raise RuntimeError("Policy input schema or coverage changed") from exc


def csv_series(data, dcol, vcol, *, fmt=None, where=None, skip=0, delim=","):
    lines = stream(data)
    for _ in range(skip):
        next(lines)
    values = {}
    for row in csv.DictReader(lines, delimiter=delim):
        if where is not None and not where(row):
            continue
        s = row[dcol]
        d = datetime.strptime(s, fmt).date() if fmt else date.fromisoformat(s)
        if FIRST <= d <= LAST:
            point(values, d, row[vcol])
    if not values:
        raise ValueError(f"Empty column: {vcol}")
    return values


def compare(a, b, minimum, tolerance, name):
    dates = a.keys() & b.keys()
    if len(dates) < minimum or max(abs(a[d] - b[d]) for d in dates) > tolerance:
        raise ValueError("Independent archive mismatch: " + name)


def treasury(data, t):
    rows = csv.DictReader(stream(data))
    names = {k.lower(): k for k in rows.fieldnames}
    values = {}
    for row in rows:
        d = datetime.strptime(row[names["date"]], "%m/%d/%Y").date()
        if FIRST <= d <= LAST:
            point(values, d, row[names[f"{t} yr"]])
    return values


def japan(data, t):
    lines = data.decode("cp932", errors="replace").splitlines()
    values = {}
    for row in csv.DictReader(lines[1:]):
        s = row.get("Date", "")
        if re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", s or ""):
            d = datetime.strptime(s, "%Y/%m/%d").date()
            if FIRST <= d <= date(2026, 12, 11):
                point(values, d, row[f"{t}Y"])
    return values


def australia(raw, old, t):
    import xlrd
    key = f"FCMYGBAG{t}D"
    book = xlrd.open_workbook(file_contents=old)
    sheet = book.sheet_by_name("Data")
    first = next(i for i in range(20) if sheet.cell_value(i, 0) == "Mnemonic")
    j = sheet.row_values(first).index(key)
    before = {}
    for i in range(first + 1, sheet.nrows):
        if sheet.cell_type(i, j) == xlrd.XL_CELL_NUMBER:
            d = xlrd.xldate_as_datetime(sheet.cell_value(i, 0), book.datemode).date()
            if FIRST <= d <= LAST:
                point(before, d, sheet.cell_value(i, j))
    rows = csv.reader(stream(raw))
    col = next(r for r in rows if r and r[0] == "Series ID").index(key)
    after = {}
    for row in rows:
        if len(row) > col and row[0] and row[col]:
            d = datetime.strptime(row[0], "%d-%b-%Y").date()
            if FIRST <= d <= date(2026, 12, 9):
                point(after, d, row[col])
    return before, after


def gilts(get, t):
    core = csv_series(get("gb"), "date", f"y{t}")
    check = csv_series(get("gbcheck"), "date", f"{t}.0")
    tail = csv_series(get("gbtail" + str(t)), "DATE", "CLOSE")
    compare(core, check, 2600, 0.00000051, "BoE nominal spot")
    compare(check, tail, 1200, 0.00005001, "BoE rounded updates")
    return {"gb": core, "gbcheck": check, "gbtail" + str(t): tail}


def canada(get, t):
    col = f"BD.CDN.{t}YR.DQ.YLD"
    history = csv_series(get("ca"), "date", col, fmt="%m/%d/%Y", skip=23)
    latest = {}
    observations = json.loads(get("cacurve"))["calls"][0]["response"]["observations"]
    for r in observations:
        point(latest, date.fromisoformat(r["ref_date"]), r["values"].get(col))
    compare(history, latest, 1500, 0, "BoC benchmark")
    panel = csv_series(get("canada"), "date", f"y{t}")
    compare(history, panel, 3900, 0, "BoC benchmark history")
    compare(latest, panel, 1750, 0, "BoC benchmark updates")
    if t == 2:
        long_file = csv_series(get("ca2"), "Date", "Value",
                               where=lambda r: r["Source"] == "BoC Valet " + col)
        compare(panel, long_file, 4230, 0, "BoC benchmark 2Y")
    return {"canada": panel}


def china(get, t):
    data = json.loads(get("cn"))
    j = data["terms"].index(f"{t}Y")
    out = {}
    prior = None
    for s, row in zip(data["dates"], data["rows"], strict=True):
        d = date.fromisoformat(s)
        # A whole-curve repeat at a non-trading year-end is a vendor carry.
        if row == prior and d in (date(2017, 12, 31), date(2018, 12, 31)):
            continue
        if FIRST <= d <= LAST:
            point(out, d, row[j])
        prior = row
    if t == 10:
        independent = csv_series(get("cncheck"), "日期", "10年",
                                 where=lambda r: r["曲线名称"] == "中债国债收益率曲线")
        compare(out, independent, 3600, 0.01, "ChinaBond 10Y YTM")
    return out


def india(raw):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        rows = wb.active.values
        head = next(rows)
        col = {t: head.index(f"{t} Year") for t in (2, 10)}
        data = {t: {} for t in col}
        for r in rows:
            d = r[head.index("Date")]
            if isinstance(d, datetime) and FIRST <= d.date() <= LAST and d.weekday() < 5:
                for t in col:
                    point(data[t], d.date(), r[col[t]])
        return data
    finally:
        wb.close()


def india_updates(get, history, t):
    key = f"in{t}tail"
    more = csv_series(get(key), "Date", "Price", fmt="%d-%m-%Y")
    more = {d: x for d, x in more.items() if d.weekday() < 5}
    compare(history, more, 2243 if t == 2 else 3723, 0, f"{t}Y India")
    return {"in": history, key: more}


def indonesia(path):
    import openpyxl
    months = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
    pattern = re.compile(r"/Scrape PHEI/[^/]+/Yield-Curve-((\d{1,2})-(\w+)-(\d{4}))\.xlsx$")
    out = {}
    workbooks = 0
    # Never extract arbitrary archive members to disk. Only the small
    # government-curve workbooks and their reported IBPA Yield cells are read.
    with tarfile.open(path, "r|gz", bufsize=1 << 20) as archive:
        for member in archive:
            m = pattern.search(member.name)
            if not m or not member.isfile():
                continue
            if member.size > 1_000_000:
                raise ValueError("Unexpected PHEI workbook size")
            d = date(int(m[4]), months.index(m[3]) + 1, int(m[2]))
            wb = openpyxl.load_workbook(io.BytesIO(archive.extractfile(member).read()),
                                        read_only=True, data_only=True)
            try:
                rows = wb[m[1]].values
                if next(rows)[:3] != ("Tenor Year", "IBPA Yield", "Spot-Rate"):
                    raise ValueError("PHEI units or columns changed")
                y = {r[0]: 100 * float(r[1]) for r in rows if r[0] in (1, 2, 3, 10)}
                if len(y) != 4 or any(not 0 < v < 30 for v in y.values()):
                    raise ValueError(f"Check PHEI units and complete tenors on {d}")
                point(out, d, y[2])
                workbooks += 1
            finally:
                wb.close()
    if workbooks != 750 or len(out) != 749:
        raise ValueError("PHEI workbook count or duplicate check failed")
    return out


def taiwan(get, t):
    data = get("tw")
    bm = csv_series(data, "date", f"bm_{t}y")
    ref = csv_series(get("twcheck"), "Date", f"{t}Y")
    compare(bm, ref, 242, 0, "TPEx benchmark check")
    # The independent vendor archive confirms dates and benchmark columns.
    # Use TPEx fitted ZC nodes, since traded benchmarks are often stale.
    return csv_series(data, "date", f"zc_{t}y")


def extend(parts):
    """Trust earlier history through its final day. Never patch internal holes."""
    values = {}
    for key, observations in parts.items():
        prior = max(values, default=date.min)
        for d in sorted(observations):
            if max(prior, FIRST - timedelta(days=1)) < d <= LAST:
                values[d] = (observations[d], key)
    return values


# Local observation clocks, not data publication times. Clocks marked
# 'proxy' in metadata are assumed session marks and do not imply exact ticks.
# Each tuple is (front years, time zone, local HH:MM, provider, identifier, caveat).
YIELDS = {
    "US": (2, "America/New_York", "15:30", "US Treasury", "{t} Yr",
           "Par curve, indicative bids near 15:30 ET. Early closes may differ."),
    "EA": (2, "Europe/Berlin", "12:00", "ECB", "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{t}Y",
           "AAA euro sovereign fitted spot, continuous compounding. Noon Frankfurt mark."),
    "GB": (2, "Europe/London", "16:15", "Bank of England via archived spot curves", "GLC nominal {t}Y",
           "Continuously compounded government spot. London closing reference proxy."),
    "JP": (2, "Asia/Tokyo", "15:00", "Japan Ministry of Finance", "{t}Y",
           "Daily constant-maturity JGB. MoF uses the 15:00 JSDA observation."),
    "AU": (2, "Australia/Sydney", "16:30", "Reserve Bank of Australia", "FCMYGBAG{t}D",
           "F2 interpolated government closing yield. Sydney close proxy. 2Y gap May to September 2013."),
    "NZ": (2, "Pacific/Auckland", "16:30", "RBNZ B2 via public G8 archive", "NZD_BOND_{t}Y",
           "Government yield. Wellington close proxy. 2Y gaps in 2013–14, 2018, 2019–20 and 2021."),
    "CA": (2, "America/Toronto", "16:00", "Bank of Canada via Valet archives", "BD.CDN.{t}YR.DQ.YLD",
           "Government benchmark closing mid. Toronto close proxy."),
    "KR": (3, "Asia/Seoul", "15:30", "Bank of Korea ECOS archive", "817Y002",
           "KOFIA final quote proxy, 15:00 before 1 Aug 2016. A15 continuous 3Y front. 2Y starts Mar 2021."),
    "CN": (2, "Asia/Shanghai", "17:30", "ChinaBond via published government curves", "GOV_YTM_{t}Y",
           "Government YTM curve, end-of-session proxy. Includes domestic weekend make-up sessions."),
    "IN": (2, "Asia/Kolkata", "17:00", "Indian benchmark yield archives", "{t} Year",
           "Government curve, local close proxy. Upstream fixing undocumented. Weekdays only."),
    "ID": (2, "Asia/Jakarta", "16:00", "PHEI and Ministry of Finance archives", "IBPA Yield / SUN",
           "Jakarta close proxy. 2Y fitted PHEI, 10Y SUN benchmark."),
    "PH": (2, "Asia/Manila", "16:00", "PDEx BVAL via benchmark archive", "PHP BVAL {t}Y",
           "Philippine government curve, Manila afternoon proxy. Gap in July 2025."),
    "TH": (2, "Asia/Bangkok", "16:00", "Investing.com via public CSV archive", "Thai government {t}Y",
           "Bangkok close proxy. Sparse in 2022–23. Restricted to the XBKK calendar."),
    "TW": (2, "Asia/Taipei", "15:00", "TPEx via public curve archive", "zc_{t}y",
           "Cubic B-spline zero-coupon government curve. Taipei close proxy. Excludes carried benchmark VWAPs."),
    "CH": (2, "Europe/Zurich", "17:00", "SNB via public G8 archive", "rendeiduebd / SNB1A CHF {t}J",
           "Confederation spot, Zurich close proxy. Monthly history, daily SNB1A extension."),
    "NO": (3, "Europe/Oslo", "16:00", "Norges Bank via archived curves",
           "Norges synthetic {t}Y / GOVT_GENERIC_RATES/B.{t}Y.GBON",
           "Oslo fixing proxy. 3Y shortest GBON tenor. Synthetic through 30 Jun 2021, GBON from 1 Jul."),
    "SE": (2, "Europe/Stockholm", "16:15", "Sveriges Riksbank SWEA archive", "SEGVB{t}YC",
           "Swedish government benchmark, Stockholm afternoon fixing proxy."),
}


NO_SWITCH = date(2021, 6, 30)


def norway(get, t):
    original = csv_series(get("nohist"), "Date", f"{t} years")
    latest = csv_series(get("no"), "TIME_PERIOD", "OBS_VALUE", delim=";",
                        where=lambda r: r["TENOR"] == f"{t}Y" and r["INSTRUMENT_TYPE"] == "GBON")
    if max(original) != NO_SWITCH or len(original.keys() & latest.keys()) != 621:
        raise ValueError("Check the Norges synthetic to generic transition")
    return {"nohist": original, "no": latest}


def sweden(get, t):
    data = json.loads(get("sweden"))
    col = f"gb{t}y"
    if data["meta"][col]["series"] != f"SEGVB{t}YC":
        raise ValueError("Unexpected Swedish government yield")
    values = {}
    for s, level in zip(data["daily"]["dates"], data["daily"]["series"][col], strict=True):
        d = date.fromisoformat(s)
        if FIRST <= d <= LAST:
            point(values, d, level)
    independent = {}
    for r in json.loads(get("se" + str(t))):
        point(independent, date.fromisoformat(r["date"]), r["value"])
    compare(values, independent, 1942, 0, "Riksbank SWEA government benchmarks")
    return values


def sovereign_parts(cache):
    get = cache.get
    out = {}
    ind = india(get("in"))
    for t in (2, 10):
        out["US", t] = {"us" + p: treasury(get("us" + p), t)
                        for p in ("1990-2023", "2024", "2025", "2026")}
        euro = ecb(get("eu"), YIELDS["EA"][4].format(t=t))
        out["EA", t] = {"eu": {d: v for d, v in euro.items() if d <= date(2026, 12, 11)}}
        out["GB", t] = gilts(get, t)
        out["JP", t] = {k: japan(get(k), t) for k in ("jp", "jpcur")}
        a, b = australia(get("au"), get("auhist"), t)
        out["AU", t] = {"auhist": a, "au": b}
        out["CA", t] = canada(get, t)
        out["CN", t] = {"cn": china(get, t)}
        out["IN", t] = india_updates(get, ind[t], t)
        out["PH", t] = {"ph": csv_series(get("ph"), "Date", f"{t}Y")}
        out["TW", t] = {"tw": taiwan(get, t)}
        for cc in ("NZ", "CH"):
            key = cc.lower() + str(t)
            history = csv_series(get(key), "Date", "Value")
            out[cc, t] = {key: history}
            if cc == "CH":
                more = csv_series(get(key + "tail"), "Date", "Value",
                                  where=lambda row: row["Source"] == "SNB1A")
                compare(history, more, 14, 0, "SNB government spot")
                out[cc, t][key + "tail"] = more
        out["SE", t] = {"sweden": sweden(get, t)}
    for t in (3, 10):
        out["NO", t] = norway(get, t)
        key = "kr" + str(t)
        out["KR", t] = {key: csv_series(get(key), "TIME", "DATA_VALUE")}
    import exchange_calendars as xcals
    calendar = xcals.get_calendar("XBKK", start="2016-01-01", end="2026-12-31")
    sessions = set(calendar.sessions.date)
    out["TH", 10] = {"th10": csv_series(
        get("th10"), "วันเดือนปี", "ล่าสุด", fmt="%m/%d/%Y",
        where=lambda r: datetime.strptime(r["วันเดือนปี"], "%m/%d/%Y").date() in sessions)}
    out["ID", 2] = {"id.tgz": indonesia(cache.raw / "id.tgz")}
    out["ID", 10] = {"id10": csv_series(get("id10"), "date", "y10")}
    return out


def policy_info(cc):
    provider, symbol = "BIS", "WS_CBPOL D:" + cc
    extra = {
        "AU": ("RBA", "Cash rate target"),
        "EA": ("ECB", "FM.D.U2.EUR.4F.KR.DFR.LEV"),
        "TW": ("CBC via dated public archives", "cbc-rediscount-rate"),
    }
    provider, symbol = extra.get(cc, (provider, symbol))
    note = "Effective daily level. Date-only 21:00 UTC convention."
    if cc in BREAKS:
        note += f" Linked policy change excludes instrument reset {BREAKS[cc]}."
    if cc in ("IN", "CA", "NZ"):
        provider += " and public updates"
        note += " Supplemental dated observations after BIS cutoff."
    if cc == "JP":
        note += " Numeric policy target gap from 4 Apr 2013 through 20 Sep 2016."
    if cc == "TH":
        note += " Excludes isolated 6 May 2020 tick reversed next day."
    if cc == "EA":
        note += " DFR throughout. Decision surprise uses MRO."
    return provider, symbol, note


def normalized_hash(rows):
    """Stable digest of effective levels, timestamps and model inputs."""
    h = sha256()
    for r in rows:
        h.update(f"{r['obs_utc']},{r['value']},{r['cycle_value']},{r['linked_value']}\n".encode())
    return h.hexdigest()


def validate(cache, data, audit):
    """Receipt checks touch price and rate inputs only, never event samples."""
    out = []

    def check(name, actual, target, detail):
        out.append(dict(check="rates_" + name, status="PASS" if actual == target else "FAIL",
                        observed=actual, expected=target, detail=detail))

    observed = {row["asset"]: tuple(map(str, row.values())) for row in audit}
    with (HERE / "rates_series.csv").open(encoding="utf-8", newline="") as f:
        expected = {r["asset"]: tuple(r.values()) for r in csv.DictReader(f)}
    mismatch = sorted(k for k in observed.keys() | expected.keys() if observed.get(k) != expected.get(k))
    check("receipt", len(mismatch), 0,
          "Counts, dates, tenors and normalized level digests vs the original run. " + ", ".join(mismatch))
    check("metadata", len(observed), 3 * len(COUNTRY), "Two yield slots and one policy path per market")
    set_urls = set(URL.values())
    check("provenance", sum(r["source"] not in set_urls for r in data), 0,
          f"Missing observation URLs across {len(PINS)} verified input files")
    rows = defaultdict(dict)
    for r in data:
        rows[r["asset"]][r["obs_utc"]] = r
    check("unique", sum(map(len, rows.values())), len(data), "Unique asset and UTC timestamp")
    check("cutoff", sum(r["obs_utc"] > CUTOFF for r in data), 0, "Marks beyond the cutoff")
    checks = {
        "US_2Y": ("2019-03-08T20:30:00Z", "2019-03-11T19:30:00Z"),
        "EA_2Y": ("2019-03-29T11:00:00Z", "2019-04-01T10:00:00Z"),
        "GB_2Y": ("2024-03-28T16:15:00Z", "2024-04-02T15:15:00Z"),
        "AU_10Y": ("2024-04-05T05:30:00Z", "2024-04-08T06:30:00Z"),
        "KR_2Y": ("2016-07-29T06:00:00Z", "2016-08-01T06:30:00Z"),
        "JP_10Y": ("2024-11-01T06:00:00Z", "2024-11-05T06:00:00Z"),
    }
    for asset, stamps in checks.items():
        check("clock_" + asset, sum(t in rows[asset] for t in stamps), len(stamps),
              " and ".join(stamps))
    for cc, when in BREAKS.items():
        obs = rows[cc + "_POLICY"]
        cur = when.isoformat() + "T21:00:00Z"
        prev = max(t for t in obs if t < cur)
        check("cycle_" + cc, obs[cur]["cycle_value"], obs[prev]["cycle_value"],
              f"Preserve the prior linked level across the {when} instrument change")
    gap = sum("2013-04-04" <= t[:10] <= "2016-09-20" for t in rows["JP_POLICY"])
    check("boj_gap", gap, 0, "Leave the BIS no-target period blank")
    stale = sum((LAST - date.fromisoformat(max(rows[cc + "_POLICY"])[:10])).days > 14 for cc in COUNTRY)
    check("policy_age", stale, 0, "Historical policy paths older than the 14-day tolerance at cutoff")
    for asset, offset in (("NO_2Y", 4.0), ("NO_10Y", -0.8)):
        errors = 0
        for t, r in rows[asset].items():
            if t[:10] > NO_SWITCH.isoformat():
                diff = 100 * (float(r["linked_value"]) - float(r["value"]))
                errors += abs(diff - offset) > 1e-8
            else:
                errors += bool(r["linked_value"])
        check("splice_" + asset, errors, 0, f"Apply {offset:+.1f} bp to GBON observations after 30 June 2021")
    save_csv(cache.root.parent / "rates_checks.csv", out)
    if any(r["status"] == "FAIL" for r in out):
        raise ValueError("Rates input validation failed. See rates_checks.csv and rates/series.csv.")


def build(cache, destination):
    cache.prepare()
    curves = sovereign_parts(cache)
    policies = defaultdict(list)
    for r in policy_rows({k: cache.get(k) for k in POLICY_KEYS}, AS_OF):
        policies[r["asset"][:2]].append(r)
    data, meta, audit = [], [], []

    def add(asset, name, zone, clock, tenor, notes, provider, symbol, rows):
        dates = [r["obs_utc"] for r in rows]
        if dates and (dates != sorted(set(dates)) or dates[-1] > CUTOFF):
            raise ValueError("Duplicate or late observations for " + asset)
        for r in rows:
            r["value"] = format(r["value"], ".12g")
            r.setdefault("linked_value", "")
            if r["cycle_value"] != "":
                r["cycle_value"] = format(r["cycle_value"], ".12g")
        sources = " | ".join(dict.fromkeys(r["source"] for r in rows))
        coverage = dict(first_utc=dates[0] if dates else "", last_utc=dates[-1] if dates else "",
                        n=len(rows))
        meta.append(dict(asset=asset, name=name, unit="percent", source=sources, timezone=zone,
                         clock=clock, tenor=tenor, notes=notes, provider=provider, symbol=symbol,
                         **coverage))
        audit.append(dict(asset=asset, tenor=tenor, **coverage, sha256=normalized_hash(rows)))
        data.extend(rows)

    for cc in sorted(COUNTRY):
        provider, symbol, notes = policy_info(cc)
        add(cc + "_POLICY", POLICY_NAMES[cc], "UTC", "21:00", "", notes, provider, symbol, policies[cc])
        front, zone, clock, provider, sym, notes = YIELDS[cc]
        for t in (front, 10):
            asset = cc + ("_10Y" if t == 10 else "_2Y")
            name = f"{COUNTRY[cc]} {t}Y government yield"
            if (cc, t) not in curves:
                add(asset, name, "", "", "", "No daily sovereign history verified.", "", "", [])
                continue
            parts = curves[cc, t]
            values = extend(parts)
            note = notes
            if cc == "NO":
                # Chain the day-to-day changes. Both reference yields are
                # known at the final old-curve mark. Keep nominal levels too.
                offset = round(parts["nohist"][NO_SWITCH] - parts["no"][NO_SWITCH], 8)
                note += (" 621 overlap dates. Use 30 Jun 2021 alone to link curves."
                         f" Subsequent linked_value adjustment {offset * 100:+.1f} bp to raw GBON.")
            rows = []
            for d, (value, key) in values.items():
                local = "15:00" if cc == "KR" and d < date(2016, 8, 1) else clock
                stamp = iso(datetime.combine(d, time.fromisoformat(local), ZoneInfo(zone)))
                link = format(value + offset, ".12g") if cc == "NO" and d > NO_SWITCH else ""
                rows.append(dict(asset=asset, obs_utc=stamp, value=value, source=URL[key],
                                 cycle_value="", linked_value=link))
            ticker = sym.format(t=t)
            if cc == "KR":
                ticker += ":D:" + ("010200000" if t == 3 else "010210000")
            if cc == "ID":
                ticker = "IBPA Yield 2" if t == 2 else "SUN y10"
            add(asset, name, zone, clock, f"{t}Y", note, provider, ticker, rows)
    if len({r["asset"] for r in meta}) != 3 * len(COUNTRY):
        raise ValueError("Incomplete rates metadata")
    audit.sort(key=lambda r: r["asset"])
    save_csv(cache.root / "series.csv", audit)
    validate(cache, data, audit)
    save_csv(destination, sorted(data, key=lambda r: (r["asset"], r["obs_utc"])))
    save_csv(destination.with_name(destination.stem + "_meta.csv"),
             sorted(meta, key=lambda r: r["asset"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    build(Cache(args.cache, args.offline), args.out)


if __name__ == "__main__":
    main()
