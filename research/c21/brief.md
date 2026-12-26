# US jobs · 26 December 2026

**Keep all five consensus forecasts unchanged.** November JOLTS is the only reference rule through its threshold, leaning below 7.75m. It got 21 of 38 downside calls right and fails the joint chance test. For 8 January the more interesting asymmetry is **low unemployment and low wage growth can coexist**. Neither passes the pre-set standard for a call.

- In the new ADP regime, payrolls beat **21 of 30 times after ADP missed**, versus 13 of 21 after ADP beat. Most of that is the payroll base rate. Even outside recessions, a negative payroll print was revised up 10/17 times but the next print beat only 8/17.
- The prior jobless rate was 4.0280%. When the prior was above its displayed tenth and the poll was up a tenth, **10 came in low, six matched and none came in high**. The low-miss rate is almost identical to that for *all* polls up a tenth. Rounding adds little.
- Since 2019, when payrolls and unemployment conflicted **and two months of revisions erased or reversed the payroll surprise**, the first-hour two-year yield direction followed unemployment 8/8 times. With the headline sign intact it was 13/28. Revisions arrive with the print. One [borderline case](tables/offset_dates.csv) depends on the poll vendor. The eight cases are exploratory, with shuffle p 0.0046 and pooled q 0.223.

## Release sheet · Singapore, January 2027

[TV](tables/calendar.csv) means the TradingView capture in `codex-inputs` on **26 Dec at about 11:45 SGT** (03:45 UTC). The row numbers below refer to that capture. Times checked against a second dated calendar. JOLTS covers November. The other four cover December.

| Time and release | Poll / last · source | Lean · grade · probability | Right / called, above and below | First hour right / wrong · already priced? | What would change the calculation |
|---|---|---|---|---|---|
| Tue 5 Jan 23:00 · JOLTS | 7.75m / 7.739m · TV 4290 | **None · B**. Mechanical below 55%. Split 16/1/21 | 45/76 · ↑24/38 ↓21/38 | TY +1.1 / −1.2. No clear lead, 36/73 aligned | November inputs complete. Manufacturing ISM is simultaneous and covers December. |
| Wed 6 Jan 21:15 · ADP | 40k / 76k · TV 4304 | **None · D**. No call probability. Split 62/1/54 | 41/84 · ↑26/54 ↓15/30 | USDJPY +9.2 / −4.0. No clear lead, 45/83 aligned | If continuing claims meet their poll, 31 Dec initial claims below 171.5k or above 211.8k turn the later calculation up or down. |
| Fri 8 Jan 21:30 · Payrolls | 70k / −6k · TV 4382 | **None · C**. No call probability. Split 63/2/45 | 53/93 · ↑34/60 ↓19/33 | TY +13.0 / −14.8. Some advance movement, 15/27 aligned. See below | Broad joint surprises needed once the full panel is in. ADP or JOLTS alone cannot cross with the rest on poll. |
| Fri 8 Jan 21:30 · Unemployment | 4.1% / 4.0% · TV 4385 | **None · C**. No call probability. Split 17/21/32 | 58/132 · ↑20/58 ↓38/74 | TY +6.7 / −4.3. No clear lead, 23/43 aligned | Prior rate fixed. Continuing claims more than 80.9k low or 60.5k high turn only the secondary rule. |
| Fri 8 Jan 21:30 · Hourly earnings m/m | 0.3% / 0.2% · TV 4377 | **None · B**. No call probability. Split 9/15/27 | 76/152 · ↑21/43 ↓55/109 | TY +14.8 / −13.8. No clear lead, 20/49 aligned | Calendar fixed. A new poll changes the hurdle. The scheduled inputs leave this rule unchanged. |

**Read the counts separately.** “Split” gives historical **above / exact / below** counts for the current rule state, including silence. The right/called column scores past active calls only, including ties in the denominator. Directional probability uses earlier calls on the same side with one hit and one miss added. A silent rule has no directional probability. Grades apply to the reference rule at this information point. Only A qualifies. The early replay holds the archived final poll fixed because historical day-26 poll snapshots are unavailable.

**Market numbers** are median price bp in the direction implied by the call. A positive number means the market followed the call. TY is the ten-year future. Aligned counts refer to the preceding hour where the same asset has data. For the final payroll rule, TY moved in the anticipated direction from the last input in 58/103 cases. On correct calls the next hour delivered +3.7 bp after aligned drift versus +28.0 bp after contrary drift. Incorrect calls still moved −21.1 and −22.2 bp. That is consistent with partial anticipation. It cannot identify the current position of investors.

## What could change before Friday

All times SGT. These are **mechanical** changes on the final information scale. No scheduled print can upgrade the historical grade.

- **31 Dec 21:30** · Initial claims poll 190k. With no continuing poll, below 174.6k turns payrolls up on the partial panel. With continuing claims at consensus the threshold is 164.2k. An absent poll contributes no observation.
- **5 Jan 23:00 and 6 Jan 21:15** · JOLTS and ADP enter payrolls as surprises. With no intervening additions, openings above 8.441m or ADP above 207.3k would cross upward. Once preceding inputs meet consensus neither can do it alone. Manufacturing ISM employment affects the secondary demand rules only. It is early this month. [Historically it was 90 minutes late on 13/203 payroll dates](tables/ism_timing.csv).
- **7 Jan 21:30 and 23:00** · Claims replace the latest post-survey observations when polls exist. Services ISM employment completes the demand evidence. Both arrive after ADP. With claims 15k/40k below poll, openings 350k high and ADP 75k high, the payroll correction is still just +21.9k against a 25.4k threshold. The [larger joint shocks](tables/scenarios.csv) cross in both directions.

[Evidence and exceptions](verdict.md) · [Numbers and denominators](tables/front_page.csv) · [Update guide](README.md) · [Source gaps](completeness.md)
