"""Paired returns with the same endpoint, varying only the information at entry."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

from common import fmt
from public_us import ROOT

NAVY, TEAL, AMBER, MUTED = '#142D48', '#007971', '#B75D09', '#456077'


def draw(noon, ny):
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor='white')
    axis = [fig.add_axes([x, .203, .35, .515]) for x in (.206, .610)]
    fig.text(.034, .936, 'KOREA   /   FX                                    17 DEC 2026',
             fontsize=10, fontweight='bold', color=TEAL)
    fig.text(.034, .875, 'USD/KRW was lower at +5 in 5 of 6 cases, only 2 after confirmation',
             fontsize=20, fontweight='bold', color=NAVY)
    fig.text(.034, .825, 'Each pair ends at the same FX mark. A negative return means a stronger won.',
             fontsize=12, color=MUTED)
    handles = [Line2D([], [], marker=m, color=c, ms=8, ls='', label=s)
               for m, c, s in [('o', TEAL, 'From the last sell day (0)'),
                               ('D', AMBER, 'From the next session (+1), after flows turned')]]
    fig.legend(handles=handles, loc='center left', bbox_to_anchor=(.024, .774),
               frameon=False, ncol=2, handletextpad=.25, columnspacing=2,
               fontsize=10.5, labelcolor=NAVY)
    dates = [f'{d:%d %b %Y}' for d in noon.index]
    labels = dates + ['Median', f'{ny.index[0]:%d %b %Y}']
    y = np.arange(len(labels), dtype=float)
    y[-1] += .45
    for ax, h, lim, ticks in zip(axis, [5, 20], [(-4, 3), (-7, 14)],
                                 [range(-4, 4), range(-6, 15, 3)]):
        a, b = f'fx{h}', f'fx1to{h}'
        pts = pd.concat([noon[[a, b]], noon[[a, b]].median().to_frame().T,
                         ny[[a, b]]], ignore_index=True)
        ax.set_ylim(y[-1]+.47, -.55)
        ax.set_xlim(*lim)
        ax.set_xticks(list(ticks))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:g}%'.replace('-', '−')))
        ax.tick_params(axis='both', labelsize=10, length=0, pad=7, colors=MUTED)
        ax.set_yticks([])
        ax.set_axisbelow(True)
        ax.grid(axis='x', color='#D9E4EC', linewidth=.7)
        ax.axvline(0, color=MUTED, lw=1.15)
        ax.axhspan(y[-2]-.46, y[-2]+.46, color='#EAF5F4', zorder=-2)
        ax.axhline(y[-1]-.75, color='#C5D4DF', lw=.9)
        for j, (r0, r1) in enumerate(pts.itertuples(index=False, name=None)):
            ax.plot([r0, r1], [y[j]-.115, y[j]+.115], lw=1.8, c='#92A5B5', zorder=2)
            if j == len(pts) - 2:
                for val, color, side in [(r0, TEAL, -1), (r1, AMBER, 1)]:
                    ax.annotate(f'{fmt(val)}%', (val, y[j]+side*.115),
                                xytext=(side*9, 0), textcoords='offset points',
                                va='center', ha='left' if side > 0 else 'right',
                                color=color, weight='bold', fontsize=10)
        for key, shift, marker, color in [(a,-.115,'o',TEAL), (b,.115,'D',AMBER)]:
            ax.scatter(pts[key], y+shift, marker=marker, s=62 if marker == 'o' else 48,
                       facecolor=color, edgecolor='white', lw=.75, zorder=3)
        ax.set_title(f'USD/KRW through mark +{h}', loc='left', y=1, pad=5,
                     color=NAVY, fontsize=12, fontweight='bold')
        for spine in ax.spines.values():
            spine.set_visible(False)
    for j, (v, label) in enumerate(zip(y, labels)):
        pos = fig.transFigure.inverted().transform(axis[0].transData.transform((0, v)))[1]
        fig.text(.034, pos, '17:00' if j == len(labels)-1 else 'H.10',
                 color=MUTED, va='center', fontsize=9)
        fig.text(.09, pos, label, fontsize=10.5, color=NAVY, va='center',
                 weight='bold' if j == len(labels)-2 else 'normal')
    fig.text(.034, .105, 'Last day of ≥8 straight sessions of foreign KOSPI sales, with KRW up ≥1%. '
             'The next KRX session identifies the final sale.', fontsize=10.3, color=NAVY)
    fig.text(.034, .063, 'Fed H.10 noon NY · 4 May 2000–11 Dec 2026, n=6.  '
             'Yahoo 17:00 NY · 25 Dec 2024–17 Dec 2026, n=1 shown separately.',
             color=MUTED, fontsize=9.8)
    fig.text(.034, .027, 'Flow sources · KOSPI investor workbook and Daum/KRX public mirrors.  '
             '17 Dec is still open and excluded from past outcomes.', color=MUTED, fontsize=9.8)
    fig.savefig(ROOT / 'charts' / 't06_korea.png')
    plt.close(fig)
