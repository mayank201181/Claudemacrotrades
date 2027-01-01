# C62 Daily against weekly: when the short chart turns with, or against, the long one (Thu 31 Dec 2026)

## The question
A macro portfolio manager compares the daily chart with the weekly chart, for technicals, trend and momentum, to see where a turn is coming and whether it goes with the larger move or fights it.
Does that comparison help? (1) Does a daily turn in the weekly direction pay more than one against it? (2) When the daily turns against the weekly, how often does the weekly follow, how long does it take,
and what separates the real turns from the false ones? (3) Does agreement or conflict change how far the market then travels (range, touch odds), which matters to an option trader even if direction does not?
"It adds nothing to a longer daily average" is a full answer, and a likely one: a weekly 5/35 average is close to a daily 25/175.

## Already known, do not repeat
A58 (12 Dec 2026): daily 5/35 trend with momentum states, 1 to 10 days, FX, indices, yields, commodities: no tradable edge. A49, A50: classic trend rules and a trend-score filter: none passed. C13: attention-score forward returns.
None of them put a daily state against a weekly one. Repo mayank201181/Claudemacrotrades (public): reuse technicals/data.py, technicals/indicators.py, scripts/trendlabels/trendlabels.py.

## Definitions (write to frozen.md with hashes BEFORE any outcome is computed)
- FRAMES. D = daily bars. W-last = last COMPLETED week. W-now = the running week up to day t (what a screen shows on a Wednesday). Never use a week's Friday value on an earlier day. H4 only in part D.
- TREND = sign of 5-bar minus 35-bar simple average, on each frame. Second version: 20/100 daily.
- MOMENTUM, on each frame, the desk's rule: close under the prior 5-bar low = turned down; over the prior 5-bar high = turned up; else close against the 5-bar average; states kept until changed (function compute in trendlabels.py; use its bands).
  Second versions: MACD(12,26,9) histogram sign; RSI(14) crossing 50.
- TECHNICAL VOTE = bullish minus bearish studies from technicals/indicators.py on each frame, sign and size. State per frame: up, down, tied.
- A TURN = the day the frame's momentum (or vote) changes sign to a side it has not held for the previous 3 bars. One turn per market per 5 sessions.
- WITH: daily turn has the same sign as the weekly trend. AGAINST: opposite sign. Report also the weekly MOMENTUM as the judge, and the four cases weekly trend x weekly momentum.
- MOVE UNIT = mean absolute daily change of the 21 sessions BEFORE the day times 1.2533. Yields in basis points.

## Primary tests (exactly these 12, nothing added)
Direction, signed by the turn, from the NEXT close, 5, 20 and 60 sessions, all markets pooled:
P1-P3 momentum turn WITH minus AGAINST the weekly trend. P4-P6 the same judged by weekly momentum. P7-P9 the vote.
P10 daily turn AGAINST the weekly: share where weekly momentum follows within 20 sessions, minus the share on matched days without a daily turn.
P11 realised range over 20 sessions (high minus low, move units), frames in conflict minus frames in agreement. P12 the odds of touching 2 move units x sqrt(20) in the WEEKLY direction within 20 sessions, conflict minus agreement.
Everything else is secondary and labelled so.

## Controls, each decisive
1. DOES THE WEEKLY ADD ANYTHING: repeat P1-P9 with a 25/175 daily average as the judge. If the result is the same, say "the weekly chart is only a longer average".
2. SAME DAY, NO WEEKLY: same market, same daily trend, same distance from the 20-day average (nearest five other dates), no regard to the weekly.
3. WEEKLY ALONE: weekly state on days without a daily turn.
4. W-last against W-now: how much of any gain exists only because the running week already contains the turn.

## Secondary
- Which frame leads: median and spread of the lag from the daily turn to the weekly turn, how many daily turns are false, by asset class. What raises the odds that the weekly follows (weekly age, stretch from the 20-week average as a rank, weekly momentum already fading, vote
  size, vol state, peers turning the same week, the dollar turning): at most 8 fixed features, chosen before outcomes, logistic model fitted through 2018 and scored on 2019 to 2026 against the plain base rate.
- Trend against momentum: weekly trend up but weekly momentum down, daily momentum just turned up: does the trend resume? And the first day all frames agree: early or late?
- By class: dollar pairs, crosses, Asian FX, indices, yields, energy, metals. FX also with the dollar factor removed. Regimes: vol high or low, 200-day side, dollar up or down.
- Path: worst move against the turn before session 20 in each case, so that a stop or a barrier can be placed.

## Shared rules
- Public data only (Yahoo, Stooq, FRED, US Treasury, MOF Japan, ECB, Dukascopy, BoE and so on), daily from 2000 where it exists, to the last completed session. About 55 markets: FX dollar pairs EUR JPY GBP CHF AUD NZD CAD SEK NOK CNH KRW INR IDR THB SGD TWD MXN ZAR BRL; crosses EURJPY EURGBP EURCHF EURAUD
  AUDJPY AUDNZD GBPJPY CADJPY; yields US 2y 5y 10y 30y, Germany 10y, UK 10y, Japan 10y; indices S&P 500, Nasdaq 100, Russell 2000, Euro Stoxx 50, DAX, FTSE 100, Nikkei, KOSPI, TAIEX, Hang Seng, Nifty, ASX 200, STI; Brent, WTI, US natural gas, gold, silver, copper. No USDTRY.
- FX days close 17:00 New York. Yahoo daily FX bars are stamped near the London open: use them only for closes after checking against a second source, write the test down; highs and lows only where the source is good, else closing extremes, labelled. Futures: list and remove roll jumps.
  Asian markets close before New York: nothing may use a price not yet known.
- LUCK: nothing is chosen on 2019-2026; report through 2018 and 2019-2026 apart. Cluster by calendar week (20 markets turning in one week are ONE case). Placebo: 2,000 circular shifts of the state series, the same shift for all markets, for the whole set of 12; 10% false-discovery cut. Drop the best two years,
  drop 2008 and 2020, drop each class once.
- COSTS: conservative round trip per market beside each payoff (technicals/a33_cost_map.csv).
- GRADES: A passes the cut, holds in both periods, beats controls 1 and 2; B two of three; C description only; D reversed. For every C or D: what looked good, the number that broke it, what still speaks for it.
- THE BAR: the reader has 20 years in FX options, barriers, rates, energy and Asian equity derivatives. Lead with what they would NOT have guessed. "Works only here" and "don't do this" are full answers. If nothing clears the bar, say so in line one.
- First scan published work (multiple time frame momentum, time-series momentum at several horizons, short-term reversal inside trends): prior_research.csv, with working links.
- Every number comes from code run on fetched data, never from memory. No trade advice, no login, no push to any repository. CSV files hold dates, states, units and counts, no raw price series outside panel/.
