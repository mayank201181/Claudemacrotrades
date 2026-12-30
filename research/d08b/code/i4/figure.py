"""Item 4. Completed crosses and the current 5% path have different endpoints."""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from events import complete

NAVY, TEAL, BRICK = '#18314b', '#086f6b', '#b34b32'
MUTED, GRID = '#4d6378', '#d9e3e8'


def chart(y, e, destination):
    done = complete(e).sort_values(['level_bp', 'ix'])
    five = e[e.level_bp.eq(500) & e['sample'].isin(['fit', 'holdout', 'open'])]
    assert len(done) == 9 and len(five) == 4
    fig = plt.figure(figsize=(13.4, 6.05), facecolor='white')
    left = fig.add_axes([.168, .21, .31, .565])
    right = fig.add_axes([.563, .21, .407, .565])
    for ax in [left, right]:
        ax.tick_params(colors=MUTED, labelsize=10.5, length=0, pad=7)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
    amount = done.loc[done.level_bp == 450, 'long20'].sum()
    fig.text(.028, .918, f'4.50% accounts for {amount:g} of the {done.long20.sum():g} bp gained across nine signals',
             fontsize=19, weight='bold', color=NAVY)
    fig.text(.029, .861, 'US 10y CMT  ·  bp gained by long duration from D+1  ·  positive when yields fall  ·  before costs and financing',
             fontsize=11.5, color=MUTED)
    fig.text(.029, .798, 'Completed signals at D+20', fontsize=12, weight='bold', color=NAVY)
    fig.text(.562, .798, '5.00% crossings through 21 Dec 2026', fontsize=12, weight='bold', color=NAVY)

    rows = np.array([0, 1, 2.5, 3.5, 4.5, 5.5, 7, 8, 9])
    left.set(yticks=rows, yticklabels=[], xticks=[-10, 0, 10, 20, 30, 40],
             xlim=(-20, 47), ylim=(9.6, -.6))
    left.grid(axis='x', color=GRID, linewidth=.65)
    left.axvline(0, color=MUTED, lw=1)
    for k, ((date, ev), at) in enumerate(zip(done.iterrows(), rows)):
        if k in [0, 2, 6]:
            left.text(-.45, at, f'{ev.level_bp/100:.2f}%', va='center',
                      transform=left.get_yaxis_transform(), fontsize=10.7, weight='bold', color=NAVY)
        left.text(-.012, at, date.strftime('%d %b %Y'), va='center', ha='right',
                  transform=left.get_yaxis_transform(), fontsize=10.1, color=MUTED)
        value = ev.long20
        color = BRICK if value < 0 else TEAL if ev.level_bp == 450 else NAVY
        left.barh(at, value, color=color, height=.61)
        left.text(value+1.2*np.sign(value), at, f'{value:+g}', fontsize=10.5, va='center',
                  ha='left' if value > 0 else 'right', weight='bold', color=color)
    left.set_xlabel('Yield decline, bp', fontsize=10.5, color=MUTED, labelpad=9)

    right.grid(axis='y', color=GRID, lw=.65)
    right.axhline(0, color=MUTED, lw=1)
    right.set(ylim=(-20, 32), xlim=(.8, 25), xticks=[1, 5, 10, 14, 20],
              yticks=[-20, -10, 0, 10, 20, 30])
    right.set_xlabel('CMT marks after signal', fontsize=10.5, color=MUTED, labelpad=9)
    for (date, row), color, dash in zip(five.iterrows(),
                                       [MUTED, NAVY, BRICK, TEAL],
                                       ['--', ':', '-.', '-']):
        now = row['sample'] == 'open'
        moves = (row.entry_bp - y.loc[row.entry:].iloc[:20]*100).round().to_numpy()
        j = np.arange(1, len(moves)+1)
        right.plot(j, moves, color=color, ls=dash, lw=3.2 if now else 2.1)
        right.scatter(j[-1], moves[-1], s=51 if now else 29, color=color, zorder=4,
                      edgecolor='white', linewidth=.7)
        label = date.strftime('%b %Y')
        if now:
            right.text(j[-1]+.45, moves[-1], f'{label}\n{moves[-1]:+g} bp',
                       color=TEAL, weight='bold', ha='left', va='center', fontsize=10.4)
        else:
            right.text(20.5, moves[-1], label, va='center', color=color, fontsize=10.2)
    fig.text(.029, .04, 'Source   Federal Reserve H.15 and US Treasury through 21 Dec 2026. Dates identify signals. The 1 Dec path remains open.',
             color=MUTED, fontsize=10.5)
    fig.savefig(destination, dpi=166, facecolor='white')
    plt.close(fig)
