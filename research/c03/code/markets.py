"""C03 daily closes and fixes. Prices and downloaded responses stay in the external cache."""
from __future__ import annotations

import argparse
import csv
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path
import re
from time import sleep
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

import exchange_calendars as xc
import requests

from c03io import iso, now, require, write
from design import CUTOFF, ROOT

FIRST = date(2010, 1, 1)
AS_OF = datetime.fromisoformat(CUTOFF)
LAST = AS_OF.date()
NY = "America/New_York"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
FED = "https://www.federalreserve.gov/releases/h10/hist/dat00_{}.htm"
ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+PHP.EUR.SP00.A"
       f"?startPeriod={FIRST}&endPeriod={LAST}&format=csvdata")
EIA = "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls"
GIT = "https://raw.githubusercontent.com/"
TV = GIT + "dhruvan246/stocks-dashboard/5dbc16d09aa67255539e2f5eff2baf3cc29b982b/docs/world/"
PREFIX = (GIT + "MartinRovang/UniversityPhysics/14a140aac32397ae4b412e276488a83b730cc7b5/"
          "Tidsrekker/%C3%98velser/%C3%98velse%204/osebx.csv")
CNBC = (GIT + "AsiaDecoded/Asia-vitals/0e8a486c8e79bf9342083df8d334152c120697b0/"
        "data/asia/eq/asia_eq_daily.csv")
PINS = {
    "asia_eq.csv": "a2b3aaa081b188d741dd90b6a181be96bc31c60448a12bd21eda3a556fca51ac",
    "PSEI.json": "4ff26104de6baed5cb12809970f39b919a91f46c24e534b3853dd3fe6acfc1a1",
    "SET.json": "6b07fb64c2b25ea4c9a024e76d201fee9a0b8b515a60fb7ca5ad63147374dd77",
    "osebx.csv": "1c1b05c4456257f1f295acdf7702f0e23a9b70f7eb3cbabf84892ebf60f9eee5",
}

# Board page identifiers, native currency, FRED mnemonic, published direction.
H10 = {
    "EA": ("eu", "EUR", "DEXUSEU", True), "GB": ("uk", "GBP", "DEXUSUK", True),
    "AU": ("al", "AUD", "DEXUSAL", True), "NZ": ("nz", "NZD", "DEXUSNZ", True),
    "JP": ("ja", "JPY", "DEXJPUS", False), "CA": ("ca", "CAD", "DEXCAUS", False),
    "CH": ("sz", "CHF", "DEXSZUS", False), "NO": ("no", "NOK", "DEXNOUS", False),
    "SE": ("sd", "SEK", "DEXSDUS", False), "IN": ("in", "INR", "DEXINUS", False),
    "KR": ("ko", "KRW", "DEXKOUS", False), "TH": ("th", "THB", "DEXTHUS", False),
    "TW": ("ta", "TWD", "DEXTAUS", False), "CN": ("ch", "CNY", "DEXCHUS", False),
}

# Calendar close is the observation proxy. The calendar also handles special
# sessions, early closes and clock changes, including Tokyo and Seoul.
INDICES = {
    "US": ("S&P 500", "^GSPC", "XNYS", "16:00"),
    "EA": ("EURO STOXX 50", "^STOXX50E", "XETR", "17:30"),
    "GB": ("FTSE 100", "^FTSE", "XLON", "16:30"),
    "JP": ("Nikkei 225", "^N225", "XTKS", "15:30"),
    "AU": ("S&P/ASX 200", "^AXJO", "XASX", "16:00"),
    "NZ": ("S&P/NZX 50 gross", "^NZ50", "XNZE", "16:45"),
    "CA": ("S&P/TSX Composite", "^GSPTSE", "XTSE", "16:00"),
    "KR": ("KOSPI", "^KS11", "XKRX", "15:30"),
    "CN": ("Shanghai Composite", "000001.SS", "XSHG", "15:00"),
    "IN": ("Nifty 50", "^NSEI", "XBOM", "15:30"),
    "ID": ("IDX Composite", "^JKSE", "XIDX", "15:50"),
    "PH": ("PSEi", "PSEI", "XPHS", "15:30"),
    "TH": ("SET", "SET", "XBKK", "16:30"),
    "TW": ("TAIEX", "^TWII", "XTAI", "13:30"),
    "CH": ("Swiss Market Index", "^SSMI", "XSWX", "17:30"),
    "NO": ("Oslo Børs Benchmark gross", "OSEBX.OL", "XOSL", "16:20"),
    "SE": ("OMX Stockholm 30", "^OMX", "XSTO", "17:30"),
}


def stamp(day, zone, clock):
    return datetime.combine(day, time.fromisoformat(clock), ZoneInfo(zone)).astimezone(UTC)


def request(url, timeout):
    # Match the repository's standard daily chart client (hybrid/transport.py).
    headers = {"User-Agent": "Mozilla/5.0"} if url.startswith(YAHOO) else {}
    r = requests.get(url, timeout=timeout, allow_redirects=False, headers=headers)
    if r.status_code != 200:
        raise OSError(f"{urlsplit(url).hostname}: HTTP {r.status_code}")
    return r.content


class Cache:
    def __init__(self, folder, offline):
        self.folder = (folder / "markets").resolve()
        require(ROOT not in self.folder.parents and ROOT != self.folder, "Use an external market cache")
        self.offline = offline
        self.raw = self.folder / "responses"
        self.raw.mkdir(parents=True, exist_ok=True)
        self.sources = []

    def get(self, name, url):
        dst = self.raw / name
        info = dst.with_suffix(dst.suffix + ".meta")
        if not dst.exists() or not info.exists():
            if self.offline:
                raise FileNotFoundError(dst)
            if url.startswith(YAHOO):
                sleep(2.1)
            data = request(url, 90)
            meta = dict(file=name, url=url, retrieved_utc=now(),
                        sha256=sha256(data).hexdigest())
            dst.write_bytes(data)
            info.write_text(json.dumps(meta) + "\n", encoding="utf-8")
        else:
            meta = json.loads(info.read_text(encoding="utf-8"))
            data = dst.read_bytes()
        digest = sha256(data).hexdigest()
        if (meta["url"] != url or meta["file"] != name or meta["sha256"] != digest
                or PINS.get(name, digest) != digest):
            raise ValueError("Source or cache mismatch for " + name)
        self.sources.append(meta)
        return data


def chart_url(ticker, recent=False):
    if recent:
        period = "range=2y"
    else:
        start = int(stamp(FIRST - timedelta(days=2), "UTC", "00:00").timestamp())
        end = int(stamp(LAST + timedelta(days=1), "UTC", "00:00").timestamp())
        period = f"period1={start}&period2={end}"
    return YAHOO + quote(ticker, safe="") + "?" + period + "&interval=1d"


def add(series, day, value):
    v = float(value)
    if not isfinite(v) or v <= 0 or day in series:
        raise ValueError(f"Invalid or duplicate fix on {day}")
    series[day] = v


def chart(raw, ticker):
    result, = json.loads(raw)["chart"]["result"]
    meta = result["meta"]
    if meta["symbol"] != ticker or meta["instrumentType"] != "INDEX":
        raise ValueError("Wrong Yahoo instrument for " + ticker)
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    values = {}
    # The epoch identifies a session, not its close. Never take regularMarketPrice.
    for ts, close in zip(result["timestamp"], result["indicators"]["quote"][0]["close"], strict=True):
        if close is not None:
            add(values, datetime.fromtimestamp(ts, zone).date(), close)
    return values


@lru_cache(maxsize=24)
def sessions(calendar, start=FIRST, end=LAST):
    cal = xc.get_calendar(calendar, start=str(start), end=str(end))
    closes = {d.date(): t.to_pydatetime().astimezone(UTC) for d, t in cal.closes.items()}
    return str(cal.tz), closes


def vix_clock(as_of, start):
    if as_of.utcoffset() is None:
        raise ValueError("Need an offset-aware VIX cutoff")
    _, closes = sessions("XNYS", start, as_of.astimezone(UTC).date() + timedelta(days=5))
    return {d: t + timedelta(minutes=15) for d, t in closes.items()
            if t + timedelta(minutes=15) <= as_of}


def vix_values(raw, as_of, start):
    closes = vix_clock(as_of, start)
    values = chart(raw, "^VIX")
    return sorted((t, values[d]) for d, t in closes.items() if d in values)


def recent_vix(as_of: datetime, timeout: float = 15) -> list[tuple[datetime, float]]:
    """One daily request. Return only completed regular-session marks, in UTC."""
    begin = as_of.astimezone(UTC).date() - timedelta(days=750)
    data = vix_values(request(chart_url("^VIX", recent=True), timeout), as_of, begin)
    if not data:
        raise ValueError("No completed VIX session in daily feed")
    return data


def last_vix_close(as_of: datetime) -> datetime:
    """Latest expected regular close, allowing for exchange holidays and early closes."""
    begin = as_of.astimezone(UTC).date() - timedelta(days=750)
    return max(vix_clock(as_of, begin).values())


def fed(raw, direct):
    text = raw.decode("utf-8")
    unit = re.search(r'<span class="tableunit">\(Rates in ([^)]+)\)', text)[1]
    if not (unit.startswith("U.S. dollars per ") if direct else unit.endswith(" per U.S. dollar")):
        raise ValueError("Unexpected H.10 quote convention")
    rows = re.findall(r'<th id="r1" headers="a1">\s*(\d{1,2}-[A-Z]{3}-\d{2})\s*</th>\s*'
                      r'<td[^>]*>\s*([\d.]+)\s*</td>', text)
    out = {}
    for day, level in rows:
        d = datetime.strptime(day, "%d-%b-%y").date()
        if FIRST <= d <= LAST:
            add(out, d, float(level) if direct else 1.0 / float(level))
    return out


def ecb(raw):
    eur = {c: {} for c in ("USD", "IDR", "PHP")}
    for row in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
        c = row["CURRENCY"]
        if row["KEY"] != f"EXR.D.{c}.EUR.SP00.A":
            raise ValueError("Unexpected ECB series")
        if row["OBS_VALUE"]:
            add(eur[c], date.fromisoformat(row["TIME_PERIOD"]), row["OBS_VALUE"])
    return {
        c: {d: eur["USD"][d] / v for d, v in eur[c].items() if d in eur["USD"]}
        for c in ("IDR", "PHP")
    }


def brent(raw):
    import xlrd
    wb = xlrd.open_workbook(file_contents=raw)
    sheet = wb.sheet_by_name("Data 1")
    if sheet.cell_value(1, 1) != "RBRTE":
        raise ValueError("Unexpected EIA source key")
    out = {}
    for i in range(3, sheet.nrows):
        if sheet.cell_value(i, 1) not in ("", "."):
            d = xlrd.xldate_as_datetime(sheet.cell_value(i, 0), wb.datemode).date()
            add(out, d, sheet.cell_value(i, 1))
    return out


def tv(raw, ticker):
    obj = json.loads(raw)
    if obj["sv"] != 1 or obj["key"] != ticker:
        raise ValueError("Wrong TradingView archive instrument")
    d = date.fromisoformat(obj["d0"])
    out = {}
    for delta, close in zip([0, *obj["dd"]], obj["c"], strict=True):
        d += timedelta(days=delta)
        if close is not None:
            add(out, d, close / 100)
    return out


def oslo(raw, current):
    old = {}
    for row in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
        add(old, datetime.strptime(row["OSEBX"], "%d.%m.%y").date(), row["Last"])
    overlap = current.keys() & old.keys()
    matching = sum(abs(current[k] - old[k]) < 0.015 for k in overlap)
    if len(overlap) < 1000 or matching / len(overlap) < 0.99:
        raise ValueError("OSEBX prefix does not replicate overlapping closes")
    return {d: v for d, v in old.items() if d < min(current)}


def within(values):
    return {d: values[d] for d in sorted(values) if FIRST <= d <= LAST}


def cnbc(raw):
    tags = {"TH": "cnbc:.SETI", "PH": "cnbc:.PSI"}
    records = {k: {} for k in tags}
    for row in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
        cc = row["economy"]
        if cc in tags:
            if row["ticker"] != tags[cc]:
                raise ValueError("Wrong CNBC archive instrument")
            add(records[cc], date.fromisoformat(row["date"]), row["close"])
    return records


def indices(cache, cc, meta, tails):
    name, ticker, calendar, clock = INDICES[cc]
    zone, closes = sessions(calendar)
    source = "TradingView + CNBC archives" if cc in tails else "Yahoo Finance"
    notes = [calendar + " local cash close proxy including special sessions where known"]
    if cc in tails:
        url = TV + ticker + ".json"
        values = tv(cache.get(ticker + ".json", url), ticker)
    else:
        url = chart_url(ticker)
        values = chart(cache.get(cc + "_EQ.json", url), ticker)
    values = within(values)
    primary, final = min(values), max(values)
    urls = [url]
    if cc in tails:
        other = within(tails[cc])
        common = values.keys() & other.keys()
        matched = sum(abs(values[d] - other[d]) < 0.015 for d in common)
        if len(common) < 4000 or matched / len(common) < 0.99:
            raise ValueError("Poor replication in the CNBC archive for " + cc)
        values.update({d: x for d, x in other.items() if d > final})
        notes.append("CNBC archive after " + str(final))
        urls.append(CNBC)
    if cc == "NO":
        urls.append(PREFIX)
        values = within(oslo(cache.get("osebx.csv", PREFIX), values) | values)
        notes.append("OSEBX Last archive before " + str(primary))
    if cc == "JP":
        notes.append("15:00 through 2024-11-01")
    if cc == "KR":
        notes.append("15:00 before 2016-08-01 and late exam sessions per XKRX")
    if cc == "EA":
        notes.append("multi-venue, XETR is a clock proxy only")
    if cc == "IN":
        notes.append("XBOM is a clock proxy for NSE")
    out = []
    previous = None
    off_schedule = excluded = 0
    for day, x in values.items():
        t = closes.get(day)
        if t is None:
            # Multi-market indices can trade on one venue's holiday. Keep real
            # price changes, exclude repeated stale marks off the venue calendar.
            if x == previous:
                excluded += 1
                continue
            t = stamp(day, zone, clock)
            off_schedule += 1
        if t <= AS_OF:
            out.append((t, x, PREFIX if day < primary else CNBC if day > final else url))
        previous = x
    if off_schedule:
        notes.append(f"{off_schedule} changed dates outside calendar use normal hour")
    if excluded:
        notes.append(f"{excluded} unchanged non-session dates dropped")
    meta(cc + "_EQ", name, "index", " | ".join(urls),
         zone, clock, ". ".join(notes), source, ticker, out)


def build(cache, out):
    metadata, data = [], []
    # Fix publication lags to the last observed dates in the original capture.
    # Later backfills must not expand this study, even at the live source.
    ends = {"BRENT": "2026-12-08", "PH_EQ": "2026-12-10", "TH_EQ": "2026-12-09"}
    ends.update({cc + "_FX": "2026-12-11" for cc in H10})
    ends.update({cc + "_EQ": "2026-12-11" for cc in INDICES if cc not in ("US", "CA", "PH", "TH")})

    def meta(asset, name, unit, url, zone, clock, notes, provider, ticker, observations):
        finish = ends.get(asset, LAST.isoformat())
        rows = [dict(asset=asset, obs_utc=iso(t), value=format(value, ".12g"), source=src)
                for t, value, src in observations if t <= AS_OF and t.date().isoformat() <= finish]
        stamps = [r["obs_utc"] for r in rows]
        if (len(rows) < 3500 or stamps != sorted(set(stamps))
                or stamps[0][:4] != str(FIRST.year) or stamps[-1][:10] != finish):
            raise ValueError("Incomplete or unordered series " + asset)
        metadata.append(dict(asset=asset, name=name, unit=unit, source=url, timezone=zone,
                             clock=clock, tenor="", notes=notes, provider=provider, symbol=ticker,
                             first_utc=stamps[0], last_utc=stamps[-1], n=len(rows)))
        data.extend(rows)

    def fixed(asset, name, unit, url, zone, clock, notes, provider, ticker, values):
        meta(asset, name, unit, url, zone, clock, notes, provider, ticker,
             ((stamp(d, zone, clock), x, url) for d, x in within(values).items()))

    for cc, (code, ccy, fred_id, direct) in H10.items():
        url = FED.format(code)
        levels = fed(cache.get(code + ".htm", url), direct)
        fixed(cc + "_FX", ccy + " in USD", "USD_per_local", url, NY, "12:00",
              "Noon fix. " + ("Direct" if direct else "Reciprocal") + " of Board series",
              "Federal Reserve H.10", fred_id, levels)
    crosses = ecb(cache.get("ecb.csv", ECB))
    for cc, ccy in (("ID", "IDR"), ("PH", "PHP")):
        fixed(cc + "_FX", ccy + " in USD", "USD_per_local", ECB, "Europe/Berlin",
              "14:15", "Same-day USD/EUR divided by local/EUR at the ECB reference fixing",
              "ECB EXR", "USD+" + ccy, crosses[ccy])
    tails = cnbc(cache.get("asia_eq.csv", CNBC))
    for cc in INDICES:
        indices(cache, cc, meta, tails)
    url = chart_url("^VIX")
    vix = vix_values(cache.get("VIX.json", url), AS_OF, FIRST)
    meta("VIX", "Cboe VIX", "vol_pt", url, NY, "16:15",
         "XNYS cash close plus 15 minutes. Excludes holidays without a cash close",
         "Yahoo Finance", "^VIX", ((t, v, url) for t, v in vix))
    url = chart_url("DX-Y.NYB")
    fixed("DXY", "ICE US Dollar Index", "index", url, "UTC", "21:00",
          "Higher means USD stronger. Date-only fallback, no verified closing timestamp",
          "Yahoo Finance", "DX-Y.NYB", chart(cache.get("DXY.json", url), "DX-Y.NYB"))
    fixed("BRENT", "Europe Brent spot FOB", "USD_per_barrel", EIA, "UTC", "21:00",
          "Date-only fallback. European assessment may precede US afternoon releases",
          "EIA", "RBRTE", brent(cache.get("brent.xls", EIA)))
    if len({r["asset"] for r in metadata}) != 36:
        raise ValueError("Market universe changed")
    if not cache.offline:
        write(cache.folder / "sources.csv", cache.sources)
    write(out, sorted(data, key=lambda r: (r["asset"], r["obs_utc"])))
    write(out.with_name(out.stem + "_meta.csv"), sorted(metadata, key=lambda r: r["asset"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    build(Cache(args.cache, args.offline), args.out)
