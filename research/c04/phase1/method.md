# Reading the atlas

All comparisons describe paths and subsequent historical closes. The counts summarize the five selected episodes. They cannot establish how a selection rule would have performed in real time. No outcome-based screen, holdout, placebo or significance grid was run.

## Selection

- Use all clean observed sessions in [coverage](coverage.csv). For spot FX only 24 complete hourly observations spanning 17:00 New York to 17:00 New York qualify, including Sunday to Monday. No daily Yahoo spot FX, forward fills, synthetic crosses or guessed closes. DXY is a separate exchange index. Daily returns on intentionally sparse quotes can span more than one weekday. A gap greater than 14 calendar days starts a new segment.
- For the six-market comparison take the intersection of printed dates before calculating returns, volatility or horizons. The same historical date applies to all legs. Trading hours differ. SPX cash and FX end at different times. The [overnight comparison](divergence_now.md) has a separate synchronized clock.
- A window of *w* sessions contains *w* changes and *w* + 1 closes. Compare 20, 60, 120, 250 and the last major turn. An objective turn is the latest high or low among the ten observations on either side of it, with at least three daily volatility units of approach and subsequent reversal within those two halves. Require both ten-session halves to have elapsed, and search up to 504 sessions back. The basket takes the age of the common-date SPX turn. Search every equally long historical path, irrespective of its own turning date or month.
- For a candidate endpoint *j*, its entire lookback and its next 60 sessions must form one segment. The last subsequent close must strictly precede both the current window start and the start of its 60-return volatility calculation. This stricter separation affects short windows. No future move enters distance or ranking. Choose the nearest endpoint, then the nearest at least 60 observed sessions from every previous pick, up to five. Break exact ties by earlier date. Forward returns do not overlap within a group. Long historical lookbacks can overlap. The same dates often recur in adjacent window lengths, assets and metrics.
- Missing windows, empty searches and shorter histories are retained in [search coverage](search_coverage.csv). A stale comparison is dated to its own last observed session. The available-date filter does not make old data current.

## Three views

Use the sample standard deviation *s* of the last 60 daily arithmetic percent changes at **each** endpoint, or daily bp differences for yields and slopes. For a level *P*, the point *i* sessions before endpoint *j* is 100 × (P[j−i] − P[j]) / |P[j]| / s, or the yield difference in bp divided by s. The historical continuation keeps that same denominator. A missing or zero volatility disqualifies the endpoint.

|Code|Rank and meaning|
|---|---|
|vol|Root mean square separation of these rebased paths. The size and ordering of swings matter. This is the default PNG and paragraph.|
|shape|One minus Pearson correlation. If both paths are demeaned and divided by their population standard deviations, Euclidean distance equals √(2 × (w + 1) × (1 − ρ)). The two shape rankings therefore coincide. Both numbers are shown, with only one set of episodes. Unlike vol, shape discards amplitude.|
|dtw|Endpoint-constrained dynamic time warping on the volatility-adjusted paths. Minimize total squared differences with diagonal, vertical or horizontal unit steps, then divide by w + 1 and take the square root. The admissible lead or lag is floor(w/10), bounded to 1–5 sessions. The paths shown have their original dates, with no warping of the visual.|

For the basket, average squared differences across the six legs before accumulating distance, or average correlations for shape. DTW uses one timing alignment across all legs. The exhaustive implementation reverses the path at the endpoint. Prefix sums and a banded dynamic program evaluate many lengths together without a shortlist or future data. The closest available path can still fit poorly.

## Reading the columns

- **next_h** is the signed closing move from the historical endpoint to *h* sessions later, in % or bp. Positive US2Y10Y means steeper. **next_h_vol** divides by s × √h. A move in the chart itself uses daily s, so the two scales differ by √h.
- **min_h**, **max_h** are extrema relative to entry. **drawdown_h** is the largest closing peak-to-later-trough loss within that interval, signed negative. **runup_h** is the largest trough-to-later-peak gain. Include day 0. A rate uses straight differences. A price uses the intervening running extreme as the base, except when a price is nonpositive, when excursions use the absolute endpoint as the common denominator. The drawdown_basis field identifies this exception. These are close-to-close excursions.
- **backdrop** combines Fed and ECB phase, retrospective US recession status, then a dated context line. Use a [catalogued event](../landmarks.csv) in the prior 30 days first. When absent, label any event on the same day or in the following 21 calendar days as retrospective. Otherwise use a preceding event within 120 days, the prior Fed change within a year or the instrument’s own recent move and range position. These annotations are attached after selection. It is a chronological reference. No attribution to a particular news event is implied. See [policy clocks and proxies](../backdrop_notes.md).
- **[Single-market spreads](analogs_spread.csv)** and **[basket spreads](basket_spread.csv)** give up, down, flat, median, low, high and excursion statistics. Dates in the basket are shared observations. Do not add the six legs as six votes.

[FX](../fx_notes.md) · [Equities, commodities and dollar index](../cash_notes.md) · [Rates](../rates_notes.md) · [Retrieval receipts](sources.csv.gz) · [Current summary](analogs_now.md)
