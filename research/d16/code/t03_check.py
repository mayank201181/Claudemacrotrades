"""Independent ledger checks for D16.3. No market network access."""
from math import comb

import numpy as np
import pandas as pd
from PIL import Image

from t03_events import D, OUT, SIGNS, C45, table
from t03_markets import WINDOWS, frozen, react

e = frozen()
p = pd.read_csv(OUT/'t03_windows.csv')
r = pd.read_csv(OUT/'t03_reactions.csv')
s = pd.read_csv(OUT/'t03_state.csv')
n = pd.read_csv(OUT/'t03_nearest.csv')
j = pd.read_csv(OUT/'t03_joint.csv')
a = pd.read_csv(OUT/'t03_calendar.csv')
assert len(e)==168 and e.date.is_unique
for key in ['ea','ec','fr','es','de','frm']:
    np.testing.assert_allclose(e[f'{key}_gap'],e[f'{key}_actual']-e[f'{key}_consensus'],atol=1e-8,equal_nan=True)
    assert e.loc[e[f'{key}_z'].notna(),f'{key}_prior_n'].min()>=12
    np.testing.assert_allclose(e[f'{key}_z']*e[f'{key}_sigma'],e[f'{key}_gap'].where(e[f'{key}_sigma'].notna()),equal_nan=True)
assert set(e.loc[~e.packet.isin(SIGNS),'period'])==set(e.period[:8])
assert (e.packet=='00').equals((e.ea_z.abs()<.5) & (e.ec_z.abs()<.5))
assert (p.groupby('asset').size()==168).all()
assert p.groupby('asset').date.nunique().eq(168).all()
assert p.loc[p.close.isna(),'next'].isna().all()
assert (p.date.str[:4] == p.next_date.str[:4]).all()
np.testing.assert_allclose(p.next-p.close,p.close_to_next,atol=.0001,equal_nan=True)
for asset,g in p.loc[p.packet.isin(SIGNS)].groupby('asset'):
    ref = r[(r.asset==asset)&(r.split=='overall')&(r.packet=='paired')].set_index('window')
    for w in WINDOWS:
        x = g[w].dropna()
        assert (len(x),sum(x>0),sum(x<0)) == tuple(ref.loc[w,['n','up','down']])
        if len(x):
            np.testing.assert_allclose([x.median(),x.abs().median()],ref.loc[w,['median','median_abs']].astype(float),atol=.0001)
assert set(n.groupby('sample').size()) == {5}
assert (pd.to_datetime(n.price_date)<pd.to_datetime(n.date)).all()
assert (s.loc[s.price_date.notna(),'price_date'] < s.loc[s.price_date.notna(),'date']).all()
t = p[p.packet.isin(['-+','+-']) & p.asset.eq('EURUSD')]
assert (t.us_high_impact_utc.str[:5] > t.ea_time_utc.str[11:16]).all()
assert len(t)==7 and t.m60.abs().median()==2.9
assert p[(p.asset=='EURUSD') & p.packet.isin(SIGNS)].m60.abs().median()==6.45
assert (p[p.asset.eq('EURUSD')][['m30_src','m60_src','close_src','next_src']]=='EURUSD_OANDA').all().all()
q = j[j.packet.eq('+-') & j.criterion.str.endswith('EUR down')].set_index('window')
assert tuple(q.loc['close',['hits','n','base_hits','base_n']])==(3,3,11,38)
assert tuple(q.loc['m60',['hits','n','base_hits','base_n']])==(1,3,8,39)
assert np.isclose(q.loc['close','chance_ge'],comb(11,3)/comb(38,3))
spain = a[a.country.eq('ES') & a.source.eq('fxs_post')]
assert set(spain.actual.astype(float))=={3.5,3.4}
assert set(spain.calendar.astype(float))=={3.7,3.9}
assert a.loc[a.source!='fxs_post','actual'].isna().all()
# Synthetic gap and roll checks. An intact endpoint cannot repair a missing bar.
time = pd.DatetimeIndex(['2026-04-01 09:00:00'],tz='UTC')
tape = pd.DataFrame(dict(PRICE=[96,96.5,97,98,99], PRICE_CONTRACT=[1]*5),
                    index=pd.date_range(time[0],periods=5,freq='15min'))
assert react(tape,time,15,'Europe/London',21).iloc[0].m60 == 300
assert np.isnan(react(tape.drop(index=tape.index[1]),time,15,'Europe/London',21).iloc[0].m60)
tape.iloc[2,1] = 2
assert np.isnan(react(tape,time,15,'Europe/London',21).iloc[0].m60)
with Image.open(D/'charts/t03.png') as chart:
    chart.verify()
print('D16.3 roster, gaps, own-poll arithmetic, windows, baselines, clocks, snapshots, random draws and chart OK.')
