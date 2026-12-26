#!/usr/bin/env python3
"""Independent C29 replication. Read public snapshots and event CSVs only, emit aggregates."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
import xml.etree.ElementTree as ET
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import xlrd

START, CUT, END = date(2000, 1, 1), date(2019, 1, 1), date(2026, 12, 24)
H10 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip"
UST = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
       "daily-treasury-rate-archives/par-yield-curve-rates-{}.csv")
WTI = "https://www.eia.gov/dnav/pet/xls/PET_PRI_FUT_S1_D.xls"
CCY = ("EUR", "JPY", "GBP", "CHF", "AUD", "NZD", "CAD", "SEK", "NOK")
USD_QUOTE = {"EUR", "GBP", "AUD", "NZD"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def events(path, name):
    with (path / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            row["date"] = date.fromisoformat(row["date"])
            yield row


def raw(root, url, manifest):
    """Read the payload only after checking the URL sidecar and content hash."""
    p = root / "source/raw" / urlsplit(url).hostname / sha(url.encode())
    meta = json.loads(p.with_suffix(".json").read_bytes())
    data = p.read_bytes()
    require(meta["url"] == url and sha(data) == meta["sha256"], f"snapshot changed: {url}")
    manifest[url] = meta["sha256"]
    return data


def tsmc(root, sources):
    recap, notice, schedule, holdings = (
        (root / "dividends" / path).read_bytes()
        for path in ("edgar-tsmc.html", "docs/twnews/tws/events.json",
                     "raw_dividend_schedule.csv", "qfi/2026-12-16.json")
    )
    announcement = " ".join(recap.decode().split())
    m = re.search(
        r"TSMC Board of Directors Approved NT\$([0-9.]+) Cash Dividend for the Second Quarter "
        r"of 2026 and Set (.+?) as Ex-Dividend Date, (.+?) as the Record Date and (.+?) "
        r"as the Distribution Date \((\d{4}/\d{2}/\d{2})\)", announcement)
    require(m is not None, "missing issuer distribution terms")
    ex, record, pay = (datetime.strptime(v, "%B %d, %Y").date() for v in m.groups()[1:4])
    board = datetime.strptime(m[5], "%Y/%m/%d").date()
    amendment, = [r for r in json.loads(notice)["events"]
                  if r["stock_id"] == "2330" and r["source"] == "TWSE"
                  and "115年第二季每股現金股利金額" in r["title"]]
    before, after = re.findall(r"現金股利新台幣([\d,]+)元，每股配發新台幣([\d.]+)元", amendment["description"])
    require(before[0] == after[0] and Decimal(before[1]) == Decimal(m[1]), "gross or initial DPS changed")
    gross, dps = int(after[0].replace(",", "")), Decimal(after[1])
    terms, = [r for r in csv.DictReader(io.StringIO(schedule.decode("utf-8-sig")))
              if r["stock_code"] == "2330" and r["現金_股利_發放日"] == str(pay)]
    require(terms["除息_交易日"] == str(ex) and Decimal(terms["現金股利_合計"]) == dps, "schedule mismatch")
    twse = json.loads(holdings)
    require(twse["stat"] == "OK" and twse["date"] == record.strftime("%Y%m%d"), "wrong holdings day")
    shares, = [dict(zip(twse["fields"], line)) for line in twse["data"] if line[0] == "2330"]
    issued, foreign = (int(shares[k].replace(",", "")) for k in ("發行股數", "全體外資及陸資持有股數"))
    fraction = Decimal(foreign) / issued
    # Compare the independently established terms against the row only after extraction.
    source, = [r for r in events(sources, "dividends") if r["event_id"] == "div_twd_2330_20270107"]
    require((pay, str(board), str(record), str(gross)) ==
            (source["date"], source["known_date"], source["metric_known"], source["amount"]),
            "event terms differ from issuer records")
    stored_frac = Decimal(source["foreign_share"])
    require(fraction.quantize(stored_frac) == stored_frac, "ownership mismatch")
    return dict(board=board, ex=ex, record=record, pay=pay, revised=amendment["fact_date"],
                published_roc=amendment["published_date"], gross_TWD=gross, revised_dps_TWD=dps,
                issued_shares=issued, foreign_shares=foreign, fraction=fraction,
                foreign_TWD=Decimal(gross)*foreign/issued, dps_check_TWD=dps*foreign,
                csv_precision_TWD=gross*stored_frac,
                evidence=dict(zip(source["source"].split("|"), map(sha, [recap, notice, schedule, holdings]), strict=True)))


def summarize(moves):
    """Key each observation by (entry date, exit date) after collapsing same-day events."""
    def stats(values):
        n = len(values)
        wins = sum(x > 0 for x in values)
        require(n > 0, "empty return sample")
        return dict(dates=n, mean_bp=math.fsum(values)/n, wins=wins, ties=values.count(0), hit=wins/n)

    return dict(all_dates=stats(list(moves.values())),
                pre_2019=stats([m for (a, b), m in moves.items() if a < CUT and b < CUT]),
                since_2019=stats([m for (a, b), m in moves.items() if a >= CUT and b >= CUT]),
                straddles=sum(a < CUT <= b for a, b in moves),
                first=min(b for _, b in moves), last=max(b for _, b in moves))


def eligible(grid, changes, i):
    # Event and 21 immediately preceding moves must exist on this exact grid.
    return i >= 21 and all(d in changes for d in grid[i-21:i+1])


def event_sample(rows, grid, changes):
    moves, diagnostics = {}, Counter()
    for r in rows:
        d = r["date"]
        diagnostics["rows"] += 1
        if r["knowledge"] not in {"by", "rule", "exact"}:
            diagnostics["knowledge_excluded"] += 1
            continue
        i = bisect_left(grid, d)
        if i == 0 or i == len(grid) or (grid[i]-d).days > 7:
            diagnostics["outside_grid"] += 1
            continue
        start, finish = grid[i-1], grid[i]
        if r["knowledge"] != "rule" and (not r["known_date"] or date.fromisoformat(r["known_date"]) >= start):
            diagnostics["late_or_missing"] += 1
            continue
        if not eligible(grid, changes, i):
            diagnostics["insufficient_moves"] += 1
            continue
        diagnostics["eligible_rows"] += 1
        diagnostics["mapped_forward_rows"] += finish != d
        moves[start, finish] = changes[finish]
    return dict(inputs=dict(diagnostics), grid_dates=len(grid), grid_last=grid[-1],
                **summarize(moves))


def twd(root, sources, manifest):
    calendar, values = set(), {}
    with ZipFile(io.BytesIO(raw(root, H10, manifest))) as z, z.open("H10_data.xml") as f:
        for _, elem in ET.iterparse(f):
            code = elem.get("SERIES_NAME")
            if not code:
                continue
            if code.startswith(("RXI_N.B.", "RXI$US_N.B.")):
                for obs in elem:
                    if obs.get("OBS_STATUS") != "A":
                        continue
                    day = date.fromisoformat(obs.get("TIME_PERIOD"))
                    if START <= day <= END:
                        calendar.add(day)
                        if code == "RXI_N.B.TA":
                            values[day] = float(obs.get("OBS_VALUE"))
            elem.clear()
    grid = sorted(calendar)
    moves = {b: 10000 * math.log(values[b]/values[a]) for a, b in zip(grid, grid[1:])
             if a in values and b in values}
    rows = [r for r in events(sources, "dividends") if START <= r["date"] <= END and
            (r["ccy"], r["kind"], r["sign"]) == ("TWD", "dividend", "-1")]
    return dict(twd_observations=len(values), **event_sample(rows, grid, moves))


def us10y(root, sources, manifest):
    yields = {}
    for vintage in ["1990-2023", 2024, 2025, 2026]:
        lines = csv.reader(io.StringIO(raw(root, UST.format(vintage), manifest).decode("utf-8-sig")))
        fields = [s.lower() for s in next(lines)]
        for line in lines:
            d = datetime.strptime(line[fields.index("date")], "%m/%d/%Y").date()
            value = line[fields.index("10 yr")]
            if START <= d <= END and re.fullmatch(r"-?\d+(\.\d+)?", value):
                require(d not in yields, "duplicate yield")
                yields[d] = Decimal(value) * 100
    grid = sorted(yields)
    moves = {b: float(yields[a] - yields[b]) for a, b in zip(grid, grid[1:])}
    rows = [r for r in events(sources, "bonds") if START <= r["date"] <= END and
            (r["kind"], r["market"]) == ("index_extension", "US10Y")]
    return event_sample(rows, grid, moves)


def wti(root, sources, manifest):
    rows, expiry = [], []
    for r in events(sources, "commodities"):
        if r["market"] != "WTI" or not START <= r["date"] <= END:
            continue
        if r["kind"] == "futures_expiry":
            expiry.append(r["date"])
        if r["kind"] == "gsci_roll" and r["sign"] == "-1" and float(r["leg"]) == 1:
            rows.append(r)
    expiry.sort()
    book = xlrd.open_workbook(file_contents=raw(root, WTI, manifest), on_demand=True)
    sheet = book.sheet_by_name("Data 1")
    require(sheet.row_values(1, 1, 4) == ["RCLC1", "RCLC2", "RCLC3"], "unexpected curve fields")
    quotes = {}
    for i in range(3, sheet.nrows):
        day = xlrd.xldate_as_datetime(sheet.cell_value(i, 0), book.datemode).date()
        if START <= day <= END and sheet.cell_type(i, 1) == xlrd.XL_CELL_NUMBER:
            quotes[day] = sheet.row_values(i, 1, 4)
    grid = sorted(quotes)
    cents, ieee = {}, {}
    for a, b in zip(grid, grid[1:]):
        # Use the same pair of contracts on both sides of the change across expiry.
        shift = bisect_left(expiry, b) - bisect_left(expiry, a)
        require(shift in (0, 1), "unexpected expiry gap")
        prices = quotes[a][shift:shift+2] + quotes[b][:2]
        if not all(isinstance(x, float) for x in prices) or prices[0] == 0:
            continue
        f, g, x, y = prices
        ieee[b] = 10000 * ((f-g)-(x-y)) / abs(f)
        require(all(abs(p*100-round(p*100)) < 1e-8 for p in prices), "fractional-cent quote")
        f, g, x, y = [round(p*100) for p in prices]
        cents[b] = 10000 * ((f-g)-(x-y)) / abs(f)
    out = event_sample(rows, grid, cents)
    check = event_sample(rows, grid, ieee)
    out["raw_double_wins"] = {key: check[key]["wins"] for key in ("all_dates", "pre_2019", "since_2019")}
    out["expiry_rows"] = len(expiry)
    out["scheduled_through_last_grid_day"] = sum(r["date"] <= grid[-1] for r in rows)
    return out


def london_grid():
    closed = {date(2016, 12, 26), date(2017, 1, 2), date(2022, 12, 26)}
    days = [START + timedelta(days=n) for n in range((END - START).days + 1)]
    return [d for d in days if d.weekday() < 5 and (d.month, d.day) not in {(1, 1), (12, 25)}
            and d not in closed]


def london_bars(root, grid, *, positive_volume=False):
    london = ZoneInfo("Europe/London")
    bar_starts = {int(datetime(d.year, d.month, d.day, 15, tzinfo=london).timestamp())*1000: d
                  for d in grid}
    pairs = {(f"{c}/USD" if c in USD_QUOTE else f"USD/{c}"): c for c in CCY}
    manifests, returns = {}, defaultdict(dict)
    for p in sorted((root / "source/raw/freeserv.dukascopy.com").glob("*.json")):
        url = json.loads(p.read_bytes())["url"]
        query = dict((k, v[0]) for k, v in parse_qs(urlsplit(url).query).items())
        if (query.get("offer_side"), query.get("interval"), query.get("limit")) != ("BID", "1HOUR", "30000"):
            continue
        currency = pairs.get(query["instrument"])
        if currency is None:
            continue
        data = raw(root, url, manifests).strip()
        payload = data[data.index(b"(")+1:data.rindex(b")")]
        for timestamp, o, h, l, c, volume in json.loads(payload):
            d = bar_starts.get(timestamp)
            if d is None or not (o > 0 and c > 0 and h > l):
                continue
            if positive_volume and not (volume is not None and volume > 0):
                continue
            move = (10000 if currency in USD_QUOTE else -10000) * math.log(c/o)
            require(d not in returns[currency] or returns[currency][d] == move, "conflicting hourly bars")
            returns[currency][d] = move
    require(set(returns) == set(CCY), "incomplete currency universe")
    manifest_bytes = "".join(f"{u}\t{h}\n" for u, h in sorted(manifests.items())).encode()
    return returns, dict(pages=len(manifests), url_hash_pairs_sha256=sha(manifest_bytes),
                         valid_bars={k: len(v) for k, v in sorted(returns.items())})


def spx(root, manifest, url):
    path = root / "yahoo" / str(END) / "%5EGSPC-1d.json.gz"
    data = gzip.decompress(path.read_bytes())
    manifest[url] = sha(data)
    result, = json.loads(data)["chart"]["result"]
    require(result["meta"]["symbol"] == "^GSPC", "unexpected index")
    tz = ZoneInfo(result["meta"]["exchangeTimezoneName"])
    levels = {}
    for stamp, price in zip(result["timestamp"], result["indicators"]["quote"][0]["close"], strict=True):
        d = datetime.fromtimestamp(stamp, tz).date()
        if START <= d <= END and price is not None and price > 0:
            require(d not in levels, "duplicate equity close")
            levels[d] = price
    return levels


def hedge(root, sources, manifest, *, positive_volume=False):
    rows = [r for r in events(sources, "calendar") if r["kind"] == "hedge_month" and
            r["ccy"] in CCY and START <= r["date"] <= END and r["date"].month % 3]
    url, = {url for row in rows for url in row["source"].split("|") if "finance.yahoo.com" in url}
    levels = spx(root, manifest, url)
    sp_days = sorted(levels)
    grid = london_grid()
    fx, summary = london_bars(root, grid, positive_volume=positive_volume)
    counts = Counter()
    by_day = defaultdict(dict)
    for r in rows:
        d, ccy = r["date"], r["ccy"]
        counts["rows"] += 1
        i = bisect_left(grid, d)
        require(i < len(grid) and grid[i] == d, "non-FX session month end")
        if not eligible(grid, fx[ccy], i):
            counts["insufficient_bars"] += 1
            continue
        first, available = d.replace(day=1), grid[i-1]
        j, k = bisect_left(sp_days, first)-1, bisect_right(sp_days, available)-1
        if (j < 0 or k <= j or (first-sp_days[j]).days > 6 or (d-sp_days[k]).days > 5
                or levels[sp_days[k]] == levels[sp_days[j]]):
            counts["no_signal"] += 1
            continue
        signal = 1 if levels[sp_days[k]] > levels[sp_days[j]] else -1
        require(ccy not in by_day[d], "duplicate currency day")
        by_day[d][ccy] = signal * fx[ccy][d]
        counts["eligible_rows"] += 1
    moves = {(d, d): math.fsum(v.values())/len(v) for d, v in by_day.items()}
    return dict(inputs=dict(counts), grid_dates=len(grid), spx_observations=len(levels),
                currencies_per_day=dict(Counter(map(len, by_day.values()))), dukascopy=summary,
                **summarize(moves))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="local public download cache")
    parser.add_argument("--sources", type=Path, default=Path(__file__).resolve().parents[1] / "sources")
    args = parser.parse_args()
    raw_files = {}
    source_files = {name: sha((args.sources / name).read_bytes()) for name in
                    ("dividends.csv", "bonds.csv", "commodities.csv", "calendar.csv")}
    output = {"tsmc": tsmc(args.root, args.sources)}
    for calc in (twd, us10y, wti, hedge):
        output[calc.__name__] = calc(args.root, args.sources, raw_files)
    # Keep the original blind statistic intact and rerun with this extra filter.
    output["hedge_positive_volume"] = hedge(args.root, args.sources, raw_files, positive_volume=True)
    output.update(events_sha256=source_files, raw_sha256=raw_files)
    print(json.dumps(output, default=str, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
