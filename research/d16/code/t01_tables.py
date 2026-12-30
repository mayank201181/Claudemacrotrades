"""Build readable China PMI tables from the frozen scan."""
import pandas as pd

from t01_inputs import OUT


def render():
    data=pd.read_csv(OUT/'t01_reactions.csv').set_index(['asset','release','window','group'])
    near=pd.read_csv(OUT/'t01_nearest.csv')
    e=pd.read_csv(OUT/'t01_events.csv')
    lines=['''# China manufacturing PMI | detail

### Sign of the two forecast errors

The [event ledger](t01_events.csv) covers January 2010 through November 2026 reference months. [Coverage by year](t01_coverage.csv) checks all 203 expected months before comparing outcomes. The [source manifest](t01_sources.csv) identifies public URLs, UTC retrieval times and checksums. The [forward calendar](t01_future.csv) separates forecast vintages.

- Searched the pinned 5 December 2026 ForexFactoryScraper archive for CNY Manufacturing PMI and RatingDog Manufacturing PMI, the archive’s historical label for the private series including HSBC and Caixin. Used every monthly final, excluding the separate discontinued Caixin Flash series. In Shanghai time days 1–16 refer to the preceding month. Compared every time, print and poll with the monthly rows in [C45](https://github.com/mayank201181/Claudemacrotrades/tree/c5eb9eb991690498ea564976d4d2f9cb5cb62b54/research/c45). Early private finals often followed a flash estimate. Those forecasts can be anchored to the flash. The archive gives a calendar forecast, with no proof of survey timing, panel composition or median. Poll updates after NBS could reduce the apparent relationship.
- Last prints were 30 November 2026 (NBS) and 1 December (private). No missing release month or duplicate. Private forecasts are absent through September 2012 (33 months). Of 170 with both forecasts, the private print came first six times. Among 164 NBS-first months, remove 17 NBS ties and a further 11 private ties. The remaining 136 are the directional sample. For each index use actual less own forecast divided by the sample SD of its own prior 36 months of errors, minimum 12 known. Earlier raw signs remain available. NBS history warms up from October 2009. Unscaled observations do not enter size bins.
- [Hit rates and denominators](t01_hit.csv) report the sign match, the overall modal prediction (beat), the mode within each row in hindsight, and the base for all comparable pairs with that field. Calendar priority uses the Shanghai exchange calendar in exchange_calendars 4.13.4. Weekend first, then a closed weekday, then a trading day whose next Monday–Friday date is closed, then regular. On 31 December the comparison of interest is a weekday before the New Year holiday.
- New orders and new export orders are diffusion indices split at 50. No component polls were found. This is a level split and the headline surprise is the signal throughout. [C45 orders](https://github.com/mayank201181/Claudemacrotrades/blob/c5eb9eb991690498ea564976d4d2f9cb5cb62b54/research/c45/tables/asia_orders.csv) and [dated extracts](https://github.com/mayank201181/Claudemacrotrades/blob/c5eb9eb991690498ea564976d4d2f9cb5cb62b54/research/c45/inputs/asia_cn_news.csv) supply table 1. Table 2’s first numeric column in seven original-release text archives and the pre-2020 workbook supply export orders. Older workbook Januarys are potentially filled, so omitted. The 2019–21 and 2023–24 archives have gaps. New orders cover 116 eligible pairs and export orders 105. Most component vintages are retrospective. The issue-day subset checks publication date only, which can be too late for the private release.

### Year-end pairs

**THIN.** NBS month-end surprise → same reference month’s private final. Five matches in seven across December–January, versus five correct for always guessing a private miss and 69/136 matches overall. Both prints missed five times each. If the private series’ two beats were placed randomly among seven years with those fixed counts, 11 of 21 placements would produce at least five matches. Story unknown.

| Reference month | Official SGT | NBS error | Private SGT | Private error |
|---|---|---:|---|---:|''']
    for r in e[e.eligibility.eq('pair') & e.official_utc.str[:4].ne(e.private_utc.str[:4])].itertuples():
        def local(s):
            return pd.Timestamp(s).tz_convert('Asia/Singapore').strftime('%Y-%m-%d %H:%M')
        lines.append(f'| {r.period} | {local(r.official_utc)} | {r.official_surprise:+.1f} | {local(r.private_utc)} | {r.private_surprise:+.1f} |')
    lines.append('''
Each market return is attached to its own release. There is no pooled return linking the two publications. [Cross-year close pairs](t01_turn.csv) show start → last December session and that session → end. The first leg is zero for consecutive sessions. On a closed 31 December use the last exchange close that year. Forward, 31 December 2026 09:30 SGT → that close and 4 January 2027 09:45 SGT → that close are separate windows. Both outcomes are pending.

### Intraday reactions

Every cell gives **count following the released surprise / n · median aligned return in bp**. A beat aligns with higher AUDUSD, copper and H-shares and lower USDCNH. A miss reverses the signs. The rightmost columns use ordinary releases (absolute own surprise under 0.5σ) and all releases, each with a measured nonzero surprise and available price marks. Raw quote-up frequencies and signed and absolute changes, including ties where relevant, are in [reaction tables](t01_reactions.csv). In the NBS rows, agreement is only observable later. A private release inside the hour can move the same price. Rows marked clean60 in the CSV remove such overlaps.

All intraday windows start with the last complete one-minute bar ending exactly at the recorded UTC release time. Ends are +30 minutes, +60 minutes or the same session close. FX and XCUUSD use the OANDA daily bar ending at 17:00 New York. CHINAHHKD uses the exchange close minute, usually 16:00 Hong Kong or noon on half-days. Missing marks stay blank. OANDA XCUUSD and China H-Shares are CFDs. [Direct five-minute checks](t01_yahoo_check.csv) use Yahoo HG futures and HSCEI cash where available in November–December 2026. HSCEI cash has no just-before-open print at 09:30. On 1 December, for example, the cash index and CFD differed in 30-minute sign. Keep those instruments distinct.

| Release | Instrument | From pre-print to | Agree | Disagree | Ordinary | All |
|---|---|---|---:|---:|---:|---:|''')
    labels={'AUDUSD':'AUDUSD','USDCNH':'USDCNH','HG':'Copper CFD','HSCEI':'H-shares CFD'}
    for role in ['official','private']:
        for asset,label in labels.items():
            for w,desc in [('m30','+30 min'),('m60','+60 min'),('intraday_close','close')]:
                cells=[]
                for g in ('agree','disagree','ordinary','all'):
                    r=data.loc[asset,role,w,g]
                    cells.append(f'{int(r.follow)}/{int(r.directional_n)} · {r.aligned_median_bp:+.1f}')
                lines.append('| '+' | '.join([role,label,desc]+cells)+' |')
    lines.append('''
### Daily fallback, clocks and pre-release state

- In [all marks](t01_marks.csv), d0 is previous close → same day close, d1 is same day close → next session close. If the venue is shut, reopen is the last prior close → first subsequent close, separate from D0. The [reaction tables](t01_reactions.csv) retain both clocks, beat/miss detail and base rates. Returns are simple price changes in bp. A holiday close can include other news.
- [Series dates](t01_dates.csv), [22–29 December audit](t01_closes.csv) and [historical blanks](t01_blanks.csv) show the observation boundaries. FX uses OANDA daily bars starting 17:00 New York and labelled the next day through 10 December 2026. Yahoo hourly bars starting at 16:00 New York supply 17:00 closes thereafter, dated by that local close. No Yahoo FX daily bars. Weekends, 25 December and 1 January are excluded. Daily copper uses HG=F raw continuous closes, including possible rolls, checked against US regular session dates plus extra dated settlements. HSCEI uses ^HSCE cash on the Hong Kong calendar. Every expected close on 22, 23, 24, 28 and 29 December is present. Missing historical closes invalidate dependent returns and state windows. The intraday archive ends 11 December, after the last relevant release. The C45 check reproduces 145 private USDCNH 30-minute, 143 hourly and 147 close returns on overlapping marks after reversing the quote and converting to log returns.
- [C12 split counts and moves](t01_splits.csv) are available for both releases, every instrument and every window. [Sign matches by prior state](t01_sign_state.csv) condition only on data through the pre-NBS close. Use 5- and 21-session returns, distance to the 50- and 200-session means, 20-day realized volatility relative to its prior 252-session median, and 5- and 21-session US two-year yield moves. Earlier venue closes use the previous US date. The CFTC TFF Australian dollar series (232741) uses the published net leveraged-money position and three-year rank. No corresponding TFF leveraged-money series for copper, HSCEI or CNH was identified. Copper managed money would represent a different category.
- The 29 December [setup](t01_today.csv) is provisional for both future publications. The [five closest pairs per market and release](t01_nearest.csv) use C12 state distance among the 136 sign-eligible months, with three shared state blocks required and no reaction in the distance. The table below reports **raw quote bp** from the exact pre-print mark, plus separate close windows. A dash denotes a missing mark or closed market.

| Asset | Release | Local date | Result | +30m | +60m | To close | Prior→D0 | D0→next | Reopen |
|---|---|---|---|---:|---:|---:|---:|---:|---:|''')
    for r in near.itertuples():
        cells=[f'{v:+.1f}' if pd.notna(v) else '—' for v in (r.m30,r.m60,r.intraday_close,r.d0,r.d1,r.reopen)]
        lines.append('| '+' | '.join([r.asset,r.release,r.date,r.side+' / '+r.pair_status]+cells)+' |')
    lines.append('''
### Sources wanted

Dated survey medians and cutoff times for both releases, private forecasts before October 2012, a full original-vintage NBS component archive including 2019–21 and 2023–24, and longer direct HSCEI and HG intraday histories. Direct NBS, S&P Global and poll-wire sites fall outside the permitted host list. A GitHub commit search for the export-orders field returned HTTP 403. These results use the independently pinned public archives above.
''')
    (OUT/'t01.md').write_text('\n'.join(lines))


if __name__=='__main__':
    render()
