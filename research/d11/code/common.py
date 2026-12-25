"""D11 descriptive conditioning, adapted from D09 common.py at a8454d2.
Run from research/d11 after sources.py.

C12 fx.state for positive prices. C12 metrics.condition and neighbours.ranked rules,
adapted to quoted orientation, requested fields, signed changes and arbitrary outcomes.
"""
import sys
from collections import defaultdict
from textwrap import wrap

import matplotlib.pyplot as plt

import numpy as np
import pandas as pd

from sources import END, OUTPUT, C12 as SRC, WORK, CODE, CHARTS

sys.path.insert(0, str(SRC.resolve()))
import fx  # git-pinned C12

GROUPS = (('w', 'm', 'zw', 'zm'), ('ma50', 'ma200'), ('y5', 'y21'),
          ('net', 'pctile', 'change'), ('rv', 'dxy5'))
FEATURES = sum(GROUPS, ())[:-1]
LIMIT = dict(rv=1, pctile=50)


def price(asset):
    x = pd.read_csv(OUTPUT / f'{asset}.csv', parse_dates=['date'], index_col='date').value
    x.name = asset
    return x


def _check(x):
    assert isinstance(x.index, pd.DatetimeIndex) and x.index.tz is None
    assert x.index.equals(x.index.normalize()) and x.index.max() <= END
    assert x.index.is_monotonic_increasing and x.index.is_unique and np.isfinite(x).all()


def _rates(y):
    _check(y)
    dates = y.index.to_series()
    z = pd.DataFrame({'ydate': dates})
    for n, maximum in [(5, 12), (21, 40)]:
        gap = (dates - dates.shift(n)).dt.days
        z[f'y{n}'] = (100 * y.diff(n)).round(9).where(gap <= maximum)
    return z


def _asof(x, dates, bound, maxlag=None):
    result = x.reindex(pd.DatetimeIndex(bound), method='ffill',
                       tolerance=None if maxlag is None else pd.Timedelta(days=maxlag))
    result.index = dates
    return result


def _signed(x, scale):
    z = pd.DataFrame({'level': x})
    for n, label in [(5, 'w'), (21, 'm')]:
        r = (x.diff(n) * scale).round(9)
        past = r.shift().rolling(252)
        z[label] = r
        z['z' + label] = (r - past.mean()) / past.std().replace(0, np.nan)
    for n in [50, 200]:
        ma = x.rolling(n).mean()
        z[f'ma{n}'] = (x > ma).astype(float).where(ma.notna())
    vol = (scale * x.diff()).rolling(20).std() * np.sqrt(252)
    z['rv'] = vol / vol.shift().rolling(252).median().replace(0, np.nan)
    return z


def states(asset, px=None, y2=None, kind='price', local=None):
    """Each row is fully backward-looking at that observed mark, never on an event calendar.

    local=True moves US control cutoffs back one calendar day. A provided domestic
    yield series is through its own local date. A boolean vector can flag early cuts.
    """
    x = price(asset) if px is None else px
    _check(x)
    if kind == 'price':
        assert (x > 0).all()
        keys = {'fx_pre': 'level', 'fx_5d_pct': 'w', 'fx_21d_pct': 'm',
                'z_5d': 'zw', 'z_21d': 'zm', 'above_50': 'ma50',
                'above_200': 'ma200', 'rv_ratio': 'rv'}
        z = fx.state(x)[list(keys)].rename(columns=keys)
    elif kind in ('yield', 'spread'):
        z = _signed(x, 100 if kind == 'yield' else 1)
    else:
        raise ValueError(kind)
    dates = x.index
    z.insert(0, 'pre', dates)
    if local is None:
        # Local closes, US futures settlements and H.10 noon fixes are before the US controls.
        local = asset in {'USDINR', 'USDIDR', 'KOSPI', 'TAIEX', 'Brent', 'DXY', 'CSI300',
                          'HG', 'ZN', 'WTI', 'HO', 'HSCEI', 'USDMYR', 'USDKRW', 'USDSGD'}
        if asset == 'USDTWD':
            local = dates < pd.Timestamp('2026-12-01')
    us_cut = dates - pd.to_timedelta(np.asarray(local, dtype=int), unit='D')
    if y2 is None:
        rates, bound = price('US2Y'), us_cut
    else:
        rates, bound = y2, dates
    r = _asof(_rates(rates), dates, bound, maxlag=5)
    z = z.join(r)
    dxy = price('DXY')
    # Do not double-weight DXY's own 5d move in the distance.
    # The DXY bar can be incomplete at a US cash equity close or CMT mark.
    dxy_cut = (dates - pd.Timedelta(days=1)
               if asset in {'US2Y', 'US5Y', 'US10Y', 'USBE10', 'NDX', 'SOX', 'SPX'} else us_cut)
    z['dxy5'] = (np.nan if asset == 'DXY' else
                 _asof((dxy / dxy.shift(5) - 1) * 100, dates, dxy_cut, maxlag=5))
    pos = pd.read_csv(OUTPUT / 'positions.csv', parse_dates=['report', 'released'])
    pos = pos.loc[pos.asset.eq(asset), ['released', 'report', 'net', 'pctile', 'change']]
    pos = pos.set_index('released', drop=False)
    # 15:30 ET TFF is too late for the CMT mark. Some contracts have intermittent gaps.
    pos_cut = us_cut - pd.Timedelta(days=int(asset in {'US2Y', 'US5Y', 'US10Y', 'USBE10'}))
    public = _asof(pos, dates, pos_cut, maxlag=10 if asset=="USDCNH" else None)
    if asset == 'USDCNH':
        # A weekly change is valid only between adjacent reports in the same run.
        public.loc[public.report.eq(pd.Timestamp('2024-04-23')), 'change'] = np.nan
    z = z.join(public)
    z['w_start'] = dates.to_series(index=dates).shift(5)
    z['m_start'] = dates.to_series(index=dates).shift(21)
    z['mean50'] = x.rolling(50).mean()
    z['mean200'] = x.rolling(200).mean()
    # Do not compress missing FX observations into a shorter lookback.
    missing = OUTPUT / f'{asset}_blank.csv'
    if asset in {'USDCNH','EURUSD','EURCHF','AUDUSD','USDTHB','USDJPY','HG','ZN'} and missing.exists():
        holes = pd.DatetimeIndex(pd.read_csv(missing,parse_dates=['date']).date).difference(dates)
        if asset in {'HG','ZN'}:
            # Distinguish US cash-market holidays from missing settlements.
            holes = holes.intersection(price('SPX').index)
        if len(holes):
            grid = dates.union(holes)
            for n,cols in [(6,['w','w_start']), (22,['m','m_start']), (50,['ma50','mean50']),
                           (200,['ma200','mean200']), (258,['zw']), (274,['zm']), (273,['rv'])]:
                bad = pd.Series(grid.isin(holes),index=grid).rolling(n,min_periods=1).max()
                z.loc[bad.reindex(dates).eq(1),cols] = np.nan
    assert (z.ydate.isna() | z.ydate.le(bound)).all()
    assert (z.released.isna() | z.released.le(pos_cut)).all()
    return z


def split(df, outcomes):
    """Retain empty buckets, flats and both sides of each C12 contrast."""
    records = []
    for feature in FEATURES:
        x = pd.to_numeric(df[feature], errors='raise').astype(float)
        t = LIMIT.get(feature, 0)
        buckets = {'>': x > t, '<=': x <= t}
        if feature in ('w', 'm'):
            buckets.update({'<': x < 0, '=': x == 0})
        if feature in ('zw', 'zm'):
            buckets.update({'<-1': x < -1, '-1..+1': x.between(-1, 1), '>+1': x > 1})
        for outcome in outcomes:
            y = pd.to_numeric(df[outcome], errors='raise').astype(float)
            for key, mask in buckets.items():
                values = y[mask & np.isfinite(x) & np.isfinite(y)]
                records.append(dict(outcome=outcome, feature=feature, bucket=key, n=len(values),
                                    mean=values.mean(), median=values.median(),
                                    up=(values > 0).sum(), down=(values < 0).sum(),
                                    flat=(values == 0).sum()))
    return pd.DataFrame(records)


def nearest(df, target, outcomes, k=5, own_2y=False):
    """C12 block RMS distance. The caller restricts to comparable past events.

    Equal block weights. Omit unavailable target fields and constants. A missing
    candidate field costs one squared standardized unit. Outcomes filter only.
    """
    x = df.copy()
    fields = pd.Series(0, index=x.index)
    blocks = pd.Series(0, index=x.index)
    possible, losses = 0, []
    for names in GROUPS:
        if own_2y and names == ('y5', 'y21'):
            # A 2y yield event already uses the same bp changes in w and m.
            continue
        parts = {}
        for key in names:
            if key not in x or pd.isna(target.get(key)):
                continue
            values = x[key].astype(float)
            sd = values.std()
            if np.isfinite(sd) and sd > 1e-10:
                parts[key] = ((values - float(target[key])) / sd)**2
        if parts:
            loss = pd.DataFrame(parts)
            blocks += loss.notna().any(axis=1).astype(int)
            fields += loss.count(axis=1)
            possible += len(parts)
            losses.append(loss.fillna(1.).mean(axis=1))
    x['blocks'], x['matched'], x['possible'] = blocks, fields, possible
    x['distance'] = pd.DataFrame(dict(enumerate(losses)), index=x.index).mean(axis=1).pow(.5)
    valid = np.isfinite(x[outcomes].astype(float)).all(axis=1) & blocks.ge(3)
    valid &= pd.to_datetime(x.pre).lt(pd.Timestamp(target.pre))
    return x.loc[valid].sort_values(['distance', 'pre'], ascending=[True, False],
                                    kind='stable').head(k)


def fmt(x, digits=2, signed=True):
    if pd.isna(x) or not np.isfinite(x):
        return '—'
    value = 0. if round(float(x), digits) == 0 else float(x)
    return (f"{value:+.{digits}f}" if signed and value else f"{value:.{digits}f}").replace('-', '−')


def table(headers, rows):
    """A small GFM table without a tabulate dependency."""
    def row(values):
        values = list(values)
        assert len(values) == len(headers), (headers, values)
        text = [str(v).replace('|', r'\|').replace('\n', '<br>') for v in values]
        return '| ' + ' | '.join(text) + ' |'
    return '\n'.join([row(headers), row(['---'] + ['---:'] * (len(headers)-1)),
                      *(row(r) for r in rows)])


NAVY, TEAL, BRICK, INK, GREY = '#18314b', '#086f6b', '#b34b32', '#243f55', '#52697b'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9.5, 'text.color': NAVY,
                     'axes.labelcolor': INK, 'axes.edgecolor': '#ccd8db',
                     'xtick.color': INK, 'ytick.color': INK,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.spines.left': False, 'axes.axisbelow': True, 'axes.titleweight': 'bold',
                     'xtick.major.size': 0, 'ytick.major.size': 0, 'legend.frameon': False,
                     'grid.color': '#dfe7ea', 'grid.linewidth': .65, 'axes.titlelocation': 'left'})


def chart(title, subtitle, height=4.0):
    fig, ax = plt.subplots(figsize=(9.6, height))
    fig.subplots_adjust(left=.11, right=.973, bottom=.76 / height, top=1 - .86 / height)
    fig.text(.037, 1 - .15 / height, title, va='top', fontsize=14, weight='bold')
    fig.text(.037, 1 - .49 / height, subtitle, va='top', fontsize=9.5, color=GREY)
    ax.grid(axis='y')
    return fig, ax


def finish(fig, topic, footer):
    height = fig.get_figheight()
    fig.text(.037, .12 / height, '\n'.join(wrap(footer, width=140)), va='bottom', fontsize=8, color=GREY)
    fig.savefig(CHARTS / f't{str(topic).zfill(2)}.png', dpi=165, bbox_inches='tight',
                pad_inches=.15, facecolor='white', metadata={'Software': 'D11'})
    plt.close(fig)


_RUN = defaultdict(list)


def record(topic, asset, df, target, outcomes, window, label=None, k=5, *, base, required=None):
    """Register only observed history. A target is a snapshot, never an extra outcome."""
    topic = str(topic).zfill(2)
    keys = [str(k) for k in outcomes]
    assert len(keys) and len(set(keys)) == len(keys)
    assert k == 5
    assert pd.Timestamp(target['pre']) <= END
    d = df.reset_index(drop=True).copy()
    assert set(FEATURES).union({'pre', 'dxy5'}, keys).issubset(d), d.columns
    assert pd.to_datetime(d.pre).dropna().le(END).all()
    name = label or asset
    assert not any(r['label'] == name for r in _RUN[topic]), (topic, name)
    summary = split(d, keys)
    # The comparison is the full set of eligible dates, inclusive of events.
    # Keep the same units, pairing and horizon censoring as the event column.
    benchmark = []
    for key in keys:
        v = pd.to_numeric(base[key], errors='raise').dropna().astype(float)
        assert np.isfinite(v).all()
        benchmark.append(dict(outcome=key, base_n=len(v), base_median=v.median(),
                              base_up=int((v > 0).sum()), base_down=int((v < 0).sum()),
                              base_flat=int((v == 0).sum())))
    summary = summary.merge(pd.DataFrame(benchmark), on='outcome', validate='many_to_one')
    # Also compare like with like, e.g. every low-VIX start *after a down week*.
    peers=split(base,keys).drop(columns='mean').rename(columns={
        k:'peer_'+k for k in ['n','median','up','down','flat']})
    summary=summary.merge(peers,on=['outcome','feature','bucket'],validate='one_to_one')
    assert summary.peer_n.le(summary.base_n).all()
    endpoints = keys if required is None else required
    assert endpoints and set(endpoints).issubset(keys)
    ranking = nearest(d, target, endpoints, k=k, own_2y=asset in {'US2Y','JP2Y','JGB2'})
    _RUN[topic].append(dict(label=name, asset=asset, window=window, outcomes=keys,
                            target=target, rows=d, summary=summary, ranking=ranking, requested=k))
    return ranking


def _date(x):
    return '—' if pd.isna(x) else str(x)[:10]


def _pair(row, a, b, digits=2):
    return ' / '.join(fmt(row.get(c), digits) for c in (a, b))


def _state(row):
    ma = ''.join('–' if pd.isna(row[c]) else 'A' if row[c] else 'B' for c in ('ma50', 'ma200'))
    return [_date(row.pre), _pair(row, 'w', 'm'), ma, _pair(row, 'y5', 'y21', 1),
            fmt(row.rv, 2, False), fmt(row.net / 1000, 1), fmt(row.pctile, 1, False)]


def _render_splits(s, outcomes):
    """Side-by-side conditional medians and the exact denominator for every outcome."""
    cells = s.set_index(['feature', 'bucket', 'outcome'])
    def show(feature, bucket):
        value = [cells.loc[(feature, bucket, h)] for h in outcomes]
        def line(prefix):
            ns = [int(v[prefix+'n']) for v in value]
            figures = [fmt(v[prefix+'median']) for v in value]
            if len(set(ns)) == 1:
                return ' / '.join(figures) + f' ({ns[0]})'
            return ' / '.join(f'{m} ({n})' for m,n in zip(figures,ns))
        selected, comparison = line(''), line('peer_')
        return selected if selected==comparison else selected+'<br>All '+comparison
    # One adjacent base column shared across all rows in the table.
    base = s.drop_duplicates('outcome').set_index('outcome').loc[outcomes]
    ordinary = ' / '.join(f"{fmt(v.base_median)} ({int(v.base_n)})" for v in base.itertuples())
    tracker = [['**All comparable dates**', ordinary, '', '']]
    for f, name in [('w', '5-session move'), ('m', '21-session move')]:
        tracker.append([name] + [show(f, k) for k in ('>', '<', '=')])
    tracker.append(['**Size**', '**z < −1**', '**−1 to +1**', '**z > +1**'])
    for f, name in [('zw', '5-session z'), ('zm', '21-session z')]:
        tracker.append([name] + [show(f, k) for k in ('<-1', '-1..+1', '>+1')])
    tracker.append(['**State**', '**Above**', '**At or below**', '**Cut**'])
    for f, name, cut in [('ma50', '50-session mean', 'Mean'), ('ma200', '200-session mean', 'Mean'),
                         ('y5', '2y over 5 marks', '0 bp'), ('y21', '2y over 21 marks', '0 bp'),
                         ('rv', '20-day RV', '1×'), ('net', 'Futures net', '0'),
                         ('pctile', 'Net percentile', '50th'), ('change', 'Weekly net change', '0')]:
        tracker.append([name, show(f, '>'), show(f, '<='), cut])
    return table(['Prior state', 'Rose', 'Fell', 'Flat'], tracker)


def report_states(topic, title):
    group = _RUN[topic]
    if not group:
        return
    stem = 't' + topic
    blocks = [f'# {topic} · {title}', '[Scan](../stands_out.md) · [Conventions and sources](README.md) · '
              f'[Event ledger]({stem}_events.csv) · [All splits]({stem}_splits.csv) · '
              f'[Nearest observations]({stem}_nearest.csv) · [Reference states]({stem}_targets.csv)',
              'Cells give **median outcomes in the printed order (n)**. A shared n applies to every '
              'horizon in that cell. **All** below a result uses the same prior state on all comparable '
              'dates. Identical printed values and counts appear once. The top row ignores prior state. '
              'Unavailable controls enter neither side. A/B means above / at or below '
              'the 50- then 200-session mean. Net k is the named futures contract in thousands. '
              'Energy and copper use managed money. Other available nets are leveraged funds. '
              'The 2y columns are bp. The RV ratio uses the preceding 252 daily estimates. '
              'The reference is the last available setup for comparison. Each row below it is an earlier '
              'event with the required endpoints, ranked using only the prior state.']
    cols = ['Pre close', '5 / 21', 'MA', '2y 5 / 21', 'RV×', 'Net k', 'Rank %']
    output = defaultdict(list)
    for item in group:
        s = item['label']
        asset = item['asset']
        target = item['target']
        paths = item['ranking']
        fields = item['outcomes']
        order = ' / '.join(fields)
        blocks.extend([f'## {s}', item['window'], f'**{order}**',
                       _render_splits(item['summary'], fields)])
        rows = [['Ref', *_state(target), '—', '—', '—']]
        for i, (_, r) in enumerate(paths.iterrows(), 1):
            event = _date(r.get('event', r.pre))
            context = r.get('context', '')
            if pd.notna(context) and str(context):
                event += ' · ' + str(context)
            rows.append([i, *_state(r), fmt(r.distance, 2, False), event,
                         ' / '.join(fmt(r[h]) for h in fields)])
        blocks.append(f'**Closest prior setups (n={len(paths)})**')
        blocks.append(table(['#', *cols, 'Distance', 'Event', order], rows))
        if len(paths) < 5:
            blocks.append('Fewer than five eligible comparisons. See the ledger for all observations.')
        for name, frame in [('events', item['rows']), ('splits', item['summary']),
                            ('nearest', paths), ('targets', pd.DataFrame([target]))]:
            frame = frame.copy()
            if name == 'targets':
                frame['requested_neighbours'] = item['requested']
            frame['asset'] = asset
            frame['sample'] = s
            # One full definition per sample in targets, also beside the closest paths.
            # Other CSV ledgers join on sample rather than repeating this paragraph.
            if name in ('targets','nearest'):
                frame['window'] = item['window']
            frame = frame[['sample', 'asset'] + [k for k in frame if k not in ('sample','asset')]]
            output[name].append(frame)
    for name, frames in output.items():
        pd.concat(frames, ignore_index=True).to_csv(CODE / f'{stem}_{name}.csv', index=False,
                                                   float_format='%.10g', date_format='%Y-%m-%d')
    (CODE / f'{stem}_states.md').write_text('\n\n'.join(blocks) + '\n')
