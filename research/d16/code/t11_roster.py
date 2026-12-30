"""Japanese auction universe and BOJ dates. No auction-day market data read here."""
from pathlib import Path
from datetime import datetime, UTC
from hashlib import sha256
from io import BytesIO,TextIOWrapper
from zipfile import ZipFile
import csv

from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests
import xlrd

from common import C12, INPUTS, blob

D = Path(__file__).resolve().parents[1]
OUT = D/'details'
CACHE = D/'.cache'/'t11'
END = pd.Timestamp('2026-12-29')
C27 = '4a10de3a9f53ac256c8c67fccc5097e8358c1712'
MOF = 'https://www.mof.go.jp/english/policy/jgbs/'
CAL = MOF+'auction/calendar/'
RATES = MOF+'reference/interest_rate/'


def urls():
    c = pd.read_csv(BytesIO(blob(C27,'research/c27/inputs/jgb_extension_audit.csv')))
    old = pd.read_csv(BytesIO(blob(C27,'research/c27/inputs/jgb_sources.csv'))).set_index('series')
    return {'auction.xls':MOF+'auction/past_auction_results/Auction_Results_for_JGBs.xls',
            'dec26.html':CAL+'2612e.htm', 'jan27.html':CAL+'2701e.htm',
            'dec26_10.html':CAL+'eresul/eresul20261203.htm', 'dec26_30.html':CAL+'eresul/eresul20261208.htm',
            'jan27_10.html':CAL+'announcement/auct20261228ea.htm', 'jan27_30.html':CAL+'announcement/auct20261228eb.htm',
            'bis.zip':'https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip',
            'reference.html':RATES+'qa.htm', 'long.csv':RATES+'historical/jgbcme_all.csv',
            'short.csv':RATES+'jgbcme.csv', 'jpyields.csv':'https://www.mof.go.jp/jgbs/reference/interest_rate/jgbcm.csv',
            'ose.csv':c.fork.iloc[0], 'oldose.csv':old.loc['dated','source'],
            **{f'alt{k}.csv':f'https://raw.githubusercontent.com/TerryJDeveau/ratesplot/f5ca2668fefae9beaf88da33e6a4b85eabb16826/ratesplot/data/mof/{k}Y.csv' for k in [2,10,30]}}


def receipts():
    receipt = OUT/'t11_sources.csv'
    CACHE.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True)
    records = []
    for name,url in urls().items():
        path = CACHE/name
        if not path.exists():
            r = requests.get(url,timeout=90,allow_redirects=False)
            assert r.status_code==200,(name,r.status_code)
            path.write_bytes(r.content)
        records.append(dict(name=name,url=url,sha256=sha256(path.read_bytes()).hexdigest(),
                            retrieved_utc=datetime.fromtimestamp(path.stat().st_mtime,UTC).isoformat(timespec='seconds')))
    for rev,file in [(C12,'research/c12/events.csv'),(INPUTS,'us_surveys/nonus_calendar_tradingview_20261226.csv'),
                     (INPUTS,'jp/mof_jgb_yields.csv'),(C27,'research/c27/inputs/jgb_extended.csv.gz')]:
        records.append(dict(name=file,url=f'https://github.com/mayank201181/Claudemacrotrades/blob/{rev}/{file}',
                            sha256=sha256(blob(rev,file)).hexdigest(),retrieved_utc='2026-12-30'))
    q = pd.DataFrame(records)
    if receipt.exists():
        old = pd.read_csv(receipt)
        pd.testing.assert_frame_equal(q[['name','url','sha256']],old[['name','url','sha256']])
    else:
        q.to_csv(receipt,index=False)


def html(name):
    return BeautifulSoup((CACHE/(name+'.html')).read_text(), 'html.parser')


def header(day,tenor):
    tr, = [x for x in html(day).select('tr') if any(c.get_text(strip=True).lower().startswith(f'{tenor}-year') for c in x.select('td'))]
    direct = day+'_'+str(tenor)
    assert urls()[direct+'.html'] in [a.get('href') for a in tr.select('a')]
    return pd.Timestamp(tr.select('td')[0].get_text(strip=True)), html(direct)


def clean(x):
    if x in ('','―','-','－'):
        return np.nan
    return float(str(x).replace(',','').replace('%',''))


def select():
    book = xlrd.open_workbook(str(CACHE/'auction.xls'))
    cols = ['issue','date','issue_date','maturity','coupon','offered_bn','bids_bn','accepted_bn',
            'avg_price','avg_yield','low_price','high_yield','source','tenor']
    rows, next_month = [], []
    for t in [10,30]:
        sheet = book.sheet_by_name(f'{t}年債')
        assert sheet.cell_value(3,1)=='Auction Date'
        assert 'Competitive Bids' in sheet.cell_value(3,6) and '100 million' in sheet.cell_value(4,6)
        for i in range(5,sheet.nrows):
            a = sheet.row_values(i)
            if not isinstance(a[1],float):
                assert not any(a[:12]),(t,i,a)
                continue
            dt, issue_dt, maturity = [pd.Timestamp(xlrd.xldate_as_datetime(n,book.datemode)) for n in a[1:4]]
            if not pd.Timestamp('2005-01-01')<=dt<pd.Timestamp('2026-12-01'):
                continue
            rows.append([int(a[0]),dt,issue_dt,maturity,clean(a[4]),*[clean(v)/10 for v in a[5:8]],
                         *[clean(v) for v in a[8:12]],f'auction.xls {t}年債 row {i+1}',t])
        dt, d = header('dec26',t)
        a = [x.get_text(' ',strip=True) for x in d.select('tr')[-1].select('td')]
        assert a[0]==f'{t}-Year' and dt==pd.Timestamp(a[2])
        rows.append([int(a[1]),dt,pd.Timestamp(a[3]),pd.Timestamp(a[4]),clean(a[5]),np.nan,*[clean(a[i]) for i in [6,7,11,12,8,9]],
                     f'dec26_{t}.html',t])
        dt, p = header('jan27',t)
        fields = [tr.select('td')[-1].get_text(strip=True) for tr in p.select('tr') if len(tr.select('td'))==2 and tr.get_text(strip=True)]
        assert 'December 28, 2026' in p.get_text() and dt==pd.Timestamp(fields[0])
        next_month.append(dict(tenor=t,announced='2026-12-28',date=dt,issue_date=pd.Timestamp(fields[1]),
                               maturity=pd.Timestamp(fields[2]),approx_bn=clean(fields[3].split()[1]),
                               source=f'jan27_{t}.html'))
    a = pd.DataFrame(rows,columns=cols).sort_values(['date','tenor']).reset_index(drop=True)
    assert a.date.is_unique and (a.date < a.issue_date).all()
    assert ((a.maturity-a.date).dt.days/365.25-a.tenor).abs().max()<1.5
    assert (a.accepted_bn>0).all() and (a.bids_bn>=a.accepted_bn).all()
    a['cover'] = a.bids_bn/a.accepted_bn
    a['tail_sen'] = ((a.avg_price-a.low_price)*100).round(4)
    a['tail_bp'] = ((a.high_yield-a.avg_yield)*100).round(4)
    assert a.tail_bp.dropna().ge(0).all() and a.tail_sen.dropna().ge(0).all()
    a['month'] = a.date.dt.to_period('M')
    assert not a.duplicated(['tenor','month']).any()
    months = pd.period_range('2005-01','2026-12',freq='M')
    cal = a.pivot(index='month',columns='tenor',values='date').reindex(months)
    assert cal[10].notna().all() and cal[30].notna().sum()==214
    assert cal.loc['2014':,30].notna().all()
    assert list(cal.index[(cal.index.month==1)&cal[30].isna()].astype(str))==['2005-01','2010-01']
    assert a.groupby('tenor').tail_bp.count().to_dict()=={10:264,30:205}
    assert a[a.tail_bp.isna()].date.max()==pd.Timestamp('2007-01-18')
    cal.columns=['10y_auction','30y_auction']
    cal.to_csv(OUT/'t11_calendar.csv',index_label='month')
    pd.DataFrame(next_month).to_csv(OUT/'t11_schedule.csv',index=False)
    return a


def hikes():
    meetings = pd.read_csv(BytesIO(blob(C12,'research/c12/events.csv')),usecols=['kind','bank','date','action'])
    selected = meetings[(meetings.kind=='decision') & (meetings.bank=='BoJ') & meetings.date.between('2004-11-01','2026-10-31')]
    assert selected.date.is_unique and selected.date.max()=='2026-10-30'
    decisions = selected.loc[selected.action.eq('hike'),'date'].tolist()
    tv = pd.read_csv(BytesIO(blob(INPUTS,'us_surveys/nonus_calendar_tradingview_20261226.csv')))
    dec = tv[(tv.country=='JP') & tv.title.eq('Interest Rate') & tv.date.str.startswith('2026-12-18')]
    assert len(dec)==1 and float(dec.actual.iloc[0])>float(dec.previous.iloc[0])
    decisions += [dec.date.iloc[0][:10]]
    # BIS independent check of the entire policy-change sequence.
    with ZipFile(CACHE/'bis.zip') as z:
        with z.open(z.namelist()[0]) as f:
            series = {r[5]:float(r[6]) for r in csv.reader(TextIOWrapper(f,encoding='utf8'))
                      if r[3]=='D: Daily' and r[4]=='JP: Japan' and '2004-10-01'<=r[5]<='2026-12-29' and r[6]}
    jp = pd.Series(series).sort_index()
    eff = jp[jp.diff().gt(.001)]
    assert jp.index.max()=='2026-12-21'
    dates = pd.DatetimeIndex(decisions)
    lag = (pd.DatetimeIndex(eff.index)-dates).days
    assert len(eff)==len(decisions)==9 and min(lag)>=0 and max(lag)<=7
    out = pd.DataFrame(dict(decision=dates,effective=eff.index,bis_rate_pct=eff.values,
                            source=['C12']*(len(dates)-1)+['TradingView / codex-inputs']))
    out.to_csv(OUT/'t11_boj.csv',index=False)
    return dates


def main():
    receipts()
    a = select()
    moves = hikes()
    a['hike_2m'] = [((moves>=d-pd.DateOffset(months=2)) & (moves<d)).any() for d in a.date]
    file = OUT/'t11_auctions.csv'
    a.to_csv(file,index=False,float_format='%.10g')
    print(a.groupby(['tenor',a.date.dt.month.eq(1),'hike_2m']).size())
    print(sha256(file.read_bytes()).hexdigest())


if __name__=='__main__':
    main()
