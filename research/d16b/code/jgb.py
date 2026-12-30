"""D16b item 1. From the checkout run python research/d16b/code/jgb.py after europe.py."""
import os
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from subprocess import check_output
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile
from urllib.request import urlopen
import json
import re
import xlrd
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from lxml import html

D = Path(__file__).resolve().parents[1]
C = D / '.cache/jgb'
C.mkdir(parents=True,exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR',str(C/'mpl'))
SCAN = '173b257d30600dd44e8abeda7598ecd012220f6b'
INPUT = '7347b50e9ea982b251341c058608c93cbc1b2d0a'
N = 20000
END = pd.Timestamp('2026-12-30')


def blob(rev,path):
    return BytesIO(check_output(['git','show',rev+':'+path],cwd=D))


def scan(name,**kw):
    return pd.read_csv(blob(SCAN,'research/d16/details/'+name+'.csv'),**kw)


def save(df,name):
    df.to_csv(D/('jgb_'+name+'.csv'),index=False,float_format='%.9g',date_format='%Y-%m-%d')


def cache():
    sources = scan('t11_sources').set_index('name')
    files = {k:sources.at[k,'url'] for k in ['auction.xls','short.csv','bis.zip','ose.csv','dec26.html','jan27_10.html']}
    urls = pd.read_csv(blob(SCAN,'research/d16/common_sources.csv'))
    files.update({r.file:r.url for r in urls.itertuples() if r.file.startswith('par-yield-curve-rates-')})
    files['ust.csv'] = ('https://raw.githubusercontent.com/datasets/us-treasury-auctions/'
                        '3f4f76362b03df0c83f752bc939765be0a782120/data/ten-year-notes.csv')

    def get(item):
        name,url=item
        path=C/name
        if not path.exists():
            path.write_bytes(urlopen(url,timeout=45).read())
        digest=sha256(path.read_bytes()).hexdigest()
        if name in ('auction.xls','bis.zip','ose.csv'):
            assert digest==sources.at[name,'sha256']
        return dict(file=name,url=url,sha256=digest)

    with ThreadPoolExecutor(5) as pool:
        save(pd.DataFrame(pool.map(get,files.items())),'sources')


def data():
    # T11 prices and roster logic extended to the other two nominal tenors and older dates.
    kw=dict(encoding='cp932',skiprows=1,index_col=0,na_values='-')
    hist=pd.read_csv(blob(INPUT,'jp/mof_jgb_yields.csv'),**kw)
    short=pd.read_csv(C/'short.csv',**kw)
    y=pd.concat([hist,short])
    y=y[y.index.astype(str).str.match(r'^\d{4}/\d{1,2}/\d{1,2}$')]
    y.index=pd.to_datetime(y.index)
    y=y.loc[:END,['5Y','10Y','20Y','30Y']].astype(float)
    assert y.index.is_unique and y.index.is_monotonic_increasing
    book=xlrd.open_workbook(str(C/'auction.xls'))
    dates={}
    for t in (2,5,10,20,30,40):
        sheet=book.sheet_by_name(f'{t}年債')
        assert sheet.cell_value(3,1)=='Auction Date'
        dates[t]=[pd.Timestamp(xlrd.xldate_as_datetime(d,book.datemode)) for d in sheet.col_values(1,5)
                  if isinstance(d,float)]
    for tr in html.parse(str(C/'dec26.html')).xpath('//tr'):
        label=' '.join(tr.itertext())
        m=re.search(r'\b(2|5|10|20|30|40)-year\s*\(',label,re.I)
        links=re.findall(r'/eresul/eresul(202612\d{2})\.htm',html.tostring(tr,encoding='unicode'))
        if m and links:
            dates[int(m[1])].append(pd.Timestamp(links[0]))
    dates={k:pd.DatetimeIndex(sorted(set(v))) for k,v in dates.items()}
    for k in (10,30):
        roster=scan('t11_auctions',parse_dates=['date'])
        assert list(dates[k][dates[k].year>=2005])==roster.loc[roster.tenor==k,'date'].tolist()
    with ZipFile(C/'bis.zip') as z:
        f=pd.read_csv(z.open(z.namelist()[0]),usecols=[3,4,5,6],low_memory=False)
    f.columns=['frequency','area','date','rate']
    b=f[(f.area=='JP: Japan')&(f.frequency=='D: Daily')].set_index('date').rate.dropna().sort_index()
    early=pd.DatetimeIndex(b[b.diff().gt(.001)].loc['1989-11':'2004-12'].index)
    # The old BIS series alone misses the August 2000 exit from zero rates.
    # Prefer known announcement dates in the C12 coverage, as in T11.
    source=scan('t11_sources').set_index('name').loc['research/c12/events.csv']
    file=C.parent/'c12.csv'
    if not file.exists():
        url=source.url.replace('github.com/','raw.githubusercontent.com/').replace('/blob/','/')
        file.write_bytes(urlopen(url,timeout=45).read())
    assert sha256(file.read_bytes()).hexdigest()==source.sha256
    reg=pd.read_csv(file,usecols=['kind','bank','date','action'],parse_dates=['date'])
    reg=reg[(reg.kind=='decision')&(reg.bank=='BoJ')&(reg.date<'2005-01-01')]
    decisions=pd.DatetimeIndex(reg[reg.action=='hike'].date)
    assert list(decisions)==[pd.Timestamp('2000-08-11')]
    early=early[early<reg.date.min()].union(decisions)
    hikes=pd.DatetimeIndex(scan('t11_boj').decision)
    return y,dates,early,hikes


def link(dates,hikes,months=2):
    # Same backwards calendar boundary as t11_roster, including the left endpoint.
    dates=pd.DatetimeIndex(dates)
    out=[]
    for h in hikes:
        ok=(dates>h)&(dates-pd.DateOffset(months=months)<=h)
        out.extend((h,d) for d in dates[ok])
    return pd.DataFrame(out,columns=['hike','date'])


def daily(y):
    a=pd.DataFrame(dict(date=y.index,prior=y.index.to_series().shift().values,
                        prior_pct=y.shift().values,close_pct=y.values,bp=(100*y.diff()).round(6).values))
    a['hit']=a.bp.gt(0).astype(float).where(a.bp.notna())
    return a


def panel(name,dates,y,hikes):
    dates=pd.DatetimeIndex(dates).sort_values().unique()
    a=pd.DataFrame({'date':dates}).merge(daily(y),how='left',on='date',validate='1:1')
    q=a.merge(link(dates,hikes),on='date',how='left')
    q.insert(0,'sample',name)
    q['leg']=np.where(q.hike.isna(),'outside',np.where(q.hike.dt.year==q.date.dt.year,'same year','new year'))
    crossing=q.prior.notna()&q.prior.dt.year.ne(q.date.dt.year)
    q['dec_bp']=np.where(crossing,0,np.nan)
    q['jan_bp']=q.bp.where(crossing)
    b=q[q.hike.notna()].drop_duplicates('date')
    g=q.groupby('hike').hit.mean().dropna()
    stats=dict(sample=name,first=a.date.min(),last=a.date.max(),all_n=a.hit.count(),all_up=a.hit.sum(),
               missing=a.hit.isna().sum(),base=a.hit.mean(),n=b.hit.count(),up=b.hit.sum(),median_bp=b.bp.median(),
               hikes=len(g),equal_hike=g.mean(),lift=g.mean()-a.hit.mean())
    return q,stats


def abroad():
    frames=[]
    for p in C.glob('par-yield-curve-rates-*.csv'):
        d=pd.read_csv(p,index_col=0)
        d.index=pd.to_datetime(d.index,format='%m/%d/%Y')
        d.columns=d.columns.str.lower()
        frames.append(d['10 yr'])
    us=pd.concat(frames).sort_index().dropna().loc[:END]
    policy=scan('t05_policy',parse_dates=['date'])
    auctions=pd.read_csv(C/'ust.csv',parse_dates=['auction_date']).auction_date
    yield 'US10',auctions[auctions.between('2005-01-01',us.index.max())],us,policy[policy.decision_bp>0].date
    if (C.parent/'europe.csv').exists():
        eu=pd.read_csv(C.parent/'europe.csv',parse_dates=['date'])
        for cc,p in eu.groupby('country'):
            level=p[p.kind=='yield'].set_index('date').value.astype(float).sort_index()
            a=p[p.kind=='auction'].date
            if len(level):
                yield cc+'10',a[a.between(max(pd.Timestamp('2005-01-01'),level.index.min()),level.index.max())],level,p[p.kind=='hike'].date


def fresh(y,dates,early,hikes):
    specs=[('JP'+str(t),dates[t][dates[t].year>=2005],y[str(t)+'Y'],hikes) for t in (10,5,20,30)]
    specs.append(('JP10 history',dates[10][(dates[10].year>=1990)&(dates[10].year<2005)],y['10Y'],early))
    specs.extend(abroad())
    ledgers,stats=zip(*(panel(*s) for s in specs))
    allsales=pd.concat(ledgers,ignore_index=True)
    save(allsales,'sales')
    result=pd.DataFrame(stats)
    save(result,'fresh')
    return allsales[allsales['sample']=='JP10'].copy(),result


def compare_sessions(y,dates,hikes):
    d=daily(y)
    a=link(y.index,hikes).merge(d,on='date')
    a['regular']=a.date.isin(set().union(*dates.values()))
    a['ten']=a.date.isin(dates[10])
    a['leg']=np.where(a.hike.dt.year==a.date.dt.year,'same year','new year')
    # When D-1 is the last December close, the overnight gap belongs to January.
    turn=a.date.dt.year.ne(a.prior.dt.year)
    a['dec_bp']=np.where(turn,0,np.nan)
    a['jan_bp']=a.bp.where(turn)
    save(a,'sessions')
    rows=[]
    for (h,leg),g in a.groupby(['hike','leg']):
        r=dict(hike=h,leg=leg,first=g.date.min(),last=g.date.max())
        for k,z in [('sale',g[g.ten]),('other',g[~g.ten]),('clean',g[~g.regular])]:
            r[k+'_up']=z.hit.sum()
            r[k+'_n']=z.hit.count()
            r[k+'_bp']=z.bp.mean()
        rows.append(r)
    save(pd.DataFrame(rows),'session_legs')
    return a


def futures(cases):
    raw=pd.read_csv(C/'ose.csv',parse_dates=['DATETIME'],index_col='DATETIME').sort_index()
    f=raw.at_time('23:00').copy()
    f.index=f.index.normalize()
    assert f.index.is_unique
    old=scan('t11_windows',parse_dates=['date'])
    cash=old[(old.tenor==10)&(old.market=="yield")].set_index("date")
    old=old[(old.tenor==10)&(old.market=='future')].set_index('date')
    rows=[]
    for e in cases.itertuples():
        # Net marks include an immediate close-out. Endpoints are not true extremes.
        r=dict(hike=e.hike,date=e.date,prior=e.prior,yield_bp=e.bp,cost_bp=.2,
               worst_bound_bp=min(e.bp,0)-.2,best_bound_bp=max(e.bp,0)-.2,net_bp=e.bp-.2)
        r.update(d1=cash.at[e.date,'d1'],d2=cash.at[e.date,'d2'],
                 through_d1_bp=cash.at[e.date,'through_D1'],through_d2_bp=cash.at[e.date,'through_D2'])
        if e.date in f.index and e.prior in f.index:
            a,b=f.loc[e.prior],f.loc[e.date]
            switch=(a.PRICE_CONTRACT!=b.PRICE_CONTRACT)
            if switch:
                assert a.FORWARD_CONTRACT==b.PRICE_CONTRACT
            start=a.FORWARD if switch else a.PRICE
            if not switch:
                assert np.isclose(b.PRICE-start,old.at[e.date,'D0'])
            r.update(prior_contract=a.PRICE_CONTRACT,contract=b.PRICE_CONTRACT,
                     prior_contract_px=a.PRICE,entry=start,close=b.PRICE,
                     roll_pts=start-a.PRICE,raw_pts=b.PRICE-a.PRICE,change_pts=b.PRICE-start,
                     cost_pts=.02,net_pts=start-b.PRICE-.02)
            # Session-clock proxy only. 23:00 rows are synthetic daily labels.
            first=e.prior+pd.Timedelta(hours=6,minutes=30)
            last=e.date+pd.Timedelta(hours=6)
            intra=raw.loc[first:last]
            intra=intra[(intra.index.hour!=23)|(intra.index.minute!=0)]
            intra=intra[intra.PRICE_CONTRACT==b.PRICE_CONTRACT].PRICE.dropna()
            path=np.r_[start,intra.values,b.PRICE]
            r.update(intraday_marks=len(intra),worst_bound_pts=start-path.max()-.02,
                     best_bound_pts=start-path.min()-.02)
            am=intra.get(e.date+pd.Timedelta(hours=1))
            pm=intra.get(e.date+pd.Timedelta(hours=3,minutes=30))
            if am is not None and pm is not None:
                r.update(pre_pts=am-start,straddle_pts=pm-am,after_pts=b.PRICE-pm)
        rows.append(r)
    df=pd.DataFrame(rows)
    save(df,'path')
    return df


def permutations(first):
    """Reassign intact ordered pairs to eight random non-overlapping month pairs.

    A sorted selection of eight distinct numbers from 0..255 plus 0..7
    gives equiprobable disjoint starts from 0..262. Inverse map fills the
    remaining months uniformly. One permutation per draw for every market.
    """
    rng=np.random.default_rng(20261230)
    months=np.arange(264)
    p=np.empty((N,264),dtype=np.int16)
    paired=np.r_[first,first+1]
    remaining=np.setdiff1d(months,paired)
    assert len(remaining)==248
    for row in p:
        starts=rng.permutation(np.sort(rng.choice(256,8,replace=False))+np.arange(8))
        target=np.r_[starts,starts+1]
        row[paired]=target
        free=np.ones(264,dtype=bool)
        free[target]=False
        row[remaining]=rng.permutation(months[free])
    assert (np.sort(p,axis=1)==months).all()
    return p


def labels(a,spec):
    # Reproduce t11_windows.compare from stored state, including year-turn signs.
    scope,field,bucket=spec
    keep=np.ones(len(a),dtype=bool)
    if scope!='All':
        keep&=(a.jan==(scope=='Jan')).values
    if field=='none':
        return keep
    v=a[field+'_sign'] if field+'_sign' in a else a[field]
    level={'rv':1,'pctile':50}.get(field,0)
    group=np.select([v.isna(),v.gt(level),v.lt(level)],['unknown','above','below'],default='equal')
    if field in ['high','high5','hike_2m']:
        group=np.where(v==1,'yes','no')
    return keep&(group==bucket)


def chance(cases):
    w=scan('t11_windows',parse_dates=['date'])
    s=scan('t11_summary')
    windows=['D0','D1','D2','through_D1','through_D2','pre5']
    s=s[s.window.isin(windows)]
    grid=pd.period_range('2005-01','2026-12',freq='M')
    first=grid.get_indexer(pd.DatetimeIndex(cases.groupby('hike').date.min()).to_period('M'))
    assert len(first)==8
    obs=grid.get_indexer(cases.date.dt.to_period('M'))
    assert set(obs)==set(np.r_[first,first+1])
    perm=permutations(first)
    primary=w[(w.tenor==10)&(w.market=='yield')].sort_values('date').D0.values>0
    n,k=len(obs),primary[obs].sum()
    p=primary.mean()
    z=(k-n*p)/np.sqrt(n*p*(1-p)*(264-n)/263)
    raw=primary[perm[:,obs]].sum(axis=1)
    maximum=np.zeros(N)
    n_cells=0
    for (tenor,market),spec in s.groupby(['tenor','market']):
        a=w[(w.tenor==tenor)&(w.market==market)].sort_values('date')
        idx=grid.get_indexer(a.date.dt.to_period('M'))
        masks=spec[['scope','split','bucket']].drop_duplicates()
        X=np.zeros((len(masks),264))
        X[:,idx]=[labels(a,b) for b in masks.itertuples(index=False,name=None)]
        # Validate group membership against the original search inventory.
        c=spec.pivot(index=['scope','split','bucket'],columns='window',values='n')
        c=c.reindex(index=pd.MultiIndex.from_frame(masks),columns=windows)
        vals=np.full((264,len(windows)),np.nan)
        vals[idx]=a[windows].values
        valid=np.isfinite(vals).astype(float)
        positive=(vals>0).astype(float)
        assert np.array_equal(X@valid,c.values)
        size=valid.sum(axis=0)
        rate=positive.sum(axis=0)/size
        n_cells+=int(((c>0)&(c<size)).sum().sum())
        mat=csr_matrix(X)
        pair=np.concatenate([valid,positive],axis=1)
        for i in range(0,N,250):
            b=perm[i:i+250]
            # A date lacking a 30y sale or a mark contributes no observation.
            x=pair[b].transpose(1,0,2).reshape(264,-1)
            totals=(mat@x).reshape(len(masks),len(b),-1)
            count,up=np.split(totals,2,axis=-1)
            var=count*rate*(1-rate)*(size-count)/(size-1)
            stat=np.divide(np.abs(up-count*rate),np.sqrt(var),out=np.zeros_like(var),where=var>0)
            maximum[i:i+len(b)]=np.maximum(maximum[i:i+len(b)],stat.max(axis=(0,2)))
    nr=int((raw>=k).sum())
    na=int((maximum>=z-1e-10).sum())
    assert na>=nr
    out=dict(draws=N,seed=20261230,raw_exceed=nr,search_exceed=na,p_raw=(1+nr)/(1+N),
             p_search=(1+na)/(1+N),z=z,return_cells=len(s),nonconstant=n_cells)
    save(pd.DataFrame([out]),'chance')
    return out


def match(y,sales):
    a=sales.set_index('date').copy()
    a['last20']=(100*(y.shift()-y.shift(21))).round(6)
    # Include the last year of available Tokyo closes (D−1 minus one year, D−1].
    highs=y.rolling('365D').max()
    for t in a.prior:
        highs.loc[t]=y[(y.index>t-pd.DateOffset(years=1))&(y.index<=t)].max()
    a['high']=y.eq(highs).shift()
    controls=a[a.hike.isna()].sort_index()
    output=[]
    for d,e in a[a.hike.notna()].iterrows():
        group=controls[controls.high==e.high]
        r=dict(date=d,hike=e.hike,hit=e.hit,bp=e.bp,high=e.high)
        if len(group):
            gap=(group.last20-e.last20).abs()
            j=gap.idxmin()
            v=group.loc[j]
            r.update(control=j,control_hit=v.hit,control_bp=v.bp,control_high=v.high,
                     gap_bp=gap.min(),excess=e.hit-v.hit)
            for prefix,dt in [('case',d),('control',j)]:
                i=y.index.get_loc(dt)
                start,end=y.index[i-21],y.index[i-1]
                r[prefix+'_start']=start
                r[prefix+'_end']=end
                if start.year==end.year:
                    r[prefix+'_20_bp']=a.at[dt,'last20']
                else:
                    cut=y.index[y.index.year==start.year][-1]
                    r[prefix+'_turn']=cut
                    r[prefix+'_dec_bp']=100*(y.at[cut]-y.at[start])
                    r[prefix+'_jan_bp']=100*(y.at[end]-y.at[cut])
        output.append(r)
    table=pd.DataFrame(output)
    save(table,'matches')
    return table


def fragility(y,sales,hikes,dates):
    base=sales.set_index('date')
    rows=[]
    def append(key,q):
        z=q.drop_duplicates('date')
        g=q.groupby('hike').hit.mean()
        all_dates=base
        if key=='2024–26':
            all_dates=base[base.index.year>=2024]
        rows.append(dict(subset=key,hikes=len(g),up=z.hit.sum(),n=z.hit.count(),equal_hike=g.mean(),
                         mean_bp=q.groupby('hike').bp.mean().mean(),base_up=all_dates.hit.sum(),base_n=len(all_dates)))
    for m in [1,2,3,4]:
        f=link(base.index,hikes,m).join(base[['bp','hit']],on='date')
        append(f'{m} months',f)
        if m==2:
            main=f
    for h in hikes:
        append('omit '+str(h.date()),main[main.hike!=h])
    append('2024–26',main[main.date.dt.year>=2024])
    annual=pd.Series(sorted(set().union(*dates.values())))
    annual=annual.groupby(annual.dt.year).min()
    for title,dates in [('first nominal sale',annual),('January',base.index[base.index.month==1]),
                        ('first 10y',base.groupby(base.index.year).head(1).index),
                        ('first Tokyo session',y.groupby(y.index.year).head(1).index)]:
        for tag,mask in [(title,True),('except '+title,False)]:
            append(tag,main[main.date.isin(dates)==mask])
            b=base[base.index.isin(dates)==mask]
            rows[-1].update(base_up=b.hit.sum(),base_n=len(b))
    q=pd.DataFrame(rows)
    save(q,'fragility')
    return q


def current(y,hikes):
    x=y.dropna()
    t=x.index[-1]
    year=x[x.index>t-pd.DateOffset(years=1)]
    sale=scan('t11_schedule').query('tenor==10').iloc[0]
    body=' '.join(html.parse(str(C/'jan27_10.html')).getroot().text_content().split())
    assert f'{int(sale.approx_bn):,}' in body and 'January 5, 2027' in body
    summary=dict(latest_hike=hikes[-1],sale=sale.date,offer_bn=sale.approx_bn,last=t,level=x.iloc[-1],
                 first=year.index[0],low=year.min(),low_date=year.idxmin(),high=year.max(),high_date=year.idxmax())
    save(pd.DataFrame([summary]),'today')
    return summary


def chart(cases,sessions,matches):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    g=cases.groupby('hike').hit.mean()
    x=sessions[~sessions.ten].groupby('hike').hit.mean()
    v=matches.groupby('hike').control_hit.mean()
    fig,ax=plt.subplots(figsize=(9,5.8))
    fig.subplots_adjust(left=.20,right=.96,bottom=.14,top=.76)
    ink='#122c40'
    fig.text(.04,.92,'10-year JGB auction days after each BoJ hike',fontsize=17,color=ink,weight='bold')
    fig.text(.04,.863,'Fraction of sessions with a higher 10-year MOF yield than the preceding close',fontsize=11,color=ink)
    for j,(a,color,tag,shape) in enumerate([(g,'#b44b25','Auction days','o'),(x,'#146c74','Other sessions','D'),
                                          (v,'#657585','Matched sales','s')]):
        ax.scatter(100*a.reindex(g.index),np.arange(len(g))+(j-1)*.22,c=color,s=43,marker=shape,label=tag,zorder=3)
    ax.set_yticks(np.arange(len(g)),g.index.strftime('%d %b %Y'))
    ax.set_xticks(np.arange(0,101,20),[f'{i}%' for i in range(0,101,20)])
    ax.set_xlim(-3,103)
    ax.invert_yaxis()
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=7,colors=ink)
    ax.grid(axis='x',color='#dae3ec')
    ax.legend(loc='lower left',bbox_to_anchor=(-.03,1.0),frameon=False,ncol=3)
    fig.text(.04,.025,'Each row has two auction days. The same control may be used twice. Sources  Japan MOF and D16 T11.',fontsize=9,color=ink)
    fig.savefig(D/'jgb.png',dpi=165)
    plt.close(fig)


def run():
    cache()
    y,dates,early,hikes=data()
    sales,rep=fresh(y,dates,early,hikes)
    cases=sales.dropna(subset=['hike'])
    assert (len(cases),cases.hit.sum(),len(sales),sales.hit.sum())==(16,14,264,149)
    h=pd.DatetimeIndex(cases.hike.unique())
    assert len(h)==8
    orig=scan('t11_windows',parse_dates=['date'])
    ten=orig[(orig.market=='yield')&(orig.tenor==10)].sort_values('date')
    assert np.allclose(ten.D0,sales.bp)
    assert ((ten[ten.hike_2m==1].through_D2>0).sum(),(ten.through_D2>0).sum())==(9,137)
    sessions=compare_sessions(y['10Y'],dates,h)
    path=futures(cases)
    odds=chance(cases)
    pairs=match(y['10Y'],sales)
    checks=fragility(y['10Y'],sales,h,dates)
    today=current(y['10Y'],hikes)
    chart(cases,sessions,pairs)
    excess=rep[rep['sample'].isin(['JP5','JP20','JP10 history'])].lift.mean()
    matched=pairs.groupby('hike').excess.mean().mean()
    fresh_sign='agree' if excess>0 else 'reverse' if excess<0 else 'mixed'
    summary=dict(**odds,fresh=fresh_sign,fresh_diff=excess,matched=bool(matched>0),matched_diff=matched)
    (C/'stats.json').write_text(json.dumps(summary,indent=2))
    for t in [rep,checks,pairs,path]:
        print(t.to_string(index=False))
    print(today,summary)


if __name__=='__main__':
    run()
