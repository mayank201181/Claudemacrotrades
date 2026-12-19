"""Milton Berg tab: build mb.json from public data.

Run: python -m miltonberg.build --out out
Independent project tab (owner's ask 17 Dec 2026): not read by the Takeaways or the desk pack."""
import argparse, datetime as dt, json, pathlib, time
import exchange_calendars as xcals
import numpy as np, pandas as pd

from . import data, engine, thrust
from .components import index_components, breadth_components, vix_components, lagged
from .labels import label

START = '1957-03-04'   # MB's data start (modern S&P 500)
WF_START = 1980
SGT = dt.timezone(dt.timedelta(hours=8))


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def load():
    bars = {k: data.yahoo(s) for k, s in data.SYMS.items()}
    spx = bars['SP500']; spx = spx[spx.index >= '1950-01-01'].copy()
    flat = spx.high == spx.low                   # Yahoo has no real high/low before 1962
    spx.loc[flat, ['high', 'low']] = np.nan
    hist = data.unicorn()
    live = data.live_breadth()
    try:
        rec, stamp = data.wsj_diary()
        m = pd.to_datetime(stamp.replace(' EST', '').replace(' EDT', ''), format='%I:%M %p %m/%d/%y', errors='coerce')
        # WSJ timestamps are New York wall time, including early-close sessions.
        nyse = xcals.get_calendar('XNYS')
        if (pd.notna(m) and nyse.is_session(m.normalize())
                and m.tz_localize(nyse.tz) >= nyse.session_close(m.normalize())
                and all(v for v in rec.values())):
            live.loc[m.normalize()] = rec
            log('breadth diary', m.date(), rec)
        else:
            log('breadth diary not final yet', stamp)
    except Exception as e:  # breadth is an input to a few components only
        log('breadth diary failed', repr(e))
    live = live[~live.index.duplicated(keep='last')].sort_index()
    breadth = pd.concat([hist, live[live.index > hist.index.max()]]).astype(float)
    return bars, spx, breadth, live


def panel(bars, spx, breadth):
    cal = spx.index
    parts = []
    for tag in ('SP500', 'OTC', 'NDX100', 'R2K', 'SOX'):
        df = spx if tag == 'SP500' else bars[tag].reindex(cal)
        parts.append(index_components(tag, df, vol_ok=tag != 'SOX'))
    parts.append(breadth_components(breadth.reindex(cal)))
    for tag in ('VIX', 'VXN'):
        parts.append(vix_components(tag, bars[tag]['close'].reindex(cal)))
    comp = pd.concat(parts, axis=1)
    down = [c for c in comp.columns if any(s in c for s in ('Min', 'Below', 'DN_', 'New', 'Down', 'Up10Pct', 'Dev_Above', 'ReverseThrust'))]
    comp = pd.concat([comp, lagged(comp, down, 5)], axis=1)
    comp = comp[comp.index >= START]
    return comp


def fwd_stats(c, d, h=250):
    n = len(c)
    if d + 5 >= n:
        return None
    seg = c[d:min(n, d + h + 1)]
    return {'max_gain': float(seg.max() / c[d] - 1), 'max_dd': float(seg.min() / c[d] - 1), 'days': int(len(seg) - 1)}


def main(out):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    bars, spx, breadth, live = load()
    comp = panel(bars, spx, breadth)
    close = spx.close.loc[comp.index]; cal = close.index; c = close.values; n = len(c)
    last = cal[-1]
    log('panel', comp.shape, 'last', last.date())
    keys, cid, day = engine.mine(comp, close, log=log)
    ev = engine.event_table(close, cid, day)
    names = list(comp.columns)
    tb = data.tbill()

    # Walk-forward signals and the in-sample library
    wf = engine.walk_forward(comp, close, cal, WF_START, log=log)
    live_lib = engine.select(ev, n + 1)
    is_fire = ev[ev.cid.isin(live_lib.index)].groupby('day').cid.nunique()
    T0 = cal.searchsorted(pd.Timestamp(f'{WF_START}-01-01'))
    rr = close.iloc[T0:]
    sh = lambda s: [int(d) - T0 for d in s.index if d >= T0]
    wf_r, wf_pos, wf_tr, wf_open = engine.simulate(rr, sh(wf), tb)
    is_r, is_pos, is_tr, _ = engine.simulate(rr, sh(is_fire), tb)
    bh_r = rr.pct_change().fillna(0)
    curves = pd.DataFrame({'wf': (1 + wf_r).cumprod(), 'is': (1 + is_r).cumprod(), 'bh': (1 + bh_r).cumprod()}).resample('ME').last()
    def row(name, r, pos, tr, note):
        s = engine.stats(r)
        return {'name': name, 'cagr': s['cagr'], 'maxdd': s['maxdd'], 'trades': len(tr), 'wins': int(sum(t[2] > 0 for t in tr)),
                'invested': float(pos.mean()) if pos is not None else 1.0, 'note': note}
    bt = [row('Walk-forward replica', wf_r, wf_pos, wf_tr, 'models chosen each 1 January from outcomes already known; the honest test'),
          row('In-sample replica', is_r, is_pos, is_tr, 'models chosen with all outcomes known, as MB Edge history is built'),
          row('S&P 500 buy and hold', bh_r, None, [], 'price index, no dividends (both strategies also exclude dividends)')]

    # Out-of-sample event study: walk-forward signal clusters vs any day in the same drawdown context
    ctx = engine.context_mask(close).values
    clusters = engine.events(np.isin(np.arange(n), wf.index.values), refractory=20)
    def fwd(days, h):
        d = np.array([x for x in days if x + h < n]); return c[d + h] / c[d] - 1 if len(d) else np.array([])
    base = [i for i in range(T0, n) if ctx[i]]
    study = []
    for h in (20, 60, 120, 250):
        a, b = fwd(clusters, h), fwd(base, h)
        study.append({'h': h, 'sig_n': int(len(a)), 'sig_med': float(np.median(a)), 'sig_hit': float((a > 0).mean()),
                      'base_n': int(len(b)), 'base_med': float(np.median(b)), 'base_hit': float((b > 0).mean())})

    # Today: state, extremes in effect, models firing (live library = everything known today)
    ath_i = int(np.argmax(c)); low60_i = n - 60 + int(np.argmin(c[-60:]))
    state = {'date': str(last.date()), 'spx': float(c[-1]), 'ath': float(c[ath_i]), 'ath_date': str(cal[ath_i].date()),
             'dd_ath': float(c[-1] / c[ath_i] - 1), 'rule_level': float(c[ath_i] * (1 - engine.STOP)),
             'low60': float(c[low60_i]), 'low60_date': str(cal[low60_i].date()), 'days_since_low': int(n - 1 - low60_i),
             'from_low': float(c[-1] / c[low60_i] - 1), 'in_context': bool(ctx[-1]),
             'replica': 'LONG' if wf_pos[-1] else 'OUT',
             'replica_stop': float(wf_open[3] * (1 - engine.STOP)) if wf_open else None,
             'replica_since': str(cal[T0 + (wf_open[0] if wf_open else (wf_tr[-1][1] if wf_tr else 0))].date()),
             'breadth_live_from': str(live.index.min().date()) if len(live) else None,
             'breadth_last': str(breadth.index.max().date())}
    rare = comp.mean()
    today_on = []
    for k in range(5):
        row_ = comp.iloc[n - 1 - k]
        for nm in row_[row_].index:
            if not any(t['name'] == nm for t in today_on):
                today_on.append({'name': nm, 'label': label(nm), 'days_ago': k, 'freq': float(rare[nm])})
    today_on = sorted([t for t in today_on if t['freq'] < 0.03], key=lambda t: (t['days_ago'], t['freq']))[:40]

    recent = []
    lo = n - 30
    fl = ev[ev.cid.isin(live_lib.index) & (ev.day >= lo)]
    wfl = wf[wf.index >= lo]
    for d in sorted(set(fl.day) | set(wfl.index)):
        ids = fl[fl.day == d].cid.unique()
        models = []
        for i in ids[:6]:
            prec = ev[(ev.cid == i) & (ev.day < d)].day.tolist()
            models.append({'parts': [label(names[x]) for x in keys[i]],
                           'precedents': [{'date': str(cal[p].date()), **(fwd_stats(c, p) or {}), 'R': float(ev[(ev.cid == i) & (ev.day == p)].R.iloc[0])} for p in prec]})
        recent.append({'date': str(cal[d].date()), 'live_models': int(len(ids)), 'wf_models': int(wf.get(d, 0)), 'examples': models})

    # Signal history (walk-forward) since 2000 with outcome, for the chart markers
    hist = [{'date': str(cal[d].date()), 'models': int(wf[d]), **(fwd_stats(c, d) or {})} for d in wf.index if cal[d].year >= 2000]
    trades = [{'buy': str(rr.index[a].date()), 'sell': str(rr.index[b].date()), 'ret': float(r)} for a, b, r in wf_tr]
    if wf_open:
        trades.append({'buy': str(rr.index[wf_open[0]].date()), 'sell': None, 'ret': float(wf_open[2])})
    px = close[close.index >= '2018-01-01']
    doc = {
        'generated': dt.datetime.now(SGT).strftime('%Y-%m-%d %H:%M SGT'),
        'state': state, 'today': today_on, 'recent': recent, 'history': hist, 'trades': trades[-40:],
        'backtest': bt, 'study': study,
        'thrust': thrust.study(bars['SP500'].close),
        'curves': {'d': [str(x.date()) for x in curves.index], 'wf': curves.wf.round(4).tolist(),
                   'is': curves['is'].round(4).tolist(), 'bh': curves.bh.round(4).tolist()},
        'price': {'d': [str(x.date()) for x in px.index], 'c': px.round(2).tolist()},
        'library': {'components': len(names), 'combos': len(keys), 'live_models': int(len(live_lib)),
                    'wf_start': WF_START, 'data_start': START},
    }
    (out / 'mb.json').write_text(json.dumps(doc, separators=(',', ':')))
    live.rename_axis('date').reset_index().to_csv(out / 'breadth_live.csv', index=False, date_format='%Y-%m-%d')
    log('wrote', out / 'mb.json', 'replica', state['replica'], 'live models', len(live_lib))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default='out')
    main(ap.parse_args().out)
