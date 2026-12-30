"""Render the Korea CPI chart and section from the D05 analytical tables."""
import json
import os
from pathlib import Path

os.environ.setdefault('MPLCONFIGDIR', str(Path('work/cpi/mpl').resolve()))
import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from cpi_inputs import WORK

NAVY, TEAL, RUST, GRID, GREY = '#16324f', '#007f79', '#b34727', '#dce5eb', '#4a6277'


def chart(table):
    live = table.iloc[-1]
    nov = table.iloc[-2].all_actual_yoy
    base = live.all_base_yoy
    values = [nov, base - nov, live.ex_food_energy_headline_yoy_pp, live.fresh_headline_yoy_pp,
              live.petroleum_headline_yoy_pp, live.other_food_headline_yoy_pp, live.all_estimate_yoy]
    labels = ['Nov', 'Base\nroll', 'Core', 'Fresh', 'Fuel', 'Other\nfood', 'Dec']
    assert abs(sum(values[:-1]) - values[-1]) < 1e-7
    fig, (bar, errors) = plt.subplots(1, 2, figsize=(10.8, 4.6), gridspec_kw={'width_ratios': [1.12, 1]})
    fig.subplots_adjust(left=.063, right=.977, top=.738, bottom=.216, wspace=.205)
    fig.text(.022, .913, 'Korea CPI   /   Fresh food offsets cheaper fuel', color=NAVY,
             size=16, weight='bold')
    fig.text(.022, .848, 'December 2026 estimate on the old basket    •    Through 18 Dec    •    '
             f'Headline {values[-1]:.2f}%    /    Ex food & energy {live.ex_food_energy_estimate_yoy:.2f}% y/y',
             size=10, color=GREY)
    for ax in [bar, errors]:
        ax.set_axisbelow(True)
        ax.grid(axis='y', color=GRID, lw=.7)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, colors=GREY, labelsize=9, pad=4)
    bar.set_title('Headline y/y (%) and contributions (pp)', loc='left', fontsize=10.2, color=NAVY, weight='bold')
    low = 2.32
    acc = nov
    for i, v in enumerate(values):
        end = i in [0, len(values) - 1]
        start, finish = (low, v) if end else (acc, acc + v)
        colour = NAVY if end else (TEAL if v > 0 else RUST)
        bar.bar(i, finish - start, bottom=start, width=.72, color=colour, zorder=3)
        text = f'{v:.2f}' if end else f'{v:+.2f}'
        bar.text(i, finish + (.012 if v > 0 else -.013), text, color=colour,
                 fontsize=8.5, weight='bold', ha='center', va='bottom' if v > 0 else 'top')
        if i < len(values) - 1:
            bar.plot([i + .36, i + .64], [finish, finish], color=GREY, lw=.8)
        acc = finish
    bar.set_ylim(low, 2.805)
    bar.set_yticks(np.arange(2.4, 2.81, .1))
    bar.set_xticks(range(len(values)), labels)
    errors.set_title('In-sample estimate less actual (pp)', loc='left', fontsize=10.2, color=NAVY, weight='bold')
    data = table.iloc[:-1]
    dt = data.index.to_timestamp()
    for col, lab, c in [('all_error_pp', 'Headline', TEAL), ('ex_food_energy_error_pp', 'Core', RUST)]:
        y = data[col]
        errors.plot(dt, y, color=c, linewidth=1.1, marker='.', markersize=3.3,
                    label=f'{lab} MAE {y.abs().mean():.2f}')
    errors.axhline(0, color=NAVY, lw=.8)
    errors.set_ylim(-.68, .85)
    assert data[['all_error_pp', 'ex_food_energy_error_pp']].min().min() > -.68
    assert data[['all_error_pp', 'ex_food_energy_error_pp']].max().max() < .85
    errors.set_yticks([-.6, -.4, -.2, 0, .2, .4, .6, .8])
    errors.set_xlim(pd.Timestamp('2023-01-01'), pd.Timestamp('2026-12-31'))
    errors.xaxis.set_major_locator(mdates.YearLocator())
    errors.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    errors.legend(frameon=False, fontsize=8.6, loc='upper left', labelcolor=GREY, borderaxespad=.3)
    fig.text(.023, .086, '1–18 Dec retail produce and pump means vs November. Last petrol quote held through month-end. '
             'Utility rates assumed flat.', color=GREY, size=8.6)
    fig.text(.023, .037, f'Errors use the same day-18 cut for Feb 2023–Nov 2026 (n={len(data)}, three Decembers). '
             'Sources  ECOS, KAMIS, Opinet, H.10 and Yahoo.', color=GREY, size=8.6)
    fig.savefig(Path('charts/cpi.png'), dpi=180, facecolor='white')
    plt.close(fig)


def write_report(table, events, near):
    chart(table)
    live = table.iloc[-1]
    errors = table[['all_error_pp', 'ex_food_energy_error_pp']].dropna()
    n = len(errors)
    a, c = live.all_estimate_yoy, live.ex_food_energy_estimate_yoy
    fx = events[events.asset.eq('USDKRW')]
    up, down = fx[fx.w.gt(0)], fx[fx.w.lt(0)]
    top = near[near.asset.eq('USDKRW') & near['sample'].eq('all')]
    es = errors.abs().mean()
    digest = dict(topic='Korea December CPI',
                  headline=f'31 Dec CPI bridge {a:.2f}% y/y headline and {c:.2f}% ex food and energy. Fresh food adds {live.fresh_headline_yoy_pp:.2f}pp and fuel subtracts {abs(live.petroleum_headline_yoy_pp):.2f}pp from a flat-month base.',
                  n=n,
                  caveat=f'Feb 2023–Nov 2026 in-sample MAE {es.iloc[0]:.2f}/{es.iloc[1]:.2f}pp, only three Decembers. Old basket ahead of a flagged rebase. No verified poll.',
                  assets=['USDKRW', 'KOSPI'], as_of='2026-12-18')
    (WORK / 'digest.json').write_text(json.dumps(digest, indent=2, ensure_ascii=False) + '\n')
    (WORK / 'wanted.md').write_text(
        '- **Korea CPI** — Official MODS 2025-base weights and back series, a timestamped December poll, '
        'direct KEPCO and national gas tariff notices, full diesel and produce panels, and historical 17:00 NY USDKRW. '
        'The Korean primary sites are outside the allowlist. The [public archives](code/cpi_sources.csv) carry secondary schedules and tariffs.\n')
    (WORK / 'section.md').write_text(f"""## 6. Korea CPI · Thu 31 Dec, 07:00 Singapore

**Pass on a headline-only KRW trade.** The [calendar](code/cpi_sources.csv) flags the first 2025-base print. On existing weights, fresh food adds {live.fresh_headline_yoy_pp:.2f}pp and fuel takes off {abs(live.petroleum_headline_yoy_pp):.2f}pp versus a flat December. Revisit long KRW if core beats on comparable weights and the Korea–US 2y spread rises. KRX reopens 4 Jan after exports, so its response spans both releases.

| Y/y | Nov | Flat Dec vs Nov | Dec bridge | Public poll | MAE, pp |
|---|---:|---:|---:|---:|---:|
| Headline | {table.iloc[-2].all_actual_yoy:.2f}% | {live.all_base_yoy:.2f}% | **{a:.2f}%** | Unverified | {es.iloc[0]:.2f} |
| Ex food & energy | {table.iloc[-2].ex_food_energy_actual_yoy:.2f}% | {live.ex_food_energy_base_yoy:.2f}% | **{c:.2f}%** | Unverified | {es.iloc[1]:.2f} |

[Bridge](code/cpi_bridge.csv) · 1–18 Dec means vs full November. [15-item produce proxy](code/cpi_produce.csv) {live.kamis_move_pct:+.1f}%, petrol {live.gasoline_mtd_pct:+.2f}% ({live.gasoline_projected_pct:+.2f}% assuming the 18 Dec price through month-end). USDKRW {live.usdkrw_pct:+.2f}% vs full September, a {live.core_fx_pp_mom:+.3f}pp core m/m contribution. Flat utility tariffs assumed. [In-sample error](code/cpi_method.md) uses the same cut from Feb 2023 to Nov 2026 (n={n}, three Decembers).

[Pre-event split](code/cpi_splits.csv) · Jan 2012–Nov 2026 CPI, last NY noon fix before release to first fix after. After USDKRW rose over five fixes, median D0 was {up.d0.median():+.3f}% (n={len(up)}) vs {down.d0.median():+.3f}% after a fall (n={len(down)}). The [seven nearest](code/cpi_nearest.csv) to 18 Dec had median moves of {top.d0.median():+.2f}% at D0 and {top.d5.median():+.2f}% through five more fixes. The 18 Dec state is provisional and uses a 17:00 NY tail.

![Korea CPI contributions and historical day-18 errors](charts/cpi.png)
""")
