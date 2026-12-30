**No FX flow cleared both the dollar and peer tests. No pooled flow type passed, even above its preselected size threshold.**<br>
Only one market passed at its early-sample horizon. US 30-year real yields rose 4.44 bp over ten sessions after TIPS settlement, or 2.44 bp after costs, across 41 dates.<br>
The move came late. At five sessions the mean was still −0.15 bp. Three of the 16 later dates account for more than the entire later net gain.<br>
SK hynix on 29 December and TSMC on 7 January each have estimated foreign receipts near 3% of a turnover day. Twelve of 13 comparable New York dates were Taiwanese.<br>
WTI’s front spread narrowed on 63% of first GSCI roll days against 47% on shifted dates. The average narrowing covered only 40% of the two-leg cost.

## What is on the calendar

Public information through **26 December 2026, 16:04 UTC**. Price cutoff **24 December** or the earlier last observation in [markets.csv](markets.csv). Calendar dates are local. All historical means below are per date. Positive numbers follow the stated hypothesis. FX and asset-price changes are in bp, rates in **yield bp**, with the yield direction stated. Costs are round-trip study allowances.

The [daily calendar](calendar.md) indexes **1,602 dated rows** in [upcoming.csv](upcoming.csv) from 28 December to 27 February. There are 498 bond, 486 equity, 324 commodity and 294 FX entries. These include both legs of some events, programme limits, dates set by rule and conditional windows. **Never add the rows.** Only 796 have amounts, 19 have foreign shares and 677 have multiples. There are 638 rows with at least ten comparable type-and-size dates, just 256 with ten in the same market.

| Date | Public evidence and scale | What can be inferred |
|---|---|---|
| 28–31 Dec | [Treasury](sources/auctions.md) 2y and 5y auctions on 28th, 7y on 29th. Plans of $69bn, $70bn and $44bn, settlement on 31st. Canada’s 29th bill plan rose from C$17.25bn to C$23bn. | Same amount recurs at settlement. US nominal principal of $168.18bn and fixed coupons of $26.57bn also fall on 31st. Foreign take unknown. |
| **29 Dec** | [SK hynix](sources/dividends.md) KRW14.1035tn gross. Press estimate of KRW6.9799tn foreign, 49.49%, about $5.23bn or **3.06%** of BIS turnover. | One KRW date in that size bucket at NY. The won strengthened 74 bp. No comparable official-mark date. No inference from one case. |
| 29–31 Dec | Nifty expiry 29th, HSI 30th. German and Japanese duration snapshots 30th, US and UK 31st. Hyundai Motor KRW656.89bn on 30th. | Hyundai’s foreign portion is unknown. Quarter-end FX sign needs the 30th US close. Brazil and Mexico corporate dates are proxies. |
| 1–4 Jan | [NPS](code/anchors.py) hedge authority continues. [BoJ](code/notices.py) ¥2.1tn monthly plan. OPEC+ rollover report. US Big Hill sour crude window of 7m bbl in January. Okamoto restriction starts 4th. | Month labels and permissions give no execution time. January oil appears at both window boundaries. |
| **7 Jan** | [TSMC](audit/blind.md) NT$181.527bn gross. Record-date foreign and mainland share 67.37%, NT$122.298bn, about $3.71bn or **3.19%**. Eurosystem $347m dollar tender matures. | TWD weakened on 9/12 NY days in the bucket, +4.11 bp signed versus 10 cost. On 101 noon dates, −0.40 bp. A rollover could absorb the dollar repayment. |
| 7–12 Jan | EACON’s last restricted day covers 13.01m shares, **93×** daily volume. Kakaku.com tender settlement 8th. [Nikkei Return 40](sources/indices.md) changes 14 names at the 12th close. | Eligibility, negotiated delivery and index demand are different events. No forced market sale follows from eligibility. |
| 8–15 Jan | GSCI proxy 8–14th, BCOM Brent 11–15th. [Argentina](code/notices.py) $4.378bn due Saturday 9th, credited 11th, **2.94×** daily ARS turnover. | The sovereign obligation is in USD. The source of dollars is unknown. Roll dates describe contract switches, with weights and position sizes unverified. |
| 14–15 Jan | NY Fed’s $12.4bn reinvestment and $10bn reserve-management windows end 14th. US tax and index expiries 15th, $51.12bn nominal and about $80.10bn indexed principal. | Indexed cash uses 30 Nov par and available CPI. The same day has competing USD hypotheses. See the five-day result below. |
| 15 Jan | BBRI and BMRI interim distributions of IDR21.09tn and 12.04tn. Ownership estimates 25.26% and 25.48%, roughly $289m and $166m foreign. | **0.45%** and **0.26%** of IDR turnover. No comparable NY history. Two same-size ECB dates averaged +8.56 bp signed against 40 cost. |
| 14–29 Jan | BoJ ¥295bn in 1–3y on 14th and 20th, ¥30bn linkers on 27th. WTI expiry 20th. US 10y TIPS $21bn plan on 21st, settles 29th. | Only verified BoJ buckets shown. The February timetable is due 29th. |
| 29 Jan | [Park24](calendar.md) ¥11.097bn gross. At 41.7% foreign, about $28.6m, **0.0018%** of JPY turnover. | In the same low-size bucket JPY weakened 10.98 bp on average over 18 NY dates against 7.06 cost. At noon +15.42 on 17 dates. Both are small, descriptive samples. |
| 29 Jan–1 Feb | [Philippines GBI-EM](sources/indices.md) starts 29th. £32.41bn gilt redemption, **2.24×** a dated 2016 turnover benchmark. US $251.43bn and Canada C$17.31bn nominal principal on 1st. | No PHP order estimate. No comparable sized UK date. The 289 same-size US dates saw 10y yields **rise** 0.24 bp on average against the reinvestment story. |
| 5–12 Feb | GSCI proxy 5–11th. BCOM US energy 8–12th. Lunar New Year 6th in China, Taiwan and Singapore, 7th in Korea. NFCX buyback ends 8th. | Local cash demand can precede the holiday. Final amount repurchased and conversion times unknown. |
| 15–22 Feb | €30.50bn German principal 15th, US $121.82bn principal and $88.16bn fixed coupons 16th. VIX expiry 17th, US and European index expiries 19th, WTI 22nd. | Payment concentration can coincide with options and supply dates. No observed foreign split for the sovereign amounts. |
| **18–26 Feb** | [Treasury](https://home.treasury.gov/system/files/221/TentativeAuctionScheduleQ42026.xml) shows announcement 11th, 30y TIPS auction 18th, settlement **26th**, amount **not published**. French OAT €34.958bn due 25th. | Treasury calendar is tentative. Settlement coincides with month-end. The ten-session outcome extends past the calendar. India’s 26th tender is for storage capacity. |

[Top ten by multiple](today.json) are all equity rows. NFCX’s **49m-share cap** is 1,492 days of recent trading, Sanritsu’s 17 February tender 556 and Kakaku.com’s 404. A full-programme cap divided by a thin daily volume can dominate that ranking. The [full ledger](events.csv.gz) also records expired, revised, cancelled, unpriced and neutral entries. Conversion dates and turnover sources are on each measured row.

## The five A results and why only one survives selection

Windows were picked on data through 2018. The [tests](tests.csv) still grade every window. The adjusted probability q covers the entire family. The last two period columns give **net** bp. Worst is net on one date. Dollar weakness uses the broad G10 basket. CAD follows the sign of the partial-month S&P 500 return.

| Market hypothesis | Entry → exit closes | n | Gross / cost | Shifted gross | Net ≤2018 | Net 2019+ | Worst | q | Decision |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| 30y US real yield rises after settlement | 0 → +10 | 41 | 4.44 / 2 | −0.44 | 2.04 | 3.06 | −22 | .059 | Selected |
| CAD at quarter-end | −1 → 0 | 107 | 18.49 / 4.22 | −0.06 | 17.43 | 6.54 | −86.80 | .091 | Selected, peer C |
| USD weakens before indexed principal | −6 → −1 | 51 | 43.92 / 10.68 | 4.44 | 53.85 | 14.91 | −174.57 | .059 | Selected, narrower USD basket B |
| Canada 10y rally before principal | −6 → −1 | 124 | 3.31 / 2 | −0.26 | 0.73 | 1.90 | −17 | .059 | Fit chose −11 → −1, B |
| France 10y rally before principal | −3 → −1 | 116 | 1.79 / 1 | 0.06 | 0.37 | 1.69 | −22 | .091 | Fit chose −6 → −1, C |

- **TIPS timing.** On the same 41 dates real yields fell 1.54 bp into settlement. From that close the cumulative rise was +0.73 at +2, −0.15 at +5 and +4.44 at +10. That is a second-week pattern. A pre-auction concession would have the wrong timing. The 30y nominal settlement series averaged −2.11 bp at +10 on its own 226 dates. No common-date relative-value claim follows.
- **Fragility.** The real-yield median was +3 bp, with 24/41 positive versus 45.7% matched. Hit q was .625. Net remained +1.14 dropping the two best years and +2.26 excluding 2008 and 2020. The later 16 alone had p=.070 and q=.616. Nine cleared costs. August 2019, February 2026 and August 2022 supplied +63 net bp against +49 total. Both August 2024 and August 2025 lost 22 net. [Independent check](audit/blind_tips.md). Real par yields omit security-specific carry and financing. Repeated February and August month-ends confound attribution.
- **CAD** averaged just +4.27 versus AUD and NZD, costing 13.01, q=.916. **USD** weakened 35.54 against the four majors, costing 6.46, q=.271. That second basket shares currencies with the first. It offers a robustness check with limited independence. The indexed-principal result on the actual payment day was −1.69 bp.
- **Canada** has genuine residual evidence. The five-session window also passed the later mean cut (q=.091), but changing the chosen ten-session horizon would use hindsight. The latter averaged +0.41 net since 2019. France’s chosen horizon lost 0.77 net in the same period.

## Ranking by the early sample

[Ranking](ranking.csv) covers all 159 primary calendar categories, plus separate comparisons. **31** had a signed primary window with at least ten early dates and a matched estimate. **Zero** worked at the selected window. **Seven** of those also had an eligible size alternative and none passed. The other **128** had no fit, including unsigned and calendar-only stages. Missing evidence cannot establish zero impact.

Below are the leading early scores, followed by examples relevant to the next two months. The gross mean is the historical estimate conditional on these data. A pre-window ends at −1. A post-window begins at 0. Worst is after costs. An asterisk flags fewer than ten dates in at least one period.

| Type and direction tested | Chosen closes | n | Gross / cost | Net ≤2018 | Net 2019+ | Worst | Grade |
|---|---|---:|---:|---:|---:|---:|---|
| Corporate outflow, local weaker, NY sample is MXN | −6 → −1 | 21* | 64.86 / 12.04 | 96.95 | −35.42 | −133.11 | C |
| Dollar repo repayment, borrower weaker | 0 → +5 | 152 | 53.62 / 7.97 | 183.75 | −26.17 | −327.96 | C |
| Lock-up end, shares lower | 0 → +5 | 732 | 64.15 / 59.59 | 96.98 | −1.99 | −9,530.01 | C |
| Index additions up and deletions down | −6 → −1 | 67 | 143.70 / 35.27 | 211.61 | 47.02 | −743.18 | C |
| Signed domestic index changes | 0 → +10 | 48 | −33.88 / 15 | 14.40 | −90.34 | −1,063.05 | D |
| GSCI, outright lower | −3 → −1 | 352 | 18.53 / 12 | 19.99 | −29.36 | −824.94 | C |
| Japan fiscal year-end, JPY up | −1 → 0 | 27* | 12.83 / 4.20 | 16.30 | −9.58 | −176.29 | C |
| Quarter-end hedge, G10 vs USD | −1 → 0 | 107 | 11.40 / 7.20 | 13.81 | −19.35 | −115.85 | C |
| Other month-end hedge, G10 vs USD | −1 → 0 | 215 | 5.81 / 7.32 | 7.23 | −22.13 | −173.19 | C |
| Australian super quarter-end, AUD down | 0 → +5 | 93 | 10.91 / 7.51 | 2.95 | 8.98 | −346.01 | B |
| Lunar New Year, local stronger | −6 → −1 | 22* | 10.16 / 9.25 | 14.81 | −23.41 | −94.23 | C |
| US estimated tax, USD up | −1 → 0 | 129 | 2.27 / 7.39 | −0.33 | −16.17 | −238.46 | C |
| Government auction, yields up | −3 → −1 | 1,447 | 0.36 / 3.43 | −0.41 | −3.49 | −39.00 | C |
| Duration extension, yields down | −11 → −1 | 367 | 0.80 / 1.52 | 0.27 | −2.95 | −42.54 | C |
| Government settlement, yields up | −11 → −1 | 1,072 | 1.52 / 3.75 | −3.17 | −1.93 | −50.00 | C |

The apparent five-day lead for index changes encounters +120.07 bp on shifted days, more than the +108.43 net. Australian quarterly allocation has q=.969. The [July 2026 change](code/anchors.py) also ends the old quarterly super receipt deadline. The five-day B grade on the quarter proxy cannot establish the timing of contributions.

![Signed pre-event, day and post-event returns by period](01_windows.png)

## How early, and has it faded?

[Timing](timing.csv) follows a complete **−11 to +10** cohort. Start is the step after the last low before the first positive peak. Half is the first crossing of half the peak measured from −11. A peak counts as early only if it precedes the date and the path fails to rise from 0 to +10. These are descriptions of average paths. They can be dominated by a single date or an unrelated trend.

| Hypothesis | n | Start / half / peak | Peak, gross bp | Over early? | Half through 2018 / since 2019 |
|---|---:|---|---:|---|---|
| Mexican corporate outflow | 21 | −9 / −3 / −1 | 50.91 | Yes | −3 / −8 |
| Lunar New Year | 22 | −9 / −3 / −3 | 22.29 | No | +2 / −7 |
| G10 other month-end | 215 | −9 / −6 / −4 | 12.47 | Yes | −6 / −5 |
| G10 quarter-end | 107 | −10 / +1 / +8 | 42.27 | No | +1 / −5 |
| Dividend weakness, NY | 303 | −9 / +9 / +10 | 19.69 | No | unavailable / +9 |
| Dividend weakness, official marks | 1,308 | −10 / 0 / +10 | 26.18 | No | 0 / 0 |
| US 10y duration extension | 322 | −10 / 0 / 0 | 2.60 | No | −1 / 0 |

- Early hedge paths use the information available **at −11**. They can have different signs from the day test. Only 13 TIPS settlements have that much lead information, all later. Their peak from −11 was just +0.15 bp at −10. That tiny peak says little about the 41 post-settlement observations.
- **The London hour shows the clearest decay.** Into 16:00 London on non-quarter ends the signed mean went from +7.01 bp before 2015 (90 dates) to −0.20 thereafter (96), fade q=.059. At the NY close +10.88 became −0.47, fade q=.688. The quarter-end NY change from +18.78 to +1.99 has q=.633. There is little basis for a universal 2015 break.
- The separate 2019 test shows **+5.38 then −0.70** into London on non-quarter ends, 116/186 correct overall. The following hour averaged −2.65 signed. With US stocks up into a non-quarter end, the first hour averaged +4.66 versus +0.47 matched, q=.059, but cost 7.88. The down-month mean was −0.07.
- [Unconditional control](fix_control.csv) since 2019 shows +2.16 bp for non-USD G10 going into 16 London then −2.02 in the next hour across 95 month-ends. Ordinary days averaged −0.63 then −0.04. This reversal can be visible even if yesterday’s equity sign does little. The higher post-2018 spread hurdle hurts results, but the NY **gross** means also changed sign.

![Month-end and quarter-end hedge responses by fixing and period](03_hedge.png)

## Size does not give a reliable trigger

- Across **3,269** dates a tenfold increase in size added **0.057 z** on day 0, versus +0.003 shifted, q=.499. The early and later slopes were +0.077 and +0.030. Excluding bonds, FX, equities and commodities in turn gives −0.043, +0.067, +0.063 and +0.057. Removing the two best years gives +0.065 and removing 2008 and 2020 gives +0.057.
- In ascending buckets below 0.1%, 0.1–1%, 1–10%, 10–100% and ≥100% of a day the gross response was **−0.063, +0.164, −0.148, +0.054, +0.020 z**. All five net means were negative. Bills with a small yield normal make costs large in z. The official-FX variation gives −0.020 per tenfold increase, q=1. NY FX alone has 194 sized dates and just **three** before 2019.
- Two positive slope results deserve scrutiny. The pooled pre10 slope (+0.141, q=.091) was −0.101 early and +0.190 later. Without equities it was +0.001. Bonds’ pre2 slope (+0.211, q=.059) fell from +0.359 to +0.087, later q=.846. On equity event days larger sizes actually coincided with **less** support for the signed hypothesis (−0.134, q=.059), also relative to the market (−0.131, q=.091). Type mix and programme caps confound this comparison.

![Event-day size buckets against shifted days and after costs](02_size.png)

## Popular stories the prices do not confirm

**1 · Dividend pay day dictates the FX move.** On 397 NY dates the local currency weakened 1.34 bp against 1.24 on shifted days, cost 9.80. The expected side occurred 56.9% of the time, **below** the 57.4% matched rate. Only 35.5% were positive against both USD and peers on [identical endpoints](paired.csv). No NY fit history for this test. Official references give 1,348 dates at +1.70 bp versus +1.33, cost 13.42 and q=1. The 23,258 notices overstate the number of usable payment dates.

| Payment currency | Official reference dates | Weaker vs USD, bp | Weaker vs peers, bp | USD hit vs matched | USD cost | Interpretation |
|---|---:|---:|---:|---:|---:|---|
| KRW | 9 | −5.71 | +6.82 | 44% / 41% | 6 | Thin, clock and benchmark matter |
| TWD | 1,069 | +1.31 | +1.21 | 49% / 48% | 10 | 525 weaker days, 76 flat. At NY +0.66 on 199 dates |
| IDR | 279 | +5.10 | +4.65 | 58% / 55% | 40 | No usable prior NY normal |
| INR | 48 | +2.71 | +4.99 | 56% / 50% | 12 | Later mean −0.59 |
| THB | 68 | +1.69 | −2.56 | 51% / 51% | 15 | Peer sign fails |
| MYR | 45 | +8.13 | +8.56 | 62% / 47% | 25 | Largest mean, still below cost, q=.578 |
| JPY | 237 | +0.80 | −0.17 | 59% / 61% | 3 | The NY peer sign also fails |

**2 · Index entry produces mechanically positive local FX.** In 48 signed Taiwan reviews the noon mean was +1.36 bp in the predicted direction, −1.13 relative to peers, with 24/48 right vs USD. Bond phases averaged +8.84 vs USD on 22 NY dates against +5.80 shifted, costing 9.40. On 23 pre5 dates +33.38 became −15.41 against peers. China’s GBI-EM estimate was $3bn per month. Korean WGBI and Indian GBI-EM totals cannot be allocated evenly without assuming the orders. [Index evidence](sources/indices.md).

**3 · The bid value must cross spot at closing.** Of [115 cross-border bids](sources/deals.md) over $5bn since 2005, 31 have confirmed completions and 65 have only proxy endpoints. Of 15 signed, priced completions, payment currencies were USD (9), GBP (2), AUD, DKK, EUR and SGD (one each). They rose 142 bp on average, median **14**, with 8/15 positive over a median 148 sessions. Peers gave +171 bp and 9/15 positive. The later nine averaged +22 vs USD with a **−36** median. Starting on the first full day after public terms left 14 dates, 8 positive. The close itself was identified retrospectively.

- The fixed +1 to +5 response across 46 signed announcement dates was +8.25 bp versus +5.25 shifted, cost 6.97, q=1. Only one actual financing draw was verified. SoftBank borrowed $6.5bn at Ampere completion. Nippon Steel disclosed forwards. The broad USD measure fell 217 and 186 bp respectively over the deal spans. [Individual paths](takeover_paths.csv) separate payment terms, financing, confirmation and prices. Actual conversion amounts are unknown.

**4 · Fiscal repatriation, tax dates and pension headlines establish a recurring order.** Japan’s day mean came from only 41% positive dates and turned negative later. India advance tax saw INR **weaken** 4.59 bp in 107 noon observations against a strengthening hypothesis. US estimated payments added only 2.27 bp before a 7.39 cost. Mexican weakness before year-end reversed later, even against peers. Brazil’s official pre5 mean was **−53.28** signed. Four measured Korean NPS notices gave +7.68 bp at +1 to +5 on H.10, two correct. The [authority renewal](code/anchors.py) specifies no draw.

**5 · Holiday demand has an exact conversion day.** Lunar New Year pre5 earned only 0.42 bp more gross than shifted dates, before 9.25 cost. The 20 common NY dates gave +10.49 vs USD and −17.76 vs peers. CNH’s day mean was −3.84 on 15 dates. Official KRW, TWD and SGD means were −1.65, −1.75 and +4.06. For Hajj, IDR and MYR fell 3.82 and 6.81 vs USD but strengthened against peers. Diwali-month [gold imports](gold_imports.csv) averaged 1.58× the prior 12-month mean in just four comparable years. INR **rose** 8.58 bp on 26 holiday observations. Christmas PHP, INR and MXN means were −2.43, −10.42 and −10.96 at official marks. Payment dates for travel, gold and transfers are usually unknown.

**6 · Yesterday’s US equity sign is enough at the fix.** In the 107 quarter-end observations NY vs USD had 57.9% correct versus 50.0% shifted, q=.348 for the mean. Against peers it had **39.3%** versus 49.6%, mean −2.83 bp, q=.059 in the adverse direction. Only 24.3% of dates had both signs right. Peers mechanically cancel much of a common dollar move.

**7 · Redemption equals repatriation.** Signed FX means on nominal principal and coupon days were just +0.45 bp on 1,278 dates and +0.98 on 2,024. Both turned negative since 2019. The 436 Fed swap reversals became public retrospectively. IMF evidence gives two verified retrospective repayments. [Programme notices](sources/official.md) give three timely directional NY intervention dates, all adverse. Norges Bank’s sourced NOK176m daily net sales ended on 11 December. No January extrapolation, compulsory SNB ticket or scheduled PBoC spot conversion was verified.

## What did move outside FX

- **Rates.** US 10y yields fell 1.36 bp at month-end, 177/322 positive vs 47.1% matched, mean q=.059. The fall shrank from 1.54 to **0.95** against a 1 bp cost, grade B. Yields rose 2.22 bp over the next ten sessions. Across government auctions, concession on the day was 0.78 bp vs 0.13 matched, q=.059, far short of 3.42 cost. Central bank purchases gave just 0.03 bp of rally on 356 dates. Sales gave +1.35 bp of yield rise on 120 later-only dates.
- **Stocks.** Lock-up boundaries saw declines of 80 bp on 730 dates vs 15 shifted, q=.059. The early 31 bp gross missed costs. Relative to the index the full 75 bp barely covered 75 cost. Buyback starts rose 50 bp on 98 dates but only one was early. Programme ends rose 14 bp against the predicted decline. Six measured blackout starts cannot support a broad blackout rule. Equity option expiry gave 95 bp of absolute movement vs 94 matched over 1,511 dates. These results address the daily close, without testing pinning.
- **Energy.** On the first GSCI leg WTI front-minus-next narrowed 151/239 times, including 16 ties as non-wins. Hit q=.059, **mean q=.697**. The 9.58 bp gross is scaled by prior front price. Five roll sessions delivered 18.40 vs 10.75 matched, still short of 24 cost. EIA spread coverage ends 5 April 2024. BCOM has just five pooled directional first dates. OPEC+ target changes averaged −1.60 signed on 36 dates, q=1. Eight reserve window starts are too few. Contract expiry affected spread magnitude more than outright direction.

## Evidence standard

[Freeze](frozen.md) · [Reproduction and clocks](README.md) · [Coverage and six independent checks](completeness.md) · [Earlier work](prior_research.csv) · [Thin dates](thin.csv) · [Size tests](size.csv)

The date is the cluster. There are 10,490 results and 53,395 finite probabilities from 2,000 common within-month rotations. One 10% Benjamini–Hochberg cut covers means, signs, splits, slopes and decay. A requires the adjusted mean, positive net in both periods with at least ten dates each, and overall net above zero and shifted gross. B meets two, C is descriptive, D reverses direction. The 322 full mean q values at the cut include reversals and absolute moves. Every C/D row gives its attraction, numeric failure and remaining evidence.

**Limits.** We can date many obligations but seldom see conversions, index orders or residual hedges. Sparse New York closes, missing release dates and changing issuer coverage matter more than the number of filings. A “moved” row in the inventory means a two-normal-day move in either direction. A “did not move” row means smaller than that threshold. Both stay in the ledger. Type-level comparison with shifted dates is separate. Overlapping windows, ordinary month-end seasonality and historical revisions limit causal interpretation.
