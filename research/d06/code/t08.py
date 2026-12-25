"""D06, Singapore. Run after markets.py. Pass --check-yahoo for the rolling clock audit."""
import argparse
import json

import numpy as np
import pandas as pd

from common import (BRICK, CODE, END, NAVY, TEAL, chart, finish, fmt, fx, price, publish,
                    record, states, table)
from t08_inputs import RAW, SG, decisions, prepare, releases, sgs, source

SIGNS = ('Below', 'In line', 'Above')
MAS = ('tighten', 'unchanged', 'ease')
DAILY = ('USDSGD % from the last 17:00 New York close before the event to the 17:00 close '
         'on its Singapore date (D0) and to the fifth session after D0 (+5, six closes in total).')
INTRA = ('Intraday changes in spot bp start at the last minute close before 13:00 SGT '
         'and end at 13:01 or 13:15. The second leg runs from 13:01 to 13:15 SGT.')


def minutes(event, spot, end):
    data = pd.read_parquet(RAW / f'min{event:%Y-%m}.parquet', columns=['time', 'close', 'volume'])
    data.index = pd.to_datetime(data.time, unit='s', utc=True) + pd.Timedelta(minutes=1)
    assert data.index.is_unique and data.index.is_monotonic_increasing
    times = event.tz_localize(SG) + pd.Timedelta(hours=13) + pd.to_timedelta([0, 1, 15, 60], unit='min')
    sample = data.loc[times]
    assert (sample.volume > 0).all() and (sample.close > 0).all()
    pre, one, fifteen, hour = sample.close
    fix = event.tz_localize('America/New_York') + pd.Timedelta(hours=17)
    last = data.loc[fix - pd.Timedelta(hours=1):fix].iloc[-1]
    assert last.close == spot.at[event]
    return dict(m1_bp=1e4 * (one/pre - 1), m15_bp=1e4 * (fifteen/pre - 1),
                m60_bp=1e4 * (hour/pre - 1), m1_to_15_bp=1e4 * (fifteen/one - 1),
                release_to_D0_pct=100 * (spot.at[event]/pre - 1),
                release_to_D5_pct=100 * (spot.at[end]/pre - 1),
                min_bar_activity=sample.volume.min(),
                prev_bar_activity=sample.volume.iloc[0], first_bar_activity=sample.volume.iloc[1],
                close_lag_min=(fix - last.name).total_seconds()/60)


def panels():
    spot, dxy = price('USDSGD'), price('DXY')
    history = states('USDSGD', y2=sgs())
    policy = decisions()

    def window(event, hour):
        clock = event.tz_localize(SG) + pd.Timedelta(hours=hour)
        response = fx.response(spot, fx.roll(clock))
        pre = pd.Timestamp(response['fx_pre_date'])
        end = pd.Timestamp(response['fx_5_date'])
        assert pre < event == pd.Timestamp(response['fx_0_date']) < end <= END
        assert spot.index.get_loc(end) - spot.index.get_loc(pre) == 6
        return dict(**history.loc[pre].to_dict(), D0_pct=response['fx_0_pct'],
                    D5_pct=response['fx_5_pct'], end=end)

    records = []
    for event, row in releases().iterrows():
        daily = window(event, 13)
        end = daily['end']
        related = [(date, date.to_period('M').ordinal - event.to_period('M').ordinal)
                   for date in policy.index]
        date, offset = min(related, key=lambda x: abs(x[1]))
        relation = {-1: 'After', 0: 'Same', 1: 'Before'}.get(offset, 'Other')
        peer = dxy.get(end, np.nan) / dxy.get(daily['pre'], np.nan)
        records.append(dict(event=event, context=row.group + ' · ' + relation, **row, **daily,
                            **minutes(event, spot, end), mas_month=relation,
                            mas_date=date if abs(offset) <= 1 else pd.NaT,
                            mas_in_window=event <= date <= end, DXY_D5_pct=100 * (peer - 1)))
    cpi = pd.DataFrame(records)
    mas = pd.DataFrame([dict(event=day, context=row.stance, **row, **window(day, 8))
                        for day, row in policy.iterrows()])
    assert len(cpi) == 52 and cpi.mas_in_window.sum() == 6
    assert history.index[-1] == END
    return cpi, mas, history.iloc[-1]


def verify_clock(cpi, check=False):
    """Compare returns only. The two Yahoo endpoints roll off after their retention periods."""
    path = CODE / 't08_clock.csv'
    if check or not path.is_file():
        blocks = []
        for label, delta in [('15m', 15), ('1h', 60)]:
            doc = json.loads(source('yahoo-' + label + '.json').read_text())['chart']['result'][0]
            t = pd.to_datetime(doc['timestamp'], unit='s', utc=True).tz_convert(SG)
            y = pd.Series(doc['indicators']['quote'][0]['close'], index=t + pd.Timedelta(minutes=delta))
            start = cpi.event.dt.tz_localize(SG) + pd.Timedelta(hours=13)
            end = start + pd.Timedelta(minutes=delta)
            move = 1e4 * (y.reindex(end).to_numpy() / y.reindex(start).to_numpy() - 1)
            blocks.append(pd.DataFrame(dict(event=cpi.event, minutes=delta, yahoo_bp=move)).dropna())
        new = pd.concat(blocks, ignore_index=True)
        if not path.is_file():
            new.to_csv(path, index=False, float_format='%.10g')
    audit = pd.read_csv(path, parse_dates=['event'])
    if check:
        pd.testing.assert_frame_equal(audit, new, check_exact=False, atol=1e-6)
    for delta, n in [(15, 2), (60, 24)]:
        view = audit[audit.minutes == delta].set_index('event').yahoo_bp
        assert view.index.equals(pd.DatetimeIndex(cpi.event.tail(n)))
        comp = cpi.set_index('event').loc[view.index, f'm{delta}_bp']
        assert (view - comp).abs().max() < 1
        audit.loc[audit.minutes == delta, 'gap_bp'] = (view - comp).to_numpy()
    return audit


def cell(group, col, precision=2):
    moves = group[col].dropna()
    return (f'{fmt(moves.median(), precision)} · {moves.gt(0).sum()}/{len(moves)}'
            if len(moves) else '—')


def comparative(groups, columns, headings):
    return table(headings, [[name, len(rows), *(cell(rows, col) for col in columns)]
                            for name, rows in groups])


def by_print(rows):
    return [(s, rows[rows.group == s]) for s in SIGNS]


def graphic(d):
    fig, ax = chart('USDSGD rose in the first minute after 19 of 20 soft CPI prints',
                    'Share of releases with USDSGD higher   •   23 Aug 2022 – 23 Oct 2026   •   Same 46 comparisons throughout', 4.4)
    fig.subplots_adjust(left=.084, right=.99, top=.70, bottom=.195)
    times = ['m1_bp', 'm1_to_15_bp', 'm15_bp', 'D0_pct', 'D5_pct']
    x = np.array([0, 1, 2, 3.3, 4.3])
    ax.axvline(2.65, linewidth=.8, color='#9eabb0')
    ax.axhline(50, linewidth=1, color='#78878d', linestyle='--')
    for offset, (label, group), color in zip([-.26, 0., .26], by_print(d), [TEAL, NAVY, BRICK]):
        counts = group[times].gt(0).sum()
        heights = counts * 100 / len(group)
        legend = 'At' if label == 'In line' else label
        bars = ax.bar(x + offset, heights, width=.23, color=color, label=f'{legend} estimate (n={len(group)})')
        ax.bar_label(bars, labels=[f'{n}/{len(group)}' for n in counts], fontsize=8, padding=3,
                     bbox={'facecolor': 'white', 'pad': .1, 'edgecolor': 'none'})
    ax.set_xticks(x, ['13:00–13:01', '13:01–13:15', '13:00–13:15', 'D0 close', '+5 close'])
    ax.set_yticks([0, 25, 50, 75, 100], [f'{i}%' for i in [0, 25, 50, 75, 100]])
    ax.set_ylim(0, 110)
    ax.margins(x=.02)
    ax.legend(ncols=3, loc='lower center', bbox_to_anchor=(.5, 1.01))
    finish(fig, '08', 'Left uses SGT minute closes. Right starts at prior NY 17:00 and ends at NY 17:00 '
           'on release day or five sessions later. OANDA archive and mixed forecast sources. Spreads unknown.')


def write_audit(cpi, d, mas, check):
    sg = cpi[['event', 'reference', 'core_yoy', 'estimate', 'gap_pp', 'group', 'basis', 'vintage',
              'rebased_delta_pp', 'headline_gap_pp', 'mas_month', 'mas_date', 'mas_in_window',
              'pre', 'end', 'D0_pct', 'D5_pct', 'm1_bp', 'm1_to_15_bp', 'm15_bp', 'm60_bp',
              'release_to_D0_pct', 'release_to_D5_pct', 'DXY_D5_pct', 'min_bar_activity',
              'prev_bar_activity', 'first_bar_activity', 'close_lag_min']]
    sg.to_csv(CODE / 't08_coverage.csv', index=False, float_format='%.10g')
    soft = d[d.group == 'Below']
    before = soft[soft.mas_month == 'Before']
    matching = np.sign(before.D5_pct) == np.sign(before.DXY_D5_pct)
    assert len(before) == 6 and matching.all()
    checked = d[d.vintage == 'Observed pre-release']
    assert len(checked) == 2 and checked.group.eq('Below').all()
    identified = d[d.basis.str.contains('Bloomberg survey')]
    assert len(identified) == 1
    calendar = d[d.basis == 'Calendar forecast']
    assert len(calendar) == 39
    movement = ['m15_bp', 'D0_pct', 'D5_pct']
    cols = ['Core versus estimate', 'n', '15 min bp', 'D0 %', '+5 %']
    sensitivities = [(f'{name} · {s}', rows) for name, selected in [
        ('Calendar only', calendar), ('All numeric', d), ('Including direction only', cpi[cpi.sign.notna()]),
        ('Avoid MAS through +5', d[~d.mas_in_window])] for s, rows in by_print(selected)]
    relatives = [(f'{relation} · {s}', frame)
                 for relation in ('Before', 'Same', 'After', 'Other')
                 for s, frame in by_print(d[d.mas_month == relation])]
    actions = [(f'{name} · {act}', frame[frame.stance == act]) for name, frame in
               [('From 2006', mas), ('During CPI coverage', mas[mas.event >= cpi.event.min()])]
               for act in MAS]
    state_groups = []
    for name, key, cut in [('5 sessions', 'w', 0), ('21 sessions', 'm', 0),
                           ('50-session MA', 'ma50', 0), ('200-session MA', 'ma200', 0),
                           ('SGS 2y over 5 marks', 'y5', 0), ('SGS 2y over 21 marks', 'y21', 0),
                           ('RV / prior median', 'rv', 1)]:
        for side, mask in [('Above', d[key] > cut), ('At or below', d[key] <= cut)]:
            state_groups.append([name, side, *[cell(part, col) for _, part in by_print(d[mask])
                                              for col in ('D0_pct', 'D5_pct')]])
    for field, n in [('zw', 5), ('zm', 21)]:
        for side, mask in [('z < −1', d[field] < -1), ('−1 to +1', d[field].between(-1, 1)),
                           ('z > +1', d[field] > 1)]:
            state_groups.append([f'{n}-session size', side, *[cell(part, col) for _, part in by_print(d[mask])
                                                             for col in ('D0_pct', 'D5_pct')]])
    coverage = [(f'{row.event.date()} · {row.basis}', d[d.event == row.event])
                for row in pd.concat([identified, checked]).sort_values('event').itertuples()]
    volume = cpi.prev_bar_activity.median(), cpi.first_bar_activity.median()
    late = check[check.minutes == 15].gap_bp.abs()
    long = check[check.minutes == 60].gap_bp.abs()
    eligible = soft.headline_gap_pp.notna()
    notes = [
        '# 08 · Singapore core CPI, survey coverage and MAS',
        '[Scan](../stands_out.md) · [Dated releases](t08_coverage.csv) · [Pre-event states](t08_states.md) · '
        '[Source register](t08_sources.csv) · [Reuters archive receipt](t02_sources.csv) · '
        '[Independent intraday check](t08_clock.csv)',
        '**The first move offers little evidence for chasing it.** Simultaneous headline news and '
        'broad dollar moves both matter. Of the ' + str(eligible.sum()) + ' core misses with a separate '
        f'headline forecast, {(soft.headline_gap_pp < 0).sum()} missed both. '
        'The historical forecasts have mixed provenance. The named survey evidence alone has no directional surprise.',
        '## What is observable',
        'Each release covers the previous month. The sample runs from the first available '
        'Singapore core YoY entry on 23 Aug 2022 through 23 Nov 2026 (52 releases). The reference range is '
        'Jul 2022 to Oct 2026. The XAUUSD-Calendar-Agent archive supplies 47 actuals through Jun 2026 and 39 '
        'numerical forecasts. It omits the underlying provider and survey method. All 48 scheduled entries '
        'through Jul 2026 show 13:00 SGT. The archive '
        'code gives GMT+8 as the default. The same time is assumed on the Aug and Sep reports, and '
        'independently scheduled at 05:00 UTC in Oct and Nov. The seven differences versus the later '
        'AsiaDecoded SingStat core series are marked in the ledger. The study keeps the release reports.',
        'A **named survey** appears once. Taiwan’s Central News Agency on 24 Sep 2026 says the 23 Sep print matched Bloomberg '
        'at 2.2% YoY. A 23 Sep Business Recorder headline calls it above forecast without identifying '
        'the comparison. This scan uses the named survey. Two other inferred matches come from '
        'FastBull citing Reuters on 23 Jan and Reuters on 23 Jul 2026. Each match assumes equality to the '
        'published precision. Sina on 23 Apr 2025 and FastBull on 24 Nov 2025 and 24 Aug 2026 give explicit '
        'estimates. A separate Trading Economics (TE) archive supplies the 23 Oct 2026 consensus.',
        '**Pre-release evidence.** The snapshots immediately preceding each Jan–Jun 2026 print have just '
        'one numerical core forecast, 1.7% on 24 May for 25 May. The next snapshot before the June '
        'release leaves the field empty despite the final calendar showing 1.6%. On 23 Oct, the 04:43 UTC '
        'snapshot gives a 2.3% consensus and a separate 2.4% forecast before the 05:00 UTC release of 2.0%. '
        'Only these two events have numerical estimates independently visible beforehand. Neither establishes '
        'the panel composition or median. The source register gives commit times for these checks.',
        'Direction only comes from Reuters metadata on 23 Apr 2024 and 23 Mar 2026 and a Reuters '
        'headline mirror on 23 Nov 2026. The last item is used only for “below forecast” and is excluded '
        'from the numerical panel. No comparator was recovered on 25 Aug 2025, 23 Feb or 23 Apr 2026. '
        'The surprise is the reported core YoY less the core estimate in percentage points. '
        'The prior value, headline and separate TE forecast never fill a missing estimate.',
        'On 18 Dec at 18:13 UTC the TE archive scheduled November core CPI for 23 Dec at 05:00 UTC '
        '(13:00 SGT), with a 1.6% YoY forecast, 1.5% prior and no consensus. The AsiaDecoded '
        'calendar also gives 23 Dec at 13:00 SGT as expected.',
        '## Returns and samples',
        DAILY + ' ' + INTRA + ' Entries show **median · number higher / observations**. Higher means '
        'a weaker SGD. Samples overlap. Numeric coverage ends on 23 Oct 2026.',
        comparative(coverage, movement, ['Survey or prior snapshot', *cols[1:]]),
        comparative(sensitivities, movement, cols),
        '### Separate the first minute from subsequent moves',
        INTRA + ' The final two columns also start immediately before 13:00 SGT and run through the NY '
        '17:00 closes on D0 and five sessions later. The difference from prior-close returns includes the '
        'move into the release. A change in hit rate across anchors cannot establish a reversal.',
        comparative(by_print(d), ['m1_bp', 'm1_to_15_bp', 'm15_bp', 'release_to_D0_pct', 'release_to_D5_pct'],
                    ['Core', 'n', 'First minute bp', 'Next 14 min bp', 'First 15 min bp',
                     '13:00 to D0 %', '13:00 to +5 %']),
        'The OANDA mirror timestamps one-minute bars at the start in Unix seconds. The 12:59 bar is the '
        'last pre-release mark. All 52 releases have exact 13:00, 13:01, 13:15 and 14:00 SGT boundaries '
        'with positive activity. Median activity in the 12:59 and 13:00 bars was '
        f'{volume[0]:g} and {volume[1]:g} respectively. The vendor volume field is an activity check only. '
        f'All 52 release-day daily closes match the last minute close at or before NY 17:00 (max lag '
        f'{cpi.close_lag_min.max():g} minutes). One bp equals 0.01% of spot. These marks omit the spread and latency.',
        'The Yahoo SGD=X return over 13:00–14:00 SGT differs from OANDA by a median absolute '
        f'{long.median():.2f} bp and max {long.max():.2f} bp over 24 releases from 23 Dec 2024 through '
        f'23 Nov 2026. The 13:00–13:15 check covers only 23 Oct and 23 Nov 2026 (max gap {late.max():.2f} bp). '
        'Both feeds show small declines on both dates despite the soft readings. The optional '
        '`python code/t08.py --check-yahoo` checks against Yahoo while its rolling history is available. '
        'Normal replay uses the saved derived Yahoo changes.',
        '## Policy calendar',
        DAILY + ' The 15-minute window runs from just before 13:00 SGT to 13:15. The labels refer to '
        'the **CPI release month** relative to the calendar month of an '
        'actual MAS statement. Before and after mean exactly one month apart. Other means neither same '
        'nor adjacent. This is a retrospective grouping. Six of the 13 same-month numerical comparisons '
        'include a statement between release and +5. April and October decisions often precede the release.',
        comparative(relatives, movement, cols),
        'The 18 Dec Economic Atlas calendar puts the next statement **by** 29 Jan 2027. December would '
        'be a month before a January decision. Of the six previous misses in that group, only one was a '
        'December print. DXY moved in the same direction as USDSGD in all six through +5. DXY uses its own '
        'daily closes on the same start and end dates, without filling gaps.',
        table(['Soft release', 'Next statement', 'Prior NY close', '+5 end', 'D0 %', '+5 %', 'DXY +5 %'],
              [[r.event.date(), r.mas_date.date(), r.pre.date(), r.end.date(), fmt(r.D0_pct),
                fmt(r.D5_pct), fmt(r.DXY_D5_pct)] for r in before.itertuples()]),
        '### Statement dates separately',
        DAILY + ' HuwaWei’s MAS policy tracker supplies the announced stance from 11 Apr 2006 to '
        '14 Oct 2026, including three off-cycle actions. The 43 dates through 2024 also match WorldCentralBanks. '
        'Macrodrive confirms the four 2026 dates. The 08:00 SGT assumption assigns days only. Policy '
        'stances describe decisions, irrespective of what had been priced. The matched period starts on '
        '23 Aug 2022. CPI and policy samples can overlap.',
        comparative(actions, ['D0_pct', 'D5_pct'], ['Action', 'n', 'D0 %', '+5 %']),
        '## Conditioning within surprise direction',
        DAILY + ' Each pair below is D0 then +5. Price and yield changes are split at zero, trends '
        'at the indicated moving average and RV at the prior annual median. The domestic 2y uses '
        'SGS benchmark dealer buying yields. All 706 overlapping daily observations from the two '
        'archives agree. No separate SGD leveraged-funds contract was identified in CFTC TFF.',
        table(['Prior state', 'Bucket', 'Below D0', 'Below +5', 'In line D0', 'In line +5', 'Above D0', 'Above +5'],
              state_groups),
    ]
    (CODE / 't08_audit.md').write_text('\n\n'.join(notes) + '\n')


def main(check_yahoo=False):
    prepare()
    cpi, mas, target = panels()
    check = verify_clock(cpi, check_yahoo)
    d = cpi[cpi.estimate.notna()].copy()
    record('08', 'USDSGD', d, target, ['D0_pct', 'D5_pct', 'm1_bp', 'm1_to_15_bp', 'm15_bp'],
           DAILY + ' ' + INTRA + ' The 2y is SGS. Context gives core versus estimate, then CPI release month relative to MAS.',
           label='USDSGD · core CPI with numerical estimates')
    record('08', 'USDSGD', mas, target, ['D0_pct', 'D5_pct'],
           DAILY + ' The 2y is SGS. Stance is the announced MAS action.',
           label='USDSGD · MAS statements')
    write_audit(cpi, d, mas, check)
    graphic(d)
    soft, _, hot = [x for _, x in by_print(d)]
    before = soft[soft.mas_month == 'Before']
    hot_up = hot[hot.w > 0].D5_pct
    hot_down = hot[hot.w < 0].D5_pct
    assert soft.m1_bp.gt(0).sum() == soft.m15_bp.gt(0).sum() == 19
    assert len(soft) == 20 and soft.m1_to_15_bp.gt(0).sum() == 9
    assert before.D5_pct.gt(0).sum() == 5 and hot_up.gt(0).sum() == 7 and hot_down.lt(0).all()
    rows = by_print(d) + [('Below · month before MAS', before),
                          ('Below · MAS month', soft[soft.mas_month == 'Same']),
                          ('At Bloomberg survey · 23 Sep 2026', d[d.basis.str.contains('Bloomberg survey')]),
                          ('Below TE consensus · 23 Oct 2026', d[d.basis.str.startswith('TE ')])]
    summary = comparative(rows, ['D0_pct', 'D5_pct', 'm15_bp'],
                          ['Core vs estimate', 'n', 'D0 %', '+5 %', '15 min bp'])
    body = f"""
**Avoid chasing a soft print.** For November core CPI on 23 Dec at 13:00 SGT, the 18 Dec Trading Economics archive shows a 1.6% forecast, prior 1.5% and blank consensus. Of 52 releases from Aug 2022 to Nov 2026, 46 have numerical comparisons, including 39 calendar forecasts. Only one report names a survey. The last four rows are subsets.

{DAILY} The 15-minute window runs from just before 13:00 to 13:15 SGT. Cells show **median · up/n**.

{summary}

After misses, USDSGD rose 19/20 from just before 13:00 to 13:01 SGT ({fmt(soft.m1_bp.median())} bp) but 9/20 from 13:01 to 13:15 ({fmt(soft.m1_to_15_bp.median())} bp). Spreads are unknown. The pair gained {fmt(target.w, signed=False)}% over the five sessions to 18 Dec. After hot prints, it rose through +5 in 7/10 cases with prior five-session gains and 0/6 with losses.

MAS is due by 29 Jan 2027. DXY moved the same way through +5 on all six misses one month before a statement. [Survey checks, MAS decisions and release dates](code/t08_audit.md)
"""
    publish('08', title='Singapore core CPI and USDSGD', body=body,
            headline='On Singapore core CPI misses versus mixed estimates, USDSGD rose 19/20 from just before 13:00 to 13:01 SGT '
                     'but 9/20 from 13:01 to 13:15. It rose 11/20 from prior NY 17:00 to release-day NY 17:00.',
            n=len(soft), caveat='Only one named survey in 46 comparisons. Headline CPI also missed in 16/18 overlapping cases. Spreads unknown.',
            assets=['USDSGD'],
            wanted=['Singapore core CPI survey medians and the 23 Dec poll. Bloomberg, Reuters, Investing, '
                    'Trading Economics, MAS and SingStat direct pages were outside the allowlist. The '
                    '18 Dec public calendar archive leaves consensus blank.',
                    'Dukascopy USDSGD minute bids for 23 Nov returned HTTP 503. Yahoo provides only a short '
                    'intraday cross-check. No bid/ask execution series was available.'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-yahoo', action='store_true')
    main(parser.parse_args().check_yahoo)
