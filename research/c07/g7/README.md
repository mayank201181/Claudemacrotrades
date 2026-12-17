# G7 · CFTC and Positioning

Run from the root with the dashboard test environment and jsdom under tests/node_modules.
The replay downloads the three futures-only Socrata files from the CFTC and writes only the normal derived publisher output.

```sh
python -m pytest -q --import-mode=importlib tests/test_cftc*.py research/c06/test_g7_cftc.py research/c07/g7 scripts/bundle/test_bundle.py
python -m research.c07.g7.spot --out /tmp/cot
export C07_COT=/tmp/cot/cftc.json
export C07_TREASURY=/tmp/cot/ust.csv
curl -fLsS 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv' -o "$C07_TREASURY"
node --test research/c07/g7/*.test.cjs research/c06/g7_tabs.cjs
node research/c07/g7/phone.cjs /tmp/cot
```

The optional Chromium executable override is `CHROMIUM_PATH`. Run `python -m research.c07.g7.clocks` with
holidays 0.111 and exchange-calendars for the extra closures when the existing Positioning calendar is extended.

- **G7-17.** Both deltas use the published baselines. Long and short ranks compare each signed change
  with the previous 156 calendar weeks, taking each week's last report and its nearest 4–10 day
  baseline. Midranks require 125 valid prior changes. Spreading has its own delta where reported.
  Net/OI is decomposed at full precision as Δnet / prior OI plus current net × Δ(1/OI).
  Missing outright legs or unmatched OI suppress that window. Components can differ by rounding.
- **G7-18.** Take the latest exact release date of each ISO week across markets. A joint comparison
  needs all 156 observations on those dates, including matching Legacy OI. Roll both ends back four
  weeks for the prior rank spread. The desk pack and bundle show at most one current non-Treasury comparison.
- **G7-20.** USD 240741 and JPY 240743 are distinct CME contracts. Availability and levered-fund
  coverage are checked separately. Only common dates enter the OI medians. Require 125 of 156 common
  weeks including the current release for paired ranks. Each table row retains its own history.
- **G7-19.** The existing detail RPC supplies a daily price array. Both changes are derived in the
  displayed quote using exact dates. No resampling, inversion or fallback to the next available bar.
  The first session must end strictly after [scheduled release](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm).
  Confirmation times are unavailable. The first leg includes the interval from release to the first close.
  Missing endpoints, mismatched series and premature receipts get an explicit message. No new RPC.

## Close conventions

New York time. The checked-in event library documents Fed H.10 noon, cash equities, gold and
[Treasury CMT](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology).
US cash indices use the regular equity session with early closes. The CMT observation at approximately
15:30 is excluded on a 15:30 release day. The existing daily data do not carry individual tick timestamps.
For [COMEX copper](https://www.cmegroup.com/content/dam/cmegroup/market-regulation/rule-filings/2023/8/23-170_APPAB.pdf)
and [NYMEX oil and gas](https://www.cmegroup.com/trading/energy/files/NYMEX_Energy_Futures_Daily_Settlement_Procedure.pdf),
the page explicitly labels the settlement clock assumption. No futures price is substituted for the displayed quote.
Tests replay the public 8 December 2026 COT reading and Treasury's daily data either side of its scheduled
11 December publication. Private ingestion and individual release instants are unverified.
