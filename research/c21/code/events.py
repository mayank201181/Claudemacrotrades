"""First reports, dated alternate surveys and the payroll vintage triangle."""
from __future__ import annotations
import csv
import io
import json
import re
import zipfile
from xml.etree import ElementTree
from functools import lru_cache
import numpy as np
import pandas as pd
from design import LIVE,NY,ASOF,ROOT
from sources import save,CACHE,T,D
import alfred

NAMES={
    'NFP':('Non-Farm Employment Change','Non Farm Payrolls','Nonfarm Payrolls'),
    'ADP':('ADP Non-Farm Employment Change','ADP Employment Change','ADP Nonfarm Employment Change'),
    'U3':('Unemployment Rate','Unemployment Rate','Unemployment Rate'),
    'AHE':('Average Hourly Earnings m/m','Average Hourly Earnings MoM','Average Hourly Earnings (MoM)'),
    'JOLTS':('JOLTS Job Openings','JOLTs Job Openings','JOLTS Job Openings'),
    'IC':('Unemployment Claims','Initial Jobless Claims','Initial Jobless Claims'),
    'CC':(None,'Continuing Jobless Claims','Continuing Jobless Claims'),
    'weekly':('ADP Weekly Employment Change','ADP Employment Change Weekly',None),
    'cuts':('Challenger Job Cuts y/y',None,'Challenger Job Cuts (YoY)'),
    'ism_m':(None,'ISM Manufacturing Employment','ISM Manufacturing Employment'),
    'ism_s':(None,'ISM Services Employment','ISM Non-Manufacturing Employment'),
    'headline_m':('ISM Manufacturing PMI','ISM Manufacturing PMI','ISM Manufacturing PMI'),
    'headline_s':('ISM Services PMI','ISM Services PMI','ISM Non-Manufacturing PMI'),
    'nfib':('NFIB Small Business Index','NFIB Business Optimism Index','NFIB Small Business Optimism'),
    'cb':('CB Consumer Confidence','CB Consumer Confidence','CB Consumer Confidence'),
    'hours':(None,'Average Weekly Hours','Average Weekly Hours'),
    'part':(None,'Participation Rate','Participation Rate'),
    'gov':(None,'Government Payrolls','Government Payrolls'),
}
COLS=['release','time_utc','actual','consensus','previous','source','row']
MISSING=pd.NA


def number(s):
    return pd.to_numeric(s.astype('string').str.replace(',','',regex=False)
        .str.replace(r'[%KkM]$','',regex=True).str.replace('−','-',regex=False),errors='raise').astype(float)


def prior_month(p,n=1):
    return str(pd.Period(p,'M')-n)


def saturday(t):
    t=pd.Timestamp(t).tz_convert(NY).tz_localize(None).normalize()
    return t-pd.Timedelta(days=(t.weekday()-5)%7)


def survey(p):
    d=pd.Timestamp(p+'-12')
    return d+pd.Timedelta(days=(5-d.weekday())%7)


def stamp(s):
    return pd.to_datetime(s,utc=True,format='mixed')


def period(code,t):
    if code in ('IC','CC'):
        return (saturday(t)-pd.Timedelta(days=7*int(code=='CC'))).strftime('%Y-%m-%d')
    if code=='weekly':
        return t.strftime('%Y-%m-%d')
    if code in ('NFP','AHE','U3','hours','part','gov') and t.strftime('%Y-%m-%d')=='2025-11-20':
        return '2025-09'
    if code=='cb':
        return t.strftime('%Y-%m')
    lag=int(not (code in ('ADP','cuts') and t.day>=22))
    return prior_month(t.strftime('%Y-%m'),lag)


def clean(df,n,source):
    x=df.copy()
    x['row']=np.arange(1+(n!=0),len(df)+1+(n!=0))
    x['release']=x.event.str.strip().str.replace(r'\s+',' ',regex=True)
    if n==2:
        x['release']=x.release.str.replace(r' \([A-Z][a-z]{2}\)$','',regex=True)
    x['release']=x.release.map({v[n]:k for k,v in NAMES.items() if v[n]})
    x=x[x.release.notna() & x.cc.eq('USD')].copy()
    for col in ['actual','consensus','previous']:
        x[col]=number(x[col])
    x['source']=source
    return x


def archives():
    f=pd.read_csv(CACHE/'ff.csv',names=['time_utc','cc','impact','event','actual','consensus','previous'])
    f['time_utc']=stamp(f.time_utc)
    hi=f.loc[(f.cc=='USD') & f.impact.isin(['High Impact Expected','Medium Impact Expected']),
             ['time_utc','event','impact']].copy()
    save(hi,'other_releases',D)
    ff=clean(f,0,'FF')
    tv=pd.read_csv(CACHE/'tv.csv').rename(columns={'title':'event','forecast':'consensus'}).assign(cc='USD')
    tv['time_utc']=stamp(tv.date)
    tv=clean(tv,1,'TV')
    tv.loc[tv.release=='weekly',['actual','previous']]/=1000
    inv=pd.read_csv(CACHE/'inv.csv',low_memory=False).rename(columns={'Event':'event','Currency':'cc',
                               'Forecast':'consensus','Actual':'actual','Previous':'previous'})
    inv=clean(inv,2,'Investing-OM')
    inv['time_utc']=stamp(inv.DateTime)+pd.Timedelta(hours=4)
    parts=[inv[COLS]]
    for file in sorted(CACHE.glob('yiyou*calendar.csv')):
        y=pd.read_csv(file).rename(columns={'Event':'event','Cur.':'cc','Forecast':'consensus',
                                            'Actual':'actual','Previous':'previous'})
        y=clean(y,2,'Investing-SG-'+file.name.split('_')[1])
        y=y[y.Time.str.fullmatch(r'\d\d:\d\d',na=False)].copy()
        y['time_utc']=pd.to_datetime(y.Date+' '+y.Time).dt.tz_localize('Asia/Singapore').dt.tz_convert('UTC')
        parts.append(y[COLS])
    return ff[COLS].copy(),tv[COLS+['period','id']].copy(),pd.concat(parts,ignore_index=True)


def main_events(ff,tv):
    x=ff[ff.release.isin(LIVE)].copy()
    x['period']=[period(r.release,r.time_utc) for r in x.itertuples()]
    # Sequential opening months handle two-release months. September 2025
    # first appeared alongside October, without an independent poll.
    seq=pd.period_range('2006-11','2026-10',freq='M').drop(pd.Period('2025-09','M'))
    x.loc[x.release=='JOLTS','period']=seq.astype(str).tolist()
    future=tv[(tv.release.isin(LIVE)) & tv.time_utc.between('2027-01-01','2027-01-09') &
              tv.consensus.notna()].copy()
    assert len(future)==5 and future.actual.isna().all()
    future['period']=future.release.map(LIVE)
    assert set(future[future.release.isin(['NFP','U3','AHE'])].time_utc)=={pd.Timestamp('2027-01-08T13:30Z')}
    x=pd.concat([x,future[x.columns]],ignore_index=True).sort_values(['release','time_utc']).reset_index(drop=True)
    assert not x.duplicated(['release','period']).any()
    assert x.loc[x.release.isin(['NFP','AHE','U3']),'time_utc'].dt.tz_convert(NY).dt.strftime('%H:%M').eq('08:30').all()
    x['archive_actual']=x.actual
    x['archive_previous']=x.previous
    # Both the payroll workbook and ALFRED show the 8 May 2020 as-issued
    # changes. The calendar pair -20537/-881 differs from -20500/-870.
    fix=x.release.eq('NFP') & x.period.eq('2020-04')
    assert x.loc[fix,'actual'].item()==-20537
    x.loc[fix,['actual','previous']]=[-20500,-870]
    x.loc[fix,'source']='FF poll + Philadelphia/ALFRED print'
    x['sgt']=x.time_utc.dt.tz_convert('Asia/Singapore')
    x['surprise']=(x.actual-x.consensus).round(8)
    old=x.groupby('release')[['actual','consensus','surprise','period']].shift()
    adj=old.period==x.period.map(prior_month)
    x['prior_first']=old.actual.where(adj)
    x['revision']=(x.previous-x.prior_first).round(8).where(x.actual.notna())
    x['prior_surprise']=old.surprise.where(adj)
    x['prior_revision']=x.groupby('release').revision.shift().where(adj)
    x['poll_change']=(x.consensus-old.consensus).round(8).where(adj)
    x['implied_change']=(x.consensus-x.prior_first).round(8)
    x['unit']=x.release.map({'U3':'%','NFP':'k','AHE':'% m/m','ADP':'k','JOLTS':'m'})
    save(x,'events',D)
    return x


def alternatives(tv,inv):
    z=[tv[COLS],inv]
    live=pd.read_csv(CACHE/'live.csv')
    live=live[live.field_id.isin(['nonfarm_payrolls','unemployment_rate'])].copy()
    live['row']=live.index+2
    live['time_utc']=pd.to_datetime(live.release_datetime_et).dt.tz_localize(NY).dt.tz_convert('UTC')
    live['release']=live.field_id.map({'nonfarm_payrolls':'NFP','unemployment_rate':'U3'})
    scale=np.where(live.release=='NFP',1000.,1.)
    z.append(live.assign(actual=live.A/scale,consensus=live.C/scale,previous=np.nan,source='LiveMacroEval')[COLS])
    for series,code,factor in [('nfp','NFP',10),('adp','ADP',10),('unemployment','U3',1)]:
        w=pd.DataFrame(json.loads((CACHE/('us_'+series+'.json')).read_text())['events'])
        z.append(w.assign(release=code,row=w.period,source='WSCN',time_utc=stamp(w.releaseAt),
                          actual=w.actual*factor,consensus=w.consensus*factor,previous=w.prior*factor)[COLS])
    for set_ in json.loads((CACHE/'investing-us-macro-consensus.json').read_text())['series']:
        code={'PAYEMS':'NFP','UNRATE':'U3','ADPMNUSNERSA':'ADP','CES0500000003':'AHE',
              'JTSJOL':'JOLTS','ICSA':'IC'}.get(set_['seriesId'])
        if code:
            a=pd.DataFrame(set_['occurrences'])
            z.append(a.assign(release=code,source='Investing-occ',time_utc=stamp(a.occurrenceTime),
                              consensus=a.forecast,row=a.occurrenceId)[COLS])
    return pd.concat(z,ignore_index=True)


def crosscheck(x,alt):
    y=alt[alt.release.isin(LIVE)&alt.actual.notna()].copy()
    y['day']=y.time_utc.dt.strftime('%Y-%m-%d')
    a=x.assign(day=x.time_utc.dt.strftime('%Y-%m-%d'))
    j=a.merge(y,on=['day','release'],suffixes=('','_alt'),validate='1:m')
    j['minutes']=(j.time_utc_alt-j.time_utc).dt.total_seconds()/60
    j['delta_actual']=(j.actual_alt-j.actual).round(6)
    j['delta_poll']=(j.consensus_alt-j.consensus).round(6)
    j['sign_flip']=j.surprise*(j.actual-j.consensus_alt).round(6)<0
    j['check']=np.select([j.minutes.abs()>15,j.delta_actual.abs()>np.where(j.release=='JOLTS',.0051,.00001),
                          j.consensus_alt.isna(),j.delta_poll.abs()>.00001],['clock','actual','no poll','poll'],'matched')
    j['provider']=j.source_alt.str.replace(r'-\d{4}$','',regex=True)
    cols=['release','period','time_utc','actual','consensus','source_alt','row_alt','time_utc_alt','actual_alt',
          'consensus_alt','minutes','delta_actual','delta_poll','check','sign_flip']
    save(j[cols],'crosscheck')
    save(j[j.check.isin(['clock','actual'])][cols],'exceptions')
    save(j.groupby(['release','provider','check']).size().reset_index(name='n'),'source_counts')
    # A range across vendors' published medians is not a forecaster panel spread.
    v=j[(j.minutes.abs()<=15)&(j.delta_actual.abs()<=np.where(j.release=='JOLTS',.0051,.00001)) &
        j.consensus_alt.notna()].copy()
    v['kind']=v.provider.str.replace('Investing-.+','Investing',regex=True)
    v=v.drop_duplicates(['release','period','kind'])
    poll=v.groupby(['release','period']).agg(low=('consensus_alt','min'),high=('consensus_alt','max'),
               peers=('kind','size'),ff=('consensus','first'),flip=('sign_flip','max')).reset_index()
    poll['range']=(poll[['high','ff']].max(axis=1)-poll[['low','ff']].min(axis=1)).round(8)
    save(poll,'poll_range')


def workbook():
    """The workbook has date-only core properties. Parse the actual sheet XML directly."""
    with zipfile.ZipFile(CACHE/'philly.xlsx') as z:
        strings=[s[0].text for s in ElementTree.fromstring(z.read('xl/sharedStrings.xml'))]
        header,vals={},{}
        for _,r in ElementTree.iterparse(z.open('xl/worksheets/sheet1.xml'),events=['end']):
            if not r.tag.endswith('}row'):
                continue
            period_key=None
            for cell in r:
                address=cell.get('r')
                column=address.rstrip('0123456789')
                v=cell.find('{*}v')
                if v is None:
                    continue
                value=strings[int(v.text)] if cell.get('t')=='s' else v.text
                if r.get('r')=='1':
                    match=re.fullmatch(r'EMPLOY(\d+)M(\d+)',value)
                    if match:
                        year,month=map(int,match.groups())
                        header[column]=pd.Period(year=year+(1900 if year>=64 else 2000),month=month,freq='M')
                elif column=='A':
                    period_key=pd.Period(value.replace(':','-'),freq='M')
                elif column in header and value!='#N/A' and period_key:
                    vmonth=header[column]
                    if 0<=(vmonth-period_key).n<=4:
                        vals[vmonth,period_key]=float(value)
            r.clear()
    def change(p,m):
        return vals.get((m,p),np.nan)-vals.get((m,p-1),np.nan)
    return pd.DataFrame([dict(period=str(d),philly_month=str(d+1),philly_first=change(d,d+1),
                              philly_second=change(d,d+2),philly_third=change(d,d+3))
                         for d in pd.period_range('1964-11','2026-10',freq='M')])


def triangle(x,a):
    ph=workbook()
    pay=x[x.release=='NFP'].copy()
    nextp=pay.period.shift(-1)
    pay['ff_second']=pay.previous.shift(-1).where((nextp==pay.period.map(lambda s:prior_month(s,-1))) &
                                                 pay.actual.shift(-1).notna())
    pay=pay[pay.actual.notna()].copy()
    vals=a[(a.series=='PAYEMS')&~a['query'].str.startswith('final')].set_index(['vintage','period']).value.to_dict()
    def panel(r,j):
        p=prior_month(r.period,j)
        day=r.time_utc.strftime('%Y-%m-%d')
        return vals.get((day,p+'-01'),np.nan)-vals.get((day,prior_month(p)+'-01'),np.nan)
    pay['alfred_first']=[panel(r,0) for r in pay.itertuples()]
    pay['alfred_second']=pd.Series([panel(r,1) for r in pay.itertuples()],index=pay.index).shift(-1).where(pay.ff_second.notna())
    result=ph.merge(pay[['time_utc','period','actual','consensus','ff_second','alfred_first','alfred_second']],
                    how='outer',on='period').sort_values('period')
    for field in ('first','second'):
        result['check_'+field]=np.where(result[['actual' if field=='first' else 'ff_second','philly_'+field,
            'alfred_'+field]].nunique(axis=1)>1,'disagreement','')
    save(result,'payroll_vintages')
    return result


def build():
    ff,tv,inv=archives()
    x=main_events(ff,tv)
    crosscheck(x,alternatives(tv,inv))
    a=alfred.verify()
    ph=triangle(x,a)
    print(x.groupby('release').agg({'actual':'count','consensus':'count'}))
    print(ph[ph.check_first.ne('')].tail(12).to_string(index=False))
    return x,ff,tv,inv,a,ph


if __name__=='__main__':
    build()
