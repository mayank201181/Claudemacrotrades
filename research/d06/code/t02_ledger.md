# 02 · From presidential threats to policy and FX

[Scan](../stands_out.md) · [Per-currency states](t02_states.md) · [Dated calls and citations](t02_calls.csv) · [Reference dates](t02_references.csv) · [Statutory rate checks](t02_tariffs.csv) · [FX windows](t02_events.csv) · [Date baskets](t02_baskets.csv) · [Source receipts](t02_sources.csv)

**Korea as of 18 Dec 2026, 17:00 New York.** FinancialJuice items 9901304, 9901309, 9901310 and 9901339 at 16:23–16:46 NY describe negotiations on terms for US troops to stay. They supply no explicit withdrawal deadline. A dated order would change the reading. The January tariff warning (51) is a different instrument. Its 16:57 post left under three minutes before D0. KRW returned +0.98% / −0.80% in USD from 2026-01-23 to 2026-01-27 / 2026-02-09. Treat that single reversal cautiously.

## What became policy within 60 days

Each row is a separately scorable demand. 35 timed demands come from 33 posts. A single demand covering several countries counts once. Separate rates or conditions count separately. The same measure can recur on different dates. The first-per-issue sensitivity keeps the first row in each manually marked chain, including unresolved first rows. The grouping is in the calls file.

Use the anchor day through day +60 inclusive, in calendar days. **Y** requires the specified rate or matching instrument by the deadline, allowing implementation delays and product carve-outs. **M** means a smaller version. **N** means withdrawn or no corresponding new measure identified in dated checks. **?** means attribution or implementation is unclear. **C** means the 60 days are incomplete. Only Y, M and N enter the resolved denominator. A date after a code indicates evidence available by then, which can differ from the legal start. Blank dates for N reflect a window search.

| Demand sample | n | Y | M | N | ? | C | Y / resolved | Y or M / resolved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Timestamped posts | 35 | 7 | 1 | 20 | 6 | 1 | 7/28 (25%) | 8/28 (29%) |
| First post per issue | 27 | 5 | 1 | 17 | 3 | 1 | 5/23 (22%) | 6/23 (26%) |
| Timestamped feed only | 1 | 0 | 0 | 1 | 0 | 0 | 0/1 (0%) | 0/1 (0%) |
| Wire day A | 14 | 5 | 3 | 4 | 2 | 0 | 5/12 (42%) | 8/12 (67%) |
| Wire day Q | 12 | 1 | 1 | 4 | 6 | 0 | 1/6 (17%) | 2/6 (33%) |
| All except Q-only | 50 | 12 | 4 | 25 | 8 | 1 | 12/41 (29%) | 16/41 (39%) |
| All clocks | 62 | 13 | 5 | 29 | 14 | 1 | 13/47 (28%) | 18/47 (38%) |
| First per issue, all clocks | 41 | 8 | 3 | 21 | 8 | 1 | 8/32 (25%) | 11/32 (34%) |
| Tariff · posts | 29 | 5 | 1 | 20 | 2 | 1 | 5/26 (19%) | 6/26 (23%) |
| Tariff · all clocks | 50 | 10 | 5 | 29 | 5 | 1 | 10/44 (23%) | 15/44 (34%) |
| Sanctions · posts | 5 | 1 | 0 | 0 | 4 | 0 | 1/1 (100%) | 1/1 (100%) |
| Sanctions · all clocks | 9 | 2 | 0 | 0 | 7 | 0 | 2/2 (100%) | 2/2 (100%) |
| Troops · posts | 1 | 1 | 0 | 0 | 0 | 0 | 1/1 (100%) | 1/1 (100%) |
| Troops · all clocks | 3 | 1 | 0 | 0 | 2 | 0 | 1/1 (100%) | 1/1 (100%) |

The first two rows use presidential-account timestamps. **F** uses an attributed FinancialJuice dispatch time. **A** uses a wire publication day with attributed or first-party metadata. **Q** has only quarantined headline metadata for the initial claim. Keep Q as an unverified lead even when a later US measure is certain. Date-only rows can support a broad policy count. Statement-day drift can matter at the boundary, especially for the 22 Aug Russia item (38).

An action already in force earns no new credit. Prospective renewals, including the 4 Mar border duties after the pause and the 30 Jul Korea fallback, remain in scope. Asking for implementation is distinct from recording a previously signed order. For a mixed warning the named family is the scored leg. Tariffs require a new charge in the schedule, sanctions a relevant designation and troops a reported withdrawal decision. The Germany decision did not establish completed redeployment. Russia sanctions in October meet the instrument test twice, without proving the NATO condition was satisfied. Policy following speech is chronology, with no causal claim.

## Which initial FX moves faded

**All moves are cumulative percentage returns on one unit of target FX in USD. Positive means the target strengthened.** Invert USD/target pairs before computing returns and pre-event states. CNH represents China, EUR the euro area. Start at the last observed close strictly before the public timestamp. D0 is the first subsequent close, then D1 and D10 are one and ten more observed trading sessions. Counting from the pre-close instead, the first and tenth new closes are D0 and D9.

**Full** means the later cumulative move reached or crossed zero. **Partial** means same sign but smaller magnitude. **Kept** means same sign and at least the same magnitude. Flat starts are separate. Compare endpoints using unrounded prices. A crossing between endpoints alone does not qualify.

| Currency sample | Comparison | n | Full / nonflat | Partial | Kept | Flat start |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Distinct currency windows | D1 → D10 | 33 | 16/33 (48%) | 3 | 14 | 0 |
| Initial fall | D1 → D10 | 14 | 9/14 (64%) | 3 | 2 | 0 |
| Initial rise | D1 → D10 | 19 | 7/19 (37%) | 0 | 12 | 0 |
| At least 0.10% either way at D1 | D1 → D10 | 30 | 14/30 (47%) | 3 | 13 | 0 |
| Tariff posts only | D1 → D10 | 32 | 15/32 (47%) | 3 | 14 | 0 |
| One basket per D0 | D1 → D10 | 25 | 13/25 (52%) | 3 | 9 | 0 |
| Basket fell | D1 → D10 | 11 | 7/11 (64%) | 2 | 2 | 0 |
| Basket rose | D1 → D10 | 14 | 6/14 (43%) | 1 | 7 | 0 |
| Distinct windows, first close | D0 → D10 | 33 | 13/33 (39%) | 2 | 18 | 0 |
| First to tenth observed close | D0 → D9 | 33 | 11/33 (33%) | 6 | 16 | 0 |
| Before removing duplicate windows | D1 → D10 | 34 | 16/34 (47%) | 3 | 15 | 0 |
| All post rows incl. early and restricted marks | D1 → D10 | 42 | 17/42 (40%) | 6 | 19 | 0 |
| Wire day A, indicative | D1 → D10 | 16 | 4/16 (25%) | 5 | 7 | 0 |
| Wire day Q, indicative | D1 → D10 | 14 | 8/14 (57%) | 1 | 5 | 0 |
| All clocks and currencies, indicative | D1 → D10 | 73 | 30/73 (41%) | 12 | 31 | 0 |

The primary comparison uses 33 distinct currency windows on 25 D0 dates. It requires a post timestamp and 17:00 NY marks for pre, D0, D1, D9 and D10. RUB and UAH are indicative only. IDs 14 and 15 share the same CAD window. Count it once. The basket sensitivity equally weights the USD returns of distinct currencies on each first-close date. Five Greenland currencies share one catalyst. The Colombia dispute was already paused on Sunday before its first weekday mark. News overlaps, other USD drivers and stale prices can all change the apparent response.

## State before the timestamped, matched windows

Cells show median D1 / D10 % (n) from the same pre-close. Size uses the C12 trailing standardisation. Positioning uses the target currency contract when available, with no imputation. The [per-currency tables](t02_states.md) also show date-only and early-mark observations so every FX row has a prior-state record.

| Pre-event state | Rose | Fell | Flat |
| --- | ---: | ---: | ---: |
| 5 sessions | +0.26 / +0.07 (20) | +0.48 / +1.59 (13) | — / — (0) |
| 21 sessions | −0.08 / +0.21 (21) | +0.48 / +1.06 (12) | — / — (0) |
| Size | z < −1 | −1 to +1 | z > 1 |
| 5 sessions | +0.97 / +4.18 (3) | +0.29 / +0.44 (24) | −0.37 / −0.07 (6) |
| 21 sessions | +1.10 / +1.65 (3) | +0.30 / +0.25 (25) | −0.08 / −0.35 (5) |
| Other controls | Above | At or below | Cutoff |
| MA 50 | +0.26 / +0.21 (22) | +0.36 / +1.13 (11) | Mean |
| MA 200 | +0.31 / +0.62 (17) | +0.11 / +0.55 (16) | Mean |
| US 2y over 5 marks | +0.39 / +0.85 (21) | −0.27 / +0.23 (12) | 0 bp |
| US 2y over 21 marks | +0.43 / +0.83 (16) | +0.24 / +0.25 (17) | 0 bp |
| 20-day RV | +0.30 / +0.25 (13) | +0.30 / +0.74 (20) | 1× |
| Leveraged net | +0.51 / +1.34 (10) | −0.08 / +0.21 (13) | 0 |
| Net percentile | +0.48 / +1.03 (9) | −0.08 / +0.64 (14) | 50th |
| Weekly net change | +0.39 / +1.08 (12) | +0.31 / −0.05 (11) | 0 |

**KRW reference at 2026-12-18, 17:00 NY.** In USD it moved −1.34% from 2026-12-11 and −0.63% from 2026-11-19. It was below its 50-session and above its 200-session mean. RV was 0.91× its trailing median. US 2y moved +7.0 / +1.0 bp over 5 / 21 observations. There is no matched KRW leveraged-funds series.

**Closest distinct first-close dates across currencies (n=7).** C12 distances use the prior USD value of each currency, US yields, RV and DXY. Take the nearest currency on each D0 date. The search omits positioning because KRW has no matched series. A/B means above / at or below the 50- and 200-session means. These compare price states across different economies and policy instruments. The same-currency histories are in the [state tables](t02_states.md).

| ID · FX | Post | Pre | 5 / 21 % | MA | RV× | Distance | D1 / D10 % | Policy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 34 · KRW | 2025-07-30 | 2025-07-29 | −0.54 / −2.57 | BA | 0.78 | 0.587 | −0.282 / +0.618 | M |
| 48 · DKK | 2026-01-17 | 2026-01-16 | −0.31 / −1.26 | BA | 0.45 | 0.639 | +1.103 / +1.691 | N |
| 42 · CNH | 2025-10-10 | 2025-10-09 | −0.07 / −0.25 | AA | 0.55 | 0.967 | −0.005 / +0.164 | N |
| 45 · CAD | 2025-10-25 | 2025-10-24 | +0.18 / −0.40 | BB | 0.51 | 0.973 | +0.365 / −0.170 | N |
| 59 · EUR | 2026-07-24 | 2026-07-23 | −0.57 / +0.17 | BB | 0.75 | 1.006 | −0.081 / +1.586 | N |
| 46 · MXN | 2025-12-08 | 2025-12-08 | +0.22 / +1.00 | AA | 0.69 | 1.010 | +0.548 / +2.037 | N |
| 41 · CNH | 2025-09-13 | 2025-09-12 | +0.03 / +0.81 | AA | 0.50 | 1.114 | +0.287 / −0.070 | N |

## Event ledger

P and F are New York times. A and Q are publication dates only. For A/Q the pre-close precedes that date and D0 is the first close on or after it. Publication can lag the true statement, notably the tariff letters. Those returns are indicative. FX dates below use YY-MM-DD, at 17:00 NY unless the ending hour is shown. ✓ marks the primary sample. The [full windows](t02_events.csv) include D0 and D9 dates, mark hours and the D0-to-D10 classification.

### 2025 · demands and dispositions

| ID | NY timestamp or wire day | Target | Demand | 60d through | Code · evidence by | Finding |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 | 2025-01-21 A | Canada and Mexico | Tariff · 25% border duties by 1 Feb | 2025-03-22 | Y · 2025-03-04 | Both reach 25% after delay. USMCA relief from 7 Mar. |
| 02 | 2025-01-21 A | EU | Tariff · Buy additional US energy or face duties | 2025-03-22 | ? | Cannot attribute later broad trade measures to that condition. |
| 03 | 2025-01-22 A | China | Tariff · 10% from 1 Feb | 2025-03-23 | Y · 2025-02-04 | First 10% China surcharge. |
| 04 | 2025-01-22 10:46:08 P | Russia | Sanctions · High duties and sanctions absent Ukraine deal | 2025-03-23 | ? | March tightening reported. No clear match to broad new package. |
| 05 | 2025-01-26 13:28:31 P | Colombia | Tariff · 25% then 50% plus sanctions over repatriation | 2025-03-27 | N · 2025-01-26 | Deal put tariff and financial threat on hold. No matching duty. Visa measures outside this test. |
| 06 | 2025-01-30 A | Canada and Mexico | Tariff · Restates 1 Feb 25% border plan | 2025-03-31 | Y · 2025-03-04 | 1 Feb announcement. Delayed until 4 Mar, same action as the January warning. |
| 07 | 2025-02-14 Q | Canada and France | Tariff · Digital services tax retaliation | 2025-04-15 | ? | Weak attribution. No separate duty identified for this demand. |
| 08 | 2025-02-27 Q | EU | Tariff · 25% general duty | 2025-04-28 | M · 2025-04-05 | Broader reciprocal package began at 10%. No sustained EU-wide 25% in panel. |
| 09 | 2025-02-27 08:46:03 P | Canada and Mexico | Tariff · Renewed 4 Mar border levy after pause | 2025-04-28 | Y · 2025-03-04 | 25% introduced. Same policy as the January threat. |
| 10 | 2025-02-27 08:46:03 P | China | Tariff · Additional 10 points on 4 Mar | 2025-04-28 | Y · 2025-03-04 | Second increment takes China surcharge to 20%. |
| 11 | 2025-03-04 12:40:52 P | Canada | Tariff · Match retaliatory tariffs one for one | 2025-05-03 | N | No new Canada-specific reciprocal levy. The border rate predates the warning. |
| 12 | 2025-03-07 09:17:41 P | Russia | Sanctions · Large bank sanctions and tariffs pending ceasefire | 2025-05-06 | ? | 13 Mar tightening is ambiguous on bank coverage. No confirmed match. |
| 13 | 2025-03-07 A | Canada | Tariff · New reciprocal levies on dairy and lumber | 2025-05-06 | N | No new Canadian reciprocal rate in 60 days. Later wood duties fall outside. |
| 14 | 2025-03-10 23:18:05 P | Canada | Tariff · Promises reciprocal tariff recovery in April over power surcharge | 2025-05-09 | N | No new Canada-specific reciprocal rate. Separate next-day metals escalation reversed. |
| 15 | 2025-03-11 10:15:41 P | Canada | Tariff · Double metals to 50% over Ontario power charge | 2025-05-10 | N · 2025-03-12 | Escalation reversed. Steel only reaches 50% in June, outside 60 days. |
| 16 | 2025-03-12 Q | Canada and EU | Tariff · Further tariffs in response to retaliation | 2025-05-11 | ? | Subsequent EU and metals actions lack clear attribution to the retaliation warning. |
| 17 | 2025-03-13 07:58:38 P | EU incl. France | Tariff · 200% alcohol levy over whiskey retaliation | 2025-05-12 | N | French wine schedule lacks a 200% tariff. Broad reciprocal duty is distinct. |
| 18 | 2025-03-27 01:50:56 P | Canada and EU | Tariff · Extra levies if the two coordinate against US | 2025-05-26 | ? | No joint-retaliation penalty identifiable in later general changes. |
| 19 | 2025-04-07 11:14:24 P | China | Tariff · Another 50 points if Beijing does not withdraw retaliation | 2025-06-06 | Y · 2025-04-09 | Reciprocal tier moves from 34% to 84%. |
| 20 | 2025-04-10 18:58:03 P | Mexico | Tariff · Tariffs and sanctions over water treaty | 2025-06-09 | N · 2025-04-28 | Water accord. No matching new Mexican duty in the panel. |
| 21 | 2025-04-26 09:35:04 P | Russia | Sanctions · Floats banking or secondary sanctions on Putin | 2025-06-25 | ? | Conditional question. Hesitation reported 28 May. No verified matching action. |
| 22 | 2025-05-08 16:38:26 P | Russia and Ukraine | Sanctions · More sanctions for violating a proposed ceasefire | 2025-07-07 | ? | Contingent and ambiguous on the sanctioned party. No confirmed matching designations. |
| 23 | 2025-05-23 07:43:43 P | EU | Tariff · 50% from 1 Jun | 2025-07-22 | N · 2025-05-25 | Postponed to 9 Jul. A lower demand in July and no matching 50% within 60 days. |
| 24 | 2025-05-26 Q | Russia | Sanctions · Considering further sanctions over war | 2025-07-25 | ? | Hesitation reported 28 May. No matching escalation independently confirmed. |
| 25 | 2025-06-25 Q | Spain | Tariff · Double Spanish duties over NATO spending | 2025-08-24 | N | No premium over Germany in reciprocal tiers. EU customs union. |
| 26 | 2025-06-27 13:44:19 P | Canada | Tariff · Tariff notice within a week over digital services tax | 2025-08-26 | N · 2025-06-30 | Tax withdrawn. August fentanyl surcharge is a separate action. |
| 27 | 2025-07-07 A | Japan | Tariff · Letter sets 25% from 1 Aug | 2025-09-05 | M · 2025-08-07 | 22 Jul agreement for 15% replaces 25%. |
| 28 | 2025-07-07 A | South Korea | Tariff · Letter sets 25% from 1 Aug | 2025-09-05 | M · 2025-08-07 | 30 Jul agreement for 15% replaces 25%. |
| 29 | 2025-07-10 A | Brazil | Tariff · 50% tariff | 2025-09-08 | Y · 2025-08-07 | 30 Jul order adds 40 points to 10% with exclusions, visible by 7 Aug. |
| 30 | 2025-07-11 A | Canada | Tariff · 35% tariff | 2025-09-09 | Y · 2025-08-01 | 35% on covered products takes effect with USMCA carve-out. |
| 31 | 2025-07-12 A | EU | Tariff · 30% import duty | 2025-09-10 | M · 2025-08-07 | 27 Jul deal replaces the threat with a 15% floor. |
| 32 | 2025-07-12 A | Mexico | Tariff · 30% import duty | 2025-09-10 | N · 2025-07-31 | 90-day reprieve leaves border rate at 25%. |
| 33 | 2025-07-30 08:09:13 P | India | Tariff · 25% plus a Russia-related penalty | 2025-09-28 | Y · 2025-08-27 | 25% in 7 Aug schedule. Extra 25 points from 27 Aug, subject to exemptions. |
| 34 | 2025-07-30 15:52:22 P | South Korea | Tariff · Restates 25% as the fallback pending concessions | 2025-09-28 | M · 2025-08-07 | Same evening settlement at 15%, visible from 7 Aug. Same action as 7 Jul. |
| 35 | 2025-07-31 A | Russia | Sanctions · Expects to impose sanctions over Ukraine | 2025-09-29 | ? | Cannot establish a matching designation during this window. October oil action is later. |
| 36 | 2025-08-04 10:50:47 P | India | Tariff · Escalate duty over Russian oil purchases | 2025-10-03 | Y · 2025-08-27 | Same 25-point penalty as the July India warning. One action behind two statements. |
| 37 | 2025-08-07 A | China | Tariff · Possible new tariffs over Russian oil | 2025-10-06 | N · 2025-08-16 | Hold reported. No new China tier through early October. |
| 38 | 2025-08-22 Q | Russia | Sanctions · Sanctions possible in two weeks | 2025-10-21 | ? | 22 Oct oil sanctions land 61 days after this report. Earlier matching action unconfirmed. |
| 39 | 2025-08-27 Q | Russia | Sanctions · Prepared to impose economic sanctions | 2025-10-26 | Y · 2025-10-22 | Treasury sanctions two Russian oil groups over the war. Repeated in September. |
| 40 | 2025-09-13 07:15:04 P | Russia | Sanctions · Major sanctions conditional on NATO action | 2025-11-12 | Y · 2025-10-22 | Treasury targets Rosneft and Lukoil. Same action as August. NATO condition unverified. |
| 41 | 2025-09-13 07:15:04 P | China | Tariff · 50–100% in concert with NATO until war ends | 2025-11-12 | N | Conditional allied proposal. US reciprocal tier stays at 10% throughout. No new oil-related China levy. |
| 42 | 2025-10-10 10:57:52 P | China | Tariff · Large increase specified later that day as +100 points | 2025-12-09 | N · 2025-10-30 | Trade truce and subsequent China cut. No 100-point addition. |
| 43 | 2025-10-15 Q | Spain | Tariff · Tariff over NATO burden sharing | 2025-12-14 | N | Again no separate Spanish tier relative to Germany. |
| 44 | 2025-10-20 Q | Colombia | Tariff · Higher duty over drug policy | 2025-12-19 | N | 24 Oct sanctions on Petro and associates are separate. No country duty increase. |
| 45 | 2025-10-25 16:30:10 P | Canada | Tariff · Additional 10 points over Reagan advertisement | 2025-12-24 | N | Canada-specific border tier stays at 35% throughout the window. |
| 46 | 2025-12-08 17:55:33 P | Mexico | Tariff · 5% over water deliveries | 2026-02-06 | N | No matching addition. Country-specific border rate unchanged through the window. |

### 2025 · target currency returns in USD

| ID | FX | Use | Pre | D1 | D10 | D1 % | D10 % | D1→10 | 1st % | 10th % | 1st→10th |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 A | CAD | · | 25-01-20 | 25-01-22 | 25-02-04 | −0.48 | −0.10 | partial | −0.11 | −0.85 | kept |
| 01 A | MXN | · | 25-01-20 | 25-01-22 | 25-02-04 | +0.03 | −0.05 | full | −0.57 | +0.76 | full |
| 02 A | EUR | · | 25-01-20 | 25-01-22 | 25-02-04 | −0.07 | −0.37 | kept | +0.12 | −0.71 | full |
| 03 A | CNH | · | 25-01-21 | 25-01-23 | 25-02-05 | −0.28 | −0.20 | partial | −0.21 | −0.27 | kept |
| 04 P | RUB | · | 25-01-21 16h | 25-01-23 | 25-02-05 16h | −0.25 | +2.44 | full | +0.53 | +0.13 | partial |
| 05 P | COP | ✓ | 25-01-24 | 25-01-28 | 25-02-10 | −0.99 | +0.85 | full | −0.36 | +1.30 | full |
| 06 A | CAD | · | 25-01-29 | 25-01-31 | 25-02-13 | −0.74 | +1.60 | full | −0.51 | +0.77 | full |
| 06 A | MXN | · | 25-01-29 | 25-01-31 | 25-02-13 | −0.72 | +0.60 | full | −0.98 | −0.08 | partial |
| 07 Q | CAD | · | 25-02-13 | 25-02-17 | 25-02-28 | +0.07 | −1.89 | full | +0.09 | −1.68 | full |
| 07 Q | EUR | · | 25-02-13 | 25-02-17 | 25-02-28 | +0.18 | −0.85 | full | +0.26 | −0.63 | full |
| 08 Q | EUR | · | 25-02-26 | 25-02-28 | 25-03-13 | −1.05 | +3.50 | full | −0.82 | +3.84 | full |
| 09 P | CAD | ✓ | 25-02-26 | 25-02-28 | 25-03-13 | −0.89 | −0.72 | partial | −0.68 | −0.23 | partial |
| 09 P | MXN | ✓ | 25-02-26 | 25-02-28 | 25-03-13 | −0.64 | +1.67 | full | −0.40 | +1.20 | full |
| 10 P | CNH | ✓ | 25-02-26 | 25-02-28 | 25-03-13 | −0.39 | +0.25 | full | −0.49 | +0.36 | full |
| 11 P | CAD | ✓ | 25-03-03 | 25-03-05 | 25-03-18 | +0.97 | +1.28 | kept | +0.59 | +1.35 | kept |
| 12 P | RUB | · | 25-03-06 13h | 25-03-10 | 25-03-21 16h | +2.00 | +5.62 | kept | −0.85 | +5.25 | full |
| 13 A | CAD | · | 25-03-06 | 25-03-10 | 25-03-21 | −0.99 | −0.40 | partial | −0.52 | −0.19 | partial |
| 14 P | CAD | ✓ | 25-03-10 | 25-03-12 | 25-03-25 | +0.48 | +1.13 | kept | +0.04 | +0.85 | kept |
| 15 P | CAD | dup | 25-03-10 | 25-03-12 | 25-03-25 | +0.48 | +1.13 | kept | +0.04 | +0.85 | kept |
| 16 Q | CAD | · | 25-03-11 | 25-03-13 | 25-03-26 | −0.05 | +1.16 | full | +0.44 | +1.10 | kept |
| 16 Q | EUR | · | 25-03-11 | 25-03-13 | 25-03-26 | −0.61 | −1.53 | kept | −0.29 | −1.17 | kept |
| 17 P | EUR | ✓ | 25-03-12 | 25-03-14 | 25-03-27 | −0.08 | −0.79 | kept | −0.32 | −1.24 | kept |
| 18 P | CAD | ✓ | 25-03-26 | 25-03-28 | 25-04-10 | −0.34 | +2.03 | full | −0.26 | +1.34 | full |
| 18 P | EUR | ✓ | 25-03-26 | 25-03-28 | 25-04-10 | +0.73 | +4.18 | kept | +0.46 | +1.82 | kept |
| 19 P | CNH | ✓ | 25-04-04 | 25-04-08 | 25-04-21 | −1.76 | +0.02 | full | −0.66 | −0.12 | partial |
| 20 P | MXN | ✓ | 25-04-10 | 25-04-14 | 25-04-25 | +1.85 | +4.88 | kept | +0.64 | +4.41 | kept |
| 21 P | RUB | · | 25-04-25 | 25-04-29 16h | 25-05-12 | +0.63 | +2.66 | kept | +0.24 | +0.17 | partial |
| 22 P | RUB | · | 25-05-08 15h | 25-05-12 | 25-05-23 16h | +2.37 | +3.46 | kept | −0.12 | +3.49 | full |
| 22 P | UAH | · | 25-05-08 15h | 25-05-12 12h | 25-05-23 16h | −0.26 | −0.15 | partial | −0.17 | +0.007 | full |
| 23 P | EUR | ✓ | 25-05-22 | 25-05-26 | 25-06-06 | +0.95 | +1.03 | kept | +0.75 | +1.46 | kept |
| 24 Q | RUB | · | 25-05-23 16h | 25-05-27 10h | 25-06-09 16h | −0.68 | +1.29 | full | −0.13 | +1.32 | full |
| 25 Q | EUR | · | 25-06-24 | 25-06-26 | 25-07-09 | +0.80 | +0.98 | kept | +0.44 | +1.01 | kept |
| 26 P | CAD | ✓ | 25-06-26 | 25-06-30 | 25-07-11 | +0.24 | −0.36 | full | −0.30 | −0.11 | partial |
| 27 A | JPY | · | 25-07-04 | 25-07-08 | 25-07-21 | −1.41 | −1.94 | kept | −1.08 | −2.92 | kept |
| 28 A | KRW | · | 25-07-04 | 25-07-08 | 25-07-21 | −0.55 | −1.47 | kept | −0.94 | −2.05 | kept |
| 29 A | BRL | · | 25-07-09 | 25-07-11 | 25-07-24 | +0.30 | +0.99 | kept | +0.79 | +0.99 | kept |
| 30 A | CAD | · | 25-07-10 | 25-07-14 | 25-07-25 | −0.36 | −0.33 | partial | −0.25 | +0.14 | full |
| 31 A | EUR | · | 25-07-11 | 25-07-15 | 25-07-28 | −0.76 | −0.88 | kept | −0.22 | +0.43 | full |
| 32 A | MXN | · | 25-07-11 | 25-07-15 | 25-07-28 | −0.94 | −0.69 | partial | −0.52 | +0.47 | full |
| 33 P | INR | · | 25-07-29 14h | 25-07-31 16h | 25-08-13 | −0.45 | −0.38 | partial | −0.65 | −0.56 | partial |
| 34 P | KRW | ✓ | 25-07-29 | 25-07-31 | 25-08-13 | −0.28 | +0.62 | full | −0.33 | +0.30 | full |
| 35 A | RUB | · | 25-07-30 | 25-08-01 | 25-08-14 15h | +1.26 | +1.64 | kept | +0.91 | +1.73 | kept |
| 36 P | INR | · | 25-08-01 | 25-08-05 15h | 25-08-18 | −0.65 | −0.06 | partial | −0.45 | −0.31 | partial |
| 37 A | CNH | · | 25-08-06 | 25-08-08 | 25-08-21 | −0.06 | +0.03 | full | +0.05 | +0.04 | partial |
| 38 Q | RUB | · | 25-08-21 14h | 25-08-25 | 25-09-05 | −0.34 | −0.89 | kept | −0.16 | −0.77 | kept |
| 39 Q | RUB | · | 25-08-26 | 25-08-28 | 25-09-10 16h | +0.37 | −4.45 | full | +0.31 | −3.62 | full |
| 40 P | RUB | · | 25-09-12 | 25-09-16 13h | 25-09-29 | −0.03 | −0.09 | kept | +0.55 | −0.66 | full |
| 41 P | CNH | ✓ | 25-09-12 | 25-09-16 | 25-09-29 | +0.29 | −0.07 | full | +0.07 | −0.26 | full |
| 42 P | CNH | ✓ | 25-10-09 | 25-10-13 | 25-10-24 | −0.005 | +0.16 | full | −0.13 | +0.19 | full |
| 43 Q | EUR | · | 25-10-14 | 25-10-16 | 25-10-29 | +0.69 | −0.06 | full | +0.33 | +0.38 | kept |
| 44 Q | COP | · | 25-10-17 16h | 25-10-21 | 25-11-03 16h | −1.50 | −0.60 | partial | −1.39 | −0.57 | partial |
| 45 P | CAD | ✓ | 25-10-24 | 25-10-28 | 25-11-10 | +0.36 | −0.17 | full | +0.05 | −0.35 | full |
| 46 P | MXN | ✓ | 25-12-08 | 25-12-10 | 25-12-23 | +0.55 | +2.04 | kept | +0.37 | +1.56 | kept |

### 2026 · demands and dispositions

| ID | NY timestamp or wire day | Target | Demand | 60d through | Code · evidence by | Finding |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 47 | 2026-01-05 A | India | Tariff · Higher duty over Russian crude | 2026-03-06 | N · 2026-02-02 | Instead a cut announced and oil-related increment comes off in February. |
| 48 | 2026-01-17 11:19:14 P | Denmark, Norway, Sweden, France, Germany, UK, Netherlands, Finland | Tariff · Greenland ultimatum, 10% from 1 Feb then 25% in June | 2026-03-18 | N · 2026-01-21 | Explicitly withdrawn after framework. One demand, five currencies. Later global duty unrelated. |
| 49 | 2026-01-20 Q | France | Tariff · 200% on wine over Board of Peace | 2026-03-21 | N | No qualifying French wine increase. Global duty in February is a separate measure. |
| 50 | 2026-01-24 08:57:47 P | Canada | Tariff · 100% conditional on a China deal | 2026-03-25 | N | No matching rise through the court ruling or under the replacement duty. |
| 51 | 2026-01-26 16:57:09 P | South Korea | Tariff · Raise 15% to 25% over delayed ratification | 2026-03-27 | N | No new Korea-wide 25% tier. Korea affirms deal after court ruling. |
| 52 | 2026-01-29 18:29:25 P | Canada | Tariff · 50% on aircraft over Gulfstream certification | 2026-03-30 | N · 2026-02-24 | Canada approved jets. No new 50% aircraft tariff identified. |
| 53 | 2026-04-29 17:48:56 P | Germany | Troops · Review a reduction in US troop levels | 2026-06-28 | Y · 2026-05-02 | 5,000-person withdrawal plan reported by 2 May. Decision only. Redeployment unverified. |
| 54 | 2026-04-30 Q | Italy and Spain | Troops · Signals probable troop reductions | 2026-06-29 | ? | A Europe-wide review does not establish either named decision. |
| 55 | 2026-05-01 11:50:28 P | EU | Tariff · Raise imported cars and trucks to 25% next week | 2026-06-30 | N · 2026-05-07 | New deadline on 7 May, parliamentary assent in June. No new matching step in May. |
| 56 | 2026-05-02 Q | Germany | Troops · Further reduction beyond 5,000 | 2026-07-01 | ? | Prior 5,000 plan excluded. No confirmation of an additional directive. |
| 57 | 2026-05-07 15:07:31 P | EU | Tariff · Raise duties absent implementation by 4 July | 2026-07-06 | N · 2026-06-16 | Parliament approved agreement. No related hike in this window. |
| 58 | 2026-07-17 15:24:49 P | Canada | Tariff · Add cost of wildfire smoke to tariffs | 2026-09-15 | N | President distinguished farm dispute on 21 Jul. No smoke duty identified. |
| 59 | 2026-07-24 13:06:10 P | EU | Tariff · Substantial tariff in retaliation for tech fines | 2026-09-22 | N | Forced-labour action already effective that day. No related change through 22 Sep. |
| 60 | 2026-07-24 15:35:33 F | Canada | Tariff · Renewed wildfire tariff after distinction from farm dispute | 2026-09-22 | N | August measures cover alcohol, dairy and vehicles. No smoke-specific duty found. |
| 61 | 2026-08-24 09:38:26 P | Canada | Tariff · 50% on all autos, parts and steel from 1 Jan 2027 | 2026-10-23 | ? | Scheduled beyond horizon. September list changes do not confirm a binding order for this package. |
| 62 | 2026-11-12 07:04:10 P | Mexico | Tariff · Double tariffs if migrant groups proceed | 2027-01-11 | C | 60 days end after the data cut. No final result assigned. |

### 2026 · target currency returns in USD

| ID | FX | Use | Pre | D1 | D10 | D1 % | D10 % | D1→10 | 1st % | 10th % | 1st→10th |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 47 A | INR | · | 26-01-02 | 26-01-06 | 26-01-19 | −0.14 | −0.97 | kept | −0.23 | −0.76 | kept |
| 48 P | DKK | ✓ | 26-01-16 | 26-01-20 | 26-02-02 | +1.10 | +1.69 | kept | +0.41 | +2.21 | kept |
| 48 P | NOK | ✓ | 26-01-16 | 26-01-20 | 26-02-02 | +0.98 | +4.02 | kept | +0.34 | +4.79 | kept |
| 48 P | SEK | ✓ | 26-01-16 | 26-01-20 | 26-02-02 | +1.10 | +2.86 | kept | +0.21 | +3.46 | kept |
| 48 P | EUR | ✓ | 26-01-16 | 26-01-20 | 26-02-02 | +1.10 | +1.65 | kept | +0.41 | +2.17 | kept |
| 48 P | GBP | ✓ | 26-01-16 | 26-01-20 | 26-02-02 | +0.48 | +2.15 | kept | +0.35 | +2.31 | kept |
| 49 Q | EUR | · | 26-01-19 | 26-01-21 | 26-02-03 | +0.36 | +1.48 | kept | +0.69 | +1.24 | kept |
| 50 P | CAD | ✓ | 26-01-23 | 26-01-27 | 26-02-09 | +0.93 | +1.08 | kept | −0.04 | +0.21 | full |
| 51 P | KRW | ✓ | 26-01-23 | 26-01-27 | 26-02-09 | +0.98 | −0.80 | full | +0.01 | −1.19 | full |
| 52 P | CAD | ✓ | 26-01-29 | 26-02-02 | 26-02-13 | −1.41 | −0.94 | partial | −0.96 | −0.89 | partial |
| 53 P | EUR | ✓ | 26-04-29 | 26-05-01 | 26-05-14 | +0.39 | −0.05 | full | +0.47 | +0.32 | partial |
| 54 Q | EUR | · | 26-04-29 | 26-05-01 | 26-05-14 | +0.39 | −0.05 | full | +0.47 | +0.32 | partial |
| 55 P | EUR | ✓ | 26-04-30 | 26-05-04 | 26-05-15 | −0.33 | −0.90 | kept | −0.08 | −0.52 | kept |
| 56 Q | EUR | · | 26-05-01 | 26-05-05 | 26-05-18 | −0.24 | −0.55 | kept | −0.25 | −0.82 | kept |
| 57 P | EUR | ✓ | 26-05-06 | 26-05-08 | 26-05-21 | +0.31 | −1.11 | full | −0.21 | −1.05 | kept |
| 58 P | CAD | ✓ | 26-07-16 | 26-07-20 | 26-07-31 | −0.20 | +0.21 | full | +0.14 | +0.23 | kept |
| 59 P | EUR | ✓ | 26-07-23 | 26-07-27 | 26-08-07 | −0.08 | +1.59 | full | −0.06 | +1.29 | full |
| 60 F | CAD | · | 26-07-23 | 26-07-27 | 26-08-07 | −0.28 | +1.04 | full | −0.07 | +0.51 | full |
| 61 P | CAD | ✓ | 26-08-21 | 26-08-25 | 26-09-07 | −0.54 | −0.35 | partial | −0.56 | −0.50 | partial |
| 62 P | MXN | ✓ | 26-11-11 | 26-11-13 | 26-11-26 | +0.30 | −5.68 | full | −0.04 | −5.12 | kept |

## Related reports outside the direct count

A threat to unnamed oil buyers or arms suppliers leaves the country facing the new charge unknown. No IRR or CUP return is inferred. The Yahoo hourly feed gives one unchanged CUP quote on all 510 observed weekdays in the scan. Its USDIRR series jumps by a factor of over 20 from 31 Dec 2025 to 6 Jan 2026. These indicative prices cannot establish a response in the traded market. The table includes illustrative exclusions and recent context.

| Date | Issue | Why separate | References |
| --- | ---: | ---: | ---: |
| 2025-01-09 | Biden and Russian oil | News about impending action without a direct presidential warning. Treasury announced designations on 10 Jan. | Wf5a9205647a52ed2 W1b82a24736944424 Tjy2777 |
| 2025-01-14 | Biden and Cuba | Proposed easing of existing sanctions. | W01b6974be3141ad5 W59074ae7bd809d52 |
| 2025-01-30 | 100% on BRICS currency substitution | Bloc-wide. No specific member singled out in the warning. | P113920366067218393 |
| 2025-03-24 | 25% on Venezuelan oil buyers | Same-day discretionary authority reported. Unnamed third countries bear any duty. | P114217914259825110 W37786ae742d264f9 W5017274bf978f874 |
| 2025-03-31 | Russian oil buyers if peace deal blocked | Secondary threat. Direct liable country unspecified. | Wba0769d0b39d8c3d Wa03ba3d5846c8c54 Wb0f2fee73104d9c4 |
| 2025-05-01 | Iranian oil customers | 8 May Treasury designations include a refinery. No blanket charge established. Buyers unspecified ex ante. | P114433959082847679 Wb02d046d6aadd4dd Tsb0135 |
| 2025-06-30 | Japan rice dispute | Letter signalled but no express tariff threat in this post. The 7 Jul letters are in the main table. | P114773601644828833 Wb4e32073be37534d We798355b99e3f564 |
| 2025-07-06 | Additional 10% over BRICS alignment | Unspecified countries adopting the bloc’s policies. | P114809574296066307 Wa6c44a869376a71b |
| 2025-07-14 | 100% over Russia and Ukraine | Secondary tariff language in companion reports. Additional 25 points for India in August do not implement a universal 100% penalty. | W01e2e975abd54fc2 W02a51661e47d7d3c Wbc49d58ba11c460a W99a60e1f9260022f Wacec26ae03722641 Rrev_20 |
| 2025-09-09 | 100% on China and India over Russia | Requested EU action per Reuters on 10 Sep. US implementation ambiguous. | W1b439382ddb81780 W1fe19cee282f15bf |
| 2026-01-11 | Cuba oil and funding warning | Cutoff of Venezuelan supplies reported by 13 Jan. The warning did not specify a new US designation or duty on Cuba. The CUP quote is static. | P115876460615555838 Wc02c984f1c5c9033 W51787fde33a56af9 |
| 2026-01-12 | 25% on Iran trading partners | Order reported 7 Feb. Authority for future charges does not establish collection from a named trading partner. | P115884319075881590 W068b3ec6515468e4 We0c68cee3cadc373 |
| 2026-01-29 | Duties on oil suppliers to Cuba | No supplier specified. A direct expansion of sanctions on Cuba was reported 1 May, outside 60 days and a different instrument. | W989325826b23c712 W03438ded38056126 W3c6f5b9e825e2086 W7aca144cf347c7fd |
| 2026-04-08 | 50% on Iran weapons suppliers | No supplier country identified by the statement. | P116368854361048135 W3a655e9fc6787782 W4f634c9a1c6b5531 |
| 2026-06-26 | 100% over digital services taxes | Unspecified European and other countries. Conditional on individual legislation. | P116817320899062447 |
| 2026-07-19 | Add Iran to Russia sanctions legislation | Legislative request reiterated 29 Jul. Treasury campaign in August does not establish enactment of this proposal. | P116946506480346191 F9684416 F9699095 Tsb0613 |
| 2026-08-16 | South Korea drills | Exercise reduction, distinct from a standing force withdrawal. | P117107215379637520 |
| 2026-08-21 | Sanctions on Iran partners | Unspecified parties. Treasury announced the campaign 24 Aug. A 20 Aug warning by the Treasury secretary is distinct from a presidential statement. | Wa3774fc267c88f0f F9729722 Tsb0613 |
| 2026-12-07 | US government shutdown, incl. Ukraine | Domestic funding ultimatum with a global troop contingency. No bilateral withdrawal threat directed at Ukraine. Window remains open. | P117746419851110130 |
| 2026-12-18 | US troop terms in South Korea | Talks on conditions for troops to remain and on fair terms. No explicit exit order, threat date or rate in these dispatches. Window remains open. | F9901304 F9901309 F9901310 F9901339 |

## Coverage and reproduction

| Public archive | First | Last | Rows | Word hits | Empty text |
| --- | ---: | ---: | ---: | ---: | ---: |
| Presidential account | 2025-01-21 | 2026-12-10 | 13715 | 492 | 3848 |
| FinancialJuice | 2026-07-17 | 2026-12-18 | 28502 | 586 | 0 |
| Bloomberg metadata | 2025-01-01 | 2026-08-21 | 40386 | 2757 | 0 |
| Reuters metadata | 2025-01-01 | 2026-08-22 | 284734 | 7671 | 0 |

The screen starts with public wire metadata on 1 Jan 2025. Among 6,015 records from 1–20 Jan, I found no attributable prospective warning by President Biden meeting the rule. The Russian designation and Cuba easing reports are above. President-elect remarks are outside the presidential sample. The Trump account screen starts at noon NY on 20 Jan. Publication times are the source fields. Archive ingestion and revisions can be later. The 18 Dec feed capture was archived after the close. The latest included publication is before the cut.

Word hits use tariff, sanction, troop, withdraw, duties, duty, levy, levies, pull out and pull back. I reviewed candidate warnings and follow-up evidence by hand. I kept prospective public demands attributed to the US president against a named country or customs area, grouped same-demand same-day repeats and omitted unspecific global measures, company targets, domestic deployments, retrospective comments, relief and standalone implementation announcements. This is a selected list. Text-free images, translation, paraphrase, missing days and incomplete coverage limit recall. The later period depends especially heavily on posts and the feed.

Use the ID in [calls](t02_calls.csv) to find the statement, wire and proof references. The [reference index](t02_references.csv) gives dates, source and timestamp where available. P is the public post ID. F is the feed GUID. W is the first 16 hex characters of the v7 article ID, unique in these years. The metadata codes A, V and Q mean attributed, first-party and quarantined. Only publication metadata is used. T identifies US Treasury releases. R identifies the Yale Budget Lab tariff-tracker revision, using policy_effective_date where supplied.

The [tariff checks](t02_tariffs.csv) report maximum statutory lines in Yale’s actual snapshots through 24 Jul 2026, in percentage points, before the anchor and at each change to the deadline. recip covers IEEPA reciprocal and related country rates, fent covers border and China duties and s122 covers the replacement surcharge. Steel, aircraft, wine and autos check CA 7208, CA 8802, FR 2204 and DE 8703 respectively. DE is an EU proxy. These maxima can miss exemptions, brief changes or new measures under other authorities. A scheduled tier may appear before legal commencement, including China’s 34% April baseline. The later revision log through 4 Dec and dated reports supplement the snapshots. N is a research classification and cannot rule out every legal action.

For KRW, INR, BRL, COP, RUB and UAH take the last available Yahoo hourly close ending by 17:00 NY on observed weekdays, excluding 1 Jan and 25 Dec. A bar stamped 16:00 NY ends at 17:00. Earlier closes use prior-date US controls. BIS daily marks before 2025 warm up C12 features. The source switch can affect early states and a recorded hour does not guarantee fresh liquidity. Other pairs use [shared market clocks](README.md). Run `python code/t02.py` after shared markets. The [input receipts](t02_sources.csv) pin archive URLs and checksums. [Clock checks](t02_clocks.csv) pin dated hourly and warm-up series. No external article links or images are followed.
