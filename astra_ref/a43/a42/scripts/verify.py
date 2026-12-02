"""Independent, read-only audit of downloaded prices and published monitor statistics."""
from __future__ import annotations

import argparse
import bisect
import calendar
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import functools
import html
import http.cookiejar
import io
import json
import math
from pathlib import Path
import re
import statistics
import time
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen, build_opener, HTTPCookieProcessor
from urllib.parse import urlencode
import xml.etree.ElementTree as ET
import zipfile
from zoneinfo import ZoneInfo

FIELDS = ["check_id", "category", "symbol", "date", "expected", "actual", "abs_error",
          "status", "source", "detail"]
H10_CURRENCIES = set("AUD EUR NZD GBP ZAR BRL CAD CNY DKK HKD INR JPY MYR MXN NOK SGD KRW SEK CHF TWD THB".split())
SEED = 20261202


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def fetch(url, headers=None):
    for attempt in range(2):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
            with urlopen(req, timeout=18) as resp:
                return resp.read()
        except Exception:
            if attempt:
                raise
            time.sleep(.35)


def comparison(key, group, series, at, expected, actual, source, detail, tol=1e-7):
    err = abs(expected - actual)
    return dict(zip(FIELDS, [key, group, series, at, expected, actual, f"{err:.9g}",
                             "PASS" if err <= tol else "FAIL", source, detail]))


def failure(key, group, series, at, expected, source, error):
    return dict(zip(FIELDS, [key, group, series, at, expected, "", "", "FAIL", source,
                             str(error).strip()[:350]]))


def prior_month(day, months):
    shift = day.year * 12 + day.month - 1 - months
    year, idx = divmod(shift, 12)
    return date(year, idx + 1, min(day.day, calendar.monthrange(year, idx + 1)[1]))


def dates_prices(path):
    rows = records(path)
    points = {}
    for row in rows:
        t = date.fromisoformat(row["date"][:10])
        p = float(row["close"])
        if math.isfinite(p):
            points[t] = p
    return points


def fed_endpoint(rel):
    return f"https://www.federalreserve.gov/datadownload/Output.aspx?rel={rel}&filetype=zip"


def fed_prices(rel, requests_):
    """Read original Board SDMX release once; compare exact published observations."""
    url = fed_endpoint(rel)
    result = {}
    with zipfile.ZipFile(io.BytesIO(fetch(url))) as archive:
        with archive.open(f"{rel}_data.xml") as stream:
            for _, series in ET.iterparse(stream, events=("end",)):
                if not series.tag.endswith("}Series"):
                    continue
                attr = series.attrib
                if attr.get("FREQ") == "9" and not attr.get("SERIES_NAME", "").startswith(("V0.", "H0.")):
                    key = attr["CURRENCY"] if rel == "H10" else attr.get("MATURITY", "")
                    if rel == "H10" or attr.get("INSTRUMENT") == "TCMNOM":
                        for obs in series:
                            t, p = obs.get("TIME_PERIOD"), obs.get("OBS_VALUE")
                            if (key, t) in requests_ and p and obs.get("OBS_STATUS") == "A":
                                result[key, t] = float(p)
                series.clear()
    return result


def latest_board_quote(code, at):
    # DDP can lag the Board's HTML release. Recover only its explicitly dated observation.
    country = dict(AUD="AUSTRALIA",EUR="EMU MEMBERS",NZD="NEW ZEALAND",GBP="UNITED KINGDOM",
                   ZAR="SOUTH AFRICA",BRL="BRAZIL",CAD="CANADA",CNY="CHINA, P.R.",DKK="DENMARK",
                   HKD="HONG KONG",INR="INDIA",JPY="JAPAN",MYR="MALAYSIA",MXN="MEXICO",
                   NOK="NORWAY",SGD="SINGAPORE",KRW="SOUTH KOREA",SEK="SWEDEN",
                   CHF="SWITZERLAND",TWD="TAIWAN",THB="THAILAND")[code]
    link="https://www.federalreserve.gov/releases/h10/current/"
    page=fetch(link).decode()
    published=datetime.strptime(re.search(r"Release Date:\s*([A-Za-z]+ \d+, \d{4})",page)[1],"%B %d, %Y").date()
    row_pattern=r'<tr[^>]*>(.*?)</tr>'
    lines=[[re.sub(r"<[^>]+>","",x).strip().lstrip("*").strip() for x in
            re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',r,re.I|re.S)] for r in re.findall(row_pattern,page,re.I|re.S)]
    headers=next(r for r in lines if len(r)>2 and "COUNTRY" in r and "CURRENCY" in r)
    data=next(r for r in lines if r and r[0]==country)
    for cell,num in zip(headers[2:],data[2:]):
        month,day=cell.replace(".","").split()
        m=datetime.strptime(month[:3],"%b").month
        d=date(published.year-int(m>published.month),m,int(day))
        if str(d)==at and num != "ND":
            return float(num),link
    raise ValueError(f"No live Board H.10 daily observation for {code} {at}")


def live_kind(row):
    symbol = row["symbol"]
    url = row.get("url", "")
    label = row.get("provider", "").lower()
    code = (row.get("provider_symbol") or row.get("ticker") or "").strip()
    if "calculated" in label:
        return None
    if "eia.gov" in url and url.lower().endswith(".xls"):
        return "EIA",code,url
    if "mof.go.jp" in url and symbol == "JP10Y":
        return "MOF","10Y",url
    if "imf.org" in url and symbol == "USDCNH":
        return "IMF", symbol, url
    if "eurofxref-hist" in url:
        return "ECB-FX", symbol[3:], "https://data-api.ecb.europa.eu/service/data/EXR/"
    if "investing.com" in (url+label) and symbol == "XAUUSD":
        return "Investing", "68", "https://api.investing.com/api/financialdata/historical/68"
    if "cboe" in url and ".csv" in url:
        return "Cboe", code, url
    currency = symbol[:3] if symbol.endswith("USD") else symbol[3:] if symbol.startswith("USD") else ""
    if currency in H10_CURRENCIES and any(x in (url + label + code).lower() for x in ["h.10", "h10", "fred", "dex", "federalreserve"]):
        return "H10", currency, fed_endpoint("H10")
    if not code and "fredgraph" in url:
        code = parse_qs(urlparse(url).query).get("id", [""])[0]
    if re.fullmatch(r"DGS\d+", code):
        return "H15", "Y" + code[3:], fed_endpoint("H15")
    if "fredgraph" in url or (code and "fred" in label):
        return "FRED", code, f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={quote(code)}"
    if "/v8/finance/chart/" in url or (code and "yahoo" in label):
        from urllib.parse import unquote
        code = code or unquote(urlparse(url).path.split("/")[-1])
        return "Yahoo", code, f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(code, safe='')}"
    if "data-api.ecb.europa.eu" in url:
        return "ECB", "", url.split("?")[0]
    return None


def other_live(kind, code, url, day):
    if kind == "EIA":
        import xlrd
        wb=xlrd.open_workbook(file_contents=fetch(url))
        sheet=wb.sheet_by_name("Data 1")
        for i in range(sheet.nrows):
            cell=sheet.cell(i,0)
            if cell.ctype == xlrd.XL_CELL_DATE and xlrd.xldate_as_datetime(cell.value, wb.datemode).date().isoformat() == day:
                return float(sheet.cell_value(i,1)),url
        raise ValueError("Missing observation in primary EIA workbook")
    if kind == "MOF":
        for link in url.split(" | "):
            lines = fetch(link).decode("cp932", errors="replace").splitlines()
            for r in csv.DictReader(lines[1:]):
                if r["Date"][:1].isdigit() and datetime.strptime(r["Date"],"%Y/%m/%d").date().isoformat() == day:
                    return float(r[code]),link
        raise ValueError("Date absent in Japan MoF history and current releases")
    if kind == "IMF":
        opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        hdr = {"User-Agent": "Mozilla/5.0", "Referer": url}
        with opener.open(Request(url,headers=hdr),timeout=20) as response:
            page=response.read().decode()
        form={html.unescape(k):html.unescape(v) for k,v in re.findall(
            r'<input type="hidden" name="([^"]+)"[^>]*?value="([^"]*)"',page)}
        dayobj=date.fromisoformat(day)
        form.update(btnGo="Go",ddlMonth=str(dayobj.month),ddlDay=str(dayobj.day),ddlYear=str(dayobj.year))
        with opener.open(Request(url, data=urlencode(form).encode(),headers=hdr),timeout=20) as response:
            page=response.read().decode()
        if not any(x in page for x in [dayobj.strftime("%A, %B %d, %Y"), dayobj.strftime("%A, %B ")+str(dayobj.day)+dayobj.strftime(", %Y")]):
            raise ValueError("IMF HTML panel returned a different date")
        lines=re.search(r"Chinese yuan\s*</td>(.*?)</tr>",page,re.S)[1]
        nums=re.findall(r"<td[^>]*>\s*([.0-9]+)\s*</td>", lines)
        return float(nums[1]),url
    if kind == "ECB-FX":
        link = url + f"D.{code}+USD.EUR.SP00.A?startPeriod={day}&endPeriod={day}&format=csvdata"
        rows=csv.DictReader(io.StringIO(fetch(link).decode("utf-8-sig")))
        rates={r["CURRENCY"]:float(r["OBS_VALUE"]) for r in rows if r["TIME_PERIOD"] == day}
        return rates[code]/rates["USD"],link
    if kind == "Cboe":
        rows=csv.DictReader(io.StringIO(fetch(url).decode("utf-8-sig")))
        for raw in rows:
            r={k.upper().strip(): v.strip() for k,v in raw.items()}
            t=datetime.strptime(r["DATE"],"%m/%d/%Y").date().isoformat()
            if t == day:
                return float(r.get("CLOSE") or r[code]),url
        raise ValueError("Missing date in Cboe daily download")
    if kind == "Investing":
        d=date.fromisoformat(day)
        link=url+"?"+urlencode({"start-date":str(d-timedelta(days=2)),"end-date":str(d+timedelta(days=2)),"time-frame":"Daily"})
        rows=json.loads(fetch(link, {"Domain-Id":"www","Origin":"https://www.investing.com","Referer":"https://www.investing.com/","X-Requested-With":"XMLHttpRequest"}))["data"]
        for r in rows:
            if r["rowDateTimestamp"][:10] == day:
                return float(r["last_closeRaw"]),link
        raise ValueError("Missing date in vendor requery")
    if kind == "Yahoo":
        dt = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
        first, last = (int((dt + timedelta(days=d)).timestamp()) for d in [-4, 5])
        url += f"?period1={first}&period2={last}&interval=1d"
        payload = json.loads(fetch(url))["chart"]["result"][0]
        tz = ZoneInfo(payload["meta"]["exchangeTimezoneName"])
        for mark, p in zip(payload["timestamp"], payload["indicators"]["quote"][0]["close"]):
            if p is not None and datetime.fromtimestamp(mark, tz).date().isoformat() == day:
                return float(p), url
    else:
        if kind == "ECB":
            url += f"?startPeriod={day}&endPeriod={day}&format=csvdata"
        else:
            url += f"&cosd={day}&coed={day}"
        parsed = csv.DictReader(io.StringIO(fetch(url).decode("utf-8-sig")))
        for row in parsed:
            d = (row.get("TIME_PERIOD") or row.get("observation_date") or row.get("DATE") or "").strip()
            if d == day:
                return float(row["OBS_VALUE"] if kind == "ECB" else row[code]), url
    raise ValueError(f"Observation absent in fresh {kind} response on {day}")


def live_checks(raw, sources):
    """Stratify across feeds, prefer anchors, sample both historical and recent days."""
    pools = defaultdict(list)
    priority = ["USDCNH", "USDINR", "USDKRW", "AUDUSD", "USDJPY", "EURUSD", "XAUUSD", "VIX", "SPX", "N225", "HSI", "OVX", "KOSPI"]
    for row in sources:
        tag = live_kind(row)
        if tag and (raw / f"{row['symbol']}.csv").exists():
            pools[tag[0]].append((row, tag))
    for pool in pools.values():
        pool.sort(key=lambda x: (priority.index(x[0]["symbol"]) if x[0]["symbol"] in priority else 99, x[0]["symbol"]))
    chosen = []
    while len(chosen) < 30 and any(pools.values()):
        for name in sorted(pools):
            if len(chosen) < 30 and pools[name]:
                chosen.append(pools[name].pop(0))
    work = []
    for idx, (row, (kind, code, url)) in enumerate(chosen):
        symbol = row["symbol"]
        prices = dates_prices(raw / f"{symbol}.csv")
        days = sorted(prices)
        fraction = [1., .18, .64, .97, .41, .82][(SEED + idx) % 6]
        day = days[round(fraction * (len(days)-1))]
        work.append((idx + 1, symbol, kind, code, url, day.isoformat(), prices[day]))

    fed_results = {}
    groups = {r: {(x[3], x[5]) for x in work if x[2] == r} for r in ("H10", "H15")}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {r: pool.submit(fed_prices,r,s) for r,s in groups.items() if s}
        for r, fut in futures.items():
            try:
                fed_results[r] = fut.result()
            except Exception as exc:
                fed_results[r] = exc

    def run(task):
        i, symbol, kind, code, url, at, expected = task
        key = f"live-{i:02d}"
        try:
            if kind in ("H10", "H15"):
                data = fed_results[kind]
                if isinstance(data, BaseException):
                    raise data
                if (code,at) in data:
                    got = data[code,at]
                elif kind == "H10":
                    got,url=latest_board_quote(code,at)
                else:
                    raise ValueError(f"Missing date {at} in Board {kind}")
            else:
                got, url = other_live(kind, code, url, at)
            return comparison(key, "live_price", symbol, at, expected, got, url,
                              f"Fresh {kind} publisher request; {code}. Same observation/convention.", max(1e-7, abs(expected)*1e-7))
        except Exception as exc:
            return failure(key,"live_price",symbol,at,expected,url,exc)

    with ThreadPoolExecutor(max_workers=8) as pool:
        checks = list(pool.map(run, work))
    if len(checks) < 30:
        checks.append(failure("live-count","live_price_coverage","","",30,"",f"Only {len(checks)} eligible distinct series"))
    return checks


class Native:
    def __init__(self, prices, unit):
        self.prices, self.unit = prices, unit
        self.days = sorted(prices)
        self.changes = {}
        for pre, cur in zip(self.days, self.days[1:]):
            if (cur - pre).days <= 7 and (unit == "bp" or min(prices[pre],prices[cur]) > 0):
                self.changes[cur] = self.move(pre,cur)
        self.change_dates = sorted(self.changes)

    def move(self, pre, cur):
        p0,p1 = self.prices[pre],self.prices[cur]
        return 100 * (p1-p0) if self.unit == "bp" else 100*(p1/p0-1)

    @functools.lru_cache(maxsize=None)
    def sigma(self, day):
        ds = self.change_dates[bisect.bisect_right(self.change_dates,day-timedelta(days=365)):
                               bisect.bisect_right(self.change_dates,day)]
        if len(ds) < 180:
            return 0
        return statistics.stdev(self.changes[d] for d in ds)

    def standardized(self, start, end, months):
        il = bisect.bisect_left(self.days,start)
        ir = bisect.bisect_right(self.days,end)
        if ir-il-1 < .65*21*months:
            return None
        if self.unit != "bp" and any(self.prices[day] <= 0 for day in self.days[il:ir]):
            return None
        scale = self.sigma(start)
        if scale <= 0:
            return None
        move = self.move(start,end)
        return move,move/(scale*math.sqrt(months*21))


def reconstruct(aa, bb, months, asof):
    """Scalar reconstruction. Uses standard-library stdev and explicit pairwise date search."""
    common = sorted(d for d in aa.prices.keys() & bb.prices.keys() if d <= asof)
    windows = []
    for end in common:
        target = prior_month(end,months)
        j = bisect.bisect_right(common,target)-1
        if j < 0:
            continue
        start = common[j]
        if start < date(2005,1,1) or (target-start).days > 7:
            continue
        a,b = aa.standardized(start,end,months),bb.standardized(start,end,months)
        if a is not None and b is not None:
            windows.append((start,end,*a,*b))
    return windows


def fx_checks(raw):
    results=[]
    # Each expected cross uses conventional quoted leg orientation directly.
    examples = [("CADJPY","USDJPY","USDCAD",lambda j,c:j/c,"USDJPY / USDCAD"),
                ("EURJPY","EURUSD","USDJPY",lambda e,j:e*j,"EURUSD * USDJPY"),
                ("AUDJPY","AUDUSD","USDJPY",lambda a,j:a*j,"AUDUSD * USDJPY"),
                ("EURGBP","EURUSD","GBPUSD",lambda e,g:e/g,"EURUSD / GBPUSD"),
                ("AUDNZD","AUDUSD","NZDUSD",lambda a,n:a/n,"AUDUSD / NZDUSD"),
                ("GBPJPY","GBPUSD","USDJPY",lambda g,j:g*j,"GBPUSD * USDJPY"),
                ("SGDJPY","USDJPY","USDSGD",lambda j,s:j/s,"USDJPY / USDSGD"),
                ("EURAUD","EURUSD","AUDUSD",lambda e,a:e/a,"EURUSD / AUDUSD"),
                ("EURCHF","EURUSD","USDCHF",lambda e,c:e*c,"EURUSD * USDCHF"),
                ("EURCAD","EURUSD","USDCAD",lambda e,c:e*c,"EURUSD * USDCAD"),
                ("AUDSGD","AUDUSD","USDSGD",lambda a,s:a*s,"AUDUSD * USDSGD"),
                ("EURMXN","EURUSD","USDMXN",lambda e,m:e*m,"EURUSD * USDMXN"),
                ("EURZAR","EURUSD","USDZAR",lambda e,z:e*z,"EURUSD * USDZAR"),
                ("GBPCHF","GBPUSD","USDCHF",lambda g,c:g*c,"GBPUSD * USDCHF")]
    for cross,left,right,func,rule in examples:
        if not all((raw / (s+".csv")).is_file() for s in (cross,left,right)):
            continue
        d,a,b=(dates_prices(raw / (s+".csv")) for s in (cross,left,right))
        dates=sorted(d.keys() & a.keys() & b.keys())
        if dates:
            errors = [(abs(d[t]-func(a[t],b[t])), t) for t in dates]
            _,at = max(errors)
            results.append(comparison("cross-"+cross,"cross_arithmetic",cross,at.isoformat(),func(a[at],b[at]),d[at],rule,
                f"Maximum absolute error over {len(dates)} synchronized observations",max(5e-7,abs(d[at])*1e-8)))
    if not any(r["symbol"] == "CADJPY" for r in results):
        results.append(failure("cross-CADJPY","cross_arithmetic","CADJPY","","","","Required CADJPY fixture absent"))
    return results


def analytic_checks(raw, sources, out):
    asof = date.fromisoformat(str(json.loads((out/"comove.json").read_text())["as_of"])[:10])
    obs = {r["symbol"]:r for r in sources}
    pair_rows = {(r["a"],r["b"],int(r["months"])):r for r in records(out/"pair_quadrants.csv")}
    anchors = records(out/"best_partners.csv")
    native = {}
    def get(symbol):
        if symbol not in native:
            native[symbol] = Native(dates_prices(raw/(symbol+".csv")),obs[symbol]["unit"].lower())
        return native[symbol]

    checks=[]
    # Two different sample calendars including offshore CNH. A separate scalar loop
    # reconstructs paired starts, native volatility, matched marginals and joint counts.
    for anchor in ["USDCNH", "USDJPY"]:
        candidate = next((r for r in anchors if r["anchor"] == anchor and r["rank"] == "1"), None)
        if candidate is None:
            checks.append(failure("stats-"+anchor,"analytic_cell",anchor,"","","","Anchor row missing"))
            continue
        b=candidate["partner"]
        key=(anchor,b,3)
        pair = pair_rows[key]
        panel = reconstruct(get(anchor),get(b),3,asof)
        history, current = panel[:-1],panel[-1]
        a_dir = 1 if candidate["anchor_direction"] == "up" else -1
        b_dir = 1 if candidate["partner_direction"] == "up" else -1
        earliest = prior_month(asof,36)
        most_recent = [r for r in history if r[1] >= earliest]
        tag=anchor+"-"+b
        def check(name,expected,actual,reason):
            checks.append(comparison("stats-"+tag+"-"+name,"analytic_cell",tag,str(current[1]),
                float(expected),actual,"Independent scalar reconstruction from frozen closes",reason,1e-6))
        check("N",pair["n"],len(history),"Full matched observation count")
        check("move",pair["move_a"],current[2],"Current 3M anchor percent move")
        check("z",pair["z_a"],current[3],"Scale from pre-window daily realized volatility")
        check("du",pair["du_pct"],100*sum(za<0 and zb>0 for _,_,_,za,_,zb in history)/len(history),"Full sample down/up quadrant")
        check("hit05",pair["hit05_ud_pct"],100*sum(za>=.5 and zb<=-.5 for _,_,_,za,_,zb in history)/len(history),"Full sample plus-half/minus-half sigma")
        if anchor == "USDCNH":
            # O(n²) brute-force reference for just one cell; separate from production KD-tree.
            import numpy as np
            ref=np.array([(r[3],r[5]) for r in history])
            target=np.array((current[3],current[5]))
            dist=np.sum((ref-target)**2,axis=1)
            current_radius=np.partition(dist,19)[19]
            radii=[]
            for i in range(0,len(ref),32):
                distances=np.sum((ref[i:i+32,None,:]-ref[None,:,:])**2,axis=2)
                radii.extend(np.partition(distances,20,axis=1)[:,20])
            radii=np.asarray(radii)
            pct=100*(np.count_nonzero(radii<current_radius)+.5*np.count_nonzero(radii==current_radius))/len(ref)
            check("rarity",pair["rarity_pct"],pct,"Full all-distance 20th-neighbor percentile, leave one out")
        for name, rows, jcol, indcol in [("full",history,"joint_full_pct","independent_full_pct"),
                                         ("3y",most_recent,"joint_3y_pct","independent_3y_pct")]:
            za=[r[3]*a_dir for r in rows]; zb=[r[5]*b_dir for r in rows]
            n=len(rows)
            check(name+"-joint",candidate[jcol],100*sum(x>=1 and y>=1 for x,y in zip(za,zb))/n,"Directed matched-window joint hit rate")
            pa=sum(x>=1 for x in za)/n; pb=sum(x>=1 for x in zb)/n
            check(name+"-ind",candidate[indcol],100*pa*pb,"Product of matched-sample empirical marginals")
    # Test a bp window in addition to the FX cells. Each endpoint is looked up by date.
    yield_pair=next((r for (a,b,m),r in pair_rows.items() if m==3 and r["status"]=="current"
                     and obs[a]["unit"].lower()=="bp" and b=="USDJPY"),None)
    if yield_pair:
        a=yield_pair["a"]; d1=date.fromisoformat(yield_pair["start"]); d2=date.fromisoformat(yield_pair["end"])
        obj=get(a)
        checks.append(comparison("yield-bp","analytic_cell",a,str(d2),float(yield_pair["move_a"]),
                     obj.move(d1,d2),"Independent native marks","Current 3M yield difference scaled in bp",1e-6))
    return checks


def run(raw,out,skip_live):
    source=records(out/"sources.csv")
    checks = [r for r in records(out/"checks.csv") if r["category"] in ["offline","offline_rebuild"]] if (out/"checks.csv").exists() else []
    if not skip_live:
        checks.extend(live_checks(raw,source))
    checks.extend(fx_checks(raw))
    checks.extend(analytic_checks(raw,source,out))
    with (out/"checks.csv").open("w",newline="",encoding="utf-8") as handle:
        w=csv.DictWriter(handle,fieldnames=FIELDS,lineterminator="\n")
        w.writeheader()
        w.writerows(checks)
    return checks


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",type=Path,required=True,help="Normalized per-series directory, including crosses")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--skip-live",action="store_true")
    args=p.parse_args()
    checks=run(args.raw,args.out,args.skip_live)
    bad=[r for r in checks if r["status"] != "PASS"]
    print(f"{len(checks)} checks; {len(bad)} failed")
    for row in bad:
        print(row)
    raise SystemExit(bool(bad))
