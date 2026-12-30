"""Reprice the two January baskets and separate quantity changes from the roll.

Definitions, capital calibration and parameter sensitivities follow BMR-Com,
see t06_sources.csv. The price and OI checks use separate contract and CFTC files.
"""
from functools import lru_cache
import json
import numpy as np
import pandas as pd
from common import AUDIT,END
from t06_inputs import DIR,O,EXCH,monthlies,SYM

DEF=json.loads((DIR/'br_index_defs.json').read_text())
MK=DEF['markets']
PRICE=pd.read_csv(DIR/'br_closes.csv',parse_dates=['date']).set_index(['date','sym','contract']).close
FIRST=pd.read_csv(DIR/'closes.csv',parse_dates=['date']).set_index(['date','sym','contract']).close
CIT=pd.read_csv(DIR/'br_positions.csv',parse_dates=['date'])
CIT['net']=CIT.long-CIT.short
assert (DIR/'weights.json').read_bytes()==(DIR/'br_index_defs.json').read_bytes()
for table in ['bcom_target','gsci_reference']:
    for vals in DEF[table].values(): assert abs(sum(vals.values())-100)<0.0001


def yahoo(name):
    path=DIR/(name+'.json')
    if not path.exists(): return pd.Series(dtype=float,index=pd.DatetimeIndex([]))
    r=json.loads(path.read_text())['chart']['result'][0]
    if not r.get('timestamp'): return pd.Series(dtype=float,index=pd.DatetimeIndex([]))
    t=pd.to_datetime(r['timestamp'],unit='s',utc=True).tz_convert('America/New_York')
    d=t.tz_localize(None).normalize()
    assert not d.duplicated().any()
    return pd.Series(r['indicators']['quote'][0]['close'],index=d).loc[:END]


@lru_cache(None)
def generic():
    return pd.DataFrame({('BRN' if a=='BZ' else a):yahoo(a) for a in SYM})


def audit():
    rows=[]
    def record(key,x,source):
        rows.append(dict(key=key,source=source,end=x.last_valid_index(),
                         **{str(t.date()):x.get(t) for t in AUDIT}))
    for a,x in generic().items(): record(a,x,'Yahoo nearby')
    for (a,m),x in PRICE.groupby(level=[1,2]):
        if m=='3M' or (m[1:]=='2027' and m[0] in MK[a].get('bcom','')[:2]+MK[a].get('gsci','')[:2]):
            record(a+' '+m,x.droplevel([1,2]),'BMR delivery')
    for filename,url in monthlies():
        key=filename.split('.')[0]
        if key[-2:]!='27': continue
        a=key[:2] if key[:2]!='BZ' else 'BRN'
        x=yahoo(filename[:-5])
        record(key,x,'Yahoo delivery')
        r=PRICE.loc[END,a,key[2]+'2027']
        assert abs(x.at[END]/r-1)<0.0001,(key,x.at[END],r)
    pd.DataFrame(rows).to_csv(O/'t06_audit.csv',index=False,float_format='%.7g')


@lru_cache(None)
def interest(y):
    raw=pd.read_csv(DIR/f'disagg{y}.zip',encoding='latin-1',dtype=str)
    dates=raw['Report_Date_as_YYYY-MM-DD']
    date='2026-12-21' if y==2026 else '2025-12-23'
    snap=raw[dates.eq(date)]
    oi=pd.Series(snap.Open_Interest_All.astype(int).values,index=snap.CFTC_Contract_Market_Code.str.strip())
    us=pd.Series({s:oi[m.get('cot',m.get('cftc'))] for s,m in MK.items() if 'cot' in m or 'cftc' in m})
    mirror=pd.read_csv(DIR/'br_oi.csv')
    check=mirror[mirror.date==date].set_index('sym').oi
    assert len(us)==20 and (us==check.reindex(us.index)).all()
    return us,date


def norm(v):
    return v/v.sum()


def exact(day,share=.68,part=.55,flat=False):
    # January start and February start contracts from the published schedules.
    prices=PRICE if day==END else FIRST
    x=pd.DataFrame(index=list(MK))
    for ix,tag in [('bcom','b'),('gsci','g')]:
        for i in [0,1]:
            c=pd.Series({s:'3M' if 'lme' in m else m[ix][0 if flat else i]+'2027'
                         for s,m in MK.items() if ix in m})
            x[tag+'contract'+str(i)]=c
            x[tag+'p'+str(i)]=pd.Series({s:prices.at[day,s,k]*MK[s]['unit'] for s,k in c.items()})
    b0=pd.Series(DEF['bcom_multiplier']['2026'])
    b1=pd.Series(DEF['bcom_target']['2027'])/100
    g0,g1=(pd.Series(DEF['gsci_quantity'][s]) for s in ('2026','2027'))
    x['b_old']=norm(b0*x.bp0)
    x['b_target']=b1
    x['b_new']=norm(b1*x.bp1/x.bp0)
    x['g_old']=norm(g0*x.gp0)
    x['g_target']=norm(g1*x.gp0)
    x['g_new']=norm(g1*x.gp1)
    x['size']=pd.Series({s:m['size'] for s,m in MK.items()})
    # Scale all-index money from the 13 supplemental farm reports using start contracts.
    net=CIT[CIT.date.eq('2026-12-21')].set_index('sym').net
    assert len(net)==13
    allocation=share*x.b_old.fillna(0)+(1-share)*x.g_old.fillna(0)
    capital=(net*x.bp0.fillna(x.gp0)*x['size']).sum()/.914/allocation.loc[net.index].sum()
    x['aum_bn']=capital/1e9
    for a,f in [('b',share),('g',1-share)]:
        x[a+'_change_pp']=100*(x[a+'_target']-x[a+'_old'])
        x[a+'_lots']=(x[a+'_new']/x[a+'p1']-x[a+'_old']/x[a+'p0'])*capital*f*part/x['size']
        x[a+'_delta_usd_m']=x[a+'_change_pp']/100*capital*f*part/1e6
    x['lots']=x.b_lots.fillna(0)+x.g_lots.fillna(0)
    x['weight_usd_m']=x.b_delta_usd_m.fillna(0)+x.g_delta_usd_m.fillna(0)
    x['oi'],x['oi_date']=interest(2026)
    x['pct_oi']=100*x.lots/x.oi
    assert abs(x.weight_usd_m.sum())<.001
    return x


def today():
    frame=exact(END)
    for when,key in [(END,'br_index_flows.json'),(pd.Timestamp('2026-12-22'),'index_flows.json')]:
        y=exact(when)
        snap=json.loads((DIR/key).read_text())['estimate']
        published=pd.DataFrame(snap['rows']).set_index('sym')
        assert (y.lots-published.lots.reindex(y.index)).abs().max()<=5.01
        assert abs(y.aum_bn.iloc[0]-snap['total'])<.051
    frame['weight_only_pct_oi']=exact(END,flat=True).pct_oi
    frame['pct_oi_Dec22']=exact(pd.Timestamp('2026-12-22')).pct_oi
    frame['pct_oi_43']=frame.pct_oi*.43/.55
    frame['pct_oi_72']=frame.pct_oi*.72/.55
    frame['pct_oi_B50']=exact(END,share=.50).pct_oi
    frame['pct_oi_B80']=exact(END,share=.80).pct_oi
    frame['name']=pd.Series({s:m['name'] for s,m in MK.items()})
    frame['year']=2027
    frame['asof']=END
    frame['b_published_2026_pct']=pd.Series(DEF['bcom_target']['2026'])
    frame['g_reference_2027_pct']=pd.Series(DEF['gsci_reference']['2027'])
    for y in ['2026','2027']:
        frame['cpw_'+y]=pd.Series(DEF['gsci_quantity'][y])
    frame=frame.sort_values('pct_oi',ascending=False)
    frame.to_csv(O/'t06_rank.csv',index_label='asset',float_format='%.9g')
    return frame


def previous():
    # Retrospective approximation for January 2026. No point-in-time forecast.
    # Nearby contracts only. Missing BCOM components assumed unchanged in price.
    # Price unobserved GSCI components at the relative reference weight, scaled
    # to observed new basket dollars, for the denominator alone.
    p=generic().loc['2025-12-31'].reindex(MK)
    change=p/generic().loc['2024-12-31'].reindex(MK)
    usd=p*pd.Series({k:m['unit'] for k,m in MK.items()})
    b0,b1=[pd.Series(DEF['bcom_target'][y])/100 for y in ['2025','2026']]
    g0,g1=[pd.Series(DEF['gsci_quantity'][y]) for y in ['2025','2026']]
    ref=pd.Series(DEF['gsci_reference']['2026'])/100
    known=(g1*usd).dropna()
    scale=known.sum()/ref.loc[known.index].sum()
    gprice=usd.fillna(scale*ref/g1)
    x=pd.DataFrame(index=list(MK))
    x['b_old']=norm(b0*change.fillna(1)).where(usd.notna(),np.nan)
    x['b_target']=b1
    x['g_old']=norm(g0*gprice).where(usd.notna(),np.nan)
    x['g_target']=norm(g1*gprice).where(usd.notna(),np.nan)
    aum=pd.read_csv(DIR/'money.csv').set_index('date').at['2025-12-23','total']
    x['oi'],x['oi_date']=interest(2025)
    x['b_change_pp']=100*(x.b_target-x.b_old)
    x['g_change_pp']=100*(x.g_target-x.g_old)
    perlot=usd*pd.Series({s:m['size'] for s,m in MK.items()})
    x['weight_only_pct_oi']=aum*1e9*.55*(.68*x.b_change_pp.fillna(0)+.32*x.g_change_pp.fillna(0))/perlot/x.oi
    x['year']=2026
    x['asof']='2025-12-31'
    x['aum_bn']=aum
    return x


def history(f):
    cols=['b_old','b_target','g_old','g_target','b_change_pp','g_change_pp','oi','oi_date',
          'weight_only_pct_oi','aum_bn','asof']
    r=previous()
    years=[]
    for y in range(2010,2028):
        x=pd.DataFrame(index=list(MK))
        x['year']=y
        x['asset']=list(MK)
        if y>=2026:
            x[cols]=(r if y==2026 else f)[cols]
        x['b_public_pct']=pd.Series(DEF['bcom_target'].get(str(y),{}))
        x['g_cpw']=pd.Series(DEF['gsci_quantity'].get(str(y),{}))
        x['g_reference_pct']=pd.Series(DEF['gsci_reference'].get(str(y),{}))
        x['basis']='no annual pair' if y<2026 else ('nearby approximation' if y==2026 else 'provisional delivery')
        years.append(x)
    pd.concat(years).to_csv(O/'t06_annual.csv',index=False,float_format='%.9g')


if __name__=='__main__':
    audit()
    f=today()
    history(f)
    print(f[['pct_oi','weight_only_pct_oi','pct_oi_B50','pct_oi_B80','weight_usd_m']].round(2).to_string())
