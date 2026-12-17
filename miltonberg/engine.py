"""Mining and walk-forward engine for the Milton Berg-style model.

Milton Berg's published method (MB Edge reports, 2026): a buy needs a rare conjunction of 2-4 extremes ("models",
about 2,000 of them, built on NDR data from 1957) that in the past fired only near lasting lows; the exit is
mechanical, the first close 8% or more below the highest close since entry, unless a model fires that same day.
We mine the same kind of conjunctions from public data, then test them two ways:
  in-sample  : models chosen with every outcome known (how MB's own 1957-2026 record is built), and
  walk-forward: at each 1 January only outcomes already closed by then may choose the models used that year."""
import itertools, time
import numpy as np, pandas as pd

STOP = 0.08


def context_mask(close, dd=0.07, look=60, after=15):
    """Days on or within 15 sessions after a close 7% or more below the 60-day high (the only place buys are looked for)."""
    hi = close.rolling(look, min_periods=10).max()
    deep = (close <= hi * (1 - dd)).astype(int)
    return deep.rolling(after + 1, min_periods=1).max().astype(bool)


def events(mask, refractory=10):
    ev, last = [], -10**9
    for i in np.flatnonzero(mask):
        if i - last > refractory:
            ev.append(int(i))
        last = i
    return ev


def mine(comp, close, max_raw=40, upto=None, log=print):
    """Pairs and triples of components that fired together on 3 to max_raw raw days inside the drawdown context.
    upto: only rows before this position count towards the 3..max_raw rarity test, so a walk-forward library built
    at a cutoff never uses later data to decide which models exist (Codex P1, PR #647); event days still cover the
    whole history, since a model once defined is just applied going forward."""
    t0 = time.time()
    ctx = context_mask(close).values
    M = comp.values & ctx[:, None]
    n = len(close); cut = n if upto is None else int(upto)
    keep = np.flatnonzero(M[:cut].sum(0) >= 3)
    P = np.packbits(M[:cut, keep], axis=0).T
    pc = np.array([bin(i).count('1') for i in range(256)], dtype=np.uint16)
    combos, K = {}, len(keep)
    for a in range(K):
        W = P[a] & P[a + 1:]
        k = pc[W].sum(1)
        for j in np.flatnonzero((k >= 3) & (k <= max_raw)):
            combos[(a, a + 1 + j)] = W[j]
    pairs = len(combos)
    trip = {}
    for (a, b), v in list(combos.items()):
        W = v & P[b + 1:]
        k = pc[W].sum(1)
        for j in np.flatnonzero(k >= 3):
            trip[(a, b, b + 1 + j)] = W[j]
    combos.update(trip)
    log(f'combos {len(combos)} (pairs {pairs}, rarity on {cut} of {n} rows, {time.time()-t0:.0f}s)')
    F = np.packbits(M[:, keep], axis=0).T if cut < n else None
    keys, cid, day = [], [], []
    for i, (key, v) in enumerate(combos.items()):
        keys.append(tuple(int(keep[x]) for x in key))
        if F is not None:
            v = F[key[0]] & F[key[1]]
            if len(key) == 3:
                v = v & F[key[2]]
        for d in events(np.unpackbits(v)[:n].astype(bool)):
            cid.append(i); day.append(d)
    return keys, np.array(cid), np.array(day)


def outcomes(close, days, stop=STOP):
    c = close.values; n = len(c); out = {}
    for d in days:
        hi, j = c[d], d + 1
        while j < n:
            hi = max(hi, c[j])
            if c[j] <= hi * (1 - stop):
                break
            j += 1
        out[d] = (c[j] / c[d] - 1, j, True) if j < n else (c[n - 1] / c[d] - 1, n - 1, False)
    return out


def event_table(close, cid, day):
    oc = outcomes(close, np.unique(day))
    return pd.DataFrame({'cid': cid, 'day': day, 'R': [oc[d][0] for d in day],
                         'exit': [oc[d][1] for d in day], 'done': [oc[d][2] for d in day]})


def select(ev, T, min_n=3, min_good=0.05, min_med=0.10):
    """Models whose every closed past trade (entered at the signal, out on the 8% rule) gained 5%+, median 10%+, n>=3."""
    tr = ev[(ev.exit < T) & ev.done]
    g = tr.groupby('cid').R
    st = pd.DataFrame({'n': g.size(), 'bad': (tr.R < min_good).groupby(tr.cid).sum(), 'med': g.median()})
    return st[(st.n >= min_n) & (st.bad == 0) & (st.med >= min_med)]


def walk_forward(comp, close, cal, start_year, step=5, log=print):
    """Every `step` years the library is mined again using only data before that 1 January; each year inside the
    block, models are chosen from trades already closed by that year's 1 January (select) and applied that year."""
    rows = []
    for y0 in range(start_year, cal[-1].year + 1, step):
        T0 = cal.searchsorted(pd.Timestamp(f'{y0}-01-01'))
        keys, cid, day = mine(comp, close, upto=T0, log=log)
        ev = event_table(close, cid, day)
        for y in range(y0, min(y0 + step, cal[-1].year + 1)):
            T = cal.searchsorted(pd.Timestamp(f'{y}-01-01')); T2 = cal.searchsorted(pd.Timestamp(f'{y+1}-01-01'))
            act = select(ev, T)
            f = ev[ev.cid.isin(act.index) & (ev.day >= T) & (ev.day < T2)]
            rows.append(f.groupby('day').cid.nunique())
        del keys, cid, day, ev
    return pd.concat(rows) if rows else pd.Series(dtype=int)


def simulate(close, buy_days, tbill=None, stop=STOP):
    """buy_days: integer positions (on close's index) where at least one model fires."""
    c = close.values; n = len(c)
    buy = np.zeros(n, bool); buy[[d for d in buy_days if 0 <= d < n]] = True
    pos = np.zeros(n, bool); long = False; hi = 0.0; trades = []; entry = None
    for i in range(n):
        if long:
            hi = max(hi, c[i])
            if c[i] <= hi * (1 - stop):
                if buy[i]:
                    hi = c[i]
                else:
                    long = False; trades.append((entry, i, c[i] / c[entry] - 1))
        elif buy[i]:
            long = True; hi = c[i]; entry = i
        pos[i] = long
    open_trade = (entry, n - 1, c[n - 1] / c[entry] - 1, hi) if long else None   # hi = trailing high the stop uses
    r = close.pct_change().fillna(0).values
    cash = tbill.reindex(close.index, method='ffill').fillna(0).values / 100 / 252 if tbill is not None else np.zeros(n)
    held = np.r_[False, pos[:-1]]
    return pd.Series(np.where(held, r, cash), close.index), pos, trades, open_trade


def stats(r):
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    return {'cagr': float(eq.iloc[-1] ** (1 / yrs) - 1), 'maxdd': float((eq / eq.cummax() - 1).min())}
