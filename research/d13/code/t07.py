"""China official PMIs. Preserve the survey clock, mark the fallback, never use previous as consensus."""
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd

from common import ROOT, CACHE, INPUTS, get, gitfile, yahoo, audit
from t02_markets import futures, MAIN, WORK
from clocks import minutes, nyclose
from daily import paths
from states import panel, nearest, conditions
from event_stats import save, summarize

FF = ('https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/'
      '708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv')
TV = 'us_surveys/nonus_calendar_tradingview_20261226.csv'
C33='b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba'
M, N = 'Manufacturing','Non-manufacturing'
ASSETS = {'AUDUSD':None,'USDCNH':None,'HSCEI':'^HSCE','Copper':'HG=F','Iron ore':'TIO=F','SHFE copper':'SHFE_cu','DCE ore':'DCE_i'}
CHINA = ('SHFE copper','DCE ore')
DATA, DETAIL = ROOT/'data',ROOT/'detail'
WINDOWS = {
    'm30':'last completed pre bar to +30 minutes (%)',
    'm60':'last completed pre bar to +60 minutes (%)',
    'release_close':'last intraday pre bar to release-date close (%)',
    'release_next':'last intraday pre bar to next close, ≤2 calendar days (%)',
    'day':'prior close to same-date close (%)',
    'd0':'prior close to first available close on/after release, ≤2 calendar days (%)',
    'd1':'prior close to subsequent close, ≤2 calendar days from release (%)',
    'd1_dec':'prior close to final Dec close if next close crosses 31 Dec (%)',
    'd1_jan':'final Dec close to next close, ≤2 calendar days from release (%)',
    'd0_dec':'prior close to final Dec close when first mark is in Jan (%)',
    'd0_jan':'final Dec close to first close in Jan, ≤2 calendar days (%)',
    'release_next_dec':'intraday pre mark to final Dec close if next close crosses 31 Dec (%)',
    'release_next_jan':'final Dec close to subsequent close, ≤2 calendar days (%)',
    'broad30':'last full hour close 30m before to first full hour close 30m after, copper only (%)',
    'hk_open30':'previous HK close to 10:00 Hong Kong, 09:30 release only (%)',
    'hk_open60':'previous HK close to 10:30 Hong Kong, 09:30 release only (%)'
}


def releases():
    raw = get(FF,'forex_factory_history.csv')
    v = pd.read_csv(io.BytesIO(raw),header=None,dtype=str,
                    names=['utc','ccy','impact','name','actual','forecast','previous'])
    v['ff_line'] = v.index+1
    f = v.loc[v.ccy.eq('CNY') & v.name.isin(['Manufacturing PMI','Non-Manufacturing PMI'])].copy()
    f['utc'] = pd.to_datetime(f.utc,utc=True)
    f['survey'] = f.name.map({'Manufacturing PMI':M,'Non-Manufacturing PMI':N})
    f = f.sort_values(['survey','utc'])
    assert not f.duplicated(['survey','utc']).any()
    f['date'] = f.utc.dt.tz_convert('Asia/Shanghai').dt.tz_localize(None).dt.normalize()
    for c in ['actual','forecast','previous']:
        f[c] = pd.to_numeric(f[c])
    f['surprise'] = (f.actual-f.forecast).round(3)
    group = f.groupby('survey').surprise
    f['past_n'] = group.transform(lambda x:x.notna().cumsum().shift(fill_value=0))
    f['past_mean'] = group.transform(lambda x:x.shift().expanding(12).mean())
    f['past_sd'] = group.transform(lambda x:x.shift().expanding(12).std())
    f['z'] = (f.surprise-f.past_mean)/f.past_sd.replace(0,np.nan)
    f['dec_turn'] = f.date.dt.month.eq(12) & f.date.dt.day.isin([30,31])
    f['ordinary'] = f.z.abs().lt(1)
    f['clock_day'] = f.utc.dt.day_name()
    f['surprise_bin'] = np.select([f.surprise.gt(0),f.surprise.lt(0),f.surprise.eq(0)],['beat','miss','in line'],'no survey')
    f['pmi_bin'] = np.select([f.actual>50,f.actual<50],['above 50','below 50'],'at 50')
    f['simultaneous'] = f.utc.duplicated(keep=False)
    tv = pd.read_csv(io.BytesIO(gitfile(INPUTS,TV)))
    tv = tv.loc[tv.country.eq('CN') & tv.title.isin(['NBS Manufacturing PMI','NBS Non Manufacturing PMI']),
                ['title','date','actual','forecast']].copy()
    tv['survey'] = tv.title.map({'NBS Manufacturing PMI':M,'NBS Non Manufacturing PMI':N})
    tv['utc'] = pd.to_datetime(tv.date,utc=True)
    tv = tv.drop(columns=['date','title']).rename(columns={'actual':'tv_actual','forecast':'tv_forecast'})
    f = f.merge(tv,on=['utc','survey'],how='left',validate='1:1')
    check = f[f.tv_actual.notna()]
    assert (check.tv_actual==check.actual).all() and len(check)==12
    save(tv.assign(utc=tv.utc.astype(str)),DATA/'t07_tv_check.csv')
    save(f.assign(utc=f.utc.astype(str)),DATA/'t07_calendar.csv')
    return f.loc[f.date.between('2012-01-01','2026-12-25')].reset_index(drop=True)


def series(asset):
    sym = ASSETS[asset]
    if not sym:
        return nyclose(asset)
    if asset in CHINA:
        name=f'KQ_m_{sym}.86400.csv'
        # Reuse a verified response from the identical pinned archive.
        b = get(MAIN+name,name)
        WORK.mkdir(exist_ok=True,parents=True)
        fn = WORK/('cn-market-history-'+name)
        if not fn.exists():
            fn.write_bytes(b)
        assert fn.read_bytes()==b
        return futures(asset,sym)
    d = yahoo(sym).close
    # Weekend shell rows contain no prices. Keep *all* weekday nulls, even probable holidays.
    assert d.loc[(d.index.weekday>=5)&(d.index.year>=2012)].notna().sum()==0
    return d.loc[d.index.weekday<5]


def window_marks(f, asset, x):
    """D0 labels used for a separate close-only comparison, including closed-day releases."""
    z = paths(x,(0,1))
    shifted = z.index.searchsorted(f.date)
    assert shifted.max()<len(z)
    q = z.iloc[shifted].reset_index(drop=True)
    q['delay'] = (q.d0_date-f.date).dt.days
    for k in ['d0','d1']:
        too_late = (q[k+'_date']-f.date).dt.days.gt(2)
        if asset=='Copper':
            roll = pd.read_csv(io.BytesIO(gitfile(C33,'research/c33/roll_days.csv')),parse_dates=['date'])
            rolls = roll.loc[roll.market=='COPPER','date']
            too_late |= q.d0_date.isin(rolls) | q[k+'_date'].isin(rolls)
        q.loc[too_late,[k,k+'_dec',k+'_jan',k+'_px']] = np.nan
    q['day'] = q.d0.where(q.delay.eq(0))
    # If there is an explicit blank in a weekday slot, do not jump over it for a return.
    q.loc[q.d0.isna(),['d1','d1_dec','d1_jan','d1_px']] = np.nan
    p = panel(x, '232741' if asset=='AUDUSD' else None,early=bool(ASSETS[asset]))
    q = q.join(p.reindex(q.pre).reset_index(drop=True))
    q['asset']=asset
    return pd.concat([f,q],axis=1), p.iloc[-1]


def close_at(s, timestamp, tolerance=0):
    """s indexed by completed (right-edge) UTC bar stamps. No future observation."""
    j = s.index.searchsorted(timestamp,side='right')-1
    if j<0 or timestamp-s.index[j] > pd.Timedelta(minutes=tolerance):
        return np.nan, pd.NaT
    return s.iloc[j],s.index[j]


def china_marks(asset):
    # At the 09:30 release, use 09:00–09:30, 09:30–10:00 and 10:00–10:15.
    # The last bar ends before the trading break, so the 10:30 observation is
    # a last traded price, never the closing price of a bar *starting* at 10:30.
    symbol = ASSETS[asset]
    name = 'KQ_m_'+symbol+'.1800.csv'
    raw = pd.read_csv(io.BytesIO(get(MAIN+name,name)))
    raw = raw[raw.datetime>0].copy()
    raw.index = pd.to_datetime(raw.datetime.astype('int64'),unit='ns',utc=True)
    local = raw.index.tz_convert('Asia/Shanghai').tz_localize(None)
    valid = (local.hour>=9) & (local.hour<15) & (local.normalize()<=pd.Timestamp('2026-12-25'))
    z = raw.close.where((raw.volume>0) & (raw.close>0)).loc[valid]
    audit(asset+' 30m',z.groupby(local[valid].normalize()).last(),
          MAIN+name,'China regular session, last 30m bar',symbol+'_intraday','no post-cutoff night session')
    z.index += pd.Timedelta(minutes=30)
    return z


def intraday(q, asset):
    if asset in CHINA:
        minute = china_marks(asset)
        kind = 'KQ main M30'
        tolerance = 0
    elif not ASSETS[asset]:
        p = ROOT/'.cache/t07'/f'{asset}.csv'
        p.parent.mkdir(exist_ok=True,parents=True)
        if not p.exists():
            z = minutes(asset,start='2012-01-01').close
            # Retain only the immediate pre and post periods. No alignment across closed weekends.
            selected = []
            for t in q.utc.unique():
                selected.append(z.loc[t-pd.Timedelta(minutes=6):t+pd.Timedelta(minutes=60)])
            small = pd.concat(selected).sort_index()
            small.loc[~small.index.duplicated()].to_csv(p)
        minute = pd.read_csv(p,index_col=0,parse_dates=[0]).close
        kind='OANDA M1'
        tolerance=2
    elif asset in ('Copper','HSCEI'):
        symbol = ASSETS[asset]
        minute = yahoo(symbol,'5m').close.copy()
        minute.index += pd.Timedelta(minutes=5)
        hourly = yahoo(symbol,'1h').close.copy()
        hourly.index += pd.Timedelta(hours=1)
        kind='Yahoo M5'
        tolerance=0
    out=[]
    for r in q.itertuples():
        t = r.utc
        rec = {k:np.nan for k in WINDOWS if k not in q}
        if asset=='Iron ore' or (asset in CHINA and (t.hour,t.minute)!=(1,30)):
            out.append(rec)
            continue
        if asset=='HSCEI' and t.hour==1 and t.minute==30 and r.delay==0:
            # The cash market opens at the release. Do not manufacture a pre-tick.
            for h, bars in [(30,minute),(60,hourly)]:
                end,_=close_at(bars,t+pd.Timedelta(minutes=h))
                rec['hk_open'+str(h)] = 100*(end/r.pre_px-1)
        if asset=='Copper' and t.hour==1 and t.minute==30 and r.delay==0:
            opening,_ = close_at(hourly,t-pd.Timedelta(minutes=30))
            end,_ = close_at(hourly,t+pd.Timedelta(minutes=30))
            rec['broad30'] = 100*(end/opening-1)
        pre,pstamp = close_at(minute,t,tolerance)
        if pd.notna(pre) and pre>0 and r.delay==0:
            rec.update(intra_source=kind, pre_utc=str(pstamp), pre_mark=pre)
            for h in [30,60]:
                endpoint = t+pd.Timedelta(minutes=h)
                value,stamp = close_at(minute,endpoint,tolerance)
                bars = minute.loc[pstamp:endpoint]
                if pd.isna(value) or bars.isna().any() or bars.index.to_series().diff().max()>pd.Timedelta(minutes=30 if asset in CHINA else 5):
                    continue
                rec['m'+str(h)] = 100*(value/pre-1)
                rec['end'+str(h)+'_utc'] = str(stamp)
            # Keep the two explicit close clocks independent. Copper's continuous series
            # can differ across the hourly and settlement contracts, so mark it separately.
            if pd.notna(r.d0):
                rec['release_close'] = 100*(r.d0_px/pre-1)
            if pd.notna(r.d1):
                rec['release_next'] = 100*(r.d1_px/pre-1)
                if pd.notna(r.d1_turn):
                    rec['release_next_dec']=rec['release_close']
                    rec['release_next_jan']=r.d1_jan
        out.append(rec)
    return q.join(pd.DataFrame(out))


def slices(q):
    yield 'all dates',q
    yield 'survey present',q[q.surprise.notna()]
    yield 'ordinary',q[q.ordinary]
    yield 'unscored',q[q.surprise.isna()]
    yield '30–31 Dec',q[q.dec_turn]
    yield 'other dates',q[~q.dec_turn]
    yield 'weekday releases',q[q.date.dt.weekday<5]
    yield 'same session',q[q.delay.eq(0)]
    for g,c in [('beat',q.surprise>0),('miss',q.surprise<0),('in line',q.surprise==0),
                ('z ≥ 1',q.z>=1),('z ≤ -1',q.z<=-1)]:
        yield g,q[c]
        yield g+' in 30–31 Dec',q[c&q.dec_turn]
    for mark in ('above 50','below 50','at 50'):
        for cat in ('beat','miss'):
            yield cat+' '+mark,q[q.surprise_bin.eq(cat)&q.pmi_bin.eq(mark)]
    for k,b in conditions(q):
        yield k,q[b]
        for cat in ['beat above 50','beat below 50']:
            yield cat+' / '+k,q[b&q.surprise.gt(0)&q.pmi_bin.eq(cat[5:])]


def compare(frame, asset, survey):
    frame = frame.set_index('date',drop=False)
    ordinary = frame.loc[frame.ordinary]
    stats=[]
    for field,window in WINDOWS.items():
        if not frame[field].notna().any():
            continue
        r = ordinary[field].dropna()
        ref = frame[field].dropna()
        for label, subset in slices(frame):
            s = subset[field].dropna()
            if not len(s) and label not in ['30–31 Dec','beat above 50','beat below 50']:
                continue
            a = summarize(subset,frame,field,window,label,asset)
            a.update(survey=survey,abs_median=s.abs().median() if len(s) else np.nan,
                     ordinary_n=len(r), ordinary_above=int((r>0).sum()),
                     ordinary_median=r.median() if len(r) else np.nan,
                     ordinary_abs_median=r.abs().median() if len(r) else np.nan,
                     base_abs_median=ref.abs().median())
            stats.append(a)
    return pd.DataFrame(stats)


def main():
    f = releases()
    paths_, stats, near, targets = [],[],[],[]
    for a in ASSETS:
        x = series(a)
        q, target = window_marks(f,a,x)
        q = intraday(q,a)
        q['utc'] = q.utc.astype(str)
        paths_.append(q)
        targets.append(dict(target,asset=a,as_of=target.name))
        for survey,rows in q.groupby('survey'):
            stats.append(compare(rows,a,survey))
            pool = rows.loc[rows.d0.notna()&rows.d1.notna()&rows.surprise.notna()].set_index('date')
            near.append(nearest(pool,target))
        print(a,q[['day','d0','d1','m30','m60','release_close','broad30','hk_open60']].count().to_dict(),flush=True)
    save(pd.concat(paths_,ignore_index=True),DETAIL/'t07_marks.csv')
    save(pd.concat(stats,ignore_index=True),DETAIL/'t07_splits.csv')
    save(pd.concat(near),DETAIL/'t07_nearest.csv',True)
    save(pd.DataFrame(targets),DETAIL/'t07_state.csv')


if __name__=='__main__':
    main()
