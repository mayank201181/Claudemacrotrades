"""D08 t18.py timing, observations and pre_basket, now on pre-set joint calendars."""
import numpy as np
import pandas as pd

from inputs import ASOF, CCY, CORE, EXTRA
from weights import elapsed, matrix_weights, weights

PRIMARY = 'rank_15'
EARLY = {'rank_08', 'fixed_08'}
WIDE = 'wide9_15'
PRE = 'prior_ex_IDR_15'
BASE = pd.Timestamp('2005-12-01')
LAST = pd.Timestamp('2026-11-30')
DAY = pd.Timedelta(days=1)
MONTHS = pd.date_range(BASE, LAST, freq='MS')
LABEL = {
    PRIMARY: 'Five, by 15 Jan',
    'rank_08': 'Five, by 8 Jan',
    'ex_BRL': 'Remove BRL',
    'fixed_15': '21 Dec weights',
    WIDE: 'Nine currencies',
    'policy_15': 'Policy cost budget',
    'fixed_08': '21 Dec weights, 8 Jan',
    'top1_15': 'Top one vs bottom one',
    'lag5_15': 'Five sessions older',
    **{'ex_'+CCY[c]: 'Remove '+CCY[c] for c in CORE[1:]},
}


def joint(flags, cols):
    return flags.index[flags[cols + ['GB', 'US']].all(axis=1)]


def timing(ix, month):
    """Time by calendar first. A missing price must never move a trade."""
    following = month + pd.offsets.MonthBegin()
    start = ix.asof(month + 23*DAY)
    signal = ix.asof(start - DAY)
    e8, end = (ix.asof(following + t*DAY) for t in (7, 14))
    assert signal < start < e8 <= end
    return dict(signal=signal, entry=start, mark8=e8, exit=end)


def incl_rank(rates, name):
    if name.startswith('ex_'):
        area, = [k for k in CORE if CCY[k] == name[3:]]
        return matrix_weights(rates.drop(columns=area)).reindex(columns=CORE, fill_value=0.)
    if name == 'lag5_15':
        rates = rates.shift(5)
    return matrix_weights(rates, 1 if name == 'top1_15' else 2)


def states(panel, w):
    """D08 geometric basket using each signal's fixed weights for its entire lookback."""
    t, weekly = np.full(len(panel), '', dtype='U5'), np.full(len(panel), np.nan)
    logs = np.log(panel.to_numpy())
    for val in np.unique(w[np.isfinite(w).all(axis=1)], axis=0):
        use = (w == val).all(axis=1)
        # Row i denotes entry. The most recent value is i-1, the rank date.
        # D08 uses actual common marks for the pre-state. A historical gap
        # before entry costs a context observation, never a synthetic price.
        # The post-entry path still requires every planned joint mark.
        idx = pd.RangeIndex(len(panel))
        basket = pd.Series(np.exp(-logs @ val)).dropna()
        ma50, ma200 = (basket.rolling(h).mean().reindex(idx).shift() for h in (50, 200))
        change = 100*(basket/basket.shift(5)-1)
        basket = basket.reindex(idx).shift()
        high, low = basket > ma50, basket > ma200
        labels = np.select([high & low, ~high & ~low], ['above', 'below'], default='mixed')
        t[use] = labels[use]
        weekly[use] = change.reindex(idx).shift().to_numpy()[use]
        t[ma200.isna().to_numpy() & use] = ''
    return t, weekly


class Study:
    def __init__(self, flags, prices, policy, fixed, wide=False, pre=False):
        self.cols = CORE + EXTRA if wide else CORE
        self.keys = [WIDE] if wide else [k for k in LABEL if k != WIDE]
        ix = joint(flags, self.cols)
        first, last, months, cutoff = BASE, LAST, MONTHS, prices.index[-1]
        if pre:
            # Keep all seven banking calendars despite the absent Indonesian rate.
            # This only extends the already defined ex-IDR diagnostic backwards.
            assert not wide
            self.cols = [c for c in CORE if c != 'ID']
            self.keys = [PRE]
            cutoff = pd.Timestamp('2005-06-30')
            first, last = pd.Timestamp('1998-12-01'), pd.Timestamp('2005-05-31')
            months = pd.date_range(first, last, freq='MS')
        self.ix = ix = ix[ix <= cutoff]
        self.dates = ix.to_numpy(dtype='datetime64[D]').astype('int64')
        px = prices[self.cols].reindex(ix)
        self.p = px.to_numpy()
        missing = (~np.isfinite(self.p).all(axis=1)).astype(int)
        self.miss = np.r_[0, missing.cumsum()]
        table = policy[self.cols + ['US']].reindex(pd.date_range(policy.index[0], ASOF))
        asof = table.ffill()
        dates = table.apply(lambda x: pd.Series(x.index, index=x.index).where(x.notna())).ffill()
        self.age = (pd.Series(ix, index=ix).shift() - dates.reindex(ix).shift().min(axis=1)).dt.days
        # BIS effective dates carry no announcement times. Only rely on allocations that
        # were unchanged if signal-day rate updates had not yet been released by 16:00.
        current = asof.reindex(ix).shift()
        prior = asof.shift().reindex(ix).shift()
        self.us = current.US.to_numpy()
        self.rates = current[self.cols].to_numpy()
        self.same_day = (current != prior).any(axis=1).to_numpy()
        self.weights, self.ok, self.trend, self.week = {}, {}, {}, {}
        for key in self.keys:
            base = self.base(key)
            if base in self.weights:
                continue
            if base == 'fixed_15':
                w = alt = np.tile(fixed.reindex(self.cols).to_numpy(), (len(ix), 1))
            else:
                w, alt = [incl_rank(r[self.cols].sub(r.US, axis=0), base).to_numpy()
                          for r in (current, prior)]
            self.weights[base] = w
            self.ok[base] = (w == alt).all(axis=1) & current.notna().all(axis=1).to_numpy()
            self.trend[base], self.week[base] = states(px, w)
        self.events = pd.DataFrame([timing(ix, m) for m in months])
        assert self.events.exit.max() <= px.index[-1]
        self.events['turn'] = self.events.entry.dt.month == 12
        self.start = ix.get_indexer(self.events.entry)
        self.h8 = ix.get_indexer(self.events.mark8) - self.start
        self.h15 = ix.get_indexer(self.events.exit) - self.start
        self.valid = ((ix >= first) & (ix <= last) &
                      ~ix.isin(self.events.loc[self.events.turn, 'entry']))
        self.full = self.evaluate()

    @staticmethod
    def base(key):
        return {'rank_08': PRIMARY, 'policy_15': PRIMARY, 'fixed_08': 'fixed_15'}.get(key, key)

    def payoff(self, key, starts, length):
        """Inverse local return on USD 100 each side. Only policy_15 adds the static scenario."""
        end = starts + length
        gross = self.p[starts]/self.p[end]
        if key == 'policy_15':
            days = self.dates[end] - self.dates[starts]
            gross *= 1 + elapsed(self.rates[starts], self.us[starts, None], days[..., None])/100
        return np.sum((gross-1)*self.weights[self.base(key)][starts], axis=-1)*100

    def evaluate(self):
        x = self.events.copy()
        base = self.keys[0]
        s, h = self.start, self.h15
        ok_path = self.miss[s+h+1] == self.miss[s]
        x['skip_proxy'] = np.select([~ok_path, ~self.ok[base][s]],
                                    ['missing joint mark', 'unverified rank at cutoff'], default='')
        # December entries and placebo months are independent experiments. A placebo
        # must never cancel a frozen December signal. Within each sequence require
        # the next signal to be strictly later than the preceding exit.
        for _, z in x.groupby('turn'):
            previous = pd.Timestamp.min
            for i in z.index:
                if x.at[i, 'skip_proxy']:
                    continue
                if x.at[i, 'signal'] <= previous:
                    x.at[i, 'skip_proxy'] = 'previous position open at rank'
                    ok_path[i] = False
                else:
                    previous = x.at[i, 'exit']
        x['skip_strict'] = 'No simultaneous London forwards or residual-tenor marks'
        x['joint_steps'] = h
        x['days'] = self.dates[s+h] - self.dates[s]
        x['oldest_policy_days'] = self.age.to_numpy()[s]
        x['signal_day_update'] = self.same_day[s]
        x['pre_5'] = self.week[base][s]
        x['trend'] = self.trend[base][s]
        for key in self.keys:
            val = self.payoff(key, s, self.h8 if key in EARLY else h)
            x[key] = np.where(ok_path & self.ok[self.base(key)][s], val, np.nan)
        w = self.weights[base][s]
        x['gross_USD'] = np.where(x[base].notna(), 100 * np.abs(w).sum(axis=1), np.nan)
        contributions = 100 * w * (self.p[s]/self.p[s+h]-1)
        for j, c in enumerate(self.cols):
            x['w_' + CCY[c]] = np.where(x[base].notna(), w[:, j], np.nan)
            x['contrib_' + CCY[c]] = np.where(x[base].notna(), contributions[:,j], np.nan)
        assert np.allclose(x[base], x.filter(regex='^contrib_').sum(axis=1, min_count=1),
                           equal_nan=True)
        x['flat_policy'] = np.sum(w*elapsed(self.rates[s], self.us[s, None],
                                             x.days.to_numpy()[:, None]), axis=1)
        x.loc[x[base].isna(), 'flat_policy'] = np.nan
        x['breakeven_forward_less_cost'] = -x[base]
        x['worst_step_date'] = x['trough_date'] = pd.NaT
        for i in x.index[x[base].notna()]:
            a, b = s[i], s[i]+h[i]
            path = 100*(self.p[a]/self.p[a:b+1]-1) @ w[i]
            assert np.isclose(path[-1], x.at[i, base])
            u = pd.Series(self.rates[a], index=self.cols)
            assert np.allclose(weights(u-self.us[a]).values, w[i])
            x.at[i,'worst_step'] = np.diff(path).min()
            x.at[i,'worst_step_date'] = self.ix[a+np.diff(path).argmin()+1]
            x.at[i,'trough'] = path.min()
            x.at[i,'trough_date'] = self.ix[a+path.argmin()]
        x['set'] = 'other month'
        turns = x.index[x.turn & x[base].notna()]
        cut = 7*len(turns)//10
        x.loc[turns[:cut], 'set'] = 'fit'
        x.loc[turns[cut:], 'set'] = 'holdout'
        if base == PRE:
            x.loc[turns, 'set'] = 'pre-sample transfer'
        x.loc[x[base].isna(), 'set'] = 'skip'
        return x


def moments(series):
    """All compared observations are disjoint. Cluster t equals ordinary intercept t."""
    a = series.dropna().to_numpy()
    n = len(a)
    if n == 0:
        return dict(n=0)
    t = a.mean()*np.sqrt(n)/a.std(ddof=1) if n > 1 and np.ptp(a) > 0 else np.nan
    return dict(n=n, up=(a>0).sum(), hit=(a>0).mean(), mean=a.mean(), median=np.median(a),
                t=t, minimum=a.min(), maximum=a.max())


def cuts(studies):
    rows = []
    for study in studies:
        for k in study.keys:
            f = study.full
            x = f[f.turn & f[k].notna()]
            assert (x.entry > x.exit.shift()).iloc[1:].all()
            cut = 7*len(x)//10
            def add(label, data):
                rows.append(dict(variant=k, group=label, **moments(data[k])))
            add('full', x)
            if k != PRE:
                add('fit', x.iloc[:cut])
                add('holdout', x.iloc[cut:])
            add('drop best', x.drop(x[k].idxmax()))
            add('other months', f[~f.turn])
            for decade, z in x.groupby(x.entry.dt.year//10*10):
                add(str(decade)+'s', z)
            for state in ['above','mixed','below']:
                add(state, x[study.trend[study.base(k)][study.start[x.index]] == state])
            pre = study.week[study.base(k)][study.start[x.index]]
            add('week up', x[pre > 0])
            add('week nonpositive', x[pre <= 0])
    return pd.DataFrame(rows)
