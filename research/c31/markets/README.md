# Market inputs for C31

**Only six of 704 dong observations have a fresh last hour.** A flat VND mark can reflect the feed. It is weak evidence of absorption. KRW and TWD have much better clocks, but the New York histories used here also begin only in March 2024. HKD and JPY have earlier intraday coverage. The separate [local bond histories](../rates/README.md) have their own start dates, changes of benchmark and publication limits.

All 56 named series have usable OHLC observations. The [coverage ledger](coverage.csv) counts market sessions, before any event or match filter. These are correlated market observations, never independent flow cases. The table excludes the six supplemental markets, the seven local rate files and 30,407 London proxy rows.

| Named universe | Markets | Closes | Complete OHLC | Big / valid z through 2018 | Big / valid z from 2019 |
|---|---:|---:|---:|---:|---:|
| Dollar FX | 21 | 90,474 | 90,173 | 3,731 / 55,497 | 2,423 / 33,802 |
| Sovereign yields | 9 | 60,987 | 34,762 | 2,788 / 42,622 | 1,178 / 17,751 |
| Equity indices | 18 | 119,271 | 115,198 | 5,710 / 81,797 | 2,510 / 34,895 |
| Commodities | 7 | 39,611 | 36,551 | 1,799 / 25,328 | 970 / 14,107 |
| VIX | 1 | 6,789 | 6,789 | 358 / 4,757 | 156 / 2,010 |
| **Total** | **56** | **317,132** | **283,473** | **14,386 / 210,001** | **7,237 / 102,565** |

## Rebuild and check

Use the project environment from the repository root. This edition uses Python 3.12.14, NumPy 2.3.5, pandas 2.2.3, requests 2.32.3, holidays 0.111, exchange_calendars 4.13.4, openpyxl 3.1.5, xlrd 2.0.1 and pytest 9.2.0. The pinned readers import QuantLib 1.44 through the repository’s calendar module. Full acquisition also uses pyarrow 27.0.0 for the THB and MXN archives. Keep the work directory outside the checkout.

```sh
WORK=/workspace/scratch/c31
python -m pytest -q research/c31/markets
python -m research.c31.markets.acquire --work "$WORK" --core --verify
python -m research.c31.markets.acquire --work "$WORK" --verify
python -m research.c31.markets.verify --work "$WORK"
```

- The compact command rebuilds 18 tab series. The full command rebuilds the 56 named markets plus HKD, VND, KOSDAQ, PSEi, VN Index and SOX. Both omit seven separate sovereign feeds supplied by `research.c31.rates`. The [tab builder](../build_flows_stats.py) calls both compact routes.
- Acquisition alone writes `WORK/panel` daily files and `WORK/markets` source caches. Use `--verify` to compare with the published edition. Only `--publish` writes the CSV ledgers here. The last command checks a complete local capture offline, including actual futures splices, raw bodies and normalized files. Add `--core` there for just the 18 compact files.
- [Pinned code](pinned.py) reads only eight source modules from [C28 at 094c4b9](https://github.com/mayank201181/Claudemacrotrades/tree/094c4b9e114c2d076da24462e370964c656d7b98/research/c28/code), using Git objects or the same revision on GitHub. All eight hashes must match before import. The readers reuse [Technicals](../../../technicals/feeds.py), [Analogs](../../../analogs/markets.py), [rates](../../../analogs/rates.py) and the Hybrid candle guards on main. [C18](https://github.com/mayank201181/Claudemacrotrades/tree/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18) and [C32](https://github.com/mayank201181/Claudemacrotrades/tree/ac78c7f307e1a3b92c0ea07f194fbfb9f9f507fd/research/c32) supplied additional public source paths and timestamp conventions.
- The [source register](sources.csv) records 382 URLs, retrieval times in UTC and SHA-256 digests. This edition passed the offline checks against all 382 captures and 62 normalized files. A later matching download can have a different retrieval time. Vendor revisions, expired contracts and rolling hourly windows can prevent an exact redownload. In that case exact replay needs the saved capture. The prices, hourly files and cached responses stay outside Git.

## What the dates mean

- [Coverage](coverage.csv) gives the first and last source dates, the first admissible date, counts before and after the FX clock filter, clean OHLC counts, scale floors, early and late counts of valid z and big days, and the normalized file hash. `lag_calendar_days` counts from Friday 25 December 2026 and includes ordinary closures. FX and spot gold end on Thursday 24 December. Tokyo and Shanghai can include Friday.
- [Segments](segments.csv) restarts at a new source or a step over seven calendar days. [Clocks](clocks.csv) gives the order for 15 January and 15 July 2026. Smaller `jan_order` or `jul_order` is earlier. Ties imply no precedence. Minutes are measured from UTC midnight of the session label, including the previous day for London midnight during BST. Early exchange closures retain the conservative ordinary-session time. Tokyo and Seoul use the modern later close throughout.
- A clock is a completion convention. It cannot establish the minute a vendor disseminated an archived daily quote. The study uses a later local close for entry and a separate release gate for the flow. Japan's [MoF](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) marks the constant-maturity curve at 15:00 Tokyo and normally publishes it at 09:30 the next business morning. The file preserves the market date and sets `available` to the following XJPX banking date for this segment. Cash benchmark rows use their market date.
- US 2Y, UK 10Y and Australian 10Y serve only as ex post responses in the broad panel. Their official segments follow [Treasury evening, BoE next-business-day and RBA weekly publication conventions](../../../analogs/rates.py). UK holidays can delay release further. The files use the underlying fixing dates. The study never selects a signal or match on one of these prints. They cannot establish that the published curve, or a comparison requiring it, was visible at the fixing. The UK and Australian histories end on 17 and 16 December respectively, eight and nine calendar days before the panel cut.
- The parent [price transforms](../prices.py) and [independent coverage counts](quality.py) use local appreciation versus USD as positive, log percent for other spot or index moves and yield bp for rates. Futures use 100 times the linked price difference divided by the larger of one native unit and the absolute previous unadjusted front. A day is big at absolute z of at least two. Scale is 1.2533 times the mean absolute move on the preceding 21 sessions. Source switches and gaps over seven days reset the changes and the scale. The denominator floors are 0.25 bp for yields, 0.05% for [listed managed currencies](instruments.py) and non-FX prices, and 0.01% for other FX.

## FX clock checks and quote age

Each session starts at 17:00 New York on the preceding date, including Sunday for Monday. The next 17:00 boundary is 22:00 UTC in winter and 21:00 UTC in summer. The regular hourly label `NY17` requires a completed interval starting at 16:00 local time. THB and MXN also have OANDA sessions explicitly starting at the prior 17:00. That fixes the interval, without proving a last-minute transaction.

| Home FX | First NY history | NY cut observations | Fresh terminal | Earlier last hour | Repeated last quote | Floor binds / valid z |
|---|---|---:|---:|---:|---:|---:|
| JPY | 31 May 2000 | 6,802 | 6,757 | 45 | 0 | 0 / 6,670 |
| HKD | 13 Mar 2007 | 5,134 | 5,132 | 2 | 0 | 4,277 / 5,112 |
| KRW | 13 Mar 2024 | 723 | 698 | 19 | 11 | 0 / 701 |
| TWD | 13 Mar 2024 | 723 | 705 | 12 | 9 | 0 / 701 |
| INR | 13 Mar 2024 | 723 | 292 | 286 | 296 | 3 / 701 |
| PHP | 13 Mar 2024 | 723 | 319 | 248 | 251 | 0 / 701 |
| VND | 13 Mar 2024 | 704 | 6 | 402 | 669 | 14 / 660 |

Earlier and repeated flags can overlap. VND has 35 dates without a single nonrepeat hour, including 15 local equity holidays. PHP has one such date. The HKD scale is usually the assumed floor. Thin local trading makes the measured high and low even less reliable than the endpoint.

Even before imposing any flow condition, VND has no continuously fresh five-session or twenty-session path. Among 703 distinct usable twenty-session entry dates each, KRW has 402 fresh paths, TWD 464, INR 34 and PHP 12. These are upper bounds before matching. Count distinct `entry` dates of finite `Tape.future(20).obs` in [prices.py](../prices.py), then repeat requiring `fresh` on the whole path.

- `NYhh_last` flags an earlier terminal interval. Keep the last completed quote as of 17:00 only if the feed reported on that calendar date. An evening fragment alone is insufficient. No price is filled across days. No FX sessions are assigned to weekends, 1 January or 25 December.
- On sparse Yahoo H1 streams `stale=1` flags a flat last hour repeating the prior observed close. It remains a populated field and can supply a zero change. `fresh_clock` locates the last nonrepeat during that date before the cutoff. A blank there identifies no fresh hour. The stricter sample requires `NY17` with no flagged repeat throughout. `home_closed` uses the home equity calendar, including the tab's exceptional TWSE closures. An offshore currency quote can exist on a local holiday.
- [Date tests](fx_dates.csv) compare adjacent-weekday log changes with reference changes on the previous, same and next weekdays. Form shifts before dropping missing pairs. Clip changes to ±5% for this diagnostic only and report coefficients from 30 pairs. Use Federal Reserve H.10, ECB cross-fixes for PHP and IDR, a separate USD/VND archive, and overlapping intraday feeds. These reference observations diagnose dates and never set a study close. [Hourly checks](fx_hour_checks.csv) use ±0.5% for the equivalent one-hour test on the minute archive, separately in EDT and EST.
- In 2019–26 the USDJPY Yahoo daily close correlates 0.932 with the preceding Dukascopy NY17 change and 0.042 with the same date. Yet the high-low midpoint correlates 0.970 on the same date. A blanket one-day shift misdates the range. EURUSD changes regime from 0.835 same-date in 2000–09 to 0.948 preceding-date in 2011–18. Hourly last quotes compare much better with same-day H.10 in KRW (0.824), TWD (0.740) and INR (0.841), each on 664 changes. VND manages just 0.294 on 400 changes versus its separate archive. No daily CNH history was returned. Yahoo H1 versus Dukascopy excluding substitutions gives 0.997 on 695 same-day NY17 changes.
- [FX assembly](fx.py) uses hourly Dukascopy bids, early or interrupted blocks from HistData minute bids, and Yahoo H1 from 13 March 2024 for most onshore series. For THB use OANDA from 2005 through November 2026 and then Yahoo H1. MXN uses OANDA from 2005 to the first Dukascopy block. Earlier OANDA history has isolated prints among one-tick placeholders. The BRL Dukascopy block ends in 2012. CNH uses hourly binary files, then the direct chart. For corrupted CNH sessions two simultaneous EUR and GBP cross routes must agree with Yahoo within 10 bp before a whole-session substitution. The [exception log](fx_exceptions.csv) records those dates and suspect quotes.
- A daily Yahoo bar is excluded from the NY market path even if a particular field passes the shift test. A separate `LON00_proxy` records the opening on its own London date. Any bounds there combine the prior day's range and this opening only. Its count is separate. The [USD conversion reader](../conversion.py) independently follows the tab's accounting conventions.
- FX ranges require valid bounds and at least 18 observed hours on ordinary intraday sources or six on the limited-hour Yahoo feeds. Wick and unit checks can remove bounds while retaining the endpoint. Reported extrema can miss unobserved trading. Spot gold is XAUUSD, with no contract switch.

## Cash observations

[Cash checks](cash_dates.csv) compare changes on common dates and at one paired observation either side. Exclude steps over ten calendar days. A date check requires at least 60 pairs, same-day correlation above 0.7 and above both adjacent absolute correlations, and no yield-level discrepancy over 100 bp. A separate noon-versus-evening German comparison only diagnoses timing.

All 28 same-cut checks passed. The weakest is the earlier Japanese benchmark versus generic GJGB10 at 0.891. The noon German 10Y fixing straddles two evening changes, with 0.488 on the same date and 0.492 on the prior date. No path bridges that clock change. Australian 10Y contributes 355 complete candles in 6,792 closes. A comparison based solely on high-low ranges would use a much narrower sample.

- Equity inputs use cash indices. DAX is the performance index. KOSDAQ is ^KQ11. The [index reader](cash.py) extends Nifty back to 2000, checks TOPIX against a second archive and uses dated PSEi and VN Index history before the last available Yahoo cash slots. The final hourly slot starts at 14:30 in Manila and 14:00 in Ho Chi Minh City. Gaps earlier in the day can invalidate extrema. The last slot can miss the auction. CSI 300 uses Tencent, BaoStock and a separate recent 000300 cash series. No tracking ETF supplies a missing close.
- [Benchmark blocks](benchmarks.py) keep whole domestic observations together. An OHLC block replaces the corresponding fixing block on valid domestic dates. Do not borrow a fixing for a hole inside it. US 5Y, 10Y and 30Y are Cboe benchmark yield indices checked against Treasury par. US 2Y alternates Treasury par and cash quotes. German 2Y includes Bundesbank fitted spot and a separate benchmark block. German 10Y switches between late benchmark bids, cash blocks and Bundesbank WT1010 near noon. UK curve observations imply a par coupon from half-yearly spot discount factors. Australia uses F2 outside the short benchmark archive. Japan uses a generic benchmark at the start, then cash blocks and the MoF curve. The historical vendor's precise close is uncertain.
- Unchanged flat zero-volume cash placeholders drop out. Negative yields and negative WTI are valid. Invalid ranges, equity wicks exceeding 25% of the close and yield wicks exceeding 50 bp lose both extrema. A settlement-only observation can support a close change. No synthetic high or low is attached to it.

## Futures and cost assumptions

[Roll days](rolls.csv) list the schedule, outgoing and incoming observations, delivery month and method. The [C28 rules](https://github.com/mayank201181/Claudemacrotrades/blob/094c4b9e114c2d076da24462e370964c656d7b98/research/c28/code/other_roll.py) estimate front switches from contract calendars with US holiday proxies. They allow two Brent switches in January 2016. For the dated contracts available at capture, check the incoming OHLC against the first three bars. This check cannot select the switch.

Of 1,604 links, 543 use simultaneous marks and 1,061 remove the opening gap. Eight switches have full three-bar confirmations against dated contracts. Brent alone loses the entire nonzero close move on 56 links. Treat futures comparisons spanning those dates cautiously.

- Subtract the same-day incoming minus outgoing spread from the incoming OHLC and all subsequent bars. Use dated Yahoo legs, EIA F1/F2 settlements for WTI and Henry Hub or matched calendar legs from pysystemtrade for Brent, silver and copper. Require the outgoing archive mark within half a tick. BRENT_W is an ICE proxy for the NYMEX spread.
- Where simultaneous legs are missing, remove the incoming opening gap. This removes genuine overnight news too. The ledger flags full close moves lost, large links and absent ranges. A mistaken vendor switch can leave a residual jump. The verifier checks every adjustment date and every opening gap. All six futures have conservative 17:00 New York bar times.
- [Round trips](costs.csv) are assumed stresses per observation in percent of price or bp of yield. Hurst, Ooi and Pedersen, *A Century of Evidence on Trend-Following Investing* (2017), [Exhibit B1](https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/AQR-JPM-Fall-2017.pdf) gives one-way 2003–16 costs of 3, 6, 10 and 1 bp of notional for currencies, equities, commodities and bonds. Double them. The earlier 1993–2002 estimates are higher. The ranked flow comparisons start after that period. Divide bond cost by 0.8 times tenor, with a 0.5 bp minimum on developed 10Y and 30Y yields.
- [C28 floors](https://github.com/mayank201181/Claudemacrotrades/blob/094c4b9e114c2d076da24462e370964c656d7b98/research/c28/code/inputs.py) draw on [BIS Asia, Graph 2.1.1](https://www.bis.org/publications/foreign-exchange-markets-asia-pacific.pdf) and [Galati, Table 12](https://www.bis.org/publications/working-paper-93-trading-volumes-volatility-and-spreads-foreign-exchange-markets-evidence-emerging-market-countries.pdf). C31 assumes higher regional index and bond stresses where the template is too small, with explicit PH, VN and VND assumptions. These comparisons do not establish execution costs, local access, withholding taxes, NDF carry or a VIX spot fill.
