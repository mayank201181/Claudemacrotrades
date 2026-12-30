"""Topic 17. Run from research/d08 after markets.py. Cached inputs stay outside Git."""
import pandas as pd
from common import GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CODE, END
from t17_rates import DIR, acquire, calendar, decisions, live, meetings, pricing
from t17_attribution import labels, summary


def save(frame, slug):
    frame.to_csv(CODE / f't17_{slug}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def ratio(x, key='hiked'):
    z = x[key].dropna()
    return f'{int(z.sum())}/{len(z)}'


def register(high, future):
    """Prior-close states at the decision and an earlier panel for the final-month path."""
    y = price('US2Y')
    result = {}
    for asset, px, kind, early in [('US2Y', y, 'yield', False), ('ZQ', future, 'price', True)]:
        st = states(asset, px=px, kind=kind, local=early)
        assert st.index[-1] == END
        # CFTC reports arrive after 15:00 NY. Exclude same-day releases for both assets.
        assert (st.released.isna() | (st.released < st.pre)).all()
        # Decision reaction. Days count actual prints on this market's calendar.
        i = px.index.searchsorted(high.index)
        assert px.index[i].equals(high.index)
        d = st.iloc[i - 1].reset_index(drop=True)
        d['event'] = high.index
        d['entry'] = d.pre
        d['quote'] = high.quote.values
        d['priced_bp'] = high.priced_bp.values
        d['decision_bp'] = high.actual_bp.values
        d['hiked'] = high.hiked.values
        d['context'] = [f'{v:.1f} bp at screen' for v in high.priced_bp]
        for h in (0, 5):
            d[f'date_{h}'] = px.index[i + h]
            d[f'd{h}_bp'] = ((px.iloc[i + h].values - px.iloc[i - 1].values) * 100).round(8)
        assert (d.entry < d.event).all() and (d.date_5 > d.event).all()
        if asset == 'US2Y':
            description = '2y CMT moves and all prior moves in bp.'
            title = '2y Treasury before the FOMC'
        else:
            title = 'Nearby Fed funds futures before the FOMC'
            description = ('Prior price moves in %. D0 and +5 in price points × 100. '
                           'A rise means a lower implied rate. Unadjusted rolls affect moves and RV.')
        rule = ('Any hike ≥80% at the last quote on or before one calendar month before the FOMC. '
                'From the previous observed close to decision day and five subsequent closes. '
                'Decision is the Fed change in bp. ' + description)
        record('17', asset, d, st.iloc[-1], ['decision_bp', 'd0_bp', 'd5_bp'], rule, label=title)
        result[asset] = d
        result[f'{asset}_target'] = st.iloc[-1]

        # Last close strictly before the pricing observation, so the state cannot use the quote.
        j = px.index.searchsorted(high.quote)
        a = st.iloc[j - 1].reset_index(drop=True)
        a['event'] = high.index
        a['entry'] = high.quote.values
        a['exit'] = high.last_quote.values
        a['context'] = [f'entry {t:%Y-%m-%d}' for t in high.quote]
        a['decision_bp'] = high.actual_bp.values
        a['priced_bp'] = high.priced_bp.values
        a['reprice_bp'] = high.reprice_bp.values
        a['hiked'] = high.hiked.values
        assert (a.pre < a.entry).all() and (a.entry < a.exit).all() and (a.exit < a.event).all()
        scale = '2y CMT state in bp' if asset == 'US2Y' else 'Nearby futures price changes in %, including unadjusted rolls,'
        record('17', asset, a, st.iloc[-1], ['reprice_bp', 'decision_bp'],
               scale + ' at the last close strictly before the ≥80% pricing observation. '
               'Step repricing in bp from that observation (last quote on or before one calendar '
               'month before the FOMC) to the last quote before the decision. Decision in bp.',
               label=title.replace('the FOMC', 'the one-month screen'))
        result[f'{asset}_screen'] = a
    return result


def graph(x, g, narrow):
    high = x[x.over80]
    f, left = chart('All three holds in the ≥80% sample had 20–25 bp priced',
                    '1994–2026  ·  Last quote on or before one calendar month before the FOMC to the scheduled decision',
                    height=4.3)
    left.set_position([.17, .23, .27, .47])
    right = f.add_axes([.68, .23, .26, .47])
    f.text(.038, .74, 'Any hike delivered', weight='bold', fontsize=11)
    f.text(.525, .74, 'Mean absolute daily repricing, bp', weight='bold', fontsize=11)
    left.grid(False)
    left.grid(axis='x')
    lines = [('70 to <80%', x[x.hike_pct.between(70, 80, inclusive='left')]),
             ('≥80%, all', high), ('20–25 bp', high[high.priced_bp <= 25]),
             ('Over 25 bp', high[high.priced_bp > 25])]
    for j, (_, df) in enumerate(lines):
        value = df.hiked.mean() * 100
        left.barh(j, 100, color='#edf2f4', height=.54)
        left.barh(j, value, color=[GREY, NAVY, TEAL, NAVY][j], height=.54)
        left.text(2.1, j, f'{ratio(df)}   ·   {value:.0f}%', ha='left', va='center',
                  color='white', fontsize=9, weight='bold')
    left.set(yticks=range(len(lines)), yticklabels=[l for l, _ in lines], xlim=(0, 100),
             ylim=(3.5, -.5), xticks=[0, 50, 100], xticklabels=['0%', '50%', '100%'])
    right.grid(axis='x')
    bars = [('Surprise', g, NAVY), ('Speaker', g, GREY),
            ('Surprise', narrow, TEAL), ('Speaker', narrow, GREY)]
    for j, (event, group, color) in enumerate(bars):
        v = group.loc['US releases and Fed', event]
        value = v.mean_abs_bp
        right.barh(j, value, color=color, height=.54)
        right.text(value + .06, j, f'{value:.2f} ({int(v.n)})', ha='left', va='center',
                   fontsize=9, weight='bold', color=color)
    right.axhline(1.5, color='#cadae0', lw=1)
    right.set(yticks=range(4), yticklabels=['All  ·  data', 'All  ·  Fed', '20–25  ·  data', '20–25  ·  Fed'],
              xlim=(0, 3.6), ylim=(3.5, -.5), xticks=[0, 1, 2, 3])
    finish(f, '17', 'Right panel covers the 14 qualifying meetings in 2017–26. Screen to last pre-vote quote, daily changes (n). '
           'Excludes overlaps and changes of method. Source · ZQ, FedWatch, Board, C03 and Forex Factory.')


def evidence(x, panels, path, g, narrow, now):
    high = x[x.over80]
    match = high[high.priced_bp <= 25]
    misses = high[high.hiked.eq(0)]
    anchors = x[x.base80]
    full = x[x.specific80]
    assert len(x) == 264 and len(high) == 38 and len(match) == 17
    assert set(misses.index.strftime('%Y-%m-%d')) == {'1994-12-20', '1996-08-20', '2000-06-28'}
    assert (misses.positive_vol == 0).all()
    assert x.loc['2026-10-28', 'hike_pct'] == 70.3
    assert 'Silicon Valley Bank' in (DIR / 'fed20230312.htm').read_text()
    assert 'pace of' in (DIR / 'powell20230307.htm').read_text()
    assert (high.quote < high.index).all()
    ad = path.loc[(path.scope == 'US releases and Fed') & path.kind.eq('Surprise')]
    top2 = ad.market_bp.abs().nlargest(2)
    assert set(ad.loc[top2.index, 'end'].dt.strftime('%F')) == {'2022-07-13', '2022-09-13'}
    switches = path.kind.eq('Method changed')
    comparisons = [
        ('Any hike ≥80%', high), ('20–25 bp', match), ('Over 25 bp', high[high.priced_bp > 25]),
        ('At least 70%, below 80%', x[x.hike_pct.between(70, 80, inclusive='left')]),
        ('Any hike below 80%', x[~x.over80 & x.hiked.notna()]),
        ('Specific hike increment ≥80%', full),
        ('Any hike ≥80%, positive volume on all legs in the sample contract archive', high[high.positive_vol.eq(1)]),
        ('20–25 bp with positive volume on all legs', match[match.positive_vol.eq(1)]),
        ('Any hike ≥80%, all except intermeeting actions after the screen', high[high.intermeeting.eq('')]),
        ('Still at least 20 bp at final pre-decision quote', high[high.last_bp >= 20]),
        ('Below 20 bp at final pre-decision quote', high[high.last_bp < 20])]
    tests = table(['Screen at one calendar month', 'Any hike / n', 'Nearest size / n', 'Mean step bp', 'Mean decision bp'],
                  [[n, ratio(z), ratio(z, 'hit_size'), fmt(z.priced_bp.mean()), fmt(z.actual_bp.mean())]
                   for n, z in comparisons])
    check = table(['Alternative selection', 'Any hike / n', 'Observations differing from primary'],
                  [[label, ratio(x[flag]), int(flag.ne(x.over80).sum())]
                   for label, flag in [('Last quote at least 30 calendar days before vote', x.p_30d >= 80),
                                       ('Move the calendar cutoff one day earlier', x.p_twin >= 80),
                                       ('Use published overnight or old target instead of nearby spread', x.base80)]])
    attr_rows = []
    for title, values, scope in [('1994–95 · payrolls only', g, 'Payrolls only'),
                                 ('1996–2006 · payrolls and Board', g, 'Payrolls and Board'),
                                 ('2017–26 · six releases and Fed', g, 'US releases and Fed'),
                                 ('↳ 20–25 bp only', narrow, 'US releases and Fed')]:
        for kind, v in values.loc[scope].iterrows():
            if not v.n:
                continue
            attr_rows.append([title, kind, int(v.n), int(v.meetings), fmt(v.mean_abs_bp, signed=False),
                              fmt(v.median_abs_bp, signed=False), fmt(v.mean_bp), f'{v.share_pct:.1f}%'])
    tag_table = table(['Calendar', 'Tag', 'Days', 'Votes', 'Mean abs', 'Median abs', 'Signed mean', 'Share of abs'],
                      attr_rows)
    split_rows = []
    for key, name in [('US2Y_screen', '2y before pricing'), ('ZQ_screen', 'ZQ before pricing'),
                      ('US2Y', '2y before FOMC'), ('ZQ', 'ZQ before FOMC')]:
        q = panels[key]
        for col, label, cut in [('w', '5-mark change', 0), ('m', '21-mark change', 0),
                                ('ma50', '50-day MA', 0), ('ma200', '200-day MA', 0),
                                ('rv', 'RV ratio', 1), ('pctile', 'Fund rank', 50)]:
            u, l = q[q[col] > cut], q[q[col] <= cut]
            var = 'reprice_bp' if key.endswith('_screen') else 'd0_bp'
            split_rows.append([name, label, ratio(u), fmt(u[var].median()), ratio(l), fmt(l[var].median())])
    split_table = table(['State', 'Threshold', 'High hikes / n', 'Median bp', 'Low hikes / n', 'Median bp'], split_rows)
    nn = pd.read_csv(CODE / 't17_sources.csv').set_index('file')
    powell = nn.at['powell20230307.htm', 'url']
    bank = nn.at['fed20230312.htm', 'url']
    wt = top2.sum() / ad.market_bp.abs().sum()
    positive, negative = ad.news.str.contains('[+]'), ad.news.str.contains('-')
    assert (positive ^ negative).all()
    above, below = ad.loc[positive, 'market_bp'], ad.loc[negative, 'market_bp']
    outside = ad.market_bp.drop(top2.index).abs()
    speech = g.loc['US releases and Fed', 'Speaker']
    points = path[path.scope.eq('US releases and Fed')].set_index('end')
    article = f"""# 17 · Fed hike pricing and the last month

[Scan](../stands_out.md) · [Meeting ledger](t17_meetings.csv) · [C12 states and neighbours](t17_states.md) · [Daily changes](t17_moves.csv) · [Sources](t17_sources.csv)

**The 20–25 bp group is the closer match to January.** At 17:00 NY on 21 Dec 2026 ZQF27 closed at {now.jan_close:.3f} and ZQG27 at {now.feb_close:.3f}. Their rate spread of {now.feb_minus_jan_rate_bp:.1f} bp × 31/27 gave **{now.priced_bp:.2f} bp** for 27 Jan. No February meeting. Under hold/+25 only, paying the step has {25-now.priced_bp:.2f} bp left on a hike and {now.priced_bp:.2f} bp at risk on a hold. The [closing-hour calculation](t17_live.csv) uses traded 16:00–17:00 NY bars. The calendar cutoff is Sunday 27 Dec. Use the last available close by then. Monday's 21 Dec reading is provisional.

## Delivery

{len(x)} scheduled slots from 4 Feb 1994 through 9 Dec 2026. The 18 Mar 2020 cancellation stays in the ledger with a blank outcome. Of {x.hiked.count()} completed decisions, {int(x.hiked.sum())} raised the target or upper bound. Each observation starts at the last available quote on or before the same day one calendar month earlier, with a month-end fallback. The endpoint is the scheduled FOMC announcement, even if there was an intermeeting move. The final price is the last eligible pre-decision reading within four days. Rows below overlap.

{tests}

The 20–25 bp sample embeds {match.hike_pct.mean():.1f}% on average and delivered {100*match.hiked.mean():.1f}%. All {len(misses)} holds came from 20 Dec 1994, 20 Aug 1996 and 28 Jun 2000. The archive shows zero volume throughout the early history. It cannot establish tradeability. Its price rows are retained for coverage. The two later misses had lost most of the priced step before the decision. The 1994 year-end spread still priced {high.loc['1994-12-20','last_bp']:.1f} bp. A year-end basis or risk premium could inflate it. One setup, May 1994, had an intervening April hike.

{check}

The alternative base calculation uses the known policy target before 2008 and the latest effective funds rate dated strictly before each quote thereafter. Read the meeting contract against this rate, scaled by calendar days over days left after the vote. With fewer than four days left take the next clean month directly. Retain direct FedWatch probabilities. It admits {len(anchors)-len(high)} additional meetings, including October and December 2008 when the Fed cut. It can magnify overnight basis distortions. Small changes in the entry day can also switch membership. Moving the cutoff back one day replaces December 2026 with December 2018.

## What shifted during the final month

From the initial quote to the last quote strictly before the scheduled FOMC. Each row pools adjacent observed closes within those paths. Units are bp of the priced step. Days count intervals and votes count distinct meetings. A larger average move can still account for a smaller share of the total absolute change. The last block is a subset.

{tag_table}

From 2017 to 2026, {len(ad)} surprise intervals had no scheduled Fed speakers or minutes. When releases beat survey, the implied step rose on {int(above.gt(0).sum())}/{len(above)} intervals, with median change {fmt(above.median())} bp. When releases missed, the step fell on {int(below.lt(0).sum())}/{len(below)}, with median change {fmt(below.median())} bp. All nonzero surprises within the same interval shared the same sign.

Two CPI days (13 Jul and 13 Sep 2022) account for {wt:.0%} of absolute surprise-only repricing. The July move was {fmt(points.at['2022-07-13','market_bp'])} bp. The other {len(outside)} surprise intervals averaged {outside.mean():.2f} bp in absolute terms against {speech.mean_abs_bp:.2f} bp across {int(speech.n)} speaker intervals. The greater frequency of speeches lifts their share of all absolute moves to {speech.share_pct:.1f}%.

[Powell’s 7 Mar 2023 testimony]({powell}) coincided with {fmt(points.at['2023-03-07','market_bp'])} bp. On 13 Mar, after the [bank funding announcement]({bank}), the step fell {abs(points.at['2023-03-13','market_bp']):.2f} bp from 10 Mar. The latter move sits in Other. Co-occurrence cannot establish what caused a move.

- The 1994–2006 payroll surprise is Bauer and Swanson’s latest NFP surprise at each FOMC, matched to the latest ALFRED first-vintage release date by that decision. Use it only if the date lies inside the pricing window. Board speeches and testimony start in 1996. [Dates and links](t17_board.csv) use day-only publication labels and include non-policy topics. The first five qualifying meetings have payroll tags alone. There are no qualifying meetings in 2007–16.
- For the 14 qualifying meetings in 2017–26, data means any nonzero C03 actual minus survey for payrolls, ISM manufacturing, retail sales, headline or core CPI, or core PCE. Of {len(ad)} surprise intervals without speakers or minutes, {int(ad.news.str.contains('retrospective').sum())} rely on a retrospectively collected survey. The speaker flag covers Forex Factory scheduled FOMC-member or Fed-chair appearances and testimony. It misses unscheduled interviews. Minutes take priority. Both denotes a speaker and surprise, Speaker allows in-line data. Other can contain market stress and releases outside this basket. The assumed closing hour is 15:00 NY for historical daily futures and 17:00 for the December 2026 archive. Assign timed events strictly after the prior cutoff through the current cutoff. Early closes and actual speaking times can differ.
- The [daily ledger](t17_moves.csv) retains all {len(path)} consecutive intervals. Total bp reconciles to final minus starting price. Market bp uses changes of the same contracts and day-count scaling, holding the overnight basis fixed to avoid jumps from a new realized fixing. Drop {int(switches.sum())} method changes from attribution. The [breakdown](t17_attribution.csv) also reports mean absolute raw changes. No weights for the number of speakers or the size of a surprise.

## Price and position before the event

For the first two panels, state ends at the last 2y or ZQ close strictly before the screen quote. The median is the change in implied step from that screen through the last pre-FOMC quote. For the other panels, state ends at the last close before the vote. The median is the D0 change from that close to the announcement-day close in 2y yield bp or ZQ price change × 100. A higher ZQ price indicates a lower rate. High means positive change, above the MA, RV above its prior-year median, or fund rank above 50. Low includes equality. The [full tables](t17_states.md) separate flats and move sizes, include the two-year control and show seven earlier paths per comparison.

{split_table}

CFTC TFF futures-only leveraged funds cover 2y notes (042601) and Fed funds (045601), each in futures orientation. Use publications through the day before the market mark to exclude same-day 15:30 NY releases. Nearby ZQ uses the calendar delivery month through 15 Sep 2023, Yahoo's nearby thereafter through 18 Dec 2026 and the December contract’s 16:00–17:00 NY hour on 21 Dec. The unadjusted continuation can jump on rolls, particularly at month-end. It is used for states and descriptive price changes only.

## Reconstruction

- [Board calendars and rate tables](t17_sources.csv) supply the scheduled inventory and target changes. USMPD independently checks regular announcements through July 2026. The 15 Sep 2003 preliminary meeting has its decision on 16 Sep. Use the target point then the range upper bound. From 2015 subtract one day from effective dates. Nine intermeeting changes appear in the Board history since 1994. The scheduled decision is the delivery criterion.
- Follow [D06 pricing](https://github.com/mayank201181/Claudemacrotrades/blob/c1de7ecf3bbf1a9045e678c2fc3b257077ca85c9/research/d06/code/t04_pricing.py) and [C12 accruals](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/rates.py). Let D be calendar days in the meeting month and d the decision day. Keep the old rate through d. For an adjacent clean month after the meeting, take next less meeting-month implied rate times D/d. With a clean preceding month, take meeting less prior times D/(D−d). Prefer lower leverage where possible and require at least four days in the denominator. Otherwise use the old target through 2007 or prior published effective funds thereafter, stripping elapsed days using H.15. A term premium or a shift in the effective-rate basis is observationally indistinguishable from a policy repricing.
- Historical named ZQ prices come from the public pyfedwatch sample through 15 Sep 2023. The ZQ.c chain uses completed UTC day bars eligible one calendar day later until 23 Aug 2024. Named aistatcharts contracts run through July 2026. For the final three votes sum the FedWatch archive’s mass on higher targets. The 28 Sep 2026 snapshot still identifies the old target. Measure against the Board's already announced 375–400 range, giving {x.loc['2026-10-28','hike_pct']:.1f}% for October. Ignore legacy intraday snapshots. The September final close is therefore missing.
- Outside that direct archive, any-hike probability assumes adjacent 25 bp steps and equals the signed step divided by 25, bounded to zero and one. A mean of more than 25 bp enters the high group automatically. This is a proxy. Futures means do not identify a general distribution. The specific-size alternative requires at least 80% on a positive 25 bp grid point, equivalent to being within 5 bp of it. Delivery in that row is also shown for the exact nearest size. No realized hike size enters the screen.

Run `python code/t17.py` after the shared market build. [Topic receipts](t17_sources.csv) identify dated inputs. [Shared receipts](market_sources.csv) cover H.15, 2y CMT, DXY and TFF. Historical quotes and survey snapshots can be revised.
"""
    (CODE / 't17_audit.md').write_text(article)
    return wt


def run(schedule, actions, prices, front):
    now = live()
    x = meetings(schedule, actions, prices)
    x = x.drop(columns='market_delta_bp')
    high = x[x.over80]
    match = high[high.priced_bp <= 25]
    other = high[high.priced_bp > 25]
    panels = register(high, front)
    path, links = labels(prices, high)
    g = summary(path)
    narrow = summary(path[path.event.isin(match.index)])
    save(x.reset_index(), 'meetings')
    save(path, 'moves')
    save(links, 'board')
    save(pd.concat([g, narrow], keys=['All ≥80%', '20–25 bp'], names=['sample']).reset_index(),
         'attribution')
    cpi_share = evidence(x, panels, path, g, narrow, now)
    graph(x, g, narrow)

    def changes(group, tag):
        row = group.loc['US releases and Fed', tag]
        return f'{row.mean_abs_bp:.2f} ({int(row.n)})'

    larger = summary(path[path.event.isin(other.index)])
    cases = table(['Implied step', 'Hike / n', 'Surprise only', 'Speaker without surprise'],
                  [['All ≥80%', ratio(high), changes(g, 'Surprise'), changes(g, 'Speaker')],
                   ['20–25 bp', ratio(match), changes(narrow, 'Surprise'), changes(narrow, 'Speaker')],
                   ['Over 25 bp', ratio(other), changes(larger, 'Surprise'), changes(larger, 'Speaker')]])
    state = panels['US2Y']
    up, low = state[state.w > 0], state[state.w <= 0]
    headline = (f'With 20–25 bp priced one calendar month before the FOMC, {ratio(match)} votes '
                f'delivered a hike. The 27 Jan step was {now.priced_bp:.2f} bp at 17:00 NY on 21 Dec.')
    caveat = ('Historical odds mostly reconstructed from futures. All three misses predate 2001, '
              'with no usable volume. The 27 Dec pricing cutoff is still ahead.')
    recent = panels['ZQ_target']
    active = match[match.positive_vol.eq(1)]
    body = f"""**Avoid chasing the January hike.** At 17:00 NY on 21 Dec the 27 Jan step was {now.priced_bp:.2f} bp ({now.binary_pct:.1f}% under hold/+25). Paying offers {25-now.priced_bp:.2f} bp against {now.priced_bp:.2f} bp at risk. Revisit below 20 bp if the inflation outlook holds. ZQ leveraged funds ranked at the {recent.pctile:.0f}th percentile over three years ({recent.report:%d %b} report). The one-month cutoff is Sunday 27 Dec.

Last available quote on or before one calendar month before each 1994–2026 FOMC → decision. Most odds use adjacent 25 bp outcomes inferred from futures. Last two columns give mean absolute daily repricing in bp (n) through the final pre-vote quote for the 14 qualifying meetings in 2017–26. Excludes overlaps, minutes and changes of method.

{cases}

All three holds predate 2001 and lack volume data. At 20–25 bp with positive volume on all legs, {ratio(active)} hiked. Two CPI days in 2022 account for {cpi_share:.0%} of absolute surprise-only repricing. Only five recent votes fit 20–25 bp. With the 2y up over five sessions to the pre-FOMC close, {ratio(up)} hiked and the median 2y move to D0 was {fmt(up.d0_bp.median(), 0)} bp. Flat/down gave {ratio(low)} and {fmt(low.d0_bp.median(), 0)} bp. [Pricing assumptions and daily moves](code/t17_audit.md)"""
    publish('17', 'Fed hikes priced a month ahead', body, headline, len(match), caveat,
            ['Fed funds futures', 'US2Y'],
            wanted=['Full 1994–2026 timestamped FedWatch probabilities, early ZQ volumes and intraday '
                    'speaker and survey records. Expired Aug–Nov 2026 Yahoo ZQ contracts returned 404.'])


if __name__ == '__main__':
    acquire()
    calendar_dates, policy = calendar(), decisions()
    run(calendar_dates, policy, *pricing(calendar_dates, policy.target_bp / 100))
