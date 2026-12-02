"""Download free USD bilateral spot reference rates. Date labels refer to observations."""
from __future__ import annotations

import argparse
import csv
import html
import http.cookiejar
import io
import math
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

START = "2003-01-01"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
BOARD = "https://www.federalreserve.gov/releases/h10/current/"
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
IMF = "https://www.imf.org/external/np/fin/data/rms_sdrv.aspx"
BOE = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"
BOE_METHOD = "https://www.bankofengland.co.uk/markets/market-notices/2016/exchange-rate-information-for-calculation-of-the-sdr-november-2016"
H10 = {
    "EURUSD": ("DEXUSEU", "EMU MEMBERS"), "GBPUSD": ("DEXUSUK", "UNITED KINGDOM"),
    "AUDUSD": ("DEXUSAL", "AUSTRALIA"), "NZDUSD": ("DEXUSNZ", "NEW ZEALAND"),
    "USDJPY": ("DEXJPUS", "JAPAN"), "USDCAD": ("DEXCAUS", "CANADA"),
    "USDCHF": ("DEXSZUS", "SWITZERLAND"), "USDSEK": ("DEXSDUS", "SWEDEN"),
    "USDNOK": ("DEXNOUS", "NORWAY"), "USDMXN": ("DEXMXUS", "MEXICO"),
    "USDBRL": ("DEXBZUS", "BRAZIL"), "USDZAR": ("DEXSFUS", "SOUTH AFRICA"),
    "USDSGD": ("DEXSIUS", "SINGAPORE"), "USDTHB": ("DEXTHUS", "THAILAND"),
    "USDINR": ("DEXINUS", "INDIA"), "USDKRW": ("DEXKOUS", "SOUTH KOREA"),
    "USDTWD": ("DEXTAUS", "TAIWAN"), "USDCNY": ("DEXCHUS", "CHINA, P.R."),
}
HISTORY_CODES = {
    "EURUSD": "eu", "GBPUSD": "uk", "AUDUSD": "al", "NZDUSD": "nz",
    "USDJPY": "ja", "USDCAD": "ca", "USDCHF": "sz", "USDSEK": "sd",
    "USDNOK": "no", "USDMXN": "mx", "USDBRL": "bz", "USDZAR": "sf",
    "USDSGD": "si", "USDTHB": "th", "USDINR": "in", "USDKRW": "ko",
    "USDTWD": "ta", "USDCNY": "ch",
}
ECB_CODES = ("IDR", "TRY", "HUF")
META = ["symbol", "name", "asset_class", "unit", "provider", "ticker", "url",
        "fix_time", "timezone", "notes", "first_date", "last_date", "rows", "status"]


def request(url, data=None, opener=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Referer": url})
    agent = opener or urllib.request.build_opener()
    for attempt in range(2):
        try:
            with agent.open(req, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            if attempt or err.code not in {408, 429, 500, 502, 503, 504}:
                raise
        except (TimeoutError, urllib.error.URLError):
            if attempt:
                raise
        time.sleep(1)


def weekly_board():
    page = request(BOARD).decode()
    stamp = re.search(r"Release Date:\s*([A-Za-z]+ \d+, \d{4})", page)
    release = datetime.strptime(stamp[1], "%B %d, %Y").date()
    header = re.search(r'COUNTRY</th>(.*?)</thead>', page, re.S)[1]
    months = dict(Jan=1, Feb=2, Mar=3, Apr=4, May=5, Jun=6,
                  Jul=7, Aug=8, Sep=9, Oct=10, Nov=11, Dec=12)
    days = []
    for month, day in re.findall(r'>\s*([A-Za-z]+)\.?\s+(\d+)\s*</th>', header):
        month_number = months[month[:3].title()]
        days.append(date(release.year - (month_number > release.month), month_number, int(day)))
    if len(days) != 5:
        raise ValueError("H.10 weekly header does not have five dates")
    rates = {}
    for country, cells in re.findall(r'<th id="r1" headers="a1">([^<]*)</th>(.*?)</tr>', page, re.S):
        values = re.findall(r'<td[^>]*>\s*([^<]*?)\s*</td>', cells)[1:]
        if len(values) == len(days):
            rates[country.strip().lstrip("*").strip()] = {
                d.isoformat(): float(value) for d, value in zip(days, values) if value not in ("ND", "")
            }
    return rates


def catalog(symbol, provider, ticker, url, fix, timezone, notes):
    return dict(symbol=symbol, name=symbol[:3]+"/"+symbol[3:], asset_class="FX", unit="%",
                provider=provider, ticker=ticker, url=url, fix_time=fix, timezone=timezone, notes=notes)


def h10_archive(symbol):
    url = f"https://www.federalreserve.gov/releases/h10/hist/dat00_{HISTORY_CODES[symbol]}.htm"
    page = request(url).decode()
    records = re.findall(r'<th id="r1" headers="a1">\s*(\d{1,2}-[A-Z]{3}-\d{2})\s*</th>\s*'
                         r'<td[^>]*>\s*([\d.]+)\s*</td>', page)
    quotes = {datetime.strptime(d, "%d-%b-%y").date().isoformat():float(value) for d, value in records}
    if len(quotes) < 500:
        raise ValueError(symbol + ": Board historical source no longer matches the expected schema")
    return url, quotes


def h10_one(item, weekly):
    symbol, (ticker, country) = item
    url = FRED + ticker
    source = catalog(symbol, "Federal Reserve H.10 (FRED and Board)", ticker, url,
                     "12:00", "America/New_York",
                     "NY noon buying rate; weekly publication. Board supplies latest release: " + BOARD)
    try:
        if weekly is None:
            raise ValueError("H.10 weekly release unavailable")
        tab = csv.DictReader(io.StringIO(request(url + "&cosd=" + START).decode("utf-8-sig")))
        quotes = {}
        for r in tab:
            d = r.get("observation_date", r.get("DATE"))
            if r[ticker] not in ("", "."):
                quotes[d] = float(r[ticker])
        newest = weekly[country]
        if newest and date.fromisoformat(min(newest)) - date.fromisoformat(max(quotes)) > timedelta(days=7):
            raise ValueError("Gap between FRED and Board releases")
        quotes.update(newest)
    except (OSError, ValueError, KeyError) as err:
        # The Board's canonical full archive has the same quote and the same cut.
        archive_url, quotes = h10_archive(symbol)
        source.update(provider="Federal Reserve Board H.10", url=archive_url,
                      notes=f"NY noon buying rate. Board historical archive used after {type(err).__name__}.")
    return source, quotes


def ecb_quotes():
    with zipfile.ZipFile(io.BytesIO(request(ECB))) as z:
        tab = csv.DictReader(io.StringIO(z.read("eurofxref-hist.csv").decode("utf-8-sig")))
        quotes = {ccy: {} for ccy in ECB_CODES}
        for row in tab:
            for ccy in ECB_CODES:
                if row["Date"] >= START and row[ccy] not in ("", "N/A") and row["USD"] not in ("", "N/A"):
                    quotes[ccy][row["Date"]] = float(row[ccy]) / float(row["USD"])
    return [(catalog("USD"+ccy, "ECB reference rates", ccy + "/USD", ECB,
                     "around 14:10 (concertation)", "Europe/Frankfurt",
                     "Units of local currency per EUR divided by USD per EUR. ECB publishes around 16:00."),
             observations) for ccy, observations in quotes.items()]


def offshore(asof):
    # A London-day filter removes exceptional IMF back-up fixings on UK-only holidays.
    day_url = BOE + urllib.parse.urlencode(dict(
        [("csv.x", "yes"), ("Datefrom", "01/Oct/2016"), ("Dateto", asof.strftime("%d/%b/%Y")),
         ("SeriesCodes", "XUDLUSS"), ("CSVF", "TN"), ("UsingCodes", "Y"), ("VPD", "Y"), ("VFD", "N")]))
    calendar = set()
    for row in csv.DictReader(io.StringIO(request(day_url).decode("utf-8-sig"))):
        if row["XUDLUSS"] not in ("", ".", "N/A"):
            calendar.add(datetime.strptime(row["DATE"], "%d %b %Y").date().isoformat())
    if len(calendar) < 250:
        raise ValueError("BoE London-date input missing or too short")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    page = request(IMF, opener=opener).decode()
    form = {html.unescape(k): html.unescape(v) for k,v in
            re.findall(r'<input type="hidden" name="([^"]+)"[^>]*?value="([^"]*)"', page)}
    for key, choices in re.findall(r'<select name="(ddl\w+)"[^>]*>(.*?)</select>', page, re.S):
        chosen = re.search(r'<option selected="selected" value="([^"]+)"', choices)
        if chosen:
            form[key] = chosen[1]
    form.update(__EVENTTARGET="lbnTSV", __EVENTARGUMENT="")
    raw = request(IMF, data=urllib.parse.urlencode(form).encode(), opener=opener).decode("cp1252")
    if "as provided to the IMF by the Bank of England" not in raw:
        raise ValueError("SDR export lacks expected methodology")
    quotes = {}
    for row in csv.reader(io.StringIO(raw), delimiter="\t"):
        if len(row) >= 5 and row[1].strip() == "Chinese yuan":
            d = datetime.strptime(row[0], "%d-%b-%Y").date().isoformat()
            if d not in calendar:
                continue
            value = float(row[3])
            if abs(float(row[2]) / value - float(row[4])) > .0000012:
                raise ValueError("SDR quote direction check failed on "+d)
            quotes[d] = value
    meta = catalog("USDCNH", "BoE via IMF SDR", "SDR basket: Chinese yuan", IMF, "12:00", "Europe/London",
                   "Offshore CNH per USD. London observation days only. Exceptional backup supplier not tagged by IMF. "
                   + BOE_METHOD)
    return meta, quotes


def write_table(path, columns, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, newline="") as out:
        w = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    os.replace(out.name, path)


def run(out, sources, asof):
    # Resolve and validate the complete acquisition before replacing prior files.
    with ThreadPoolExecutor(max_workers=8) as pool:
        ecb_future = pool.submit(ecb_quotes)
        cnh_future = pool.submit(offshore, asof)
        try:
            weekly = weekly_board()
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            weekly = None
        reports = list(pool.map(lambda item: h10_one(item, weekly), H10.items()))
        reports.extend(ecb_future.result())
        reports.append(cnh_future.result())
    ready = []
    for meta, quotes in reports:
        rows = [dict(date=d, close=v) for d,v in sorted(quotes.items()) if START <= d <= asof.isoformat()]
        if len(rows) < 250 or any(not math.isfinite(r["close"]) or r["close"] <= 0 for r in rows):
            raise ValueError("Insufficient or invalid FX history: "+meta["symbol"])
        meta.update(first_date=rows[0]["date"], last_date=rows[-1]["date"], rows=len(rows), status="OK")
        ready.append((meta, rows))
    for meta, rows in ready:
        write_table(out / (meta["symbol"] + ".csv"), ["date", "close"], rows)
    write_table(sources, META, [meta for meta, _ in sorted(ready, key=lambda pair: pair[0]["symbol"])])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--sources", required=True, type=Path)
    ap.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Singapore")).date()-timedelta(days=1))
    args = ap.parse_args()
    run(args.out, args.sources, args.as_of)
