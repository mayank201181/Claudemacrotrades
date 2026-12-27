"""Build the D13 cross-market seasonality tables and figure."""
from __future__ import annotations

import json
import os

from t05_scan import CLASSES, DATA, NOW, SCRATCH, export, run, stats
from t05_inputs import DETAIL, ROOT

os.environ.setdefault('MPLCONFIGDIR', str(SCRATCH / 'mpl'))
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
import pandas as pd


def summarize_legs(df, paths):
    """Both baskets, sensitivity to short months and to missing constituents."""
    full = paths[paths.rule == 'rank']
    records = []
    selected = df.loc[(df.turn < NOW) & df.side.isin(['best','worst'])]
    for group in CLASSES:
        rows = full[full.group == group].set_index('turn')
        members = selected[selected.group == group]
        dxy = members.groupby('turn').dxy50.first()
        for h in (5,20):
            partial = members.groupby(['turn','side'])['ret'+str(h)].mean().unstack()
            complete = rows['spread'+str(h)].notna()
            entries = {
                'best': rows['best'+str(h)].where(complete),
                'worst': rows['worst'+str(h)].where(complete),
                'spread': rows['spread'+str(h)],
                'finish in month': rows['strict'+str(h)],
                'observed members': partial.best-partial.worst,
            }
            if h == 20:
                entries['first 20 capped at month-end'] = rows['cap20']
            for leg, x in entries.items():
                all_dates = stats(x)
                for label, month in [('Jan', 12), ('Jul', 6)]:
                    series = x.loc[x.index.month == month]
                    season = stats(series)
                    for regime, cond in [('any', dxy.notna()), ('DXY above', dxy > 0), ('DXY at/below', dxy <= 0)]:
                        mask = cond.reindex(x.index, fill_value=False)
                        if regime == 'any':
                            mask[:] = True
                        pooled = stats(x.loc[mask])
                        records.append(dict(group=group, leg=leg, entry=label, horizon=h, regime=regime,
                                            **stats(series.loc[mask.reindex(series.index)]),
                                            **{'same_regime_'+k:v for k,v in pooled.items()},
                                            **{'same_season_'+k:v for k,v in season.items()},
                                            **{'all_turns_'+k:v for k,v in all_dates.items()}))
    legs = pd.DataFrame(records)
    export(legs, 'legs')
    return legs


def chart(layer):
    # Direct counts make lost observations visible even when two rates coincide.
    ink, teal, rust, mid = '#122942', '#087E7D', '#C45D27', '#546A80'
    fig = plt.figure(figsize=(12.2,5.6), facecolor='white')
    fig.text(.045, .918, 'With DXY above trend, the prior year’s equity leaders lagged in January',
             fontsize=17, weight='bold', color=ink)
    fig.text(.045, .855, 'Share of turns when the best third lagged the worst. Local index returns from the last close of December, June or any month.',
             fontsize=10.8, color=mid)
    for h, left in [(5, .177), (20, .61)]:
        ax = fig.add_axes([left, .245, .342, .485])
        ax.set_title(f'After {h} local sessions', loc='left', color=ink, fontsize=13.5, pad=12, weight='bold')
        ax.set_xlim(0,112)
        ax.set_ylim(-.68, 2.68)
        ax.set_yticks([2,1,0])
        ax.set_yticklabels(['January', 'July', 'All months'] if h == 5 else [], color=ink, fontsize=11)
        ax.set_xticks([0,25,50,75,100], labels=['0','25','50','75','100%'], color=mid)
        ax.grid(axis='x', color='#DAE2E9', lw=.8)
        ax.tick_params(length=0, pad=9)
        ax.set_axisbelow(True)
        for spine in ax.spines.values():
            spine.set_visible(False)
        for y, month in zip((2,1,0),('January','July','All')):
            data = layer.loc[(layer.group == 'Equities') & (layer.entry == month) & (layer.horizon == h)]
            for delta, rule, color in [(.21,'dxy50>0',rust),(-.01,'dxy50<=0',teal),(-.23,'rank',mid)]:
                row = data.loc[data.rule == rule].iloc[0]
                x = 100*(1-row.up)
                ax.plot([0,x], [y+delta]*2, color=color, lw=2.4, alpha=.82)
                ax.scatter([x],[y+delta],color=color,s=37,zorder=3)
                ax.text(x+3.3, y+delta, f'{row.n-row.positive}/{row.n}', color=color, weight='bold',
                        size=10.2, va='center', bbox=dict(facecolor='white', edgecolor='none', pad=.1))
    for x, color, label in [(.045,rust,'DXY above its 50-day mean'), (.333,teal,'DXY at or below'),(.53,mid,'All regimes')]:
        fig.text(x, .119, '●  '+label, fontsize=10.3, color=color, weight='bold')
    fig.text(.045, .048, '1995–2026 starts  •  Rank on trailing 12 months  •  Equal weights within each third  •  Complete baskets only  •  Session 20 can fall in the next month',
             size=9.3, color=mid)
    fig.savefig(ROOT / 'charts' / 't05.png', dpi=165, facecolor='white')
    plt.close(fig)


def checks(df, paths, layer, legs):
    assert df[df.turn == NOW].shape[0] == 59
    assert set(df[(df.turn == NOW) & df.formation.isna()].asset) == {'UK','AU'}
    assert df[df.turn == NOW][['end5','end20','ret5','ret20']].isna().all().all()
    assert df.loc[df.turn.dt.month != 12].dropna(subset=['formation']).dec_cut.notna().all()
    eligible = df[(df.turn.dt.month != 12) & df.formation.notna()]
    summed = eligible.to_dec + eligible.after_dec
    chained = summed + eligible.to_dec * eligible.after_dec / 100
    assert np.allclose(eligible.formation, summed.where(eligible.group == '10Y yields', chained))
    for h in (5,20):
        z = df.dropna(subset=['ret'+str(h)])
        assert (z['end'+str(h)] > z.date).all()
        assert (z['end'+str(h)] <= pd.Timestamp('2026-12-25')).all()
        assert not ((z.date.dt.year != z['end'+str(h)].dt.year) & (z.date.dt.month != 12)).any()
    assert df.loc[df.published.notna(), 'published'].lt(df.loc[df.published.notna(),'date']).all()
    assert not df.duplicated(['group','turn','asset']).any()
    for (group, turn), rows in df.groupby(['group','turn']):
        n = rows.formation.count() // 3
        assert (rows.side == 'best').sum() == (rows.side == 'worst').sum() == n
    k = layer.loc[(layer.group == 'Equities') & (layer.entry == 'January') & (layer.horizon == 20)
                  & (layer.rule == 'dxy50>0')].iloc[0]
    # A changed live feed must not silently invalidate the written summary.
    assert (k.n, k.positive, k.same_season_n, k.same_season_positive) == (10,1,25,12)
    assert (k.same_rule_all_turns_n, k.same_rule_all_turns_positive) == (146,83)
    assert np.isclose(k['median'], -1.29684, atol=.00001)
    assert layer.loc[layer.rule == 'all seven as today','n'].eq(0).all()
    assert not paths.loc[(paths.rule == 'rank') & (paths.group == 'Equities')].spread20.eq(0).any()
    assert len(legs) == 330
    near = pd.read_csv(DATA / 't05_nearest.csv')
    assert (near.groupby(['asset','season']).size() == 5).all()
    assert len(near) == 570


def write_summary(layer):
    lines = []
    for g in CLASSES:
        d = layer[(layer.rule == 'rank') & (layer.group == g)]
        values = []
        for h in (5,20):
            for m in ('January','July','All'):
                v = d.loc[(d.horizon==h) & (d.entry==m)].iloc[0]
                values.append(f"{v.positive}/{v.n} ({v['median']:+.2f})")
        lines.append('| '+' | '.join([g,*values])+' |')
    md = """## 5. Equity reversals were concentrated in strong-dollar Januaries

**THIN.** When DXY ended December above its 50-session mean, the previous year’s equity leaders lagged the losers over the next 20 local closes in **9/10** years, versus **13/25** all Januaries and **63/146** comparable DXY-high month-ends. By close 5 it was only 6/10 versus 11/26 all Januaries. Six DXY-high years lack full baskets. Holding the end no later than January’s last close gives 8/9 versus 10/23. The +20 pattern also appeared in July, 9/14 versus 12/27.

Last December, June or any month-end close → local session 5 or 20, 1995–2026 starts. **Best third beat worst** in x/n turns. Parentheses give the median spread in percentage points, or bp of yield change. Session 20 can spill into the next month.

| Market | Jan 5 | Jul 5 | All 5 | Jan 20 | Jul 20 | All 20 |
|---|---:|---:|---:|---:|---:|---:|
""" + '\n'.join(lines) + """

**Pre-turn split.** From December close through session 20, individual winning indices rose 74/138 after an up week and 28/41 otherwise, versus 103/181 all January observations and 1,281/2,143 all month-ends. Names in a year move together.

**2026 so far.** From the final 2025 marks through 23–25 Dec, Taiwan, Korea and Japan led equities. DXY was above its 50-day mean on 24 Dec. No prior month-end matched all seven measured conditions. Ranks can change through 31 Dec. Tax-loss selling can affect US stocks at year-end ([Poterba & Weisbenner, 1998](https://www.nber.org/papers/w6616)). The cross-country dollar link and other seasonal stories are unknown.

[Full ranking, layers and dates](detail/t05_extra.md) · [Pre-turn splits](data/t05_pre.csv) · [Nearest five](data/t05_nearest.csv) · [Close audit](data/t05_dates.csv)

![Equity leaders underperformed more often after strong-dollar Decembers, with June and all month-end comparisons](charts/t05.png)
"""
    (DETAIL / 't05.md').write_text(md)
    digest = dict(
        topic=5,
        headline=('THIN. With DXY above its 50-session mean at the December close, prior-year equity leaders '
                  'lagged losers over the next 20 local sessions in 9/10 Januaries. The median gap was −1.30 pp.'),
        n=10,
        base_rate=('13/25 all Januaries (−0.44 pp median) and 63/146 DXY-high month-ends (+0.19 pp), '
                   '1995–2026. At five sessions it was 6/10 vs 11/26 Januaries.'),
        caveat=('Six DXY-high Decembers lack complete baskets. The universe changed. Session 20 can fall '
                'in February. DXY was above its mean on 24 Dec but the final ranking is open.'),
        assets=['G10 FX','Asian FX','20 equity indices','12 commodity futures','8 sovereign 10y yields','DXY'],
        as_of='2026-12-25',
        why_rejected=('A general January reversal looked plausible in equities. Asian FX leaders still beat '
                      'laggards in 21/32 turns over 20 sessions versus 206/369 all month-ends.'))
    (DETAIL / 't05.json').write_text(json.dumps(digest, indent=2, ensure_ascii=False)+'\n')


if __name__ == '__main__':
    frame, paths, summary, pre = run()
    legs = summarize_legs(frame, paths)
    checks(frame, paths, summary, legs)
    chart(summary)
    write_summary(summary)
    from t05_detail import generate
    generate()
    print('T05 verified. Rebuilt source audit, rankings, layers, controls, state matches, summary and chart.')
