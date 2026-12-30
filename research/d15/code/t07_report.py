"""D15 §7. Build the short desk note and the complete country audit."""
import json
import pandas as pd

from common import D
from market import bis
from t07_freeze import TMP, CCY, reference
from t07_scan import GROUPS

X = pd.read_csv(D/'t07_months.csv',parse_dates=['date','meeting','end5','end20'])
Q = pd.read_csv(D/'t07_comparison.csv').set_index(['group','horizon'])
P = pd.read_csv(D/'t07_policy_reviewed.csv').set_index(['group','sample'])
N = pd.read_csv(D/'t07_nearest.csv')
S = pd.read_csv(D/'t07_path_test.csv')
R = pd.read_csv(D/'t07_policy_check.csv',parse_dates=['date','checked_date'])
E = X[X.year_end & X.qualifies.eq('yes') & ~X.live].merge(
    R[['code','date','checked_direction','checked_date']],on=['code','date'],validate='1:1')
E['direction'], E['meeting'] = E.checked_direction, E.checked_date
labels = {(r.code, r.date.strftime('%Y-%m-%d')):r.direction for r in E.itertuples()}
N['direction'] = [labels.get((r.code,r.date),r.direction) for r in N.itertuples()]
assert E.direction.ne("unknown").sum()==14
C = X[X.live]
assert len(E)==21 and E.next20.count()==19
assert Q.at[('All','next5'),'up']==15 and Q.at[('All','next20'),'up']==15
assert S.iloc[0].matched_hits==13 and S.iloc[0].matched_n==64


def fmt(v, n=2):
    return '—' if pd.isna(v) else f'{v:+.{n}f}'


def metric(row, prefix=''):
    n = int(row[prefix+'n'])
    return f"{int(row[prefix+'up'])}/{n} · {fmt(row[prefix+'median_pct'])}" if n else '0 dates'


def grid(key):
    ans=[]
    for label in GROUPS:
        r = Q.loc[(label,key)]
        chance = '—' if pd.isna(r.chance_at_least_up) else f'{100*r.chance_at_least_up:.1f}%'
        ans.append(f"| {label} | {metric(r)} | {metric(r,'other_')} | {metric(r,'all_dec_')} | {metric(r,'all_other_')} | {chance} |")
    return '\n'.join(ans)


def current():
    ans=[]
    for r in C.itertuples():
        pos = '—' if pd.isna(r.pos) else f'{r.pos:+,.0f} / {r.pctile:.0f}'
        ans.append(f'| {r.code} | {r.mark:,.4f} | {r.hits:.0f} | {r.gap_pct:.2f} | {r.qualifies} | {r.w5:+.2f} / {r.w21:+.2f} | {r.ma50:+.2f} / {r.ma200:+.2f} | {r.rv:.2f} | {pos} |')
    return '\n'.join(ans)


def attrition():
    ans=[]
    past = X[X.year_end & ~X.live]
    for code in CCY:
        sub = past[past.code.eq(code)]
        unknown = sub[sub.qualifies.eq('unknown')].date.dt.year
        n = sub.qualifies.eq('yes').sum()
        ans.append(f"| {code} | {len(sub)-len(unknown)}/31 | {n} | {', '.join(map(str,unknown)) or 'none'} |")
    return '\n'.join(ans)


def cases():
    ans=[]
    for r in E.itertuples():
        date = r.meeting.date().isoformat() if pd.notna(r.meeting) else ''
        extra = '' if pd.notna(r.next20) else f' · {r.uncapped20:+.2f} on 1 Feb'
        ans.append(f"| {r.code} {r.date:%Y-%m-%d} | {r.hits:.0f} / {r.gap_pct:.2f} | {r.end5:%d %b} · {r.next5:+.2f} | {fmt(r.next20)}{extra} | {date} {r.direction} |")
    return '\n'.join(ans)


def nearest():
    rows=[]
    for r in N[N.target_passes.eq('yes') & N.universe.eq('Dec cross-country')].itertuples():
        rows.append(f"| {r.target} | {r.rank} | {r.code} {r.date} | {r.distance:.2f} | {fmt(r.next5)} | {fmt(r.next20)} | {r.direction} |")
    return '\n'.join(rows)


def action():
    rows=[]
    for c in GROUPS:
        cols=[]
        for name in ['qualifying Dec','qualifying other','all Dec','all other']:
            r=P.loc[(c,name)]
            cols.append(f"{r['raise']} / {r.hold} / {r.cut} / {r.unknown}")
        rows.append('| '+c+' | '+' | '.join(cols)+' |')
    return '\n'.join(rows)


def missing_policy():
    """Context from effective dates. A missing meeting remains unknown."""
    levels = bis('CBPOL')
    rows=[]
    for e in E[E.direction.eq('unknown')].itertuples():
        if e.code not in levels:
            continue
        x=levels[e.code].loc[e.date-pd.Timedelta(days=6):e.date+pd.Timedelta(days=60)].dropna()
        before=x.loc[:e.date]
        after=x[x.index>e.date]
        if before.empty or after.empty:
            continue
        changed=after[after.ne(before.iloc[-1])]
        end=changed.index[0] if len(changed) else after.index[-1]
        rows.append(f"| {e.code} {e.date.year} | {before.index[-1]:%Y-%m-%d} · {before.iloc[-1]:.2f} | {end:%Y-%m-%d} · {after.loc[end]:.2f} |")
    return '\n'.join(rows)


def details():
    source = pd.read_csv(D/'t06_sources.csv').set_index('name').url.loc['sp2015.zip']
    jan19 = {}
    for code in ['BRL','TRY']:
        x=reference(code).loc['1998-12-31':'1999-01-31']
        assert x.notna().all() and len(x)==20
        jan19[code]=100*(x.iloc[-1]/x.iloc[0]-1)
    text=f"""# 7 · Serial highs at the year-end

**Turkey changes the pooled result.** The USD pair finished above the December fix by January session 20 on 15/19 dates, against 209/311 matching non-December anchors. Without Turkey it was 7/11 versus 134/228. Median USD gains outside TRY were actually smaller in January (+0.15% versus +0.25%). Every counted TRY January was positive at day 20, 8/8, but so were 75/83 comparable other months. A run of eight has roughly 44% probability at that frequency under independent draws.

## What counts

* Local units per USD. A new one-year high must strictly exceed all 252 preceding reference marks. Ties do not count. At each end of month since Jan 1995, count these dates in the 12 calendar months just completed and require ≥15 highs plus a finish ≥99% of that window's highest mark. In December this is the calendar year. No missing reference mark is skipped in a state or return window.
* Audited the series and annual meeting coverage, then froze [the 4,224 month-end observations](t07_screen.csv) before measuring any reactions. [All individual highs](t07_highs.csv) identify the prior maximum. The comparison counts country-months. Adjacent windows overlap and countries share USD shocks. The exercise does not impose independence.
* **Window.** From the last reference fix of the anchor month to the fifth or twentieth reference fix in the following calendar month. At year-end the first leg through the final December fix is 0%. The second leg is the January return shown. A weekend or market closure uses the last grid day of December. Where fewer than 20 reference sessions fit in the following month the primary day-20 cell is unavailable. A supplemental 20-session count below can run beyond that month. [All dates and endpoints](t07_months.csv) include separate December and January legs for November controls reaching the new year.
* 28 Dec 2026 is provisional. No reaction is counted and no forecast is substituted. Final 2026 qualification requires the remaining December fixes. A pressure release as year-end liquidity normalises is plausible. [Sato, 7 Dec 2015, BIS speech r151229g]({source}) describes thinner liquidity under regulatory constraints around reporting dates. Whether that causes these spot paths is unknown.

## As of the 28 Dec 2026 reference date

Gap to the calendar high, 5/21-session changes and distances from the 50/200 means in %. RV is 20-session volatility divided by its prior 252-session median. US two-year changes at the previous US data cutoff were +4 and +22 bp over 5 and 21 observations. Last available leveraged net contracts and percentile are shown where covered. Dates, policy and pre-state at every anchor are in [the month-end ledger](t07_months.csv).

|Pair suffix|Mark|Highs|Gap|Pass|5 / 21|50 / 200|RV|Lev net / percentile|
|---|---:|---:|---:|---|---:|---:|---:|---:|
{current()}

**PHP press count.** The unrounded reference series made 41 fresh 252-session highs through 28 Dec. All 41 also exceeded every earlier fix in the continuous run beginning 4 Jan 1999. Rounding the series to two decimals gives 38. [Dated counts](t07_php.csv) do not reproduce 36 on this clock. A domestic close and different precision can change that count. We have no underlying press log.

## Matched outcomes

Cells show **USD higher / n · median %**. Higher is strict, so ties are in n. All-date columns cover every eligible anchor with a known screen and complete path in that horizon. The last column is the simple probability of at least the observed number of USD gains using the other matching month-end frequency and independent draws. Thin results are descriptive. [Full counts, ties, both tails, medians and years](t07_comparison.csv).

### Last December fix to January session 5, against other month-end to next session 5

|Group|Qualifying Dec|Same state elsewhere|All Dec|All other ends|Chance ≥ gains|
|---|---:|---:|---:|---:|---:|
{grid('next5')}

### Last December fix to January session 20, against other month-end to next session 20 within that month

|Group|Qualifying Dec|Same state elsewhere|All Dec|All other ends|Chance ≥ gains|
|---|---:|---:|---:|---:|---:|
{grid('next20')}

**January 1999 is short on this publication grid.** Session 19 on 29 Jan was {jan19['BRL']:+.2f}% in USDBRL and {jan19['TRY']:+.2f}% in USDTRY, both from 31 Dec. Session 20 was 1 Feb. Allowing 20 sessions even into February gives 17/21 USD gains, median +1.12%, against 225/332 and +0.69% after matching other month-ends. This second comparison excludes non-December controls crossing the year boundary. All qualifying year-ends below have a five-session mark. MYR and THB have no qualifying December in observed history.

## Every qualifying completed December

From the dated last fix to sessions 5 and 20 **in January**. Two Feb figures appear only as supplemental endpoints. Gap and changes in %. Policy is the next covered decision strictly after the stated month-end, regardless of which month it occurs in.

|Anchor|Count / gap|5 date · %|20 %|Next meeting|
|---|---:|---:|---:|---|
{cases()}

## Next decision

Raise / hold / cut / unknown, in numbers of anchors. Shares across countries can be distorted by calendar coverage. More than one anchor can precede the same meeting.

|Group|Qualifying Dec|Qualifying other|All Dec|All other|
|---|---|---|---|---|
{action()}

Use [published decision dates and directions](market_meetings.csv) from C47, Copom minutes, Banxico releases and CBRT summaries. Where the rate direction uses BIS effective data it refers to the tracked policy instrument around the meeting. Other corridor rates or liquidity tools can move separately. For example, the 21 Jan 2014 Turkish meeting is a hold on that definition, before a separate 28 Jan hike. Require a prior meeting and no more than 90 days between dates (110 for Taiwan). Exclude Turkish intervals ending Sep 2008, Jun 2015, Apr 2016 or Nov 2021 because those stretches skip meetings. The [calendar audit](market_meeting_audit.csv) gives sources' years and gaps. The core file has dates only for Taiwan. Vietnam has no verified calendar.

**Decision cross-check.** The [original table](t07_policy.csv) captured directions for 10 of the 21 frozen December anchors. [Independent records](t07_policy_check.csv) supply four additional outcomes without changing any FX date, test or return. The [table above](t07_policy_reviewed.csv) applies the checks to all classified anchors. For Taiwan, the Investing calendar matches the C47 date and prior published rate on 26 Mar 2015, 1.875% unchanged. For Brazil, consecutive minutes 31–32 and the BIS print confirm 29% to 25% on 18 Jan 1999, an earlier policy regime. For Turkey, adjacent one-week repo decisions and the following BIS prints agree on two cuts, to 45% on 23 Jan 2025 and 37% on 22 Jan 2026. The 2023 supplementary calendar was unavailable. [Sources and exact record numbers](code/t07_policy_check.py).

**When the next decision is unknown**, these BIS effective-rate observations supply context only. We show the first changed observed rate within 60 days after the anchor, or the final observation in that period if unchanged. Meeting dates cannot be inferred from this. No reliable rate series spans the remaining unknown cases.

|Anchor|Prior %|Effective observation %|
|---|---:|---:|
{missing_policy()}

## The Asian names currently qualifying

**THIN and selected after inspection.** Both PHP cases and the IDR case saw a negative USD return through session 5 and a positive USD return through session 20, each measured from the year-end fix. Two USDPHP paths started 31 Dec 2003 and 30 Dec 2016, and one USDIDR path started 31 Dec 2013. That sequence appeared in 13/64 qualifying other ends, 7/51 all Decembers and 98/546 other ends overall for these two pairs. The crude chance of all three is (13/64)³, about 0.84%, before allowing for selection or dependent months. The individual references are 9/42 for PHP and 4/22 for IDR.

* Requiring both legs to clear 0.10% from the starting mark reduces the count to 2/3 against 8/64. On shifted Yahoo daily bars at the same frozen dates, the unbuffered count is 2/3 versus 10/56. The buffered result is 0/3 versus 5/56. IDR at +20 was +0.04% on the primary reference clock and −0.11% on the alternative. [All clock and size comparisons](t07_path_test.csv), [case-level checks](t07_clock_cases.csv) and [indexed returns by day](t07_paths.csv).
* Both current USD pairs rose into the anchor over 5 and 21 sessions. None of the three historical pairs did both. In each previous case US 2y had risen over five observations. There is no covered leveraged-funds series for either pair.

## Previous state and five nearest settings

The [full split](t07_splits.csv) gives country, pooled and ex-TRY cells with n, dates, USD gains and medians for both horizons. Each row compares with the same split on other qualifying month-ends and with the unsplit counts. A non-positive move includes unchanged. An unknown stays separate. State is at the anchor, with US yields and TFF data lagged one calendar day. Only BRL and MXN have verified leveraged contracts here.

At +20, a rising USD pair over the preceding week gave 12/14 higher versus 166/233 elsewhere. After a flat or down week it was 3/5 versus 43/78. Above-median RV produced 8/9 versus 119/175, and lower or equal RV 7/10 versus 90/136. All 19 were above their 200-day mean, as were all 311 matched starts, so that split has no contrast.

Below are the nearest five previous qualifying Decembers by shared C12 state distance for each passing 28 Dec anchor. [All 11 current anchors](t07_nearest.csv) also have five nearest same-pair qualifying non-December controls with available 20-session paths. Distances use pre-state alone. Returns below use the same final December mark to January session 5 or 20 rule.

|Target|Rank|Historical anchor|Distance|5 %|20 %|Next action|
|---|---:|---|---:|---:|---:|---|
{nearest()}

## Publication grid and missing observations

BIS reference dates with at least four of seven major series published, weekdays excluding 1 Jan and 25 Dec. Before 2000 also require a joint H.10 publication date, since INR and BRL omit US holidays in 1999. Use BIS, then ECB cross, Fed H.10, or same-session Yahoo hourly quote by 17:00 New York. These are international reference marks, not simultaneous domestic closes.

* [22–28 Dec 2026 checks](t07_marks.csv) price every required date (22, 23, 24, 28). The 25th and weekend are outside the grid. For the final date nine ECB crosses and two hourly marks (TWD at 17:00, VND at 16:00 New York) are used.
* Yahoo D1 FX records use the previous business weekday relative to the provider's local date. For VND, dated intraday and daily overlap from 2025 through the cutoff was within 1 bp in 441/497 comparisons after shifting, against 58/502 on raw dates. That supports six dated daily replacements on 19 Jun, 4 Jul, 19 Aug and 31 Oct 2025 and 13–14 Jul 2026. Earlier VND uses shifted daily prices with suspect transients removed. Its earliest run starts 28 Nov 2003. PHP and IDR Yahoo daily clocks are only a sensitivity, with weaker agreement and no domestic-close interpretation.
* [Inspection of large transients](t07_quality.csv) flags one-day moves above 7.5% that returned within 2.5% of the prior level. Replacing the two flagged BRL prices with Fed noon marks changes [one non-December classification](t07_brl_check.csv), Mar 2001, and no qualifying Decembers. The primary series retains the published fixes.
* [Annual source gaps](t07_coverage.csv) propagate into the prior 252-day test as well as the count window. A missing reaction removes only that horizon. The unqualified Dec 1995 IDR control has no day-five result. No prices were carried through blanks.

|Code|Classified Decembers, 1995–2025|Passed|Unresolved years|
|---|---:|---:|---|
{attrition()}

## Sources wanted

Domestic PHP record log including exact rounding and fixing time, early Asian and Latin American fixes, a continuous VND series, missing older decision records, remaining Taiwan rate directions, Vietnam policy notices and late 2026 Turkey decisions. Rebuild the shared market and meeting datasets, then run t07_freeze.py, t07_scan.py, t07_paths.py, t07_policy_check.py and t07_report.py in order.
"""
    (D/'t07_tables.md').write_text(text)


def publish():
    section="""## 7. Turkey dominates the January continuation

At the 28 Dec fix **PHP, IDR, MXN and TRY** provisionally qualify. The December close still matters. USDPHP made 41 record fixes on the continuous series since 1999, 38 rounded to cents, versus 36 in the brief. Local closing conventions may differ.

At least 15 fresh 252-session USD highs over 12 calendar months and a finish within 1% of the peak. USD higher / n and median % from the last December fix to January session 5 or 20, against the identical screen at other month-ends. Require the horizon inside the next month. January 1999 had only 19 reference dates.

|Sample|Jan +5|Other +5|Jan +20|Other +20|
|---|---:|---:|---:|---:|
|All|15/21 · +0.15|206/341 · +0.17|15/19 · +1.07|209/311 · +0.60|
|Ex TRY|7/12 · +0.07|130/249 · +0.07|7/11 · +0.15|134/228 · +0.25|
|TRY|8/9 · +1.16|76/92 · +0.40|8/8 · +2.61|75/83 · +1.71|

**THIN.** In PHP (Dec 2003, 2016) and IDR (Dec 2013), USD was lower at 5 then above the start at 20 in 3/3 versus 13/64 elsewhere. Rough chance 0.84% under independent draws. The subset is retrospective. IDR cleared the start by just 0.04% and missed on an alternate clock. Both USD pairs are up over 5 and 21 sessions now, unlike any of those three cases.

Across all pairs after a positive USD week the session-20 count was 12/14 versus 166/233. After a flat or down week it was 3/5 versus 43/78. Next meetings gave two hikes, eight holds, four cuts and seven unknown, vs 68, 92, 29 and 152 on other qualifying dates. [Thinner reporting-date liquidity](https://www.bis.org/review/r151229g.htm) might unwind early in January. The link to these reversals is uncertain.

[All 11 currencies, every year, policy outcomes, clock checks, splits and neighbours](t07_tables.md)

![December to January paths for the three PHP and IDR cases](charts/t07_paths.png)
"""
    (TMP/'section.md').write_text(section)
    row=dict(topic=7,headline='USD finished higher by January session 20 in 15/19 cases, including 8/8 TRY.',
             n=19,base_rate='209/311 same-state other month-ends. Excluding TRY, January 7/11 versus 134/228 elsewhere.',
             caveat='Twenty sessions must fit in the month. Missing early and VND histories. December 2026 provisional.',
             assets=['USD'+c for c in CCY],as_of='2026-12-28',
             why_rejected='The pooled January median was +1.07% vs +0.60% elsewhere. Removing TRY left +0.15% vs +0.25%.')
    (TMP/'digest.json').write_text(json.dumps(row,indent=2)+'\n')
    checks=[
        ('1995–2026 annual screen and missing periods','partial','All 352 December anchors screened. 301/341 prior years classified. Earlier fixes and VND gaps block 40. Current year provisional.'),
        ('15 fresh one-year highs and finish within 1%','done','Daily strict 252-session highs and trailing 12 calendar months. Frozen t07_screen.csv.'),
        ('PHP 36 record closes in 2026','partial','41 on unrounded reference fixes since continuous history starts in 1999, 38 rounded to cents. Press log unavailable.'),
        ('All eleven pairs individually','done','Each reported separately including MYR and THB zero qualifying years in classified sample.'),
        ('First 5 and 20 January sessions','done','21 day-five and 19 day-twenty paths. Jan 1999 had 19 dates. Extra 1 Feb outcomes separately.'),
        ('Same screen at other month-ends and all-date bases','done','Identical state and horizon, counts, medians and chance in t07_comparison.csv.'),
        ('Next central bank meeting','partial','14/21 directions after [checking](t07_policy_check.csv) the original 10/21. Several early meetings and Vietnam unavailable. Effective rate context apart.'),
        ('Prior state split','done','t07_splits.csv reports counts by country and horizon, with TFF BRL and MXN where covered.'),
        ('Five nearest settings','done','Five earlier qualifying Decembers and five same-country non-December controls per current pair.'),
        ('Seasonal mechanism','done','Sato 7 Dec 2015 on regulation and year-end liquidity, causal link uncertain.'),
        ('Chart and THIN cases','done','Three dated PHP and IDR paths with matched medians, frequency, chance and alternative clock.')]
    (TMP/'coverage.md').write_text(''.join(f'| 7 | {k} | {s} | {r} |\n' for k,s,r in checks))
    (TMP/'bullet.md').write_text('- **THIN · PHP and IDR** both screen provisionally. USD fell by January session 5 then cleared the December fix by session 20 in 3/3 past cases versus 13/64 similar other months. IDR cleared by only 0.04% and missed on another clock.\n')
    (TMP/'candidate.md').write_text('**PHP and IDR at year-end (§7).** Freeze the last December reference fix ≥99% of the calendar high after ≥15 closes above all previous 252 marks. Count USD below that fix on January session 5 and above it on session 20, both in-month. Require complete windows. Compare the same pairs and rule at the other 11 month-ends. The 3/3 versus 13/64 scan is sensitive to a few basis points. Check independent domestic closes and the 0.10% buffer on both endpoints before assigning weight.\n')


if __name__=='__main__':
    details()
    publish()
