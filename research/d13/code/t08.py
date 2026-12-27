"""Public gas deadline study. Run with python research/d13/code/t08.py."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from common import ROOT, CACHE, DATES, yahoo
from event_stats import save, summarize
from states import panel, nearest, conditions, rates
from t08_events import RAW, events

LOCAL = ROOT/'.cache'/'t08'
DATA = ROOT/'data'
LOCAL.mkdir(parents=True, exist_ok=True)
CURVE = RAW+'AlmarchaQuentin/TTF-Gas-Balance/abdf6ed5bfc307fbbf609206d7fa2ca9528cb2e7/Gas%20Prices/db/ttf_curve_daily.csv'
AGSI = RAW+'jacksonfraser-aero/eu-gas-balance/60f9f72916b7e4d948f23dd4bb9e93730ca9ce63/tests/fixtures/europe/storage.csv'
GIE = RAW+'guptarjun117/Regime-Conditioned-Daily-Stress-Bounds-for-the-TTF-Gas-Curve/aab551a377a1320b04398901dafecd9641c9d9d6/data/StorageData_GIE_2014-01-01_2026-05-26.xlsx'
WINDOWS = {
    'D0': (-1, 0), 'D1': (-1, 1), 'D2': (-1, 2),
    'after1': (0, 1), 'after2': (0, 2),
    'pre20': (-20, -1), 'pre5': (-5, -1), 'in20': (-20,0), 'in5': (-5,0),
    'to5': (-1, 5), 'after5': (0, 5),
    'full20': (-20, 5), 'full5': (-5, 5),
}
ASSETS = ('M1_pct', 'WIN1_SUM1_eur', 'fixed_month_pct', 'fixed_seasons_eur', 'TTF_yahoo_pct')
AUDITS = []


def download(name, url):
    p = LOCAL/name
    meta = LOCAL/(name+'.meta')
    if not p.exists():
        with urlopen(Request(url, headers={'User-Agent': 'D13 energy research'}), timeout=60) as response:
            b = response.read()
        p.write_bytes(b)
        meta.write_text(json.dumps(dict(url=url, accessed=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                                        sha256=hashlib.sha256(b).hexdigest(), bytes=len(b))))
    rec = json.loads(meta.read_text())
    assert rec['url'] == url and rec['sha256'] == hashlib.sha256(p.read_bytes()).hexdigest()
    return p, rec


def audit(x, name, rec):
    assert x.index.is_monotonic_increasing and x.index.is_unique
    AUDITS.append(dict(series=name, first=x.first_valid_index(), last=x.last_valid_index(),
                       n=x.count(), blanks=x.isna().sum(),
                       **{str(d.date()): x[d] if d in x and pd.notna(x[d])
                          else 'blank' if d in x else 'absent' for d in DATES}, **rec))


def load():
    p, rec = download('AlmarchaQuentin_ttf_curve_daily.csv', CURVE)
    m = pd.read_csv(p, index_col='trade_date',parse_dates=True)[['M1','M2','M3','WIN1','WIN2','SUM1','SUM2']]
    for k in m:
        audit(m[k], k, rec)
    m['WS'] = (m.WIN1 - m.SUM1).round(8)
    audit(m.WS, 'WIN1 − SUM1', rec)
    p, rec = download('jacksonfraser-aero_storage.csv', AGSI)
    x = pd.read_csv(p,index_col='day',parse_dates=True)
    assert x.index.equals(pd.date_range(x.index.min(), x.index.max()))
    assert x.countries.eq(18).all() and np.allclose(x.storage_twh/x.capacity_twh*100, x.full_pct)
    audit(x.full_pct, 'EU18 fill %', rec)
    p, rec = download('guptarjun117_StorageData_GIE_2014-01-01_2026-05-26.xlsx', GIE)
    other = pd.read_excel(p,index_col=1,parse_dates=True)['Full (%)'].sort_index()
    audit(other, 'GIE workbook fill %', rec)
    err = (x.full_pct-other).abs()
    print('Storage overlap, mean absolute difference, max',err.count(),err.mean(),err.max())
    gas = yahoo('TTF=F').close
    audit(gas,'TTF=F',json.loads((CACHE/'y_TTF=F_1d.json').read_text()))
    months = {}
    for sym in ('TTFF27.NYM','TTFG27.NYM','TTFH27.NYM','TTFK27.NYM'):
        url = ('https://query1.finance.yahoo.com/v8/finance/chart/'+sym+
               '?period1=1483228800&period2=1798243200&interval=1d')
        p, rec = download(sym+'.json',url)
        raw = json.loads(p.read_bytes())['chart']['result'][0]
        t = pd.to_datetime(raw['timestamp'],unit='s',utc=True)
        assert raw['meta']['currency']=='EUR'
        ix = t.tz_convert(raw['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
        months[sym] = pd.Series(raw['indicators']['quote'][0]['close'],index=ix)
        audit(months[sym],sym,rec)
    tape = pd.DataFrame(months).join(gas.rename('TTF=F')).loc['2026-12-01':'2026-12-24']
    assert tape.notna().all().all() and tape.index.equals(pd.bdate_range('2026-12-01','2026-12-24'))
    tape['Jan_minus_Feb'] = tape['TTFF27.NYM']-tape['TTFG27.NYM']
    tape['Mar_minus_May'] = tape['TTFH27.NYM']-tape['TTFK27.NYM']
    tape['Jan_since_Dec1_pct'] = (tape['TTFF27.NYM']/tape['TTFF27.NYM'].iloc[0]-1)*100
    save(tape.rename_axis('close'),DATA/'t08_december.csv',index=True)
    rates()
    r = json.loads((CACHE/'US2Y.audit').read_text())
    AUDITS.append(dict(series='US 2y %',first=pd.Timestamp(r['first']), last=pd.Timestamp(r['last']),
                       n=r['prints'],blanks=r['null_rows'],url='See t04_sources.csv and t04_receipts.csv',
                       **{str(d.date()):r[str(d.date())] for d in DATES}))
    save(pd.DataFrame(AUDITS), DATA/'t08_sources.csv')
    return m, gas, x.full_pct, other


def storage(days, primary, secondary):
    """No interpolation. Use one series for both today's and the five reference prints."""
    out = []
    for d in sorted(set(days)):
        try:
            prior = [d.replace(year=d.year-j) for j in range(1,6)]
        except ValueError:
            prior = []
        def stats(x):
            a = x.reindex(prior)
            return x.get(d,np.nan), a.mean() if a.count()==5 else np.nan
        a, b = stats(primary)
        c, e = stats(secondary)
        out.append(dict(gas_day=d,EU18_fill=a, EU18_mean5=b, EU18_gap_pp=a-b,
                        workbook_fill=c, workbook_mean5=e, workbook_gap_pp=c-e))
    return pd.DataFrame(out).set_index('gas_day')


def states_of(s, difference=False):
    z = panel(s)
    if difference:
        for k,n in [('week',5),('month',21)]:
            z[k] = s.diff(n).where(s.rolling(n+1).count()==n+1)
        rv = s.diff().rolling(20).std()
        z['rv'] = rv / rv.shift().rolling(252).median().replace(0,np.nan)
    z['as_of'] = s.index
    return z


def moves(m, asset, n):
    """Series indexed at end, every consecutive observation must exist.
    For a fixed contract, hold the endpoint's delivery throughout the interval.
    """
    d = m.index
    if asset in ('M1_pct','WIN1_SUM1_eur','TTF_yahoo_pct'):
        x = m['WS'] if asset=='WIN1_SUM1_eur' else m.M1
        out = x.diff(n) if asset=='WIN1_SUM1_eur' else 100*(x/x.shift(n)-1)
        return out.where(x.rolling(n+1).count()==n+1)
    month = d.year*12+d.month
    end_month = asset=='fixed_month_pct'
    if end_month:
        prices = m[['M1','M2','M3']].to_numpy()
    else:
        w0, s0 = d.year+(d.month>=10), d.year+(d.month>=4)
        winter, summer = m[['WIN1','WIN2']].to_numpy(), m[['SUM1','SUM2']].to_numpy()
    ok = np.ones(len(m)-n, bool)
    for lag in range(n+1):
        src = np.arange(n-lag,len(m)-lag)
        if end_month:
            col = month[n:]-month[src]
            assert max(col) <= 2
            val = prices[src, col]
        else:
            val = winter[src, w0[n:]-w0[src]] - summer[src, s0[n:]-s0[src]]
        if lag == 0:
            end = val
        ok &= np.isfinite(val)
    result = 100*(end/val-1) if end_month else end-val
    return pd.Series(np.where(ok,result,np.nan),index=d[n:]).reindex(d)


def path(m, events, assets):
    d = m.index
    ev = events.loc[events.effective.between(d[0],d[-1])].copy()
    ix = d.searchsorted(ev.effective)
    assert min(ix)>=21 and max(ix)+5<len(d)
    ev.index = d[ix]
    ev.index.name='d0'
    ev['preclose'] = d[ix-1]
    assert ev.index.is_unique
    close = d.to_series()
    dec = (close.dt.year != close.shift(-1).dt.year) & close.dt.month.eq(12)
    # D0 can be the first observation in January, in which case D−1 is the boundary itself.
    bridge = close.where(dec).ffill()
    paths, scores, near, states = [], [], [], []
    panels = {}
    for asset in assets:
        ws = asset.endswith('_eur')
        states0 = states_of(m.WS if ws else m.M1,ws)
        z = states0.shift()
        hist = z.loc[ev.index].join(ev)
        hist['asset'] = asset
        if asset in ('M1_pct','WIN1_SUM1_eur','TTF_yahoo_pct'):
            states.append(hist.drop(columns=['source','crosscheck','report','evidence']).reset_index())
        cache = {}
        def ch(n):
            if n not in cache:
                cache[n] = moves(m, asset,n).round(9)
            return cache[n]
        for field,(a,b) in WINDOWS.items():
            start, end = close.shift(-a),close.shift(-b)
            bound = bridge.shift(-b)
            split = start.lt(bound) & bound.lt(end)
            # Any crossing lying inside a path is printed as two observations below.
            z[field] = ch(b-a).shift(-b).where(~split)
            hist[field] = z.loc[hist.index,field]
            for j,(day,row) in zip(ix,hist.iterrows()):
                lo,hi = j+a,j+b
                pieces = [(lo,hi,'single')]
                if split[day]:
                    k = d.get_loc(bound[day])
                    pieces = [(lo,k,'to Dec close'), (k,hi,'from Dec close')]
                elif d[lo].year != d[hi].year:
                    pieces = [(lo,hi,'from Dec close')]
                for low,high,leg in pieces:
                    beg,fin = d[low],d[high]
                    paths.append(dict(effective=row.effective,d0=day,group=row.group,name=row['name'],
                                      asset=asset, window=field,start_rule=a,end_rule=b,leg=leg,
                                      start=beg,end=fin,sessions=high-low,
                                      change=ch(high-low)[fin], calendar_month_roll=fin.month!=beg.month,
                                      season_roll=((beg.year+(beg.month>=10),beg.year+(beg.month>=4))
                                                   != (fin.year+(fin.month>=10),fin.year+(fin.month>=4))),
                                      scope='not caused by the event' if a < -1 or b > 2 else 'reaction'))
        panels[asset] = hist.copy()
        strict = hist.loc[hist.group.eq('advance')]
        pool = hist.loc[hist.group.isin(['advance','scheduled','policy'])]
        jan = close.dt.year.ne(close.shift().dt.year) & close.dt.month.eq(1)
        jan_rows = hist.loc[hist.index.isin(d[jan])]
        for group,rows,base in [('advance',strict,z),('inclusive',pool,z),('January incl controls',jan_rows,z[jan]),
                                ('policy',hist.loc[hist.group.eq('policy')],z),
                                ('control',hist.loc[hist.group.eq('control')],z),
                                ('advance since 2022',strict.loc['2022':],z.loc['2022':]),
                                ('advance outside 2022',strict[strict.index.year!=2022],z[z.index.year!=2022]),
                                ('advance no overlapping D2',strict.loc[strict.index.to_series().diff().dt.days.fillna(100)>4],z)]:
            if not len(rows):
                continue
            states_list = [('all',rows.index==rows.index)]
            if group in ('advance','inclusive') and not asset.startswith('fixed'):
                states_list.extend(conditions(rows))
            for key,mask in states_list:
                for field,(a,b) in WINDOWS.items():
                    if key != 'all' and (a< -1 or b>2):
                        continue
                    sub = rows.loc[mask]
                    # Use identical pre-state restrictions on the comparator dates.
                    ordinary = base if key=='all' else base.loc[dict(conditions(base))[key]]
                    window = f'D{a:+} close to D{b:+} close ({b-a} sessions)'.replace('D+0','D0').replace('1 sessions)','1 session)')
                    if a < -1 or b > 2:
                        window += ', not caused by the event'
                    info = summarize(sub,ordinary,field,window,key,asset)
                    info.update(group=group,excluded_crossings=' '.join(str(t.date()) for t in
                                sub.index[close.shift(-a).loc[sub.index].lt(bridge.shift(-b).loc[sub.index]) &
                                          bridge.shift(-b).loc[sub.index].lt(close.shift(-b).loc[sub.index])]))
                    scores.append(info)
        if asset in ('M1_pct','WIN1_SUM1_eur','TTF_yahoo_pct'):
            target = states0.iloc[-1]
            for name,hist_group in [('advance',strict),('inclusive',pool)]:
                matched = nearest(hist_group,target)
                for rank,(day,row) in enumerate(matched.iterrows(),1):
                    rs = {k:row[k] for k in ['name','group','preclose','distance','blocks','week','month',
                                              'ma50','ma200','y2w','y2m','rv','yield_date','D0','D1','D2','to5']}
                    near.append(dict(asset=asset,target=target.as_of,pool=name,rank=rank,d0=day,**rs))
            last = states0.tail(1).copy()
            last['asset'] = asset
            last['group'] = 'latest observation'
            states.append(last.reset_index(drop=True))
    return paths,scores,near,states,panels


def main():
    AUDITS.clear()
    m,gas,st,other = load()
    ledger = events()
    save(ledger,DATA/'t08_events.csv')
    a = path(m,ledger,ASSETS[:-1])
    b = path(gas.to_frame('M1'),ledger,ASSETS[-1:])
    paths, scores, near = [pd.DataFrame(a[i]+b[i]) for i in range(3)]
    states = pd.concat(a[3]+b[3],ignore_index=True)
    # Avoid presenting a single cross-year return for early-January context rows.
    yearlegs = []
    for k,r in states.iterrows():
        idx = gas.index if r.asset=='TTF_yahoo_pct' else m.index
        ser = gas if r.asset=='TTF_yahoo_pct' else m.WS if r.asset.endswith('_eur') else m.M1
        for width,column in [(5,'week'),(21,'month')]:
            i = idx.get_loc(r.as_of)
            if idx[i-width].year != r.as_of.year:
                t = idx.searchsorted(pd.Timestamp(r.as_of.year,1,1))-1
                states.loc[k,column] = np.nan
                for x,y in [(i-width,t),(t,i)]:
                    q=ser.iloc[x:y+1]
                    change=q.iloc[-1]-q.iloc[0] if r.asset.endswith('_eur') else 100*(q.iloc[-1]/q.iloc[0]-1)
                    yearlegs.append(dict(as_of=r.as_of,asset=r.asset,field=column,start=idx[x],end=idx[y],
                                         sessions=y-x,change=change if q.notna().all() else np.nan))
    save(pd.DataFrame(yearlegs),DATA/'t08_formation.csv')
    storage_frame = storage(list(ledger.effective)+list(paths.start)+list(paths.end)+[st.index[-1]],st,other)
    save(storage_frame, DATA/'t08_storage.csv',index=True)
    save(states.drop(columns=['net','change','pctile']),DATA/'t08_states.csv')
    save(paths.join(storage_frame[['EU18_gap_pp','workbook_gap_pp']], on='start'),DATA/'t08_paths.csv')
    save(scores[['group']+[k for k in scores if k!='group']],DATA/'t08_splits.csv')
    near = near.rename(columns={'to5':'D-1 to D+5 not caused by the event'})
    save(near,DATA/'t08_nearest.csv')
    for k,z in a[4].items():
        print(k)
        print(z.loc[z.group.eq('advance'),['name','D0','D1','D2','pre20','pre5','to5']].round(3))
    print(scores.loc[(scores['split']=='all') & (scores.group=='advance'),['asset','metric','n','above',
                 'median','base_n','base_above','base_median']].round(3).to_string(index=False))
    print(storage_frame.tail())
    from t08_tables import display
    display(ledger,paths,scores,near,storage_frame)
    return a[4],paths,scores


if __name__ == '__main__':
    main()
