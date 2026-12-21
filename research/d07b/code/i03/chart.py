"""Plot direct entry returns and the exact conditional placebo distribution."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

NAVY, TEAL, BRICK = '#172F49', '#007D72', '#B44B36'
MUTED, GRID, BLUE = '#4B6275', '#DCE4EA', '#56758E'
ROOT = Path(__file__).resolve().parents[2]


def plot():
    out = ROOT / 'i03'
    event = pd.read_csv(out / 'events.csv', parse_dates=['entry'])
    main = event.query("variant == 'gold_up63' and era == 'main'").sort_values('entry')
    history = event.query("variant == 'gold_up63' and era == 'pre'")
    histogram = pd.read_csv(out / 'matched_histogram.csv')
    exact = pd.read_csv(out / 'matched_exact.csv').iloc[0]
    actual, expected = exact.mean_pct, exact.exact_null_mean_pct
    fig = plt.figure(figsize=(12.5, 6.45), dpi=126, facecolor='white')
    fig.text(.035, .921, 'Gold gained in all five holdout windows', fontsize=20,
             color=NAVY, weight='bold')
    fig.text(.035, .863, 'US 10y real yield up over 63 observations   ·   Nearby gold from the last close '
             'before 22 Dec to the final January close, after costs', color=MUTED, fontsize=10.6)
    fig.add_artist(Line2D([.035, .965], [.822, .822], lw=.8, color=GRID))
    fig.add_artist(Line2D([.035, .965], [.17, .17], lw=.8, color=GRID))
    fig.add_artist(Line2D([.545, .545], [.209, .775], lw=.8, color=GRID))
    ax = fig.add_axes([.068, .29, .45, .382])
    null = fig.add_axes([.575, .29, .382, .382])
    for a in [ax, null]:
        a.tick_params(axis='both', labelsize=8.4, length=0, pad=6, colors=MUTED)
        a.spines[:].set_visible(False)
        a.set_axisbelow(True)
    fig.text(.035, .757, 'Return by December entry year', color=NAVY, fontsize=12.8, weight='bold')
    fig.text(.035, .706, 'In sample     9 gains / 10', color=BLUE, fontsize=9.5, weight='bold')
    fig.text(.356, .706, 'Holdout     5 gains / 5', color=TEAL, fontsize=9.5, weight='bold')
    held = main['sample'].eq('holdout').to_numpy()
    x = np.arange(len(main)) + .55 * held
    y = main.net.to_numpy()
    edge = x[~held].max() + .775
    ax.set(xlim=(-.7, x[-1]+.7), ylim=(-5.2, 18))
    ax.set_yticks([-5, 0, 5, 10, 15])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, i: f'{v:g}%'.replace('-', '−')))
    ax.set_xticks(x, main.entry.dt.strftime('’%y'))
    ax.axvspan(edge, x[-1]+.7, color='#EFF8F6', lw=0, zorder=0)
    ax.grid(axis='y', color=GRID, linewidth=.75)
    ax.axhline(0, color='#8EA2B2', lw=1)
    ax.bar(x, y, width=.63, color=np.where(y <= 0, BRICK, np.where(held, TEAL, BLUE)))
    # The thin 2012 gain is easy to miss next to the much larger moves.
    i = int(np.abs(y).argmin())
    ax.text(x[i]-.23, y[i]+.65, f'{y[i]:+.2f}%', ha='center', color=BLUE, fontsize=8.2, weight='bold')
    hi = main.z21.gt(1).to_numpy()
    ax.scatter(x[hi], y[hi]+1, marker='D', s=15, c=NAVY, zorder=5)
    ax.text(.007, -.226, '◆  Gold’s 21-session z-score exceeded +1 at entry',
            transform=ax.transAxes, color=MUTED, fontsize=9)
    fig.text(.575, .757, 'Matched December alternatives', color=NAVY, fontsize=12.8, weight='bold')
    fig.text(.575, .706, 'Distribution of five-window means, 2017–25', color=MUTED, fontsize=9.5)
    width = histogram.upper - histogram.lower
    density = histogram['count'] / width / exact.combinations
    height = density.max()
    null.set(xlim=(-4, 14), ylim=(0, 1.45*height))
    null.set_xticks([-4, 0, 4, 8, 12])
    null.xaxis.set_major_formatter(FuncFormatter(lambda v, i: f'{v:g}%'.replace('-', '−')))
    null.set_yticks([])
    null.axhline(0, color='#8EA2B2', lw=1)
    null.bar(histogram.lower, density, width=width, align='edge', lw=0,
             color=np.where(histogram.lower >= actual - 1e-10, TEAL, '#BDCEDC'))
    null.axvline(expected, ymax=.805, color=BLUE, ls='--', lw=1.45)
    null.axvline(actual, ymax=.805, color=TEAL, lw=1.75)
    null.text(expected-.33, height*1.13, f'Matched mean\n+{expected:.2f}%', ha='right', va='bottom',
              color=BLUE, fontsize=9.3, weight='bold')
    null.text(actual+.33, height*1.13, f'Holdout\n+{actual:.2f}%', ha='left', va='bottom',
              color=TEAL, fontsize=9.3, weight='bold')
    null.text(.02, -.226, f'{100*exact.exact_p:.2f}% of all matched sets reached the holdout mean',
              transform=null.transAxes, fontsize=9, color=TEAL, weight='bold')
    fig.text(.035, .11, f'Earlier proxy, 1975–99     {(history.net>0).sum()}/{len(history)} gains, '
             f'{history.net.median():.2f}% median.  London PM gold and nominal yields less lagged inflation.'
             .replace('-', '−'), color=NAVY, fontsize=10, weight='bold')
    fig.text(.035, .055, f'GC=F includes roll gaps.  The {int(exact.combinations):,} matched sets use '
             f'{int(exact.dates)} dates with overlapping windows.  Sources and controls in item 3, 21 Dec 2026.',
             color=MUTED, fontsize=8.9)
    fig.savefig(ROOT / 'charts' / 'i03.png', dpi=126, metadata={'Title': 'Gold and the December calendar'})
    plt.close(fig)


if __name__ == '__main__':
    plot()
