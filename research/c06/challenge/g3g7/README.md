# G3 and G7 challenge

Compared pinned main `6ca027b` with Analogs `8241fa3` and CFTC `a2dbda5`. Used cached public files, code and synthetic inputs. No private queries or service calls. Counts below describe checks and coverage.

## G3

- **G3-01 upheld.** [Fifteen input clocks](anchors.jsonl) across a year boundary and two possible fallback months gained their actual dates. All state dates stayed intact. The H.15 lag uses the Treasury clock as a comparison, with publication timing disclosed.
- **G3-02 upheld on fixtures.** Of 63 tests around the 14-day continuity rule and 60-session spacing, 36 failed on main and none failed on the draft. The existing edition had no such SPX break.
- **G3-03 upheld as terminology.** Inverse volatility can give unequal variance shares. [All 11 available outright yields](duration.jsonl) passed common-calendar, bond sign, target and edited-duration checks. The 27 available curves and volatility indices remained ineligible for sizing. Across 66 paths including three short tails, resizing preserved equal-vol paths. At fixed exposure, each duration edit scaled the bond contribution proportionally.
- **G3-04 upheld.** Basket Shape compares the mean across legs. Changing the displayed market preserves the score. The single-asset label stays singular.
- **G3-05 upheld.** Colour alone did not identify same-date issuers. Five filing panels now distinguish issuers and add comparisons for all 34 populated cells. The checked-in extracts establish arithmetic only.
- **G3-06 and G3-07 are conventions.** Nine Shiller references intentionally use an earlier month. The regular cutoff on short sessions delays admission. Neither warrants changing observations or ranks.
- **G3-08 retained.** The 75 basket appearances and 48 distinct endpoints are for the standard 60-session continuation. An overlapping interval does not constitute another independent episode.
- **G3-09 retained.** Per-leg rescaling preserves individual target volatilities. The remaining covariance differences in [five matches](../../g3/diagnostics.json) justify a separate comparison.
- **G3-10 retained.** Contribution and omission tests must hold the eligible months fixed, or the candidate pool changes along with the weights.

## G7

- **G7-01 upheld.** A late Legacy row left 28 prior statistics on two synthetic markets. All were withheld after the fix. When the primary feed lags, Legacy stays aligned to the older primary date. [Seventy switch checks](windows.jsonl) passed both versions. Weekly ranks sample the latest report per ISO week. The nearest-seven-day change may use a different report from the prior weekly endpoint. The later [real release](../../g7/release.md) had two different partial states. Checking the final API fields against three independent file downloads ruled out a field-mapping error. The brief interval falls before the dashboard’s normal scheduled run.
- **G7-02 and G7-08 upheld after revision.** NKY had a current report after a 280-day gap. A synthetic missing week before the oldest of 156 consecutive levels still affected 156 changes, which require 157 levels. The draft now identifies a 158-week span. The [flow count](release.jsonl) dropped from one to zero while both complete net counts stayed at one.
- **G7-03 and G7-11 upheld after revision.** Checking on initial render missed parked tabs. Across the release boundary both the visible timer and resume event now clear the prior current claim and stale standout. Expired or unverified cached boards withhold counts.
- **G7-04 upheld.** A top-decile reading need not set a record. The checked-in full-history test permits ties. No cached producer text was rewritten.
- **G7-05 upheld with a limit.** A synthetic 126 observations occupied 125 weeks despite plausible four-report lags. Matching detail now withdraws the row's summary signal and comparisons, including on refresh of the same snapshot. Hidden duplicates cannot be ruled out before the detail is read. Live private sampling remains unverified.
- **G7-06 and G7-13 upheld.** A date match cannot catch a revised terminal value. The renderers reject inconsistent endpoints. Matching endpoints do not establish identical historical revisions.
- **G7-07 upheld after revision.** A missing print differs from zero OI. An internal OI gap left 156 valid observations over 157 weeks. The new OI and net/OI spans flag it separately. No such internal hole appeared in the pinned history.
- **G7-09 and G7-10 upheld.** The grace period starts at the first missed release. Replaying 219 boundaries per runtime matched all listed release times. The old summer cutoff was conservative. The holiday page does not establish a separate 23 December position report.
- **G7-12 upheld for regular sessions.** Singapore midnight precedes US close. The cutoff uses regular US hours. Early closes can delay a flag.
- **G7-14 upheld.** The all-history rank has a minimum count and no ten-year cutoff. Drivers' 157-point cap belongs to G6's fix. The original used the download buffer.
- **G7-15 and G7-16 are visibility conventions.** The original header or later column supplied a date. The first cell now keeps it visible at phone width.
- **G7-17 retained.** Historical gross changes require separate long and short observations. A net series cannot identify them.
- **G7-18 retained.** The financial contracts overlap. Legacy and TFF categories cannot be added together.
- **G7-19 retained.** The compact price-since field omits the endpoint date available in detail. This is a disclosure limitation. Distinguishing scheduled and observed publication requires time evidence.
- **G7-20 retained.** The USD and yen Nikkei series have distinct contract units and availability. Keep independent coverage thresholds.

## Offline replay

From the research checkout, set `C06_CACHE` to the pinned public cache including Analogs assets. The sibling checkouts need the listed draft commits and their git history. Node needs jsdom under the G7 tests directory.

```sh
d=research/c06/challenge/g3g7
python -B "$d/anchors.py" ../g3 | cmp - "$d/anchors.jsonl"
node "$d/duration.cjs" ../g3 | cmp - "$d/duration.jsonl"
python -B "$d/windows.py" ../g7 | cmp - "$d/windows.jsonl"
node "$d/release.cjs" ../g7 | cmp - "$d/release.jsonl"
```

The window replay reconstructs past net histories in memory. Earlier gross splits are synthetic. Latest gross splits are public. All 185 groups and every chart series matched the pinned fields. The last jsdom replay checks identical sparse metadata against each renderer. G7 focused tests passed 32 Python and 20 JS cases. G3 passed 79 Python and 10 JS cases. The original offline Chromium outputs matched byte for byte at 390 and 320 px for G3 and in both themes at 390 px for G7.
