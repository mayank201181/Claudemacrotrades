# Rules worth checking separately

Descriptive selections from this scan. No confirmation test has been run.

## 1. US jobs • a small headline against two stronger signals

Freeze the initial 08:30 New York payroll, unemployment and monthly earnings releases against their own last pre-release archived forecasts. Require 0 < absolute payroll surprise < 50k, a nonzero unemployment surprise of the same algebraic sign as the payroll surprise, and a nonzero earnings surprise of the opposite sign. Use the price of the same active two-year Treasury future at the last completed bar before 08:30 and at 09:30 New York. Require all twelve five-minute bars. Count price up on a payroll beat or down on a miss, flats as failures. Compare with **every** nonzero payroll gap below 50k with the same eligible quotes. No Fed filter. Report size in 1/128 and direction. [Observed cases](details/t04_small_dual.csv).

## 2. US manufacturing • gold in the opening half-hour

Freeze the first scheduled ISM manufacturing release, 10:00 New York. Use the first headline and prices-paid actuals against separate pre-release forecasts. Require a strictly positive headline gap and a strictly negative prices gap, with both quotes available. Use one gold spot feed per window, last price before release through 10:30 New York. Count declines, flats as failures. Compare with all other headline beats on the same clock and all eligible announcements. Exclude ambiguous or corrected release clocks according to the dated calendar before examining prices. Do not vary the endpoint or add an employment filter. [Event ledger](details/t02_events.csv).

## 3. Japanese 10y auctions • post-hike concession and persistence

Take each regular 10y JGB auction in the MOF calendar, including reopenings. Require a BoJ policy rate increase announced in the interval from exactly two calendar months before the sale through the previous day. Use the MOF 10-year constant-maturity yield on the prior Tokyo close, sale day and second subsequent Tokyo close. Count a strictly higher yield from the prior close to sale day. Report the same measure through the second subsequent close separately, without conditioning on the sale-day sign. Require all closes. Benchmark each endpoint against all regular 10y auctions with those marks. Keep all months and cluster by the relevant rate decision. [Auction ledger](details/t11_auctions.csv).
