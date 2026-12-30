# D16b confirmation · 30 December 2026

**The three findings were selected from a scan of twelve topics with many splits each.**

- **1. JGB auctions · C.** The 10y yield rose at 14/16 sales after eight hikes, against 12/16 matched and 149/264 overall.
- The 5y and earlier 10y supported the result. A 0.840% block probability rose to 99.995% after allowing for the search.
- Only 9/16 were higher by the second subsequent close. One January observation cannot establish a New Year effect.

The JGB grade is fixed even before the US tests. Its Benjamini–Hochberg q must lie between 99.995% and 100%. The other two tests follow this commit.

[Coverage](completeness.md) · [Frozen rules](rules/inference.md) · [Sources and reproduction](code/README.md)

## 1. Ten-year JGB auctions in the two months after a BoJ hike

### Prior research

- [Hattori and Takahashi, 2021](https://www.mof.go.jp/pri/research/discussion_paper/ron344.pdf) find a lower auction markup to when-issued yields after Japan changed its 30y format. Pooling long-end sales spans different auction designs.
- [Lou, Yan and Zhang, 2013](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1659239) document US Treasury price declines ahead of supply and recovery soon afterwards.
- [Bellia, 2018](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3718948) finds intraday yield pressure peaking near Italian and 10y Bund auctions and easing over the following hours.
- [Lou, Pintér, Üslü and Walker, 2024](https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2022/bond-supply-price-drifts-and-liquidity-provision-before-central-bank-announcements.pdf) find larger pre-news gilt yield increases when issuance coincides with dealers avoiding inventory.
- [Fleming, Liu and Nguyen, 2026](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6447502) link the US intraday rise and reversal to order flow and dealer capacity. None of these studies tests the two-month BoJ filter.

### Fresh evidence and execution

**Eight hikes, two sales each.** The 10y MOF yield rose at both sales after six hikes and at one of two after the other two. Median auction-day change was +1.7 bp against +0.4 bp for all sales. By the second subsequent close only 9/16 were higher, median +0.25 bp, against 137/264 and +0.1 bp overall. All comparisons start at the previous Tokyo close.

![Higher closes after each BoJ hike, against other sessions in the same window and matched sales](jgb.png)

| Panel | Hikes with sales | Up, equal hike weight | Up / unique sales | All sales up | Median bp after hike |
| --- | ---: | ---: | ---: | ---: | ---: |
| Japan 10y, 2005–26 · discovery | 8 | 87.5% | 14/16 | 149/264 | +1.70 |
| Japan 5y, 2005–26 | 8 | 75.0% | 12/16 | 110/264 | +0.75 |
| Japan 20y, 2005–26 | 8 | 50.0% | 8/16 | 101/264 | −0.25 |
| Japan 10y, 1990–2004 | 4 | 87.5% | 7/8 | 87/180 | +3.05 |
| Japan 30y, 2005–26 · already scanned | 7 | 28.6% | 4/13 | 92/214 | −2.10 |
| US 10y, 2005–26 | 34 | 27.9% | 15/50 | 114/249 | −2.00 |
| UK 10y, 2007–26 | 19 | 50.9% | 13/27 | 87/199 | −0.29 |
| Germany 10y, 2007–26 | 17 | 52.9% | 17/32 | 108/253 | +1.00 |

- **Fresh domestic check passes.** The [three prespecified panels](rules/jgb.md) averaged +28.1 percentage points against their own base rates. The 5y and older 10y supplied the clearest support. The 20y beat a low base with only half higher. The 30y went the other way. A holder of long-end duration cannot assume a parallel move.
- The old 10y observations follow [BIS](https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip) increases on 25 Dec 1989, 20 Mar and 30 Aug 1990, and the [11 Aug 2000 BoJ exit from zero](https://www.bis.org/speeches/20180727-economic-activity-prices-and-monetary-policy-japan.pdf). The latter, in the [C12 decisions](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/events.csv), corrects the BIS-only omission. The first three windows supplied 5/6 and the fourth 2/2. The first December leg precedes the sale sample. Both January 1990 sales qualified.
- **No general cross-country result.** US yields rose less often after hikes than at all sales. UK and German hit rates improved modestly. US uses [nominal note sales and reopenings](https://raw.githubusercontent.com/datasets/us-treasury-auctions/3f4f76362b03df0c83f752bc939765be0a782120/data/ten-year-notes.csv), Treasury par closes and D16 Fed decisions. UK and Germany use dated Forex Factory results and fitted BoE and Bundesbank curves, with Bank Rate and ECB main refinancing decisions. These are daily curve marks with differing local fixing clocks. In overlapping windows, 11 US, four UK and four German sale dates count toward two hikes. Each sale counts once in the raw fractions. [All sales](jgb_sales.csv) · [Panel summaries](jgb_fresh.csv) · [Turn splits](jgb_year_turn.csv) · [Source receipts](jgb_sources.csv)
- **Ordinary post-hike drift is too small.** The 10y rose on 155/303 other sessions in those windows, or 51.3% weighting hikes equally. Excluding all regular 2y, 5y, 10y, 20y, 30y and 40y sale dates gives 119/237, or 50.8% equally weighted. The sale-day share exceeded the other-day share in all eight windows. After 19 Dec 2025, December had zero 10y sales and 4/7 other days higher. January through 19 February had 2/2 sales and 16/30 other days higher. [Every session](jgb_sessions.csv) · [By leg](jgb_session_legs.csv)
- **Futures are a partial proxy.** The [dated JGB series](https://raw.githubusercontent.com/BorderCollieLover/pysystemtrade/22342a773e310abd63d8281b1b7bee4c0de3f92e/data/futures/multiple_prices_csv_spliced/JGB.csv) has 12 paired marks across six hikes through 1 May 2026. The vendor's 23:00 label does not verify the Osaka close. Comparable contracts fell on 10/12 dates. After a 0.02-point round trip, 9/12 exceeded cost and the median decline net of cost was 0.09 point. On 5 Sep 2006 the raw −0.51 included −0.40 of roll and −0.11 of same-contract change. The other 11 had zero roll. Four later dates have only MOF closes.
- **Timing remains unresolved.** No intraday MOF curve was available. On eight dates with hourly futures, prices fell on 4/8 up to the morning mark, 7/8 from there through the 12:30 Tokyo bar, and 4/8 thereafter. Median changes were +0.02, −0.105 and −0.01 point. The clock assumes UTC start labels, consistent with the observed 08:45 and 12:30 Tokyo session opens. The middle interval straddles 12:35. It cannot distinguish concession from a reaction to the result.

### Chance

Only **167 of 20,000** random reallocations of the eight two-sale blocks matched 14 rises. The one-sided probability was **0.840%** with the add-one correction. Across the actual D16 topic search, **19,999 of 20,000** matched or exceeded the observed standardized gap of 2.58 in absolute value, giving **99.995%**. The 5% search test and 10% joint FDR test both fail because the joint adjusted probability cannot be smaller than this search probability.

Each draw synchronizes the two tenors, three markets, six return windows and all scope and state splits. Of 3,114 recorded return cells, 2,995 had nontrivial sample counts. This asks whether *any* cell could look as exceptional under random assignment. The many overlapping cells need no independence assumption, although month blocks must be exchangeable under the null. Cross-topic selection from twelve studies remains outside this correction. [Permutation counts](jgb_chance.csv) · [Search code](code/jgb.py)

### Matched controls

**14/16 versus 12/16**, a 12.5 percentage point advantage. Only four pairs disagreed, three in favour and one against. Across hikes, three improved, four tied and one worsened. The advantage passes the specified directional test with little margin. All 16 controls were distinct, matched exactly on a trailing one-year high at the prior close, including one high case. The absolute gap in the preceding 20-session yield change was 0.05 bp at the median and 3.8 bp at worst. [Pairs with December and January legs](jgb_matches.csv)

### Fragility

| Fixed description | Hikes | Sales higher | Equal-hike share | All comparable sales |
| --- | ---: | ---: | ---: | ---: |
| One month | 8 | 7/8 | 87.5% | 149/264 |
| Two months | 8 | 14/16 | 87.5% | 149/264 |
| Three months | 8 | 19/24 | 79.2% | 149/264 |
| Four months | 8 | 25/30 | 83.3% | 149/264 |
| Omit 14 Jul 2006 | 7 | 13/14 | 92.9% | 149/264 |
| Omit 21 Feb 2007 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 19 Mar 2024 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 31 Jul 2024 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 24 Jan 2025 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 19 Dec 2025 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 16 Jun 2026 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 18 Sep 2026 | 7 | 13/14 | 92.9% | 149/264 |
| 2024–26 | 6 | 11/12 | 91.7% | 23/36 |
| January | 1 | 1/1 | 100% | 14/22 |
| First regular sale after New Year | 1 | 1/1 | 100% | 14/22 |
| Excluding either group | 8 | 13/15 | 87.5% | 135/242 |

Every January 10y was the first regular nominal sale among the covered tenors. None occurred on the year's first Tokyo session. The sole post-hike January observation, 6 Jan 2026, went from +1.2 bp on the day to −2.8 bp by the second subsequent close. The four-month description includes overlapping windows and stops before January 2027 for the September hike. It describes eligibility only. [Full sensitivity table](jgb_fragility.csv)

### Path and holder impact

[Each case](jgb_path.csv) includes prior and sale dates, signed moves, next two closes, contracts, roll, costs and the worst and best observed changes. The cash proxy deducts 0.2 bp from a yield rise. Its net median was +1.5 bp with a range of −5.1 to +12.5 bp. Entry and exit bound the cash path. The eight sampled futures paths include hourly closes and deduct 0.02 point from a price decline. Worst observed net mark was −0.40 point on 3 Feb 2026 and best was +1.46 on 6 Aug 2024. True intervening extremes are unknown. A duration holder faced a real one-session drawdown in several episodes, but the apparent frequency fails the search test and much of the effect faded by day two.

### Current information

- [BoJ decision](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details/t11_boj.csv) on **18 Dec 2026**, effective 21 Dec at 1.50%. No later 10y sale in December. The [28 Dec MOF announcement](https://www.mof.go.jp/english/policy/jgbs/auction/calendar/announcement/auct20261228ea.htm) lists **about ¥2.6tn** for **5 Jan 2027**. The January leg has yet to occur.
- [MOF 10y constant maturity](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv) last returned **2.765% on 25 Dec 2026**, stale by three Tokyo sessions at 30 Dec 15:38 UTC. The English and [Japanese](https://www.mof.go.jp/jgbs/reference/interest_rate/jgbcm.csv) feeds stopped there. The preceding calendar year ran from **2.039%** on 26 Dec 2025 to **3.111%** on 7 Oct 2026. The reference close immediately before the January sale is still unknown. [Published observations](jgb_today.csv)
