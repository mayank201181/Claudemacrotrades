"""Rebuild the item 2 figure offline from the event and summary ledgers."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'i02'
NAVY, TEAL, RED = '#172F49', '#007D72', '#B44B36'
LABEL, GRID = '#52687D', '#DADFE7'


def design(ax, ticks):
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_axisbelow(True)
    ax.set_xticks(ticks)
    ax.grid(axis='x', color=GRID, lw=.65)
    ax.axvline(0, color='#8094A5', lw=1.15, zorder=1)
    ax.tick_params(axis='both', length=0, pad=6, labelsize=9, labelcolor=LABEL)
    ax.set_xlabel('Net return (bp)', labelpad=7, fontsize=9, color=LABEL)


def comparison(ax, summary):
    design(ax, [-40, -20, 0, 20, 40])
    ax.set_xlim(-42, 55)
    ax.set_ylim(6.75, -.8)
    labels, positions = [], []
    for k, prefix in enumerate(('dxy_daily', 'basket_ny17', 'eurusd_ny17')):
        for horizon in (10, 20):
            y = k + (4 if horizon == 20 else 0)
            positions.append(y)
            labels.append(['DXY daily', 'DXY basket 17:00', 'EURUSD 17:00'][k])
            v = f'{prefix}_{horizon}'
            for delta, sample, color in [(-.186, 'is', TEAL), (.186, 'holdout', RED)]:
                x = 100 * summary.at[(v, sample), 'mean']
                ax.barh(y + delta, x, .29, color=color, zorder=2)
                ax.text(x + np.sign(x) * 1.3, y + delta, f'{x:+.1f}'.replace('-', '−'),
                        fontsize=9.1, color=color, fontweight='bold',
                        va='center', ha='left' if x > 0 else 'right')
    ax.set_yticks(positions, labels)
    for horizon, y in [(10, -.67), (20, 3.33)]:
        v = f'dxy_daily_{horizon}'
        n, h = [summary.at[(v, k), 'n'] for k in ('is', 'holdout')]
        ax.text(-.334, y, f'T+{horizon}     {n} in sample  /  {h} held out',
                transform=ax.get_yaxis_transform(), color=NAVY, va='center', fontsize=9.6,
                weight='bold', bbox=dict(facecolor='white', edgecolor='none', pad=1.5))
    return [Patch(color=TEAL, label='In sample'), Patch(color=RED, label='Holdout')]


def stopped(ax, events):
    design(ax, [-300, -200, -100, 0, 100, 200])
    x = events.loc['dxy_daily_10'].copy()
    y = events.loc['dxy_daily_10_stop']
    assert x.index.equals(y.index)
    x['stopped'] = y.net
    assert x.breach.notna().sum() == 13 and len(x) == 20
    assert ((x.net > 0) & (x.stopped < 0)).sum() == 3
    ax.set_xlim(-370, 245)
    centers, labels, row = [], [], 0
    for run, r in x.groupby('run_start', sort=True):
        centers.append(row + (len(r) - 1) / 2)
        labels.append(pd.Timestamp(run).strftime('%-d %b %Y') + f'  ({len(r)})')
        if row:
            ax.axhline(row - .8, color=GRID, lw=.8)
        for _, event in r.iterrows():
            before, after = 100 * event.net, 100 * event.stopped
            ax.scatter(before, row, s=33, color=NAVY, edgecolors='white', linewidths=.5, zorder=3)
            if pd.notna(event.breach):
                ax.plot([before, after], [row, row], lw=1.6, color='#9EAEC0', zorder=2)
                ax.scatter(after, row, s=39, marker='D', color=RED, edgecolors='white',
                           linewidths=.6, zorder=4)
            row += 1
        row += .6
    ax.set_ylim(row - 1, -.75)
    ax.set_yticks(centers, labels)
    return [Line2D([], [], color=NAVY, marker='o', ls='none', label='Time exit'),
            Line2D([], [], color=RED, marker='D', ls='none', label='Daily DXY above T')]


def main():
    summary = pd.read_csv(OUT / 'summary.csv').set_index(['variant', 'sample'])
    events = pd.read_csv(OUT / 'events.csv')
    held = events[events['sample'].eq('holdout')].set_index(['variant', 'date']).sort_index()
    fig = plt.figure(figsize=(13.4, 7.1), dpi=120, facecolor='white')
    fig.text(.034, .929, 'The dollar fade failed at both closing times', fontsize=20,
             color=NAVY, weight='bold')
    fig.text(.034, .875,
             'Short DXY or long EURUSD at T+2 if daily DXY closes below T, the qualifying 52-week high.',
             fontsize=11.2, color=LABEL)
    left = fig.add_axes([.146, .205, .325, .498])
    right = fig.add_axes([.626, .205, .34, .498])
    for x, title, handles in [
            (.034, 'Mean payoff by exit, without a stop', comparison(left, summary)),
            (.526, '13 of 20 holdout trades hit the stop by T+10', stopped(right, held))]:
        fig.text(x, .799, title, color=NAVY, weight='bold', fontsize=12.4)
        fig.legend(handles=handles, ncols=2, loc='center left', bbox_to_anchor=(x, .754),
                   frameon=False, handlelength=1.1, handletextpad=.5, labelcolor=LABEL,
                   columnspacing=1.8, borderaxespad=0, fontsize=9.3)
    fig.add_artist(Line2D([.5, .5], [.177, .82], transform=fig.transFigure, lw=.85, color=GRID))
    fig.text(.034, .088, 'Entries from July 2005 to March 2022 and April 2022 to November 2026. '
             'Each right-hand row is a daily DXY trade, grouped by run start.', color=LABEL, fontsize=8.8)
    fig.text(.034, .044, 'DXY dates for all exits. New York 17:00 basket uses six FX closes. '
             'Spot spread allowance of 7.25 bp for DXY and 4.99 bp for EURUSD. Sources include Yahoo, OANDA and BIS.',
             color=LABEL, fontsize=8.8)
    fig.savefig(ROOT / 'charts' / 'i02.png', facecolor='white', metadata={'Software': 'D07b'})
    plt.close(fig)


if __name__ == '__main__':
    main()
