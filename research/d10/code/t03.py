"""US 5y real-yield highs. Run after the common market build from research/d10."""
import json

import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, record, report_states, states, table
from sources import CODE, END, WORK

TITLE = 'US 5y real yield · first 10-year highs'
LABELS = {'USREAL5':'5y real, bp', 'USREAL10':'10y real, bp',
          'USBE5':'5y breakeven, bp', 'USBE10':'10y breakeven, bp',
          'Gold':'Gold, %', 'SPX':'SPX, %', 'DXY':'DXY, %'}
H = [5, 20, 60]
FIELDS = [f'+{n}' for n in H]


def highs(y):
    """A tie is not a high. Every new high restarts the 59-close exclusion."""
    assert y.index[0] == pd.Timestamp('2003-01-02')
    assert y.index[-1] == END and y.index.is_unique and y.index.is_monotonic_increasing
    bp = (100 * y).round().astype(int)
    np.testing.assert_allclose(bp / 100, y)
    prior = y.index - pd.DateOffset(years=10)
    valid = np.flatnonzero(prior >= y.index[0])
    starts = y.index.searchsorted(prior)
    levels = bp.to_numpy()
    d = pd.DataFrame({'lookback_start':prior[valid], 'real_5y':y.iloc[valid]})
    d['prior_high'] = [levels[starts[i]:i].max() / 100 for i in valid]
    d['higher'] = d.real_5y.gt(d.prior_high)
    d['highs_in_prior_59'] = d.higher.shift().rolling(59).sum()
    d = d.dropna(subset=['highs_in_prior_59']).copy()
    d['first_in_60'] = d.higher & d.highs_in_prior_59.eq(0)
    d['gap_bp'] = (100 * (d.prior_high - d.real_5y)).round().astype(int)
    assert d.higher.sum() == 24 and d.first_in_60.sum() == 3
    assert d.first_in_60.index[d.first_in_60].equals(
        pd.to_datetime(['2022-09-19','2023-06-29','2026-09-23']))
    d.loc[d.higher | (d.index == END)].to_csv(CODE/'t03_highs.csv',float_format='%.8g')
    return d


def build(d):
    comparison = {}
    dates = d.index[d.first_in_60]
    y2 = price('US2Y')
    for asset,label in LABELS.items():
        x = price(asset)
        assert x.loc['2026-12-21':].index.equals(pd.date_range('2026-12-21',END))
        assert dates.isin(x.index).all()
        rate = asset.startswith('US')
        if rate:
            z = states(asset,kind='yield',local=True,y2=y2)
        else:
            z = states(asset,local=True) if asset=='Gold' else states(asset)
        # Compute each horizon on the instrument's own calendar before aligning state dates.
        paths = pd.DataFrame({'start_mark':x})
        for n, field in zip(H,FIELDS):
            end = x.shift(-n)
            change = end - x if rate else end / x - 1
            paths[field] = (100 * change).round(9)
            paths['end_'+str(n)] = x.index.to_series().shift(-n)
            paths['mark_'+str(n)] = end
        base = paths.loc[paths.index.intersection(d.index)]
        obs = z.shift().loc[dates].join(paths).join(d[['real_5y','prior_high']])
        obs['event'] = dates
        assert obs[FIELDS].notna().all().all() and obs.pre.lt(obs.event).all()
        detail = {'Gold':'Unadjusted GC=F. Same-date settlement precedes the Treasury mark. Net = COMEX managed money.',
                  'SPX':'Cash S&P 500. Net = equity-index futures leveraged funds.',
                  'DXY':'Dollar index. Net = USD index futures leveraged funds.'}.get(
                      asset, 'Treasury constant maturities. No like-for-like leveraged-funds series.')
        window = ('28 Mar 2013–23 Dec 2026. First strict US 5y real-yield high in 60 Treasury closes '
                  'vs the prior 10 calendar years. From the same-date close through +5 / +20 / +60 '
                  'own closes. Pre = preceding close. Reference = 23 Dec 2026. ' + detail)
        ranked = record('03',asset,obs,z.iloc[-1],FIELDS,window,label,base=base)
        assert len(ranked) == len(dates)
        comparison[asset] = obs, base
    report_states('03',TITLE)
    return comparison


def draw(obs,base):
    fig,ax = chart('US 5y real yields rose over the next five closes in all three cases',
                   'First strict 10-year high in 60 Treasury closes to +5, +20 and +60 closes   ·   Cumulative change in bp',
                   height=4.85)
    fig.subplots_adjust(top=.745, bottom=.226, left=.074)
    x = np.arange(len(H))
    ax.set_ylim(-43,68)
    ax.set_yticks([-40,-20,0,20,40,60])
    ax.set_xlim(-.53,2.53)
    ax.axhline(0, color='#94a5ae', lw=1.1)
    for i, (day, color) in enumerate(zip(obs.index,(NAVY,TEAL,BRICK))):
        moves = obs.loc[day,FIELDS].astype(float)
        bars = ax.bar(x + (i-1)*.215, moves, width=.194, color=color,
                      label=day.strftime('%-d %b %Y'), zorder=2)
        ax.bar_label(bars, labels=[fmt(v,0) for v in moves], padding=3, color=color,
                     weight='bold', fontsize=9.5)
    labels = []
    for col in FIELDS:
        b = base[col].dropna()
        labels.append(f'{col} closes\nAll dates   {fmt(b.median(),0)} bp  ({len(b):,})')
    ax.set_xticks(x, labels, fontsize=9.5)
    ax.tick_params(axis='x', pad=9)
    ax.legend(ncol=3, loc='lower center', bbox_to_anchor=(.5,1.015), borderaxespad=0,
              handlelength=1.2, handletextpad=.6, columnspacing=3)
    finish(fig,'03','Fed H.15 and US Treasury, 28 Mar 2013–23 Dec 2026. All dates show the median change (n). '
           'The 5y real yield rose over five closes in 1,660 of 3,431 comparable windows.')


def publish(d,comparison):
    obs,base = comparison['USREAL5']
    last = d[d.higher].iloc[-1]
    current = d.iloc[-1]
    assert (current.real_5y, current.gap_bp) == (2.69,8)
    assert last.name == pd.Timestamp('2026-12-03') and not last.first_in_60
    assert len(d.loc[last.name:]) - 1 == 14
    assert (pd.Timestamp('2027-01-15') - last.name).days < 60
    assert (obs['+5'] > 0).all() and (base['+5'] > 0).sum() == 1660
    assert base[FIELDS].count().tolist() == [3431, 3416, 3376]
    assert obs[FIELDS].median().tolist() == [14, -9, 16]
    assert base[FIELDS].median().tolist() == [0, 1, 5]
    assert obs.loc[obs.rv.gt(1),'+5'].tolist() == [8]
    assert obs.loc[obs.rv.le(1),'+5'].tolist() == [57,14]
    rows = []
    for asset, label in LABELS.items():
        sample,all_dates = comparison[asset]
        digits = 0 if asset.startswith('US') else 2
        cells = []
        for key in FIELDS:
            v = all_dates[key].dropna()
            cells.append(f'{fmt(sample[key].median(),digits)} / {fmt(v.median(),digits)} ({len(v):,})')
        rows.append([label,*cells])
    lead = ('**The 3 Dec high rules out another qualifying close through 15 Jan 2027.** '
            f'The US 5y real yield finished 23 Dec at {current.real_5y:.2f}%, {current.gap_bp:.0f} bp below '
            f'the 3 Dec high of {last.real_5y:.2f}% and {current.gap_bp+1:.0f} bp short of a strict new high '
            f'({last.real_5y+.01:.2f}%). The 3 Dec high was itself a repeat, just 14 Treasury closes ago.')
    headline = ('The US 5y real yield rose in 3/3 cases from a first 10-year high in 60 closes to +5 Treasury closes, '
                'median +14 bp. The +20 median was −9 bp.')
    comp = ('All comparable dates, 28 Mar 2013–23 Dec 2026, from the same close to +5 and +20 Treasury closes. '
            'At +5, 1,660/3,431 rose and the median was 0 bp. At +20 the median was +1 bp (n=3,416).')
    limit = ('All three occurred since 2022. The 23 Dec 5y real yield was 2.69%, 8 bp below the 3 Dec high. '
             'That high rules out another qualifying close through 15 Jan 2027.')
    body = [
        '## 3. '+TITLE,lead,
        'Of [24 closes above the prior decade’s high](code/t03_highs.csv), three had no other such close in the previous 59 Treasury sessions. '
        'The 5y real yield rose from the high to +5 in 3/3 vs 1,660/3,431 overall. All three occurred since 2022.',
        '**Median, three highs / all comparable dates (n).** Same-date close through the indicated number of '
        'each market’s closes. Data start 2 Jan 2003. Requiring ten full calendar years plus 59 prior observations '
        'leaves 28 Mar 2013–23 Dec 2026. Breakeven = nominal less real yield.',
        table(['Market · n=3', '+5', '+20', '+60'], rows),
        '**Prior close.** Only 23 Sep 2026 followed 20-day realised vol above its preceding one-year median. '
        'The 5y real yield then rose 8 bp through +5, versus 57 and 14 bp after the two lower-vol starts. '
        '[All splits and three available matches](code/t03_states.md) use 23 Dec as the reference.',
        '![US 5y real yield changes from each qualifying close](charts/t03.png)',
        '[Fed H.15, Treasury and Yahoo](code/market_sources.csv) · [Clocks](code/README.md). '
        'Unadjusted nearby gold includes rolls and settles before the same-day Treasury mark.']
    digest = dict(topic=TITLE,headline=headline,n=len(obs),base_rate=comp,caveat=limit,
                  assets=list(LABELS),as_of=str(END.date()),why_rejected=(
                      'The 23 Dec close looked near a new high but remained 8 bp below 3 Dec. '
                      'That high was only 14 Treasury closes earlier, inside the 59-close exclusion.'))
    bullet = ('**US 5y real, first 10-year high in 60 closes → +5 Treasury closes.** Yields rose in 3/3 vs '
              '1,660/3,431 starts (median +14 vs 0 bp). The 3 Dec high rules out another qualifying close through 15 Jan.')
    for ext,text in [('md','\n\n'.join(body)),('json',json.dumps(digest,ensure_ascii=False,allow_nan=False,indent=2)),
                     ('bullet',bullet)]:
        (WORK/f't03.{ext}').write_text(text+'\n')


if __name__=='__main__':
    screen=highs(price('USREAL5'))
    data=build(screen)
    draw(*data['USREAL5'])
    publish(screen,data)
