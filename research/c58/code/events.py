"""Join dated release packets to their own surveys. Expose gaps instead of carrying priors."""
import json
import pickletools
import re
from study import *
from vintages import TMOS

COMMON=['release','period','time_utc','actual','consensus','source','clock']


def ff():
    df=pd.read_csv(M/'ff.csv',header=None,names='time_utc currency impact name actual forecast previous'.split())
    df.time_utc=utc(df.time_utc)
    return df


def base():
    h=read('c19/tables/target_history',True).rename(columns={'target':'release','month':'period','release_utc':'time_utc'})
    h['clock']='exact'
    h.time_utc=utc(h.time_utc)
    e=read('c21/data/events',True)
    e.time_utc=utc(e.time_utc)
    e['clock']='exact'
    ea=read('c45/inputs/events',True)
    st=read('c45/inputs/states',True).rename(columns={'series':'release'})
    # Every apparent state estimate is the prior print. Retain the evidence but
    # do not count a time-series change as a polled miss or beat.
    st=st.sort_values(['release','period']).copy()
    st['previous_first']=st.groupby('release').actual.shift()
    estimates=st.consensus.notna()
    assert st.loc[estimates,'consensus'].equals(st.loc[estimates,'previous_first'])
    save('state_placeholders',st[estimates])
    st['consensus']=np.nan
    b=pd.concat([ea[ea.release.isin(EU)],st])
    b.time_utc=utc(b.time_utc)
    b['clock']=np.where(b.market_ok==1,'exact','flag')
    return h[COMMON],pd.concat([e[COMMON],b[COMMON]],ignore_index=True)


def regional():
    d=read('c19/tables/timing',True).query("vintage=='first'").copy()
    v=read('c19/tables/live_state',True).query("vintage=='first'").copy()
    x=read('district_prices')
    dec=x[(x['query']=='Dallas_2026-12')].set_index('code').value
    for key,k in zip(['DAL','DAL.employment','DAL.orders','DAL.production','DAL.inventories','DAL.deliveries'],
                     ['activity','employment','orders','production','inventories','deliveries']):
        mask=(v.target=='M')&(v.key==key)
        v.loc[mask,['actual','eligible','source']]=[float(dec[TMOS[k]+'SAMFRBDAL']),True,'ALFRED 2026-12-28']
    d=pd.concat([d[d.month!='2026-12'],v],ignore_index=True).rename(columns={'month':'period','utc':'time_utc'})
    d=d[d.key.str.match(r'^(DAL|NY|PHL|KC|RIC|chicago)($|\.(employment|orders|production)$)')].copy()
    d.time_utc=utc(d.time_utc)
    d.release_utc=utc(d.release_utc)
    d=d[['target','period','key','time_utc','actual','consensus','source','clock','eligible','release_utc']]
    p=x[~x['query'].str.startswith('Dallas')].copy()
    p['target']=p['query'].str[0]
    p['key']=p['query'].str[1:].str.split('_').str[0]
    p=p.merge(d.drop(columns=['actual','consensus','source']),on=['period','target','key'],how='left',validate='1:1')
    # ALFRED date is a publication bound if no exact survey clock survives.
    stamp=(utc(p.vintage).dt.tz_localize(None)+pd.Timedelta(hours=23,minutes=59)).dt.tz_localize(NY).dt.tz_convert('UTC')
    gap=p.time_utc.isna()|p.time_utc.dt.tz_convert(NY).dt.strftime('%Y-%m-%d').ne(p.vintage)
    p.loc[gap,'time_utc']=stamp[gap]
    p.loc[gap,'clock']='bound'
    p['eligible']=p.time_utc<p.release_utc
    p['key']+='.prices'
    p['actual']=p.value
    p['source']=p['query']+' '+p.code+' @ '+p.vintage
    p['consensus']=np.nan
    d=pd.concat([d,p[d.columns]],ignore_index=True)
    assert not d.duplicated(['target','period','key']).any()
    d['available']=d.eligible & (d.time_utc<d.release_utc)&(d.time_utc<=CUT)&d.actual.notna()
    d['prev_period']=prior(d.period)
    d=d.merge(d[d.available][['target','period','key','actual','time_utc']].rename(
         columns={'period':'prev_period','actual':'prior_first','time_utc':'prior_stamp'}),
         on=['target','prev_period','key'],how='left',validate='1:1')
    d['change']=(d.actual-d.prior_first).round(7).where(d.available&(d.prior_stamp<d.time_utc))
    return save('district_inputs',d.sort_values(['target','key','period']))


def component_label(text):
    m=re.match(r'^ISM (Non-Manufacturing|Manufacturing|Services) (Prices|New Orders|Production|Employment)(?: Index)?(?: *\(\w+\))?$',text)
    if not m:
        return None
    return ('M' if m[1]=='Manufacturing' else 'S')+'_'+m[2].lower().replace('new ','')


def archive_components(h):
    src=[]
    def push(label,t,actual,consensus,source,priority,period=None):
        if pd.isna(actual) or actual=='' or not label:
            return
        src.append([label,t,actual,consensus,source,priority,period])
    f=ff()
    for i,r in f[f.name.eq('ISM Manufacturing Prices')].iterrows():
        push('M_prices',r.time_utc,r.actual,r.forecast,'FF:'+str(i+1),0)
    for r in read('c21/tables/ism_employment',True).itertuples():
        push(r.series[-1].upper()+'_employment',pd.Timestamp(r.time_utc),r.actual,r.consensus,r.source,0,r.period)
    for path in [M/'inv.csv',*sorted(M.glob('yiyousiow*calendar.csv'))]:
        sheet=pd.read_csv(path,low_memory=False)
        for i,r in sheet[sheet.Event.str.startswith('ISM ',na=False)].iterrows():
            label=component_label(r.Event.strip())
            if not label or label.endswith('employment'):
                continue
            if 'DateTime' in r.index:
                t=pd.Timestamp(r.DateTime,tz=NY)
            elif re.fullmatch(r'\d\d:\d\d',str(r.Time)):
                t=pd.Timestamp(r.Date+' '+r.Time,tz='Asia/Singapore')
            else:
                continue
            push(label,t.tz_convert('UTC'),r.Actual,r.Forecast,path.name+':'+str(i+2),1 if 'DateTime' in r.index else 2)
    tv=read('input/us_calendar_tradingview_20261226',True)
    for r in tv[tv.title.str.startswith('ISM ',na=False)].itertuples():
        push(component_label(r.title),pd.Timestamp(r.date),r.actual,r.forecast,'TV:'+str(r.id),3)
    # Contemporaneous publisher headers. Only read strings. Never deserialize downloaded objects.
    for r in read('c21/data/wire_employment',True).itertuples():
        path=M/'wire'/(str(r.day)+'.pkl')
        if not path.exists():
            continue
        for _,value,pos in pickletools.genops(path.read_bytes()):
            if pos!=r.position:
                continue
            match=re.search(r'New Orders (?:Index )?at ([\d.]+)%',str(value),re.I)
            if match:
                anchor=h[(h.release=='S')&(h.time_utc.dt.strftime('%Y%m%d')==str(r.day))]
                if len(anchor)==1:
                    push('S_orders',anchor.iloc[0].time_utc,float(match[1]),np.nan,path.name+':'+str(pos),0)
            break
    for r in json.loads((M/'RealMaxPower_pmi-subindices-wayback.json').read_text())['observations']:
        period=r['date'][:7]
        anchor=h[(h.release=='M')&(h.period==period)]
        if len(anchor)==1 and anchor.iloc[0].actual==r['composite']:
            for label,j in [('orders','newOrders'),('production','production'),('employment','employment')]:
                push('M_'+label,anchor.iloc[0].time_utc,r[j],np.nan,r['sourceUrl'],4,period)
    d=pd.DataFrame(src,columns=['release','time_utc','actual','consensus','source','rank','ref'])
    d['sector']=d.release.str[0]
    d=d.merge(h[['time_utc','release','period']].rename(columns={'release':'sector'}),on=['sector','time_utc'],how='left',validate='m:1')
    d['accepted_clock']=d.period.notna()&(d.ref.isna()|d.period.eq(d.ref))
    for k in ['actual','consensus']:
        d[k]=pd.to_numeric(d[k],errors='coerce')
    d=d.sort_values(['release','period','rank','time_utc'])
    d['selected']=False
    d['conflict']=False
    items=[]
    valid=d[d.accepted_clock&d.actual.between(0,100)]
    for (label,period),g in valid.groupby(['release','period']):
        g=g.copy()
        row=g.iloc[0]
        disagree=(g.actual!=row.actual)
        d.loc[g.index,'conflict']=disagree.any()
        # Prefer FF then pinned C21, then calendar. Accept a secondary survey only with identical actual.
        survey=g[(~disagree)&g.consensus.between(1,100)]
        poll=survey.iloc[0].consensus if len(survey) else np.nan
        source=row.source
        if len(survey) and source!=survey.iloc[0].source:
            source+=' + poll '+survey.iloc[0].source
        d.loc[g.index[0],'selected']=True
        items.append([label,period,row.time_utc,row.actual,poll,source,'exact'])
    save('component_audit',d)
    for label in COMP:
        items.append([label,'2026-12',h[(h.period=='2026-12')&(h.release==label[0])].iloc[0].time_utc,
                      np.nan,np.nan,'TV blank','exact'])
    return pd.DataFrame(items,columns=COMMON)


def enrich(x):
    x=x.copy().sort_values(['release','time_utc']).reset_index(drop=True)
    x['year']=x.time_utc.dt.year
    x['day']=x.time_utc.dt.strftime('%Y-%m-%d')
    x['time_sgt']=x.time_utc.dt.tz_convert('Asia/Singapore')
    x['eu']=x.release.isin(EU)|x.release.str.startswith('state_')
    x['surprise']=(x.actual-x.consensus).round(7)
    x['market_ok']=(x.clock=='exact')&~((x.day.isin(['2014-06-02','2014-03-05'])&x.release.str.match('^[MS]($|_)'))|
                              ((x.release=='Chicago')&x.day.eq('2020-09-30')))
    assert not x.duplicated(['release','period']).any()
    g=x.groupby('release')
    x['change']=(x.actual-g.actual.shift()).round(7).where(g.period.shift().eq(prior(x.period)))
    x['sd']=g.surprise.transform(zs)
    x['z']=x.surprise/x.sd.replace(0,np.nan)
    x['size']=np.select([x.surprise.eq(0),x.z.abs()<.5,x.z.abs()<1,x.z.abs()>=1],
                        ['exact','small','medium','large'],'unscaled')
    x['side']=np.select([x.surprise.gt(0),x.surprise.lt(0),x.surprise.eq(0)],['beat','miss','flat'],'unknown')
    return x


def run():
    h,b=base()
    d=regional()
    r=d[(d.target=='M')&d.key.isin(['DAL','chicago'])].copy()
    r['release']=r.key.map({'DAL':'Dallas','chicago':'Chicago'})
    c=archive_components(h)
    x=enrich(pd.concat([h,b,r[COMMON],c],ignore_index=True))
    save('events',x)
    print(x[(x.year>=2010)&x.actual.notna()].groupby('release').agg({'actual':'count','consensus':'count','change':'count','z':'count'}))
    print('conflicts',read('component_audit').query('selected & conflict').groupby('release').size())
    print(x[(x.release.isin(COMP))&(x.period=='2026-11')][['release','actual','consensus']])
    print(d[d.key.str.endswith('prices')].groupby(['target','key']).change.count())


if __name__=='__main__':
    run()
