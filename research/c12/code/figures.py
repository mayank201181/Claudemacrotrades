"""Draw the C12 figures from the event and comparison ledgers, offline."""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
import numpy as np
import pandas as pd

from fx import BANKS
from metrics import LABELS
from scan import read

mpl.rcParams.update({'font.family': 'DejaVu Sans', 'text.color': '#172d40',
                     'axes.unicode_minus': True, 'savefig.dpi': 130})
INK, MUTED, SEA, RUST = '#172d40', '#50677a', '#05746e', '#ad461f'
LIGHT, FOG, BLUE = '#e1e9ec', '#f1f5f7', '#214969'
CMAP = LinearSegmentedColormap.from_list('gap', [SEA, '#f5f7f8', RUST])
DEST = Path('charts')
PLUS_ONE = 'Last 17:00 NY close before → one observed session after the first strictly later close. US uses daily DXY.'


def point(x, n=1):
    if abs(x) < .5 * 10**-n:
        return f'{0:.{n}f}'
    return f'{x:+.{n}f}'.replace('-', '−')


def canvas(height, tag, title, subtitle):
    fig = plt.figure(figsize=(14, height), facecolor='white')

    def label(x, y, value, size=11, color=INK, bold=False, align='left'):
        fig.text(x / 14, 1 - y / height, value, ha=align, va='center', color=color,
                 fontsize=size, weight='bold' if bold else 'normal')

    def box(x, y, width, h, color):
        fig.add_artist(plt.Rectangle((x / 14, 1 - (y+h)/height), width / 14, h / height,
                                     transform=fig.transFigure, fc=color, lw=0, zorder=-1))

    label(.46, .32, 'C12    /    FX REACTIONS      •      ' + tag, 10, SEA, True)
    label(13.52, .32, '16 DEC 2026   /   LAST NY CLOSE', 9, MUTED, True, 'right')
    label(.45, .77, title, 20.4, INK, True)
    label(.46, 1.19, subtitle, 11.4, MUTED)
    box(.46, 1.49, 13.08, .014, LIGHT)
    return fig, label, box


def export(fig, name):
    DEST.mkdir(exist_ok=True)
    fig.savefig(DEST / name, metadata={'Software': 'C12 public FX scan'})
    plt.close(fig)


def week_chart(s):
    """Percentage-point separation and denominators, with overlapping D03 populations explicit."""
    data = s[(s.horizon == 1) & (s.feature == 'fx_5d_pct')].set_index(['group', 'sample'])
    groups = [
        ('All', 'scheduled', 'All scheduled decisions'),
        ('All', 'hold', 'Holds'),
        ('All', 'cut', 'Cuts'),
        ('All', 'hike', 'Hikes'),
        ('All', 'd03_70', 'D03  •  all priced hikes'),
        ('All', 'd03_70_ex_Fed_BoE', 'D03  •  ex US and UK'),
        ('BoE', 'scheduled', 'BoE  •  all decisions'),
        ('BoE', 'd03_70', 'BoE  •  D03 all proxies'),
        ('BoE', 'd03_ois_zq_70', 'BoE  •  D03 OIS ≥70%'),
        ('BoE', 'd03_ois_zq_70_100', 'BoE  •  D03 OIS 70–100%'),
    ]
    fig, label, box = canvas(8.55, '01     /     THE PRIOR WEEK',
        'The up-week fade depends on which decisions count',
        'Home FX down by +1. ' + PLUS_ONE)
    label(.47, 1.82, 'SAMPLE', 9.7, MUTED, True)
    label(5.16, 1.82, 'AFTER UP WEEK', 10, RUST, True, 'center')
    label(7.14, 1.82, 'AFTER DOWN WEEK*', 10, SEA, True, 'center')
    label(10.98, 1.82, 'SHARE FALLING  (%)', 10, MUTED, True, 'center')
    left, right = 8.67, 13.25
    def xpos(val):
        return left + (val - 30) * (right-left) / 70
    pos = [2.26 + i*.475 + .16*(i >= 4) + .16*(i >= 6) for i in range(len(groups))]
    for i, y in enumerate(pos):
        if i in (0, 4, 6, 8):
            box(.41, y-.22, 13.18, .44, FOG)
    for tick in [30, 50, 70, 90, 100]:
        box(xpos(tick), 2.02, .017 if tick == 50 else .009,
            pos[-1]-1.77, '#a0b2bd' if tick == 50 else LIGHT)
        label(xpos(tick), pos[-1]+.43, str(tick), 9.5, MUTED, tick == 50, 'center')
    for y, (group, sample, name) in zip(pos, groups):
        r = data.loc[group, sample]
        label(.47, y, name, 11.5, INK, sample in ('scheduled', 'd03_ois_zq_70'))
        for x, side, color in [(5.16, 'yes', RUST), (7.14, 'no', SEA)]:
            label(x, y, f"{r[side+'_down']}/{r[side+'_n']}   {r[side+'_hit_pct']:.1f}%",
                  11, color, True, 'center')
        a, b = xpos(r.yes_hit_pct), xpos(r.no_hit_pct)
        box(min(a, b), y-.012, abs(a-b), .024, '#8194a2')
        label(a, y-.045, '●', 13, RUST, False, 'center')
        label(b, y+.045, '◆', 11.5, SEA, False, 'center')
    label(.47, 7.82, '* Week = five observed closes through the pre mark. All-decision rows include flats on the down side. Other rows omit flat weeks.', 10, MUTED)
    label(.47, 8.12, '2000–16 Dec 2026  •  D03 uses its original marks and ≥70% screen. Hike size is known only after delivery. Samples overlap.', 10, MUTED)
    export(fig, 'week.png')


def grid_chart(s):
    df = s[(s['sample'] == 'scheduled') & s.horizon.eq(1)]
    order = df[df.group == 'All'].sort_values('hit_rank').feature
    cols = ['All', *BANKS]
    lookup = df.set_index(['feature', 'group'])
    assert df[df.feature.eq('rv_ratio')].hit_gap_pp.lt(0).all()
    fig, label, box = canvas(11.65, '02     /     ALL PRE-STATES',
        'Above-median volatility coincides with fewer falls at every bank',
        'Fall-rate gap in pp at +1. ' + PLUS_ONE)
    x0, dx, top, dy = 4.25, 1.157, 2.16, .416
    label(.47, 1.84, 'STATE VS COMPLEMENT', 10, MUTED, True)
    for i, name in enumerate(cols):
        label(x0 + dx * (i+.5), 1.84, name, 11, INK, True, 'center')
    labels = dict(LABELS, rv_ratio='RV20 above 1y median', tff_net='Leveraged net long',
                  tff_pctile='Leveraged net above P50', tff_change='Leveraged net rising',
                  from_high_pct='Within 5% of 52w high', from_low_pct='Within 5% of 52w low',
                  above_50='Above 50d mean', above_200='Above 200d mean',
                  priced_bp='Tightening priced')
    norm = Normalize(-18, 18, clip=True)
    for j, feature in enumerate(order):
        y = top + j*dy
        name = labels[feature]
        if feature not in ('above_50', 'above_200', 'from_high_pct', 'from_low_pct',
                           'tff_net', 'tff_change', 'tff_pctile', 'rv_ratio', 'priced_bp'):
            name += ' > 0'
        label(.47, y+.5*dy, f'{j+1:02d}', 9, MUTED)
        label(.88, y+.5*dy, name, 11.4, INK, j == 0)
        for i, col in enumerate(cols):
            r = lookup.loc[feature, col]
            v = r.hit_gap_pp
            x = x0 + dx*i
            box(x, y, dx - .024, dy - .018, CMAP(norm(v)))
            label(x + .5*dx, y+.47*dy, point(v), 11.2, 'white' if abs(v) >= 12 else INK, i==0, 'center')
    label(.47, 10.83, 'FEWER FALLS', 10, SEA, True)
    label(2.15, 10.83, 'MORE FALLS', 10, RUST, True)
    label(3.85, 10.83, 'Rows ranked by absolute pooled gap. Counts, median moves and both tails are in the bank tables.', 10, MUTED)
    label(.47, 11.21, '2000–16 Dec 2026  •  5 / 21 / 63 closes to the pre mark. Vol uses 20 log returns vs 252 preceding estimates. TFF starts in 2010.', 10, MUTED)
    export(fig, 'states.png')


def boe_chart(events):
    x = events[(events.bank == 'BoE') & events.d03_passes.eq(1) &
               events.d03_method.eq('1m OIS / ZQ')].sort_values('date')
    assert len(x) == 15
    band = x.loc[x.d03_priced_pct.between(70, 100)]
    assert len(band) == 9 and band.d03_fx_1_pct.lt(0).all()
    fig, label, box = canvas(9.6, '03     /     STERLING',
        'Sterling fell by day +1 on all nine hikes priced at 70–100%',
        'GBP/USD, %. Five-close run-up to the last 17:00 NY mark before the meeting. Each outcome starts at that same pre mark.')
    xslots = [1.28, 3.03, 4.53, 6.39, 8.8, 10.76, 12.65]
    for pos, name in zip(xslots, ['DECISION', 'MOVE, BP', 'PRICED', 'RUN-UP', 'DAY 0', 'DAY +1', 'DAY +5']):
        label(pos, 1.86, name, 10, MUTED, True, 'center')
    for j, r in enumerate(x.itertuples()):
        y = 2.31 + j*.414
        if j%2 == 0:
            box(.4, y-.197, 13.2, .395, FOG)
        label(xslots[0], y, r.date, 11.1, INK, False, 'center')
        label(xslots[1], y, f'+{int(r.delivered_bp)}', 11, INK, False, 'center')
        label(xslots[2], y, f'{r.d03_priced_pct:.1f}%', 11,
              INK if r.d03_priced_pct <= 100 else MUTED, r.d03_priced_pct <= 100, 'center')
        for i, val in enumerate([r.d03_fx_5d_pct, r.d03_fx_0_pct, r.d03_fx_1_pct, r.d03_fx_5_pct]):
            pos = xslots[i+3]
            shade = CMAP(Normalize(-3.3, 3.3, clip=True)(-val))
            box(pos-.876, y-.192, 1.752, .383, shade)
            label(pos, y, point(val, 2), 11.1, 'white' if abs(val) > 2.20 else INK, i == 2, 'center')
    label(.46, 8.72, 'D03 BoE 1m OIS less known SONIA, divided by the delivered hike. 2 Nov 2017–5 Nov 2026. The 70–100% band is in bold.', 10.2, MUTED)
    label(.46, 9.08, 'Day 0 is the first close after the announcement. +1 and +5 add one and five observed sessions. Other news is included.', 10.2, MUTED)
    export(fig, 'boe.png')


def neighbour_chart(n):
    pool = n[n.scenario == 'unknown']
    boe = pool[pool.event.eq('BoE') & pool.date.eq('2026-12-17')]
    assert len(boe) == 10 and boe.action.eq('hold').all()
    fig, label, box = canvas(8.5, '04     /     SIMILAR SETUPS',
        'The ten closest BoE meetings were all holds',
        'Home FX % at +1. ' + PLUS_ONE)
    for x, name in [(.45, 'TARGET'), (3.03, 'HIKES'), (4.33, 'FALLS'), (5.6, 'MEDIAN'), (9.89, 'TEN OBSERVED MOVES  (%)')]:
        label(x, 1.85, name, 10, MUTED, True, 'left' if x == .45 else 'center')
    limit = int(np.ceil(pool.fx_1_pct.abs().max()))
    def xpos(v):
        return 9.96 + 3.3 * v / limit
    for k in range(-limit, limit+1):
        box(xpos(k), 2.09, .015, 4.58, '#8da1ae' if k == 0 else LIGHT)
        label(xpos(k), 6.91, f'{k}', 9, MUTED, False, 'center')
    for j, ((event, day), g) in enumerate(pool.groupby(['event', 'date'], sort=False)):
        y = 2.31 + .515*j
        label(.45, y, f'{event}   {pd.Timestamp(day):%d %b %y}', 11.3, INK, j < 3)
        label(3.03, y, str(g.action.eq('hike').sum()), 11.3, INK, False, 'center')
        label(4.33, y, f'{(g.fx_1_pct < 0).sum()}/10', 11.3, INK, True, 'center')
        label(5.6, y, point(g.fx_1_pct.median(), 2), 11.3, INK, False, 'center')
        tracks = []
        for r in g.sort_values('fx_1_pct').itertuples():
            x = xpos(r.fx_1_pct)
            for lane in (0, -1, 1, -2, 2, -3, 3):
                if all(abs(x-x1) > .12 or lane != lane1 for x1, lane1 in tracks):
                    break
            tracks.append((x, lane))
            label(x, y + lane*.095, '●', 8.7, RUST if r.fx_1_pct < 0 else SEA, False, 'center')
    label(.46, 7.42, '2000–16 Dec 2026  •  One dot per historical decision. By +1, red is down and green is flat or up. Hikes are counted after selection.', 10, MUTED)
    label(.46, 7.79, 'Known state and pricing only. Unknown surprise omitted. Later meetings use a provisional snapshot. Nearest ten need not be close.', 10, MUTED)
    label(.46, 8.12, 'BoE and ECB share the 17 Dec window. The 18 Dec BoJ window includes Japanese CPI. Historical dates and distances are in nearest.csv.', 9.7, MUTED)
    export(fig, 'nearest.png')


def release_chart(s):
    data = s[(s['sample'] == 'release') & s.horizon.eq(1) & s.feature.eq('fx_5d_pct')]
    data = data.sort_values(['hit_gap_pp', 'group'])
    assert len(data) == 24 and data.hit_gap_pp.abs().max() < 30
    clocks = {'17 NY': '17:00 NY', 'H.10 noon NY': '12:00 NY',
              'DXY daily proxy': 'DXY daily', 'ECB 14:15 Frankfurt': '14:15 Frankfurt'}
    fig, label, box = canvas(12.38, '05     /     CPI AND LABOUR',
        'The prior week points in opposite directions across releases',
        'Home FX down by +1. Last mark strictly before release → one observed session after the first strictly later mark.')
    label(.46, 1.83, 'INDICATOR', 10, MUTED, True)
    label(2.77, 1.83, 'MARK', 10, MUTED, True)
    label(5.46, 1.83, 'UP WEEK', 10, INK, True, 'center')
    label(7.45, 1.83, 'FLAT OR DOWN', 10, INK, True, 'center')
    label(11.03, 1.83, 'UP LESS OTHER   (PP)', 10, INK, True, 'center')
    mid, step = 11.03, .062
    for i, r in enumerate(data.itertuples()):
        y = 2.26 + .37*i
        if i % 2 == 0:
            box(.4, y-.18, 13.21, .36, FOG)
        label(.46, y, r.group.replace('_', ' '), 10.6, INK, r.group in ('US_NFP', 'AU_CPI_Q'))
        label(2.77, y, clocks[r.clock], 10, MUTED)
        for x, side in [(5.46, 'yes'), (7.45, 'no')]:
            n, down = getattr(r, side+'_n'), getattr(r, side+'_down')
            label(x, y, f'{down}/{n}    {100*down/n:.1f}%', 10.8, INK, False, 'center')
        v = r.hit_gap_pp
        color = RUST if v > 0 else SEA
        x = mid + step*v
        box(min(mid, x), y-.088, abs(step*v), .176, color)
        label(x + np.sign(v)*.08, y, point(v), 10, color, True, 'left' if v > 0 else 'right')
    box(mid-.006, 2.03, .012, 8.96, '#91a4af')
    label(.46, 11.37, 'Five observed marks ending at the pre-release mark. Red means more falls after a rise, green means fewer. Same releases can share a window.', 9.6, MUTED)
    label(.46, 11.78, 'C03 calendar, 1 Jan 2012–14 Dec 2026  •  C12 simple returns. H.10 at noon NY, ECB at 14:15 Frankfurt. No GDP in the source table.', 9.8, MUTED)
    export(fig, 'releases.png')


if __name__ == '__main__':
    splits = read('splits.csv')
    week_chart(splits)
    grid_chart(splits)
    boe_chart(read('events.csv'))
    neighbour_chart(read('nearest.csv'))
    release_chart(splits)
