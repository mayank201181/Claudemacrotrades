"""Build the review tables from the dated case ledgers."""
import pandas as pd
from t01_study import OUT, SYMS
from t01_verify import table


def pct(v):
    return '—' if pd.isna(v) else f'{v:.1%}'


def num(v):
    return '—' if pd.isna(v) else f'{v:+.2f}%'.replace('-', '−')


def with_n(p, n):
    return f'{pct(p)} ({int(n):,})' if n else '— (0)'


def span(a,b,fmt):
    return format(a,fmt) if a == b else format(a,fmt) + '–' + format(b,fmt)


def pipe(headers, rows):
    def line(cols):
        return '| ' + ' | '.join(map(str, cols)) + ' |'
    return '\n'.join([line(headers), line(['---'] + ['---:']*(len(headers)-1)),
                      *(line(r) for r in rows)])


def by_mode(data, mode='C'):
    return data.loc[(data.market == 'SPX') & (data['mode'] == mode) &
                    data['sample'].eq('1950+') & data.fall.eq(10) & data.bounce_rule.eq(50)]


def make():
    cases, tests, splits, forward, today, clusters, coverage, specs = (
        table(k) for k in ('cases','tests','splits','forward','today','clusters','coverage','specs'))
    c, h = by_mode(cases), by_mode(cases,'HL')
    test = by_mode(tests).set_index('method')
    latest = c.iloc[-1]
    now, intra = today.iloc[0], today.iloc[1]
    content = []
    add = content.append
    add("""# 1 · Does reclaiming the bounce predict a new high?

**Pass.** The 24 December trigger had the least favourable starting distances in the entire close sample. Even before the latest pullback the driftless chance of a new record first was 59.6%, below the previous minimum of 67.4%. The 1980 and 2007 signals both won the race but lost 11.02% and 5.09% respectively by session 63 after the assumed 5 bp cost.

## What is live

The 6 October 2026 record close was 7,818.93. The 20 November low at 6,910.39 gave way to a 54.55% retracement through the 3 December close of 7,405.98. The 15 December close of 6,893.46 undercut that low. On 24 December the market closed at 7,430.93. On 30 December it closed at 7,331.44, down 1.34% in three sessions, back under 7,405.98 and below both the 50- and 200-session means (7,386.68 and 7,402.03). The signal had been above both. The original race remains open.

**Conditional odds from each dated close to the first strict barrier breach.** Each C, D and E estimate uses only starts already resolved on that date. Parentheses count paths, except that the equal-weight column counts distinct record cycles. The high/low row uses its current trough for illustration, since no second low exists.""")
    rows = []
    for name, r in [('24 Dec close',latest),('30 Dec close',now),('30 Dec high/low proxy',intra)]:
        rows.append([name, num(r.to_H_pct), num(r.to_L2_pct), pct(r.p_A), pct(r.p_B),
                     with_n(r.p_C_asof, r.n_C_asof), with_n(r.p_D_asof,r.n_D_asof),
                     with_n(r.p_D_equal_cycle_asof, r.cycles_D_asof),
                     with_n(r.p_E_asof,r.n_E_asof), with_n(r.p_block,r.n_block)])
    add(pipe(['2026 start','To H','To low','A','B','C','D','D equal cycles','E','Bootstrap'],rows))
    add("""Repeated starts in a long correction get large weight in D. In addition, D matches only how far price bounced and allows a different distance to the high. C imposes both distances on every eligible start. Their divergence describes sensitivity to the comparison set. It gives little reason to treat any of these as a quoted probability.

The live closing race loses on a close **below 6,893.46** and wins on one **above 7,818.93**. Daily high/low data put the October high at 7,844.52 and the November low at 6,882.66. The 16 December low of 6,885.91 stayed 3.25 points above the November low. The high/low pattern did not fire.

[Fixed 31 March barrier attribution, including unbreached paths](q1_barriers.md).

**Forward clock.** From 24 December the scheduled 21-session endpoint is 27 January 2027 (4 sessions through 31 December, 17 after), and the 63-session endpoint is 30 March (4 + 59). From the 30 December close the stated 31 March endpoint is 1 + 60 sessions. The 63-session endpoint then falls on 2 April (1 + 62). [Clock](../cases/t01_prospective.csv) · [latest observations](../cases/t01_today.csv).

## Replication on closes

From each index’s observed record H, track the first trough L1 that is at least 10% down and then retraces strictly more than 50% of the point loss. Update the bounce high B until the first strict break under L1. Fix B, track L2 from then until the first strict break above B. Enter at that close. One signal per record cycle. The barrier race starts the following session, with no expiry. The completed count below uses signal dates from 1950 through 30 December 2026. The chart’s actual roster is unavailable. These are the nine dates inferred from its description, plus the open case.""")
    for mode, frame in [('Close',c), ('Positive-range high/low',h)]:
        add(f'### {mode} cases')
        add(pipe(['Record H','L1','Bounce B','L2','Entry close','To H','To L2','First / date','Sessions','Worst vs entry'],
                 ([r.peak,r.low1,r.bounce,r.low2,r.signal,num(r.to_H_pct),num(r.to_L2_pct),
                   f'{r.race} · {r.last_observed}',r.sessions,num(r.worst_from_entry_pct)]
                  for r in frame.itertuples())))
        if mode == 'Close':
            add("""The count, the May 1957 failure and 24 December 2026 trigger agree with the brief. There is no further eligible close signal under this definition. The unusual ninth historical observation is the 30 July 1954 recovery through the 10 October 1929 bounce. The 16 September 1929 record of 31.86 fell to 28.65 on 4 October, rallied to 30.81, then undercut on 21 October. The trough was 4.40 on 1 June 1932. The highest close from 11 October 1929 through 29 July 1954 was 30.76. The 30 July 1954 close was 30.88. That made the downside barrier 85.75% away. Starting the record clock afresh in 1950 removes this observation and yields 7/8 vs 6.85 expected. No signal date fell in 1928–49. The early history is a back series.""")
        else:
            add("""**THIN.** On eligible high/low bars there were also 8/9, against 7.48 expected from geometry (52.8% chance of ≥8). The failure moved to 29 March 2022. Additional triggers versus the close chronology include 1982, both 1998 and 1999, and June 2020. The March 2022 trigger pre-empts the December 2023 close-based recovery in that record cycle. The high/low race uses strict daily extremes, so the signal close may sit below the intraday breakout. A simultaneous breach remains ambiguous. The adverse excursion includes the entire terminal bar and can overstate the loss before an intraday hit.

The first non-flat intraday range in the S&P source is 2 January 1962. Later isolated zero ranges break the clean high/low test, including the 1972 and 1980 paths. Taking the vendor’s pre-1962 close-only ranges and later flat ranges literally instead gives 12/14 vs 11.70 expected, p=58.8%. The 1950 reset and raw-range runs are labelled sensitivities. [All candidate cycles including misses](../cases/t01_funnel.csv) · [full prices and returns](../cases/t01_cases.csv).""")
    add("""## How much did the pattern add?

For a close S between its barriers set a = log(S/L2) and b = log(H/S). These comparison probabilities concern **the first barrier to break, at any time**.

- **A** uses the driftless continuous log-price approximation a/(a+b). **B** replaces this with [1 − exp(−γa)]/[1 − exp(−γ(a+b))], γ = 2μ/σ², from the expanding mean and variance of daily log returns known at entry. Discrete jumps and overshoots affect both approximations.
- **C** applies each pair of percentage barriers to all eligible ordinary dates in that index from 1950, or first availability, and records the order of actual future breaches. Ordinary dates exclude starts from signal until the next record, as known then. **D** uses a control date’s own record and running trough after a ≥10% correction in that cycle, within ±2 percentage points of S/L2 − 1. A correction remains eligible until a fresh record. **E** requires both that match and H/S − 1 within ±2 points, without a minimum correction depth. The all-date E diagnostic also admits pattern dates, including the event itself.
- Full-history frequencies describe the fitted sample. Only columns ending in `_asof` cap resolutions at the observation close. Every event shows resolved and unresolved starts. Long episodes generate many overlapping paths, especially in D. [D dates and record anchors](../cases/t01_correction_controls.csv) show how much depends on a handful of cycles. In 2013 all five D matches were in the same record cycle as the signal.
- The bootstrap joins randomly drawn 21-session blocks of market bars known by entry. Each block is rebased at its preceding close. There are 4,096 trials per start with 2,520-session censoring. Remove unresolved and ambiguous outcomes. The 1954 race leaves 3,978 resolved paths. Fixed random seeds vary by market, mode and entry index.

**S&P closing races.** A, B, full descriptive C/D and direct all-date matching are shown side by side. Parentheses count resolved starts or paths.""")
    add(pipe(['Entry','A','B','C projected','D correction','E both, all dates','Bootstrap'],
             ([r.signal,pct(r.p_A),pct(r.p_B),with_n(r.p_C,r.n_C),with_n(r.p_D,r.n_D),
               with_n(r.p_E_all_dates,r.n_E_all_dates),with_n(r.p_block,r.n_block)] for r in c.itertuples())))
    add("""**Nine completed close races, eight records first.** Sum the probabilities for expected wins and convolve the unequal Bernoulli probabilities for the right tail. Where a comparison is missing, the lower bound assigns it probability zero and the upper bound one. D has no ordinary-day match for 1954. On the remaining eight the comparison is 7 wins vs 6.77 expected. Missing support is not a failed race.""")
    labels = dict(A='A · driftless',B='B · expanding drift',C='C · projected',D='D · correction',
                  E='E · two distances',E_all_dates='E · all dates',C_asof='C · known at entry',
                  D_asof='D · known at entry',block='21-session bootstrap')
    add(pipe(['Method','Matched races','Expected out of 9','P(≥8/9)','Bonferroni upper'],
             ([labels[key],f'{int(r.supported_n)}/9',span(r.expected_low,r.expected_high,'.2f'),
               span(r.p8of9_low,r.p8of9_high,'.1%'),pct(r.p8of9_adj_high)] for key,r in test.iterrows())))
    add(f"""The family has **{len(specs)} specification rows** (eight assets × two clocks × six settings, 12 earlier S&P strata, two S&P measurement sensitivities and six short-history Dow checks). Nine nulls × two tail targets give a conservative cap of {int(tests.family_cap.max()):,} including empty and duplicate cells. There were {tests.chance_low.count():,} observed-count tails and {tests.p8of9_low.count()} first-nine tails, with no first-nine calculation on fewer than nine resolved races. [Tests](../cases/t01_tests.csv) · [specifications](../cases/t01_specs.csv). State splits, shorter fixed dates and cluster summaries are descriptive.

Poisson-binomial tails assume independent events and fixed probabilities. Shared starts and estimated base rates weaken that assumption. Raw historical zeros and ones can arise from one correction with many observations. The empirical tails are plug-in diagnostics, especially when `empirical_zero_or_one` is positive. A fitted zero tail is no proof of impossibility. A/B and block comparisons carry more weight than small empirical cells.

## What a fixed holding period earned

S&P signal close to the indicated local close. Net price returns deduct 5 bp once on both sides of the comparison. Controls use the same two trend conditions as every trigger, above both 50- and 200-session means. The 24 December signal contributes only to the 2-session observation. D excess uses the mean difference on the matched subset, equal weight per event. Windows can overlap.""")
    q = by_mode(forward).query("split=='trend' and bucket=='AA'")
    add(pipe(['Sessions','Event n / ordinary n','Net positive, case / base','Median, case / base','Mean, case / base','D excess (pp) / n'],
             ([r.sessions,f'{r.signal_n} / {r.ordinary_n:,}',f'{pct(r.signal_positive_net)} / {pct(r.ordinary_positive_net)}',
               f'{num(r.signal_median_net_pct)} / {num(r.ordinary_median_net_pct)}',
               f'{num(r.signal_mean_net_pct)} / {num(r.ordinary_mean_net_pct)}',
               f'{r.paired_avg_excess_pp:+.2f} / {r.D_covered_signals}'] for r in q.itertuples())))
    add("""The 21-session average beats the same-trend control by 1.11 percentage points. By 63 sessions the advantage is 0.03 points. By that deadline 7/9 had breached the record first vs 64.2% under C, while 6/9 positions were profitable vs 68.7% in ordinary rising markets. The current barriers projected from the 30 December close give only 35.6% record-first within 63 sessions in C (18,657 complete paths). The historical 8/9 result, against 7.83 expected, should carry little weight for a fresh long. Reconsider with independent evidence of excess 21–63-session returns at comparable starting distances.

### Dated close returns after 5 bp""")
    add(pipe(['Entry','+21','+63','+126','+252'],
             ([r.signal,*[num(getattr(r,f'net_{k}_pct')) for k in (21,63,126,252)]] for r in c.itertuples())))
    add("""A dash indicates a horizon not observed by 30 December. The [event ledger](../cases/t01_cases.csv) also carries gross returns, endpoint dates, preceding moves, separate high/low clocks and all threshold changes. [Annual legs](../cases/t01_year_legs.csv) divide every cross-year event path at each final local close on or before 31 December. Compound gross legs before deducting cost. The 30 December 1960 entry was the final session of the year, so its first leg is zero.

## Splits and neighbouring rules

Record first without expiry, by state at signal close. The comparison replays each observed pair of distances on ordinary starts in the same bucket, giving equal weight to each event. Counts of comparison rows can include a start at multiple barrier pairs. Absent signal buckets contain zero observations. An unresolved 2026 signal is counted only in the signal column.""")
    add(pipe(['State','Bucket','Signals','Wins / resolved','C within bucket','Comparison rows'],
             ([r.split,r.bucket,r.signals,f'{r.wins}/{r.resolved}',pct(r.same_bucket_C),f'{int(r.same_bucket_rows):,}']
              for r in by_mode(splits).itertuples())))
    add("""[All splits](../cases/t01_splits.csv) · [forward comparisons](../cases/t01_forward.csv) · [regime clocks](common.md). Each state is known on the signal date. Pre-2010 contains five completed races, 2010 onward four. VIX uses the previous available close, and the policy comparison uses prior-day observations with an additional lag on early foreign exchanges.

For the neighbouring thresholds, vary only one setting. Compare the first strict record vs a lower low after the qualifying close, no expiry. THIN below ten resolved cases.""")
    q = tests.query("market=='SPX' and mode=='C' and method=='A' and sample=='1950+'")
    add(pipe(['Drawdown','Retracement','Wins / resolved','A expected','P(≥observed)','Adjusted'],
             ([f'≥{r.fall}%',f'>{r.bounce_rule}%',f'{r.wins}/{r.signals_resolved}',f'{r.expected_low:.2f}',
               pct(r.chance_low),pct(r.adjusted_low)] for r in q.itertuples())))
    add("""## Other markets

One trigger per local record cycle, same 10% and 50% thresholds and strict race. Each cell shows records first / resolved, expected records from A and nominal chance of at least the observed count. All individual transfer samples are THIN. Each series ends on 30 December 2026. Start dates give the first closing observation used. The Dow high/low test begins on 2 January 1992. Unknown sessions interrupt the setup and the race.""")
    rows = []
    for market in SYMS:
        if market == 'SPX':
            continue
        meta = coverage[(coverage.market==market)&(coverage['mode']=='C')].iloc[0]
        values = [market,meta.start,int(meta.unknown_close)]
        for mode in ('C','HL'):
            r = tests[(tests.market==market)&(tests['mode']==mode)&tests.fall.eq(10)&
                      tests.bounce_rule.eq(50)&tests.method.eq('A')].iloc[0]
            values.append(f'{r.wins}/{r.signals_resolved} vs {r.expected_low:.2f} · {pct(r.chance_low)}')
        rows.append(values)
    add(pipe(['Market','First date','Unknown closes','Close','High/low'],rows))
    rows = []
    for (pool,mode), f in clusters[clusters.selected.eq(1)].groupby(['pool','mode']):
        d = f.dropna(subset=['high_first'])
        rows.append([pool,mode,len(f),f'{int(d.high_first.sum())}/{len(d)}',
                     f'{d.p_A.sum():.2f}',f'{d.p_C.sum():.2f}'])
    add("""**The longer Dow also has 8/9, versus 7.83 expected.** Its sole subsequent loss came on 21 May 2001. On 15 September 1958 the Dow had already set a new record at the signal close. That tenth formation is in the case ledger, outside the nine forward races. The first run using January 1992 onward had 4/5 vs 4.26 expected. These related US indices are not independent replications.

For the Dow close, the [stevedata archive and documentation](../cases/dow_sources.csv) add Pinnacle Systems observations for 30 December 1927 through 31 December 1991, including 1,085 historical Saturdays. Its later data agree with the daily series within 0.00001 index points on all 8,033 overlapping dates from 2 January 1992 to 21 November 2023. Both later feeds depend on the same vendor. All S&P weekdays in that earlier interval are present. The processed Dow high/low series is unchanged. The six initial short closing runs remain under `Dow_short` in all tables and are excluded from pooled clusters. Both additional archived S&P files tested have 0 non-flat ranges in 3,013 observations each from January 1950 through December 1961. [Dating and overlap](../cases/dow_history.csv) · [source checks](../code/dow_history.py).""")
    add("""In the [cluster ledger](../cases/t01_clusters.csv), a first signal anchors the following 63 US sessions. Retain the first signal, breaking same-day ties alphabetically. A missing or already-resolved race at the anchor does not promote another member. This limits double counting without asserting independence.""")
    add(pipe(['Pool','Clock','Clusters','Wins / resolved','A expected','C expected'],rows))
    add("""## Audit and reproduction

- [Coverage](../cases/t01_coverage.csv) and [22–30 December audit](../cases/common_close_audit.csv) tie to [source receipts](../cases/common_sources.csv). Use each market’s local price series, including the published DAX performance index. Available history defines its record, which can miss a higher pre-sample peak. Weekday-only coverage of early back series and non-US historical gaps weaken vintage comparability. Missing closes stop all active windows. After a gap, a new observed record above the known high is required to restart the state machine. Known prior closes are lower bounds on missing highs.
- The scan advances at most one formation stage per bar. A lower first low takes precedence over a simultaneous recovery. A breach below L1 takes precedence over a simultaneous rise above B. A record already passed at entry is flagged and excluded from the subsequent race. If a post-entry bar hits both boundaries, the winner is unknown. Timing flags and outcomes remain visible in the ledger.
- The independent checker recomputes every pivot, adverse move, exit and fixed-horizon net return from source slices and reconciles all annual legs. Run `python code/dow_history.py`, `python code/t01_study.py`, `python code/t01_verify.py`, `python code/t01_chart.py` and `python code/t01_evidence.py` from the D17 folder after the common environment is prepared. The [freeze](../rules_frozen.md) precedes all measurements.

### Sources wanted

The original X chart dated 29 December 2026 was outside the permitted sources. The supplied description omits the nine dates, so the count can be rebuilt but the identity of every chart entry or omission cannot be certified. [Stooq’s S&P history](https://stooq.com/q/d/l/?s=%5Espx&i=d) returned a browser-verification page on 31 December at 00:22 UTC. No bypass was attempted. Genuine early S&P high/low data, complete historical sessions and longer foreign histories would address the marked gaps.""")
    (OUT.parent / 'notes/t01_evidence.md').write_text('\n\n'.join(content)+'\n')


if __name__ == '__main__':
    make()
