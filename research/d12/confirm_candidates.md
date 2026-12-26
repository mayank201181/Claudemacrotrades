# Three rules to confirm

The scan selected these comparisons. No confirmatory test has been run. Freeze one outcome per item and leave unavailable observations unscored.

## 1. ISM manufacturing misses and the first hour in US 10y

- **Condition** · Scheduled 10:00 New York manufacturing PMI, all release months. Use the first actual less ForexFactory consensus, divided by the sample SD of all strictly earlier monthly errors since January 2007, minimum two. Include z ≤ −1. Ordinary controls have −1 < z < 1.
- **Outcome** · Fraction with lower US 10y cash yield from the last completed bar immediately before 10:00 to 11:00 NY. Require both endpoints on the same cash series. Ties are not declines. Keep daily closes out of this comparison.
- **Question** · Is the decline frequency higher than on ordinary releases? [9/9 vs 34/75 ordinary and 48/95 all](tables/t7_groups.csv). Four misses occurred in 2019. Two were January observations.

## 2. A weak December in Brent and Nifty’s first five sessions

- **Condition** · The nearby Brent futures close on the last December session is at least 5% below its last November close. Use one unadjusted CO1 convention for both endpoints. No provisional price qualifies. The live Yahoo reading only indicates proximity.
- **Outcome** · Fraction of years in which the Nifty 50 price index closes below the last December close on the fifth actual NSE session of the new year, including special sessions. Ties are not declines.
- **Question** · Is the decline frequency higher than for all January starts? [7/7 vs 12/25](tables/t5_windows.csv). The early history uses a separate nearby archive. The 2026 December close is still unknown.

## 3. Thai customs deficit surprises and USDTHB move size

- **Condition** · A negative customs balance and actual less published consensus in USD bn ≤ −1 prior sample SD. Use the [frozen survey sequence](tables/t3_method.md), minimum two earlier dated errors, then TradingView’s pre-release MOC series. Ordinary controls include both signs within one SD.
- **Outcome** · Median absolute simple percentage change in USDTHB from the last completed quote in the ten minutes through publication to 17:00 NY on the next FX session. Require valid release-day and following closes. Exclude frozen holiday indications.
- **Question** · Is that median larger than on ordinary releases? [0.454% on 19 misses vs 0.221% on 85 ordinary releases and 0.271% on all 130](tables/t3_summary.csv). The interval includes other news and the survey source changes in 2026.
