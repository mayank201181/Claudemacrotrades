"""Live CFTC release and contract/code check. No prices or actual holdings are written."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import sys

from lxml import html
import requests

sys.path.insert(0,str(Path.cwd()))
from cftc_live import build as B

SCHEDULE = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm"
HEADERS = {"User-Agent": "MacroDesk/C06"}
def check(rep):
    url = SCHEDULE if rep=="schedule" else B.BASE+B.DS[rep]+".json"
    params = {} if rep=="schedule" else {"$select":f"{B.DATE},{B.CODE},market_and_exchange_names", "$order":f"{B.DATE} desc", "$limit":1000}
    try:
        r=requests.get(url,params=params,headers=HEADERS,timeout=40)
        r.raise_for_status()
    except requests.RequestException as ex:
        return f"{rep} source_blocked {ex}\n"
    if rep=="schedule":
        doc = html.fromstring(r.content)
        text = ' '.join(doc.xpath("//main//text()") or doc.xpath("//body//text()"))
        text = ' '.join(text.split())
        return f"{url} {r.status_code}\n"+text[text.index("The Commitments"):text.index("holiday.",text.index("Delayed release"))+8]+"\n"
    doc = r.json()
    latest = max(item[B.DATE] for item in doc)
    names = {item[B.CODE]:item["market_and_exchange_names"] for item in doc if item[B.DATE]==latest}
    codes = [(m[0],m[2]) for m in B.MARKETS if rep in (m[5],"legacy")]
    out = f"{r.url} {latest[:10]} {len(names)} codes, {sum(c in names for _,c in codes)}/{len(codes)} matches\n"
    return out + ''.join(f"{k} {c} {names.get(c,'MISSING')}\n" for k,c in codes)
if __name__=="__main__":
    print(datetime.now(timezone.utc).isoformat())
    with ThreadPoolExecutor(max_workers=4) as pool:
        for report in pool.map(check,["schedule",*B.DS]):
            print(report)
