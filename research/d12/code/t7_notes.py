"""Compact tables for the ISM sample, clocks, checks and nearby prior states."""
import pandas as pd
from sources import TABLES, BASE
from t7_inputs import STAMP, TV, ASSETS, UNIT

INTRO = f"""# ISM manufacturing · Calendar and reaction tables

**[Tuesday 5 January 2027, 10:00 New York](https://github.com/mayank201181/Claudemacrotrades/blob/{BASE}/{STAMP}#L1-L4)** for December activity. The 22 Dec transcription quotes the [ISM calendar](https://ismworld.org/supply-management-news-and-reports/reports/rob-report-calendar/) and its New Year adjustment. The [25 Dec TradingView snapshot]({TV}) has [two entries](t7_schedule.csv). ID 1001701202004 matches 5 Jan. ID 1001690799304 lists 4 Jan without a forecast. The dated publisher quotation takes priority over the first-business-day rule. Direct ISM access was unavailable.

[Actuals and consensus](t7_calendar.csv) · [All dated reactions](t7_reactions.csv) · [Comparison data](t7_groups.csv) · [22–25 Dec observations](t7_check.csv) · [Source receipts](t7_sources.csv)

## Sample and windows

- [ForexFactoryScraper](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) supplies 240 monthly release observations with consensus, January 2007 through December 2026. Historical rows may reflect edits since release. Error in PMI points is actual minus forecast. Divide by the sample SD of all earlier errors, with at least two required. No mean subtraction. Miss ≤ −1 SD, beat ≥ +1 SD, ordinary strictly inside. January and February 2007 remain unscored and count only in the overall bases. For the next print, one SD is 1.727 points on 240 past errors. No forecast from another provider enters the score.
- **Early January** uses release dates 1–8 Jan, including New Year rescheduling. Every January observation was on 2–5 Jan. The five misses were 2008, 2009, 2015, 2019 and 2020. January 2020 just qualified at −1.0019 SD. Only January 2021 was a large beat. Seasonal story unknown.
- **10− → 11** uses the last completed bar before 10:00 NY through the bar ending 11:00. **10− → D0 or +1** starts at that same pre-release mark and ends at the release or following market close. **Prior → D0 or +1** instead starts at the preceding market close, so other overnight and morning news also enter. Both comparisons to +1 are cumulative. Daily and timed histories overlap, and their results are shown separately. The archive gives 10:00 NY on 239 dates and 09:45 on 3 Aug 2015. The latter has only daily coverage.
- **At year-end**, releases on the first observed session have a zero prior-close → last-December-close leg. Their December-close → D0 and → +1 changes appear separately in [the ledger](t7_reactions.csv). [Split lookbacks](t7_turn.csv) show every 5- or 21-print change crossing the last mark on or before 31 Dec, including the 2y control. Add bp changes and compound index returns. The 2y uses one set of moves for both roles.
- Cells are **up / n · median signed move · median absolute move**. Ties are in n. Each scope has its own ordinary and all-release rows. A dash means no verified path. Yields in bp, indices in simple percent.

"""


def fmt(v):
    if pd.isna(v):
        return '—'
    return (f'{v:+.3f}'.rstrip('0').rstrip('.').replace('-','−') if abs(v)>=.0005 else '0')


def notes():
    g = pd.read_csv(TABLES/'t7_groups.csv').set_index(['asset','scope','group','horizon'])
    sections = [INTRO]
    for a in ASSETS:
        sections += [f'## {a} · {UNIT[a]}', '',
          '| Releases | Surprise | 10− → 11 | 10− → D0 | 10− → +1 | Prior → D0 | Prior → +1 |',
          '|---|---|---:|---:|---:|---:|---:|']
        for scope in ['1–8 Jan','All months']:
            for label in ['Miss','Ordinary','Beat','All']:
                cells = [scope,label]
                for key in ['pre10_to_11','pre10_to_D0','pre10_to_D1','prior_to_D0','prior_to_D1']:
                    r = g.loc[(a,scope,label,key)]
                    cells.append(f'{int(r.up)}/{int(r.n)} · {fmt(r["median"])} · {fmt(r.med_abs).lstrip("+")}'
                                 if r.n else '—')
                sections.append('| '+' | '.join(cells)+' |')
        sections.append('')
    sections += ['## Five closest January setups per asset', '',
      'Each match uses the [24 Dec 2026 state](t7_states.csv), provisional until the last close before 5 Jan. '
      'Distances use the [C12 features](../code/common.py) only, without a surprise or an outcome in the metric. '
      '[All five matches in both universes](t7_nearest.csv) include each available response. '
      '[Pre-event splits](t7_splits.csv) carry the ordinary-print comparison on the same side and an all-print base for the selected date scope. '
      'Net leveraged-fund futures positions use reports available by the pre-event mark, from July 2010. '
      'For DXY and early SPX closes, the 2y control and position release must predate the close date. '
      'Yield marks also exclude same-day positions. The latest CFTC report here is dated 21 Dec and published 23 Dec.', '',
      '| Market | Rank | Release | PMI error / SD | Distance | 10− → 11 | Prior → D0 | Prior → +1 |',
      '|---|---:|---|---:|---:|---:|---:|---:|']
    nearest = pd.read_csv(TABLES/'t7_nearest.csv')
    for r in nearest[nearest.scope=='1–8 Jan'].itertuples():
        sections.append(f'| {r.asset} ({r.unit}) | {r.rank} | {r.release} | {fmt(r.z)} | {r.distance:.3f} | '
                        f'{fmt(r.pre10_to_11)} | {fmt(r.prior_to_D0)} | {fmt(r.prior_to_D1)} |')
    sections += ['',DETAILS]
    (TABLES/'t7_windows.md').write_text('\n'.join(sections))


DETAILS = """## Price clocks and missing marks

- **Daily.** The [Fed H.15](https://www.federalreserve.gov/releases/h15/) and [Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) constant maturities use published market dates. Yahoo SPX and DX-Y.NYB use exchange dates. Two absent 2016 DXY marks match in independent public archives before any lag is calculated. All four markets end on 24 Dec 2026 and have valid 22–24 Dec closes. Christmas is closed. [Daily inputs](../code/common.py) and [validation](../code/t8.py).
- **10y.** The [TradingView hourly archive](https://github.com/Seggov/seasonal-market-dashboard/blob/58b54c115ee12efc48376831b5def3e272057baf/data/US10Y_1h.csv) spans 2 Jan 2019 through 9 Sep 2026 NY, covering 93 first hours. Use bars starting at 09:00 and 10:00, then 16:00 for the 17:00 close. Missing 17:00 on 1 Mar 2022, 1 Jul 2022 and 3 Jul 2023 removes those dates from both closing horizons. Following closes are also missing on 2 Apr 2021, 2 Jul 2021 and 2 Jul 2026. Yahoo ^TNX from 29 Oct to 24 Dec 2026 adds the November and December releases, using bars opening at 09:55, 10:55 and 14:55 for the 15:00 close. Each timed path uses one source throughout. These yields can differ from daily constant maturities.
- **SPX.** [Cash five-minute bars](../code/t8_bars.py) run 25 Jun 2019–21 Jul 2025 and 19 May–24 Dec 2026. Use 09:55 and 10:55 bar opens, then daily SPX closes. Ten releases from Aug 2025 to May 2026 have no verified cash first hour. The 09:30 hourly bar spans the announcement.
- **DXY.** The [archived DX-Y.NYB](https://github.com/mm01rahman/AFRP-Datasets/blob/dfd18955373d9e549a706462b512d9a270c311fe/raw/dxy/dxy_1h_raw.csv) and direct Yahoo hourly tape run 8 Mar 2024–24 Dec 2026. Use the 09:00 and 10:00 bar opens, then daily DXY closes. The 2 Feb 2026 beat lacks both hourly quotes. No large beat has a timed DXY path. The 24 Dec early session also lacks exact hourly marks on this clock. No ISM release falls on that date.
- **Sources wanted.** ISM's original online release schedule, a public intraday US 2y cash yield series, earlier and missing intraday 10y, SPX and DXY marks, and original time-stamped survey vintages to check later edits. The ISM host was outside the allowed list.
"""


if __name__=='__main__':
    notes()
