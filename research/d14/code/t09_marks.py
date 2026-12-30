"""Prior-close-to-prebid proxies. No auction yield enters their construction."""
from functools import lru_cache
import pandas as pd
import numpy as np
from t09_auction import save
from t09_list import NY, T, folder
from common import yahoo
from intraday import five
from markets import treasury
from paths import paths

FUT=('ZT=F','ZN=F')
YIELDS=('2y','5y','7y')

def panel(syms,kind):
    frames={}
    for sym in syms:
        if kind=='archive':
            x=five(sym)
        else:
            z=yahoo(sym,kind)
            x=z.close.where(z.volume.gt(0)|z.high.gt(z.low)).copy()
            x.index=x.index+pd.Timedelta(minutes=5 if kind=='5m' else 60)
        x=x.tz_convert(NY)
        x.index=x.index.tz_localize(None)
        x=x[~x.index.duplicated(keep=False)]
        frames[sym]=x.loc[x.index.hour>=9]
    return pd.DataFrame(frames)

def pm(q,cmt):
    # 24 Dec traded to 13:15 NY in the M5 archive on early closes.
    t=cmt.index
    def select(minute):
        return q.reindex(t+pd.Timedelta(minutes=minute)).set_axis(t)
    close=select(900)
    early=(t.month==12)&(t.day==24)&close.isna().all(axis=1)
    # Require the 15:00 slot to be outside both tapes, not a null price.
    early &= ~(t+pd.Timedelta(minutes=900)).isin(q.index)
    close.loc[early]=select(780).loc[early]
    return close,pd.Series(np.where(early,'13:00','15:00'),index=t)

def models():
    cmt=treasury()[list(YIELDS)].loc['2003':]
    matrices={'archive':panel(FUT,'archive'),'1h':panel(FUT,'1h'),'5m':panel(FUT,'5m')}
    closes={key:pm(q,cmt) for key,q in matrices.items()}
    # Separate fits for each archive. Fit Yahoo H1 on exact 15:00 endpoints also used at M5.
    reg={}
    for key in ('archive','1h'):
        close,clock=closes[key]
        reg[key]=pd.concat([close.diff(),100*cmt.diff()],axis=1)
    return matrices,closes,reg

def estimate(m,asset):
    # No implicit filling and no substitution within a return. Each comparison is two observed marks.
    q,c,r=m
    ny=asset.date+pd.Timedelta(asset.cut_et+':00')
    src='archive' if asset.date<=pd.Timestamp('2026-04-10') else ('1h' if asset.date<pd.Timestamp('2026-11-01') else '5m')
    model='archive' if src=='archive' else '1h'
    at=ny-pd.Timedelta(minutes=5) if src!='1h' else ny.floor('h')
    out=dict(tape=src,prior_clock=c[src][1].loc[asset.pre],prebid_clock=at.strftime('%H:%M'))
    reference=c[src][0].loc[asset.pre]
    pre=q[src].reindex([at]).iloc[0]
    for symbol,letter in zip(FUT,['tu','ty']):
        out['prior_'+letter]=reference[symbol]
        out['prebid_'+letter]=pre[symbol]
    dp=pre-reference
    if dp.isna().any():
        return out
    # Last 126 completed par-yield days, not 126 non-missing changes. No intercept on a zero move.
    train=r[model].loc[:asset.pre].tail(126)[[*FUT,asset.asset]].dropna()
    out['fit_n']=len(train)
    if len(train)<60:
        return out
    dx=train[list(FUT)].values
    dy=train[asset.asset].values
    beta=np.linalg.lstsq(dx,dy,rcond=None)[0]
    out['bp_tu'],out['bp_ty']=beta
    out['fit_rmse_bp']=np.mean((dy-dx@beta)**2)**.5
    out['into_bp']=dp.values@beta
    out['prebid_pct']=asset.pre_px+out['into_bp']/100
    return out

def run():
    a=pd.read_csv(T/'09_results.csv',parse_dates=['date'])
    frames=[]
    cmt=treasury()
    for tenor,group in a.groupby('asset'):
        b=group.set_index('date').join(paths(cmt[tenor],unit='bp')).reset_index()
        assert b.pre.notna().all() and b.d0.notna().all() and b.d1.notna().all()
        frames.append(b)
    events=pd.concat(frames).sort_values(['date','asset']).reset_index(drop=True)
    models_by_tape=models()
    inferred=pd.DataFrame([estimate(models_by_tape,p) for p in events.itertuples()])
    d=pd.concat([events,inferred],axis=1)
    d['stop_minus_prior_bp']=100*(d.stop_pct-d.pre_px)
    d['proxy_tail_bp']=100*(d.stop_pct-d.prebid_pct)
    d['close_from_prebid_bp']=100*(d.d0_px-d.prebid_pct)
    d['close_from_stop_bp']=100*(d.d0_px-d.stop_pct)
    d['next_leg_bp']=100*(d.d1_px-d.d0_px)
    d['next_from_prebid_bp']=100*(d.d1_px-d.prebid_pct)
    d['next_from_stop_bp']=100*(d.d1_px-d.stop_pct)
    d['prior_leg_bp']=np.nan
    for k in YIELDS:
        sel=d.asset.eq(k)
        d.loc[sel,'prior_leg_bp']=100*cmt[k].diff().reindex(d.pre[sel]).to_numpy()
    # Identify unverified clocks separately. Never substitute prior close for a missing fitted prebid.
    d['proxy_verified_clock_bp']=d.proxy_tail_bp.where(d.published_time)
    d['tail_above_fit_noise_bp']=d.proxy_tail_bp-d.fit_rmse_bp
    d['through_beyond_fit_noise_bp']=-d.proxy_tail_bp-d.fit_rmse_bp
    d['below_prior5_cover']=-d.btc_vs5
    d=d.drop(columns=['fade']).round(8)
    assert d.d0_turn.isna().all() and d.d1_turn.isna().all()
    save(d,'marks')
    print(d.groupby(['group','asset'])[['proxy_tail_bp','proxy_verified_clock_bp']].count())
    print(d[d.group.eq('festive')&d.prebid_pct.isna()][['date','prior_clock','prebid_clock','asset']])
    print(d.d2_turn.notna().sum(),d.groupby('asset').fit_rmse_bp.mean())
    print(d.groupby(['group','asset'])[['proxy_tail_bp','into_bp','close_from_stop_bp','d0','next_leg_bp']].median())
    print(d[d.group.eq('festive')][['date','asset','proxy_tail_bp','close_from_stop_bp','next_leg_bp']].to_string(index=False))

if __name__=='__main__':
    run()
