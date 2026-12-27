# Equity source checks and reproduction

The [frozen methods](methods.md) control the grade. The scripts below retain the original clock, membership and 25 annual outcomes for that decision. Each supplementary calculation was committed before it ran. Its result is a sensitivity check on coverage or scale.

## Rebuild

Use a checkout with [the original D13 commit](https://github.com/mayank201181/Claudemacrotrades/tree/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13) available. Run the following commands from the repository root with Python, pandas, NumPy, SciPy, openpyxl, matplotlib and exchange_calendars 4.13.4. Set `CALENDAR_PYTHON` to the interpreter containing exchange_calendars if it differs from the main interpreter.

```sh
OPENBLAS_NUM_THREADS=1 python -B research/d13b/equity/study.py
python -B research/d13b/equity/verify.py
python -B research/d13b/equity/range_support.py
python -B research/d13b/equity/calendar_recheck.py
python -B research/d13b/equity/early_calendar.py
python -B research/d13b/equity/control_balance.py
```

The first command reads the pinned scan tables and downloads public inputs to the ignored local cache. The scripts check hash and URL before cache reuse. A fresh download of the same URL can differ, especially for Yahoo, TWSE and AQR. Compare [primary](sources.csv), [range](range_sources.csv), [calendar](calendar_sources.csv) and [early](early_sources.csv) receipts before interpreting a difference. Only the CSV outputs, chart, analysis code and notes are distributed.

## How far can the control sample reproduce the strong-dollar years?

The [original pairs](matched.csv) assigned distinct years and left a 7.11-point difference in prior world returns. The supplementary [weighting check](control_balance.py) keeps all 25 outcomes and the original rule. It uses the same pre-January covariates and makes no change to the grade.

- The [balanced column](control_balance.csv) minimizes the sum of squared weights subject to a unit sum, nonnegative weights and exact agreement on all three group means. Its inverse sum of squared weights is 7.325 effective controls. The largest weight is 22.6% in 2007. The code also checks the optimality conditions.
- For each strong-dollar January, test whether any such nonnegative weights match its own three values simultaneously. Only three lie inside the convex hull of the 15 controls. A year just outside this set can still have a near neighbour.
- The final two columns minimize and maximize the reversal rate under those same group constraints. They use January outcomes explicitly and show the attainable limits of 0% and 100%. They are neither pre-January predictions nor confidence bounds. Matching the means alone cannot establish a distinct causal dollar effect.

## Ranges

- The [original excursion ledger](excursions.csv) uses complete 20-session high–low histories. [Additional checks](range_support.csv) retain all dates and case identifiers, including controls. Two archived daily records agree on the missing 20 Dec 2010 Shanghai high, low and close, as well as neighbouring closes. That gives an eighth complete range for the ten primary high-dollar cases.
- A range here sums each basket’s average daily high minus low, scaled by the entry price of each constituent. The combined range gives an envelope over two asynchronous legs. For an individual missing high–low contribution, the lower bound is zero. The original divisor stays at 20 sessions times the number of names per leg. The resulting floor on the envelope gives a ceiling on the absolute excursion multiple. See [unpriced bars](range_gaps.csv).
- For January 1998, the ASX 200 series supplies no usable high and low before 3 Apr 2000. For January 2010, the primary SMI and Euro Stoxx 50 series repeat closes on both 24 and 31 Dec 2009. The Swiss archives omit both dates. An alternate Euro Stoxx 50 source prints a different 31 Dec close. A measured high–low range cannot be inferred from these repeated levels. The ranges from the most recent 20 usable bars and the 20 prior complete absolute close-to-close moves appear in separate fields where available.
- The USD check applies the daily reference rate to both the high and the low. It omits intraday currency variation. Monthly AQR files have no daily prices. The Fed broad-dollar test uses the local-index paths keyed by year.

## Calendar reconstruction after 1994

The [audit](calendar_audit.csv) aligns D13 and the alternate count on identical January years. Read positive and negative terminal spreads as winners ahead and behind. Adverse and favourable moves use the opposite sign, as in the main path table. The [alternate legs](calendar_members.csv) split the prior December-to-December formation period from the forward window for each affected year. [Counts](calendar_counts.csv) also hold D13’s 25 eligible years fixed so a change in coverage can be separated from a change in exit date. The `lower_rate` and `upper_rate` columns assign every missing high-dollar case a miss or a hit.

| Year | What changed | Qualification |
|---|---|---|
| 1995 | Two Paris date lists move directly from 30 Dec 1994 to 3 Jan 1995. The adjacent closes match D13 to one-decimal precision. | Assume 2 Jan closed. Also test open. |
| 1996 | Nikkei’s January and February records establish 19 January sessions. | Publisher dates replace blank rows. |
| 1997 | A [Singapore holiday calendar](https://raw.githubusercontent.com/jeickmeier/finstack-quant/24490be1cb2188fbc2b57212ef710a95d83fbc16/finstack-quant/core/data/calendars/sgsi.json) citing the Elections Department identifies 2 Jan as polling day. | A civil holiday calendar leaves exchange status uncertain. Also test open. |
| 2000 | Two public date lists each for SMI and Jakarta agree on the gaps. Shanghai’s post-holiday twentieth close falls on 14 Feb. | Test 3 Jan in Zurich and 3, 7, 10 Jan in Jakarta both ways. One Swiss archive has a conflicting 18 Jan level. Keep the primary mark supported by the second archive. |
| 2001 | Shanghai’s Lunar New Year gap breaches the original 14-day filter. | The XSHG calendar and two archived histories agree on session dates. |
| 2009 | TWSE has 10 and 17 Jan Saturday sessions. Shanghai’s January ends early for the holiday. | Including the Saturdays changes the spread by about 0.20 points while keeping its sign. |
| 2012 | Archived OHLCV supplies 2 Jan for CAC 40 and Bovespa. TWSE supplies Saturday 4 Feb. | Three Paris sources agree. The Brazilian archive differs by one point on the following close. Only the missing bar is supplied. |
| 2015 | Two Euro Stoxx 50 histories agree on both 31 Dec marks and 2 and 6 Jan prices. | Re-ranking with the December closes leaves the index in slot 15. |
| 2016, 2025 | TWSE reports Saturday 30 Jan 2016 and a final 22 Jan 2025 print. | The last print of the official month replaces the stale-date exclusion at January-end. |

An archived series can share its upstream feed with another archive. Agreement on sessions is weaker evidence than an exchange notice. For 1995, 1997 and 2000, the [scenario ledger](calendar_scenarios.csv) enumerates all disputed open/closed choices within each year. Each possible twentieth close has a price. No missing intermediate price enters those endpoint calculations. Excursions in the audit use the displayed closure assumptions only.

## Before 1995

The [supplementary sample](early_counts.csv) keeps the 20-index roster, minimum six names and DXY convention. In the available histories at most five names can qualify before 1988. The [Nikkei publisher records](early_sources.csv) give prior December closes including Saturdays, January and February sessions and the extra November bars needed for a 20-day scale. Other markets use reported closes with blanks dropped. Retain the original maximum ages and gaps. This can change both membership and timing if a real session is missing. [Name-level data](early_members.csv) flag empty labels on the primary tape. [Annual results](early_events.csv) include scales and bounds.

- A [calendar cross-check](https://github.com/vacanza/holidays/tree/v0.110/holidays/countries) using Python holidays 0.110 dates Singapore’s Lunar New Year weekend to 27–28 Jan 1990. It does not establish Monday observance before 1998. Both the strict original roster and the wider available-close roster therefore have explicit [break-even prices](early_disputed.csv) for the unobserved 29 Jan print if the exchange opened. A blank result is left missing.
- The Indonesian civil calendar places Isra Mi’raj on 10 Jan 1994. Counting the Jakarta blank as a trading day instead of a holiday changes its exit from 31 to 28 Jan. Both prices are observed. In the wider roster the spread moves from −7.20 to −7.18 percentage points. These checks leave the country ETF fallback and all statistical tests unchanged.
