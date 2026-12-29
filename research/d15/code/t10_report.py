"""Render exact response cells and audit the summary counts."""
import pandas as pd
from t10_inputs import D,C45


def reaction_table(q,mode='solo'):
    rows=["| Price · window | ≥0.2 pp hot | Ordinary | ≥0.2 pp cold | Solo | Strict | First | All releases |",
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
    if mode=='strict':
        rows[0]=rows[0].replace('Solo | Strict | First','Strict | Holiday | Other weeks')
    for k in ['EURUSD','FGBS','FGBL','Bund CFD']:
        for w,label in [('m30','30m'),('m60','60m'),('hour_close','60m → C0'),('C0','C0')]:
            cells=[f'{k} · {label}']
            extra=['strict','first'] if mode=='solo' else ['strict holiday','strict regular']
            pairs=[(mode,g) for g in ['hot','ordinary','cold','all']]+[(n,'all') for n in [*extra,'all']]
            for key,group in pairs:
                a=q.loc[(k,key,group,w)]
                cells.append(f'{int(a.up)}/{int(a.n)} · {a.median_bp:+.2f}' if a.n else '—')
            rows.append('| '+' | '.join(cells)+' |')
    return '\n'.join(rows)


def holiday_table(q):
    rows=["| Price · window | Holiday | Other | Ordinary holiday | All solo | All releases |",
          "|---|---:|---:|---:|---:|---:|"]
    for k in ['EURUSD','FGBS','FGBL','Bund CFD']:
        for w,label in [('m30','30m'),('m60','60m'),('C0','C0')]:
            cells=[f'{k} · {label}']
            for key,g in [('solo holiday','all'),('solo regular','all'),('solo holiday','ordinary'),('solo','all'),('all','all')]:
                a=q.loc[(k,key,g,w)]
                cells.append(f'{int(a.up)}/{int(a.n)} · {a.median_abs_bp:.1f}' if a.n else '—')
            rows.append('| '+' | '.join(cells)+' |')
    return '\n'.join(rows)


def report():
    q=pd.read_csv(D/'t10_reactions.csv').set_index(['asset','pool','group','window'])
    turn=pd.read_csv(D/'t10_calendar_base.csv').set_index(['sample','group','leg'])
    assert turn.loc[('first holiday','all','C0_C2'),'down']==9
    assert turn.loc[('December 2007–25','calendar','C0_C2'),'down']==14
    assert q.loc[('EURUSD','solo','all','m60'),'up']==33
    notes=f"""# Spanish flash CPI when Germany and France are quiet

**A bigger first hour did not settle the direction.** With Spain first, EURUSD moved a median absolute 12.8 price bp on beats of at least 0.2 percentage point (12), versus 2.6 on ordinary prints (13), 4.9 across all 33 Spain-first releases and 7.1 on all 187 Spanish prints. EURUSD rose in only 5/12 hot cases versus 6/13 ordinary, 16/33 first and 97/187 overall.

**30 December 2026, 09:00 Madrid / 16:00 Singapore.** [Calendar snapshots](t10_upcoming.csv) from 28 December at 01:53 UTC (Forex Factory) and 15:40 UTC (FXStreet archive) agree on 3.7% y/y for national CPI. FXStreet’s harmonised number is 3.9%. The previous national figure shown is 4.0%, while the November flash was 4.1%. Use the release vintage. Poll composition and median remain unverified. Spanish retail sales and HICP share the clock. The 26 December TradingView snapshot lists German import prices at 07:00 UTC on the 30th, absent from the two later calendars. A blanket assertion that no other German data are due would be unsafe. France’s flash and German state and national releases are listed for 5 January, the national German print at 13:00 UTC.

## 30 minutes, one hour, then the close

Each cell is up / observed and median signed log price bp. Start just before Spain, except 60m → C0 starts at the one-hour mark. C0 means 17:00 New York for EURUSD, 22:00 Frankfurt for Schatz (FGBS) and Bund (FGBL), and 17:15 Frankfurt for the separately labelled Bund CFD. A positive future means a price rise. The first three columns partition solo dates. Ordinary includes exact forecasts and misses or beats of 0.1 pp. [All signed and absolute moves](t10_reactions.csv) include raw and standardized bins, ordinary in the same group, all polled dates and earlier non-release comparators.

{reaction_table(q)}

## Strict screen excluding all German and French releases with reported values

The first four columns apply the stricter filter throughout. The next two split those same dates by the holiday definition below. Units, starts and ends are identical to the preceding table. The source cannot rule out releases omitted from the public calendar.

{reaction_table(q,'strict')}

## Holiday week

Same start and endpoints. Cells show up / observed and **median absolute** log price bp. Holiday means 24 December through 2 January inclusive, following C45. The first four columns restrict to solo dates. The futures sample is particularly thin.

{holiday_table(q)}

- **THIN Schatz comparison.** The absolute Schatz move from Spain to +60 minutes exceeded the nearest comparable non-release hour in 12/14 solo observations versus 4/5 ordinary and 31/52 all. Counting raw price increments turns two tiny percentage wins into equal moves. This leaves 10/14 versus 3/5 and 26/52. At the all-date frequency, at least ten of fourteen has about a 9% chance under independent draws. Relative to the median of five prior non-release hours it falls to 8/14 versus 2/5 and 20/51. The [dated rows](t10_solo.csv) and [paired checks](t10_matched.csv) show the controls.
- **THIN turn.** EURUSD fell from C0 to C2 in all nine complete Spain-first holidays versus 19/32 Spain-first, 31/61 solo and 104/186 all releases. The nine dates were 30 December in 2014, 2015, 2019–22 and 2024–25, plus 29 December 2023. There were four positive and five negative surprises. The 30 December 2016 observation stops because 2 January 2017 is blank. Restricting to both peer flash histories gives 7/7 versus 16/24 Spain-first. From just before Spain to C0 it fell in 5/10 Spain-first holidays versus 17/33 Spain-first and 93/187 all.
- **Calendar check.** From C0 to the final December close, 5/7 nonempty Spain-first legs fell versus 10/14 from 30 December or prior weekday in 2007–25. From that final close to C2, 8/9 fell versus 13/18. Over both legs the mechanical date rule gave 14/18 down, including 12/14 since 2011. Nine straight at those base rates is about 10% or 25% assuming independent draws. The samples overlap. Without the solo condition being met or observed, 5/8 calendar windows fell. Story unknown. [Individual legs](t10_turn.csv) · [bases](t10_calendar_base.csv). For 2026, the analogous labels are 30 to 31 December and 31 December to 4 January 2027, pending.

## Did the first move survive Germany?

Use the sign of the **nonzero** first Spanish hour. Compare the pre-Spain price with the price just before German national CPI for the same reference month, and again one hour after Germany. Require Germany to follow Spain within two market sessions and all intervening closes. The last column permits the German print later on the same date. No claim of uninterrupted survival between endpoints.

| Price | Before Germany, solo | After, solo | Both endpoints, solo | After, ordinary solo | After, Germany on later date | After, all |
|---|---:|---:|---:|---:|---:|---:|
| EURUSD | 15/24 | 15/24 | 14/24 | 5/8 | 19/31 | 88/137 |
| FGBS | 6/10 | 5/10 | 5/10 | 0/2 | 5/11 | 26/42 |
| FGBL | 8/10 | 8/10 | 8/10 | 2/3 | 9/12 | 42/57 |
| Bund CFD | 21/28 | 19/28 | 19/28 | 6/10 | 22/36 | 94/139 |

The German check loses 27 of 62 solo dates because German CPI had already printed. Other losses reflect the two-session cap, missing endpoints and flat starts. For holiday EURUSD only 30 December 2015 and 30 December 2022 are observable. Both first hours were positive and both had reversed **before** Germany. The Spanish pre-release to last December close and remaining moves through the German hour were −59.4 and −14.2 bp in 2015, +49.4 and −135.1 bp in 2022. Two reversals have about a 14% chance at the 9/24 solo reversal frequency under independence. The coming 5 January falls beyond the FX cap. [All 30- and 60-minute comparisons](t10_survival.csv) · [dates and clocks](t10_paths.csv) · [all split legs](t10_year_turn.csv).

## Coverage and calculations

- **Frozen list.** [C45 public calendar inputs](https://github.com/mayank201181/Claudemacrotrades/tree/{C45}/research/c45/inputs) and the [ForexFactoryScraper pin](t01_sources.csv) agree on all 189 first prints, dated March 2011–November 2026. The 2007–February 2011 search found no Spanish flash CPI in that source. March and April 2011 have no forecasts. Reference months are contiguous, even though some December prints fell in early January. The archive places 28 October 2011 at 10:00 Madrid and all other covered releases at 09:00. Retain the exception and show the exclusion. Actual less forecast in pp, divided separately by the expanding prior sample SD after 12 observations. [Audit](t10_roster_audit.csv) · [events and gaps](t10_events.csv).
- **Three screens.** Solo excludes same-day French or German CPI including reported state prints. Strict also removes dates with any other recorded German or French number, including auctions, in Forex Factory. First requires solo and Spain before Germany and before France where available. The German monthly calendar is complete from January 2007 to November 2026. National intraday times on these Spanish dates come from C45’s annual and monthly clock checks from January 2012, with earlier observations date-only. The French preliminary series is contiguous from January 2016. State coverage begins in 2023. Earlier absences and unrecorded local news limit the screens. Restricting to coverage of both peers gives 29 solo and 25 first. This study uses no euro-area inflation outcome.
- **Prices.** C45’s saved Spanish changes and controls are checked against fresh reads of the pinned raw files for the new windows. [Coverage](t10_tapes.csv) gives exact series endpoints. OANDA five-minute endpoints use the last valid minute of each bucket. We fill blank EURUSD closes only with observed OANDA daily bars after dating their 17:00 New York start to the next calendar day. All 4,404 shared close marks agree. [Patches](t10_fx_patch.csv) include early closes on 31 December 2014 and 2015. The latest EURUSD state uses the Yahoo hour ending 17:00 on 28 December. FX sessions are weekdays other than 25 December and 1 January. No missing intermediate close is crossed.
- **Futures.** Require same contract. Carver 15-minute starts use NY plus five hours, hourly starts London, restricted to supported year and DST segments from C45’s clock checks. The 2025–26 minute quotes roll five weekdays before filename expiry. Sparse one-minute and hourly periods cannot supply missing half-hours. Use XEUR sessions. The separate Carver daily comparison uses the 23:00 date label as a settlement proxy, no assumed intraday timing. Daily C1 and C2 require consecutive observed closes. The direct Bund futures intraday series has no matched Spanish window after March 2024. The latest matched Schatz hour is September 2026. The CFD remains a separate instrument.
- **Controls and positioning.** C45’s same-time comparison takes the nearest eligible prior weekday within seven days, excluding covered EU inflation release dates and overlapping windows. The five-observation sensitivity takes the nearest five complete earlier hours at the same Madrid clock in 15 preceding sessions, excluding known euro and national release dates. We split by [C12 state](t10_splits.csv) through the last prior close. The direct German series links actual front contracts using the prior forward quote at changes where available. German current futures quotes are missing. A separate negative of the matched 2y or 10y Bundesbank fitted yield, measured in bp, gives a price-direction proxy. Both public mirrors agree through 28 December. XEUR days missing from that curve coincide with nationwide German holidays. Lag US marks one calendar day at German closes. CFTC EUR leveraged funds last observed 21 December, published on the 23rd. No comparable German futures TFF series. [States](t10_states.csv) · [cross-year pre-states](t10_preturn.csv) · [nearest five](t10_nearest.csv) · [28 December reference](t10_targets.csv) · [22–28 December audit](t10_audit.csv).
- **Replication.** Use topic 1’s inputs and common state data, then run the Python files under code in order t10_inputs, t10_calendar, t10_marks, t10_state, t10_scan, t10_turn and t10_report. [Pinned public sources](t10_sources.csv). Sources wanted include Eurex overall statistics, product 34678 (HTTP 403), longer exchange intraday records and earlier vintage survey medians.
"""
    (D/'t10_spain.md').write_text(notes)

if __name__=='__main__':report()
