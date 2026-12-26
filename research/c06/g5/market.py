"""Independent spot checks against public market publishers. No raw observation is written."""
import json
import math
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from statistics import correlation
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from check import get, unpack, HERE, TENORS

UTC = timezone.utc
ASOF = date.fromisoformat(get("vol", "vol.json")["as_of"])
LOWER = ASOF.replace(year=ASOF.year-1)
NY = ZoneInfo("America/New_York")
URL = "https://query1.finance.yahoo.com/v8/finance/chart/"
UST = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
       "?data=daily_treasury_yield_curve&field_tdr_date_value=")


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent":"MacroDesk/C06"}), timeout=40) as feed:
        return feed.read()


def chart(sym):
    hourly = sym.endswith("=X")
    def sec(day):
        return int(datetime.combine(day, time.min, UTC).timestamp())
    start = ASOF - timedelta(days=90 if hourly else 905)
    uri = URL + quote(sym, safe="=") + f"?interval={'60m' if hourly else '1d'}&period1={sec(start)}&period2={sec(ASOF+timedelta(days=1))}"
    d = json.loads(fetch(uri))["chart"]["result"][0]
    assert d["meta"]["symbol"] == sym
    venue = ZoneInfo(d["meta"]["exchangeTimezoneName"])
    bars = d["indicators"]["quote"][0]
    result = {}
    for stamp, close, high, low in zip(d["timestamp"], bars["close"], bars["high"], bars["low"], strict=True):
        if close is None:
            continue
        tm = datetime.fromtimestamp(stamp, venue)
        if hourly:
            tm = tm.astimezone(NY) + timedelta(hours=1)
            if tm.minute == 0:
                result[tm] = (close, high, low)
        elif tm.date() <= ASOF:
            result[tm.date()] = (close, high, low)
    if hourly:
        # End of the completed NY 16:00-17:00 hour, allowing a capped quiet-hour carry.
        times=sorted(result)
        book={}
        for i in range((ASOF-start).days):
            day=ASOF-timedelta(days=i)
            cut=datetime.combine(day,time(17),NY)
            last=bisect_right(times,cut)-1
            if day.weekday()<5 and last>=0 and cut-times[last]<=timedelta(hours=16):
                book[day]=result[times[last]]
        return book
    return result


def treasury():
    result = {f"US{tenor}Y":{} for tenor in (2,5,10)}
    for year in range(ASOF.year - 2, ASOF.year+1):
        data = ET.fromstring(fetch(UST+str(year)))
        for row in data.findall(".//{*}properties"):
            fields = {x.tag.split("}")[-1]:x.text for x in row}
            when = date.fromisoformat(fields["NEW_DATE"][:10])
            if when <= ASOF:
                for t in (2,5,10):
                    value = fields.get(f"BC_{t}YEAR")
                    if value:
                        result[f"US{t}Y"][when] = (float(value),None,None)
    return result


def changes(prices, rate):
    days = sorted(prices)
    return {(s,e):prices[e][0]-prices[s][0] if rate else prices[e][0]/prices[s][0]-1
            for s,e in zip(days,days[1:])}


def correlation_windows(prices):
    data = get("hybrid","evolving/corr_shift.json")
    checks = {}
    for r in data["unrelated"]:
        if not {r["a"],r["b"]} <= prices.keys():
            continue
        x, y = [changes(prices[s],s.startswith("US") and s.endswith("Y")) for s in (r["a"],r["b"])]
        keys = sorted(x.keys() & y.keys())
        def rho(intervals):
            return correlation([x[k] for k in intervals],[y[k] for k in intervals])
        short, base = rho(keys[-20:]), rho(keys[-270:-20])
        z = (math.atanh(short)-math.atanh(base))/math.sqrt(1/17+1/247)
        prob = math.erfc(abs(z)/math.sqrt(2))
        checks[r["a"]+"/"+r["b"]] = dict(
            through=keys[-1][-1].isoformat(), same_dates=keys[-1][-1].isoformat()==r["end"],
            same_correlations=round(short,4)==r["r20"] and round(base,4)==r["r250"],
            max_abs_rho_error=round(max(abs(short-r["r20"]),abs(base-r["r250"])),6),
            same_p=round(prob,6)==r["p"], same_flag=(prob<.05)==r["sig"])
    return checks


def evolving(prices):
    d=get("hybrid","evolving/US10Y_up.json")
    a,b=prices["US10Y"],prices["US2Y"]
    days=sorted(k for k in a.keys() & b.keys() if k>=LOWER)
    x,y=changes(a,True),changes(b,True)
    intervals=sorted(k for k in x.keys()&y.keys() if k[0]>=LOWER)
    rho=correlation([x[i] for i in intervals],[y[i] for i in intervals])
    checks={}
    for r in unpack(d):
        if d["candidates"][r["ci"]]!="US2Y" or d["cohorts"][r["si"]]!="1Y":
            continue
        t=d["tenors"][r["ti"]]
        # App convention skips zero endpoints on either leg.
        pairs=[(s,e) for s,e in zip(days,days[t:]) if all(book[z][0] for z in [s,e] for book in [a,b])]
        left=[a[e][0]-a[s][0]>=d["anchor_move"]/100 for s,e in pairs]
        right=[r["side"]*(b[e][0]-b[s][0])>=r["move"]/100 for s,e in pairs]
        counts=[len(pairs),sum(left),sum(right),sum(l and rr for l,rr in zip(left,right))]
        checks[t]=dict(joint_counts_match=counts==[r[k] for k in ("n","a","c","j")],
                       matured=len(pairs), return_days=len(intervals),
                       rho_match=round(rho,6)==r["rho"] and len(intervals)==r["nr"])
    return checks


def rank(history, cur):
    return 50*sum(int(x<cur)+int(x<=cur) for x in history)/len(history)


def delivered(sym, values):
    asset = get("vol", f"assets/{sym}.json")
    rates=asset["unit"]=="bp"
    dates=sorted(day for day,bar in values.items() if day.weekday()<5 and
                 (rates or sym=="USDBRL" or None not in bar))
    if rates:
        assert all(abs(v[0]*100-round(v[0]*100))<1.e-8 for v in values.values())
    fields=Counter()
    misses=[]
    ties={}
    hits={}
    errors=[]
    for t in ([5,10,21] if sym=="USDBRL" else TENORS):
        series={}
        for j in range(t,len(dates)):
            end=dates[j]
            if end<LOWER:
                continue
            window=[values[k] for k in dates[j-t:j+1]]
            spot=window[0][0]
            delta=[round(y[0]*100)-round(x[0]*100) if rates else 100*math.log(y[0]/x[0]) for x,y in zip(window,window[1:])]
            rv=math.sqrt(252*sum(u**2 for u in delta)/t)
            record={"classic_rv":rv}
            if rates:
                record["terminal_abs"]=abs(sum(delta))
            if not rates and sym!="USDBRL":
                top=max([spot]+[x[1] for x in window[1:]])
                bottom=min([spot]+[x[2] for x in window[1:]])
                record["range"]=(top-bottom)/spot*100
            series[end]=record
        d=asset["tenors"][str(t)]
        if rates:
            assert d["hits"]["basis"]=="FIXED"
            threshold=d["fixed"]
            sample=[abs(round(values[b][0]*100)-round(values[a][0]*100)) for a,b in zip(dates,dates[t:]) if a>=LOWER]
            p=d["hits"]["cohorts"]["1Y"]["terminal"]
            q=d["evolving"]["1Y"]["terminal_hit"]
            assert p["n"]==q["n"]==len(sample) and p["p"]==q["value"]
            exact=sum(u>threshold for u in sample)
            if exact!=p["hits"]:
                hits[t]=dict(n=len(sample),published=p["hits"],exact=exact,on_threshold=sample.count(threshold))
        for key,value in series[ASOF].items():
            errors.append(abs(value-d["current"][key]))
            matches=errors[-1] <= 5.2e-5
            if matches:
                fields[key]+=1
            else:
                misses.append([t,key])
            if sym=="USDBRL":
                continue
            hist=[r[key] for day,r in series.items() if day<ASOF]
            p=d["percentiles"][key]["1Y"]
            if p["n"]==len(hist) and abs(rank(hist,value)-p["p"])<1e-6:
                fields[key+"_1Y_p"]+=1
            else:
                misses.append([t,key+"_1Y_p"])
                if rates:
                    ties[f"{t}/{key}"]=dict(ties=hist.count(value),published_minus_exact_pp=round(p["p"]-rank(hist,value),4))
    return dict(through=dates[-1].isoformat(), matches=fields, differences=misses,
                max_abs_current_error=round(max(errors),8),rank_errors=ties,terminal_hit_errors=hits)


def main():
    symbols={"SPX":"^GSPC","NDX":"^NDX","DAX":"^GDAXI","SX5E":"^STOXX50E","NIFTY":"^NSEI",
             "ASX200":"^AXJO","VIX":"^VIX","USDBRL":"USDBRL=X"}
    prices=treasury()
    with ThreadPoolExecutor(2) as workers:
        prices.update(dict(zip(symbols,workers.map(chart,symbols.values()))))
    vix=get("vol","assets/SPX.json")["tenors"]["21"]
    # A separate calendar, so compare only the last matched date.
    v=[round(prices["VIX"][d][0],2) for d in sorted(prices["VIX"]) if d>=LOWER]
    assert max(prices["VIX"]).isoformat()==vix["current"]["iv_date"]
    hist=vix["percentiles"]["iv"]["1Y"]
    out=dict(through=ASOF.isoformat(), checked_at=datetime.now(UTC).isoformat(),usd_curve=evolving(prices), shifts=correlation_windows(prices),
             delivered={s:delivered(s,prices[s]) for s in ("US2Y","US10Y","SPX","NDX","USDBRL")},
             vix_vendor_cross_check=dict(same_last=v[-1]==vix["current"]["iv"], yahoo_prior=len(v)-1,
                                         cboe_prior=hist["n"]))
    result=json.dumps(out,sort_keys=True,indent=2)+"\n"
    (HERE/"market.json").write_text(result)
    print(result)


if __name__ == "__main__":
    main()
