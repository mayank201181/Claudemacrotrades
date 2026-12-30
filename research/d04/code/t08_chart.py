"""D04 Malaysia. Keep index changes distinct from YoY contributions."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from common import fmt
from public_us import ROOT

NAVY, TEAL, AMBER, SLATE = '#142D48', '#007971', '#B75D09', '#456077'
PATH = 'charts/t08_cpi.png'


def chart(panel, terms):
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor='white')
    t = panel.iloc[-1]

    def text(x, y, label, size=11, color=NAVY, bold=False, **options):
        fig.text(x, y, label, va='center', fontsize=size, color=color,
                 weight='bold' if bold else 'normal', **options)

    def clean(ax):
        ax.spines[:].set_visible(False)
        ax.tick_params(axis='both', labelsize=10, colors=SLATE, length=0, pad=7)
        ax.set_axisbelow(True)

    text(.029, .943, f'Malaysia CPI   •   November bridge at {t.headline_fit:.1f}% headline, {t.core_fit:.1f}% core', 20, bold=True)
    text(.029, .885, 'Unsubsidised pump prices fell. The eligible RON95 price stayed flat and groceries offset part of the decline.', 12, SLATE)
    series = panel.loc['2024-12':]
    x = np.arange(len(series))
    ticks = list(range(0, len(x) - 1, 6)) + [len(x)-1]
    for i, name in enumerate(['headline', 'core']):
        bottom = .545 - i * .346
        ax = fig.add_axes([.06, bottom, .455, .223])
        clean(ax)
        ax.set_title(f'{name.title()}  ·  % YoY', loc='left', fontsize=11.5, color=NAVY, weight='bold', pad=10)
        ax.grid(axis='y', color='#DFE8EF', lw=.7)
        ax.set_xticks(ticks, [series.index[j].strftime('%b %y') for j in ticks] if i else [])
        ax.set_xlim(-.3, x[-1]+2.1)
        observed, fitted = series[f'{name}_yoy'], series[f'{name}_fit']
        ax.plot(x, observed, color=NAVY, lw=2.3, marker='o', ms=3)
        ax.plot(x, fitted, color=TEAL, ls=(0, (3, 2)), lw=1.9)
        ax.scatter(x[-1], fitted.iloc[-1], s=78, marker='D', color=AMBER, ec='white', zorder=5)
        ax.annotate(f'{fitted.iloc[-1]:.1f}', (x[-1], fitted.iloc[-1]),
                    xytext=(10, 0), textcoords='offset points', va='center', color=AMBER, weight='bold', fontsize=11)
        lo = min(observed.min(), fitted.min())
        hi = max(observed.max(), fitted.max())
        ax.set_yticks(np.arange(np.floor(lo*5)/5, hi+.16, .2))
        ax.set_ylim(lo-.09, hi+.12)
    fig.legend(handles=[Line2D([], [], color=NAVY, lw=2.3, label='DOSM'),
                        Line2D([], [], color=TEAL, lw=1.8, ls='--', label='In-sample fit'),
                        Line2D([], [], color=AMBER, lw=0, marker='D', label='Estimate')],
               loc='center', bbox_to_anchor=(.381, .8), frameon=False,
               labelcolor=SLATE, ncol=3, handlelength=1.6, handletextpad=.5, columnspacing=1.3, fontsize=10)
    text(.579, .798, 'What moves headline CPI in November', 11.5, bold=True)
    text(.579, .752, 'Contribution to October → November change, pp', 10.4, SLATE)
    labels = ['Market fuel', 'BUDI95', 'Fresh & dry', 'Packaged', 'USD/MYR', 'Seasonal', 'Total']
    bars = list(terms[['market', 'eligible', 'fresh_dry', 'packed', 'usdmyr_3m', 'Nov']]) + [terms.sum()]
    ax = fig.add_axes([.695, .198, .28, .512])
    clean(ax)
    ax.set(xlim=(-.128, .069), ylim=(6.55, -.55))
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xticks([-.1, -.05, 0, .05], ['−0.10', '−0.05', '0', '+0.05'])
    ax.grid(axis='x', color='#DFE8EF', lw=.65)
    ax.axvline(0, c=SLATE, lw=.9)
    ax.axhline(5.5, c=SLATE, lw=.8)
    for j, b in enumerate(bars):
        color = NAVY if j == 6 else AMBER if b < 0 else TEAL
        ax.barh(j, b, height=.48, color=color)
        ax.text(b + (-.003 if b < 0 else .003), j, fmt(b, 3, signed=abs(b) > .0005),
                va='center', ha='right' if b < 0 else 'left', color=color, fontsize=10.5, weight='bold')
    text(.029, .091, f'Reported WSJ median {t.wsj_median:.1f}% YoY ({int(t.wsj_n)} economists)   •   '
         'November CPI and trade due Fri 18 Dec 2026, 12:00 SGT', 11.3, TEAL, True)
    text(.029, .043, 'DOSM, Malaysia MoF, KPDN PriceCatcher and BNM via public archives. Fit covers February 2022 to October 2026 (57 months, four Novembers).', 9.5, SLATE)
    fig.savefig(ROOT / PATH, dpi=120)
    plt.close(fig)
