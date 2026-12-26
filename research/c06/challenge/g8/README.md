# G8 independent challenge

Reviewed the production paths at `6ca027b` and the draft at `d03aa84`, then repeated the same controls at `e66d2e5` on the A69 base. The first draft still admitted partial January totals, kept undated FX prose in older payloads and treated seven-day postings indexes as single-day readings. The revised draft passed those checks. All 71 dates match the inventory. All 57 Alt series met their stated age limits and all 14 Asia series matched the calendar at build time. This does not establish what became available between builds or from blocked publishers.

| ID | Disposition |
|---|---|
| G8-01 | Upheld. Two consecutive simulated FX failures retained the last dated panel with a warning. Changed input and closure controls both invalidated the carry. Recovery included the new print. The new state exports no raw quote map. Old public history is unchanged. |
| G8-02 | Upheld. All 17 absent Saturdays straddle years. Artificial signed fields on those exact periods passed 17/17 after the fix and 0/17 before. Publisher values come from the separate MOF check in `../../g8/flows.json`. |
| G8-03 | Upheld as a chart error. Reading the rendered SVG put 770 of 3,071 nonzero points across the guide on main and zero across on the draft. Four tiny readings round onto the guide. The published totals reconcile. |
| G8-04 | Upheld after revision. A movable Easter fixture matches the full comparator-date screen. Each of ten trailing postings series now excludes six previously eligible endpoints. EIA workbook results are separate from the blocked release table. |
| G8-05 | Upheld. All 42 older daily overlays drew an excluded label. The revised site suppresses all 42. Season-year filtering differs intentionally from the exact percentile cutoff dates. |
| G8-06 | Upheld after revision. A blank Hong Kong day no longer counts as zero. A true zero survives. Zero bases, incomplete months and moves from flat are tested separately. Partial control-point coverage cannot be inferred. No live incidence established. |
| G8-07 | Upheld after revision. All 33 gap fixtures withhold the affected comparison. A missing ordinary Treasury weekday invalidates that week and both rolling comparisons spanning it. Reported holiday receipts count. A Friday holiday can end on Thursday once Friday arrives. Ad hoc closures outside the federal calendar can still cost a week of coverage. |
| G8-08 | Upheld. All eleven level rows now show a level rank and the correct point unit. All 57 dates remain visible. |
| G8-09 | Upheld after revision. Seven daily endpoints were earlier than the flow date. All twelve undated legacy claims are suppressed. The NY cutoff passed 208 checks across both DST offsets. Fourteen valid aliases passed and fourteen wrong-symbol or interval controls failed closed. |
| G8-10 | Upheld for fixtures. The pinned TWSE report includes both foreign legs. Interior no-record days treated as closures remain a stated convention. An expected terminal no-record day must stay overdue. |
| G8-11 | Upheld after revision. Independent conversions, all three sums and new short ranks match for 14 rows. The draft retains eight complete YTD controls and rejects all eight truncated starts. The legacy unsupported Philippine YTD claim is hidden. |
| G8-12 | Upheld. The backlog counts weeks. Five panels expose historical gaps. Those holes limit rank coverage without establishing that the latest release was late. |
| G8-13 | Upheld as an open parser risk. Valid signed equity and debt subtotals survive. Both malformed controls become zero and the artificial omitted report creates no gap. The 712 cached rows have no zero subtotals or native/USD sign conflicts. Eighteen differences from XNSE can reflect reporting holidays. No live omission is proven. |
| G8-14 | Upheld as a documentation and coverage gap. Twelve tags are absent. Exports comprise 26 economies and a world aggregate. |
| G8-15 | Keep as a proposal. Counts at serial passages can overlap. Matched vessel types, periods and separate tonnage are needed. |
| G8-16 | Keep as a proposal. Turnover must cover the same venues and dates as net purchases. Public PSE, HK and Vietnam arithmetic controls passed, without independent publisher confirmation. |
| G8-17 | Keep as a proposal. Independent pandas alignment reproduces 24 of 24 phase correlations for the two cited pairs. The sample lacks first-release vintages and cannot establish a predictive lead. |
| G8-18 | Keep as a convention and proposal. Reused dates recur in 91 US and 54 Asian shipping windows. Per-day alignment is documented. No replacement calendar is justified by those counts alone. |

## Reproduction

Run from the audit checkout with `C06_CACHE` pointing at the existing pinned public cache outside the checkout. Use the workflow versions of `holidays` (0.111) and pandas (2.2.3), plus jsdom under `tests`. The checks call no services. Counts in `before.json`, `after.json` and `render.json` are aggregate only. The Python regression suites passed 27 baseline and 57 draft tests before #611. The [compatibility replay](../../g8/compatibility.json) includes its ten new series. The final draft passed 70 Python cases including those later tests. The pinned challenge outputs reproduced without changes. The SVG checks use jsdom and do not measure physical screen layout.

```sh
python -B research/c06/challenge/g8/challenge.py .
python -B research/c06/challenge/g8/challenge.py ../g8
node research/c06/challenge/g8/render.cjs . ../g8
```
