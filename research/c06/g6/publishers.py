"""Read-only G6 issuer checks. Nothing from source histories written to disk.
Run from checkout root. Ignore daily data after the pinned branch cut.
The dates available at a live publisher can change on subsequent runs.
"""
import csv
import io
import requests
import statistics
import sys
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(Path.cwd())]
from snapshot import get

DOC = get("drivers", "drivers.json")
LAG = get("drivers", "laggards.json")
FLOW = get("flows", "flows.json")
CUT = date.fromisoformat(LAG["expected_session"])
UA = "MacroDesk/C06"
FALLBACK = {"Treasury":"FRED DGS2", "ECB":"ECB Data Portal YC", "MOF":"MOF JGB interest rate tables",
            "TNX":"Treasury par curve (different close)", "DTCC":"CFTC Part 43 public dissemination",
            "Yahoo":"DXY public archive in flows/methods.md",
            "SSGA":"State Street published fund reports", "AM One":"Japan Investment Trusts Association"}


def read(url):
    with urlopen(Request(url, headers={"User-Agent":UA}), timeout=45) as f:
        return f.read()


def check(label, fn):
    try:
        print(label, fn(), flush=True)
    except Exception as e:
        print(label, "source_blocked" if isinstance(e, (URLError, PermissionError, requests.RequestException)) else "unavailable",
              getattr(e, "code", type(e).__name__), "alternative", FALLBACK.get(label, "none verified"), flush=True)


def policy():
    host = "https://query1.finance.yahoo.com"
    robot = RobotFileParser()
    robot.parse(read(host + "/robots.txt").decode().splitlines())
    if not robot.can_fetch(UA, host + "/v8/finance/chart/"):
        raise PermissionError
    return "chart path permitted"


def rates():
    # Parse publisher tables separately from drivers_live.build. Keep only dates and comparisons.
    us, foreign = {}, {}
    def treasury():
        payload = read("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/current-month/par-yield-curve/csv/current-month.csv")
        table = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
        for r in table:
            if r.get("2 Yr"):
                us[datetime.strptime(r["Date"], "%m/%d/%Y").date()] = float(r["2 Yr"])
        return dict(latest=str(max(us)), tab=DOC["input_dates"]["US2Y"])
    def ecb():
        url = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata&startPeriod="
        raw = read(url + str(CUT - timedelta(days=42)))
        vals = {date.fromisoformat(r["TIME_PERIOD"]):float(r["OBS_VALUE"]) for r in
                csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))) if r.get("OBS_VALUE")}
        foreign["EUR"] = vals
        return dict(latest=str(max(vals)), tab=DOC["input_dates"]["DIFF_EUR"])
    def mof():
        raw = read("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv")
        rows = list(csv.reader(io.StringIO(raw.decode("shift_jis", "replace"))))
        col = next(i for i, k in enumerate(next(r for r in rows if r and r[0].lower()=="date")) if k.strip().lower() in ("2y", "2yr", "2 year", "2 years"))
        vals = {datetime.strptime(r[0].strip(), "%Y/%m/%d").date():float(r[col]) for r in rows if len(r)>col and r[0][:1].isdigit() and r[col].strip() not in ("","-")}
        foreign["JPY"] = vals
        return dict(latest=str(max(vals)), tab=DOC["input_dates"]["DIFF_JPY"])
    def tnx():
        rows = csv.DictReader(io.StringIO(read("https://cdn.cboe.com/api/global/us_indices/daily_prices/TNX_History.csv").decode("utf-8-sig")))
        vals = {datetime.strptime(r["DATE"], "%m/%d/%Y").date():float(r["CLOSE"]) for r in rows if r.get("CLOSE")}
        return dict(latest=str(max(vals)), tab=DOC["input_dates"]["UST10"])
    check("Treasury", treasury)
    check("ECB", ecb)
    check("MOF", mof)
    if "--rates-only" not in sys.argv: check("TNX", tnx)
    for r in DOC["dollar"]["rates"]:
        other = foreign.get(r["ccy"], {})
        last = date.fromisoformat(r["as_of"])
        days = sorted(t for t in set(us) & set(other) if t <= last)
        if not days or days[-1] != last:
            continue
        spread = [(us[t]-other[t])*100 for t in days]
        checks = [abs(spread[-1]-r["diff_bp"])<=.05001]
        for n,f in [(1,"chg_1d"),(5,"chg_1w")]:
            if n < len(days):
                checks.append(abs(spread[-1]-spread[-n-1]-r[f])<=.00051)
        print("Joint USD",r["ccy"],last,"spread and changes matched",sum(checks),"/",len(checks))


def rates_tape():
    # Independently extract the two rates with a public MA5. Reject both-fixed and cross-currency.
    from drivers_live.laggard import DTCC
    flagged = [r for r in LAG["rates"]["2Y"] if r.get("trigger")]
    markets = {r["key"].split()[0]:r for r in flagged}
    medians = {k:[] for k in markets}
    counts = Counter()
    day = CUT
    for _ in range(6):
        archive = read(DTCC.format(day))
        now = {k:[] for k in markets}
        with ZipFile(io.BytesIO(archive)) as z, z.open(z.namelist()[0]) as h:
            for r in csv.DictReader(io.TextIOWrapper(h, encoding="utf-8-sig", errors="replace")):
                key = r["Notional currency-Leg 1"]
                if key not in markets or r.get("Notional currency-Leg 2") not in ("", key, None):
                    continue
                if r["Action type"]!="NEWT" or r["Event type"] not in ("","TRAD") or r["Execution Timestamp"][:10]!=str(day):
                    continue
                if r["Package indicator"].lower()=="true" or r["Non-standardized term indicator"].lower()=="true":
                    continue
                name = r["UPI Underlier Name"].upper()
                if markets[key]["key"].split()[1] not in name or "TERM" in name or "SWAP" not in r["UPI FISN"].upper():
                    continue
                fixed = [r["Fixed rate-Leg "+leg] for leg in ("1","2") if r["Fixed rate-Leg "+leg]]
                if len(fixed)!=1 or any(float(r["Spread-Leg "+leg] or 0) for leg in ("1","2")):
                    continue
                start = date.fromisoformat(r["Effective Date"][:10])
                maturity = date.fromisoformat(r["Expiration Date"][:10])
                if -3 <= (start-day).days <= 7 and abs((maturity-start).days-730.5)<=8:
                    rate = float(fixed[0])*100
                    if -2 < rate < 40:
                        now[key].append(round(rate,4))
        print("DTCC", day, "prints", {k:len(v) for k,v in now.items()}, flush=True)
        for k,xs in now.items():
            if _ < 5:
                counts[k] += len(xs)
            if xs:
                mid = statistics.median(xs)
                xs = [x for x in xs if abs(x-mid)<=.25]
            medians[k].append(statistics.median(xs) if len(xs)>=3 else None)
        day -= timedelta(days=1)
        while day.weekday()>4:
            day -= timedelta(days=1)
    for k, xs in medians.items():
        r = markets[k]
        print("DTCC",k,"5-day count matches",counts[k] == r["prints_5d"])
        if None in xs:
            continue
        t = r["trigger"]
        sign = 1 if r["direction"]=="pay" else -1
        v = [sign*x for x in xs]
        trigger = (v[0]>statistics.mean(v[:5]) and v[1]<=statistics.mean(v[1:])) or v[0]>max(v[1:])
        print("DTCC",k,"last, MA, high, low, turn match",
              all(abs(t[name]-expected)<.000501 for name,expected in
                  zip(["last","ma5","prior5_high","prior5_low"], [xs[0],statistics.mean(xs[:5]),max(xs[1:]),min(xs[1:])]))
              and trigger==(t["status"]=="TRIGGERED"))
    return "sample complete"


def issuer(label, issuer):
    from flows.sources import register, download, parse
    fund = next(f for f in register() if f["issuer"]==issuer and f["bucket"]=="us" and f["hedge"]=="no")
    data = parse(download(fund["url"]), fund)
    return dict(name=label, latest=str(data.index[-1].date()), tab_origin=FLOW["origins"][fund["origin"]]["as_of"])


if __name__ == "__main__":
    print("As checked UTC", datetime.now(UTC).isoformat(timespec="seconds"), flush=True)
    if "--rates-only" not in sys.argv: check("Yahoo", policy)
    rates()
    if "--rates-only" in sys.argv: sys.exit(0)
    for name, provider in (("SSGA","ssga"),("AM One","amone")):
        check(name, lambda: issuer(name, provider))
    check("DTCC", rates_tape)
