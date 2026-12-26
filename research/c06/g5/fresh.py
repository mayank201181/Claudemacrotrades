"""Recheck each flagged G5 series at its disclosed source. Retain dates only."""
import csv
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import StringIO
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
from zoneinfo import ZoneInfo

from market import get, fetch, HERE, ASOF, URL

UTC=timezone.utc
now=datetime.now(UTC)


def australia():
    doc=fetch("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv").decode("utf-8-sig")
    table=csv.reader(StringIO(doc))
    index=next(row.index("FCMYGBAG10D") for row in table if row and row[0]=="Series ID")
    return [datetime.strptime(row[0],"%d-%b-%Y").date() for row in table if len(row)>index and row[index]]


def britain():
    args=dict(Datefrom=(ASOF-timedelta(days=30)).strftime("%d/%b/%Y"),Dateto=now.strftime("%d/%b/%Y"),
              SeriesCodes="IUDMNPY",CSVF="TN",UsingCodes="Y")
    url="https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&"+urlencode(args)
    rows=csv.DictReader(StringIO(fetch(url).decode("utf-8-sig")))
    return [datetime.strptime(row["DATE"],"%d %b %Y").date() for row in rows if row.get("IUDMNPY") not in (None,"","..")]


def valid(bar):
    op,hi,lo,cl=bar
    return None not in bar and lo <= min(op,cl) <= max(op,cl) <= hi


def ohlc(ticker):
    url=URL+quote(ticker,safe="")+"?interval=1d&range=1mo"
    data=json.loads(fetch(url))["chart"]["result"][0]
    assert data["meta"]["symbol"]==ticker
    venue=ZoneInfo(data["meta"]["exchangeTimezoneName"])
    fields=data["indicators"]["quote"][0]
    days=[]
    prev=None
    for i,stamp in enumerate(data["timestamp"]):
        day=datetime.fromtimestamp(stamp,venue).date()
        bar=tuple(fields[k][i] for k in ("open","high","low","close"))
        if day<=ASOF and day.weekday()<5 and valid(bar) and bar!=prev and (not prev or set(bar)!={prev[-1]}):
            days.append(day)
        prev=bar
    return days


def copper():
    url="https://www.westmetall.com/en/markdaten.php?action=table&field=LME_Cu_cash&year="+str(ASOF.year)
    text=fetch(url).decode()
    assert "LME Copper Cash-Settlement" in text
    return [datetime.strptime(d,"%d. %B %Y").date() for d in
            re.findall(r"<td\s*>(\d{1,2}\. [A-Za-z]+ \d{4})</td>\s*<td\s*>[\d,.]+</td>",text)]


def metals(s):
    params=dict(path="chart/json3",instrument=s[:3]+"/USD",offer_side="BID",interval="1DAY",
                time_direction="P",last_update=int(now.timestamp())*1000,limit=15,splits="true",stocks="true",jsonp="c06")
    text=fetch("https://freeserv.dukascopy.com/2.0/index.php?"+urlencode(params)).decode().strip()
    rows=json.loads(text.removeprefix("c06(").removesuffix(");"))
    return [datetime.fromtimestamp(ts/1000,UTC).date() for ts,*bar,v in rows if v and v>0 and valid(bar)
            and ts%86400000==0 and datetime.fromtimestamp(ts/1000,UTC).weekday()<5]


def main():
    stale={r["id"]:r["last"] for b in ("hybrid","vol") for r in get(b,"freshness.json")["series"] if r["status"]=="stale"}
    loaders={"AU10Y":australia,"UK10Y":britain,"BRENT_FUT":lambda:ohlc("BZ=F"),"FXI":lambda:ohlc("FXI"),
             "COPPER":copper,"XAUUSD":lambda:metals("XAUUSD"),"XAGUSD":lambda:metals("XAGUSD")}
    def query(pair):
        symbol,load=pair
        result={"published":{k:v for k,v in stale.items() if k.split("/")[0]==symbol}}
        try:
            days=load()
            result.update(latest_through_cut=str(max(d for d in days if d<=ASOF)),
                          as_of_observed=ASOF in days)
        except (URLError,HTTPError) as e:
            result.update(status="source_blocked",reason=str(e))
        except (KeyError,ValueError,StopIteration,AssertionError) as e:
            result.update(status="unverified",reason=type(e).__name__)
        return symbol,result
    with ThreadPoolExecutor(2) as pool:
        answers=dict(pool.map(query,loaders.items()))
    out=dict(through=str(ASOF),checked_at=now.isoformat(),series=answers)
    saved=json.dumps(out,indent=2,sort_keys=True)+"\n"
    (HERE/"fresh.json").write_text(saved)
    print(saved)


if __name__=="__main__":
    main()
