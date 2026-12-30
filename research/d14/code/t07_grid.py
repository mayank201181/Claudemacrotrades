"""Reconstruct the Friday and month-end CFETS observation calendar before any reaction tests."""
import hashlib
import io
import json
import pandas as pd
import numpy as np
from common import ROOT, CACHE, CUT, get

OUT = ROOT/'tables'
URLS = pd.read_csv(OUT/'07_sources.csv').set_index('key')
ONE = pd.Timedelta(days=1)
FX = 'USD EUR JPY HKD GBP AUD NZD SGD CHF CAD MOP MYR RUB ZAR KRW AED SAR HUF PLN DKK SEK NOK TRY MXN THB'.split()


def read(name):
    ref = URLS.loc[name]
    existing = [ROOT/'.work'/x/name for x in ('07','public')]
    data = next((p.read_bytes() for p in existing if p.exists()), None)
    if data is None:
        data = get(ref.url, 't07_'+name)
    assert hashlib.sha256(data).hexdigest() == ref.sha256
    return io.BytesIO(data)


def write(x, name):
    x.to_csv(OUT/f'07_{name}.csv',index=False,date_format='%Y-%m-%d',float_format='%.9g')


def grid(index):
    day = index.to_series()
    week = day.groupby(index.to_period('W-FRI')).max()
    end = day.groupby(index.to_period('M')).max()
    return pd.DatetimeIndex(sorted(set(week)|set(end)))


def data():
    month = json.load(read('cn_cfets_cache_v1.json'))
    official = pd.DataFrame(month['rmbidx'].values(),columns=['date','level'])
    official.index = pd.to_datetime(official.pop('date'))
    assert len(official)==132 and official.index.to_period('M').is_unique
    official = official.level
    raw = pd.read_csv(read('cassini-yu_processed_rmb_rate.csv'),index_col=0,
                      parse_dates=[0],na_values='-').loc['2014-12-31':]
    raw.columns = FX
    assert raw.index.is_monotonic_increasing and raw.index.is_unique and raw.USD.notna().all()
    tracker = pd.read_csv(read('ttppdavy_pboc_fixing.csv'),index_col=0,parse_dates=[0])
    assert tracker.index.is_monotonic_increasing and tracker.index.is_unique
    assert raw.loc['2024':].index.equals(tracker.loc[:'2025'].index)
    assert np.allclose(raw.USD.loc['2024':]/100,tracker.official_fix.loc[:'2025'])
    fixes = pd.concat([raw.USD.loc[:'2023']/100,tracker.official_fix]).rename('fix')
    q = pd.DataFrame(month['fixing'].values(),columns=['date','value'])
    q.index = pd.to_datetime(q.pop('date'))
    assert np.allclose(fixes.loc[q.index],q.value)
    # First eleven pairs in SAFE convention are CNY per foreign currency.
    # Remaining fourteen quote foreign currency per CNY. Scaling cancels in ratios.
    logs = np.log(raw)
    logs.iloc[:,:11] *= -1
    weights = pd.read_csv(read('cfets_rmb_index_historical_weights_2014_2026.csv'),
                          index_col=1,parse_dates=[1])[FX]
    w = weights.reindex(logs.index,method='ffill')
    exposure = w * logs.diff()
    missing = (w.gt(0)&exposure.isna()).iloc[1:]
    assert set(missing.columns[missing.any()])=={'CHF','THB'}
    assert not missing.loc['2018-02-06':].any().any()
    total = w.where(exposure.notna(),0).sum(axis=1)
    assert (total.iloc[1:]>.95).all()
    increments = exposure.sum(axis=1)/total
    increments.iloc[0] = 0
    cum = increments.cumsum()
    anchors = official.reindex(logs.index)
    anchors.iloc[0] = 100
    # Compare unanchored end-of-month estimates first, reset only after that mark.
    prior = (np.log(anchors)-cum).ffill().shift()
    estimated = np.exp(cum + prior)
    panel = pd.DataFrame({'proxy':estimated,'observed':anchors,
                          'weight_available':total}).reindex(grid(raw.index))
    panel = panel.loc['2015':]
    panel['level'] = panel.observed.fillna(panel.proxy.round(2))
    panel['source'] = np.where(panel.observed.notna(),'monthly mirror','parity reconstruction')
    panel['error'] = panel.proxy - panel.observed
    fresh = pd.read_csv(read('ccf_data.csv'),index_col=0,parse_dates=[0])
    assert fresh.index.isin(fixes.index).all()
    # This file carries its last CFETS print between releases. Require exact calendar agreement.
    c = fresh.CFETS
    changed = c[c.ne(c.shift())&c.notna()]
    target = grid(fixes.loc['2026-01-01':official.index[-1]].index)
    assert changed.index.equals(target)
    assert changed.reindex(official.loc['2026':].index).eq(official.loc['2026':]).all()
    doc = json.load(read('rmbidx'))
    assert all(changed.loc[rec['showDate']] == rec['cfetsIndexRate'] for rec in doc['records'])
    newer = pd.DataFrame({'observed':changed,'level':changed,'source':'2026 weekly mirror'})
    panel = pd.concat([panel,newer]).rename_axis('observation')
    assert panel.index.is_unique and panel.level.notna().all()
    panel['old_high'] = panel.level.rolling('365D',closed='left').max()
    panel['high'] = panel.level.gt(panel.old_high)&(panel.index>='2016-01-01')
    panel['margin'] = panel.level - panel.old_high
    gap = panel.index.to_series()[panel.high].diff().dt.days
    panel['episode'] = gap.fillna(999).gt(28).reindex(panel.index,fill_value=False)
    panel['group'] = np.select([panel.episode,panel.high],['episode','repeat'],default='ordinary')
    panel['date'] = panel.index + ONE
    for h in (7,28):
        pos = panel.index.searchsorted(panel.index-h*ONE,side='right')-1
        prev = panel.index.take(np.clip(pos,0,None)).to_series(index=panel.index).where(pos>=0)
        start = panel.level.reindex(prev).set_axis(panel.index)
        panel[f'start{h}'] = prev
        panel[f'pct{h}'] = 100*(panel.level/start-1)
        turn = prev.dt.year.lt(panel.index.year)
        dec = panel.level.groupby(panel.index.year).last().reindex(prev.dt.year).set_axis(panel.index)
        panel[f'dec{h}'] = (100*(dec/start-1)).where(turn)
        panel[f'jan{h}'] = (100*(panel.level/dec-1)).where(turn)
    return panel,fixes,tracker,official,fresh


if __name__=='__main__':
    pan, _, _, off, _ = data()
    write(pan.reset_index(),'grid')
    events = pan[pan.high].reset_index()
    write(events,'events')
    print(events.groupby('group').size())
    print(pan.groupby(pan.index.year).agg({'level':'count','high':'sum','episode':'sum'}))
    print(pan[pan.episode][['level','pct28']])
    print(pan.error.abs().max(),pan.error.loc['2018-03':].abs().max())
