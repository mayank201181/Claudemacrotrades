"""Check public provider reachability, one isolated Python process per URL.

Run by hand with python -m flowcal.probe. An answer is not proof of coverage.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

PROBES = {
    "Korea KIND": "https://kind.krx.co.kr/disclosure/todaydisclosure.do?method=searchTodayDisclosureMain",
    "Korea DART": "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261029800269",
    "Taiwan TWSE ownership": "https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date=20261216&selectType=ALLBUT0999&response=json",
    "Taiwan TWSE distributions": "https://openapi.twse.com.tw/v1/opendata/t187ap45_L",
    "Taiwan TDCC": "https://openapi.tdcc.com.tw/tdcc-opendata-api-docs",
    "Taiwan issuer": "https://investor.tsmc.com/english/dividends",
    "Japan TDnet": "https://www.release.tdnet.info/inbs/I_list_001_20261225.html",
    "Japan exchange": "https://www2.jpx.co.jp/disc/23710/140120261214596295.pdf",
    "Hong Kong HKEX": "https://www.hkexnews.hk/ncms/json/eds/lcisehk1relsde_1.json",
    "Singapore SGX": "https://api2.sgx.com/announcements/v1.1/?periodstart=20261221&periodend=20261225&cat=CORPAC",
    "India NSE": "https://www.nseindia.com/api/corporates-corporateActions?index=equities",
    "India BSE": "https://api.bseindia.com/BseIndiaAPI/api/DefaultData/w?Fdate=20261201&ToDate=20270131&segment=Equity&strSearch=S&strscripcode=&strSector=&strIndustry=&strPurpose=",
    "Indonesia IDX": "https://www.idx.co.id/en/listed-companies/corporate-actions/",
    "Indonesia KSEI": "https://web.ksei.co.id/publications/corporate-action-schedules/cash-dividend",
    "Thailand SET": "https://www.set.or.th/en/market/news-and-alert/news",
    "US Treasury auctions": "https://home.treasury.gov/system/files/221/TentativeAuctionScheduleQ42026.xml",
    "Treasury investor classes": "https://home.treasury.gov/data/investor-class-auction-allotments",
    "TreasuryDirect": "https://www.treasurydirect.gov/TA_WS/securities/auctioned?format=json",
    "Fiscal Data": "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/debt/mspd/mspd_table_3_market",
    "Japan Ministry of Finance": "https://www.mof.go.jp/english/policy/jgbs/auction/calendar/2701e.htm",
    "UK Debt Management Office": "https://www.dmo.gov.uk/data/xml/D1A",
    "Nikkei": "https://indexes.nikkei.co.jp/en/nkave/newsroom",
    "MSCI": "https://www.msci.com/index-announcements",
    "FTSE Russell": "https://www.lseg.com/en/ftse-russell/index-resources/index-notices",
    "Philippines Treasury": "https://www.treasury.gov.ph/wp-content/uploads/2026/04/Final-Press-Release-JP-Morgan-Government-Bond-Index-Emerging-Markets.pdf",
    "European Central Bank": "https://data-api.ecb.europa.eu/service/data/OMO/B.U2.T.OT....USD?startPeriod=2007-01-01&format=csvdata",
    "Bank of Japan": "https://www.boj.or.jp/en/statistics/boj/fm/ope/index.htm",
    "Bank of England": "https://www.bankofengland.co.uk/markets/bank-of-england-market-operations-guide/results-and-usage-data",
    "US Federal Reserve": "https://www.federalreserve.gov/releases/h10/current/",
    "Central bank survey": "https://data.bis.org/static/bulk/WS_DER_OTC_TOV_csv_col.zip",
    "Korea anchor company filing": "https://kind.krx.co.kr/external/2026/10/28/000045/20261007000694/61500.htm",
    "Taiwan open records": "https://mops.twse.com.tw/mops/web/t108sb30",
    "Taiwan FinMind calendar": "https://raw.githubusercontent.com/wenchiehlee/Python-Actions.FinMind/main/data/stage1_raw/raw_dividend_schedule.csv",
    "Indonesian schedule archive": "https://codeload.github.com/mitbal/daguerreo-data/zip/refs/heads/main",
    "Indonesian ownership directory": "https://api.github.com/repos/yufyfirdiansyah/ksei-foreign-flow/contents/data/snapshots",
    "Indonesian ownership snapshot": "https://raw.githubusercontent.com/yufyfirdiansyah/ksei-foreign-flow/main/data/snapshots/2026-11.json",
    "Thai exchange calendar archive": "https://raw.githubusercontent.com/kidchenko/thaidividends/main/data/set-dividends.json",
    "Japanese filing list": "https://api.github.com/repos/yukizi1113/tdnet/contents/XBRL",
    "Japanese filing archive": "https://raw.githubusercontent.com/yukizi1113/tdnet/dcdc3d7ff3a9d7d4f6cdd52cd75a995c7f92aaea/XBRL/20261124/manifest.json",
    "US Treasury refunding": "https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents",
    "Treasury award archive": "https://raw.githubusercontent.com/tonyinme/treasury-rates/master/data/treasury_auction_cache.json",
    "Treasury statement archive": "https://raw.githubusercontent.com/hplendl/predictive-hourglass-model/main/data/mspd3.json",
    "Repurchases by security": "https://raw.githubusercontent.com/SecondOrderEdge/duration-monitor/main/data/processed/buybacks_security_details.parquet",
    "Repurchase totals": "https://raw.githubusercontent.com/SecondOrderEdge/duration-monitor/main/data/processed/buybacks.parquet",
    "Japan Ministry holdings": "https://www.mof.go.jp/english/policy/jgbs/reference/Others/holdings01.pdf",
    "Japan loan calendar": "https://www.mof.go.jp/jgbs/auction/calendar/2701.htm",
    "Japanese maturity schedule": "https://www.mof.go.jp/jgbs/reference/appendix/maturity.xlsx",
    "Japanese auction results": "https://www.mof.go.jp/english/policy/jgbs/auction/past_auction_results/Auction_Results_for_JGBs.xls",
    "British register archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/logs/gbp/raw/dmo_d1a.xml",
    "British ownership": "https://www.dmo.gov.uk/media/rtfb2i0z/jul-sep26.pdf",
    "Index-linked gilt interest": "https://www.bankofengland.co.uk/news/2026/june/index-linked-treasury-stock-jun-2026",
    "German register": "https://www.deutsche-finanzagentur.de/fileadmin/user_upload/Institutionelle-investoren/berichtswesen/einzelaufstellung_en.xlsx",
    "German archive": "https://raw.githubusercontent.com/Jozzanova/Bond_liquidity_dashboard/main/rawData/maturity/de_einzelaufstellung_en.xlsx",
    "French register": "https://www.aft.gouv.fr/en/encours-detaille-oat",
    "French archive": "https://raw.githubusercontent.com/Jozzanova/Bond_liquidity_dashboard/main/rawData/maturity/fr_encours_oat.html",
    "Spanish Treasury": "https://www.tesoro.es/deuda-publica/valores-del-tesoro/valores-en-circulacion",
    "Italian Treasury": "https://www.dt.mef.gov.it/it/debito_pubblico/dati_statistici/scadenze_titoli_suddivise_anno/",
    "Italian and Spanish auctions": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/history/eur/issuance_records.csv",
    "Australian debt office": "https://www.aofm.gov.au/securities/treasury-indexed-bonds",
    "Australian auction archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/logs/aud/raw/aofm_tib_issuance.xlsx",
    "New Zealand debt office": "https://debtmanagement.treasury.govt.nz/government-securities/nominal-bonds",
    "New Zealand calendar archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/logs/nzd/raw/nzdm_bond_listing.html",
    "Canadian register": "https://www.bankofcanada.ca/markets/government-securities-auctions/government-of-canada-debt-securities-in-issue/",
    "Canadian archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/history/cad/goc_outstanding.csv",
    "Swiss register": "https://www.efv.admin.ch/dam/en/sd-web/K9gjjBZzAoPz/ausstehende-anleihen.xlsx",
    "Swiss archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/logs/chf/raw/efv_outstanding.xlsx",
    "European Commission": "https://commission.europa.eu/strategy-and-policy/eu-budget/eu-borrower-investor-relations/eu-debt-securities-data_en",
    "European Commission archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/history/eur/eu_qlik_outstanding.csv",
    "Stability funds": "https://www.esm.europa.eu/investors/transactions",
    "Stability funds archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/history/eur/esm_transactions_outstanding.csv",
    "Nikkei notice": "https://indexes.nikkei.co.jp/en/nkave/archives/news/20261225E_1.pdf",
    "Bank of England six-month": "https://www.bankofengland.co.uk/-/media/boe/files/markets/sterling-monetary-framework/indexed-long-term-repo-omos-by-operation.xlsx",
    "Bank of England short-term": "https://www.bankofengland.co.uk/-/media/boe/files/markets/other-market-operations/short-term-repo-omos-by-operation.xlsx",
    "Bank of England dollars": "https://www.bankofengland.co.uk/-/media/boe/files/markets/other-market-operations/us-dollar-repo-operational-results.xlsx",
    "Bank of Japan archive": "https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/main/history/jpy/boj_ops_v04.csv",
    "Eurosystem operation history": "https://www.ecb.europa.eu/mopo/implement/omo/html/top_history.en.html",
    "European reference conversions": "https://data-api.ecb.europa.eu/service/data/EXR/D..EUR.SP00.A?lastNObservations=5&format=csvdata",
    "New York close sample": "https://query1.finance.yahoo.com/v8/finance/chart/KRW=X?range=1mo&interval=1h",
    "Currency survey table": "https://www.bis.org/publications/202509-commentary-otc-derivatives.pdf",
    "Indian bulk trades": "https://nsearchives.nseindia.com/content/equities/bulk.csv",
    "Currency option expiries": "https://tradersweek.com/forex/option-expiries",
    "US depository currency trades": "https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/CFTC_CUMULATIVE_FOREX_2026_12_24.zip",
    "US consumer price index": "https://fred.stlouisfed.org/data/cpiaucns",
}

CHECK = """
from urllib.request import Request, urlopen
import sys
try:
    with urlopen(Request(sys.argv[1], headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as f:
        print(f.status, f.headers.get_content_type(), len(f.read(10000000)))
except OSError as exc:
    print(getattr(exc, "code", getattr(exc, "reason", "unavailable")))
"""


def check(key):
    try:
        result = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK, PROBES[key]],
                                timeout=50, capture_output=True, text=True, check=True)
        return key, result.stdout.strip()
    except subprocess.SubprocessError:
        return key, "failed"


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as pool:
        for name, outcome in pool.map(check, PROBES):
            print(name, outcome)
