"""Source receipts for issuance calendars and daily USD rate and spread histories."""
import csv,json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.parse import quote
from common import D,CACHE,C12,blob,END

ROOT=D/'.cache/t07'
ROOT.mkdir(parents=True,exist_ok=True)
OUT=D/'details'
GIT='https://api.github.com/repos/'
RAW='https://raw.githubusercontent.com/'
FED='https://www.federalreserve.gov/'
TR='https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
D15='6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac'


def planned():
    yield 'H15.zip', 'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip'
    yield 'h15.html', 'https://www.federalreserve.gov/releases/h15/'
    yield 'term.html', 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_long_term_rate'
    yield 'archives.html', 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives'
    yield 'extrap.csv', 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/long-term-rates-2000-2009.csv', '9663cedc4384b2eda8988d4b8176d8b458bc337b62ac771eade8f60918be43ca'
    yield 'DSWP10_fred.csv', 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DSWP10'
    yield 'DSWP30_fred.csv', 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DSWP30'
    yield 'BAMLC0A0CM_fred.csv', 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLC0A0CM'
    yield 'nfp_first-print.csv', 'https://raw.githubusercontent.com/randypng/alfred-history/2d0d7485b0ff8c77c8cd8464654025b66453757f/PAYEMS/first-print.csv', 'be0474ebc573136e8b0b7522dc039ebe036640fea00de10401405e8a71e85c1f'
    yield 'nfp_release-dates.csv', 'https://raw.githubusercontent.com/randypng/alfred-history/2d0d7485b0ff8c77c8cd8464654025b66453757f/PAYEMS/release-dates.csv', '5c4fcae6b7199853b252d321d6f97198cec9eb079c4cb9196a8a31954553d3a0'
    yield 'nfp_meta.json', 'https://raw.githubusercontent.com/randypng/alfred-history/2d0d7485b0ff8c77c8cd8464654025b66453757f/PAYEMS/meta.json', 'd71dc58201ac3cb850c01520c0df60da6f31d83287776370d82d47b6c20ec93d'
    yield 'news-d15.json', 'https://raw.githubusercontent.com/asqw77918/Perps-news/c9d2cb11780aa3a2c1526f62f9ff7754db61c7c0/data/news.json', '82b2014648adc54b82cd9dd8c2d6413cd99271ee1fe8977f061509bff7efdf24'
    yield 'news-recent.json', 'https://raw.githubusercontent.com/asqw77918/Perps-news/86f8fb5a52fc67378dd97c4c8de90d25b6a23081/data/news.json', 'd84bf914bdc7f8c5b4f6baa1ce274430ac0f2bfaf257b5be14581debae7322c9'
    yield 'swap-source.md', 'https://raw.githubusercontent.com/evirtz/us-swap-spread-strategies/28d86c6f39304a75f227a5101f7b8ad28bfc18f7/README.md', 'a21aea1f6917c4ce35156e1eba1cce556c0db7b4000691c0b3039c8d53a4b3be'
    yield 'evirtz-doc.md', 'https://raw.githubusercontent.com/evirtz/us-swap-spread-strategies/28d86c6f39304a75f227a5101f7b8ad28bfc18f7/data/README.md', '3f67ebdabe827c779b393964290a5cfbd21c8bd98bc9109405c3be00e3670419'
    yield 'swap.xlsx', 'https://raw.githubusercontent.com/evirtz/us-swap-spread-strategies/28d86c6f39304a75f227a5101f7b8ad28bfc18f7/data/raw/Rates_Swaps_Daily%20-%20With%20Libor.xlsx', 'a48bca97f41f87ab223b63d9f73e74f7537289f4aa44e807bd0edbc39f69f846'
    yield 'dtcc_2024.csv', 'https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/swap_tape/ledger_2024.csv', 'f03c1faa47d16eaf4e812b05acc970d6d2af58a41754fc7a54ffcd7cb73c5795'
    yield 'dtcc_2025.csv', 'https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/swap_tape/ledger_2025.csv', '5d601c9ad2bf71aa0c3e6b39f4b355d3a8ab7e8d4d2ef870ff1b21a462b5582e'
    yield 'dtcc_2026.csv', 'https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/swap_tape/ledger_2026.csv', 'c7398e85dd6cf863a3e5f201107d0b36a62927f9b2d41b0619b2853436c1dd0c'
    yield 'tape_README.md', 'https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/swap_tape/README.md', '0aae48ce7cc255d6e4153bc2e817713be2ebf57f84a115bdca9bac05b46e52e8'
    yield 'AAA10Y.csv', 'https://raw.githubusercontent.com/tejaspandya9598/sofr-swap-pnl-attribution/a4056430b5048db4f4cf8b32bc513bd7127ed1cb/data/fred/AAA10Y.csv', '5f6f7e639ff6460c4b218cc9b8e18eac498ddd87a83f7a0cb603ecfb9bfb9d9c'
    yield 'BAA10Y.csv', 'https://raw.githubusercontent.com/tejaspandya9598/sofr-swap-pnl-attribution/a4056430b5048db4f4cf8b32bc513bd7127ed1cb/data/fred/BAA10Y.csv', '4c370d627fb935d1d87abe56d5a62380f7fed7177fd196e591d07903dd70e332'
    yield 'issu2_fred_baa10y.csv', 'https://raw.githubusercontent.com/PaulReverre/market-gauges/55217f2a90fc7cba0b097c691925ae8a4be925b8/data/state/fred_baa10y.csv', 'd950f77b27d91840b3349d82b0b5b612e99b55fa9207742da4a52c9368226d42'
    yield 'ig3.csv', 'https://raw.githubusercontent.com/completegraph/DATA607FINAL/723965453209002c478a9f3f569144c3458f3b40/DATA/ICE%20BofAML%20US%20Corporate%20Master%20Option-Adjusted%20Spread-BAMLC0A0CM.csv', 'e62acfe2b52d084e554eb09090533fb8c6fb8cf3e46c11ccd10f2ac1fd9a8121'
    yield 'ig0.csv', 'https://raw.githubusercontent.com/hetbrahmbhatt56-a11y/Final-Project/533a583b4662d5ea08e592302733ee39b315f4d5/BAMLC0A0CM.csv', '46e2fddbec3a7723ea4f084f361598f4dcec1725d7de506e3fc150484a5cb97c'
    yield 'issu1_IG_OAS.csv', 'https://raw.githubusercontent.com/CL272/strategist-dashboard/74adc102501f5ac247cd9f0feb30bad88f48c981/archive/IG_OAS.csv', 'ab054452d484cf4f18c357ff90834cf2aff198334a79ddcd328674f1442a5d25'
    yield 'fred-notes.html', 'https://www.federalreserve.gov/econres/notes/feds-notes/default.htm'
    yield 'fed-research.html', 'https://www.federalreserve.gov/econres/feds/index.htm'
    yield 'credit.json', 'https://raw.githubusercontent.com/rrodrigoblanco/market-vitals-feed/84921e9e7739af239a888db5d69521e8d86f5072/credit.json', '844a4160eddd06c0f40a86198c440bcc2fbf193aab50adbb5bee489840467e66'
    yield 'extra_2026-12-14.json', 'https://raw.githubusercontent.com/asqw77918/Perps-news/05e280b21deff1c6fc080ee042ec98bad67f7a2f/data/news.json', '20eba5e2bace8f26aeb9cc1eb8495ab380e865f4bc4e996fb692a72c744401e4'
    yield 'extra_2026-12-21.json', 'https://raw.githubusercontent.com/asqw77918/Perps-news/f3cb631b24b903a45ec3b6447d109a339127e1b3/data/news.json', '95cb689b15e40e2b070d83ff0e38771840b5daa0f19bdab9fc38156767040620'
    yield 'extra_2026-12-27.json', 'https://raw.githubusercontent.com/asqw77918/Perps-news/fa25d2b6bfcae7420046ae9aac505c696850acca/data/news.json', 'e3b690b454493cd902df43647473415c069cf833f4fe0b4c3f5a20bd376295c9'
    yield 'bis_liftoff.html','https://www.bis.org/publications/uneasy-calm-awaiting-lift-off'
    yield 'annual.txt','https://raw.githubusercontent.com/Pabloballesteros1412/andramarkets-site/6c9c1dd5aa42d97ad75389a323b8c532663b2a74/data/reports/text/2026-222-ig-year-end.txt','dfadaac54a52a3fdd581941d6ec67ef6a05004666b5a80fd34bbd6d4abcbe38f'


def get(row):
    name,url=row[:2]
    f=ROOT/name
    meta=ROOT/(name+'.meta')
    if meta.exists():
        rec=json.loads(meta.read_text())
        assert rec['url']==url
        if rec['status']=='ok':
            assert sha256(f.read_bytes()).hexdigest()==rec['sha256']
        return rec
    rec=dict(file=name,url=url,fetched=datetime.now(timezone.utc).isoformat(),sha256='',status='')
    try:
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=95) as r:
            payload=r.read()
        rec['sha256']=sha256(payload).hexdigest()
        if len(row)>2:
            assert rec['sha256']==row[2],name
        rec['status']='ok'
        f.write_bytes(payload)
        print(name,len(payload),flush=True)
    except OSError as e:
        rec['status']=str(e)
        print(name,e,flush=True)
    meta.write_text(json.dumps(rec))
    return rec


def bulk(rows):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(get,rows))


def save(rows):
    with (OUT/'t07_sources.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__=='__main__':
    save(bulk(planned()))
