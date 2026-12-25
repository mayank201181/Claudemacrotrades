"""China NBS manufacturing release scan. Run from research/d11 after common markets."""
import json

import exchange_calendars as xc
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import price, states, record, report_states, table, fmt, chart, finish, NAVY, TEAL, BRICK, GREY
from sources import BASE, CODE, END, NY, OUTPUT, WORK
from t09_inputs import FX, HOUR, VENUES, export, extract, schedule, surprises

TITLE = 'China official manufacturing PMI versus consensus'
ASSETS = dict(HSCEI='HSCEI', CSI300='CSI 300', USDCNH='USD/CNH', AUDUSD='AUD/USD', HG='Copper')
GROUPS = ['Miss', 'Ordinary', 'Beat', 'All']
WINDOW = ('1 Jan 2012–30 Nov 2026 releases. H = pre-print → first tradable hour, D0 = same origin → first '
          'close. Daily fallback starts at the previous close. Next = D0 → following close. Returns in %, '
          'capped at release +2 calendar days. Year-end falls on an endpoint, never inside a leg.')
DAY = pd.Timedelta(days=1)
GRID = f'https://github.com/mayank201181/Claudemacrotrades/blob/{BASE}/countries/calendar.csv#L230'
LIVE = ('https://github.com/m4rk-lewis/FinBERT_feat_eng_for_Momentum_Transformer/blob/'
        'f8bc72ac879c5c3551da462c115f17391fe68fab/twitter/forexlive-2021.csv#L18715')


def setup(a):
    """Restore unobserved sessions before counting. Exchange holidays never create a flat mark."""
    x = price(a)
    assert x.reindex(pd.date_range('2026-12-22', END)).notna().all()
    s = states(a)
    if a in FX:
        gaps = pd.DatetimeIndex(pd.read_csv(OUTPUT / (a + '_blank.csv'), parse_dates=['date']).date)
    else:
        cal = VENUES[a] if a != 'HG' else 'XNYS'
        expected = xc.get_calendar(cal, start='2011-01-01', end='2026-12-31').sessions
        gaps = expected[expected <= END].difference(x.index)
    grid = x.index.union(gaps)
    z = s.reindex(grid)
    # Propagate any missing index or HG observation to every affected lookback.
    if len(gaps):
        blank = pd.Series(grid.isin(gaps), index=grid)
        for n, cols in [(6, ['w','w_start']), (22, ['m','m_start']), (50, ['ma50','mean50']),
                        (200, ['ma200','mean200']), (258, ['zw']), (274, ['zm']), (273, ['rv'])]:
            z.loc[blank.rolling(n, min_periods=1).max().eq(1), cols] = np.nan
    return x.reindex(grid), z


def daily(a, data):
    x, z = setup(a)
    pos = x.index.searchsorted(data.event)
    pre = x.index[pos-1]
    panel = data.copy()
    panel['pre'] = pre
    panel['prior_close'] = x.reindex(pre).to_numpy()
    if a in ('HSCEI', 'CSI300'):
        calendar = xc.get_calendar(VENUES[a], start='2011-01-01', end='2026-12-31')
        panel['prior_utc'] = calendar.schedule.loc[pre, 'close'].to_numpy()
    else:
        hour = 17 if a in FX else 13
        panel['prior_utc'] = (pre + hour*HOUR).tz_localize(NY).tz_convert('UTC')
    for i, key, label in [(0, 'd0_date', 'close'), (1, 'next_date', 'following')]:
        panel[key] = x.index[pos+i]
        panel.loc[panel[key] > panel.event + 2*DAY, key] = pd.NaT
        panel[label] = x.reindex(panel[key]).to_numpy()
    assert panel.prior_utc.lt(panel.when).all()
    assert panel.pre.lt(panel.event).all()
    panel['asset'] = a
    panel['context'] = panel.group + ' · ' + panel.reference
    panel = panel.join(z.drop(columns=['pre']), on='pre')
    return panel, z.loc[END]


def observed(panel, bars):
    x = panel.merge(bars, on=['event', 'asset'], how='left', validate='one_to_one')
    x['H'] = 100 * (x['first'] / x.before - 1)
    x['anchor'] = x.before.fillna(x.prior_close)
    x['clock'] = x.clock.fillna('prior close')
    copper = (x.asset == 'HG') & x.before.notna()
    # Do not splice a nearby settlement to a different generic's intraday bar.
    x.loc[copper, 'close'] = x.loc[copper, 'hg_d0']
    x.loc[copper, 'following'] = x.loc[copper, 'hg_next']
    x['D0'] = 100 * (x.close / x.anchor - 1)
    x['Next'] = 100 * (x.following / x.close - 1)
    x['boundary'] = pd.NaT
    for n, row in x.iterrows():
        if not row.reference.endswith('-12'):
            continue
        mark = pd.Timestamp(row.reference + '-31')
        # 31 December is either a pre-mark or D0. On a closure use the last open cash close.
        if pd.isna(row.d0_date):
            continue
        if row.d0_date <= mark:
            assert row.d0_date == mark
            x.at[n, 'boundary'] = row.d0_date
        else:
            assert row.pre <= mark
            x.at[n, 'boundary'] = row.pre
    x['to_turn'] = x.D0.where(x.d0_date.eq(x.boundary))
    x['from_turn'] = x.Next.where(x.d0_date.eq(x.boundary)).combine_first(x.D0.where(x.pre.eq(x.boundary)))
    x['after_turn_next'] = x.Next.where(x.pre.eq(x.boundary))
    x['dec'] = x.reference.str.endswith('-12') & x.reference.ge('2012-12')
    assert x.next_date.le(x.event + 2*DAY)[x.Next.notna()].all()
    assert not x.loc[x.H.notna(), ['start_utc','end_utc']].isna().any().any()
    return x


def panels(refresh=False):
    data = surprises()
    frames, targets = {}, {}
    for a in ASSETS:
        frames[a], targets[a] = daily(a, data)
    bars = extract(frames, refresh=refresh)
    for a in ASSETS:
        frames[a] = observed(frames[a], bars)
    cols = ['asset', 'event', 'clock_SGT', 'reference', 'group', 'z', 'pre', 'prior_close', 'clock',
            'start_utc', 'anchor', 'end_utc', 'first', 'H', 'd0_date', 'close', 'D0', 'next_date',
            'following', 'Next', 'boundary', 'to_turn', 'from_turn', 'after_turn_next']
    export(pd.concat(frames.values(), ignore_index=True)[cols], 'windows')
    return frames, targets


def conditional(frames, targets):
    note = {
        'HSCEI': 'Prior Hong Kong close through 10:30 SGT for H and the cash close for D0.',
        'CSI300': 'Prior Shanghai close through 10:30 SGT for H and the cash close for D0.',
        'USDCNH': 'Spot from pre-release M1 or the last close if shut. H ends +30–60 min. 17:00 NY closes.',
        'AUDUSD': 'Spot from pre-release M1 or the last close if shut. H ends +30–60 min. 17:00 NY closes.',
        'HG': 'COMEX H includes 09:00–10:00 SGT bars around a 09:30 release. Intraday closes use 13:00 NY.',
    }
    for a, d in frames.items():
        window = WINDOW + ' ' + note[a] + ' [Exact clocks](t09_windows.md).'
        cols = ['event', 'reference', 'clock_SGT', 'group', 'context', 'z', 'pre', 'level',
                'w_start', 'w', 'm_start', 'm', 'zw', 'zm', 'ma50', 'mean50', 'ma200', 'mean200',
                'ydate', 'y5', 'y21', 'rv', 'report', 'released', 'net', 'pctile', 'change', 'dxy5',
                'H', 'd0_date', 'D0', 'next_date', 'Next', 'boundary']
        # A short intraday archive must not restrict the list to recent releases.
        window += ' Closest dates require both closes. H stays blank where no intraday quote exists.'
        for group in ['All prints', *GROUPS[:-1]]:
            g = d[cols] if group == 'All prints' else d.loc[d.group.eq(group), cols]
            closest = record('09', a, g, targets[a], ['H', 'D0', 'Next'], window,
                             ASSETS[a] + ' · ' + group, base=d, required=['D0','Next'])
            assert len(closest) == 5
    report_states('09', TITLE)


def count(s):
    v = s.dropna()
    return f'{int(v.gt(0).sum())}/{len(v)}'


def cell(s):
    v = s.dropna()
    if v.empty:
        return '— (n=0)'
    return f'{fmt(v.median(), 2)} · {fmt(v.abs().median(), 2, False)} · {count(v)}'


def subset(d, group):
    return d if group == 'All' else d[d.group.eq(group)]


def comparison(frames, columns, dec=False):
    rows = []
    for a, f in frames.items():
        d = f.loc[f.dec] if dec else f
        for key, label in columns:
            rows.append([ASSETS[a] + label] + [cell(subset(d, g)[key]) for g in GROUPS])
    return table(['Market · window', 'Miss ≤−1σ', 'Ordinary', 'Beat ≥+1σ', 'All eligible'], rows)


def details(frames, url):
    h = [('H', ' · H'), ('D0', ' · D0'), ('Next', ' · Next')]
    turn = [('to_turn', ' · to 31 Dec'), ('from_turn', ' · from 31 Dec'),
            ('after_turn_next', ' · Jan D0 → Next')]
    december = frames['AUDUSD'].loc[lambda x: x.dec]
    year = []
    for r in december.itertuples():
        year.append([r.reference[:4], f'{r.event:%Y-%m-%d} {r.clock_SGT}',
                     f'{r.actual:.1f} / {r.survey:.1f}', f'{fmt(r.z)} · {r.group}'])
    aud = frames['AUDUSD']
    by_clock = []
    for label, mask in [('FX open', aud.clock.eq('FX M1')), ('FX reopening', aud.clock.str.contains('reopening'))]:
        for key in ['H', 'D0', 'Next']:
            by_clock.append([label + ' · ' + key] + [cell(subset(aud[mask], g)[key]) for g in GROUPS])
    text = f"""# China official manufacturing PMI · release windows

[Scan](../stands_out.md) · [Survey history](t09_surprises.csv) · [Market windows](t09_windows.csv) · [Intraday quotes](t09_bars.csv) · [Inputs](t09_sources.csv) · [State splits](t09_states.md)

**Median return % · median absolute move % · positive moves / n.** Last column includes every eligible print in that panel at the same horizon. A flat counts in n only. A blank means no qualifying observation. Each market uses its own trading calendar.

- **H** starts just before the print when trading, otherwise at the prior close, and ends 30–60 trading minutes after the release or reopening. Gaps include other news.
- **D0** uses the same start through that session’s close. Where intraday data are missing, it runs from the previous close to the first tradable close. **Next** runs from D0 to the following close, incremental. No close beyond the second calendar date after release enters. This particularly reduces Friday and holiday coverage.
- **Year-end** uses the final observed session on or before 31 December. With a 31 December print and market open, D0 ends there and Next starts there. If the first session is in January, the last December close already forms the starting mark. No synthetic zero is added.

## All announcements from 1 January 2012 through 30 November 2026

{comparison(frames, h)}

## December reference periods, 2012–2025

The release on 1 January 2012 covered December 2011. It belongs to the full sample only. The next December print was still pending at the 24 December 2026 cutoff. Story unknown.

{comparison(frames, h, dec=True)}

### December legs at the year boundary

To 31 Dec starts at the pre-print mark and ends at the final December close. From 31 Dec runs from that close to the first January close, which may be D0 or Next. Jan D0 → Next applies only when both endpoints land in January. The same +2 calendar-day cap applies.

{comparison(frames, turn, dec=True)}

{table(['PMI month · Dec', 'Published · SGT', 'Actual / consensus', 'Surprise / past SD'], year)}

## AUD/USD · all announcements from 1 January 2012 through 30 November 2026

Trading status determines the start. FX open uses the last minute bar ending at or up to five minutes before the print. Reopening uses the last 17:00 New York close before the announcement. H, D0 and Next follow the definitions above.

{table(['Start · window', 'Miss ≤−1σ', 'Ordinary', 'Beat ≥+1σ', 'All eligible'], by_clock)}

## Clocks, sources and limitations

- **Next release.** The [2026 NBS annual calendar]({url}) specifies Thursday 31 December, 09:30 Beijing and Singapore time. The [archived grid row]({GRID}) preserves the date, hour and source. The direct NBS host is outside the allowlist. [Scheduled sessions](t09_calendar.csv) use exchange_calendars 4.13.4, XHKG and XSHG, the CMES schedule for HG and weekday OTC hours for FX. Both cash markets open then, Hong Kong closes for the day at noon, and Shanghai closes at 15:00. FX and copper should already be trading. The schedules cannot verify live liquidity.
- **Consensus.** ForexFactoryScraper’s CNY Manufacturing PMI series, excluding private and non-manufacturing surveys, with one documented forecast correction. These archived forecasts are dated by release, with no separate evidence of when each was entered. Surprise is actual less consensus, divided by the sample SD of prior surprises over the preceding three calendar years, minimum 12. Pre-2012 forecasts warm the scale only. The 2020 shock lifts the subsequent threshold. The 30 April 2021 FF forecast is 55.9 versus 51.7 in the [Investing calendar archive](https://github.com/yiyousiow000814/XAUUSD-Calendar-Agent/blob/ae0ec72cdc79430b0e806a719496c33c7fded4a3/data/Economic_Calendar/2021/2021_calendar.csv). A [ForexLive report]({LIVE}) at 01:01 UTC shows 51.8. The same 51.8 appears on the FF non-manufacturing row at the identical timestamp. This looks like a transposition. We use ForexLive’s 51.8 manufacturing expectation for this one print, including in the subsequent SD history. The actual was 51.1 against a prior SD of 2.03 points, an ordinary miss. The survey file retains both original entries.
- **FX.** OANDA minute bars from the bunqii archives. H uses the last available quote 30–60 minutes after release or restart. The reopening clock begins with the first quoted minute from 17:00 New York, allowing four hours for holiday delays. The 17:00 New York daily close belongs to its ending date. A missing pre-event spot close invalidates its state. An observed pair of intraday prices can still give a reaction without bridging the gap.
- **Equities.** Prior cash close to the first 10:30 SGT mark includes the opening gap. Yahoo hourly index histories used here start on 30 December 2024. HSCEI cash uses Hong Kong, CSI 300 uses Shanghai. The state series masks windows covering Hong Kong’s missing 19 March 2012 mark.
- **Copper.** Yahoo HG=F hourly bars start on 29 December 2024. A coarse bar runs 09:00 to 10:00 SGT around the 09:30 release, including 30 pre-print minutes. Available finer cuts use 09:30 to 10:30 from the March 2026 TopstepX minute extract or Yahoo five-minute bars. Weekend gaps use the prior 13:00 NY mark through Sunday 19:00 NY. Intraday reactions use 13:00 NY closes from the same tape. Older daily closes use the generic front series. Contract switches can distort comparisons. XNYS is the gap check for ordinary US settlement dates. CFTC positioning uses managed money for copper, leveraged funds for AUD and no proxy for the remaining three markets.
- **Coverage.** [Shared market inputs](market_sources.csv) and [intraday receipts](t09_sources.csv). H extracts preserve UTC endpoints except for daily-only fallbacks, identified by the prior close date. Currency M1 files stop before the December market checks and supply historical reactions only. The shared closes cover 22, 23 and 24 December for all five markets.

**Sources wanted** · Direct NBS page refresh, historical cash-index and HG intraday tapes before December 2024, a time-stamped survey vintage and resolution of the April 2021 discrepancy. Dukascopy returned HTTP 429.
"""
    (CODE / 't09_windows.md').write_text(text)


def plot(aud):
    fig, ax = chart('AUD/USD rose on every large beat released while FX was shut',
                    '1 Jan 2012–30 Nov 2026  •  Positive returns / n, pre-print or prior close → first 30–60 trading minutes', 4.7)
    fig.subplots_adjust(left=.165, right=.98, bottom=.23, top=.745)
    sets = [aud, aud[aud.clock.eq('FX M1')], aud[aud.clock.str.contains('reopening')]]
    titles = ['All measured', 'Already open', 'Reopening gap included']
    palette = [BRICK, '#8da7b6', TEAL, NAVY]
    for j, d in enumerate(sets):
        for i, (group, color) in enumerate(zip(GROUPS, palette)):
            x = subset(d, group).H.dropna()
            value = x.gt(0).mean() * 100
            left = j * 155
            ax.barh(3-i, 100, left=left, height=.43, color='#edf2f4')
            ax.barh(3-i, value, left=left, height=.43, color=color)
            ax.text(left+104, 3-i, count(x), ha='left', va='center', fontsize=9, color=NAVY)
        ax.text(j*155, 3.55, titles[j], weight='bold', va='bottom', fontsize=10)
    ax.set_yticks([3,2,1,0], ['Miss ≤−1σ', 'Ordinary', 'Beat ≥+1σ', 'All prints'])
    ax.set_xticks([])
    ax.set_xlim(-1, 452)
    ax.set_ylim(-.45, 3.52)
    ax.grid(False)
    ax.spines.bottom.set_visible(False)
    finish(fig, '09', 'Each track is 0–100%. Within each column, all prints are the base. Spot starts at the last minute quote before the release or the previous 17:00 NY close if shut. Sources · ForexFactoryScraper, ForexLive and OANDA. Other weekend news can move the reopening.')


def summary(frames, targets, url):
    a = frames['AUDUSD']
    b = a[a.group.eq('Beat')]
    m = a[a.group.eq('Miss')]
    o = a[a.group.eq('Ordinary')]
    opened = a[a.clock.eq('FX M1')]
    shut = a[a.clock.str.contains('reopening')]
    assert targets['AUDUSD'].w > 0
    assert count(b.H) == '14/18' and count(m.H) == '4/18' and count(a.H) == '97/179'
    assert count(subset(shut, 'Beat').H) == '7/7'
    assert count(b.loc[b.w < 0, 'H']) == '10/10'
    assert count(b.loc[b.w > 0, 'H']) == '4/8'
    assert len(a[a.dec]) == 14 and len(b[b.dec]) == len(m[m.dec]) == 1
    headline = (f'AUD/USD rose in the first 30–60 trading minutes on {count(b.H)} large official PMI beats '
                f'and {count(m.H)} misses, including reopening gaps. With FX already open it rose on '
                f'{count(subset(opened, "Beat").H)} beats.')
    base = (f'1 Jan 2012–30 Nov 2026, pre-release or prior close → first 30–60 trading minutes. '
            f'AUD/USD rose on {count(a.H)} measured prints, {count(o.H)} ordinary and '
            f'{count(opened.H)} when already trading.')
    caveat = (f'AUD rose on all seven reopening beats vs {count(shut.H)} across all reopenings. '
              'December 2012–25 had one ≥1 SD beat and one ≥1 SD miss. For 30 Apr 2021 the contemporaneous ForexLive expectation replaces a likely survey transposition.')
    note = f"""## 9. China manufacturing PMI · AUD rose less often on beats when FX was already open

**[NBS calendar]({url}) · Thu 31 Dec, 09:30 SGT.** [Archived calendar row]({GRID}). HSCEI and CSI 300 open then. Hong Kong closes at noon. USD/CNH, AUD/USD and COMEX copper should already be trading.

**1 Jan 2012–30 Nov 2026, pre-print or prior close → first 30–60 trading minutes.** AUD/USD rose on {count(b.H)} beats, {count(m.H)} misses and {count(o.H)} ordinary releases vs {count(a.H)} overall. At reopenings, AUD rose on {count(subset(shut, 'Beat').H)} beats vs {count(shut.H)} across all prints. With FX already open, beats saw {count(subset(opened, 'Beat').H)} rises vs {count(opened.H)} overall.

**Prior five sessions.** AUD/USD had risen through 24 Dec. After rises, the first-hour count on beats was {count(b.loc[b.w > 0, 'H'])} vs {count(a.loc[a.w > 0, 'H'])} across all such prints. After declines it was {count(b.loc[b.w < 0, 'H'])} vs {count(a.loc[a.w < 0, 'H'])}. [Splits and five closest setups](code/t09_states.md)

**December PMI, 2012–25 · pre-release or prior close → first market close within two calendar days.** Median return % · median absolute move % · up/n. The only ≥1 SD miss was 2018 and the only ≥1 SD beat was 2025. Actual less consensus, scaled by the prior three-year surprise SD. Story unknown.

**Survey check.** ForexFactoryScraper shows 55.9 for manufacturing and 51.8 for non-manufacturing on 30 Apr 2021. [ForexLive]({LIVE}) reported a manufacturing expectation of 51.8 at 09:01 SGT. Investing had 51.7. We use 51.8 for this print and the subsequent SDs. Either estimate puts 51.1 in the ordinary group.

{comparison(frames, [('D0', ' · D0')], dec=True)}

[All five markets, all prints and December · first hour, close, next close and separate 31 Dec legs](code/t09_windows.md) · [Surprises](code/t09_surprises.csv) · [Clocks and returns](code/t09_windows.csv)

![AUD/USD first-hour direction by official PMI surprise and FX trading status](charts/t09.png)

**Sources wanted** · Direct NBS refresh, earlier equity and copper bars, the original April 2021 pre-release survey snapshot. Dukascopy returned HTTP 429.
"""
    (WORK / 't09.md').write_text(note)
    reject = (f'AUD/USD rose in the first hour on {count(b.H)} beats vs {count(a.H)} overall, but only '
              f'{count(b.loc[b.w > 0, "H"])} vs {count(a.loc[a.w > 0, "H"])} when AUD/USD had already risen over five sessions.')
    item = dict(topic=TITLE, headline=headline, n=len(b), base_rate=base, caveat=caveat,
                assets=list(ASSETS), as_of='2026-12-24', why_rejected=reject)
    (WORK / 't09.json').write_text(json.dumps(item, ensure_ascii=False, indent=2) + '\n')
    bullet = (f'**China PMI.** AUD/USD rose on {count(b.H)} beats vs {count(a.H)} releases '
              f'(1 Jan 2012–30 Nov 2026, pre-print or prior close → first 30–60 trading minutes). '
              f'With FX already open, {count(subset(opened, "Beat").H)} vs {count(opened.H)}.\n')
    (WORK / 't09.bullet').write_text(bullet)


if __name__ == '__main__':
    observed_frames, snapshots = panels()
    source_url = schedule()
    conditional(observed_frames, snapshots)
    details(observed_frames, source_url)
    plot(observed_frames['AUDUSD'])
    summary(observed_frames, snapshots, source_url)
