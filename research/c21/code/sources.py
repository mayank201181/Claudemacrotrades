"""Fetch public fixed inputs only. Source checksums are part of the output."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import subprocess
import requests
import pandas as pd
from design import ROOT

CACHE=ROOT/'.cache'
T=ROOT/'tables'
D=ROOT/'data'
RAW='https://raw.githubusercontent.com/'
STAGE='7347b50e9ea982b251341c058608c93cbc1b2d0a'
C19='eba8be1011363e3f2a1e04b293cc72281d870445'
C20='0f2aefc744891f269ef71faa49b48a39a5ffa1ae'
SOURCES={
    'macro.json':RAW+'wwm9213/finance-calendar/19915dd06784590e475c470ddb82bba0fcb57945/data/macro.json',
    'turk.json':RAW+'gunluk-raporlar/borsa-raporlari/7ed69eba31c2a35913f0c8b9ad2353cc98737ae2/data/ekonomik-takvim/2026-12-25.json',
    'strikes.csv':RAW+'loboramiro/Predicting-Labor-Actions-in-the-United-States/61a3f83020bef87591122ff6de7b95666d69cb04/data/strikes/strikes_raw.csv',
    'powell20180406a1.html':'https://www.federalreserve.gov/newsevents/speech/powell20180406a1.htm',
    'nfib_sbet_june_2026_real_layout.txt':RAW+'Yuyinzi/meowstreet/5a4bf3bc9c710a0ba8c22bee83b30447f60d80ad/tests/fixtures/nfib_sbet_june_2026_real_layout.txt',
    'nfib.xlsx':RAW+'davidallen02/small-business-optimism/3c72f7aa263e7ffee3036d787c7c9768a050f603/data.xlsx',
    'ff.csv':RAW+'amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv',
    'philly.xlsx':STAGE+':us_surveys/philly_realtime_payrolls.xlsx',
    'tv.csv':STAGE+':us_surveys/us_calendar_tradingview_20261226.csv',
    'reg.csv':C19+':research/c19/tables/timing.csv',
    'reg_sources.csv':C19+':research/c19/tables/regional_sources.csv',
    'c20first.csv':C20+':research/c20/tables/us_first_prints.csv',
    'mkt19.csv':C19+':research/c19/tables/market_sources.csv',
    'mkt20.csv':C20+':research/c20/tables/market_sources.csv',
    'live.csv':RAW+'LiveMacroEval/LiveMacroEval/ef52f2ce115ad3c8020ae591b04e60ec5a08ed2c/Results/market_surprise_capture_score/step_15_2_historical_preprocessing/field_releases.csv',
    'inv.csv':'https://api.github.com/repos/omarbesbes/Economic-Calendar-Scraper-Investing.com/contents/complete_direct_js_scraper_139237_events_20250816_174328.csv?ref=6e6b463ef1b3db163203d3d8ea08e0676de7f8ff',
    'investing-us-macro-consensus.json':RAW+'superpilot69/fred-us-macro-open-data/c3e2d4c79868ee516dc0ed111e1e4a28608a3a8b/data/investing-us-macro-consensus.json',
    'mfb.json':RAW+'QuarkFX/forex-economic-calendar/b465688a0e3763f8d195edf8a917c8875a2c4cc8/output/myfxbook_21days.json',
    'fxs.json':RAW+'catchymangos/-trmnl-fxstreet-calendar/5237c4af318320c5e09c36b146b7481c7e001de9/docs/calendar.json',
}
for file in ['us_nfp.json','us_adp.json','us_unemployment.json']:
    SOURCES[file]=RAW+'qweeqw231/macro-news/29b40426da76b64816debd1c8671b92ffdeaab8e/data/macro/events/'+file
for file in ['state_comments.parquet','fema_declarations.parquet','release_vintages.parquet']:
    SOURCES[file]=RAW+'omoissy/claims-radar/4e27b1f8a422b367c67d28ae90b8c36179b595a6/data/sample/'+file
for year in range(2020,2024):
    file=f'work-stoppages-{year}.json'
    SOURCES[file]=RAW+'jeremiak/us-work-stoppages/15753f650c2407b895bfad2a023f9e31203c378a/'+file


def save(df,name,folder=T):
    df.to_csv(folder/(name+'.csv'),index=False,float_format='%.12g')


def get(rec):
    name,url=rec
    dst=CACHE/name
    if dst.exists():
        body=dst.read_bytes()
    else:
        if url.startswith('https://'):
            headers={'Accept':'application/vnd.github.raw+json'} if 'api.github.com' in url else {}
            res=requests.get(url,headers=headers,timeout=90)
            res.raise_for_status()
            body=res.content
        else:
            body=subprocess.check_output(['git','show',url],cwd=ROOT)
        dst.write_bytes(body)
    return dict(file=name,source=url,sha256=sha256(body).hexdigest(),bytes=len(body),as_of='2026-12-26')


def prepare():
    for path in (CACHE,T,D):
        path.mkdir(exist_ok=True)
    get(('reg_sources.csv',SOURCES['reg_sources.csv']))
    extra=pd.read_csv(CACHE/'reg_sources.csv')
    for r in extra[extra.file.str.startswith('yiyou')].itertuples():
        SOURCES[r.file]=r.source
    with ThreadPoolExecutor(4) as pool:
        snap=pd.DataFrame(pool.map(get,SOURCES.items()))
    if (T/'sources.csv').exists():
        old=pd.read_csv(T/'sources.csv')
        same=snap.merge(old,on='file',validate='1:1')
        assert same.sha256_x.eq(same.sha256_y).all(), 'Pinned input changed'
    save(snap,'sources')


if __name__=='__main__':
    prepare()
