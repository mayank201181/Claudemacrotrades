from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def read(n):return pd.read_csv(ROOT/(n+'.csv'))
def completeness():
    c=read('panel/coverage'); t=read('states_today');f=read('fx_checks')
    l=read('lookahead');tests=read('tests_A')
    b=c[c['class'].isin(['asian_fx','crosses','dollar_pairs'])]
    k=f.yahoo_daily_vs_same_n>0
    rows=int(c.sessions.sum());ny=b.sessions.sum()-f.vendor_close_n.sum()
    h=[f'# C62 | Part A delivery and limits',
       '',
       f'The public panel contains **{len(c)} markets and {rows:,} sessions**. The snapshot uses each row’s own observation date. Its dates range from {t.date.min()} to {t.date.max()}.',
       '',
       '## Coverage at the 31 December 2026 cut',
       '',
       '| Last observation | Markets | Names when fewer than ten |','|---|---:|---|']
    for d,g in c.groupby('last'):
        h.append(f'| {d} | {len(g)} | {", ".join(g.market) if len(g)<10 else "See coverage.csv"} |')
    h.extend(['',
      f'- The files in panel/ total {sum(p.stat().st_size for p in (ROOT/"panel").iterdir()):,} bytes. Of all daily observations, {c.high_low.sum():,} have native extrema and {c.close_only.sum():,} repeat the close. The latter measure closing extremes only. Detailed warnings, session gaps, clocks and source URLs are in coverage.csv.',
      '- sessions_missing compares each series with its named exchange calendar where available and otherwise with weekdays between the first and last observation. Weekday counts include holidays. Revisions and differently observed holidays can also explain discrepancies. A reported gap is not automatically a lost print.',
      '- All markets except offshore CNH begin in 2000. Do not interpret the Treasury 30-year publication hiatus as a price change. The calculations restart after the gap. UK and Japanese curves have older tails. No source was extended by repeating its last observation.',
      f'- FX contributes {b.sessions.sum():,} rows. {ny:,} end at 17:00 New York including {f.cross_close_n.sum():,} synchronous indicative crosses. {f.full_NY_n.sum():,} have a full hourly range. {f.vendor_close_n.sum():,} are cash proxies with unknown cut. Exact New York coverage is incomplete for early dates and absent throughout for {", ".join(f.loc[f.full_NY_n==0,"market"])}. See thin.csv for restricted histories. No CNY substitution.',
      f'- The Yahoo daily diagnostic compares absolute percentage differences in bp on the same date versus the preceding reference observation. The preceding observation is closer by median for {(f.yahoo_daily_vs_prior_med_abs_bp<f.yahoo_daily_vs_same_med_abs_bp).sum()} of {k.sum()} comparisons. No Yahoo daily prices were used. fx_checks.csv records per-pair reference, counts, median and 99th percentile, including a separate hourly comparison. Coverage contains the earlier overlap counts at assembly. Later validation extended some cross-rate comparisons without changing panel observations. A later candidate supplement of 13 synthetic USDCNH marks was excluded to preserve the published handoff.',
      '- All commodities use cash, spot or benchmark assessments. No futures contracts enter and the roll-jump list is empty. Archive supplements for the energy series matched every overlapping print. US gas and oil, copper and yield observations are market-dated. Public release times and vintages are not fully recoverable. No claim of executable timing is made. The late-entry stress and the joint exclusion in thin.csv address this limitation only in part.',
      '- The as-of cut excludes the still-open Indian, European and US sessions. FX follows the previous New York close. No later same-date peer enters an Asian signal. A Friday holiday is recognized on the next observed week, a conservative delay.',
      '',
      '## Checks and scope',
      '',
      f'- {len(l)} random calendar cutoffs yielded {l.prefix_changes.sum():,} changed fields across {l.sessions.sum():,} cumulative prefix rows, testing {l.fields_per_session.iloc[0]} state and event fields. The independent running-week check found {l.weekly_field_differences.sum()} differing fields across {l.weekly_checks.sum():,} eligible endpoints. See lookahead.csv.',
      f'- tests_A.csv contains {len(tests)} rows for the nine registered contrasts, pooled and split at 2019. The zero-offset placebo independently reproduces each gross estimate. See shifts.csv and placebos_A.csv for the common calendar draws and statistics. The three unknown B results give a bounded 12-test adjustment. Exact combined q-values await B.',
      '- controls.csv covers the slower daily judge, matched days, weekly-only baseline and running week. matches.csv.gz gives the five prior dates. costs.csv states market-level assumptions. by_class.csv includes dollar-neutral FX payoffs. See by_year.csv, by_market.csv, thin.csv, regimes.csv, cases.csv, path.csv and secondary_variants.csv for the secondary evidence. There is no selection on the later period.',
      '- states_today.csv is the dated snapshot. events_A.csv.gz holds turn states, units, entry and exit dates, costs and changes. The figures are direction.png and adverse_path.png. prior_research.csv records the literature scan and limitations.',
      '- frozen.md, freeze.sha256 and code_pre.sha256 seal the design, inputs and analysis code. validation_A.csv records the checks on event dates, payoffs, paths, matching and weekly pooling. The final manifest also covers the reporting and verification scripts added after sealing. See code/README.md for reconstruction and handoff conventions.',
      '- Part B owns P10–P12, follow-through lags and the logistic model. Independent recomputation belongs to C and four-hour analysis to D. None is claimed here.'])
    (ROOT/'completeness_A.md').write_text('\n'.join(h)+'\n')
if __name__=='__main__':completeness()
