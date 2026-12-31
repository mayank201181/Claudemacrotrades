"""Plot the two distinct questions: first passage and fixed-horizon returns."""
import common
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from t01_study import OUT


def create():
    data = pd.read_csv(OUT / 't01_cases.csv')
    p = data.query("market=='SPX' and mode=='C' and fall==10 and bounce_rule==50")
    live = pd.read_csv(OUT / 't01_today.csv').query("mode=='C'").iloc[0]
    forward = pd.read_csv(OUT / 't01_forward.csv')
    base = forward.query("market=='SPX' and mode=='C' and split=='trend' and bucket=='AA' and sessions==63").iloc[0]
    resolved = p.dropna(subset=['high_first'])
    y = np.arange(len(p)+1)
    day_labels = p.signal.str.replace('-', '·').tolist() + ['Dec 30 update']
    pa = np.r_[p.p_A, live.p_A] * 100
    pc = np.r_[p.p_C_asof, live.p_C_asof] * 100
    ink, blue, teal, red, gray = '#162638', '#185D9E', '#087461', '#B54330', '#51657A'
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11, 'text.color': ink,
                         'axes.labelcolor': ink, 'xtick.color': gray, 'ytick.color': ink})
    fig = plt.figure(figsize=(13.25, 7.35), dpi=154)
    left = fig.add_axes([.165, .195, .40, .55])
    right = fig.add_axes([.675, .195, .29, .55])
    fig.text(.028, .947, '01   /   S&P 500     •     FIRST BOUNCE BREAKOUT     /     1950 – 30 DEC 2026',
             fontsize=10.3, color=blue, weight='bold')
    fig.text(.028, .883,
             f'{int(resolved.high_first.sum())} records first in {len(resolved)} races. Distances alone implied {resolved.p_A.sum():.2f}.',
             fontsize=21, weight='bold')
    fig.text(.028, .84,
             'The live setup started with less favourable odds than any of the nine resolved cases.',
             fontsize=12, color=gray)
    for ax in (left, right):
        ax.set_ylim(len(y)-.48, -.52)
        ax.set_yticks(y)
        ax.spines[:].set_visible(False)
        ax.tick_params(axis='both', length=0, labelsize=10.5, pad=7)
        ax.axhspan(8.50, 10.48, color='#EAF2FA', zorder=-2)
        ax.grid(axis='x', color='#DBE3EB', linewidth=.7, zorder=-1)
        ax.set_axisbelow(True)
    left.set_yticklabels(day_labels)
    left.set_xlim(39, 102)
    left.set_xticks(range(40,101,10), [f'{q}%' for q in range(40,101,10)])
    right.set_xlim(-15.5, 17.5)
    right.set_xticks(range(-15,16,5), [f'{q}%' for q in range(-15,16,5)])
    right.set_yticklabels([])
    for j, (a,c) in enumerate(zip(pa, pc)):
        offset = .155 if abs(a-c) < 1.7 else 0
        left.plot([a,c], [j-offset,j+offset], color='#A8B8CC', lw=2.2)
        left.scatter([a], [j-offset], s=57, color=ink, edgecolors='white', linewidth=.7, zorder=3)
        left.scatter([c], [j+offset], s=51, color=blue, edgecolors='white', linewidth=.7, marker='D', zorder=4)
        outcome = 'HIGH' if j < len(p) and p.iloc[j].race == 'high' else 'LOW' if j < len(p) and p.iloc[j].race == 'low' else 'OPEN'
        left.text(1.035, j, outcome, color={'HIGH':teal, 'LOW':red, 'OPEN':blue}[outcome],
                  va='center', transform=left.get_yaxis_transform(), fontsize=9.7, weight='bold')
    right.axvline(0, color=ink, lw=.8)
    right.axvline(base.ordinary_mean_net_pct, color=gray, dashes=(3,3), lw=1.4)
    for j, val in enumerate(p.net_63_pct):
        if np.isfinite(val):
            color = teal if val >= 0 else red
            right.barh(j, val, height=.53, color=color)
            right.text(val + (.48 if val >= 0 else -.48), j, f'{val:+.1f}',
                       color=color, va='center', ha='left' if val >= 0 else 'right', fontsize=10,
                       bbox=dict(facecolor='white', edgecolor='none', pad=.6))
    right.text(.5, 9.50, 'Pending  •  same episode', va='center', ha='center',
               transform=right.get_yaxis_transform(), color=blue, fontsize=10.3,
               bbox=dict(facecolor='#EAF2FA', edgecolor='none', pad=4))
    fig.text(.028, .771, 'Signal close', fontsize=11, weight='bold')
    fig.text(.165, .771, 'Probability of a record before a lower low', weight='bold')
    fig.text(.675, .771, 'Net price return at +63 sessions', weight='bold')
    marks = [Line2D([], [], ls='', marker='o', color=ink, label='Driftless log walk'),
             Line2D([], [], ls='', marker='D', color=blue, label='Same barriers on prior paths'),
             Line2D([], [], ls='--', color=gray,
                    label=f'Above both means at entry  {base.ordinary_mean_net_pct:+.2f}%  (n={int(base.ordinary_n):,})')]
    fig.legend(handles=marks, loc='lower left', bbox_to_anchor=(.021,.074),
               frameon=False, fontsize=10, ncol=3, handlelength=1.6, columnspacing=2.7)
    fig.text(.028, .050,
             'Close above first bounce after a ≥10% fall, >50% recovery and undercut. Race has no time limit. Prior paths resolved by each row date.',
             fontsize=9.6, color=gray)
    fig.text(.028, .023,
             'Right panel uses 5 bp round trip and ordinary closes above SMA50 and SMA200. Yahoo Finance ^GSPC through 30 Dec 2026. THIN sample.',
             fontsize=9.6, color=gray)
    fig.savefig(common.D / 'charts/t01_race.png', facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    create()
