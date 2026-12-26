"""Item 3, Thai customs. Run with shared.D12 available and pyarrow on PYTHONPATH.

The primary panel is D12 t3_events. Recompute surprises from the actual and
consensus columns, check the pinned D12 quote convention, then test transfer,
time stability, volatility controls, a frozen sensitivity grid and paths.
The coordinator computes the permutation family and cross-topic FDR.
"""
from functools import lru_cache
import io
import json

import numpy as np
import pandas as pd

from shared import TABLES, d12
from i3_sources import acquire, LOCAL

NY='America/New_York'
DAY=pd.Timedelta(days=1)
MIN=pd.Timedelta(minutes=1)
CUTOFF=pd.Timestamp('2026-12-26',tz='UTC')
DEC=pd.Timestamp('2026-12-01')


def save(df, name):
    df.to_csv(TABLES/f'i3_{name}.csv', index=False, float_format='%.10g')


def verify(df, name):
    # Compare with the same date serialisation as save(). Allow the rounding of
    # input columns on replay, but never overwrite a reference file in this mode.
    got=pd.read_csv(io.StringIO(df.to_csv(index=False,float_format='%.10g')))
    expected=pd.read_csv(TABLES/f'i3_{name}.csv')
    pd.testing.assert_frame_equal(got,expected,rtol=2e-7,atol=2e-8,check_dtype=False)



def surprises(actual, consensus):
    # D12 t3_inputs.calendar, applied separately to each report.
    errors = (actual-consensus).round(6)
    sd = errors.shift().expanding(min_periods=2).std(ddof=1)
    return errors,sd,errors/sd.replace(0,np.nan)


def group(z, actual, deficit=True):
    if pd.isna(z):
        return 'warm-up'
    if abs(z)<1:
        return 'ordinary'
    if z<=-1 and (not deficit or actual<0):
        return 'miss'
    return 'other'


def yahoo(file,minutes):
    """As D12 common._bars, but stamp every candle by its completion in UTC."""
    d,=json.loads((LOCAL/file).read_text())['chart']['result']
    assert d['meta']['symbol']==file[:3]+'=X'
    index=pd.to_datetime(d['timestamp'],unit='s',utc=True)+minutes*MIN
    bars=pd.DataFrame(d['indicators']['quote'][0],index=index,dtype=float)
    assert bars.index.is_unique and index.is_monotonic_increasing
    return bars.loc[:CUTOFF,['open','high','low','close']].dropna(subset=['close'])


def at17(day):
    return pd.Timestamp(day).normalize().tz_localize(NY).replace(hour=17).tz_convert('UTC')


def pct(a,b):
    return 100*(b/a-1)


def thai_panel():
    q = pd.read_csv(io.BytesIO(d12('tables/t3_events.csv')),parse_dates=['day','prior','after'])
    q['release_utc']=pd.to_datetime(q.release_utc,utc=True)
    q['first_utc']=pd.to_datetime(q.first_utc,utc=True)
    assert q.release_utc.is_monotonic_increasing and q.release_utc.is_unique
    e,sd,z=surprises(q.actual_bn,q.consensus_bn)
    for a,b in [(e,q.error_bn),(sd,q.prior_sd_bn),(z,q.z),
                (pct(q.thb_start,q.thb_d1),q.spot_d1)]:
        np.testing.assert_allclose(a,b,rtol=1e-6,atol=1e-7,equal_nan=True)
    q['z']=z
    q['classification']=[group(v,a) for v,a in zip(z,q.actual_bn)]
    assert q.classification.eq('miss').equals(q.group.eq('Larger deficit'))
    assert q.classification.eq('ordinary').equals(q.group.eq('Ordinary'))
    # Frozen daily indication is deliberately not a close.
    q.loc[q.spot_d0.isna(),'thb_d0']=np.nan
    assert ((q.after.isna()) | (q.day.dt.year==q.after.dt.year)).all()
    t=q.z.notna() & q.spot_d1.notna()
    # Split all eligible time-ordered dates before selecting either group.
    q.loc[t,'half']=np.where(np.arange(t.sum()) < t.sum()//2,'first','second')
    q['spot_exact_1h']=q.spot_1h.where(q.lag_min==60)
    return q


def thai_daily():
    """D12 FX date convention. True ranges and one-day log RV in percent at D−1."""
    daily = pd.concat(pd.read_parquet(p) for p in sorted(LOCAL.glob('OANDA_USDTHB_*_D_*.parquet')))
    t=pd.to_datetime(daily.time,unit='s',utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all()
    daily.index=t.dt.tz_localize(None).dt.normalize()+DAY
    daily=daily.loc[(daily.index<DEC) & (daily.index.weekday<5),['open','high','low','close']]
    # For December aggregate USDTHB hourly OHLC through 17 NY, date in NY.
    r=yahoo('THB=X_1h_2025-01-01.json',60)
    local=r.index.tz_convert(NY).tz_localize(None)
    label=local.normalize()+pd.to_timedelta((local.hour>17).astype(int),unit='D')
    recent=r.groupby(label).agg(dict(open='first',high='max',low='min',close='last'))
    recent=recent[(recent.index>=DEC)&(recent.index.weekday<5)&(recent.index<=pd.Timestamp('2026-12-24'))]
    close17=r[local.hour==17].close.copy()
    close17.index=close17.index.tz_convert(NY).tz_localize(None).normalize()
    np.testing.assert_allclose(recent.close,close17.reindex(recent.index))
    tape=pd.concat([daily, recent]).sort_index()
    tape=tape[~tape.index.strftime('%m-%d').isin(['12-25','01-01'])]
    tape=tape[~tape.index.isin(pd.to_datetime(['2016-12-26','2017-01-02','2022-12-26']))]
    assert tape.index.is_unique
    prior=tape.close.shift()
    tr=pd.concat([tape.high-tape.low,(tape.high-prior).abs(),(tape.low-prior).abs()],axis=1).max(axis=1)
    return tape.assign(atr20_thb=tr.rolling(20).mean(),
                       rv20_daily_pct=100*np.log(tape.close).diff().rolling(20).std(ddof=1))


@lru_cache(maxsize=5)
def minute(month):
    if month=='2026-12':
        return yahoo('THB=X_5m_2026-10-29.json',5).round(5)
    file,=LOCAL.glob('t3_OANDA_USDTHB_USDTHB_1_'+month+'-*.parquet')
    b=pd.read_parquet(file)
    b.index=pd.to_datetime(b.time,unit='s',utc=True)+MIN
    assert b.index.is_unique and b.index.is_monotonic_increasing
    return b[['open','high','low','close']]


def path(r):
    """Long USD is only a sign convention. Zero is an attainable excursion at entry."""
    if pd.isna(r.first_utc):
        return {}
    start=r.first_utc
    end=at17(r.after) if pd.notna(r.after) else pd.Timestamp('2026-12-25 10:10:00',tz='UTC')
    assert start.year == end.year and end > start
    b=minute(start.strftime('%Y-%m'))
    if end.month!=start.month:
        b=pd.concat([b,minute(end.strftime('%Y-%m'))])
    a=r.thb_start
    assert abs(b.at[start,'close']-a)<1e-4
    y=b[(b.index>start)&(b.index<=end)]
    # A stale indication is shown for the open event but never scored as D0 or D+1.
    if pd.isna(r.after):
        frozen=b.loc[end:at17(r.day)]
        assert frozen.close.eq(34.02).all() and len(frozen)==143
        assert b.loc[:end].close.iloc[-2]!=34.02
    low=y.low.copy()
    high=y.high.copy()
    low.loc[start]=high.loc[start]=a
    # Include the closing marks even when the last active one-minute bar was earlier.
    if pd.notna(r.after):
        for t,value in [(at17(r.day),r.thb_d0),(end,r.thb_d1)]:
            low.loc[t]=min(value,low.get(t,value))
            high.loc[t]=max(value,high.get(t,value))
    up=high.max()-a
    dn=low.min()-a
    # Same elapsed horizon on ordinary days for the last changing holiday indication.
    upto=y.loc[r.release_utc+390*MIN:r.release_utc+400*MIN].close
    elapsed=upto.iloc[-1] if len(upto) else np.nan
    endprice=r.thb_d1 if pd.notna(r.after) else y.close.iloc[-1]
    return dict(path_status='complete' if pd.notna(r.after) else 'holiday indication only',
                path_to_utc=end,bars=len(y),last_active_bar_utc=y.index[-1],
                min_utc=low.idxmin(),max_utc=high.idxmax(),adverse_thb=dn,favourable_thb=up,
                adverse_atr=dn/r.atr20_thb,favourable_atr=up/r.atr20_thb,
                daily_sigma_thb=a*r.rv20_daily_pct/100,
                abs_end_in_daily_sigma=abs(pct(a,endprice))/r.rv20_daily_pct,
                abs_end_atr=abs(endprice-a)/r.atr20_thb,
                at_400min_utc=upto.index[-1] if len(upto) else pd.NaT,
                at_400min_thb=elapsed,spot_400min=pct(a,elapsed))


def risk_legs(t,q):
    """Expose both sides of each calendar turn and sufficient statistics for RV/ATR."""
    rows=[]
    for r in q.itertuples():
        v=t.loc[:r.prior].tail(21).copy()
        assert len(v)==21
        prev=v.close.shift()
        lr=100*np.log(v.close).diff()
        tr=pd.concat([v.high-v.low,(v.high-prev).abs(),(v.low-prev).abs()],axis=1).max(axis=1)
        for year,x in v.iloc[1:].groupby(v.index[1:].year):
            a,b=x.index[0],x.index[-1]
            rows.append(dict(release_day=r.day,classification=r.classification,year=year,
                             from_close=v.index[v.index.get_loc(a)-1],to_close=b,n=len(x),
                             start=prev.at[a],end=v.close.at[b],log_return_sum_pct=lr.loc[a:b].sum(),
                             log_return_sum_sq_pct2=(lr.loc[a:b]**2).sum(),
                             contribution_to_atr20_thb=tr.loc[a:b].sum()/20))
    save(pd.DataFrame(rows),'risk_legs')


def attach(q):
    t=thai_daily()
    risk_legs(t,q)
    pre=t.reindex(q.prior)
    np.testing.assert_allclose(q.thb_prior,pre.close,atol=1e-4)
    for col in ['atr20_thb','rv20_daily_pct']:
        q[col]=pre[col].to_numpy()
        assert q[col].gt(0).all()
    paths=pd.DataFrame([path(r) for r in q.itertuples()])
    out=q.join(paths)
    assert (out.loc[out.spot_d1.notna(),'path_status']=='complete').all()
    # Independent auditable coverage check. The last November minute archive
    # ends at 07:56 UTC on 30 Nov. D+1 is wholly inside the outcome window.
    # The full D+1 candle must be contained in the recorded extrema. If not,
    # fail rather than silently retain a truncated path or invent its timestamp.
    out['d1_high_thb']=t.high.reindex(out.after).to_numpy()
    out['d1_low_thb']=t.low.reindex(out.after).to_numpy()
    full=out[out.spot_d1.notna()]
    assert (full.d1_high_thb<=full.thb_start+full.favourable_thb+1e-8).all()
    assert (full.d1_low_thb>=full.thb_start+full.adverse_thb-1e-8).all()
    return out


def compare(x, column, label):
    a=x.loc[x.classification.eq('miss'),column].dropna().abs()
    b=x.loc[x.classification.eq('ordinary'),column].dropna().abs()
    ma=a.median() if len(a) else np.nan
    mb=b.median() if len(b) else np.nan
    return dict(sample=label,measure=column,miss_n=len(a),miss_median_abs=ma,
                ordinary_n=len(b),ordinary_median_abs=mb,difference=ma-mb)


def matched(q, emit=save):
    """Nearest ordinary with replacement in log RV. Max ratio 1.25, ties earlier."""
    pairs=[]
    summaries=[]
    for col in ['spot_d1','net_d1','net_day_d1']:
        x=q.dropna(subset=[col])
        summaries.append(compare(x,col,'all with this clock'))
        misses=x[x.classification.eq('miss')]
        pool=x[x.classification.eq('ordinary')]
        for r in misses.itertuples():
            loss=np.abs(np.log(pool.rv20_daily_pct/r.rv20_daily_pct))
            j=loss.idxmin()
            c=pool.loc[j]
            ok=loss.loc[j]<=np.log(1.25)
            pairs.append(dict(measure=col,day=r.day,rv_pct=r.rv20_daily_pct,abs_move=abs(getattr(r,col)),
                              ordinary_day=c.day,ordinary_rv_pct=c.rv20_daily_pct,ordinary_abs_move=abs(c[col]),
                              rv_max_min_ratio=np.exp(loss.loc[j]),accepted=ok,
                              raw_abs_pct=abs(r.spot_d1),ordinary_raw_abs_pct=abs(c.spot_d1)))
        y=pd.DataFrame(pairs)
        y=y[y.measure.eq(col) & y.accepted]
        for a,b,metric in [('abs_move','ordinary_abs_move',col),('raw_abs_pct','ordinary_raw_abs_pct','same pairs raw')]:
            if col!='net_d1' and metric=='same pairs raw':
                continue
            summaries.append(dict(sample='matched on RV20',measure=metric,miss_n=len(y),
                             miss_median_abs=y[a].median(),ordinary_n=len(y),ordinary_median_abs=y[b].median(),
                             difference=y[a].median()-y[b].median(),unique_controls=y.ordinary_day.nunique(),
                             paired_larger=(y[a]>y[b]).sum(),paired_median_diff=(y[a]-y[b]).median(),
                             miss_median_rv=y.rv_pct.median(),ordinary_median_rv=y.ordinary_rv_pct.median(),
                             largest_rv_ratio=y.rv_max_min_ratio.max()))
    emit(pd.DataFrame(pairs),'matched_pairs')
    emit(pd.DataFrame(summaries),'controls')


def fragility(q, emit=save):
    rows=[]
    for cut in [.5,.75,1.,1.5]:
        d=q.copy()
        d['classification']=np.select([(q.actual_bn<0)&(q.z<=-cut),q.z.abs()<cut],
                                       ['miss','ordinary'],default='other')
        for k in ['spot_exact_1h','spot_1h','spot_d0','spot_d1']:
            rows.append(dict(cut=cut,**compare(d,k,'symmetrical ordinary band')))
    emit(pd.DataFrame(rows),'fragility')


def main(offline=False):
    from i3_transfer import transfers
    if offline:
        q=pd.read_csv(TABLES/'i3_events.csv', parse_dates=['day'])
        foreign=pd.read_csv(TABLES/'i3_transfer_events.csv', parse_dates=['day'])
        emit=verify
    else:
        acquire()
        q=attach(thai_panel())
        save(q,'events')
        foreign=None
        emit=save
    cols=['day','classification','path_status','first_utc','thb_start','after','path_to_utc','bars',
          'last_active_bar_utc','d1_high_thb','d1_low_thb','min_utc','max_utc','adverse_thb','favourable_thb','atr20_thb',
          'adverse_atr','favourable_atr','rv20_daily_pct','daily_sigma_thb','spot_d1','abs_end_atr',
          'abs_end_in_daily_sigma','at_400min_utc','at_400min_thb','spot_400min']
    emit(q.loc[q.classification.isin(['miss','ordinary']),cols],'paths')
    rows=[compare(q,'spot_d1','Thai full')]
    for half in ['first','second']:
        x=q[q.half.eq(half)]
        rows.append(dict(**compare(x,'spot_d1',half),first=x.day.min(),last=x.day.max(),eligible=len(x)))
    rows.extend(transfers(foreign))
    emit(pd.DataFrame(rows),'fresh')
    matched(q,emit)
    fragility(q,emit)
    complete=q[q.spot_d1.notna()]
    path_cols=['adverse_thb','favourable_thb','adverse_atr','favourable_atr','atr20_thb',
               'rv20_daily_pct','abs_end_in_daily_sigma','abs_end_atr','spot_400min','spot_exact_1h']
    emit(pd.DataFrame([compare(complete,c,'completed, absolute magnitudes') for c in path_cols]),'path_summary')
    if offline:
        print('Thai paths, transfers, matches, fragility and summaries replayed from published ledgers.')
    else:
        from i3_chart import draw
        draw()


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline',action='store_true',help='Verify derived tables from saved event ledgers')
    main(parser.parse_args().offline)
