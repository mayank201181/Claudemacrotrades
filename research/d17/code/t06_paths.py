"""Price complete paths, including the two legs at every intervening year-end."""
from functools import lru_cache
import numpy as np
import pandas as pd
from common import END, daily
from scan_inputs import fx
from t06_inputs import EXTENDED, europe, sek_history
from t06_inputs import MARKETS, STATES, REGIME, CUTS, HORIZONS, information, registry, write

PRICES = ['fx','eu_eur','eu_usd','sp_usd','sp_eur']
OUTCOMES = PRICES+['excess_usd','excess_eur','catchup']
BINARY = ['eur_up','eu_down','eu_usd_down','beat_sp','converged','fx_driven',
          'eq_driven','only_euro','only_equity','both','neither']


def dates(ix, positions):
    a = ix.take(np.clip(positions,0,len(ix)-1))
    return a.where((positions>=0)&(positions<len(ix)))


def window(s, first, last):
    miss = np.r_[0,s.isna().to_numpy().cumsum()]
    return (miss[first]==miss[last+1]) & (first>=0) & (last<len(s))


def piece(series, opens, starts, ends, turns):
    ix = series.index
    entry = ix.searchsorted(starts,side='right')
    end = ix.searchsorted(ends,side='right')-1
    turn = ix.searchsorted(turns,side='right')-1
    if opens is None:
        entry -= 1
        opens = series
    s = dates(ix,entry)
    t = dates(ix,end)
    o = opens.reindex(s).to_numpy()
    valid = np.isfinite(o)&(o>0)&(entry<=end)&ends.notna()
    valid &= window(series,entry,end)
    hold = np.where(valid,series.reindex(t).to_numpy()/o,np.nan)
    y = dates(ix,turn)
    valid_y = turns.notna()&(turns<=END)
    exposed = turn>=entry
    good = (o>0)&window(series,entry,turn)
    leg = np.where(valid_y&(~exposed|good),np.where(exposed,series.reindex(y).to_numpy()/o,1.),np.nan)
    return pd.DataFrame(dict(entry=s,last=t.where(ends.notna()),
        turn=y.where(valid_y&exposed),bars=np.where(ends.notna(),end-entry+1-int(opens is series),np.nan),
        start_px=o,final_px=series.reindex(t).where(ends.notna()).to_numpy(),
        gross=hold,leg=leg),index=starts)


@lru_cache(None)
def path(market,h,clock='SP'):
    s = daily('^GSPC')
    e = europe(MARKETS[market])
    eur = fx('EURUSD')
    sek = sek_history().reindex(eur.index)
    ix = eur.index
    calendar = s.index if clock=='SP' else e.index
    end = dates(calendar,calendar.searchsorted(ix,side='right')+h-1)
    y = ix+pd.offsets.YearEnd(0)
    # Includes zero sessions where a December 31 entry starts on the split date.
    turns = y.where((ix.year<end.year)|((end.isna())&(y<=END)))
    z = pd.DataFrame({'end':end,'calendar_turn':turns},index=ix)
    a = piece(e.close,e.close.copy() if EXTENDED else e.open,ix,end,turns)
    b = piece(s.close,s.close.copy() if EXTENDED else s.open,ix,end,turns)
    c = piece(eur,None,ix,end,turns)
    if market=='OMX':
        d = piece(sek,None,ix,end,turns)
    for label,q in [('stock',a),('sp',b),('fx',c)]:
        z = z.join(q.drop(columns=['gross','leg']).add_prefix(label+'_'))
    if market=='OMX':
        z = z.join(d[['start_px','final_px']].add_prefix('sek_'))
    for label,suffix in [('gross',''),('leg','_a')]:
        local = a[label]
        dollar = local/d[label] if market=='OMX' else local*c[label]
        euro = dollar/c[label] if market=='OMX' else local
        vals = [c[label],euro,dollar,b[label],b[label]/c[label],local]
        for sym,val in zip(PRICES+['local'],vals):
            z[sym+suffix] = 100*(val-1)
    z = finish(z)
    z['local_b'] = 100*((1+z.local/100)/(1+z.local_a/100)-1)
    return z


def finish(z):
    for sym in PRICES:
        z[sym+'_b'] = 100*((1+z[sym]/100)/(1+z[sym+'_a']/100)-1)
    for leg in ['', '_a','_b']:
        z['excess_usd'+leg] = z['eu_usd'+leg]-z['sp_usd'+leg]
        z['excess_eur'+leg] = z['eu_eur'+leg]-z['sp_eur'+leg]
        z['catchup'+leg] = z['fx'+leg]-z['eu_eur'+leg]
    # All attribution metrics use one common complete observation set.
    z['complete'] = z[PRICES].notna().all(axis=1)
    for leg in ['', '_a','_b']:
        euro = z['fx'+leg]
        stock = z['eu_eur'+leg]
        up,down = euro.gt(0), stock.lt(0)
        narrows = euro.gt(stock)
        # Percentage-point contributions to the change in the simple-return gap.
        driver = euro.gt(-stock)
        stats = [up,down,z['eu_usd'+leg].lt(0),z['excess_usd'+leg].gt(0),narrows,
                 narrows&driver,narrows&~driver,up&~down,down&~up,up&down,~up&~down]
        valid = z[[s+leg for s in PRICES]].notna().all(axis=1)
        for key,v in zip(BINARY,stats):
            z[key+leg] = v.astype(float).where(valid)
    return z


@lru_cache(None)
def matrices(rule):
    """One row per 17:00 FX observation. Equal weighting fixed on entry."""
    def panel(col):
        return pd.DataFrame({k:information(rule,k)[col] for k in MARKETS})
    valid = panel('valid')
    joint = panel('pair')
    local = panel('own_anchor')
    z = {
        'ordinary':valid,
        'high_only':valid&panel('equity_today'),
        'low_only':valid&panel('fx_today'),
        'all_joint':joint,
        'episode':joint.copy()
    }
    from t06_inputs import anchor
    z['episode'].loc[~anchor(joint.any(axis=1))]=False
    for k in MARKETS:
        select = valid.copy()
        select.loc[:,select.columns!=k] = False
        z['every_'+k] = select
        z['local_'+k] = select&local
    return z


def exact_mask(rule, basket):
    keep = basket.split('+')
    valid = matrices(rule)['ordinary'].copy()
    active = valid[keep].all(axis=1)
    valid.loc[:,~valid.columns.isin(keep)] = False
    valid.loc[~active] = False
    return valid


def labels(mask):
    cols = list(mask.columns)
    bit = np.power(2,np.arange(len(cols)))
    labels = ['+'.join(k for j,k in enumerate(cols) if b&(1<<j)) for b in range(2**len(cols))]
    return np.asarray(labels)[mask.to_numpy().astype(int)@bit]


@lru_cache(None)
def constituents(rule):
    return {col:pd.DataFrame({k:information(rule,k)[col] for k in MARKETS}) for col in ['trend','w5','w21']}


@lru_cache(None)
def matrices_out(h):
    frames = [path(m,h) for m in MARKETS]
    return {k:np.column_stack([f[k] for f in frames]) for k in ['eu_eur','eu_usd','eu_eur_a','eu_usd_a']}


def basket(rule, group, h):
    mask = exact_mask(rule,group[1:]) if group.startswith('=') else matrices(rule)[group]
    i = mask.any(axis=1)
    keep = mask.loc[i]
    w = keep.to_numpy()
    ix = keep.index
    z = registry().loc[ix].copy()
    z['basket'] = labels(keep)
    for col,panel in constituents(rule).items():
        values = panel.loc[ix].to_numpy()
        first = values[np.arange(len(ix)),w.argmax(axis=1)]
        z[col] = np.where(((values!=first[:,None])&w).any(axis=1),'mixed',first)
    ref = path('AEX',h).loc[ix]
    z = z.join(ref[['end','calendar_turn','fx','fx_a','sp_usd','sp_usd_a','sp_eur','sp_eur_a']])
    for k,m in matrices_out(h).items():
        z[k] = np.where(w,m[i.to_numpy()],0).sum(axis=1)/w.sum(axis=1)
    z['entry_clock'] = 'next_close' if EXTENDED else 'next_open'
    z['rule'] = rule
    z['group'] = group
    z['h'] = h
    return finish(z).rename_axis('signal')


def ledger():
    out, constituents = [], []
    for rule in CUTS:
        for h in HORIZONS:
            z = basket(rule,'episode',h)
            out.append(z.reset_index())
            for m in MARKETS:
                info = information(rule,m)
                for clock in ['SP','local']:
                    data = path(m,h,clock).loc[info.pair].copy()
                    data['market'],data['rule'],data['h'],data['clock'] = m,rule,h,clock
                    data['entry_clock'] = 'next_close' if EXTENDED else 'next_open'
                    data['own_anchor'] = info.own_anchor.reindex(data.index)
                    data['pooled_anchor'] = matrices(rule)['episode'][m].reindex(data.index)
                    constituents.append(data.rename_axis('signal').reset_index())
    obs = pd.concat(out,ignore_index=True)
    write(obs,'episodes')
    write(pd.concat(constituents,ignore_index=True),'paths')
    return obs


if __name__=='__main__':
    from t06_inputs import screens
    screens()
    t = ledger()
    print(t.query("rule=='52w' and h==21")[['signal','basket','end','complete','fx','eu_eur','eu_usd','sp_usd','excess_usd','regime_n']].round(2).to_string(index=False))
