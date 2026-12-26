"""Reachability probe for candidate flow sources from a GitHub runner (manual dispatch on a non-main ref only).
Prints status, content type and the first bytes; publishes nothing."""
import requests

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; MacroDesk-asiaflows/1.0)", "Accept": "application/json, text/html"}
URLS = [
    "https://grpick.com/whales/korean-retail",
    "https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/301Y013/M/202608/202610/BOPF21142000",
    "https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_MUTUAL_DEAL_HISTORY&columns=TRADE_DATE,NET_DEAL_AMT&source=WEB&sortColumns=TRADE_DATE&sortTypes=-1&pageSize=2&pageNumber=1&filter=(MUTUAL_TYPE%3D%22002%22)",
    "https://api-finfo.vndirect.com.vn/v4/foreigns?q=code:VNINDEX&sort=tradingDate:desc&size=2",
    "https://www.idx.co.id/primary/TradingSummary/GetStockSummary?length=3&start=0&date=20261215",
    "https://www.idx.co.id/id/data-pasar/ringkasan-perdagangan/ringkasan-saham/",
    "https://www.set.or.th/en/market/statistics/investor-type",
    "https://www.set.or.th/api/set/investor-type/trading?market=SET",
    "https://www.bursamalaysia.com/market_information/market_statistic/securities",
    "https://www.pse.com.ph/market-report/",
    "https://edge.pse.com.ph/",
    "https://www.twse.com.tw/rwd/en/fund/BFI82U?type=day&dayDate=20261215&response=json",
    "https://stock.naver.com/api/domestic/market/trend/daily?tradeType=NXT&marketType=KOSPI&bizdate=20261216&startIdx=0&pageSize=2",
]
for u in URLS:
    try:
        r = requests.get(u, headers=UA, timeout=30)
        print(r.status_code, r.headers.get("content-type", "")[:40], u[:110], "|", r.text[:160].replace("\n", " "))
    except Exception as e:  # noqa: BLE001
        print("ERR", type(e).__name__, u[:110], str(e)[:120])
