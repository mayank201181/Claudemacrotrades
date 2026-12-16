"""Publisher-only G8 probes. No browser agent, login, proxy, or persistently stored raw measurements."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import get

ALT = get("alt","alt.json")
FLOWS = get("asiaflows","asiaflows.json")
DAY = date.fromisoformat(FLOWS["today_sgt"])
YEAR = DAY.year
SERVICE = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/{}/FeatureServer/0/query"
TREASURY = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/"
TSA = "https://www.tsa.gov/travel/passenger-volumes"
EIA = "https://www.eia.gov/dnav/pet/hist_xls/{}w.xls"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd={}"
POSTINGS = "https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/master/{0}/aggregate_job_postings_{0}.csv"
HK = "https://www.immd.gov.hk/opendata/eng/transport/immigration_clearance/statistics_on_daily_passenger_traffic.csv"
MOF = "https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv"
NAVER = ("https://stock.naver.com/api/domestic/market/trend/daily?tradeType={}&marketType={}"
         "&bizdate="+DAY.strftime("%Y%m%d")+"&startIdx=0&pageSize=200")
TWSE = f"https://www.twse.com.tw/rwd/en/fund/BFI82U?type=day&dayDate={DAY:%Y%m%d}&response=json"
NSDL = "https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx"
HKEX = "https://www.hkex.com.hk/eng/csm/DailyStat/data_tab_daily_"+DAY.strftime("%Y%m%d")+"e.js"
VN = "https://api-finfo.vndirect.com.vn/v4/foreigns?q=code:VNINDEX~tradingDate:gte:"+str(DAY-timedelta(days=25))+"&sort=tradingDate:desc&size=25"
PSE = "https://documents.pse.com.ph/wp-content/uploads/sites/15/{d:%Y}/{d:%m}/page01_PSEWeeklyReport{d:%G}_wk{d:%V}.pdf"
WEEK = date.fromisoformat(next(p["as_of"] for p in FLOWS["series"] if p["id"]=="ph_foreign"))
EASTMONEY = ("https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_MUTUAL_DEAL_HISTORY"
             "&columns=TRADE_DATE,NET_DEAL_AMT,BUY_AMT,SELL_AMT&source=WEB&sortColumns=TRADE_DATE&sortTypes=-1"
             "&pageSize=5&pageNumber=1&filter=(MUTUAL_TYPE%3D%22002%22)")


def download(url):
    with urlopen(Request(url,headers={"User-Agent":"MacroDesk/C06"}),timeout=55) as r:
        return r.read()


def port(service,where,fields,offset=0,limit=2000):
    args=dict(where=where,outFields=",".join(["date"]+fields),orderByFields="date DESC",resultOffset=offset,
              resultRecordCount=limit,returnGeometry="false",f="json")
    response=json.loads(download(SERVICE.format(service)+"?"+urlencode(args)))
    return [r["attributes"] for r in response["features"]]


def dts(table,label,value):
    args={"fields":f"record_date,{value}","filter":label,"sort":"record_date","page[size]":"10000","page[number]":"1"}
    return TREASURY+table+"?"+urlencode(args,safe=":,()/")


NEW = dts("deposits_withdrawals_operating_cash","transaction_catg:eq:Taxes - Withheld Individual/FICA","transaction_today_amt")
OLD = dts("federal_tax_deposits","tax_deposit_type:eq:Withheld Income and Employment Taxes","tax_deposit_today_amt")
URLS = {"TSA":TSA,"HK_arrivals":HK,"Indeed":POSTINGS.format("US"),"jet":EIA.format("WKJUPUS2"),
        "claims":FRED.format("ICSA","2000-01-01"),"DTS":NEW,"JP":MOF,"TW":TWSE,"KR":NAVER.format("KRX","KOSPI"),
        "VN":VN,"IN":NSDL,"PH":PSE.format(d=WEEK),"HK":HKEX,
        "WEI_publisher":"https://www.dallasfed.org/research/wei",
        "WEI_NY":"https://www.newyorkfed.org/research/policy/weekly-economic-index",
        "DOL":"https://www.dol.gov/ui/data.pdf","HK_mirror":EASTMONEY,
        "EIA_release_table":"https://ir.eia.gov/wpsr/psw01.2.xlsx"}
CHECKS = {"TSA":b"Passenger","HK_arrivals":b"Mainland Visitors","Indeed":b"total postings","jet":bytes.fromhex("d0cf11e0"),
          "DOL":b"%PDF","HK_mirror":b"NET_DEAL_AMT","WEI_NY":b"Weekly Economic Index","EIA_release_table":b"PK",
          "claims":b"ICSA","DTS":b"transaction_today_amt","TW":b"Foreign","KR":b"netAmounts","VN":b"netVal",
          "IN":b"Sub-total","PH":b"%PDF","HK":b"Southbound","WEI_publisher":b"Weekly Economic Index"}


def test(key):
    try:
        if key=="PortWatch":
            rows=port("Daily_Trade_Data_REG","ISO3='CHN'",["export","import"],limit=5)
            valid=bool(rows)
        else:
            raw=download(URLS[key])
            valid=bool(raw) and CHECKS.get(key,b",") in raw
        return key,{"status":"accessible" if valid else "unverified_format"}
    except (HTTPError,URLError) as e:
        return key,{"status":"source_blocked","reason":str(e)}
    except Exception as e:
        return key,{"status":"unavailable","reason":type(e).__name__}


if __name__=="__main__":
    with ThreadPoolExecutor(3) as pool:
        results=dict(pool.map(test,["PortWatch"]+list(URLS)))
    saved=json.dumps({"checked_at":datetime.now(timezone.utc).isoformat(),"publishers":results},indent=2,sort_keys=True)+"\n"
    (HERE/"access.json").write_text(saved)
    print(saved)
