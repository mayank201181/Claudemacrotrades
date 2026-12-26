**Both A-grade price results start at a German noon fixing, hours before the evening label exists. Neither stays positive from the next fixing.**<br>
On 118 risk-aversion dates in 2019–26, the signed German ten-year move after costs went from +0.081 to −0.124 normal days when the start moved forward one fixing.<br>
The only other A was the Fed. The central bank pattern appeared on 28 of 213 decision dates and 6 of 213 matched controls. It still missed 87% of meetings.<br>
The rules left 2,666 of 6,764 evenings unnamed. Of 63 runs reaching three sessions, only seven kept both the name and the third day’s direction on day four.<br>
Unnamed jumps reversed more often over five sessions only in 2019–26. Their advantage over named jumps went from −4.4 to +5.3 percentage points.

# C42 · What the evening prices can tell us

**Use the names to describe co-movement. Leave the cause open.** Even on dated events, a high-confidence name agreed 25 times in 213 attempts (11.7%), almost the same as low confidence (65/570, 11.4%). The fit score measures agreement across markets. It gives little assurance that the story is right.

[Rules and test plan](frozen.md) · [All results](tests.csv) · [By name and market](by_name.md) · [Data and audit](completeness.md) · [Latest 60 sessions](day_types.json)

US cash dates through **24 December 2026, 18:30 New York**. Early means 2000–18 and later means 2019–26. The nine names each include both directions. A risk-aversion day can therefore be a risk-off move or its mirror. The sign of the initial pattern sets the forecast direction.

## The German fixing precedes the label

The German series is a fitted zero yield measured at noon in Berlin. The latest **published** move determined whether Germany had lagged. The return window starts at the day’s economic fixing, which had happened well before the US session finished. That window can contain the very US shock used to assign the label. An evening-to-next-noon return is unobserved.

All price results below are in **normal days of the receiving market, net (round-trip cost)**. Add back the parentheses for gross. A control gets the same forecast direction. The two start times below use identical pairs.

| German 10y, one session | Dates | From same-day fixing | Matched | From next fixing | Matched |
|:--|--:|--:|--:|--:|--:|
| Risk aversion, early |418|+0.343 (0.148)|−0.071 (0.151)|−0.176 (0.148)|−0.200 (0.151)|
| Risk aversion, later |118|+0.081 (0.174)|−0.328 (0.192)|−0.124 (0.174)|+0.077 (0.192)|
| All names, early |1,614|+0.209 (0.155)|+0.053 (0.147)|−0.159 (0.155)|−0.233 (0.147)|
| All names, later |690|+0.039 (0.169)|−0.032 (0.193)|−0.169 (0.169)|−0.140 (0.193)|

- **Most of the later +0.408 risk gap came from the controls losing 0.328.** The named leg earned 0.081 after a 0.6 bp charge. Doubling that charge takes it to −0.093. The later 118 pairs reuse 82 control dates. The mean mismatch in the leader was 0.066z.
- The pooled row includes the risk row. Dropping 2011 and 2023, the two best years for the pool, takes the later gap from +0.071 to −0.008. The risk subset keeps a positive local gap after deleting its best two years or 2008 and 2020.
- An A here applies to the local window. The negative delayed result cannot tell us how much of the first interval had already elapsed in price by the US close.

## 1 · The same prices admit several stories

Both anchors must move at least 0.35z in the specified directions, one by at least 1z, with two of three confirmations. A missing price casts no vote. The competing model fixes 18 clusters, their names and the abstention threshold by the end of 2018.

| [Method](methods.csv) | Eligible | Unnamed | Event hits | Random label | Hits on single-family dates |
|:--|--:|--:|--:|--:|--:|
| Rules, early |4,757|1,992 (41.9%)|104/1,437 (7.2%)|5.2%|83/1,308|
| Clusters, early |4,757|1,992 (41.9%)|110/1,437 (7.7%)|6.0%|85/1,308|
| Rules, later |2,007|674 (33.6%)|68/724 (9.4%)|6.5%|54/642|
| Clusters, later |2,007|908 (45.2%)|73/724 (10.1%)|8.1%|58/642|

When both gave a name, they agreed on **491/1,627 early and 214/734 later**. Rules minus clusters, relative to non-event controls of similar size, went from −0.35 to +1.68 percentage points. Both adjusted p-values were 1.00. The later increase in rule coverage also coincided with more available FX series.

## 2 · Calendar checks reward the Fed pattern, barely help with CPI

The calendar had 2,161 eligible US dates. The rule matched 172 (8.0%) versus 121.5 expected from randomly drawing that era’s labels, including unnamed. Clusters matched 183 against 145.3 expected. Calendar rows can overlap. The overall score counts each date once and accepts any corresponding family. It checks the family only, with no requirement to get the surprise direction right.

![Event agreement by family against clusters and random labels](01_calendar.png)

- **Fed** — 19/151 early against 3/151 matched controls, then 9/62 against 3/62. The full calendar had one extra unmatched date. Looking the other way, only 28 of the 287 central bank labels fell on a Fed date. Clusters caught 43/214 Fed dates, with a higher base frequency. The Fed-specific graded test was fixed for rules alone.
- **Other central banks** — ECB 14/297, BoE 11/281, BoJ 9/321, RBA 6/287. Only 3/63 C33 policy surprises matched. A US two-year yield and Nasdaq pattern has limited reach across other central banks.
- **Payrolls vs CPI** — growth matched 38/255 jobs dates (14.9% versus 6.7% random). Inflation matched 14/251 CPI dates (5.6% versus 5.6%). On the C33 surprise subset, weak jobs produced 10/56 growth labels and hot CPI 5/66 inflation labels.
- **Supply, chips, France** — OPEC 7/166, chip restrictions or relief 1/17. The term premium label caught 6/28 early budget votes and 0/34 later. The 4 December 2024 Barnier censure maps conservatively to 5 December, an unnamed day. No French yield is in the 56.
- **Funding and risk** — no funding label on 16 Fed swap announcements. The five funding hits all came from the Asian liquidity subset. Only 5/22 geopolitical dates matched risk aversion, including just 1/3 later.
- The [source ledger](events.csv) keeps all 711 C33 entries. We scored 603, setting aside 64 interventions without a corresponding name and 44 retrospective records. [Agreement](agreement.csv) gives both conditional directions, random frequencies, collisions and counts per subset. A quiet scheduled meeting can be a genuine miss for the calendar and a sensible abstention for the model.

## 3 · What the name added to a move of the same size

One previous day with another name, the **same instrument**, sign and nearest shock size in the same period. It need not lead the control day. For receivers, both known moves must be below 1z in magnitude and within 0.50z of each other. Each starting date carries one vote. [Every family, horizon, currency and cost](by_name.md).

| Market and sessions | Early n | Early net (cost) | Matched | Later n | Later net (cost) | Matched | Grade |
|:--|--:|--:|--:|--:|--:|--:|:--:|
| Leader 1 |2,602|−0.121 (0.105)|−0.106 (0.102)|1,206|−0.158 (0.117)|−0.152 (0.119)|C|
| Leader 5 |2,554|−0.084 (0.105)|−0.134 (0.102)|1,175|−0.248 (0.117)|−0.037 (0.119)|D|
| Leader 20 |2,374|+0.063 (0.108)|+0.030 (0.104)|1,053|−0.134 (0.122)|+0.018 (0.121)|D|
| Asian FX 5 |1,595|−0.276 (0.367)|−0.396 (0.373)|975|−0.232 (0.280)|−0.265 (0.299)|C|
| KOSPI 1 |1,517|+0.299 (0.065)|+0.166 (0.047)|658|+0.364 (0.054)|+0.148 (0.068)|B|
| TAIEX 1 |1,484|+0.304 (0.087)|+0.150 (0.069)|621|+0.409 (0.081)|+0.213 (0.098)|B|
| Copper 5 |1,066|+0.024 (0.060)|+0.179 (0.058)|464|−0.030 (0.056)|−0.032 (0.064)|D|
| Germany 2y 5 |1,612|−0.115 (0.358)|−0.068 (0.234)|675|−0.154 (0.357)|+0.000 (0.506)|C|
| UK 10y 5 |1,602|−0.106 (0.193)|+0.012 (0.200)|709|−0.071 (0.171)|−0.063 (0.188)|C|

**The open separates Taiwan from Korea.** On the same dates and charges as above, KOSPI from next open to close earned −0.138 early and −0.007 later. TAIEX earned −0.074 then +0.196, against −0.141 then +0.077 matched. From the next close for one more session both were negative in both eras. Early adjusted p was 0.217 for the KOSPI close path and 0.143 for Taiwan.

**Two B results show the distinction between a positive average and reliable evidence.** China-labelled copper over five sessions earned +0.399 (0.058) then +0.345 (0.055) on 89 and 67 dates. Removing 2023–24 reduced the later mean to +0.036 (0.053). Inflation leaders earned +0.268 (0.079) then +0.249 (0.081) over five. Excluding 2008 and 2020 took the later mean to −0.067 (0.073). Each early q was 1.00.

An AI and chips label added **less** than the same leader move under another name for both KOSPI and TAIEX at five sessions, in both periods. Those indices also help name the day. The basket of Asian currencies changes composition. Before 2019 it has only CNH, SGD and THB.

![Early and later gaps versus another name](02_follow.png)

## 4 · Repeating a name often meant reversing direction

- [3,675 completed runs](runs.csv) averaged 1.11 sessions early and 1.13 later. The longest was seven. After day one, 212/2,491 and 124/1,184 kept the name.
- Day three looked different at first. **13/45 early and 4/18 later** kept the name on day four. Just 5/45 and 2/18 kept its sign too. Against matched starts the same-name count went from 12 vs 1 on 42 dates to 4 vs 6 on 18. Grade D.
- Only four runs reached five days, all risk aversion. Two reached six, both flipping direction. None reached ten. [All trigger dates](run_dates.csv) and [durations](run_lengths.csv) include the sparse cases.
- The two main moves shrank below threshold 1,659 times or disagreed 1,383 times. Another name won 319 times, confirmations failed 304 times and ten runs lost a required price. Those are mechanical endings. The next event tags do not establish a cause.

## 5 · Five sessions after two markets disagreed

At least 0.75z in each. Nominal yields and equities initially moved opposite ways, or real yields and gold went the same way. A yield-only win means the other market moved toward the yield story while yields did not validate its rival. Both and neither receive half a point. [Every split and its two paths](splits.csv).

| Pair | Yield only | Other only | Both | Neither | Missing | Matched yield score vs control |
|:--|--:|--:|--:|--:|--:|--:|
| US 10y / S&P, early |74|66|62|53|0|51.8% vs 50.8%|
| US 10y / S&P, later |37|52|55|56|0|45.7% vs 50.5%|
| Real 10y / gold, early |57|55|47|33|64|50.8% vs 54.2%|
| Real 10y / gold, later |25|25|18|12|13|50.6% vs 46.8%|

Equities won the later outright count, reversing the early ranking. Gold and real yields tied later. There is no stable tie-breaker. Counts include all splits, while scores require a prior match. Real yields enter this check alone.

## 6 · An unnamed jump is a poor substitute for a no-news jump

A reversal is any net move back toward the starting price before costs, measured at the stated horizon. The last columns show the mean in the reversal direction after one round trip. Each comparison uses a named jump of the same market, sign and similar size, at least 2z on both dates.

| Period | Sessions | Dates | Unnamed vs named | Net (cost) | Matched net (cost) |
|:--|--:|--:|--:|--:|--:|
| Early |1|1,231|48.2% vs 53.6%|−0.218 (0.128)|−0.118 (0.111)|
| Early |5|1,213|45.2% vs 49.5%|−0.419 (0.129)|−0.091 (0.112)|
| Early |20|1,137|46.4% vs 49.1%|−0.823 (0.134)|−0.205 (0.112)|
| Later |1|373|53.9% vs 47.3%|−0.076 (0.135)|−0.264 (0.133)|
| Later |5|352|55.0% vs 49.8%|+0.031 (0.133)|−0.177 (0.129)|
| Later |20|315|47.6% vs 43.6%|−0.433 (0.137)|−0.737 (0.129)|

The only positive pooled mean, later five-day reversals, becomes −0.102 at double costs. The early comparison went against the hypothesis at every horizon. All six pooled grades are C. The [jump papers](prior_research.csv) classify published news. A missing pattern here can also reflect a sector move, a late release or insufficient confirmation.

![Reversal frequency and average after charges](03_reversal.png)

## What could change the conclusion

- **Timing** — a synchronized post-label mark for German yields or a stable Taiwan response after the open would answer a question these local closes leave open. No grade here certifies a return from 18:30 New York.
- **Attribution** — the 56 omit chip-sector returns, funding bases, French spreads and independent inflation compensation. Realized labels do not identify positioning, consensus surprises or causal shocks. High confidence cannot repair those omissions.
- **Multiplicity** — 930 locked comparisons, 2,000 shared circular shifts within periods, one 10% Benjamini–Hochberg cut per window. Six early two-sided tests tied at the minimum p of 1/2,001 (q 0.0775). Three went against unnamed reversals in USD/CAD or USD/CHF. Only three passed in the proposed direction. The lowest later q was 0.279. The A grade requires the early cut and later confirmation of direction and hurdle. It does not require a second discovery.
- **Stability** — dropping equities flips the pooled German one-session advantage negative in both periods. Removing metals alone leaves the Fed and risk-specific German result at A. No original A survives all six omissions. Removing a necessary input can make a test impossible. [Asset drops](class_drops.csv.gz) · [Year drops](year_drops.csv.gz).
- **Coverage** — 56 histories, 50 with some timed OHLC and six sovereign series with separate untimed ranges. Only 51 can ever supply a same-evening z. Unpaired futures switches leave just two early and five later matched 20-session copper dates. [Thin cases](thin.csv) are descriptions only. [All grades](tests.csv) include 3 A, 86 B, 711 C and 130 D.

## 24 December 2026

**Unnamed.** USD/CNH fell 4.54 normal days. The nearest China pattern had Chinese equities +0.46z and AUD/USD +0.32z. Neither reached 1z and the Australian dollar also missed 0.35z. Of 684 prior unnamed evenings with a falling USD/CNH, 342/677 continued over five sessions versus 975/1,951 normally. Over twenty it was 368/660 versus 1,062/1,896. These card comparisons condition on direction and available history, with no size match. [Card and input ages](today.json).
