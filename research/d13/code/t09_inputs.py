"""D13 India. Curated announcement dates and public daily series only."""
from datetime import datetime,timezone
import calendar
import hashlib
import io
import json
import zipfile
from urllib.request import Request,urlopen

import numpy as np
import pandas as pd

from common import get, yahoo, CACHE, DATES, ROOT
from clocks import EXR, ecb, usd_cross
from event_stats import save
from states import rates
from t08_events import wire, daily

WORK = ROOT/'.cache'/'t09'
WORK.mkdir(parents=True,exist_ok=True)
DATA = ROOT/'data'
RAW = 'https://raw.githubusercontent.com/'
IN = RAW+'aswinv90/indian-market-historical-data/c9df03b57263497ff7125e2aa8f61a7a27e457fb/'
BOND = RAW+'siddkanodia-1994/nifty-macro-dashboard/550b5aafe4771ad4c595c44cb902999ed4ff8bb7/data/byey.json'
NIFTY = RAW+'nishanthreddyr24-netizen/nifty50-volatility-var/8153d4ad65878f669891597afb76aedcd596b7d0/data/processed/nifty50_nse_1990_2026.csv'
VIX = RAW+'shrirang73/macf242/91c262b09cad4d845cf76ba4eea2e16b28ef15eb/data/inputs/indiavix.csv'
VIX2 = RAW+'manish-cr/data-science-projects/a95af032aeb17a25040fbc2606ce09d1e01b8130/India%20Nifty%20Indicies/data/INDIAVIX.csv'
SPEECH = RAW+'SairajPany/Analysis-of-80-Indian-Union-Budget-speeches--1947-2026--using-Text-Analytics/6847d8bbe69715bf748fbb5f1b9dd8308316e183/24030302045_CSV%20OUTPUTS%20AND%20FILES/all_budgets.csv'
SP24 = RAW+'prasad11s/india-budget-intelligence/754e03504fb28dde30420f2674b65b93456e607f/src2.0/dev/extraction_comparison/output/all_speeches/bs2024_25%28I%29.json'
DATES14 = RAW+'dhruvkmhadeshwar-web/Indian-Macro-Event-Study/09203d35e0c822a24582749d964e95230bc51b2f/budget_events.csv'
ET = RAW+'coderishabh11/Media-Bias-Analysis-in-Indian-News-Articles/45b87abfbfa8fa3ae605dfa2b9504e38fa8c5298/economic_times_articles_2020_to_2024.zip'
ALLDATES = RAW+'akshitaaa11/arth-drishti/0f8daadb3bbefbe4516937b499aa7aaff180cacc/budget_data/budget_data/config/budget_events.csv'
FLOWBASE = RAW+'kksimsr/macro-data-cache/55a1c54d6a1b122a699d80a1a1900ec74a9d7534/data/india/'
CITI20 = RAW+'firobeid/Language-Models-Research/b5396b7f6443e9080a7657152c336d0b6f9f3ad8/ByteLevelLanguageModelDevelopment/new_headlines.csv'
AUDIT = []


def read(url, name):
    p = WORK/name
    meta = WORK/(name+'.meta')
    if not p.exists():
        with urlopen(Request(url,headers={'User-Agent':'D13 budget dates'}),timeout=80) as response:
            b=response.read()
        p.write_bytes(b)
        meta.write_text(json.dumps(dict(url=url,accessed=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                                         sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))))
    rec=json.loads(meta.read_text())
    assert rec['url']==url and rec['sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    return p,rec


def cached(url,name):
    b=get(url,name)
    return io.BytesIO(b),json.loads((CACHE/(name+'.json')).read_text())


def inspect(x,source,series,clock):
    assert x.index.is_unique and x.index.is_monotonic_increasing
    marks={str(d.date()): x[d] if d in x and pd.notna(x[d]) else 'blank' if d in x else 'absent' for d in DATES}
    AUDIT.append(dict(series=series,clock=clock,first=x.first_valid_index(),last=x.last_valid_index(),
                      n=x.count(),blanks=x.isna().sum(),**marks,**source))


def history():
    AUDIT.clear()
    # Nifty's long NSE archive includes special weekend sessions missed on Yahoo.
    local = ROOT/'.cache'/'t05'/'nifty_full.csv'
    if local.exists():
        digest = hashlib.sha256(local.read_bytes()).hexdigest()
        assert digest=='9cc2bd2e6752602523a8d6406e0fdf9e5d32ecf73d772a528f49fa17af555a5a'
        record=dict(url=NIFTY,sha256=digest,accessed='2026-12-27 UTC by t05')
    else:
        local,record=read(NIFTY,'nifty.csv')
    source = pd.read_csv(local,parse_dates=['Date'],index_col='Date').Close
    inspect(source,record,'Nifty 50 archive','NSE trading date')
    more = yahoo('^NSEI').close
    inspect(more,json.loads((CACHE/'y_^NSEI_1d.json').read_text()),'^NSEI','Kolkata date')
    diff=(source-more).abs()
    assert diff.count()>=4600 and diff.max()<.001
    nifty=pd.concat([source,more[more.index>source.index[-1]]],verify_integrity=True)
    inspect(nifty,dict(url='Nifty archive then ^NSEI'),'Nifty','NSE close')
    # Preserve every date of the equity schedule. A source can fill only an identical date.
    p,r=read(VIX,'shrirang73_indiavix.csv')
    mask=pd.read_csv(p,index_col=0,parse_dates=True)
    inspect(mask.close,r,'India VIX archive','Yahoo plus NSE corrections and fills')
    p,r=read(VIX2,'manish-cr_INDIAVIX.csv')
    early=pd.read_csv(p,index_col='Date',parse_dates=True).Close
    inspect(early,r,'India VIX cross-check','Indian date')
    vy=yahoo('^INDIAVIX').close
    inspect(vy,json.loads((CACHE/'y_^INDIAVIX_1d.json').read_text()),'^INDIAVIX','Kolkata date')
    idx=nifty.index[nifty.index>=vy.index.min()]
    vol = mask.close.reindex(idx).fillna(early).fillna(vy)
    # Build a sensitivity panel using the higher-precision early NSE file.
    # Pre-2011 observations can differ materially from the Yahoo history.
    compare=pd.DataFrame(dict(primary=vol,alternate=early.reindex(idx).fillna(vol)))
    compare['substituted']=early.reindex(idx).notna()
    save(compare.loc[compare.substituted].rename_axis('date'),WORK/'vix_precision.csv',True)
    patch = pd.DataFrame(dict(yahoo=vy.reindex(idx),composite=vol))
    patch['source']=mask.source.reindex(idx)
    patch.loc[patch.source.isna() & patch.composite.notna() & patch.yahoo.isna(),'source']='NSE archive 2'
    patch.loc[patch.composite.isna(),'source']='unknown'
    patch=patch.loc[patch.yahoo.isna() | patch.source.isin(['nse_fill','nse_correction'])]
    save(patch.rename_axis('session'),DATA/'t09_vix_checks.csv',True)
    inspect(vol,dict(url='India VIX archive then cross-check then ^INDIAVIX'),'India VIX','NSE dates')
    p,r=cached(IN+'data/MACRO/in10y_bond_yield.csv','in9_in10y_bond_yield.csv')
    old=pd.read_csv(p,index_col='Date',parse_dates=True).Close
    inspect(old,r,'India 10y history','Vendor date, yield %')
    p,r=cached(BOND,'rates_siddkanodia-1994_byey.json')
    fresh=pd.DataFrame(json.load(p)).set_index('date')
    fresh.index=pd.to_datetime(fresh.index)
    tail=100*fresh.bondYield
    inspect(tail,r,'India 10y update','Archive date, yield %')
    diff=(tail-old).abs()
    assert diff.count()>=1600 and diff.max()<.04
    # All Nifty weekdays after the historical yield cutoff have a quote.
    update=tail[tail.index>old.index[-1]]
    assert update.index.equals(nifty.index[(nifty.index>old.index[-1]) & (nifty.index.weekday<5)])
    bond=pd.concat([old,update],verify_integrity=True)
    inspect(bond,dict(url='India 10y history then update'),'India 10y','Yield %, changes in bp')
    fx=ecb()
    for k in ('USD','INR'):
        inspect(fx[k],dict(url=EXR),'ECB '+k,'ECB reference date')
    rupee=usd_cross('INR')
    inspect(rupee,dict(url=EXR),'USDINR','ECB INR per EUR / USD per EUR on reference date')
    rates()
    r=json.loads((CACHE/'US2Y.audit').read_text())
    AUDIT.append(dict(series='US 2y',clock='US Treasury date',first=pd.Timestamp(r['first']),
                      last=pd.Timestamp(r['last']),n=r['prints'],blanks=r['null_rows'],
                      url='See t04_sources.csv and t04_receipts.csv',**{str(d.date()):r[str(d.date())] for d in DATES}))
    p,r=cached(IN+'data/FLOWS/fpi_monthly_history.csv','in9_fpi_monthly_history.csv')
    flows=pd.read_csv(p)
    assert flows.Source.eq('NSDL').all()
    flows.index=pd.to_datetime(flows.Year.astype(str)+'-'+flows.Month,format='%Y-%B')+pd.offsets.MonthEnd(0)
    assert flows.index.equals(pd.date_range('2005-01-31','2026-03-31',freq='ME'))
    assert ((flows.Equity_Net_Cr+flows.Debt_Net_Cr-flows.Total_Net_Cr).abs()>1).sum()==101
    inspect(flows.Equity_Net_Cr,r,'FPI equity net','Calendar month-end label, INR crore')
    p,r=read(FLOWBASE+'fpi_nsdl_history.csv','kksimsr_fpi_nsdl_history.csv')
    combined=pd.read_csv(p,index_col=0)
    combined.index=pd.to_datetime(combined.index,format='%Y-%m')+pd.offsets.MonthEnd(0)
    p,r2=read(FLOWBASE+'fpi_flows_monthly.csv','kksimsr_fpi_flows_monthly.csv')
    recent=pd.read_csv(p,index_col=0)[['equity','total']]
    recent.index=pd.to_datetime(recent.index,format='%Y-%m')+pd.offsets.MonthEnd(0)
    for k in ['equity','total']:
        col=k+'_INRcr'
        inspect(combined[col],r,'NSDL '+k,'Calendar month-end label, INR crore')
        inspect(recent[k],r2,'NSDL '+k+' extension','Calendar month-end label, INR crore')
        assert recent.loc['2026-01-31',k]==combined.loc['2026-01-31',col]
        combined.loc[recent.index.intersection(combined.index),col]=recent.loc[recent.index.intersection(combined.index),k]
    recent.columns=combined.columns
    combined=pd.concat([combined,recent.loc[recent.index>combined.index.max()]],verify_integrity=True)
    combined['crosscheck_equity']=flows.Equity_Net_Cr
    save(pd.DataFrame(AUDIT),DATA/'t09_sources.csv')
    return dict(USDINR=rupee,India10y=bond,Nifty=nifty,IndiaVIX=vol),combined


def calendar_events(flows):
    """Speech dates and public tape evidence. Compare borrowing on a transparent sparse subset."""
    p,_=read(SPEECH,'SairajPany_all_budgets.csv')
    transcripts=pd.read_csv(p)
    script={int(y):' '.join(g.para_text) for y,g in transcripts.groupby('year') if y>=2005}
    p,_=read(DATES14,'dhruvkmhadeshwar-web_budget_events.csv')
    dates=pd.read_csv(p,parse_dates=['date'])
    early=['20050228','20060228','20070228','20080229','20090216','20090706',
           '20100226','20110228','20120316','20130228']
    out=pd.concat([pd.DataFrame(dict(date=pd.to_datetime(early,format='%Y%m%d'),
                       budget_type=['interim' if t=='20090216' else 'full' for t in early])),dates])
    out=out.set_index('date').sort_index()
    assert len(out)==26 and out.index.is_unique
    out['speech_source']=np.where(out.index.year>=2014,DATES14,SPEECH)
    out['locator']='Speech opening'
    out.loc['2014':,'locator']='Dated calendar row'
    for day,pos in [('20080229',653),('20090216',1374)]:
        out.loc[pd.Timestamp(day),['speech_source','locator']]=[wire(day),f'Reuters headline #{pos}']
    for t in out.index[out.speech_source==SPEECH]:
        assert f'{calendar.month_name[t.month]} {t.day}, {t.year}' in script[t.year][:4000]
    votes={2009:'2009-05-16',2014:'2014-04-07',2019:'2019-05-23',2024:'2024-06-04'}
    out['election_year']=out.index.year.isin(votes)
    out['election_source']=[daily(votes[t.year]) if t.year in votes else '' for t in out.index]
    out['stage']=np.select([out.budget_type.eq('interim'),out.election_year],['interim','post-election'],default='ordinary')
    out['prior_month']=out.index-pd.offsets.MonthEnd(1)
    p,_=read(ALLDATES,'akshitaaa11_budget_events.csv')
    verify=pd.read_csv(p,index_col='presented_on',parse_dates=True)
    assert out.index.equals(verify.index)
    assert (out.election_year==verify.is_election_year).all() and (out.budget_type==verify.budget_type).all()
    out['second_calendar']=ALLDATES
    vals=flows.reindex(out.prior_month)
    assert (vals.equity_INRcr-vals.crosscheck_equity).abs().max()<=1
    assert (np.sign(vals.equity_INRcr)==np.sign(vals.crosscheck_equity)).all()
    out['equity_net_INR_crore']=vals.equity_INRcr.values
    out['total_net_INR_crore']=vals.total_INRcr.values
    assert out.equity_net_INR_crore.notna().all()
    p,_=read(SP24,'prasad11s_bs2024_25(I).json')
    assert '14.13' in json.loads(p.read_bytes())['pages'][27]['text']
    p,_=read(ET,'coderishabh11_economic_times_articles_2020_to_2024.zip')
    with zipfile.ZipFile(p) as z:
        titles=z.read(z.namelist()[0]).decode('utf-8')
    for key in ['97242196.cms,2023-01-23','107110165.cms,2024-01-24','89270337.cms,2022-02-01',
                '96939480.cms,2023-01-12','107332546.cms,2024-02-02','88999618.cms,2022-01-20']:
        assert key in titles
    actual={
        '2009-07-06':(4.51,wire('20090706'),'Reuters #2282'),
        '2016-02-29':(6.,wire('20160301'),'Reuters next-day #1043'),
        '2021-02-01':(12.,SPEECH,'Speech, approximate'),
        '2022-02-01':(14.95,ET,'Economic Times #89270337'),
        '2023-02-01':(15.4,SPEECH,'Speech, gross market borrowings'),
        '2024-02-01':(14.13,SP24,'Interim speech paragraph 85'),
        '2024-07-23':(14.01,SPEECH,'Full speech paragraph 113'),
        '2025-02-01':(14.82,SPEECH,'Speech, gross market borrowings'),
        '2026-02-01':(17.2,SPEECH,'Speech, gross market borrowings')}
    # Separate verified preview. No assignment without an initial gross announcement.
    archive=ROOT/'.cache/t06/firo.csv'
    if not archive.exists():
        archive,_=read(CITI20,'firobeid_new_headlines.csv')
    text=archive.read_bytes()
    assert hashlib.sha256(text).hexdigest()=='c6ca184681012bd4f85f6e2973d4ab2ab8bb62b1d82e4fe6d054f38c24c088c3'
    item=text.splitlines()[229835]
    assert item.startswith(b'2020-01-17') and b'India May Gross Borrow INR7.8 Tln Next FY' in item and b'Citi' in item
    assert 'net market borrowings for the year 2019-20' in script[2020]
    forecasts={
        '2011-02-28':(4.5,'2011-02-22',wire('20110222'),'Reuters preview #4365, basis unclear, excluded'),
        '2020-02-01':(7.8,'2020-01-17',CITI20,'Citi line 229836, gross, initial gross programme unverified, excluded'),
        '2023-02-01':(16.0,'2023-01-23',ET,'Economic Times #97242196, record annual central borrowing, gross basis unconfirmed, excluded'),
        '2024-02-01':(15.3,'2024-01-24',ET,'Economic Times #107110165, SBI Research gross')}
    for k,(v,src,note) in actual.items():
        out.loc[k,'gross_INR_trn']=v
        out.loc[k,'gross_source']=src
        out.loc[k,'gross_locator']=note
    for k,(v,date,src,note) in forecasts.items():
        out.loc[k,'forecast_INR_trn']=v
        out.loc[k,'forecast_date']=date
        out.loc[k,'forecast_source']=src
        out.loc[k,'forecast_locator']=note
    out['fiscal_year_ending']=out.index.year+1
    out['forecast_comparable']=out.index==pd.Timestamp('2024-02-01')
    out['gap_INR_trn']=(out.gross_INR_trn-out.forecast_INR_trn).where(out.forecast_comparable)
    out['classification']=np.select([out.gap_INR_trn>0,out.gap_INR_trn<0,out.gap_INR_trn==0],
                                    ['above','below','met'],default='unknown')
    # Both FY24 previews lack explicit gross scope. No arithmetic on either.
    out.loc['2023-02-01','earlier_forecast_INR_trn']=14.8
    out.loc['2023-02-01','earlier_locator']='Economic Times #96939480, ICRA 2023-01-12, gross basis unconfirmed, excluded'
    cal=RAW+'shivasaikuduka28-spec/quantscreener/b5a3f014f233926f918ff54681308e4462adedce/quantscreener/data/events.py'
    p,_=read(cal,'shivasaikuduka28-spec_events.py')
    assert '_in("2027-02-01", "11:00", "Union Budget", "budget")' in p.read_text()
    save(out,DATA/'t09_budgets.csv',True)
    return out
