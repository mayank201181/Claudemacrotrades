"""D12 topic 3. Run after the shared markets. Units for price reactions are percent."""
import numpy as np
import pandas as pd

from common import fxclose, nearest, splits, states, us
from sources import END, NY
from t3_inputs import (HOUR, MIN, acquire, calendar, dollar_data, minute_data, save,
                       tail_checks, trade_history)

RAW = ['spot_1h','spot_d0','spot_d1']
INTRA = ['net_1h','net_d0','net_d1']
DAILY = ['net_day_d0','net_day_d1']
LABELS = ['Larger deficit', 'Smaller deficit', 'Ordinary', 'Non-deficit miss',
          'Non-deficit beat', 'Warm-up']
WINDOWS = {
    'spot_1h':'USDTHB last bar in [T-10m,T] to last bar in [T+30m,T+60m]',
    'spot_d0':'USDTHB last bar in [T-10m,T] to D0 17 NY',
    'spot_d1':'USDTHB last bar in [T-10m,T] to next FX close 17 NY',
    'net_1h':'USDTHB less DXY, T or hour ending ≤30m before T to 1h later',
    'net_d0':'USDTHB less DXY, T or hour ending ≤30m before T to D0 17 NY',
    'net_d1':'USDTHB less DXY, T or hour ending ≤30m before T to next FX close 17 NY',
    'net_day_d0':'USDTHB 17 NY less DXY native, prior close to D0 close',
    'net_day_d1':'USDTHB 17 NY less DXY native, prior close to next FX close'
}


def bar(px, end, span=10):
    """Last observed completed candle in the stated window. Never skip a blank price."""
    candles = px.loc[end-span*MIN:end]
    if candles.empty:
        return pd.NaT, np.nan
    return candles.index[-1], candles.iloc[-1]


def pct(start, end):
    return 100*(end/start-1)


def reactions(panel, thb, dxy, spot, dollar):
    audits = []
    for r in panel.itertuples():
        day, t = r.day, r.release_utc
        i = thb.index.searchsorted(day)
        prior = thb.index[i-1]
        observed = day in thb.index
        after = thb.index[i+1] if observed and i+1 < len(thb) else pd.NaT
        assert prior.year == day.year and (pd.isna(after) or after.year == day.year)
        first, p = bar(spot,t)
        last, h = bar(spot,t+HOUR,30)
        p0, p1 = thb.get(day,np.nan), thb.get(after,np.nan)
        rec = dict(prior=prior, after=after, thb_prior=thb.at[prior],
                   first_utc=first, thb_start=p, last_utc=last, thb_1h=h,
                   thb_d0=p0, thb_d1=p1, spot_1h=pct(p,h))
        if not observed:
            assert day == pd.Timestamp('2016-12-26') and pd.isna(p)
            rec['note'] = 'No USDTHB D0'
        elif day == END:
            assert abs(p0-34.02)<.00001
            rec.update(note='Frozen 05:10-17:00 NY, DXY shut, D+1 pending',
                       indication_d0=pct(p,34.02))
        else:
            assert np.isfinite([p,h,p0,p1]).all()
            rec.update(spot_d0=pct(p,p0),spot_d1=pct(p,p1))
        # Matched clocks. Yahoo's hourly DXY often brackets a half-hour release.
        start = t if pd.notna(dollar.get(t)) else t.floor('h')
        dx = dollar.get(start,np.nan)
        if pd.notna(dx) and t-start <= 30*MIN and observed:
            end = start+HOUR
            a, pair = bar(spot,start,2)
            marks = spot.loc[max(t+30*MIN,end-2*MIN):min(t+HOUR,end+2*MIN)]
            # Nearest quote within two minutes, still 30–60 min post release.
            j = np.argmin(abs(marks.index-end))
            b, pair_end = marks.index[j], marks.iloc[j]
            assert a >= t-32*MIN and t+30*MIN <= end <= t+HOUR
            dx_h = dollar.get(end,np.nan)
            c0 = day.tz_localize(NY)+17*HOUR
            c1 = after.tz_localize(NY)+17*HOUR
            dx0 = dollar.get(c0,np.nan)
            dx1 = dollar.get(c1,np.nan)
            rec.update(net_clock='intraday',dx_start_utc=start,dx_1h_utc=end,
                       pair_start_utc=a,pair_1h_utc=b,thb_pair_start=pair,thb_pair_1h=pair_end,
                       dx_start=dx,dx_1h=dx_h,dx_d0=dx0,dx_d1=dx1,
                       net_1h=pct(pair,pair_end)-pct(dx,dx_h))
            if pd.notna(dx0):
                rec.update(net_d0=pct(pair,p0)-pct(dx,dx0),
                           net_d1=pct(pair,p1)-pct(dx,dx1))
            else:
                rec['note']='DXY intraday only, no 17 NY D0'
        elif observed:
            # Same dates on both legs. No substitution across missing releases or US closes.
            dx, dx0, dx1 = dxy.reindex([prior,day,after]).to_numpy()
            rec.update(net_clock='daily',dx_start=dx,dx_d0=dx0,dx_d1=dx1)
            if np.isfinite([dx,dx0]).all():
                rec.update(net_day_d0=pct(thb.at[prior],p0)-pct(dx,dx0),
                           net_day_d1=pct(thb.at[prior],p1)-pct(dx,dx1))
            if not np.isfinite([dx,dx0,dx1]).all() and day!=END:
                rec['note']='DXY absent at '+','.join(
                    k for k,v in zip(['prior','D0','D+1'],[dx,dx0,dx1]) if pd.isna(v))
        audits.append(rec)
    frame = panel.join(pd.DataFrame(audits))
    frame['lead_min'] = (frame.release_utc-frame.first_utc)/MIN
    frame['lag_min'] = (frame.last_utc-frame.release_utc)/MIN
    assert frame[RAW].count().to_list()==[131,130,130]
    assert frame[INTRA+DAILY].count().to_list()==[21,20,20,104,100]
    assert frame[INTRA+DAILY].iloc[-1].isna().all()
    save(frame, 'events')
    return frame


def summary(frame, outcomes):
    rows = []
    for k, all_y in outcomes.items():
        base = all_y.dropna()
        for name in [*LABELS,'All']:
            y = all_y[frame.group.eq(name)].dropna() if name!='All' else base
            row = {'horizon':k,'window':WINDOWS[k],'group':name}
            for prefix, v in [('',y), ('base_',base)]:
                row.update({prefix+'n':len(v),prefix+'up':(v>0).sum(),
                            prefix+'up_pct':100*(v>0).mean(),
                            prefix+'median_pct':v.median(),prefix+'median_abs_pct':v.abs().median()})
            rows.append(row)
    tab = pd.DataFrame(rows)
    save(tab,'summary')
    return tab


def conditions(frame, outcomes, thb):
    pre = states(thb,frame.prior)
    cols = ['w','m','ma50','ma200','rv','y2w','y2m']
    assert pre[cols].notna().all().all()
    context = frame[['day','prior','group','z']].join(pre[cols])
    save(context,'pre')
    panel = splits(pre,outcomes)
    panel = panel[panel.feature.isin(cols)].copy()
    panel.insert(1,'window',panel.horizon.map(WINDOWS))
    save(panel,'splits')
    # Require only raw reactions for matching so DXY availability cannot select analogues.
    matches = nearest(pre.iloc[:-1],pre.iloc[-1],outcomes[RAW].iloc[:-1])
    assert len(matches)==5
    near = matches[['distance','blocks']].join(context).join(outcomes)
    save(near,'nearest')
    return context, panel, near


def analyze():
    acquire()
    events=calendar()
    trade_history(events)
    thb, dxy = fxclose('USDTHB'), us()['DXY']
    tail_checks(thb,dxy)
    frame = reactions(events,thb,dxy,minute_data(),dollar_data())
    outcomes = frame[RAW+INTRA+DAILY]
    tab = summary(frame,outcomes)
    context, panel, near = conditions(frame,outcomes,thb)
    return frame, tab, context, panel, near


if __name__=='__main__':
    from t3_plot import chart
    analyze()
    chart()
