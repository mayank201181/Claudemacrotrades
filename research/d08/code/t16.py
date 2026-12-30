"""Round-number US 10y CMT crossings. Run from research/d08 after the common markets build."""
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CODE, END, WORK, verify


TOPIC = '16'
TITLE = 'US 10y at 5% · resistance or a pause'
LEVELS = [400, 450, 500, 550]  # observed CMT units are integer bp
HORIZONS = [5, 12, 20, 60]
START = '1990-01-01'
LIVE = pd.Timestamp('2026-12-21')


def sources(y):
    """Only schedule and methodology pages. Price and CFTC receipts are in market_sources.csv."""
    home = WORK / 't16'
    home.mkdir(parents=True, exist_ok=True)
    notes = {}
    for r in pd.read_csv(CODE / 't16_sources.csv').itertuples():
        assert Path(r.file).name == r.file
        host = urlsplit(r.url)
        assert host.scheme == 'https' and host.hostname in {'www.federalreserve.gov', 'home.treasury.gov'}
        path = home / r.file
        if not path.exists():
            resp = requests.get(r.url, timeout=45, allow_redirects=False,
                                headers={'User-Agent': 'D08-public-research/1.0'})
            assert resp.status_code == 200
            path.write_bytes(resp.content)
        if sha256(path.read_bytes()).hexdigest() != r.sha256:
            print(f"{r.file} updated. Checking dated clock conventions.")
        soup = BeautifulSoup(path.read_bytes(), 'html.parser')
        notes[r.file] = ' '.join(soup.get_text(' ', strip=True).split())
    assert 'Monday through Friday at 4:15pm' in notes['h15.html']
    assert 'not posted on holidays' in notes['h15.html']
    assert 'at or near 3:30 PM' in notes['tsy.html'] and 'indicative' in notes['tsy.html']
    assert '10-year maturity' in notes['treasury_current.html']
    assert 'Christmas Day December 25' in notes['k8.html'] and "New Year's Day January 1" in notes['k8.html']
    # K.8 normal weekdays minus Christmas and New Year. An unscheduled closure could shorten this.
    horizon = pd.bdate_range('2026-12-22', '2027-01-08').difference(pd.to_datetime(['2026-12-25', '2027-01-01']))
    same = []
    for yr in range(1990, 2026):
        if pd.Timestamp(yr, 12, 24).weekday() == 3:
            x = y.loc[f'{yr}-12-22':f'{yr+1}-01-08']
            assert x.index.strftime('%m-%d').equals(horizon.strftime('%m-%d'))
            same.append(yr)
    assert same == [1992, 1998, 2009, 2015, 2020] and len(horizon) == 12
    return horizon


def save(name, frame):
    frame.to_csv(CODE / f't16_{name}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def returns(x, rate=False):
    """Asset-specific session counts. Keep exits fixed when moving the start to +1."""
    out = pd.DataFrame(index=x.index)
    dates = x.index.to_series()
    move = (lambda a, b: ((b-a)*100).round(7)) if rate else (lambda a, b: (b/a-1)*100)
    out['pre'] = dates.shift()
    out['entry'] = dates
    out['D'] = x
    out['delay'] = dates.shift(-1)
    out['D1'] = x.shift(-1)
    for h in HORIZONS:
        close = x.shift(-h)
        out[f'exit{h}'] = dates.shift(-h)
        out[f'mark{h}'] = close
        out[f'D{h}'] = move(x, close)
        out[f'late{h}'] = move(out.D1, close)
        out[f'common{h}'] = out[f'D{h}']  # replaced for SPX
        v = close.rolling(h)
        out[f'low{h}'] = move(x, v.min())
        out[f'high{h}'] = move(x, v.max())
    return out


def barriers(y):
    # Published to 1bp. Distinguish prints exactly on a level from strict overshoots.
    bp = (y*100).round().astype(int)
    np.testing.assert_allclose(y*100, bp, atol=1e-8, rtol=0)
    n = pd.Series(np.arange(len(y)), index=y.index)
    d = y.index.to_series()
    frames = []
    for level in LEVELS:
        over = bp >= level
        hits = over & ~over.shift(fill_value=True) & d.ge(START)
        pre = n.where(over).ffill().shift()
        q = pd.DataFrame(dict(threshold=level/100, ix=n, below=n-pre-1, overshoot=bp-level))[hits]
        q['last_at_or_over'] = d.where(over).ffill().shift().loc[hits]
        q['below'] = q.below.astype(int)
        q['fresh'] = q.below.ge(20)
        assert q.below.ge(1).all()
        assert not q.last_at_or_over.isna().any()
        # Count only complete windows. "Touched back below" and "ended below" are independent labels.
        for h in HORIZONS:
            pred = bp.shift(-h)
            dip = pred.rolling(h).min()
            q[f'dip{h}'] = dip.lt(level).astype(float).where(dip.notna())
            q[f'back{h}'] = pred.lt(level).astype(float).where(pred.notna())
            assert q[f'back{h}'].dropna().le(q[f'dip{h}'].dropna()).all()
        frames.append(q)
    z = pd.concat(frames).sort_index()
    assert len(z) == 134 and z.index.is_unique and z.index[-1] == LIVE
    assert z.groupby('threshold').size().tolist() == [47, 45, 27, 15]
    assert z.iloc[-1].threshold == 5 and z.iloc[-1].below == 8
    return z


def frames(y, sp):
    levels = barriers(y)
    ypre = states('US10Y', kind='yield').shift()
    spre = states('SPX').shift()
    yr = returns(y, True)
    sr = returns(sp)
    assert levels.index.isin(sp.index).all()
    for h in HORIZONS:
        exits = pd.DatetimeIndex(yr[f'exit{h}'])
        point = pd.Series(sp.reindex(exits).to_numpy(), index=yr.index)
        sr[f'common{h}'] = (point/sp-1)*100
    # Pre-state through the actual prior close of each series. Trend is always the 10y trend.
    strict = ypre.level.lt(ypre.mean50.round(9)) & ypre.level.gt(ypre.mean200.round(9))
    reclaim = y.gt(y.rolling(50).mean().round(9))
    levels['between'] = strict
    levels['reclaim'] = strict & reclaim
    levels['event'] = levels.index
    levels['context'] = levels.apply(
        lambda r: f"{r.threshold:g}% · {int(r.below)} prior below", axis=1)
    levels['prior_10y'] = ypre.level
    pair = []
    for hist, paths in [(ypre, yr), (spre, sr)]:
        t = levels.join(hist).join(paths.drop(columns='pre'))
        assert t.pre.equals(paths.loc[t.index, 'pre']) and t.pre.lt(t.event).all()
        assert t.level.notna().all() and t.ma200.notna().all()
        pair.append(t)
    rates, stocks = pair
    assert rates.loc[LIVE, 'pre'] == stocks.loc[LIVE, 'pre'] == pd.Timestamp('2026-12-18')
    assert rates.loc[LIVE, 'between'] and rates.loc[LIVE, 'reclaim']
    assert (rates.loc[LIVE, ['w', 'm', 'y5']].values == [10., -9., 7.]).all()
    assert rates.loc[LIVE, 'released'] == pd.Timestamp('2026-12-16')
    assert stocks.loc[LIVE, 'released'] == pd.Timestamp('2026-12-18')
    assert rates.loc[LIVE, 'last_at_or_over'] == pd.Timestamp('2026-12-08')
    assert rates[rates.between].below.max() < 20
    # Other rising days from the same initial trend. ±25 bp outside the outer levels.
    univ = strict & ypre.level.between(3.75, 5.75) & (y.index >= START)
    base = yr[univ & y.diff().gt(0) & ~y.index.isin(levels.index)].copy()
    base['event'] = base.index
    base['prior_10y'] = ypre.level
    base['mean50'] = ypre.mean50
    base['mean200'] = ypre.mean200
    base['reclaim'] = reclaim
    assert base.index.intersection(rates.index).empty
    return rates, stocks, base


def spaced(df, span):
    """Keep the first signal then skip until its exit, irrespective of outcome."""
    chosen = []
    earliest = -1
    for idx, j in df.ix.items():
        if j >= earliest:
            chosen.append(idx)
            earliest = j + span
    return df.loc[chosen]


def groups(q):
    nearest = q[q.threshold == 5]
    mixture = q[q.between]
    out = {}
    for k in (4, 4.5, 5, 5.5):
        x = q[q.threshold == k]
        out[f'{k:g}%'] = x
        out[f'{k:g}% fresh'] = x[x.fresh]
        out[f'{k:g}% recross'] = x[~x.fresh]
        out[f'{k:g}% between'] = x[x.between]
    for days in (5, 10, 21, 60):
        out[f'5% after at least {days} below'] = nearest[nearest.below >= days]
    out.update({
        '5% after 5 to 19 below': nearest[nearest.below.between(5, 19)],
        '5% exact': nearest[nearest.overshoot == 0],
        '5% overshoot': nearest[nearest.overshoot > 0],
        '5% recross, other trend': nearest[~nearest.fresh & ~nearest.between],
        'Between': mixture,
        'Between ex 4.5%': mixture[mixture.threshold != 4.5],
        'Other trends': q[~q.between],
        'Other trends on recross': q[~q.between & ~q.fresh],
        'Between + 50d reclaim': mixture[mixture.reclaim],
        'Between without reclaim': mixture[~mixture.reclaim],
    })
    for span in (12, 20, 60):
        out[f'Between spaced {span}'] = spaced(mixture, span)
        out[f'Between + 50d reclaim spaced {span}'] = spaced(mixture[mixture.reclaim], span)
        out[f'5% spaced {span}'] = spaced(nearest, span)
        for col, x in [('kept', mixture), ('reclaim_kept', mixture[mixture.reclaim])]:
            q[f'{col}{span}'] = q.index.isin(spaced(x, span).index)
    return {k: q.loc[v.index] for k, v in out.items()}


def summarise(samples, controls):
    def med(s):
        return s.median() if s.count() else np.nan
    rows = []
    summaries = dict(samples)
    summaries.update({'Other rises': controls, 'Other rises + 50d reclaim': controls[controls.reclaim]})
    for name, x in summaries.items():
        for h in HORIZONS:
            v = x[f'D{h}'].dropna()
            late = x[f'late{h}'].dropna()
            line = dict(group=name, h=h, n=len(v), median=med(v), down=(v < 0).sum(),
                        up=(v > 0).sum(), flat=(v == 0).sum(), q25=v.quantile(.25), q75=v.quantile(.75),
                        delayed_n=len(late), delayed_median=med(late), delayed_down=(late < 0).sum(),
                        median_min=med(x[f'low{h}']), worst_low=x[f'low{h}'].min(),
                        median_max=med(x[f'high{h}']), worst_high=x[f'high{h}'].max())
            if f'dip{h}' in x:
                line.update(dip=int(x[f'dip{h}'].sum()), below_end=int(x[f'back{h}'].sum()))
            rows.append(line)
    return pd.DataFrame(rows)


def conditioning(asset, q, samples):
    unit = '10y changes in bp' if asset == 'US10Y' else 'SPX price changes in %'
    main = ['4%', '4.5%', '5%', '5.5%', '5% fresh', '5% recross', 'Between']
    for tag in main + ['Between + 50d reclaim', '5% recross · 12 marks']:
        short = '12 marks' in tag
        alias = '5% recross' if short else tag
        frame = samples[alias]
        histories = frame[frame.index < END]
        outcomes = ['D12'] if short else ['D12', 'D20', 'D60']
        if tag == 'Between + 50d reclaim':
            outcomes = ['D12', 'D20']
        notes = {
            '5% fresh': 'At least 20 prior Treasury marks below 5%.',
            '5% recross': 'One to 19 prior Treasury marks below 5%.',
            'Between': 'All four thresholds. The prior 10y was below its 50-day mean and above its 200-day mean.',
            'Between + 50d reclaim': 'Same prior 10y trend plus the 10y close on D strictly above its 50-day mean.',
        }.get(alias, 'Threshold given above.')
        clock = ('1990–21 Dec 2026. D is the first 10y close at or above the level from strictly below. '
                 f'{notes} {unit} from D close to the indicated number of later marks for that asset. '
                 'Controls end at its prior close. Reference is the 18 Dec state before the live 5% crossing.')
        if short:
            clock += ' Short horizon so the late 2026 comparisons remain eligible.'
        target = q.loc[END]
        record(TOPIC, asset, histories, target, outcomes, clock, label=f'{asset} · {tag}')


def exports(r, s, other):
    fields = ['pre', 'level', 'D', 'delay', 'D1', 'w', 'm', 'mean50', 'mean200', 'rv', 'y5',
              'y21', 'report', 'released', 'pctile']
    for h in HORIZONS:
        fields.extend([f'{f}{h}' for f in ['exit', 'mark', 'D', 'low', 'high', 'late']])
    extra = ['threshold', 'below', 'last_at_or_over', 'overshoot', 'fresh', 'between', 'reclaim']
    for h in HORIZONS:
        extra.extend([f'dip{h}', f'back{h}'])
    for h in [12, 20, 60]:
        extra.extend([f'kept{h}', f'reclaim_kept{h}'])
    aligned = [f'common{h}' for h in HORIZONS]
    z = pd.concat([r[extra], r[fields].add_prefix('y_'), s[fields+aligned].add_prefix('sp_')], axis=1)
    z.index.name = 'event'
    save('crossings', z.reset_index())
    save('other_rises', other.drop(columns=['common'+str(h) for h in HORIZONS]))


def plot(g):
    fig, left = chart('A move back below 5% often reversed by the 20th close',
                      'First 10y close at or above each level from below (D)  ·  D to 20 Treasury marks later  ·  Jan 1990–21 Dec 2026',
                      height=5.05)
    left.set_position([.08, .19, .365, .523])
    right = fig.add_axes([.567, .19, .396, .523])
    keys = ['4%', '4.5%', '5%', '5.5%']
    both = [left, right]
    for ax in both:
        ax.set_ylim(-.52, 3.55)
        ax.set_yticks([3, 2, 1, 0])
        ax.grid(axis='y', visible=False)
        ax.grid(axis='x')
        ax.tick_params(axis='both', labelsize=9)
    left.set_title('All crossings', fontsize=11.5, y=1.15, pad=0)
    left.text(0, 1.054, 'Below at least once', transform=left.transAxes, fontsize=9, color=GREY)
    left.text(.53, 1.054, 'Below at +20', transform=left.transAxes, fontsize=9, color=TEAL, weight='bold')
    left.set_xlim(0, 1)
    left.set_xticks([0, .25, .5, .75, 1], ['0', '25%', '50%', '75%', '100%'])
    left.set_yticklabels(keys)
    right.set_title('10y change in the current trend state', y=1.15, pad=0, fontsize=11.5)
    right.text(0, 1.054, 'D−1 below its 50-day mean and above its 200-day mean',
               transform=right.transAxes, fontsize=8.7, color=GREY)
    right.axvline(0, color=GREY, lw=.9)
    right.set_xlim(-70, 44)
    right.set_xticks([-60, -40, -20, 0, 20, 40], ['−60', '−40', '−20', '0', '+20', '+40'])
    right.set_xlabel('Basis points', labelpad=3, fontsize=9)
    labels = []
    for y0, key in enumerate(reversed(keys)):
        q = g[key].dropna(subset=['D20'])
        n = len(q)
        for offset, field, color, ink in [(+.16, 'dip20', '#cddce5', NAVY), (-.16, 'back20', TEAL, 'white')]:
            count = int(q[field].sum())
            left.barh(y0+offset, count/n, height=.26, color=color)
            left.text(.028, y0+offset, f'{count}/{n}', va='center', ha='left',
                      fontsize=9, weight='bold', color=ink)
        pts = q.loc[q.between, 'D20'].sort_values().values
        labels.append(f'{key} ({len(pts)})')
        if not len(pts):
            right.text(-36, y0, 'No matches', va='center', color=GREY, fontsize=9)
            continue
        ys = []
        for i, v in enumerate(pts):
            for offset in (0, .16, -.16, .32, -.32):
                if all(abs(a-v) >= 4.0 or abs(b-offset) >= .14 for a, b in zip(pts[:i], ys)):
                    ys.append(offset)
                    break
        assert len(ys) == len(pts)
        right.scatter(pts, np.array(ys)+y0, s=41, c=[TEAL if v < 0 else BRICK for v in pts],
                      zorder=3, edgecolors='white', linewidths=.65)
        right.text(43, y0-.28, f'{sum(pts<0)}/{len(pts)} lower', fontsize=8.5, ha='right', color=NAVY)
    right.set_yticklabels(labels[::-1])
    finish(fig, TOPIC, 'Each dot is one crossing with the stated pre-trend. Paths can overlap. '
           'Nine of the sixteen observations are at 4.5%. Sources · Treasury and Federal Reserve H.15.')


def pair(v, keys, places=1):
    return ' / '.join(fmt(v[k], places) for k in keys)


def cross_table(rates, stocks, names, include_dips=True):
    cols = ['D yield threshold', 'n', '10y bp', 'SPX %', 'Ended below']
    if include_dips:
        cols.insert(-1, 'Ever below')
    rows = []
    for k in names:
        r, s = rates[k], stocks[k]
        n = [r[c].count() for c in ['D20', 'D60']]
        assert n == [s[c].count() for c in ['D20', 'D60']]
        cells = [k, ' / '.join(map(str, n)), pair(r[['D20', 'D60']].median(), ['D20', 'D60']),
                 pair(s[['D20', 'D60']].median(), ['D20', 'D60'], 2)]
        for field in (['dip', 'back'] if include_dips else ['back']):
            cells.append(' / '.join(str(int(r[field+str(h)].sum())) for h in [20, 60]))
        rows.append(cells)
    return table(cols, rows)


def details(y, sp, rates, stocks, base, g, f, summ, horizon):
    agg = summ.set_index(['group', 'h'])
    def stats(name, h):
        row = agg.loc[(name, h)]
        if not row.n:
            return '— (0)'
        return f'{fmt(row["median"],1)} ({int(row.down)}/{int(row.n)})'

    def case_table(names):
        rows = []
        for k in names:
            a = agg.loc[(k, 20)]
            rows.append([k, *[stats(k, h) for h in HORIZONS],
                         f'{fmt(a.delayed_median,1)} ({int(a.delayed_down)}/{int(a.delayed_n)})'])
        return table(['10y screen', '+5', '+12', '+20', '+60', '+1 to +20'], rows)

    mix = g['Between']
    obs = []
    for d, v in mix.iterrows():
        s = stocks.loc[d]
        obs.append([d.date(), f'{v.threshold:g}%', f'{v.level:.2f} → {v.D:.2f}',
                    'Yes' if v.reclaim else 'No', 'Yes' if v.kept20 else 'No',
                    '—' if pd.isna(v.exit12) else v.exit12.date(),
                    pair(v, ['low12', 'high12'], 0), fmt(v.D12, 0),
                    fmt(v.D20, 0), fmt(v.D60, 0), fmt(s.D12, 2)])
    dates = table(['D', 'Level', 'D−1 → D', 'D > MA50', 'Keep 20', '+12 exit', 'Low / high bp',
                   '+12 bp', '+20 bp', '+60 bp', 'SPX +12 %'], obs)
    cal = []
    for k in ['5%', '5% fresh', '5% recross', 'Between']:
        s = f[k]
        for h in [12,20,60]:
            m = s[f'D{h}'].dropna()
            u = s[f'common{h}'].dropna()
            a = s[f'late{h}'].dropna()
            cal.append([k, f'+{h}', fmt(m.median()) + f' ({len(m)})', fmt(u.median()) + f' ({len(u)})',
                        fmt(a.median()) + f' ({len(a)})'])
    sync = table(['Group', 'End', 'SPX clock', 'CMT clock', 'SPX +1 entry'], cal)
    y_now = states('US10Y', kind='yield').loc[END]
    p = rates.loc[END]
    assert p.below == 8 and y_now['pre'] == LIVE
    assert y_now.report == pd.Timestamp('2026-12-16') and y_now.released == p.pre
    assert y_now.net == -2539222 and p.net == -2583067
    assert y.loc['2026-11-13'] == 5.15 and y.loc['2026-12-14'] == 4.86 and y.loc['2026-12-03'] == 5.08
    assert y.loc['2023'].max() == 4.98
    mismatch = rates.pre.ne(stocks.pre)
    assert mismatch.sum() == 4
    assert len(horizon) == 12
    active = pd.DataFrame([p[["pre", "level", "w", "m", "ma50", "ma200", "rv", "y5", "y21",
                              "mean50", "mean200", "report", "released", "net", "pctile"]],
                            y_now[["pre", "level", "w", "m", "ma50", "ma200", "rv", "y5", "y21",
                              "mean50", "mean200", "report", "released", "net", "pctile"]]])
    active['SPX'] = sp.reindex(active.pre).values
    save('reference', active.rename(columns={'pre': 'date'}))
    sources = pd.read_csv(CODE / 't16_sources.csv').set_index('file').url
    dist50 = 100 * (y_now.level-y_now.mean50)
    dist200 = 100 * (y_now.level-y_now.mean200)
    x = g['5%']
    this_year = []
    for d, v in x.loc['2026':].iterrows():
        this_year.append([d.date(), f'{v.D:.2f}', int(v.below), pair(v, ['w','m'], 0),
                          fmt(v.pctile, 1, False), pair(v, ['D12', 'D20', 'D60'], 0),
                          pair(stocks.loc[d], ['D12', 'D20', 'D60'])])
    current = table(['Day D', 'D %', 'Prior below', 'Pre 5 / 21 bp', 'TFF p', '10y bp', 'SPX %'], this_year)
    text = f"""# 16 · When the US 10y returns to a round level

[Scan](../stands_out.md) · [All crossing dates](t16_crossings.csv) · [Prior states and nearest dates](t16_states.md) · [Yield summaries](t16_summary.csv) · [Clock sources](t16_sources.csv) · [Market sources](market_sources.csv)

## The live setup

The 21 December 2026 Treasury 10y par yield was **5.02%**, up 4 bp from 18 December. The preceding eight marks were below 5%, since 5.01% on 8 December. This was the eighth crossing this year. The last fresh crossing was 15 September.

- The [18 December state](t16_reference.csv) had 10y at 4.98%, below its 50-session mean of {p.mean50:.4f}% but above its 200-session mean of {p.mean200:.4f}%. Yield rose 10 bp from 11 to 18 December and fell 9 bp from 18 November to 18 December. The 2y rose 7 bp and 1 bp over those same intervals. The prior 20-mark volatility was {p.rv:.2f}× its one-year median.
- On 21 December the 10y exceeded its 50- and 200-session means by {dist50:.1f} and {dist200:.1f} bp. Reclaiming the 50-day mean on D is an additional observation. It is excluded from all prior-state features.
- Leveraged funds had a [net short of 2,539,222 classic 10y note futures](position_check.csv) on 16 December, published on 18 December, at p{y_now.pctile:.1f} of 157 weekly observations. An unwind could amplify a rally. Cash–futures basis hedges also create futures shorts. No decomposition is available. Pre-event CMT state conservatively uses the 14 December report, public on the 16th, because the scheduled 15:30 NY CFTC release coincides with normal yield-curve sampling. The SPX prior close can include the 16 December report.
- **Trade proposal.** From 5.02%, the +12 median after crossings from between the averages maps to 4.86% using all levels, but only 4.98% at 5% alone. Those were actual marks on 14 and 18 December. The latter implies 4 bp of potential rally against 13 bp adverse to 13 November’s 5.15%. Waiting for a break back below 5% would leave even less room.
- **Entry discipline.** Consider small cash 10y duration only on a yield backup to 3 December’s 5.08% equivalent during 22–29 December. Target 4.98%, stop at 5.15% or exit 8 January. That gives 10 bp versus 7 bp gross before carry, costs and differences between the note and par curve. CMT levels are indicative. Only 5/17 paths rose at least 6 bp from D at any close through +5, including 1/5 at 5%. The order could easily miss. No execution or stop-fill assumption enters the history.

## Levels and recrossings

January 1990 through 21 December 2026. D is the first **published** 10y observation at or above the threshold following a strictly lower observation, including exact ties at the 1 bp reporting precision. Intraday contact does not count. The 2023 high on this series was 4.98%. Fresh requires ≥20 consecutive prior closes below the threshold. A recross follows 1–19.

From D close to **+20 / +60** later closes in each market. Both assets have the stated count of complete windows. Median outcomes use yield changes in bp and simple SPX price returns in %. Ever below counts any strictly lower-than-threshold close from D+1 through the endpoint. Ended below looks only at the endpoint. A decline from D can still end above the threshold.

{cross_table(g, f, [tag for base_key in ['4%', '4.5%', '5%', '5.5%'] for tag in [base_key, base_key + ' fresh', base_key + ' recross']])}

At 5%, 17/25 paths printed below the threshold by +20, but only 8/25 ended below it. Of six fresh crossings, five dipped back below and all six ended higher than D. The 5% level alone was a poor reason to buy bonds.

### 2026 crossings of 5%

Pre measures use the previous Treasury mark. From each D close to the 12th, 20th and 60th later mark on each asset’s calendar. TFF p is the usable three-year 10y futures percentile at the pre-close. Before 2026 none of the crossings of 5% have usable leveraged-fund ranks. Empty cells lack a full horizon.

{current}

## How much of the result is trend

Here and in the next table, entries are **median yield change in bp (lower than D / n)** from D to the indicated Treasury mark. The final column starts on D+1 and keeps the +20 exit, a 19-interval return with the lower count measured against D+1. The prior close must be strictly **below the 50-day mean and above the 200-day mean** for the Between rows. Pool all four thresholds unless a level is named. All these crossings followed fewer than 20 marks below. The first comparison retains every occurrence.

{case_table(['Between', 'Between spaced 12', 'Between spaced 20', 'Between spaced 60',
             '4% between', '4.5% between', '5% between', '5.5% between', 'Between ex 4.5%',
             'Other trends', 'Other trends on recross', 'Other rises',
             'Between + 50d reclaim', 'Between + 50d reclaim spaced 20',
             'Between without reclaim', 'Other rises + 50d reclaim'])}

- **Overlap.** Spacing keeps the first date and skips signals strictly before the selected Treasury exit, regardless of outcome. Only the matching horizon avoids overlap. The 1 December signal had its +12 exit on 17 December. Its +20 horizon still includes 21 December, so a 20-session spacing rule skips this new signal. At +12, retaining every signal gives −16 bp (14/17 lower), spacing by 12 gives −9 bp (11/13). Excluding 4.5% leaves −5.5 bp (6/8).
- **Trend without the round number.** [Other rises](t16_other_rises.csv) use all days with the same prior trend, a prior yield of 3.75–5.75% and a higher yield on D, excluding crossings of the four levels. These overlapping windows give −7 bp to +12, 92/144 lower. The incremental role of round numbers is uncertain.
- **Narrower observation.** Reclaim also requires a yield strictly above its updated 50-day mean at D. All seven such crossings ended lower at +12 and +20. This extra split is exploratory. Four were at 4.5% and only two at 5%, both in 2026. For +20, the two February 2025 windows overlap, as do the 23 October and 12 November 2026 windows. Retaining five non-overlapping signals leaves a median −18 bp.
- **Equity hedge.** SPX fell in 12/17 of the prior trend cases by +12 with median −1.32%. By +20 its median return was +0.12% (n=16). A rates rally need not deliver an equity rally.

### Dependence on the reset at 5%

{case_table(['5%', '5% fresh', '5% recross', '5% after 5 to 19 below', '5% after at least 5 below',
             '5% after at least 10 below', '5% after at least 21 below', '5% after at least 60 below',
             '5% exact', '5% overshoot', '5% spaced 20', '5% spaced 60'])}

Reset rows overlap and count consecutive prior marks strictly below 5%. Exact means D equals 5.00%. Overshoot means D exceeds 5.00% after a print below. Counting just the seven completed +20 windows with 5–19 marks below gives a higher median yield by +20, +5 bp. That weakens the long-duration case.

## All crossings from between the means

Low / high are the smallest and largest changes from D across D+1 through D+12 closes in bp. Across 17 observations, the median maximum rise was 2 bp, the upper quartile 11 bp and the worst 44 bp. At +20, the corresponding figures were 7, 12 and 44 bp (16). Intraday drawdowns can be larger. Keep 20 applies to the full pre-trend group. D > MA50 flags the narrower reclaim. SPX +12 counts its own closes.

{dates}

## Clocks, marks and observability

- [Treasury methodology]({sources['tsy.html']}) and [the CMT series definition]({sources['treasury_current.html']}) use indicative inputs around 15:30 New York. The derived series is rounded. The [21 December H.15 release]({sources['h15.html']}) showed observations only to 18 December. Its usual posting time is 16:15 on Board business days. The same-day Treasury file is used for the current close. The two sources have different update clocks. No assumption is made that the published crossing can be traded at D.
- Project **12 Treasury marks** from the 21 December close to 8 January, inclusive of the exit. Count 22–24 and 28–31 December, then 4–8 January under [K.8]({sources['k8.html']}). The five earlier turns with 24 December on Thursday since 1990 (1992, 1998, 2009, 2015 and 2020) each have those 12 observed marks, including both 24 and 31 December. Early closes still count. A special closure could change the horizon.
- SPX always has an observed D in this sample. Use the last prior SPX close for its state. That date differs from the preceding CMT date four times. For alignment, the CMT-clock column below uses the SPX close on the Treasury exit date if present. The delayed column runs from the following SPX close through the original SPX exit. All are median simple % returns (n), each ending at the stated number of marks after D.

{sync}

[t16_crossings.csv](t16_crossings.csv) holds one row per crossing including the incomplete live row. The y and sp columns give each market’s pre-close, endpoints, price or yield change, low and high since D and delayed change. The 10y dip and back flags compare closes with the threshold. Overshoot is in bp. The repeated rows in [state samples](t16_events.csv) support separate conditioning and should not be added together.
"""
    (CODE / 't16_evidence.md').write_text(text)


def checks(g, f, c, y):
    # Confirm the key clock and path statements from the raw observations.
    m = g['Between']
    assert len(m) == 18 and m.high5.ge(6).sum() == 5 and g['5% between'].high5.ge(6).sum() == 1
    assert m.loc['2026-12-01', 'exit12'] == pd.Timestamp('2026-12-17')
    assert m.iloc[-1].kept12 and not m.iloc[-1].kept20
    assert g['5% fresh'].D20.gt(0).all() and g['5% fresh'].D20.median() == 11.5
    assert g['5% recross'].D20.median() == 0 and len(g['5% recross'].D20.dropna()) == 19
    assert (g['5%'].dip20.sum(), g['5%'].back20.sum()) == (17, 8)
    assert (m.high12.median(), m.high12.quantile(.75), m.high12.max()) == (2., 11., 44.)
    assert (m.high20.median(), m.high20.quantile(.75), m.high20.max()) == (7., 12., 44.)
    assert (f['Between'].D12.lt(0).sum(), f['Between'].D12.count()) == (12, 17)
    assert round(f['Between'].D12.median(), 2) == -1.32 and round(f['Between'].D20.median(), 2) == .12
    for q, h, n, low, med in [
        (m, 12, 17, 14, -16), (m, 20, 16, 14, -22), (m, 60, 14, 12, -26),
        (g['5% between'], 12, 5, 4, -4), (g['5% between'], 20, 4, 3, -15),
        (g['Between spaced 12'], 12, 13, 11, -9), (g['Between spaced 20'], 20, 9, 7, -11),
        (g['Between ex 4.5%'], 12, 8, 6, -5.5), (g['4.5% between'], 20, 9, 9, -26),
        (g['Between + 50d reclaim'], 20, 7, 7, -22), (g['Between + 50d reclaim'], 12, 7, 7, -16),
        (g['Between + 50d reclaim spaced 20'], 20, 5, 5, -18),
        (c, 12, 144, 92, -7), (g['5% after 5 to 19 below'], 20, 7, 3, 5),
    ]:
        values = q[f'D{h}'].dropna()
        assert (len(values), values.lt(0).sum(), values.median()) == (n, low, med)
    assert g['Between + 50d reclaim'].dropna(subset=['D20']).threshold.eq(4.5).sum() == 4
    for k in ['4%', '4.5%', '5%', '5.5%']:
        for d, obs in g[k].iterrows():
            i = y.index.get_loc(d)
            assert y.iat[i-1] < obs.threshold <= y.iat[i]
            assert y.iat[i-obs.below-1] >= obs.threshold and (y.iloc[i-obs.below:i] < obs.threshold).all()
            for h in HORIZONS:
                path = y.iloc[i+1:i+h+1]
                if len(path) < h:
                    assert pd.isna(obs[f'D{h}']) and pd.isna(obs[f'dip{h}'])
                    continue
                assert path.index[-1] == obs[f'exit{h}']
                assert obs[f'back{h}'] == (path.iat[-1] < obs.threshold)
                assert obs[f'dip{h}'] == (path.min() < obs.threshold)
                got = np.array([obs[f'low{h}'], obs[f'high{h}'], obs[f'D{h}']])
                raw = np.array([path.min(), path.max(), path.iat[-1]])
                assert np.allclose(got, 100 * (raw - y.iat[i]))


def main():
    verify()
    assert END == LIVE
    y, sp = price('US10Y'), price('SPX')
    days = sources(y)
    r, s, c = frames(y, sp)
    g, f = groups(r), groups(s)
    checks(g, f, c, y)
    exports(r, s, c)
    summ = summarise(g, c)
    save('summary', summ)
    conditioning('US10Y', r, g)
    conditioning('SPX', s, f)
    details(y, sp, r, s, c, g, f, summ, days)
    plot(g)
    small = cross_table(g, f, ['4%', '4.5%', '5%', '5.5%', '5% fresh', '5% recross'], include_dips=False)
    body = f"""**Buy duration only on another backup.** On 21 Dec the 10y reached 5.02% after eight closes below 5%. At 5%, 17/25 crossings dipped back below by +20, only 8/25 finished below. Leveraged funds were short 2.54m 10y futures on 16 Dec (p1.6, published 18 Dec). Basis hedges can inflate that short.

1990–21 Dec 2026. First close D at or above the level from below → **+20 / +60** subsequent marks for each asset. Medians and counts. Fresh requires ≥20 consecutive prior closes below the threshold. A recross follows 1–19.

{small}

**Trend matters.** The 18 Dec yield was below its 50-day mean and above its 200-day mean. Across all levels with that setup, D → +12 (8 Jan expected) saw yields fall 14/17, median −16 bp. Spacing signals 12 closes apart gives −9 bp (11/13). At 5% alone, −4 bp (4/5).

The pooled move maps to 4.86%, but 5% history implies just 4.98%. Buy a small amount of cash 10y only if offered near 5.08% CMT-equivalent on 22–29 Dec. Target 4.98%, stop at 5.15% or exit 8 Jan. Gross 10 bp vs 7. CMT is indicative. [Clocks, overlap and adverse moves](code/t16_evidence.md)"""
    headline = ('Across four thresholds with 10y below its 50-day mean and above its 200-day mean at D−1, '
                'yields fell in 14/17 from crossing close D to the 12th later mark, median −16 bp.')
    caveat = ('Nine crossings were at 4.5%. Spacing by 12 marks cuts the move to −9 bp (11/13 lower). '
              'At 5% alone the median was −4 bp (4/5 lower). Treasury marks are indicative.')
    publish(TOPIC, TITLE, body, headline, 17, caveat, ['US10Y', 'SPX'],
            ['Synchronized executable 10y cash quotes, precise CMT publication times and a split of leveraged '
             'shorts between basis hedges and directional risk.'])
    print(f"{len(r)} crossings, {r.D20.count()} at +20, {r.D60.count()} at +60. "
          f"{g['Between'].D12.count()} completed +12 from between the means.")


if __name__ == '__main__':
    main()
