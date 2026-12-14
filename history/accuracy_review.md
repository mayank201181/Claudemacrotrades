# Private History review

Deploy the compatible History reader in #450 before enabling this writer.
The release-time change is self-contained in #453. Its reader should be
deployed before it writes projected deadlines.

## Evidence and retention

The private index preserves the original checks. Each ticker also has
`accuracy.verdicts.since`, the beginning of its last 20 venue sessions,
and groups with exactly `check`, `verdict`, `reason` and sorted ISO dates.
The public summary prints counts. The private receipt adds totals by
check for full history, recent dates and older dates. The existing
`accuracy_report` contract is unchanged.

The first review scans every loaded shard. A subsequent append retests
the latest window and all new dates. Preserve earlier events when a
publisher or a reference goes missing. Old metadata can recover its
stored worst breach, but cannot supply dates never recorded by the old
writer. Full acquisition gives the greatest opportunity to recover
historical evidence. Never infer an unobserved date from a failure count.

Each date receives a disposition. The ticker vote within each check and
period is unresolved first, then fixed, then explained. The report keeps
the underlying dates even if a different verdict has priority for that
ticker. The two age groups can overlap at ticker level. Their distinct
series counts cannot be added. History → Accuracy report downloads
the full unresolved ledger with just id, check and date.

## Conditions for retiring a finding

| Check | Required evidence |
| --- | --- |
| FX secondary and direct triangles | Retain the acquisition checks, including 10 bp for direct feed comparisons, base 5, 12 or 30 bp plus rounding for triangles and the existing directional spread test. For a rollover explanation compare active New York quotes with the adjacent hour. Use the preceding 100 sessions, requiring at least 60 clean controls and six same-direction breaches, median absolute gap inside the band, and a signed 95th percentile cap bounded by twice the base allowance. A carried secondary needs an explicitly empty final hour and an aligned prior observation. Never use a daily FX bar as a control. |
| Suspect FX quote | Separate direct, base and quote legs using the other venue at the matching cut. Require agreement from both sets of legs before assigning one side of a direct vendor discrepancy. A repeated hour suggests staleness. A discrepancy seen only at the roll is insufficient by itself. Neither inference retires a finding. |
| Cboe versus Yahoo | Where available, compare the exact FRED redistribution of the corresponding Cboe publication. This identifies the suspect side but supplies no independent venue for a repair. |
| Jumps | Standard robust move screen remains in effect. A different fixing can corroborate an unconfirmed economic move only with matched dates, same sign, comparable size, a large shock against prior dispersion and two-session follow-through within prior control dispersion. The [ECB reference file](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip) is never a New York input or a check on its own prefix. ETF and commodity controls use only the existing instrument mappings. |
| Intraday range | Confirm both published extremes within the existing asset tolerance, using actual NY hours for FX. Leg extrema cannot prove a cross range. |
| Calendar | Recheck the actual release against the stored row. Distinguish named foreign publishers, historical Saturdays, verified weekday fixings, seven-day administered rates and documented accrual dates. NY spot on a local holiday requires independent cut agreement or an active changing endpoint. No blanket weekend exemption. |
| US curve gaps | Apply [Treasury’s suspension dates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) only to the exact 20Y and 30Y publications. Retain the gap inventory and reject a gap extending outside a suspension. |
| Other curve gaps | A reported sub-threshold DTCC tenor on the admitted continuous tape or an explicit zero-volume [BNM traded benchmark](https://data.bnm.gov.my/dataset/benchmark_yields_daily.csv) can explain a missing observation. A blank field or missing file cannot. |
| Benchmark basis | Verify both BNM publications after normalising units. Require persistent same-sign support within the central historical range using at least 40 prior common observations. Distinct issue definitions alone are insufficient. |
| Integrity and coverage | Mark only verified repair journal entries with a released date as repaired. A held quote remains unresolved. Reconcile physical and released coverage separately. Recount gap metadata only on the exact pinned file. |
| Other checks | Preserve unsupported jumps, unsupported ranges, missing inputs, unmatched gaps, duplicate and inverse discrepancies, identities, kinks, swap spreads, forward term and carry diagnostics, ETF tracking, futures basis, volatility checks and publisher discrepancies. Do not waive them for illiquidity or crisis dates alone. |

The [Japanese archive](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/) must
confirm a historical Saturday, with a cutoff at the [end of Saturday trading](https://www.jpx.co.jp/english/equities/trading/domestic/tvdivq0000006blj-att/tradinghours_eg.pdf).
FRED documents [IORB’s seven-day frequency](https://fred.stlouisfed.org/series/IORB)
and the [ICE BofA month-end accrual convention](https://fred.stlouisfed.org/series/BAMLH0A0HYM2).

All diagnostic controls stay in memory. No assessment creates a quote,
rescales a stored observation, or moves the revision boundary.

## Additional evidence for unconfirmed jumps

These checks apply only to `unconfirmed_move`. They leave the raw jump
test, thresholds, date and all other findings intact. An unavailable
or conflicting control cannot supply a confirmation.

- **FX at 17:00 New York.** Require raw observations on both endpoints
  from the direct primary and both direct legs on the opposite venue.
  Cross through USD, or through EUR for a USD pair and JPY for EUR/USD.
  Both legs must move. Exclude quarantines, integrity, calendar, sample,
  secondary, range and close-triangle failures. Both reconstructed
  levels must match within the smaller of the original triangle band
  and 10 bp. Require same-sign moves, at least half the primary size
  and no more than two endpoint tolerances of disagreement.
- **FX at earlier fixings.** [Fed H.10](https://www.federalreserve.gov/releases/h10/)
  via FRED can corroborate a native New York shock under the same
  matched-date, prior-dispersion and follow-through rules as the ECB
  reference file. Never compare the fixing to its own prefix. Noon
  observations cannot certify a close or supply a missing quote.
- **IORB.** Both bounds of the [NY Fed target range](https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json?startDate=2021-07-29)
  must change by the exact same amount as IORB on the same effective
  date. Require IORB inside the range at both endpoints and confirmation
  by the traded EFFR.
- **CORRA.** Recheck both official fixes against the [Bank of Canada
  compounded index](https://www.bankofcanada.ca/rates/interest-rates/corra/methodology-calculating-corra/)
  to 0.01 bp for index rounding. The accrual runs to the next session on
  actual/365, including weekends. The index is a consistency check on
  the same fixing. Require corroboration by both the separately published
  transaction mode and weighted mean. For these controls and EFFR require
  the same direction, at least half the primary move and a move difference
  of at most 2 bp.
