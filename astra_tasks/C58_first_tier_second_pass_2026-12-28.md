# C58 First-tier data of 4 to 8 January 2027: second pass (Mon 28 Dec 2026)

Folder `research/c58/`, branch `astra/c58-first-tier-20261228`.

## Why a second pass
C19 (ISM), C21 (US jobs) and C45 (euro flash CPI) asked whether the HEADLINE lands above or below consensus and found no lean that survives. Do not repeat those tests. Read their `verdict.md` and
`completeness.md` first (branches astra/c19-ism-lean-20261226, astra/c21-jobs-lean-20261226, astra/c45-europe-asia-leans-20261227) and reuse their event tables, input vintages and price tapes. This pass asks
what they left out: the COMPONENTS that markets trade, the SIZE of the miss, and what the market does AFTERWARDS. "No edge" is a full answer, but it must come with the count.

## Releases (Singapore time, check each on the official calendar)
- ISM manufacturing Tue 5 Jan 23:00. Services Thu 7 Jan 23:00.
- US jobs report Fri 8 Jan 21:30: payrolls, unemployment rate, hourly earnings. ADP Wed 6 Jan 21:15, JOLTS Tue 5 Jan 23:00.
- Euro flash CPI Wed 6 Jan 18:00, headline and core. Spain Wed 30 Dec 16:00, France Tue 5 Jan 15:45, German states Tue 5 Jan 17:00, Germany Tue 5 Jan 21:00.

## A. Which consensus?
Two public calendars disagree. TradingView, 26 Dec: payrolls 70k, hourly earnings 0.3, ISM 55.0, JOLTS 7.75m, ADP 40k. Myfxbook, 28 Dec: 25k, 0.2, 55.5, 7.3m, 60k. Say which figures are dated surveys and which are a
vendor's own model forecast or a placeholder, with evidence. If no real survey exists yet, say so. In the archive: when early figure and final consensus differ, which one was nearer the print, and does the
surprise carry on in the direction in which consensus moved in the last week? Counts, 2010-18 and 2019-26 apart.

## B. Update with today's Dallas Fed survey
Official release 28 Dec 2026: general activity -1.9 (consensus 6.5, November 6.8), production 20.2 (+16), new orders 5.1 (from -1.0), shipments 16.2, employment 8.0 (-4), hours 10.9, raw materials prices 45.8 (from
41.7), selling prices 25.7 (-4), wages 22.8. Check on dallasfed.org or a dated copy.
1. Rerun the C19 and C20 scripts with it. New probability for ISM manufacturing and for Chicago PMI (Wed 30 Dec 22:45), before and after, and the Chicago level that would turn the ISM lean on in either direction.
2. When Dallas activity fell or missed while Dallas production AND new orders rose, which one did the national ISM headline and its orders and production parts follow? Every case since 2007, dates and counts.

## C. ISM components against their own consensus (new targets)
Prices paid, new orders and employment, manufacturing and services. Inputs: the matching parts of the regional surveys (first prints), flash PMI prices and employment, oil, gasoline, copper and steel over the survey month.
Prices paid is the priority. Freeze at most two simple rules per component. If a component has no consensus history, use the change from last month as a second-best target, label it, and never mix the two.

## D. Jobs report
1. Hourly earnings: C21 found 53 of 88 misses when 20 weekdays lie between survey weeks and the 15th falls outside the survey week, as in December, but 16 of 30 at a 0.3 consensus. Give the count at a 0.2 consensus, how
   many misses came from rounding alone (unrounded value), and test it properly, because the consensus for 8 January may be either.
2. Unemployment: the rounding arithmetic from the unrounded 4.028%. What change in the number of unemployed gives 4.0, 4.1 and 4.2? Its probability from the past spread of monthly changes, and with claims and continuing claims
   added. Compare it with what forecasters expect. December reports bring new seasonal factors: how often did that alone move the printed rate by a tenth?
3. Payrolls: the past chance of a negative print and of a print more than 75k from consensus, given three-month trend and forecaster spread. Direction only if a new input earns it.
4. State unemployment systems were offline after attacks in December. Say whether that can touch the 8 January numbers (household and payroll surveys) or only claims.

## E. Euro flash CPI
1. Core and services, not only the headline: do the first national core prints lead the euro core print against consensus?
2. C45 found that after Spain, France and Germany all beat, EURUSD FELL in the first hour in 12 of 15 cases. Test it strictly: other euro crosses, Bund and Schatz futures or closest dated proxy, the day itself and the next session, before
   and after 2022, matched ordinary release days, dollar data in the same hour removed, costs. Is it a rule, or 15 lucky days?

## F. What the market does (the part that decides whether any of this is worth money)
For each release above, by size of surprise (small, medium, large) and by side:
1. Move in US 2y, US 10y, EURUSD, USDJPY, DXY, S&P 500 (for the euro release: German 2y, German 10y, EURUSD, EURGBP) after 5, 15, 30 and 60 minutes, at the same close and at the next close. Never beyond two sessions.
2. ASYMMETRY: does a miss move the market more than an equal beat in a state like today's? Set the states before looking: Fed hiked at its last meeting, US 10y above its 50-day mean, dollar index above its 50-day mean, stocks near
   their 50-day mean. One state at a time, then all together with the count.
3. FOLLOW OR FADE: after the first 15 minutes, does the move go on or turn back by the close and by the next close? By release and size, after costs (2y futures 1/128 round trip, 10y 1/64, EURUSD and USDJPY 1 pip).
4. When payrolls and unemployment disagree, or payrolls and earnings: which one do the 2y and the dollar follow, in hiking periods only?
5. PRE-RELEASE: did the market already move in the direction of the surprise in the two sessions before?

## Tests
- Freeze rules, states and signs in `frozen.md` and commit before any score. Walk forward, 2010-18 and 2019-26 apart, 2020-21 with and without.
- One 10% false-discovery cut over every test in this study, plus the chance that a search this wide finds something as good. Matched ordinary days as control. Say which results rest on one or two events.
- First prints and consensus only. Surprise is ALWAYS against consensus. Only inputs published before the release, each clock checked.
- Thin but striking cases (even 3 of 3) are welcome with dates and count. Never tune on them.
- For every rejected idea say in plain words what looked good, what broke it (numbers), what still speaks for it, and what it means for trading.
- Say what an experienced macro trader would NOT have guessed. If he would guess it, it is not a finding.

## Sources and limits
ForexFactory archive (2007 on), `codex-inputs` branch us_surveys/, tapes used in C19 and C21, public sources on the environment's allowlist. At most 8 agents, hard stop 100 minutes. No trade advice, no positions, no
login or key.

## Output
- `brief.md`: answer first, then one row per release: Singapore time, consensus with source, lean above / below / none with right n of N, the expected size, what the market did when the lean was right and when it was wrong,
  what would change it.
- `reaction.md`: part F in plain words with one table per release, at most ten rows each.
- `verdict.md` (grades A to D as in C20), `frozen.md`, `leans.json`, `codex_research.json` (as in C21), `completeness.md` (one row per numbered item: done / partial / not done and why), tables as CSV, and a script that updates
  everything from a CSV of new inputs (Chicago, Spain, ISM, ADP, JOLTS, claims).
- One draft PR. Files only under `research/c58/`. Do NOT mark ready, merge, push to main or a data branch, or run SQL.
