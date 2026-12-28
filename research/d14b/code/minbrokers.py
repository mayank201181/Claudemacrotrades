"""Supplementary dealer quotes for off-hours coverage and local rates checks.
Never stitch them onto exchange contracts or include them in the TU numerator.
"""
from io import BytesIO
import zipfile

import numpy as np
import pandas as pd

from minutes import C, NY, CUT, COST, foreign, measure, save, excursion

PINS = {
    'DE':('OANDA_DE10YBEUR_Bund','b53de9f6e1e2a4b57d0c673515095598b3ef9836'),
    'UK':('OANDA_UK10YBGBP_UK-10Y-Gilt','b764cd208bb9a8780f4ed259c2654ef05540ac49'),
    'US2':('OANDA_USB02YUSD_US-2Y-T-Note','ec0678041a952c52624679fa6fd6e38e85d91954'),
    'US10':('OANDA_USB10YUSD_US-10Y-T-Note','72e3e13d3b9a2ae042a70bd18437c66733b9e0e2')
}
URLS = {key+'.zip':f'https://codeload.github.com/bunqii/{repo}/zip/{pin}'
        for key,(repo,pin) in PINS.items()}


def broker_bars(key):
    # D14 clocks.minutes quality rules. Use a completed five-minute interval
    # only when a valid minute printed in that interval. No forward fill.
    lo,hi={'DE':(2014,2026),'UK':(2006,2014)}.get(key,(2004,2026))
    months=[]
    with zipfile.ZipFile(C/(key+'.zip')) as z:
        for name in sorted(z.namelist()):
            if '/1/' not in name or not name.endswith('.parquet'):
                continue
            year=int(name.split('_1_')[-1][:4])
            if not lo<=year<=hi:
                continue
            q=pd.read_parquet(BytesIO(z.read(name)))
            good=(q.volume>0)&(q.low>0)&q.close.between(q.low,q.high)&q.open.between(q.low,q.high)&(q.time%60==0)
            bars=q.loc[good,['close','high','low']].copy()
            bars.index=pd.to_datetime(q.loc[good,'time'].astype('int64')+60,unit='s',utc=True)
            months.append(bars)
    frame=pd.concat(months,verify_integrity=True).sort_index()
    x=frame.groupby(frame.index.ceil('5min')).agg({'close':'last','high':'max','low':'min'})
    tz='Europe/London' if key in ('DE','UK') else NY
    local=x.tz_convert(tz).tz_localize(None)
    start,end=('08:05','16:00') if tz!=NY else ('08:35','15:00')
    span=local.between_time(start,end)
    byday=span.groupby(span.index.normalize())
    observed=byday.high.max()-byday.low.min()
    ranges=observed.where(byday.close.count()>=30)
    adr=ranges.shift().rolling(20).mean()
    # Sparse sessions are flagged. Keep the actual observed high-low instead
    # of dropping a day or filling the gap with a different asset.
    sparse=observed.shift().rolling(20).mean()
    adr.attrs['proxy']=sparse.loc[adr.isna()&sparse.gt(0)].to_dict()
    bars=x.tz_convert(NY).tz_localize(None)
    return bars.loc[~bars.index.duplicated(keep=False)],adr


def proxies(ff,x):
    rows=[]
    abroad=[]
    for key in PINS:
        bars,adr=broker_bars(key)
        if key in ('DE','UK'):
            bank='ECB' if key=='DE' else 'BoE'
            q=foreign(key,bars,adr,CUT,ff)
            q=q[q.kind.eq(bank)].copy()
            q['source']=key+' local 10y CFD'
            abroad.append(q)
        else:
            asset='TU' if key=='US2' else 'TY'
            for p in x[x.asset.eq(asset)].itertuples():
                stamp=p.date+pd.Timedelta(hours=14)
                r=measure(asset,bars,stamp,adr,CUT,p.next_date,p.eligible_clock)
                r.update(source=key+' CFD',action_bp=p.action_bp,exchange_hit=p.hit)
                # Keep the actual futures sign for the auxiliary full-session path.
                if pd.notna(p.next_date) and pd.notna(p.next_hit):
                    start=stamp+pd.Timedelta(hours=1)
                    end=p.next_date+pd.Timedelta(hours=15)
                    path=bars.loc[start+pd.Timedelta(minutes=5):end]
                    opening=bars.close.get(start,np.nan)
                    if opening>0 and end in path.index:
                        r.update(excursion(path,opening,p.first_points,r['adr20_points'],
                                           COST[asset],'full_proxy_'))
                        r.update(full_proxy_bars=len(path))
                rows.append(r)
            # Price the same clocks independently for both foreign calendars.
            q=foreign(asset,bars,adr,CUT,ff)
            q['source']=key+' CFD'
            abroad.append(q)
    save(pd.DataFrame(rows),'dealer')
    return pd.concat(abroad,ignore_index=True)
