"""Independent formation and direct repricing checks for both Europe clocks."""
import itertools
import numpy as np
import pandas as pd

from common import END, AUDIT, D, daily
from scan_inputs import europe,fx
from scan_extended import extended
from t06_inputs import MARKETS,CUTS,HORIZONS
from t06_paths import PRICES, BINARY

OUT = D/'cases'


def read(name,prefix=''):
    f = pd.read_csv(OUT/f't06_{prefix}{name}.csv')
    for k in ['signal','end','calendar_turn','equity_day','fx_day','quote_day','y10_date']:
        if k in f.columns:
            f[k] = pd.to_datetime(f[k])
    return f


def flags(series,rule,is_high):
    """Literal independent lookback, exclusive at t−364d."""
    ix = series.index
    q = series.to_numpy() * (1 if is_high else -1)
    ok,hit = np.zeros((2,len(q)),bool)
    if rule=='252s':
        first = np.arange(len(ix))-251
    else:
        left = ix-pd.Timedelta(days=364)
        first = ix.searchsorted(left,side='right')
        first[left<ix[0]] = -1
    highest = np.maximum.accumulate(np.where(np.isnan(q),-np.inf,q))
    for i,j in enumerate(first):
        if j>=0 and np.isfinite(q[j:i+1]).all():
            ok[i]=True
            hit[i]=q[i]>(highest[i-1] if rule=='ATH' else np.max(q[j:i]))
    return ok,hit


def sequences(price,eur,rule):
    fy,fl = flags(eur,'252s' if rule=='252s' else '52w',False)
    sy,sh = flags(price,rule,True)
    dates = eur.index
    rows = []
    last = -100
    highs,lows = [],[]
    for i,j in enumerate(price.index.searchsorted(dates,side='right')-1):
        if j<0:
            continue
        a = dates[i]==price.index[j] and sh[j]
        b = fl[i]
        if a: highs.append(i)
        if b: lows.append(i)
        if not (a or b) or not (highs and lows and sy[j] and fy[i]):
            continue
        if i-min(highs[-1],lows[-1])>5:
            continue
        take=i-last>=40
        if take: last=i
        rows.append((dates[i],dates[highs[-1]],dates[lows[-1]],take))
    return rows


def calc(series,opens,t,end):
    if pd.isna(end):
        return np.nan
    a = series.loc[t+pd.Timedelta(days=1):end]
    if a.empty or a.isna().any():
        return np.nan
    start = opens.loc[a.index[0]]
    if pd.isna(start) or start<=0:
        return np.nan
    return a.iloc[-1]/start


def currency(series,t,end):
    if pd.isna(end):
        return np.nan
    x = series.loc[t:end]
    if x.empty or x.index[0]!=t or x.isna().any():
        return np.nan
    return x.iloc[-1]/x.iloc[0]


def verify(prefix):
    quote = extended if prefix else europe
    eur, sek = fx('EURUSD'),fx('USDSEK')
    sp = daily('^GSPC')
    pairs,ledger,episodes = [read(k,prefix) for k in ('pairs','paths','episodes')]
    assert (pairs.signal==pairs[['equity_day','fx_day']].max(axis=1)).all()
    assert (pairs.y10_date<pairs.signal).all()
    assert pairs.lag_fx_minus_equity.abs().max()<=5
    assert (pairs.signal<=END).all()
    for rule in CUTS:
        g = pairs[pairs.rule==rule]
        for k,ticker in MARKETS.items():
            rows = sequences(quote(ticker).close,eur,rule)
            obs = g[g.market==k]
            assert rows==list(obs[['signal','equity_day','fx_day','own_anchor']].itertuples(index=False,name=None)),(rule,k)
        j=-40
        for t,f in g.groupby('signal'):
            i=eur.index.get_loc(t)
            take=i-j>=40
            assert f.pooled_anchor.eq(take).all()
            if take:
                j=i
    inst = {k:quote(sym) for k,sym in MARKETS.items()}
    priced = []
    for r in ledger.itertuples():
        src = inst[r.market]
        cal = sp.index if r.clock=='SP' else src.index
        future = cal[cal>r.signal]
        if len(future)<r.h:
            assert not r.complete and pd.isna(r.end)
            continue
        assert future[r.h-1]==r.end
        assert r.stock_entry>r.signal if isinstance(r.stock_entry,pd.Timestamp) else pd.Timestamp(r.stock_entry)>r.signal
        local = calc(src.close,src.close if prefix else src.open,r.signal,r.end)
        spusd = calc(sp.close,sp.close if prefix else sp.open,r.signal,r.end)
        eurfx = currency(eur,r.signal,r.end)
        usd = local/currency(sek,r.signal,r.end) if r.market=='OMX' else local*eurfx
        base = local if r.market!='OMX' else usd/eurfx
        actual = [getattr(r,k) for k in PRICES+['local']]
        expected = (np.array([eurfx,base,usd,spusd,spusd/eurfx,local])-1)*100
        assert np.allclose(actual,expected,rtol=3e-8,atol=1e-7,equal_nan=True),(r.signal,r.market,r.h,actual,expected)
        priced.append(r.complete)
    for r in episodes.itertuples():
        q = ledger[ledger.pooled_anchor&ledger.signal.eq(r.signal)&ledger.rule.eq(r.rule)&ledger.clock.eq('SP')&ledger.h.eq(r.h)]
        assert set(r.basket.split('+'))==set(q.market)
        assert r.complete==q.complete.all()
        if r.complete:
            assert np.isclose(q.eu_eur.mean(),r.eu_eur,atol=1e-7)
            assert np.isclose(q.eu_usd.mean(),r.eu_usd,atol=1e-7)
            assert np.isclose((1+r.eu_eur/100)*(1+r.fx/100),1+r.eu_usd/100)
            assert np.sign(r.excess_usd)==np.sign(r.excess_eur)
            assert r.fx_driven+r.eq_driven==r.converged
            assert r.both+r.only_euro+r.only_equity+r.neither==1
            assert bool(r.converged)==(r.fx>r.eu_eur)
    for x in (ledger,episodes):
        y = x.loc[x.complete & (x.signal.dt.year<x.end.dt.year)]
        assert y.calendar_turn.eq(y.signal + pd.offsets.YearEnd(0)).all()
        for key in PRICES:
            assert np.allclose((1+y[key+'_a']/100)*(1+y[key+'_b']/100),1+y[key]/100,atol=1e-7)
    summaries = read('summary',prefix)
    chance = read('chance',prefix)
    for r in summaries[summaries.group.eq('episode')].itertuples():
        q = episodes[episodes.complete&episodes.h.eq(r.h)&episodes.rule.eq(r.rule)]
        assert len(q)==r.n
        for k in PRICES:
            assert np.isclose(q[k].median(),getattr(r,k+'_median'),atol=1e-7)
        for b in BINARY:
            assert q[b].sum()==getattr(r,b+'_k')
        c = chance[(chance.rule==r.rule)&(chance.h==r.h)]
        assert (c.n==r.n).all() and (c.all_n==r.base_n).all()
    for name in ['summary','layers','fixed_sample','turn_summary','splits','same_basket','same_year']:
        v = read(name,prefix)
        assert (v.n+v.unknown_or_pending==v.formed).all()
        for b in BINARY:
            assert (v[b+'_k']<=v.n).all() and (v['base_'+b+'_k']<=v.base_n).all()
            assert np.allclose(v[b+'_pct'],100*v[b+'_k']/v.n,equal_nan=True)
            assert np.allclose(v['base_'+b+'_pct'],100*v['base_'+b+'_k']/v.base_n,equal_nan=True)
    assert len(chance)==54 and (chance.attempts==216).all()
    for col in ['p','block_p']:
        assert np.allclose(chance[col+'_adj'],np.minimum(1,216*chance[col+'_two']))
    # Independent reproduction of the PM-facing matched-basket +5 probability.
    x = read('same_year',prefix).query("rule=='52w' and h==5 and n>0")
    probs = (x.base_converged_k/x.base_n).to_numpy()
    wins = int(x.converged_k.sum())
    dist = np.zeros(len(x)+1)
    for bits in itertools.product((0,1),repeat=len(x)):
        prob = 1.
        for b,v in zip(bits,probs):
            prob*=v if b else 1-v
        dist[sum(bits)]+=prob
    exp = min(1.,2*min(dist[:wins+1].sum(),dist[wins:].sum()))
    assert np.isclose(chance.query("rule=='52w' and h==5 and measure=='converged'").p_two.item(),exp)
    audit = read('monitor',prefix)
    assert audit.signal.nunique()==6 and set(audit.market)==set(MARKETS)
    print(prefix or 'primary',len(pairs),'pairs',len(episodes),'episode windows,',len(ledger),'raw paths,',sum(priced),'priced')


if __name__=='__main__':
    verify('')
    verify('long_')
    old = extended('^OMX').close.loc[:'2014-09-18']
    assert old.idxmax()==pd.Timestamp('2000-03-07') and old.max()==1539
    thin = read('thin')
    assert thin.n.between(2,9).all()
    assert thin.dates.str.split().str.len().eq(thin.n).all()
    assert (thin.p_two_adj==1).all()
    for r in thin[thin.k==thin.n].itertuples():
        assert np.isclose(r.p_ge,np.prod([(r.base_k-j)/(r.base_n-j) for j in range(r.n)]))
    q = read('clock')
    assert (q.h==q.first_sessions+q.second_sessions).all()
    assert q.eligible_again_from.eq('2027-02-01').all()
    print('Passed independent Europe clocks, dates, returns, joint support and chance checks.')
