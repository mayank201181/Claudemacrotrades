# How the six tab scores combine

**Most coincidences are pairs.** Of 26,301 spaced observations on 122
instruments across 5,397 entry dates, 23,382 have two tabs, 2,730 have
three, 185 have four and four have five. Hybrid supplies a leg in 83.6%
of observations. Technicals plus Hybrid alone account for 9,457.
The sample is concentrated in those instruments and signal types.

The question is what happens **when multiple retained alerts coincide**. C13
stores measured winners, with each native cooldown already applied. A tab
that is missing from the archive on a given day has no vote. A quiet day,
a suppressed alert and an unavailable history can all produce that absence.
This limits what the comparison can say about the full dashboard.

[Combined results](combined.md) · [Market and sign map](crosswalk.md) ·
[Rebuild](combined.py) · [Tests](test_combined.py)

## Align the clocks before scoring

1. Start with every [C13](../c13/README.md) measurable reading on the six
   tabs, including scores below 60. The daily Technicals edition includes
   weekly studies. It shares one vote with 4H. Trend includes TM1. Take each
   Countries outcome on its own target, and each Hybrid leg individually.
   Exclude joint payoffs, Scanner, Moves and C14's additional CFTC changes.
2. Match the canonical market, **public observation date** and **eligible
   entry date**. All three have to agree. Use the [C14 release rules](../c14/sample.py),
   including CFTC publication dates and assumed national reporting lags.
   A holiday roll does not make yesterday's assessment a fresh score today.
   Both dates must fall between 1 January 2005 and 16 December 2026.
3. Within each tab keep its highest score. Opposite directions tied at that
   score abstain on sign and retain the score. For ties prefer a signed row
   and then the lower C13 event ID. Each tab has at most one vote however
   many indicators, thresholds or paired markets it supplies.
4. Choose the same outcome for all six methods. Prefer a daily close over
   an intraday bar, a session close over a reference fixing, then a direct
   quote over a reciprocal. Remaining ties use Trend, Technicals, Hybrid,
   Countries, CFTC and Analogs, in that order. If the 4H bar ends **later**
   than the chosen daily cut, enter at that completed bar. Check the mapped
   exchange schedule, including short sessions, with the desk clock as
   fallback. Use the noon New York H.10 fix, 14:15 Central European time for
   ECB crosses and 17:00 New York for spot FX. Both alerts and outcomes still
   inherit C13's dated-close convention. A Hybrid partner may have closed at
   a different time, and historical releases often lack an intraday timestamp.
   Local CPI uses the selected outcome map, including the reporting economy
   for a Countries anchor.
5. If different release dates roll to one entry day, prefer a genuine
   multi-tab observation, then the earliest public date. Freeze the first
   eligible reading per instrument and skip the next nine sessions on the
   selected tape, across all directions, score bands and weighting methods.
   Apply a separate clock to lone alerts as a benchmark. The two samples
   can have overlapping return windows. A C13 entry missing from a rolling
   calendar still proves a session, without requiring a replacement price.

The 615,097 eligible outcomes include 455,458 scores of 60 or more.
They yield **375,038** tab votes, with **524** opposing top-score ties.
An entry-date-only join would have produced **51,517** multi-tab
instrument-days before spacing. Requiring the same public date and one
observation per entry leaves **47,194**. That removes **4,323** apparent
coincidences, 8.4% of the simpler count.

The ten-session rule removes another 20,893 multi-tab observations.
All retained observations have a two-session path. Of those with multiple
tabs, 26,272 also have a five-session path. There are 100,870 separately
spaced single-tab benchmarks. Technicals contributes 5,293 daily, 1,733
weekly and 6,910 four-hour votes on multi-tab days. A four-hour close
supplies the common outcome in 136 cases. Trend includes 580 TM1 votes.

The clock match supports a dated study. It cannot certify intraday
execution. For example, 80 four-hour votes share a date with a daily
futures outcome. In five cases the bar ends at 17:00 New York on the entry
date, tying the CME session close. The daily quote can reflect an earlier
settlement. The source supplies no timestamp for that price.

## Attention level and direction

Write each present vote as score **s** and side **d** in the chosen outcome
quote. Outside CFTC use C13's direction field, including each individual
Hybrid strike and yield-adjusted TM1 transition. An extreme macro print keeps
C13's arithmetic sign in the mapped quote. Analogs and other direction-free
readings have **d = 0**.

For CFTC, use the **net long or short side of the winning group**. A surge
can still leave that group short. The [C13 replay](../c13/cftc.py) matched
all 8,909 winning groups, scores, directions, signals and release clocks.
The pinned chart and all three [CFTC report hashes](../c14/changes.md)
matched. The reported net side differs from the direction of the C13 alert
in **2,757 of 8,909** cases, including 429 of 782 surges. Before spacing,
the difference affects **417 of 1,574** multi-tab CFTC votes. After
spacing it affects **163 of 652**. Keep C13's original orientation for the
source excursion and catalyst checks. Only the derived net-side vote
enters the combined score. No raw position records accompany the results.

A reciprocal reverses the side. Use the original C13 return and risk in the
target quote throughout. Changing the favourable side exchanges the two
excursions and negates them. If there is no direction, use up for excursions
only, as in C13.

| Method | Attention level | Signed score |
| --- | --- | --- |
| Equal | Average of s over present tabs | Average of d × s |
| Count | Number of tabs with s ≥ 75 | Sum of d among those tabs |
| Max | Largest s | Largest s times the top tab's side. An unsigned top alone or opposite signed ties give zero. |
| Fitted | Weighted mean of s using the first-half coefficients | Weighted mean of d × s |
| Positioning | CFTC and Trend each get weight 3, others 1 | Same weights on d × s |
| Technical | Technicals and Analogs each get weight 3, others 1 | Same weights on d × s |

Keep unsigned contributors in the weight denominator. Renormalise over
present tabs. Use the sign of the signed score for continuation or reversal.
Group by the **attention level** in the original C13 bands, or 0, 1, 2
and 3+ for the count. The count records score breadth. Directional agreement
is a separate question.

- **Agree** requires at least two signed votes and a common sign (9,189).
- **Disagree** means that both signs occur (8,500).
- **One signed** and **unsigned** identify one or zero directional votes
  on a multi-tab day (8,371 and 241). **Single** denotes exactly one tab
  and uses only the equal-weight specification.

Those labels use all present tabs regardless of the score method. For
example, a high count can coexist with opposing signs. A method's signed
score can also cancel to zero. A zero side has no directional inference.
Only 65 observations reach a count of three or more scores of at least 75.
Of those, 22 agree, 38 disagree and five carry just one sign.

## First-half weights

Fit once, after the multi-tab clock is frozen, using only five-session
outcomes ending by 30 November 2015. This leaves December for publication.
Within each tab and date, average the hit indicator on its signed votes
against the shared path. Give a flat half a hit. Across **D** dates with
the sum of daily hit fractions **H**, set the weight to
**(H + 50) / (D − H + 50)**. This fixed symmetric prior limits the effect
of sparse histories. An entirely direction-free tab gets weight one.
Use these weights unchanged for public observation dates from 1 January
2016. There is no in-sample fitted series or regime-specific refit.

The coefficients are all within 3.4% of equal weight. The first half
contains 12,005 multi-tab observations before dropping the embargo and
unsigned votes. The second half has 14,296 observations.

| Tab | Votes across both halves | Signed fit observations | Fit dates | Weight |
| --- | ---: | ---: | ---: | ---: |
| Trend | 5,810 | 2,565 | 1,607 | 0.978505 |
| Technicals | 13,936 | 5,277 | 2,157 | 0.999417 |
| Hybrid | 21,987 | 10,052 | 2,387 | 1.033443 |
| Countries | 5,726 | 2,313 | 1,102 | 1.032002 |
| CFTC | 652 | 188 | 127 | 0.971056 |
| Analogs | 7,603 | 0 | 0 | 1.000000 |

## Catalyst evidence and audit keys

Keep the anchor's seven C14 flags when its direction matches. Otherwise use
another contributing winner only if its direction, C13 outcome tape, clock,
dates and CPI jurisdiction all match. The same source priority breaks ties.
Without such a row retain only the anchor's two calendar flags and mark the
other five unknown. In particular, an opposing turn cannot migrate from one
side of a disagreement to the other. A peer or change flag always describes
the selected original tab. There was no historical combined tab on which to
measure a new change.

Archived tags cover the extremes and part of the sub-60 population. Rebuild
the remaining sub-60 flags with C14's frozen calendar, pre-event price
features, peer scan and change overlay. Applying this procedure to all
**531,013** eligible six-tab outcomes with archived C14 tags reproduced
their observation dates and all seven indicators exactly. For equal
weights on multiple tabs, 20,064 observations use the anchor's evidence
and 1,908 use an aligned contributor. The remaining 4,329 have only the
two calendar fields available for assessment.

| File | How to audit it |
| --- | --- |
| `events.csv.gz` | One reading per method. `source_event` identifies the common C13 path. `map` identifies its market. `direction` and `signed_score` use its quote. `canonical_direction` is the sign on the common market map. `tag_event` identifies the C13 reading supplying tags. `tag_archived` marks archived flags, while `tag_mode` distinguishes original, aligned and calendar-only evidence. |
| `votes.csv.gz` | Join on `source_event` for all six C13 winner IDs. A zero ID means absent. Each `*_score` holds the winning tab score. Each `*_vote` holds its side after abstentions in the canonical quote, blank if absent. `cftc_basis` marks net-side votes. `conflicts` counts tab-level tied abstentions. `n_signed` counts votes after abstention. |
| `locks.csv.gz` | The C13 anchor ID before spacing, session gap from the last retained observation, eligibility for fitting and decision. A gap of −1 denotes the first reading or an unavailable calendar. |
| `weights.csv` | Signed first-half observations, distinct dates, sum of date-level hit fractions and frozen coefficients, by tab. |

With the extracted C13, C14, crosswalk and daily tapes under `ROOT`, run
from the repository root. The default CFTC cache is `$ROOT/cftc`. Use
`--report-cache` to choose an external scratch directory. For an offline
replay supply `--locks` with the archived spacing file alongside the matching
`votes.csv.gz`. This reads the derived net sides and needs no tape or report
download. Use `--audit-cftc` on the publisher replay to recheck all winners.
An independent offline replay and the audited publisher replay reproduced
the same four files byte for byte.

```sh
python -m research.c15.combined "$ROOT" "$ROOT/combo" --audit-tags --audit-cftc
python -m research.c15.combined "$ROOT" "$ROOT/offline" --locks "$ROOT/combo/locks.csv.gz"
python -m pytest --import-mode=importlib -q research/c15/test_combined.py
```
