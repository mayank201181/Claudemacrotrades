"""Render the event comparisons and exact window definitions."""
import pandas as pd
from sources import TABLES

INTRO = """# FOMC minutes · public release windows

[Event list, votes and source links](../code/t8_calendar.csv) · [Observed paths](t8_releases.csv) · [All groups](t8_groups.csv) · [22–25 December audit](t8_check.csv)

The Board [schedules](https://www.federalreserve.gov/newsevents/2026-december.htm) the 8–9 December meeting minutes for **30 December 2026 at 14:00 New York**. The [statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) records a 25 bp increase and a 12–0 vote. No consensus measure or surprise score.

## Reading the tables

Each cell contains **n / % strictly higher / median change / median absolute change**. A flat move counts in n. A dash means no qualifying observations. Ordinary observations use other trading dates with the same marks in the available period. Other economic news and policy decisions can occur on those dates or on a minutes day. Daily figures include the morning before publication. Daily and intraday populations overlap and are never pooled.

- **Prior → D0 or +1** uses the last close before the release to the release-date close or the next market close, cumulative. Yield changes in bp are 100 × the change in percentage points. Index changes in % are simple returns. Historical period 1 January 2004 through 24 December 2026. Every daily series ends 24 December.
- **14− → 15, D0 or +1** starts with the last bar ending immediately before 14:00 New York. The end is the last bar through 15:00, the same day's close or the next close. The Board's press notices confirm 14:00 on all dates with intraday observations. The 10 April 2013 [09:00 release](https://www.federalreserve.gov/newsevents/pressreleases/monetary20130410a.htm) appears only in daily comparisons. H.15 does not supply intraday yields.
- **Groups** overlap across dimensions. Hiking means the last nonzero change at or before the underlying meeting was positive, including subsequent holds until a cut. This includes extended plateaus and avoids inferring a final hike date from future decisions. The [C12 decision history](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/events.csv) supplies target changes, with the [15 March 2020 emergency cut](https://www.federalreserve.gov/monetarypolicy/fomcminutes20200315.htm) added. Dissent means at least one vote against the meeting's policy action, irrespective of direction. Appended calls released together count once. The Fed's historical and current calendars and individual voting lines are linked in the event list. The 26 December–8 January filter uses **release** dates, inclusive. Eight of those 21 releases were in hiking regimes, all eight in January. Story unknown.
- **Missing marks** stay missing. The 11 November 2004 release fell on a US bond holiday. The prior yield and next dated mark are shown separately. Both cumulative yield reactions remain missing. Intraday +1 comparisons require a same-day close in both the release and ordinary samples. This excludes eight ordinary 10y paths with a following mark but no 17:00 close on the first day. The 3 July 2024 [14:00 release](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240703a.htm) followed the 13:00 NYSE close. The release-day reaction is withheld across all four markets because a subsequent daily mark is unconfirmed. SPX +1 then starts at the 13:00 pre-release close. The other +1 comparisons start on 2 July. Calendar-checked prices retain genuine DXY and Treasury marks on some stock-market holidays.
- **Year turn** uses the final dated mark on or before 31 December if the 31st is closed. Every release window spanning New Year starts at that mark, so the first leg is zero and the second is the full displayed move. The event file gives each split and anchor. Ordinary +1 controls starting before the last December close and ending in January are excluded. No return crosses an unobserved session.
"""

SOURCES = """## Source and timing checks

- US yields use Federal Reserve [H.15 constant maturities](https://www.federalreserve.gov/releases/h15/) and [Treasury daily par yields](https://home.treasury.gov/resource-center/data-chart-center/interest-rates). The Treasury 2y and 10y calendars agree. Their missing NYSE trading dates are Columbus Day or Veterans Day. Daily SPX and DXY use Yahoo's exchange dates and vendor closes. The dollar index is not a Yahoo spot FX pair. Two missing 2016 DXY dates are reconciled to the public daily archives in [the shared code](../code/common.py).
- The 10y first-hour series uses [archived TradingView US10Y](https://github.com/Seggov/seasonal-market-dashboard/blob/58b54c115ee12efc48376831b5def3e272057baf/data/US10Y_1h.csv) from 2 January 2019 to 9 September 2026 NY, with hourly bars starting at 13:00 and 14:00. Requiring a subsequent 15:00 bar excludes truncated sessions. For 61 releases the same source supplies the 17:00 NY closing mark. Six following sessions lack a 16:00–17:00 bar, including shortened sessions. Those endpoints remain blank. The [source description](https://github.com/Seggov/seasonal-market-dashboard/blob/58b54c115ee12efc48376831b5def3e272057baf/data/FUENTES_DATOS.txt) identifies OHLC exports in UTC. The [reconciliation](../code/t8_bars.py) checks 1,913 overlapping 15:00 observations against H.15. These yields can differ from a constant maturity.
- Yahoo **^TNX** supplies one additional observation on 18 November 2026. Its five-minute bars from 29 October through 24 December supply the 13:55 and 14:55 bars. The 15:00 mark is the last full bar and serves as the closing mark on both dates. Each path uses one source throughout. **^TNX** hourly bars start at :20 and the [Kubula archive](https://github.com/Kubula-xu/claude-finance-data/tree/6bc3bfcb8c536e20a879e87ced1e501b06ef34e8/data) also spans 14:00 inside a bar.
- Intraday DXY uses **DX-Y.NYB** hourly closes, bars starting at 13:00 and 14:00 NY, 8 March 2024 through 24 December 2026. The [archived 2024 feed](https://github.com/mm01rahman/AFRP-Datasets/blob/dfd18955373d9e549a706462b512d9a270c311fe/raw/dxy/dxy_1h_raw.csv) matches the later Yahoo tape to within 0.001 at more than 99.5% of 9,358 overlapping closes. Yahoo's daily DXY close often approximates the end of the first hour. These windows provide little independent information about later trading.
- Intraday cash SPX uses five-minute bars beginning at 13:55 and 14:55 NY in [public IBKR index files](https://github.com/birddograbbit/DecisionTree/tree/2c0b8883213ae826f8ddf203568ff6b1cd292b44/data/raw) from 25 June 2019 through 21 July 2025 and [archived Yahoo bars](https://github.com/Alexduanran/spx-0dte-archive/blob/53495c43bb3c6df82a0ed0462b9ff0fa278f5fb6/features/intraday.csv) from 19 May through 24 December 2026. The UTC stamps of the former are converted to NY time. [Bar checks](../code/t8_bars.py) reconcile all 1,526 IBKR session opens and at least 3,000 overlapping Yahoo closes to 0.001 index point. Every bar is range-checked against its daily cash index. SPX and DXY close windows use their daily vendor closes, including when the last intraday bar differs.
- **Sources wanted.** A verified public 2y cash yield tape, older correctly timed 10y and DXY quotes and the missing cash SPX intervals. An exploratory Yahoo chart request returned HTTP 429. The shared dated market downloads and independently pinned public archives supply the observations used here. Early close bars without an exact endpoint are omitted.
"""


def render():
    groups = pd.read_csv(TABLES/'t8_groups.csv')
    near = pd.read_csv(TABLES/'t8_nearest.csv')
    text = [INTRO]
    for asset, unit in [('2y','bp'),('10y','bp'),('DXY','%'),('SPX','%')]:
        df = groups.loc[groups.asset.eq(asset)].set_index(['group','window'])
        def cell(row, prefix=''):
            n = int(row[prefix+'n'])
            if not n:
                return '—'
            moves = []
            for col in ['median','med_abs']:
                val = row[prefix+col]
                a = f'{val:.2f}' if unit == 'bp' else f'{val:.3f}'
                moves.append(a.replace('-', '−') if float(a) else a.lstrip('-'))
            return f"{n:,} / {row[prefix+'up_pct']:.1f} / " + ' / '.join(moves)
        text += [f'## {asset} · {unit}', '',
                 '| Sample | Prior → D0 | Prior → +1 | 14− → 15 | 14− → D0 | 14− → +1 |',
                 '|---|---:|---:|---:|---:|---:|']
        for label in ['ordinary days', *df.index.get_level_values('group').unique()]:
            key, prefix = ('all minutes','ordinary_') if label=='ordinary days' else (label,'')
            cols = [cell(row,prefix) for _, row in df.loc[key].iterrows()]
            text.append('| '+label+' | '+' | '.join(cols)+' |')
        text += ['']
    text += ['## Five nearest past states per market', '',
             'Each search uses the 24 December 2026 close as a provisional reference for the upcoming minutes. '
             'It includes all earlier release dates with both daily outcomes. [State values](t8_states.csv), '
             '[pre-event comparisons with n and all-minutes rates](t8_splits.csv) and [distances, blocks and subsequent reactions](t8_nearest.csv) '
             'use the common C12 definitions. The CFTC report as of 21 December was published 23 December. '
             'The historical leveraged-fund split starts with reports published from July 2010. No historical positions have been backfilled. '
             'The split columns labelled `base` include all available reactions, and `known` uses the subset with that feature observed.', '',
             '| Market | Rank | Release | Distance | Prior → D0 | Prior → +1 | 14− → 15 NY |',
             '|---|---:|---|---:|---:|---:|---:|']
    for row in near.itertuples():
        def fmt(v):
            if pd.isna(v):
                return '—'
            s = f'{v:+.1f} bp' if row.unit == 'bp' else f'{v:+.3f}%'
            return s.replace('-', '−')
        text.append(f'| {row.asset} | {row.rank} | {row.release} | {row.distance:.3f} | '
                    f'{fmt(row.prior_close_to_D0)} | {fmt(row.prior_close_to_D1)} | {fmt(row.pre14_to_15)} |')
    text += ['', SOURCES]
    (TABLES/'t8_windows.md').write_text('\n'.join(text))


if __name__ == '__main__':
    render()
