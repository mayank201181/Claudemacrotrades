"""Market-price adapters. Intraday times are ends of completed bars in UTC."""
from __future__ import annotations

from dataclasses import dataclass
import json

import numpy as np
import pandas as pd

from design import ZONE
from market_sources import CACHE, TABLES, SPOT, ASIA, EM, FUT, MINUTE
from market_clock import CUT, NY, UTC, LON, MIN, parquet_spot, yahoo, raw_future, futures_clock, price_change, carver_start

BERLIN = 'Europe/Berlin'
EUR = ('es','fr','de','ea','ec')
LOCAL = {**dict.fromkeys(EUR,'EUR'), 'kr':'KRW','cn':'CNH','id':'IDR','ph':'PHP','th':'THB',
         'jp':'JPY','ca':'CAD','ch':'CHF','au':'AUD'}
ASIAN = ('JPY', 'AUD', 'SGD')
PEERS = {'EUR': ('GBP','CHF','JPY'), 'CHF': ('EUR','GBP','JPY'), 'JPY': ('EUR','CHF','AUD'),
         'CAD': ('AUD','NZD','GBP'), 'AUD': ('NZD','CAD','JPY'),
         **dict.fromkeys(('KRW','IDR','PHP','THB','CNH','CNY'),ASIAN)}
QUOTES = dict(EUR='EURUSD',GBP='GBPUSD',AUD='AUDUSD',NZD='NZDUSD')
FUT_KEY = dict(SHATZ='FGBS',BUND='FGBL',OAT='FOAT',BONO='FBON',CH10='CONF')
FUT_RELEASE = dict(SHATZ=EUR,BUND=EUR,OAT=('fr',),BONO=('es',),CH10=('ch',))


@dataclass
class Tape:
    """p is already in additive bp. A direct daily series holds changes."""
    asset: str
    releases: tuple
    source: str
    p: pd.Series
    width: int = 0
    close: tuple = ()
    contract: pd.Series | None = None
    unit: str = 'yield bp'
    direct: bool = False
    tag: str = 'daily'

    def __post_init__(self):
        self.p = self.p.dropna().sort_index()
        self.p = self.p.loc[(self.p.index < CUT) & (self.p.index.year >= 2009)]
        assert self.p.index.is_unique and str(self.p.index.tz)==UTC, self.asset
        assert np.isfinite(self.p).all()
        if self.contract is not None:
            self.contract = self.contract.reindex(self.p.index)
            assert self.contract.notna().all()

    @property
    def polarity(self):
        return -1 if self.unit=='price bp' else 1


def at_clock(dates,zone,hm):
    h,m=map(int,hm.split(':'))
    wall=pd.DatetimeIndex(dates)+pd.Timedelta(hours=h,minutes=m)
    return wall.tz_localize(zone,ambiguous='NaT',nonexistent='NaT').tz_convert(UTC)


def daily(key, releases, source, p, zone, hm='17:00', unit='yield bp', direct=False, tag='daily', contract=None):
    q = p.copy().astype(float)
    q.index = at_clock(q.index,zone,hm)
    if contract is not None:
        contract=contract.copy()
        contract.index=q.index
    return Tape(key,releases,source,q,close=(zone,hm),unit=unit,direct=direct,tag=tag,contract=contract)


def price_cache(pair):
    """Only a local speed-up. The source archive pin fixes the cache key."""
    cache=CACHE/(pair+'_'+SPOT[pair]+'.parquet')
    if not cache.exists():
        p,bad,conflict=parquet_spot(pair)
        df=p.to_frame('price')
        df.attrs.update(bad=int(bad),conflict=int(conflict))
        df.to_parquet(cache,engine='pyarrow')
    d=pd.read_parquet(cache,engine='pyarrow')
    return d.price,d.attrs['bad'],d.attrs['conflict']


def fx_check(pair,x,y,width):
    rows=[]
    a=price_change(np.log(x),width).dropna()
    b=price_change(np.log(y),width).dropna()
    for lag in [-60,-5,0,5,60]:
        if lag%width:
            continue
        z=pd.concat([a.rename('oanda'),b.shift(freq=MIN*lag).rename('other')],axis=1,join='inner')
        for zone,g in z.groupby(z.index.tz_convert(NY).strftime('%Z')):
            if len(g)>10:
                rows.append(dict(asset=pair,comparison='Yahoo',zone=zone,width=width,
                                 shift_min=lag,n=len(g),corr=g.oanda.corr(g.other)))
    return rows


def quote_currency(k):
    return k[:3] if k.endswith('USD') else k[-3:]


def fx_tapes():
    rows,checks=[],[]
    spot={}
    for k in SPOT:
        x,bad,amb=price_cache(k)
        rows.append(dict(pair=k,source='OANDA',minutes=5,n=len(x),start=x.index.min(),end=x.index.max(),
                         invalid=bad,ambiguous=amb))
        if k=='bund':
            bund=x
            continue
        spot[quote_currency(k)]=(1 if k.endswith('USD') else -1)*1e4*np.log(x)
        for width in (5,60):
            y,_,_=yahoo(k,width)
            checks.extend(fx_check(k,x[x.index>=y.index.min()-2*MIN*60],y,width))
    pd.DataFrame(checks).to_csv(TABLES/'market_fx_clock.csv',index=False,float_format='%.6g')
    tapes=[Tape('Bund CFD',EUR,'OANDA',1e4*np.log(bund),5,(BERLIN,'17:15'),unit='price bp')]
    for r,c in LOCAL.items():
        if c not in spot or (r in EUR and r!='ea'):
            continue
        names=EUR if r in EUR else (r,)
        base=spot[c]
        peer=base-sum(spot[cc].reindex(base.index)/3 for cc in PEERS[c])
        for asset,q in [(c,base),(c+' peers',peer)]:
            tapes.append(Tape(asset,names,'OANDA',q,5,(NY,'17:00'),unit='FX bp'))
    for width in [5,30,60]:
        d={}
        extra={'cn':'CNY'} if width!=30 else {}
        for c in list(ASIAN)+EM+list(extra.values()):
            pair=QUOTES.get(c,'USD'+c)
            x,bad,amb=yahoo(pair,width)
            rows.append(dict(pair=pair,source='Yahoo',minutes=width,n=len(x),start=x.index.min(),end=x.index.max(),
                             invalid=bad,ambiguous=amb))
            d[c]=(1 if pair.endswith('USD') else -1)*1e4*np.log(x)
        for r,c in {**{r:c for r,c in LOCAL.items() if c in EM},**extra}.items():
            peer=d[c]-sum(d[cc].reindex(d[c].index)/3 for cc in ASIAN)
            for asset,q in [(c,d[c]),(c+' peers',peer)]:
                tapes.append(Tape(asset,(r,),f'Yahoo {width}m',q,width,(NY,'17:00'),unit='FX bp'))
    # Common, independently timed daily fixing for thin Asian pairs.
    refs={}
    for c in ASIA:
        raw=pd.read_csv(CACHE/f'{c}_ref.csv',index_col='TIME_PERIOD',parse_dates=['TIME_PERIOD'])
        refs[c]=np.log(raw.OBS_VALUE.dropna())*1e4
    for r in ('kr','id','ph','th','cn'):
        c='CNY' if r=='cn' else LOCAL[r]
        for asset,x in [(c,refs['USD']-refs[c]),(c+' peers',sum(refs[j]/3 for j in ASIAN)-refs[c])]:
            tapes.append(daily(asset,(r,),'ECB',x,BERLIN,'14:15','FX bp',tag='ECB fix'))
    pd.DataFrame(rows).to_csv(TABLES/'market_quote_checks.csv',index=False)
    return tapes,bund


def futures_tapes(bund):
    trials=futures_clock(bund)
    out=[]
    checks=[]
    for k in FUT:
        key=FUT_KEY[k]
        releases=FUT_RELEASE[k]
        x=raw_future(k)
        eod=x[(x.index.hour==23)&(x.index.minute==0)].copy()
        eod.index=eod.index.normalize()
        out.append(daily(key,releases,'Carver',1e4*np.log(eod.PRICE),BERLIN,'17:15',
                         'price bp',contract=eod.PRICE_CONTRACT))
        if k=='CH10':
            continue
        # Start timestamps. Accept only unambiguous, fixed-width regimes
        # that correlate most with the proxy at the correct shift in that season.
        for w in [15,60]:
            trial=trials[(trials.asset==k)&(trials.width==w)].copy()
            if trial.empty:
                continue
            ok=trial[(trial.clock_shift_min==w)&(trial.n>=200)&(trial['corr']>.40)&
                     (trial['corr']==trial.groupby(['year','zone'])['corr'].transform('max'))]
            allowed=set(zip(ok.year,ok.zone))
            p=x[(x.index.second==0)&(x.index.minute%w==0)].between_time('06:00','20:59')
            t=carver_start(p.index,w)
            london=t.tz_convert(LON)
            mixed=((london.hour-t.tz_convert(NY).hour)%24==4)&(w==15)&(london.year<2020)
            zones=np.where(mixed,'mixed',london.strftime('%Z'))
            period=[(year,dst) in allowed for year,dst in zip(t.year,zones)]
            # Exclude clock transitions within mixed years and nonstandard bars.
            if w==15:
                period &= np.isin(t.year,[2010,2011,2012,2013,2014,2017,2018,2019])
            else:
                period &= t.year>=2022
            if not np.any(period):
                continue
            p=p.loc[period].copy()
            p.index=t[period].tz_convert(UTC)+w*MIN
            # Late electronic close, separate from the Indicative/Eurex
            # settlement. Compare the 14:00-to-close tape with the CFD.
            close=19 if k=='BONO' else 22
            until=(close-14)*60
            ends=p.index[(p.index.tz_convert(BERLIN).hour==close)&(p.index.minute==0)]
            same=price_change(p.PRICE_CONTRACT,until).eq(0)
            a=price_change(p.PRICE,until).where(same).reindex(ends)
            b=price_change(bund,until).reindex(ends)
            matched=pd.concat([a,b],axis=1).dropna()
            checks.append(dict(asset=key,width=w,local_hour=close,reference='Bund CFD',
                               n=len(matched),corr=(matched.iloc[:,0].corr(matched.iloc[:,1])
                                                    if len(matched)>20 else np.nan)))
            day_clock=(BERLIN,f'{close}:00') if len(matched)>20 else ()
            out.append(Tape(key,releases,f'Carver {w}m',1e4*np.log(p.PRICE),w,day_clock,
                            contract=p.PRICE_CONTRACT,unit='price bp'))
    pd.DataFrame(checks).to_csv(TABLES/'market_late_clock.csv',index=False,float_format='%.6f')
    return out


def minute_futures(bund):
    """Fixed quarterly symbols. No roll stitching or use of deferred quotes.

    Test clock alignment against an independently timed CFD before using
    any contract. Exclude every date outside its front-quarter interval.
    """
    out,checks=[],[]
    for symbol,contracts in MINUTE.items():
        left=pd.Timestamp('2025-09-01' if symbol=='FGBS' else '2026-09-01',tz=UTC)
        for expiry in contracts:
            # Five weekdays before the last trading date in the file name.
            right=pd.Timestamp(expiry,tz=UTC)-pd.offsets.BDay(5)
            x=pd.read_parquet(CACHE/f'EUREX_{symbol}_{expiry}_M.parquet',engine='pyarrow')
            x.index=pd.to_datetime(x.time,utc=True)+MIN
            assert x.index.is_unique and x.index.is_monotonic_increasing
            assert x.index.second.max()==0 and x.low.gt(60).all() and x.high.lt(180).all()
            assert x.close.between(x.low,x.high).all() and x.open.between(x.low,x.high).all()
            x=x[(x.index>left)&(x.index<=right)].copy()
            left=right
            ref=bund.loc[x.index.min()-120*MIN:x.index.max()+120*MIN]
            session=x.close.between_time('07:00','16:00')
            for width in [5,15]:
                dx=price_change(session,width).dropna()
                dy=price_change(ref,width).dropna()
                scores={}
                for lag in [-60,-15,-5,-1,0,1,5,15,60]:
                    pair=pd.concat([dx.shift(freq=lag*MIN),dy],axis=1,join='inner').dropna()
                    r=pair.iloc[:,0].corr(pair.iloc[:,1])
                    scores[lag]=r
                    checks.append(dict(asset=symbol,expiry=expiry,width=width,shift_min=lag,
                                       reference='Bund CFD',n=len(pair),corr=r))
                assert scores[0]==max(scores.values()) and scores[0]>.40
            out.append(Tape(symbol,EUR,f'Eurex 1m {expiry}',1e4*np.log(x.close),1,
                            (BERLIN,'22:00'),unit='price bp'))
    pd.DataFrame(checks).to_csv(TABLES/'market_minute_clock.csv',index=False,float_format='%.6f')
    return out


def rates():
    """Attach a session cut to date-only series for event-day classification only."""
    out=[]
    def add(key,rs,src,x,hm='17:00',tag='daily'):
        zone=BERLIN if key.startswith('DE') else ZONE[rs[0]]
        out.append(daily(key,rs,src,100*x,zone,hm,tag=tag))
    def read(fname,**kw):
        return pd.read_csv(CACHE/fname,index_col=0,parse_dates=[0],**kw).sort_index()
    audit=[]
    def official(code,y):
        return read(f'{code}{y}_official.csv',comment='#').value
    def check(key,main,other,note,minimum=100):
        match=pd.concat([main,other],axis=1).dropna().loc['2009-12-01':'2026-12-24']
        assert match.index.is_unique and len(match)>=minimum
        difference=(match.iloc[:,0]-match.iloc[:,1]).abs()*100
        audit.append(dict(asset=key,comparison=note,n=len(match),first=match.index[0].date(),
                          last=match.index[-1].date(),max_abs_bp=difference.max(),
                          median_abs_bp=difference.median(),change_corr=match.diff().corr().iloc[0,1]))
        return difference.max()
    for y in [2,10]:
        b=read(f'bb{y}.csv',skiprows=9,header=None,na_values='.')[1].dropna()
        add(f'DE{y}Y',EUR,'BBSSY',b,'12:00','DE midday')
        # The constant maturity curve and the specific current security
        # differ. Keep separate horizons and retain the indicative closes.
        de=official('de',y)
        fr=official('fr',y)
        add(f'DE{y}Y',EUR,'BBSIS',de,'12:00','DE curve')
        add(f'FR{y}Y',('fr',),'BdF TEC',fr,'12:00','FR TEC')
        check(f'DE{y}Y',de,b,'BBSIS vs BBSSY')
        check(f'DE{y}Y',de,read('de_curve.csv')[f'{y}Y'],'BBSIS vs sovereign-rates')
        check(f'DE{y}Y',de,read('de_yield.csv')[f'yield_{y}_year'],'BBSIS vs datasets')
        for iso,code in [('ger','DE'),('fr','FR')]:
            q=pd.read_csv(CACHE/f'{iso}{y}.csv',skipinitialspace=True)
            q.index=pd.to_datetime(q.Date,format='%m/%d/%y')
            q=q[q.index.dayofweek<5]
            add(f'{code}{y}Y',EUR if iso=='ger' else ('fr',),'OHLC',q.Close,'18:00')
            check(f'{code}{y}Y',de if iso=='ger' else fr,q.Close.sort_index(),'official curve vs OHLC')
    sp=read('es_curve.csv')
    es=read('es2.csv',date_format='%m/%d/%Y')
    add('ES2Y',('es',),'Spain OHLC',es.Price[es.index.dayofweek<5],'18:00')
    for y in [3,10]:
        add(f'ES{y}Y',('es',),'BdE',sp[f'{y}Y'],'12:00','Spain reference')
    g10=json.loads((CACHE/'g10.json').read_text())
    def central(key):
        d=pd.Series(dict(g10[key]),dtype=float)
        d.index=pd.to_datetime(d.index)
        return d
    au=read('RBA.csv',skiprows=10,date_format='%d-%b-%Y')
    ch=read('ch.csv')
    c1=read('ca_all.csv')
    c2=read('ca_core.csv')
    ph=read('ph.csv')
    jp=read('jgb.csv',skiprows=1,na_values='-')
    jp_official=read('jgb_live.csv',skiprows=1,na_values='-')
    for y in [2,10]:
        au_y=au[f'FCMYGBAG{y}D']
        jp_y=official('jp',y)
        sw=official('snb',y)
        ca=official('boc',y)
        add(f'AU{y}Y',('au',),'RBA F2',au_y,'16:30')
        add(f'PH{y}Y',('ph',),'BVAL',ph[f'{y}Y'],'16:00')
        add(f'JP{y}Y',('jp',),'MoF',jp_y,'15:00')
        add(f'CH{y}Y',('ch',),'SNB',sw)
        add(f'CA{y}Y',('ca',),'BoC',ca,'16:00')
        check(f'AU{y}Y',au_y,official('au',y),'RBA F2 vs archive')
        check(f'JP{y}Y',jp_y,jp[f'{y}Y'],'MoF vs codex-inputs')
        check(f'JP{y}Y',jp_y,jp_official[f'{y}Y'],'archive vs official MoF')
        check(f'CH{y}Y',sw,ch[f'CH_{y}Y'],'SNB vs processed')
        check(f'CA{y}Y',ca,c1[f'BD.CDN.{y}YR.DQ.YLD'],'BoC vs GoC archive')
        check(f'CA{y}Y',ca,central('CAD') if y==2 else c2.CA_10Y,'BoC vs second archive')
    for y in [1,10]:
        th=read(f'th{y}.csv',date_format='%m/%d/%Y')
        add(f'TH{y}Y',('th',),'Thailand OHLC',th.Price[th.index.dayofweek<5])
    k=read('kr_bonds.csv')
    add('KR2Y',('kr',),'ECOS',k.ktb2,'16:00')
    add('KR10Y',('kr',),'ECOS',k.ktb10.combine_first(read('kr10.csv')['0']),'16:00')
    cn=json.loads((CACHE/'cgb_ytm.json').read_text())
    ytm=pd.DataFrame(cn['rows'],index=pd.to_datetime(cn['dates']),columns=cn['terms'])
    old=pd.read_csv(CACHE/'cn_curve.csv',parse_dates=['日期'])
    old=old[old['曲线名称']=='中债国债收益率曲线'].set_index('日期')['10年']
    for y,curve in [(2,ytm['2Y']),(10,ytm['10Y'].combine_first(old))]:
        full=official('mofcn',y)
        check(f'CN{y}Y',curve,full,'ChinaBond vs MoF')
        # MOF China extends early coverage. Keep its full history
        # separate to avoid a transition between two quote precisions.
        add(f'CN{y}Y',('cn',),'ChinaBond',curve)
        add(f'CN{y}Y',('cn',),'MOF China',full,tag='CN curve')
    idn=pd.read_csv(CACHE/'phei_igsyc.csv',parse_dates=['val_date'])
    curve=idn.pivot(index='val_date',columns='tenor_y',values='yield_pct')
    other=json.loads((CACHE/'id_curves_data.json').read_text())
    hist=other['curves']['igs']['hist']
    verify=pd.DataFrame(hist['v'],index=pd.to_datetime(hist['d']),columns=other['key'])
    for y in [2,10]:
        both=pd.concat([curve[y],verify[y]],axis=1).dropna()
        assert len(both)>=10 and np.allclose(both.iloc[:,0],both.iloc[:,1],atol=.0001)
        check(f'ID{y}Y',curve[y],verify[y],'PHEI IGSYC vs second archive',minimum=10)
        add(f'ID{y}Y',('id',),'PHEI IGSYC',curve[y],tag='daily' if y==2 else 'ID curve')
    for y in [5,10]:
        add(f'ID{y}Y',('id',),'DJPPR',read('id_curve.csv')[f'y{y}'])
    pd.DataFrame(audit).to_csv(TABLES/'market_rate_checks.csv',index=False,float_format='%.6f')
    kept=json.loads((CACHE/'kept.json').read_text())['moves']
    for k,rs in [('FGBL',EUR),('FGBS',EUR),('FOAT',('fr',)),('FBON',('es',))]:
        change=pd.Series(kept[k]['front'],dtype=float)
        change.index=pd.to_datetime(change.index)
        out.append(daily(k+' implied',rs,'Eurex via Moves',change,BERLIN,'17:15',direct=True))
    return out


def load_tapes():
    spot,bund=fx_tapes()
    all_tapes=spot+futures_tapes(bund)+minute_futures(bund)+rates()
    cov=[]
    for t in all_tapes:
        cov.append(dict(asset=t.asset,source=t.source,release=' '.join(t.releases),unit=t.unit,
                        polarity=t.polarity,n=len(t.p),minutes=t.width,first=t.p.index.min(),last=t.p.index.max(),
                        day_clock=' '.join(t.close),tag=t.tag))
    pd.DataFrame(cov).to_csv(TABLES/'market_coverage.csv',index=False)
    return all_tapes


if __name__=='__main__':
    rates()
    load_tapes()
