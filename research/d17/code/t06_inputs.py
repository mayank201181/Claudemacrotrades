"""D17 Europe. Signal timing and information states. No forward fields."""
from functools import lru_cache
from os import environ

import numpy as np
import pandas as pd
from common import END, D, AUDIT, daily, states, us_states
from scan_inputs import europe, fx, dxy, rates

MARKETS = {'AEX':'^AEX','DAX':'^GDAXI','OMX':'^OMX','SX5E':'^STOXX50E'}
STATES = ['trend','w5','w21','vix','fed','era']
REGIME = ['sp_above','dxy_below','y10_below','curve_positive','fed_other']
LINKED = ['term','vvix_fall','hy_tighter','usdjpy_up','audjpy_up']
CUTS = ['52w','ATH','252s']
HORIZONS = [5,21,63]
OUT = D/'cases'
EXTENDED = environ.get('T06_EXTENDED','0')=='1'
if EXTENDED:
    from scan_extended import extended as europe


def sek_history():
    # Never mix a noon fix with NY17 marks in the primary or secondary ledger.
    return fx('USDSEK')


def write(x, name):
    label = 'long_' if EXTENDED else ''
    x.to_csv(OUT/f't06_{label}{name}.csv',index=False,float_format='%.9g',date_format='%Y-%m-%d')


def gather(x, dates, prior=False):
    """As of the last scheduled session. Keep any missing mark on that date."""
    q = dates - pd.Timedelta(days=int(prior))
    z = x.reindex(q,method='ffill',tolerance=pd.Timedelta(days=7))
    z.index = dates
    return z


def flags(x, high=True, clock='52w'):
    """Strict extreme on its own native calendar. Blanks disqualify the window."""
    a = (x if high else -x)
    if clock=='252s':
        compare = a.shift().rolling(251).max()
        ok = a.rolling(252).count().eq(252)
    else:
        # t-364 < observation < t. 363 days inclusive at the left, excluded at right.
        r = a.rolling('363D',closed='left')
        compare = r.max()
        gaps = a.isna().astype(int).rolling('363D',closed='left').sum()
        ok = (x.index>=x.index[0]+pd.Timedelta(days=364)) & x.notna() & gaps.eq(0)
    if clock=='ATH':
        compare = a.expanding().max().shift()
    return pd.DataFrame({'ok':ok,'extreme':ok & a.gt(compare),
                         'level':compare*(1 if high else -1),'value':x})


def anchor(mask):
    active = np.flatnonzero(np.asarray(mask))
    take = np.zeros(len(mask),dtype=bool)
    prev = -40
    for n in active:
        if n-prev>=40:
            take[n]=True
            prev=n
    return take


@lru_cache(None)
def registry():
    eur = fx('EURUSD')
    ix = eur.index
    sp = daily('^GSPC').close
    dx = dxy()
    y = rates()
    vx, ff = us_states()
    z = pd.DataFrame(index=ix)
    for key,series,prior,above in [('sp',sp,False,True),('dxy',dx,False,False),
                                   ('y10',y.Y10,True,False)]:
        z[key+'_date'] = gather(series.index.to_series(),ix,prior)
        z[key] = gather(series,ix,prior)
        z[key+'_sma50'] = gather(series.rolling(50).mean(),ix,prior)
        ok = z[key+'_sma50'].notna()
        label = key+('_above' if above else '_below')
        z[label] = (z[key]>z[key+'_sma50'] if above else z[key]<z[key+'_sma50']).astype(float).where(ok)
    z['slope_bp'] = gather(y.slope_bp,ix,True)
    z['curve_positive'] = z.slope_bp.gt(0).astype(float).where(z.slope_bp.notna())
    z['fed'] = ff.reindex(ix)
    z['fed_other'] = z.fed.eq('other').astype(float).where(z.fed.ne('unknown'))
    z['vix'] = gather(vx,ix)
    z['vix_prior'] = gather(vx,ix,True)
    z['era'] = np.where(ix.year<2010,'pre2010','post2009')
    z['regime_n'] = z[REGIME].sum(axis=1,min_count=5)
    # Explanatory sensitivity after the initial scan. A separate layer based on
    # changes over five native sessions through the information cut.
    from scan_inputs import credit
    from common import daily as raw
    v3, v1 = raw('^VIX3M').close,raw('^VIX').close
    ratio = gather(v3/v1,ix)
    z['term'] = ratio.gt(1).astype(float).where(ratio.notna())
    jpy = fx('USDJPY')
    for col,series,sign in [('vvix_fall',raw('^VVIX').close,-1),
        ('hy_tighter',credit().shift(2),-1),('usdjpy_up',jpy,1),
        ('audjpy_up',fx('AUDUSD')*jpy,1)]:
        delta = (series-series.shift(5)).where(series.rolling(6).count().eq(6))
        step = gather(delta,ix)
        z[col] = (step*sign).gt(0).astype(float).where(step.notna())
    z['linked_n'] = z[LINKED].sum(axis=1,min_count=5)
    z['linked_majority'] = z.linked_n.ge(3).astype(float).where(z.linked_n.notna())
    z['majority'] = z.regime_n.ge(3).astype(float).where(z.regime_n.notna())
    z['eurusd'] = eur
    z['usdsek'] = sek_history().reindex(ix)
    return z


@lru_cache(None)
def information(clock, market):
    x = europe(MARKETS[market]).close
    eur = fx('EURUSD')
    ix = eur.index
    f = flags(eur,False,'252s' if clock=='252s' else '52w')
    a = flags(x,True,clock)
    # When either leg forms today, pair with the most recent other leg.
    # As-of returns the scheduled closing mark, not the most recent non-null value.
    z = pd.DataFrame(index=ix)
    z['market'] = market
    z['rule'] = clock
    z['quote_day'] = gather(x.index.to_series(),ix)
    z['close'] = gather(x,ix)
    z['equity_level'] = gather(a.level,ix)
    z['eur_level'] = f.level
    z['equity_today'] = a.extreme.reindex(ix,fill_value=False)
    z['fx_today'] = f.extreme
    z['equity_valid'] = gather(a.ok.astype(float),ix).eq(1)
    z['fx_valid'] = f.ok
    z['valid'] = z.equity_valid & z.fx_valid
    # A locally observed Stockholm high remains a signal even when USDSEK
    # is unavailable. Its conversions stay unscored in those windows.
    for k in ['equity','fx']:
        recent = ix.to_series().where(z[k+'_today']).ffill(limit=5)
        z[k+'_day'] = recent
    z['lag_fx_minus_equity'] = ((ix.get_indexer(z.fx_day)-ix.get_indexer(z.equity_day)).astype(float))
    z.loc[z.equity_day.isna()|z.fx_day.isna(),'lag_fx_minus_equity']=np.nan
    z['pair'] = z.valid & (z.equity_today|z.fx_today) & z.lag_fx_minus_equity.abs().le(5)
    z['high_px'] = x.reindex(z.equity_day).values
    z['low_px'] = eur.reindex(z.fx_day).values
    z['equity_holes_to_date'] = gather(x.isna().cumsum(),ix)
    z['own_anchor'] = anchor(z.pair)
    z[['trend','w5','w21']] = gather(states(x)[['trend','w5','w21']],ix)
    return z


@lru_cache(None)
def formation(clock):
    z = pd.concat([information(clock,k) for k in MARKETS])
    any_pair = z.groupby(level=0).pair.any()
    z['pooled_anchor'] = z.pair & pd.Series(anchor(any_pair),index=any_pair.index).reindex(z.index)
    z = z.join(registry())
    z.index.name='signal'
    return z.sort_index(kind='stable')


def screens():
    pairs, near, counts = [], [], []
    for rule in CUTS:
        z = formation(rule)
        pairs.append(z[z.pair].reset_index())
        near.append(z.loc[z.index.isin(AUDIT)].reset_index())
        for k in MARKETS:
            f = z[z.market==k]
            counts.append(dict(rule=rule,market=k,first_full=f.index[f.valid].min(),
                last_full=f.index[f.valid].max(),fx_grid_dates=len(f),eligible=f.valid.sum(),
                initial_or_unknown=(~f.valid).sum(),high_closes=(f.valid&f.equity_today).sum(),
                low_closes=(f.valid&f.fx_today).sum(),raw=f.pair.sum(),
                local_anchors=f.own_anchor.sum(),pooled_memberships=f.pooled_anchor.sum()))
    report = pd.concat(pairs,ignore_index=True)
    write(report,'pairs')
    write(pd.concat(near,ignore_index=True),'monitor')
    write(pd.DataFrame(counts),'coverage')
    return report


if __name__=='__main__':
    q = screens()
    print(q.groupby('rule').size())
    print(q.loc[q.pooled_anchor,['rule','signal','market','equity_day','fx_day','regime_n']].to_string(index=False))
    print(pd.read_csv(OUT/'t06_coverage.csv').to_string(index=False))
