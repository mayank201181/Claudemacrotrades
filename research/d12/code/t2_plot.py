"""Thirty-year JGB yield reactions by December and the separate January leg."""
import matplotlib.pyplot as plt
import pandas as pd

from sources import ROOT, TABLES


def chart():
    ev = pd.read_csv(TABLES/'t2_events.csv', parse_dates=['event'])
    ev = ev.query("family == 'December' and asset == '30Y' and event < '2026-01-01'").copy()
    ev.index = ev.event.dt.year
    ev = ev.reindex(range(2005, 2026))
    jan = pd.read_csv(TABLES/'t2_summary.csv').query(
        "family == 'December' and asset == '30Y' and split == 'all'").set_index('horizon')
    assert ev.pre_to_D2.count() == 18 and ev.YE_to_Jan15.count() == 19
    assert jan.loc['YE_to_Jan15', 'median_bp'] == jan.loc['YE_to_Jan15', 'base_median_bp'] == 1.8
    ink, muted, teal, brick = '#142E42', '#4D6475', '#006F78', '#BC501B'
    fig = plt.figure(figsize=(11, 7.65), facecolor='white')

    def label(x, y, msg, color=ink, size=10, bold=False, align='left'):
        fig.text(x, y, msg, color=color, fontsize=size, weight='bold' if bold else 'normal',
                 ha=align, va='center')

    label(.035, .946, 'Japan’s 30y yield rose into mid-January in 14 of 19 years', ink, 17.2, True)
    label(.035, .90, 'The same move appeared in 15 of 21 years overall. Both groups gained a median 1.8 bp.', muted, 11.3)
    label(.035, .842, 'PLAN YEAR', muted, 9, True)
    label(.178, .842, '■  Issuance up', brick, 10, True)
    label(.355, .842, '■  Issuance down', teal, 10, True)
    label(.56, .842, 'Calendar base, initial vs prior initial  ·  change in ¥tn', muted, 10)
    label(.035, .78, 'Dec', muted, 9, True)
    label(.139, .78, 'Δ ¥tn', muted, 9, True, 'right')
    for k, x, head in [('pre_to_D2', .176, 'Prior close → D+2  ·  bp'),
                       ('YE_to_Jan15', .596, 'Year-end → 15 Jan  ·  bp')]:
        label(x, .78, head, ink, 11, True)
        s = jan.loc[k]
        msg = f"Median {s.median_bp:+.1f} ({s.n})   /   all {s.base_median_bp:+.1f} ({s.base_n})"
        label(x, .75, msg.replace('-', '−'), muted, 9.7)
        ax = fig.add_axes([x, .169, .36, .554])
        ax.set(xlim=(-15.8, 16.7), ylim=(20.5, -.5), xticks=range(-15, 16, 5), yticks=[])
        ax.grid(axis='x', color='#DCE5E9', lw=.7)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.tick_params(axis='x', colors=muted, length=0, pad=6, labelsize=9)
        ax.axvline(0, color='#7793A0', lw=.9)
        for i, (yr, r) in enumerate(ev.iterrows()):
            y = .169 + .554*(20.5-i)/21
            c = brick if r.direction == 'up' else teal
            if i % 2 == 0:
                ax.axhspan(i-.48, i+.48, xmin=-.40 if k == 'pre_to_D2' else -.18, xmax=1.04,
                           color='#F4F7F8', zorder=-2, clip_on=False)
            if k == 'pre_to_D2':
                label(.035, y, str(yr), ink, 9.3)
                label(.139, y, f'{r.change_tn:+.1f}'.replace('-', '−') if pd.notna(r.change_tn) else '—',
                      c if pd.notna(r.change_tn) else muted, 9.3, False, 'right')
            if not pd.notna(r[k]):
                txt = 'January plan' if yr in (2012, 2014) else 'Split at turn¹'
                ax.text(0, i, txt, color=muted, fontsize=8.5, ha='center', va='center',
                        bbox={'facecolor':'white', 'edgecolor':'none', 'pad':1})
                continue
            v = r[k]
            ax.barh(i, v, height=.52, color=c)
            if v == 0:
                ax.scatter(0, i, marker='|', s=56, color=c, zorder=3)
            ax.text(v + (.36 if v >= 0 else -.36), i,
                    (f'{v:+.1f}' if v else '0').replace('-', '−'),
                    va='center', ha='left' if v >= 0 else 'right', fontsize=8.6, color=c)
    label(.035, .096, 'D0 is the first Tokyo session on or after the plan. D+2 is the third close. All uses December starts within year.', muted, 9.3)
    label(.035, .067, 'Last close by 31 Dec to last by 15 Jan is background, not caused by the event. All includes both deferred plans.', muted, 9.3)
    label(.035, .038, '¹ 2024 split  +2.1 bp to 30 Dec, then +2.2 bp to 6 Jan. Source  Japan MoF. Eleven earlier dates use plan proxies.', muted, 9.3)
    fig.savefig(ROOT/'charts/t2.png', dpi=160)
    plt.close(fig)


if __name__ == '__main__':
    chart()
