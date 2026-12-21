# 6 · Taiwan | The December rebound has already started

**Grade C · Leave January delta alone.** The last eligible entry was **38,437.38 on Friday 18 December, 13:30 Taipei**. The index had just risen 4.41% in five sessions. The biggest such gain ahead of any 2011–25 entry was 1.74%. The seasonal window is open, but buying now changes the entry price and the information set.

- **The calendar matters.** The five held-out +20 windows averaged +5.79% net. Random entries on the same December weekdays already averaged +3.18%. The actual mean beats the unrestricted shuffle at 5% but falls short against the December controls. At year-end, the shorter trade missed both nulls despite a t of 2.84.
- **The policy story is weaker.** All four +20 windows with chip actions followed negative weeks. One included an easing. The event split uses news observed after entry, so its 4/4 record cannot select the trade.
- **The squeeze is the risk to staying flat.** If already long, I would trim into year-end. I would drop the remaining bullish bias on a cash close below Friday's mark or an unexpected US restriction that directly impairs Taiwanese foundry shipments. These are discretionary risk triggers. The test has fixed exits.

[Decision and grade](../verdicts.md) · [Global BH at 10%](../variants.csv) · [Frozen rules](rules.md) · [Prior work](prior_research.csv) · [Sources and timestamps](sources.csv)

![TAIEX annual returns and the five-day run-up. All four historical chip windows came after down weeks.](../charts/i06.png)

## Two exits from the same entry

Long the TAIEX price index from the last observed close before 21 December. Exit at the last December close or 20 observed closes after entry. The latter is the primary test. Figures are net percentage returns after a 5.2-point allowance. Years identify the December entry. The original scan already saw the recent years.

| Exit | Entry years | Positive / n | Hit | Median | Mean | HAC SE | t | Matched rank | Shuffled rank |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| +20 | 1990–2010 pre-sample | 16/21 | 76% | +3.93 | +3.91 | 1.78 | 2.20 | 73.7 | 97.0 |
| +20 | 2011–20 in sample | 9/10 | 90% | +2.32 | +2.92 | 1.33 | 2.20 | 78.1 | 96.9 |
| **+20** | **2021–25 holdout** | **4/5** | **80%** | **+3.99** | **+5.79** | **2.88** | **2.01** | **88.9** | **96.6** |
| Year-end | 1990–2010 pre-sample | 16/21 | 76% | +2.26 | +2.87 | 1.28 | 2.24 | 95.6 | 99.5 |
| Year-end | 2011–20 in sample | 10/10 | 100% | +1.28 | +1.94 | 0.59 | 3.29 | 97.8 | 99.3 |
| Year-end | 2021–25 holdout | 4/5 | 80% | +2.31 | +2.27 | 0.80 | 2.84 | 91.6 | 90.0 |

Ranks are percentiles of mean net returns in 1,000 draws per null. Holding lengths are identical in observed and random trades. The holdout matched / shuffled p-values were .112 / .035 at +20 and .085 / .101 at year-end. Among [1,759,590 possible matched sets](../null_audit.csv), 199,860 equal or beat the +20 mean (p = .1136). Alternative December dates can share parts of the same rally. The matched comparison asks whether this entry adds much to December exposure. The 45-day Bartlett window spans each trade, and the annual trades do not overlap within a variant.

**What would improve the grade?** Fresh fixed-rule entries must retain a positive mean and median and beat both nulls, or clear the global false-discovery threshold. The raw one-sided +20 holdout p against zero was .0576. Neither exit nor any of the four policy subsets clears the 10% global BH threshold. [All six variants](summary.csv) · [Event rows](events.csv) · [Null cell counts](cells.csv)

## Friday's mark and positioning

- **Price and carry.** TAIEX was below its 50- and 200-session means of 42,265 and 42,150. The January TX future last traded at 38,561 by 13:30, a 124-point premium, or 32 bp. Basis includes carry and supply-demand effects. There is no measured consensus target here.
- **Foreign hedging is plausible.** Foreign and mainland accounts were short 104,631 full-size TX contracts net, the eighth-largest net short in 233 observations this year. They added 7,978 shorts on a net basis over five sessions while buying NT$27.14bn of cash equities net. Investment trusts were long 100,549 TX. The futures position alone overstates the case for a directional bearish consensus.
- **Clock.** The first report of a US plan to add 47 entities, including Taiwanese names, hit at 12:42 ET on Friday. The report naming Megaspeed International Indonesia followed at 12:49 ET. In Taipei it was already Saturday, 01:42 and 01:49. Both reports came after the cash entry. A list headline does not establish which revenue streams are at risk. A broader surprise reaching foundry licences would change the read.

[Current marks and flows](current.csv) · [US action clocks](chip_clocks.csv) · [D07 action ledger](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t02_actions.csv). The futures positions cover all full-size TX maturities. The position and cash-flow records were available by 22:15 Taipei on 18 December, after the reference close. They do not enter the backtest. Two public compilations of TAIFEX data agree on all 143 overlapping foreign TX positions. The basis uses the last TX print by the cash cut. Market sources include TWSE, TAIFEX and the acaiprotocol.com compilation archived by optoptoptopt.

## What survives conditioning?

| Diagnostic | +20 positives | +20 mean | Year-end positives | Year-end mean |
|---|---:|---:|---:|---:|
| 2021–25 excluding best | 3/4 | +3.57% | 3/4 | +1.69% |
| 2011–25 excluding best | 12/14 | +3.11% | 13/14 | +1.76% |
| 2011–25 after a positive week | 3/5 | +0.26% | 5/5 | +1.29% |
| 2011–25 after a flat or down week | 10/10 | +5.69% | 9/10 | +2.43% |
| 2011–25 below both averages | 2/3 | +1.73% | 3/3 | +2.49% |
| 2018–25 with chip action in window | 4/4 | +9.20% | 2/2 | +2.83% |
| 2018–25 without recorded action | 3/4 | +1.28% | 5/6 | +1.63% |

- After positive weeks, +20 winners averaged +3.04% against −3.90% for losers, **0.78× reward/risk** on only three wins and two losses. The older 1990–2010 data argue against making this a trading filter. Up weeks there averaged +3.59% versus +4.19% otherwise.
- The +20 means were positive in the 1990s, 2000s, 2011–19 and 2020–25. The best held entry, December 2025, returned +14.65% at +20. Both horizon means stayed positive without it. [All decades, moving averages, weekly signs and drop-best results](robustness.csv)
- Policy coverage begins in 2018. The 2020 window included SMIC, 2022 the January Macau extension, 2024 a December technical correction and January AI/foundry actions, and 2025 the January H200 easing. Multiple actions in one window count once. Chamber votes are excluded. Before 2018 the status is unknown. The chip and no-action subsets each have only one or two holdouts per horizon. Their random non-entry dates preserve the holding length, irrespective of policy news.

## Reproduction

The [rule snapshot](https://github.com/mayank201181/Claudemacrotrades/blob/f89fbb95081369caed3101b9466c378390c80861/research/d07b/i06/rules.md) has Git blob `44a137a1af95ba3e529c358b0b832a59878920ae`. After the shared D07 panels are built, run `python code/i06/study.py`, `python code/i06/chart.py` and `python code/i06/check.py --cache` from `research/d07b`. The last step independently reprices every event and both holdout nulls for each exit. Omit `--cache` for the published-file checks.

## Audit and sources wanted

- [D07's seasonal function](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t02.py) reproduced all 15 early entries and exits. The Yahoo ^TWII tape matches all 4,388 original observations. Two public archives agree on all 2,142 earlier TWSE closes through June 1997. Since July 1997, four of 7,218 common marks differ by more than 0.01 point. None is an event endpoint. Nine years show at least one date difference against the exchange calendar, partly from Saturday trading. The frozen Yahoo convention remains in force where available. [Coverage](coverage.csv) · [Dates affected](calendar_differences.csv)
- [TX execution assumption](rules.md) uses two ticks each side plus 1.2 points of fees. TAIFEX contract specifications in the [dated reference](https://raw.githubusercontent.com/pupss91420/futures-contract-specs/fc4da85a5b3d7179a6ed99dc4e4e9f9075a4d004/README.md) imply NT$200 per point. A [second model](https://raw.githubusercontent.com/hongyincyu-design/powerlanguage-txf-backtester/37dfead19e87b0f7a45b4600dfbe7c4a848f023b/README.md) assumes one tick each side. The chosen 5.2 points equal 1.35 bp at Friday's close. This is an implementation estimate on spot index returns. Actual historical spreads, financing and contract rolls remain unverified.
- [Prior studies](prior_research.csv) covered November-end TX entry, holiday effects elsewhere or chip-news reactions. None jointly tested this calendar and action split. [Search attempts](search.csv) include unavailable NBER and SSRN searches, the BIS search route, a rate-limited arXiv query and the TWSE English index information page. The official US listing text, complete pre-2018 US action history and executable bid/offers are still wanted. Six historical lead filing stamps and the two Friday news timestamps were rechecked against the [pinned public archives](sources.csv).
