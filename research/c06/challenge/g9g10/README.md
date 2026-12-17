# G9 and G10 challenge

I compared pinned main `6ca027b` with G9 `ee02c32` and G10 `786dedd`. The first fixes still allowed inconsistent year-end marks, misread statuses beside cited IDs, malformed card boundaries, single-leg marks on combinations, future marks and an owner-only section under a mixed heading. The revised fixes passed the cases below. Counts refer to fixtures. The review used local code, checked-in examples and the existing public evidence only. No SQL, credentials, private records, dispatches or network requests were needed.

## G9

- **G9-01, G9-04, G9-12 upheld.** The 17:38 UTC receipt in `../../g9/evidence.txt` showed Technicals failing with no failed tabs. Skipped, in-progress and other-branch runs no longer mask the latest completed main failure among the returned records. The lookup is bounded. HTTP failures and missing or expired receipts now signal uncertainty. The two-hour and five-minute clock tolerances are explicit choices. Reaching a repair cap is no evidence of dispatch.
- **G9-06, G9-08 upheld with limits.** Require dated FX where the product publishes it. Countries has no rows on the FX calendar in this public sample. Its exchange-rate observations use other calendars. Testing empty or equity-only payloads establishes minimum coverage only. The three added clocks passed 1,008 4H boundaries, 1,480 NY checks spanning DST and year-end, and six Sunday rollovers. Sending these rows alone through the real repair planner produced no job lookups or posts.
- **G9-02, G9-03 upheld after revision.** The first patch let an undated freeze set the new year's basis. Prior replay and carry now agree on valid, future, missing, malformed and pre-fill dates, unsorted marks and a null final R. Early SGT exits and missed orders count once. Date-only and 08:00 SGT conventions stand. Future freeze and exit details are hidden. This does not reconstruct earlier revisions of narrative text.
- **G9-07, G9-09 upheld.** Both twin comparisons must use inception R. A missing annual module now fails visibly. In combination with G10, a re-based Fable close is classified using the selected period's R.
- **G9-05, G9-10, G9-11 upheld with limits.** The volatility filter drops multi-day print gaps and can also omit holiday returns. The release pause belongs to legs sharing a clock. The export keeps failed tenor columns and distinguishes prior-source coverage from extraction. The 245-row checks per version are the existing G9 evidence, not a second workbook run.
- **G9-16 and G9-17 upheld.** In the [phone challenge](../../ui/README.md) the active History warning needed to stay in the scroller after delayed CSS as well as a delayed receipt. No change is required when it already fits. The [boundary replay](checks.txt) rejects a missing, future or pre-entry freeze without suppressing a valid earlier basis. The tests cover reversed mark order and both sides of the cut.
- **G9-13, G9-14, G9-15 retained as proposals.** The annual bridge, through-date rank and comparable coverage delta add context. A truncated sample remains subject to revisions. The full-history rank and tooltip-only count are intentional.

## G10

- **G10-01, G10-02, G10-03 upheld after revision.** `WHY: hedge for S92 · PENDING` stays pending. A broken next row cannot supply levels. Narrative MISSED and conditional VOID do not override a decision. Option, variance and combination headers are checked before ticker selection. Long-vol labels on a linear spot card and the checked-in forward basis survive. Coverage is limited to the tested grammar. No existing records were rewritten.
- **G10-04, G10-08, G10-10 upheld.** Deferred responses, a second read after eleven minutes, automatic same-day selection, explicit pins and filtered or empty editions distinguish cache defects from missing deliveries. Live delivery rates remain unknown.
- **G10-05, G10-06 upheld with scope correction.** `docs/weekly_review.md` lines 44–45 and 93 support the strict interior of ±0.10R for Fable linear closes. Opus and selected-period use are display choices. Independent books retain sign and exact-zero flat. Booked R is unchanged. Hourly linear exits and sleeve daily closes have separate rules.
- **G10-07 upheld after revision.** Future, malformed or missing hourly times cannot supply live R. A valid frozen touch remains eligible. Pre-fill, malformed, undated and future sleeve marks fail. The existing stale-hourly rule stands. No new weekly expiry was assumed.
- **G10-09 upheld after revision.** A heading containing ODDS BOARD could reach a second renderer. Tests now allow the scrubbed fallback only in owner mode. They exercise the view with fixtures and establish no claim about backend access controls.
- **G10-11, G10-12 upheld with wording correction.** The leading edition date takes precedence. Missing dates already returned null. A coincident UTC delivery day was a later reference in the subject. Impossible dates now fail. Encoded evidence and deadlines survive three variants and the rollover control passes.
- **G10-13, G10-14, G10-15, G10-16, G10-17 retained as proposals.** Expected deliveries, matched early outcomes, valuation coverage, matched speaker calls and revert tracking require explicit samples or new source context. The all-resolutions benchmark is valid for its existing sample.

## Offline reproduction

Run from the audit checkout with production files at pinned main, sibling fix checkouts, Node 24, jsdom under G10's tests directory and the project's Python environment.

```sh
node research/c06/challenge/g9g10/challenge.cjs . ../g9 ../g10
python -B research/c06/challenge/g9g10/health.py ../g9
node research/c06/g10/probe.cjs . | cmp - research/c06/g10/before.json
node research/c06/g10/probe.cjs ../g10 | cmp - research/c06/g10/after.json
```

The first two commands produced [checks.txt](checks.txt). Baseline failures are expected. The JS check merges the two app changes to stdout and uses the G9 annual helper. A fourth checkout argument can supply an integrated build. The combined checks cover marks and annual replay only. The two probe outputs matched byte for byte. G9's three focused JS suites passed 11 tests. The G10 parser, mark, feed and view suites passed 154 tests including the 23 C06 regressions.
