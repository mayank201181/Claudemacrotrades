"""The same historical date can meet both screens. Show the overlaps and tails."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

from common import fmt

NAVY, TEAL, AMBER, MUTED = '#142D48', '#007971', '#B75D09', '#456077'
GRID, GRAY = '#DCE5EB', '#8096AF'
DEST = Path(__file__).resolve().parents[1] / 'charts'


def canvas(tag, title, sub):
    fig = plt.figure(figsize=(13.6, 7.25), dpi=130, facecolor='white')
    fig.text(.045, .936, tag, color=TEAL, size=11.3, weight='bold')
    fig.text(.955, .936, '17 DEC 2026    /    NEW YORK CLOSE', color=MUTED, size=10.7, ha='right')
    fig.text(.045, .862, title, color=NAVY, weight='bold', size=21)
    fig.text(.045, .81, sub, color=MUTED, size=12)
    return fig


def style(ax, grid='x'):
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=MUTED, pad=8, labelsize=10.3)
    ax.spines[:].set_visible(False)
    ax.grid(axis=grid, color=GRID, lw=.8)


def finish(fig, file, note, source):
    fig.text(.045, .105, note, size=11.4, color=NAVY)
    fig.text(.045, .05, source, size=10.1, color=MUTED)
    DEST.mkdir(exist_ok=True)
    fig.savefig(DEST / file)
    plt.close(fig)


def strip(ax, rows, limits, ticks):
    """Deterministic vertical offsets only. No jitter on the return axis."""
    style(ax)
    ax.set_xlim(*limits)
    ax.set_xticks(ticks)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:g}%'))
    ax.axvline(0, color=GRAY, lw=1.2)
    ax.set(yticks=[], ylim=(-.5, 1.55))
    for i, (key, s, color) in enumerate(rows):
        s = s.dropna().sort_values()
        y = 1 - i
        offsets = [((k * 5 % 11) - 5) * .041 for k in range(len(s))]
        ax.scatter(s, np.array(offsets) + y - .08, s=38, edgecolor='white',
                   color=color, linewidth=.55, alpha=.8, zorder=3)
        mid = s.median()
        ax.plot([mid, mid], [y - .38, y + .20], lw=2.8, color=NAVY, zorder=4)
        ax.text(0, y + .32, f'{key}   ·   n={len(s)}', transform=ax.get_yaxis_transform(),
                ha='left', color=color, size=11.3, weight='bold')
        ax.text(1, y + .32, f'{fmt(mid)}% median', transform=ax.get_yaxis_transform(),
                ha='right', color=NAVY, size=11.3, weight='bold')


def spx_chart(h):
    tight, wide = h[h.hy_bp < 0], h[h.hy_bp > 0]
    assert len(tight) + len(wide) == len(h)
    fig = canvas('04    /    S&P 500 AND TREASURIES', 'SPX gave back more rallies when HY spreads widened',
                 f'{len(h)} earlier sessions since 1990 with SPX up ≥2.5% and the US 10y yield up ≥8bp. Grouped by same-day US HY OAS.')
    fig.text(.045, .702, 'SPX closed back at or below its prior close', size=13, color=NAVY, weight='bold')
    fig.text(.545, .702, 'SPX return from day 0 close to +20', size=13, color=NAVY, weight='bold')
    ax = fig.add_axes([.081, .245, .395, .406])
    style(ax, grid='y')
    ax.set(xlim=(0, 24), ylim=(-2, 78), xticks=[0, 5, 10, 15, 20], yticks=[0, 20, 40, 60])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:g}%'))
    ax.set_xlabel('Subsequent SPX closes, cumulative share', size=10.9, color=MUTED, labelpad=8)
    for label, group, color in [('Wider', wide, AMBER), ('Tighter', tight, TEAL)]:
        count = [int((group.first_touch <= k).sum()) for k in range(21)]
        y = 100 * np.array(count) / len(group)
        ax.step(range(21), y, color=color, lw=2.6, where='post')
        ax.scatter([5, 20], y[[5, 20]], color=color, edgecolor='white', s=66, zorder=4)
        ax.text(20.7, y[-1], f'{count[-1]}/{len(group)}', color=color, va='center', size=11.5, weight='bold')
        ax.text(5, y[5] + 5, f'{count[5]}/{len(group)}', color=color, size=10.7, weight='bold', ha='center')
    strip(fig.add_axes([.545, .245, .408, .406]),
          [('Wider', wide.f20, AMBER), ('Tighter', tight.f20, TEAL)], (-28, 18), [-25, -15, -5, 0, 5, 15])
    finish(fig, 't04_stocks.png',
           f'{(wide.index.year == 2008).sum()} of {len(wide)} widening dates were in 2008. Across all dates the +20 median was {fmt(h.f20.median())}%, but the mean was {fmt(h.f20.mean())}%.',
           'S&P DJI via Yahoo Finance  ·  Fed H.15 and US Treasury  ·  ICE BofA US High Yield OAS via FRED archives  ·  17 Dec OAS pending')


def sox_chart(h):
    tight, other = h[h.hy_bp < 0], h[h.hy_bp >= 0]
    assert len(tight) + len(other) == len(h)
    fig = canvas('05    /    SEMICONDUCTORS', 'SOX rallies held up better when HY spreads tightened',
                 f'{len(h)} earlier SOX gains ≥7% since 2000. Simple returns from the jump close to the indicated SOX close. Latest HY change pending.')
    fig.text(.045, .702, 'Median SOX return by same-day HY OAS', size=13, color=NAVY, weight='bold')
    fig.text(.545, .702, 'SOX returns to +20 by joint screen', size=13, color=NAVY, weight='bold')
    ax = fig.add_axes([.088, .247, .39, .393])
    style(ax)
    ax.set(xlim=(-12, 10), ylim=(-.5, 2.7), xticks=[-10, -5, 0, 5, 10])
    ax.set_yticks([2, 1, 0], ['+5', '+20', '+60'])
    ax.axvline(0, color=GRAY, lw=1.25)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:g}%'))
    for label, group, color, dy in [('Tighter', tight, TEAL, .16), ('Flat or wider', other, AMBER, -.16)]:
        vals = [group[f'f{k}'].dropna() for k in (5, 20, 60)]
        centers = np.array([2., 1., 0.]) + dy
        ax.barh(centers, [s.median() for s in vals], color=color, height=.245)
        for y, s in zip(centers, vals):
            m = s.median()
            ax.text(m + np.sign(m) * .27, y, f'{fmt(m)} ({len(s)})', color=color, size=10.4,
                    weight='bold', va='center', ha='right' if m < 0 else 'left')
        ax.text(.06 if dy > 0 else .29, .945, '■  ' + label, transform=ax.transAxes,
                color=color, weight='bold', size=10.7)
    strip(fig.add_axes([.545, .247, .408, .405]),
          [('SPX + rates too', h.loc[h.also_spx, 'f20'], TEAL),
           ('SOX only', h.loc[~h.also_spx, 'f20'], MUTED)], (-40, 28), [-40, -30, -20, -10, 0, 10, 20])
    finish(fig, 't05_semis.png',
           f'Joint days also had SPX ≥+2.5% and 10y ≥+8bp. {(h.index.year <= 2002).sum()} of {len(h)} jumps came in 2000–02. The 23 Nov 2026 jump has only +5.',
           'Nasdaq and S&P DJI via Yahoo Finance  ·  Fed H.15 and US Treasury  ·  ICE BofA via FRED archives  ·  Counts in parentheses')
