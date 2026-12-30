"""Pin permitted public archives. Keep fetched documents in ignored local cache."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import quote
from hashlib import sha256
import csv
import json


D=Path(__file__).resolve().parents[1]
OUT=D/'details'
C=D/'.cache/t12'
C.mkdir(parents=True,exist_ok=True)
RAW='https://raw.githubusercontent.com/'
LIQ='RianMehta21/hkd-peg-analysis/6ec881f532872c3159375aebb5b27771b161a2f2/'
HK20='Heidi0801/hibor-dashboard/9155beb41eddddf93ceb869a50ef7f14f565519d/'
LONG='GZ-November/urop-hk-ipo/d7acc2d50f324ba3496c2d86c4c7448f38ad669e/analysis/out/overview_extensions/'
RP='TerryJDeveau/ratesplot/8e1c86180ca5d3fd34f29b8675ff94ce6bd9ee57/ratesplot/data/'


HKREST='hujiahao30139-git/hk-property-tracker/'
VINTAGE=['d14e0a38807883dd979ad40fb18cc0a16bd020b8', '67af4c21e48a5f1dc1fecf9c0459d742070a929e', 'cf486d14b87d9c93447833cd444835084addec00', 'a965f81e76a5e552d3b73906becd972de7afefb2', '0a362ee7563fd01ff4f997d07f76762db0090248', 'f29c6dc7ae2f0c5e59df09aef0103264864e8a43']


VINTAGE += ['ca44bca1ee2204ca1104611cd98b12dd3cb96940', '06aeed25d33aeb6d58f42f07a099100c23df1352', 'b44385e6d8dfc2a93c84fdcb8c3896faa3e5b815']


def sources():
    yield 'indicator.txt',RAW+HKREST+VINTAGE[0]+'/proppulse/indicators.py'
    for rev in VINTAGE:
        yield 'market_'+rev[:7]+'.json',RAW+HKREST+rev+'/market_data.json'
    for name,path in [
            ('novhibor.csv','angiefung117-rgb/hk-property-hibor-analytics/59853807164106aeb3ff489f8f6cb585f83c8d8c/data/raw/hibor_daily_raw.csv'),
            ('chris.json','christyppn/investment-dashboard1/a15c123924e6d4c1013d01bea0834c62596fad31/data/hibor_rates.json'),
            ('chris.txt','christyppn/investment-dashboard1/a15c123924e6d4c1013d01bea0834c62596fad31/data/sync_data.py'),
            ('hkab.txt','ericzjchen/hibor/928f038bf5e011eaacbcc95fd7b9867fc4d48163/scripts/update_hkab_hibor.py'),
            ('rent.json','LoHK2016/ECON3086-RentOrOwn/ba9142c38aa46ce830d68c7122b6b05365b4e4ce/data/2026-12-29/snapshot.json'),
            ('sora.csv','numbers-sg/data/3765d9451d417872834261f1204cd60a70943c10/datasets/sora/sora.csv'),
            ('sora.md','numbers-sg/data/3765d9451d417872834261f1204cd60a70943c10/datasets/sora/README.md'),
            ('sora2.csv','foooooooooooooooooooooooooootw/sora-analysis/ee08e92a4734a6f03ff564e957ec8c1fbdb89461/Domestic%20Interest%20Rates.csv'),
            ('liquidity_source.txt',LIQ+'scripts/get_liquidity.py'),
            ('liquidity.csv',LIQ+'data/liquidity.csv'),('liquidity.md',LIQ+'readme.md'),
            ('hibor20.csv',HK20+'hibor_overnight_20y.csv'),('hibor20.txt',HK20+'fetch_hibor.py'),
            ('hibor_long.csv',LONG+'clean_hkma_hibor_daily_1993_2026.csv'),
            ('hibor.xls',LONG+'hkma_T060303_daily.xls'),
            ('ipo.csv',LONG+'clean_33y_macro_144a_hibor_panel.csv'),
            ('liquidity_check.json','Rcorange29/hkma-financial-monitor/5daffb08866bac34518f0a333f06fc43bd642cb0/data/raw/interbank_daily__offset-0.json'),
            ('hkab.json','ericzjchen/hibor/928f038bf5e011eaacbcc95fd7b9867fc4d48163/api/hkab_hibor.json'),
            ('DFF.csv',RP+'fred/DFF.csv')]:
        yield name,RAW+path
    for day in ('03','04','05'):
        yield f'rent{day}.json',RAW+'LoHK2016/ECON3086-RentOrOwn/ba9142c38aa46ce830d68c7122b6b05365b4e4ce/data/2026-12-'+day+'/snapshot.json'
    for day in ('2023-04-17','2023-05-08','2023-05-09','2023-11-06','2023-11-07','2023-11-22'):
        yield 'sg'+day+'.csv',RAW+'jeremychia/singapore-parliament-hansards/62fd357c3048a4d4d7517b2b9aa65352de2995b4/code_output/'+day+'-speeches.csv'
    for book in ['fomc19851217gbpt219851211','fomc19851217bluebook19851213','fomcropa19851217','FOMC19851217material','FOMC19851217meeting','FOMC19860212meeting']:
        yield book+'.pdf','https://www.federalreserve.gov/monetarypolicy/files/'+book+'.pdf'
    yield 'h10panel.zip','https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip'
    yield 'estr.csv','https://data-api.ecb.europa.eu/service/data/EST/B.EU000A2X2A25.WT?startPeriod=2019-10-01&endPeriod=2026-12-29&format=csvdata'
    yield 'EURUSD.json','https://query1.finance.yahoo.com/v8/finance/chart/EURUSD%3DX?interval=1h&range=729d'
    yield 'rba.csv','https://www.rba.gov.au/statistics/tables/csv/f1-data.csv'
    yield 'IUDSOIA.csv',('https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes'
                       '&Datefrom=01/Jan/2005&Dateto=29/Dec/2026&SeriesCodes=IUDSOIA&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N')
    yield 'fsr24.pdf','https://www.federalreserve.gov/publications/files/financial-stability-report-20240419.pdf'
    yield 'fsr24nov.pdf','https://www.federalreserve.gov/publications/files/financial-stability-report-20241122.pdf'
    for sym,rev in [('USDHKD','5d175bf4253aed1975ce20eafb13dddf021f081f'),
                    ('USDSGD','6242d3f83b035e8a193c9d7e7e2d137d9e5850bf'),
                    ('GBPUSD','8d799c3d364597a6d1c4d706ca4b9953d18ade67')]:
        key=f'OANDA_{sym}_{sym}'
        for y in (2000,2010,2020):
            fname=f'{key}_D_{y}-01-01_to_{y+9}-12-31.parquet'
            yield fname,RAW+f'bunqii/{key}/{rev}/D/{fname}'
        ticker=sym[3:] if sym.startswith('USD') else sym
        yield sym+'.json','https://query1.finance.yahoo.com/v8/finance/chart/'+ticker+'%3DX?interval=1h&range=729d'


def fetch(pair):
    name,url=pair
    f=C/name
    try:
        if not f.exists():
            with urlopen(Request(url,headers={'User-Agent':'D16 public research'}),timeout=100) as r:
                data=r.read()
            f.write_bytes(data)
        print(name,f.stat().st_size,flush=True)
        return [name,datetime.fromtimestamp(f.stat().st_mtime,timezone.utc).isoformat(timespec='seconds'),
                sha256(f.read_bytes()).hexdigest(),url,'']
    except Exception as err:
        print(name,err,flush=True)
        return [name,'','',url,str(err)]


if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool,(OUT/'t12_sources.csv').open('w') as f:
        rows=csv.writer(f,lineterminator='\n')
        rows.writerow(['file','fetched_utc','sha256','url','error'])
        rows.writerows(pool.map(fetch,sources()))
