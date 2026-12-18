"""D04 topic 3. Summaries use the same derived rows in live and offline mode."""
import json

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

from common import appendix, fmt, table
from public_us import ROOT, WORK, CUT

OUT = WORK / 't03'
NAVY, TEAL, AMBER, MUTED = '#142D48', '#007971', '#B75D09', '#456077'
TITLE = 'Geopolitical oil spikes'
LEDGER = 'code/t03_events.csv'


def frac(series):
    return f'{int(series.sum())}/{len(series)}'


def stats(groups):
    rows = []
    for name, sample in groups:
        med = ' / '.join(fmt(sample[f'r{n}'].median()) for n in [1, 5, 20])
        rates = []
        for n in (5, 20):
            g = sample[f'back_by_{n}']
            rates.append(f'{frac(g)} ({g.mean():.0%})' if len(g) else '—')
        rows.append([name, len(sample), med, *rates])
    return table(['Day 0', 'n', 'Brent % · +1 / +5 / +20', 'Back by +5', 'Back by +20'], rows)


def figure(q, march, other, now):
    with plt.rc_context({'font.family': 'DejaVu Sans', 'font.size': 10.5,
                         'axes.labelcolor': MUTED, 'xtick.color': MUTED, 'ytick.color': MUTED,
                         'text.color': NAVY, 'axes.titlecolor': NAVY, 'axes.titleweight': 'bold'}):
        fig, (left, right) = plt.subplots(1, 2, figsize=(13.6, 7.25), dpi=120)
        fig.subplots_adjust(left=.072, right=.975, bottom=.222, top=.71, wspace=.24)
        fig.text(.05, .945, '03    /    BRENT     •     MIDDLE EAST SUPPLY', color=TEAL,
                 weight='bold', fontsize=11)
        fig.text(.05, .875, 'March 2026 accounts for the largest follow-through rallies',
                 fontsize=21, weight='bold')
        fig.text(.05, .82, f'Brent rose ≥3.5% through the prior 21-close high on {len(q)} dated supply headlines. '
                 'The 17 Dec close missed that high.', fontsize=12, color=MUTED)
        for ax in (left, right):
            ax.set_axisbelow(True)
            ax.spines[:].set_visible(False)
            ax.grid(axis='y', color='#DFE6EC', linewidth=.9)
            ax.tick_params(axis='both', length=0, pad=7)
            ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        left.set_title('Return from the spike close to +20', loc='left', pad=16, fontsize=13)
        left.axhline(0, color=MUTED, lw=1)
        left.axvspan(-11, 0, color='#F0F4F7')
        left.axvline(now.pre_21d_pct, color=MUTED, lw=1, ls=(0, (2, 3)))
        left.text(now.pre_21d_pct + .65, 27, f'17 Dec\n{fmt(now.pre_21d_pct)}%',
                  color=MUTED, fontsize=9.5, weight='bold')
        left.set(xlim=(-11, 60), ylim=(-22, 50), xticks=range(-10, 61, 10), yticks=range(-20, 51, 10))
        left.set_xlabel('Prior 21-session return through day −1 (%)', labelpad=11)
        right.set_title('Share that fully gave back the day-0 rise', loc='left', pad=16, fontsize=13)
        right.set(xlim=(0, 22.8), ylim=(0, 100), xticks=[0, 5, 10, 15, 20], yticks=range(0, 101, 20))
        right.set_xlabel('Observed closes after day 0', labelpad=11)
        right.axvline(5, color=MUTED, lw=.9, ls=(0, (2, 3)))
        h = np.arange(21)
        for s, label, color in [(march, 'March 2026', AMBER), (other, 'All other dates', TEAL),
                                (q, 'All dates', NAVY)]:
            if s is not q:
                left.scatter(s.pre_21d_pct, s.r20, s=65, color=color, edgecolor='white',
                             linewidth=.9, zorder=3)
            flagged = s.first_back.to_numpy()
            freq = 100 * ((flagged[:, None] > 0) & (flagged[:, None] <= h)).mean(axis=0)
            assert np.isclose(freq[5], 100 * s.back_by_5.mean())
            assert np.isclose(freq[20], 100 * s.back_by_20.mean())
            right.step(h, freq, where='post', lw=2.7, color=color, label=f'{label}   n={len(s)}')
            right.scatter([5, 20], freq[[5, 20]], s=38, color=color, zorder=3, edgecolor='white')
            right.text(20.45, freq[-1], f'{freq[-1]:.0f}%', color=color, va='center', weight='bold')
        fig.legend(loc='center', bbox_to_anchor=(.50, .098), ncol=3, frameon=False,
                   handlelength=2.5, columnspacing=2.7, fontsize=11)
        fig.text(.05, .036, '2000–17 Dec 2026   •   Public Brent futures archives and NYMEX BZ   •   '
                 'Full giveback uses any close ≤ day −1. Dates overlap and include rolls.',
                 color=MUTED, fontsize=10)
        fig.savefig(ROOT / 'charts' / 't03_brent.png', facecolor='white')
        plt.close(fig)


def report(d, frame, m, urls):
    q, now = d.loc[d.tag == 'supply'], d.loc[CUT]
    wide = d.loc[d.tag.isin(['supply', 'context'])]
    prices = d.loc[d.price_match]
    late = q.index.to_period('M') == '2026-03'
    march, other = q.loc[late], q.loc[~late]
    figure(q, march, other, now)
    run = q.pre_21d_pct
    core = stats([
        ('Wire sample', q),
        ('Prior month down', q[run < 0]),
        ('Prior month 0 to +10%', q[run.between(0, 10)]),
        ('Prior month >+10%', q[run > 10]),
        ('Backwardation steepened', q[q.steeper == 'yes']),
        ('Other · contango narrowed', q[q.steeper == 'no']),
        ('Curve missing', q[q.steeper == 'unknown']),
    ])
    extra = stats([
        ('March 2026', march), ('Outside March 2026', other),
        ('Before 2026', q[q.index.year < 2026]),
        ('Without Yanbu', q.loc[q.index.year >= 2012]),
        ('Timed record by 14:30 NY', q[q.by_cut == 1]),
        ('Omit 16 Apr 2015 and 31 Mar 2026', q.drop(pd.to_datetime(['2015-04-16', '2026-03-31']))),
        ('Add mixed or indirect news', wide), ('All price matches', prices),
    ])
    details = appendix(frame, q, CUT, {f'r{h}': f'Brent +{h} %' for h in (1, 5, 20)},
                       ends=q.t20, title='Wire sample · pre-event splits and nearest dates')
    loss = m['feb_high'] - m['feb_close']
    reward = m['feb_close'] - m['feb_prior']
    m1_high = f"{m['m1_high']:.2f} ({pd.Timestamp(m['m1_date']):%-d %b})"
    feb_high = f"{m['feb_high']:.2f} ({pd.Timestamp(m['feb_date']):%-d %b})"
    n_match = len(prices)
    before = prices.loc[:'2006']
    yanbu, khobar = (d.loc[date] for date in ['2004-05-04', '2004-06-01'])
    n_fell = sum(run < 0)
    note = f"""## 3. {TITLE}

**I’d wait for Feb–Jul to fall back below {now.spread_prior:.2f} before shorting Feb.** [Reuters, 17 Dec 15:46 UTC]({now.source}) reported at least eight tanker strikes in a day. [Bloomberg, 10:39 UTC]({now.corroboration}) still saw resilient flows. Shorting at the 17 Dec close offered {reward:.2f} USD/bbl back to the prior close against {loss:.2f} of risk to the prior Feb high. I’d drop the trade if shipments fall persistently.

**16 → 17 Dec NY** · NYMEX [Feb Brent]({urls['feb']}) {m['feb_prior']:.2f} → {m['feb_close']:.2f} ({fmt(now.jump_pct)}%), Feb–[Jul]({urls['jul']}) {now.spread_prior:.2f} → {now.spread_day0:.2f} USD/bbl. **Missed the high.** The prior 21 closes ({now.high_start:%-d %b}–{now.prior:%-d %b}) peaked at {m1_high} on the front and {feb_high} on Feb. Only {n_fell}/{len(q)} wire dates followed a down month like this one ({fmt(now.pre_21d_pct)}%, 16 Nov–16 Dec).

Since 2000 · front Brent ≥+3.5% vs the prior close and above the preceding 21 closes. [Dated Middle East supply matches]({LEDGER}) cover **{len(q)}/{n_match}** price hits. Medians run from that close to the indicated observed close. “Back” counts any close from +1 through the horizon at or below day −1. Prior month runs from −22 to −1. Steeper requires M1−M6 on day 0 > day −1 > 0.

{core}

At exactly +5 and +20, **{frac(q.back_at_5)}** and **{frac(q.back_at_20)}** were still fully retraced. {len(march)} overlapping March 2026 dates had a **{fmt(march.r20.median())}%** median at +20 versus **{fmt(other.r20.median())}%** on the other {len(other)}. Backwardation steepened on {sum(q.steeper == 'yes')}/{sum(q.steeper != 'unknown')} observed pairs. The one exception is sensitive to rolls.

![Brent 20-close returns by prior run-up and cumulative full givebacks, separating March 2026](charts/t03_brent.png)

<details>
<summary>Coverage, positioning, expiry effects and alternative samples</summary>

- **Dating.** The [ledger]({LEDGER}) records wire dates, intermediary timestamps in UTC, archived links and exact endpoints. Count named Reuters, Bloomberg, AP or AFP reports of actual or threatened disruption to output, energy infrastructure, exports or transit between the previous and current trading dates, including weekends. Include mixed drivers with explicit supply risk. A wire association cannot establish causality or first-release time. The timed subset requires an archived stamp after the prior 14:30 NY cut and by 14:30 on day 0, as in D03. The 3 Oct 2024 AFP dispatch is archived after the close with a pre-close Benzinga check. For 16 Apr 2015 two Reuters article URLs say 16 Apr while the index says 17 Apr.
- **Yanbu.** [GTD archive]({yanbu.source}), CSV event 200405010001, scite2, indexes Adnan Malik’s 3 May 2004 AP State & Local Wire title “Gunmen kill at least six at Saudi oil facility”. No hour is supplied. [UCDP]({yanbu.corroboration}) dates the incident to 1 May. The 3 May report falls between the 30 Apr and 4 May Brent closes ({fmt(yanbu.jump_pct)}%). This is a threat to facilities. Neither source establishes lost barrels.
- **Coverage.** Only {sum(before.tag=='supply')}/{len(before)} price hits before 2007 have a supply match. {sum(d.tag=='unverified')} of all {n_match} price hits are unverified. {len(wide)-len(q)} “context” rows add indirect, mixed or incomplete reports. For example, [UCDP]({khobar.source}) dates AFP and Dow Jones reports at Khobar to 29 May 2004 but lacks their titles. The [2 Jun NYT]({khobar.corroboration}) links the 1 Jun price jump to the attack.
- **Prices.** Continuous Brent [part 1]({urls['front']}) and [part 2]({urls['front2']}) through 18 Sep 2023, then [Yahoo NYMEX BZ]({urls['nym']}). Sessions follow each source. Feb and Jul on 17 Dec use the next session’s chartPreviousClose, excluding live prints. These NYMEX marks proxy for ICE settlements. [Historical tenors]({urls['tenors']}) through 2024 require both M1s to match to the cent. Jun 2025 M6 is missing. [ICE dated contracts]({urls['strip']}) supply Mar 2026 prices and last-trade dates for later NYMEX pair selection. Oct expired 28 Aug, so both 31 Aug and 1 Sep use Nov/Apr.
- **Rolls.** On 15→16 Apr 2015 the continuous front rose {fmt(q.at[pd.Timestamp('2015-04-16'), 'jump_pct'])}%, while NYMEX BZ rose {fmt(m['apr16_2015_nym_pct'])}%. On 27 Feb→2 Mar 2026 May gained {fmt(m['mar02_may_pct'])}%. For 30→31 Mar and 31 Mar→1 Apr the unadjusted front moved {fmt(q.at[pd.Timestamp('2026-03-31'), 'jump_pct'])}% then {fmt(q.at[pd.Timestamp('2026-03-31'), 'r1'])}% across expiry. The June contract moved {fmt(m['mar31_june_pct'])}% then {fmt(m['apr01_june_pct'])}%.
- **Positioning.** Brent has no TFF leveraged-funds series. Separate CFTC NYMEX futures-only managed money went from [{m['money_dec08']:+,} contracts on 8 Dec]({urls['money1']}) (released 11 Dec) to [{m['money_dec14']:+,} on 14 Dec]({urls['money2']}) (released 16 Dec). Excluded from the state comparison. US 2y ends at the last US close before the prior oil mark.

{extra}

</details>

{details}
"""
    (OUT / 'section.md').write_text(note)
    digest = dict(
        topic=TITLE,
        headline=(f'Feb Brent missed the 21-close high. Of {len(q)} Middle East supply spikes '
                  f'that rose ≥3.5% through it, {frac(q.back_by_5)} fully retraced by +5 '
                  f'and {frac(q.back_by_20)} by +20.'),
        n=len(q),
        caveat=(f'Incomplete wire coverage. {len(march)} overlapping March 2026 dates. '
                f'Only {n_fell}/{len(q)} entered after a down month. Unadjusted front rolls.'),
        assets=['Brent M1', 'Brent M1−M6'], as_of=str(CUT.date()))
    (OUT / 'digest.json').write_text(json.dumps(digest, indent=2, ensure_ascii=False) + '\n')
    (OUT / 'wanted.md').write_text(
        '- **Brent (3).** Direct ICE settlements, older expiry calendars, Jun 2025 M6, '
        'ICE positioning and complete dated wire archives, particularly before 2007. '
        'ICE, CME and major wire sites were outside the allowlist. Yahoo expired contracts '
        'and news search returned 404 or 429. Several monthly CNA archive paths were absent. A separate public LCO data file on Git LFS returned 403.\n')
