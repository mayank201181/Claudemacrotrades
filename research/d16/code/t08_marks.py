"""Align US funding, H.4.1 stocks, actual bill quotes and spot clocks.

D05's NY Fed archive is the calendar authority through 15 October 2026.
No end-of-period rate is carried. SOFR enters the information set only on
the following reference date. All files remain dated by reference day.
"""
from hashlib import sha256
import json
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from functools import lru_cache
import re
import pandas as pd
import numpy as np
import common as c
from t08_inputs import DIR,O
from t08_calendar import GRID,FULL,HISTORY,BOND,LAST,START,frozen
from t03_state import fixing,spot

LAUNCH=pd.Timestamp('2021-07-29')
LABELS={'RESH4R_N.WW':'reserves','RESH4SC_N.WW':'credit','RESPPALGUM_N.WW':'treasuries',
        'RESPPALGUOB_N.WW':'fed_bills','RESPPLLDT_N.WW':'tga',
        'RESPPLLRD_N.WW':'other_rrp','RESPPALGTRO_N.WW':'repo_stock'}
SOURCE='DTCC Public Price Dissemination, CFTC cumulative rates reports via closeofbusiness'


def read(f):
    return json.loads((DIR/f).read_bytes())


def frb():
    z=ZipFile(DIR/'prates.zip')
    rates={}
    for s in ET.fromstring(z.read('PRATES_data.xml')).findall('.//{*}Series'):
        name=s.get('SERIES_NAME')
        if name in ['RESBME_N.D','RESBM_N.D']:
            rates[name]=pd.Series({pd.Timestamp(o.get('TIME_PERIOD')):float(o.get('OBS_VALUE'))
                                for o in s.findall('./{*}Obs') if o.get('OBS_STATUS')=='A'})
    assert rates['RESBME_N.D'].index.max()==LAUNCH-pd.Timedelta(days=1)
    assert rates['RESBM_N.D'].index.min()==LAUNCH
    r=pd.concat(rates.values()).sort_index().loc[START:c.END]
    assert r.index.is_unique and r.reindex(FULL).notna().all()
    assert 'interest rate paid on reserve balances to 4.15 percent, effective December 10, 2026' in (DIR/'sofr26').read_text()
    assert 'daily overnight repo operations' in (DIR/'srf21').read_text()
    return r


def weekly():
    # H41 Wednesday point stocks. Millions USD converted to billions.
    series={}
    with ZipFile(DIR/'h41xml.zip') as z:
        with z.open('H41_data.xml') as f:
            use=None
            for phase,el in ET.iterparse(f,events=['start','end']):
                tag=el.tag.split('}')[-1]
                if tag=='Series' and phase=='start':
                    use=LABELS.get(el.get('SERIES_NAME'))
                    if use:
                        assert el.get('UNIT_MULT')=='1000000' and el.get('CURRENCY')=='USD'
                        series[use]={}
                elif phase=='end' and use:
                    if tag=='Obs' and el.get('OBS_STATUS')=='A':
                        date=el.get('TIME_PERIOD')
                        if '2018-03-01'<=date<='2026-12-23':
                            series[use][pd.Timestamp(date)]=float(el.get('OBS_VALUE'))/1000
                    elif tag=='Series':
                        use=None
                if phase=='end':el.clear()
    w=pd.DataFrame(series).sort_index().reindex(pd.date_range('2018-03-07','2026-12-23',freq='W-WED'))
    assert w.reserves.notna().all() and w.at[pd.Timestamp('2026-12-23'),'reserves']==3006.153
    return w


def bill_market():
    rows=[]
    manifest=read('manifest.json')
    assert manifest['complete']
    for p in sorted(DIR.glob('bill-rates-*.csv')):
        f,=[x for x in manifest['artifacts'] if x['path'].endswith('archives/'+p.name)]
        assert f['sha256']==sha256(p.read_bytes()).hexdigest()
        x=pd.read_csv(p,index_col=0)
        x.index=pd.to_datetime(x.index,format='%m/%d/%Y')
        x.columns=x.columns.str.lower()
        rows.append(x[['4 weeks coupon equivalent','13 weeks coupon equivalent']].astype(float))
    rates=pd.concat(rows).sort_index().loc['2017-01-01':c.END]
    assert rates.index.is_unique
    rates.columns=['bill4','bill13']
    return rates.reindex(BOND[BOND<=c.END])


def funding():
    archive=read('NYmanifest.json')
    assert archive['sha256']==sha256((DIR/'NY.json').read_bytes()).hexdigest()
    obs=pd.DataFrame(read('NY.json')['refRates'])
    rate=obs[obs.type=='SOFR'].set_index('effectiveDate').percentRate.sort_index()
    rate.index=pd.to_datetime(rate.index)
    assert len(rate)==2133
    alt=pd.read_csv(DIR/'viso.csv',index_col=0,parse_dates=[0]).SOFR
    overlap=(rate-alt).dropna()
    assert len(overlap)==2132 and overlap.eq(0).all()
    rate=pd.concat([rate,alt[(alt.index>rate.index[-1])&alt.index.isin(HISTORY)]])
    repo=pd.read_csv(DIR/'rp.csv',index_col=0,parse_dates=[0]).value
    latest=read('stress.json')
    assert 'RPONTTLD' in (DIR/'readme.md').read_text()
    def extend(s,key,end):
        z=pd.DataFrame(latest['series'][key])
        z.index=pd.to_datetime(z[0])
        obs=z[1].loc[:end]
        common=(s-obs).dropna()
        assert len(common)>=230 and common.abs().max()<1e-7
        return pd.concat([s,obs[obs.index>s.index.max()]])
    rate=extend(rate,'sofr',LAST)
    repo=extend(repo,'repo',c.END)
    assert repo.loc[LAUNCH:].loc[lambda s:~s.index.isin(FULL)].isna().all()
    repo=repo[repo.index.isin(FULL)]
    assert rate.index.equals(HISTORY) and not rate.isna().any()
    assert repo.loc[LAUNCH:].index.equals(FULL[FULL>=LAUNCH])
    assert repo.loc[LAUNCH:].notna().all()
    x=pd.DataFrame(index=FULL)
    x['SOFR']=rate
    x['publication']=GRID[1:len(FULL)+1]
    x['reserve_rate']=frb()
    x['benchmark']=np.where(x.index<LAUNCH,'IOER','IORB')
    x['gap_bp']=(100*(x.SOFR-x.reserve_rate)).round(6)
    x['published_bp']=x.gap_bp.shift()
    x['overnight_bn']=repo
    x['standing_bn']=repo[repo.index>=LAUNCH]
    assert x.loc['2026-12-28','gap_bp']==7 and pd.isna(x.loc[c.END,'SOFR'])
    return x


def extras():
    # Month-end levels are retrospective. They never condition an event outcome.
    mspd=pd.DataFrame(read('mspd_nov.json')['data'])
    b=mspd[(mspd.security_type_desc=='Marketable')&(mspd.security_class_desc=='Bills')].copy()
    b.index=pd.to_datetime(b.record_date)
    outstanding=(b.total_mil_amt.astype(float)/1000).loc['2018-04':].rename('bills_bn')
    assert outstanding.index.equals(pd.date_range('2018-04-30','2026-11-30',freq='ME'))
    check=pd.read_csv(DIR/'vintage.csv').set_index('key').loc['bills_outstanding_total_bn']
    assert check.dec_period=='2026-11-30' and round(outstanding.iloc[-1],1)==check.dec_value
    x=pd.read_csv(DIR/'monthly_basis.csv',comment='#')
    x=x[(x.tenor=='3m')&x.series.isin(['xccy_eurusd','xccy_jpyusd'])]
    assert len(x)==52 and not x.duplicated(['series','month']).any()
    assert (x['median'].notna()==(x.n>=10)).all()
    x=x[['month','series','n','median','n_days_with_trades']].copy()
    x['source']=SOURCE
    x.to_csv(O/'t08_basis.csv',index=False)
    return outstanding


@lru_cache(None)
def tapes():
    # OANDA 17:00 NY and an independent complete ECB reference series.
    x=funding()
    bills=bill_market()
    return dict(gap=x.gap_bp,standing=x.standing_bn,bill4=bills.bill4,bill13=bills.bill13,
                EURUSD_NY=spot(),EURUSD_ECB=fixing(),USDJPY_NY=c.usdjpy())


def run():
    frozen()
    x=funding()
    w=weekly()
    outs=extras()
    for name,s in tapes().items():
        if name not in ['gap','standing']:
            x[name]=s
    # Reconcile same-day repo awards to weekly point stocks, preserving discrepancies.
    w['repo_flow_less_stock']=x.standing_bn-w.repo_stock
    x.to_csv(O/'t08_daily.csv',index_label='effective',float_format='%.8g')
    w.to_csv(O/'t08_weekly.csv',index_label='Wednesday',float_format='%.9g')
    outs.to_csv(O/'t08_outstanding.csv',index_label='month_end',float_format='%.10g')
    audit=[]
    allseries={**tapes(),'SOFR':x.SOFR,'IORB':frb(),'overnight_bn':x.overnight_bn,
               'gap_known':x.published_bp,'US2y':c.y2(),'bill_stock':outs}
    for name,s in {**allseries,**dict(w.items())}.items():
        audit.append(dict(series=name,first=s.first_valid_index(),last=s.last_valid_index(),
                          **{k.strftime('%Y-%m-%d'):s.get(k) for k in c.AUDIT}))
    for name,code in [('SR1','134742'),('6E','099741'),('6J','097741')]:
        s=c.tff(code).pos
        audit.append(dict(series=name+'_released_net',first=s.first_valid_index(),last=s.last_valid_index(),
                          **{k.strftime('%Y-%m-%d'):s.get(k) for k in c.AUDIT}))
    pd.DataFrame(audit).to_csv(O/'t08_audit.csv',index=False,float_format='%.9g')
    print(x.tail(5).to_string())
    print(w.tail(1).to_string())
    print(w.isna().sum().to_dict())


if __name__=='__main__':
    run()
