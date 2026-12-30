"""Readable drill-downs for the two-page note, rendered entirely from C12 ledgers."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from fx import BANKS
from metrics import LABELS
from scan import read

TESTS = dict(LABELS, above_50='Above 50d MA', above_200='Above 200d MA',
             from_high_pct='Within 5% of high', from_low_pct='Within 5% of low',
             tff_net='Lev. net long', tff_pctile='Lev. above P50',
             tff_change='Lev. net rising', rv_ratio='RV20 > 1y median', priced_bp='Priced bp > 0')
for name in ('fx_5d_pct', 'fx_21d_pct', 'fx_63d_pct', 'z_5d', 'z_21d', 'z_63d', 'mom_20_sign',
             'y2_5_bp', 'y2_21_bp', 'repricing_bp', 'dxy_5d_pct'):
    TESTS[name] += ' > 0'
WINDOW = ('Last **17:00 New York** close strictly before → first strictly after (D0), '
          'then +1 or +5 observed sessions from D0, all from the same pre close. '
          'US uses daily DXY. Exclude exact ties.')
HEAD = ('| State | Falls if true | Median [min, max] | Falls otherwise | Median [min, max] | Δ pp | Δ median | Ranks |\n'
        '|---|---:|---:|---:|---:|---:|---:|---:|')


def num(x, places=2):
    if pd.isna(x):
        return '—'
    if abs(x) < .5 * 10**-places:
        return f'{0:.{places}f}'
    return f'{x:+.{places}f}'.replace('-', '−')


def horizon(h):
    return 'D0' if not h else f'+{h}'


def cell(r, side):
    n = r[side + '_n']
    if not n:
        return '— | —'
    values = [num(r[f'{side}_{stat}_pct']) for stat in ('median', 'min', 'max')]
    return (f"{r[side+'_down']}/{n} · {r[side+'_hit_pct']:.1f}% | "
            f"{values[0]} [{values[1]}, {values[2]}]")


def paired_line(name, r):
    data = f"| {name} | {cell(r, 'yes')} | {cell(r, 'no')} | {num(r.hit_gap_pp, 1)} | {num(r.median_gap_pct)} |"
    ranks = '—' if pd.isna(r.hit_rank) else f'{int(r.hit_rank)} / {int(r.median_rank)}'
    return f'{data} {ranks} |'


def split_section(t, h, tag):
    name = horizon(h)
    label = f'{tag} · {name}'
    details = h != 1
    out = ['<details>', f'<summary>{label}</summary>', ''] if details else ['### ' + label, '']
    out += [f"**{name}** · {WINDOW} Eligible outcomes {t.observed_n.iloc[0]} of {t.calendar_n.iloc[0]}.", '', HEAD]
    for _, r in t.sort_values(['hit_rank', 'median_rank', 'feature']).iterrows():
        out.append(paired_line(TESTS[r.feature], r))
    out += ['', '</details>', ''] if details else ['']
    return out


def bank_tables(s, fit):
    banks = ['All', *BANKS]
    out = ['# Policy decisions by state', '', '[Two-page note](study.md) · [Similar setups](similar.md) · '
           '[Releases](releases.md) · [All cells and extreme event IDs](splits.csv)', '',
           ' · '.join(f'[{b}](#{b.lower()})' for b in banks) + ' · [Hikes and surprises](#hikes-and-surprises)', '',
           '1 Jan 2000 through 16 Dec 2026. ' + WINDOW, '',
           'Each side shows **home FX falls / n · hit rate** and the **median [minimum, maximum]** simple return in %. '
           'The minimum is the worst outcome for long home FX, the maximum for short. '
           'Take the named state less its complement. Δ pp is the fall-rate gap. Δ median is in percentage points of return. '
           'Missing state values are omitted from both cells. Zero moves stay in n. '
           'Rank the absolute gaps separately, hit / median, with ≥10 on each side. Figures are rounded after calculation.', '',
           'FX 1w / 1m / 3m uses 5 / 21 / 63 observations ending at the preceding close. Each z uses the prior 252 comparable moves. '
           'High and low use 252 closes. Rates use 5 / 21 prints. Repricing uses the same proxy one calendar week earlier. '
           'TFF uses the latest public leveraged-funds report and trailing three years. '
           'RV20 uses 20 daily log changes against the prior 252 estimates. See [definitions](definitions.md).', '',
           'The **in-sample logistic** rows report mean squared probability error, lower is closer to these observed falls. '
           'Each specification includes bank intercepts and pricing. Run adds the six FX moves and z-scores. '
           'Other adds all non-run controls to pricing. Full includes everything. '
           'The last column is Other less Full. [Scores](code/fit.csv) · [Full log-odds slopes](code/coefficients.csv)', '']
    t = s[s['sample'] == 'scheduled']
    for bank in banks:
        out += [f'## {bank}', '', f'**In-sample** · {WINDOW}', '',
                '| Horizon | n | Price | Price + run | Other | Full | Run gain vs Other |',
                '|---|---:|---:|---:|---:|---:|---:|']
        for r in fit[fit.group.eq(bank)].itertuples():
            out.append(f'| {horizon(r.horizon)} | {r.n} | {r.price:.6f} | {r.price_run:.6f} | '
                       f'{r.other_states:.6f} | {r.all_states:.6f} | {r.incremental_run_gain:.6f} |')
        out += ['']
        for h in (1, 0, 5):
            out += split_section(t[t.group.eq(bank) & t.horizon.eq(h)], h, bank)
    names = {'hike': 'Hikes', 'hold': 'Holds', 'cut': 'Cuts', 'surprise_positive': 'Surprise > 0',
             'surprise_zero': 'Surprise = 0', 'surprise_negative': 'Surprise < 0',
             'priced_hike_70': 'C12 hikes ≥70%', 'd03_70': 'D03 ≥70%',
             'd03_70_expanded_fx': 'D03 ≥70% · expanded FX',
             'd03_70_ex_Fed': 'D03 ex Fed', 'd03_70_ex_Fed_BoE': 'D03 ex Fed, BoE',
             'd03_ois_zq_70': 'D03 OIS/ZQ ≥70%', 'd03_ois_zq_70_100': 'D03 OIS/ZQ 70–100%',
             'd03_ois_zq_gt100': 'D03 OIS/ZQ >100%', 'd03_ois_gbpeur_70': 'D03 OIS ≥70% · GBP/EUR'}
    out += ['## Hikes and surprises', '',
            'Only here, true means a **strictly positive** five-close week and otherwise a **strictly negative** week. '
            'Flat weeks are excluded. Every row conditions on realized delivery. The pricing screen divides priced bp by '
            'the actual hike. D03 rows preserve its original sample and marks. The expanded FX row keeps D03 pricing '
            'and includes reconstructed early returns. C12 uses the expanded series and updated prices. '
            'The GBP/EUR outcome uses the same GBP/USD pre-week classification as the UK headline. '
            'These overlapping strata are unranked. [Audit of all D03 hikes](code/d03_audit.csv)', '']
    for bank in banks:
        for h in (1, 0, 5):
            t = s[s.group.eq(bank) & s.horizon.eq(h) & s['sample'].isin(names)].set_index('sample')
            label = f'{bank} · {horizon(h)} · Up vs down week'
            nested = h != 1 or bank not in ('All', 'BoE')
            out += ['<details>', f'<summary>{label}</summary>', ''] if nested else ['### ' + label, '']
            out += [f'**{horizon(h)}** · {WINDOW}', '',
                    HEAD.replace('State', 'Ex-post group').replace('if true', 'after up').replace('otherwise', 'after down')]
            for key, value in names.items():
                if key in t.index:
                    out.append(paired_line(value, t.loc[key]))
            out += ['', '</details>', ''] if nested else ['']
    out += ['## A threshold observable before the decision', '',
            'Additional illustration, outside the feature ranks. Fix the denominator at 25 bp and take prices of at least '
            '17.5 bp, including holds, cuts and other actions. This is 70% of a quarter point. '
            'It need not imply a 70% probability. Rows compare up weeks with non-positive weeks. '
            'The last row restricts the UK screen to the same Bank of England 1m OIS less SONIA series '
            'as the 16 Dec 2026 snapshot. The threshold can also pick up term premia or reserve-period jumps.', '']
    for h in (1, 0, 5):
        out += [f'**{horizon(h)}** · {WINDOW}', '',
                HEAD.replace('State', 'Pre ≥17.5 bp').replace('if true', 'after up')]
        for bank in banks:
            r = s[s.group.eq(bank) & s.horizon.eq(h) & s['sample'].eq('pre_17p5')].iloc[0]
            out.append(paired_line(bank, r))
        r = s[s.horizon.eq(h) & s['sample'].eq('pre_17p5_BoE_curve')].iloc[0]
        out += [paired_line('BoE · same curve', r), '']
    Path('tables.md').write_text('\n'.join(out).rstrip() + '\n')


def release_tables(s, events):
    t = s[s['sample'].eq('release') & s.feature.eq('fx_5d_pct')]
    e = events[events.kind == 'release']
    clocks = t.drop_duplicates('group').set_index('group').clock
    header = ('**C12 windows** · Last mark strictly before the release → first strictly after (D0) '
              'or +1 / +5 observed sessions later. Same starting mark. NY means 17:00 New York. '
              'US uses daily DXY. H.10 noon New York and ECB 14:15 Frankfurt apply where shown.')
    out = ['# CPI and labour releases', '', '[Two-page note](study.md) · [Policy tables](tables.md) · '
           '[Release sources](code/releases_sources.md) · [All pre-state splits](splits.csv)', '',
           'From 1 Jan 2012 to C03’s 14 Dec 2026 cut. One row per indicator and release time. '
           'Simultaneous indicators can share an outcome. No release enters a policy comparison. '
           'C03 has no GDP reaction series.', '',
           'The state is a positive five-observation home FX return ending at the pre mark. '
           'Read **falls / n · hit rate** and **median [minimum, maximum]** simple return in %. '
           'Subtract the non-positive-week result from the positive-week result. '
           'Ranks give this split’s absolute gap in fall rate / median within the series and horizon, among pairs with ≥10 a side.', '']
    for h in (1, 0, 5):
        out += ['## Prior week to ' + horizon(h), '', header, '',
                HEAD.replace('State', 'Indicator · clock').replace('if true', 'after up')]
        for _, r in t[t.horizon.eq(h)].iterrows():
            out.append(paired_line(f'{r.group} · {r.clock}', r))
        out.append('')
    out += ['## By reported surprise', '',
            'The survey error is known only on release. Positive is actual above consensus, including higher unemployment. '
            'Missing consensus stays out. Survey captures can be retrospective. These are unranked +1 descriptions. '
            'D0 and +5 are also in the CSV.', '']
    for event in sorted(t.group.unique()):
        mask = s.group.eq(event) & s.horizon.eq(1)
        out += ['<details>', f'<summary>{event} · {clocks[event]} · +1</summary>', '',
                header, '', HEAD.replace('State', 'Reported surprise').replace('if true', 'after up')]
        for sign in ('positive', 'zero', 'negative'):
            out.append(paired_line(sign, s[mask & s['sample'].eq('release_' + sign)].iloc[0]))
        out += ['', '</details>', '']
    out += ['## Reaction clock check', '', header, '',
            'C03 measures log % from the last native print strictly before to the first strictly after, '
            'or +1 / +5 observed sessions later. Native means H.10 noon NY, ECB 14:15 Frankfurt for IDR and PHP, '
            'or 21:00 UTC proxy for DXY. Compare the **down vs not-down classification** on common +1 rows. '
            'For the six additional countries both series use the same reference fix, with different return units. '
            'Rows may share a clock and a move. [Original 72-cell check](code/releases_sources.md#native-reaction-check)', '',
            '| Indicator | Asset | Calendar | C12 n D0 / +1 / +5 | C03 n D0 / +1 / +5 | Different at +1 / common |',
            '|---|---|---:|---:|---:|---:|']
    for name, group in e.groupby('event'):
        def count(pattern):
            return ' / '.join(str(group[pattern.format(h)].count()) for h in (0, 1, 5))
        g = group.dropna(subset=['fx_1_pct', 'c03_fx_1_log_pct'])
        diff = (g.fx_1_pct.lt(0) != g.c03_fx_1_log_pct.lt(0)).sum()
        out.append(f'| {name} | {group.fx_asset.iloc[0]} | {len(group)} | {count("fx_{}_pct")} | '
                   f'{count("c03_fx_{}_log_pct")} | {diff}/{len(g)} |')
    Path('releases.md').write_text('\n'.join(out) + '\n')


def similar(n, pending):
    out = ['# Similar setups', '', '[Two-page note](study.md) · [Each rank, distance component and endpoint](nearest.csv)'
           ' · [Snapshot](today.json) · [Pricing methods](code/rates_sources.md)', '',
           'As of **17 Dec 2026 11:42:03 UTC**, with inputs ending at **16 Dec 17:00 New York**. '
           'The BoJ and 2027 dates are provisional. No subsequent decision enters the snapshot. '
           'The ten observations for each target are earlier scheduled decisions of that bank with all three returns available.', '',
           'Distance is the root mean of squared standardized gaps. Give each of the five [state blocks](definitions.md) '
           'and pricing equal weight. Fields are averaged within block. A missing candidate field costs one squared unit. '
           'Coverage shows observed / active fields. A rank does not establish a close match.', '',
           '**Historical outcomes** · ' + WINDOW + ' All FX columns in %, positive for home appreciation. '
           'Week is five observed closes ending at that same pre mark. Price, decision and surprise are in bp. '
           'A dash for delivery identifies a non-comparable BoJ decision. Counts are home FX falls.', '',
           '## Surprise scenarios', '',
           'For +1 use the last pre-decision 17:00 NY close → one observed session after the first strictly later close. '
           'US uses daily DXY. **Unknown** omits surprise. The other columns add the standardized sign of '
           'delivered less priced as a distance coordinate. Each shows **falls / 10 · same-sign count**. '
           'These are hypothetical rerankings. BoE and BoC have no exact zero surprises. Their zero targets '
           'add the same squared distance to every candidate and leave the baseline ranking unchanged.', '',
           '| Target | Unknown | Negative | Zero | Positive |',
           '|---|---:|---:|---:|---:|']
    for (event, date), g in n.groupby(['event', 'date'], sort=False):
        cells = []
        for tag, val in [('unknown', None), ('negative', -1), ('zero', 0), ('positive', 1)]:
            part = g[g.scenario.eq(tag)]
            cells.append(f'{part.fx_1_pct.lt(0).sum()}/10' +
                         ('' if val is None else f' · {part.surprise_sign.eq(val).sum()}'))
        target = f'{event} {date}'
        out.append(f'| [{target}](#{target.lower().replace(" ", "-")}) | ' + ' | '.join(cells) + ' |')
    for (event, date), g in n[n.scenario.eq('unknown')].groupby(['event','date'], sort=False):
        r = pending[pending.bank.eq(event) & pending.date.eq(date)].iloc[0]
        notes = [f'{r.price_method} at {r.price_date} gave **{num(r.priced_bp,1)} bp**.']
        if pd.notna(r.repricing_bp):
            notes.append(f'From {r.price_week_date} the change was {num(r.repricing_bp,1)} bp.')
        else:
            notes.append('No comparable weekly quote.')
        if pd.notna(r.price_note):
            notes.append(f"Limitations include {r.price_note.replace(' | ', ', ')}.")
        if pd.isna(r.y2_5_bp):
            notes.append('No eligible two-year yield change.')
        notes.append(f'The historical prices ranged from {num(g.priced_bp.min(),1)} to {num(g.priced_bp.max(),1)} bp.')
        out += ['', f'## {event} {date}', '', ' '.join(notes), '', WINDOW, '',
                '| Rank | Date | Distance | Fields | Week | Price | Decision | Surprise | D0 | +1 | +5 |',
                '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for a in g.itertuples():
            out.append(f'| {a.rank} | {a.past_date} | {a.distance:.3f} | {a.matched_fields}/{a.active_fields} | '
                       f'{num(a.fx_5d_pct)} | {num(a.priced_bp,2)} | {num(a.delivered_bp,1)} | {num(a.surprise_bp,2)} | '
                       f'{num(a.fx_0_pct)} | {num(a.fx_1_pct)} | {num(a.fx_5_pct)} |')
        out += ['', '| From pre close | Falls | Median | Minimum | Maximum |', '|---|---:|---:|---:|---:|']
        for h in (0, 1, 5):
            v = g[f'fx_{h}_pct']
            out.append(f'| {horizon(h)} | {v.lt(0).sum()}/{len(v)} | {num(v.median())} | '
                       f'{num(v.min())} | {num(v.max())} |')
    Path('similar.md').write_text('\n'.join(out) + '\n')


if __name__ == '__main__':
    splits = read('splits.csv')
    bank_tables(splits, read('code/fit.csv'))
    similar(read('nearest.csv'), read('code/setup_states.csv'))
    release_tables(splits, read('events.csv'))
