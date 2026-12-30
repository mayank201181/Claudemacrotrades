# D13 coverage · 27 December 2026

**How to read this.** “Done” applies to the specified calculation on the documented observations. “Partial” means the intended history, timing, market, source or verification has a material gap. “Not done” identifies a requested result for which no defensible observation was available. The gaps are part of the result.

[Short note](stands_out.md) · [Digest](codex_research.json) · [Frozen candidates](confirm_candidates.md) · [Rebuild](code/README.md)

**122 topic checks** · 74 done · 47 partial · 1 not done. These counts exclude the shared checks. The official 2027 Indian budget date remains unverified.

## Shared checks

| Scope | Item | Status | Evidence or limitation |
|---|---|---|---|
| All | Input control | done | Fetched main, verified the task blob at 9c165acd67e6403f3b6f64e9d5028fac84828e91 before reading it. SHA-256 3ab2470360c8c742a2f7df9e6a19d24202a4a900eeb9ab7deaac963fd530584d. |
| 1 | Prioritise oil | done | First commit c2cf0fe isolates the weekend study and shared inputs. Later checks keep minute quotes separate. |
| All | Scope and horizon | done | Descriptive scan for 28 Dec 2026–29 Jan 2027. No confirmatory exercise or trade recommendation. Outcomes stop at completed marks. |
| All | Public data and source records | done | Dated ledgers link to the public evidence used. [Common source receipts](data/source_receipts.csv) include coverage checks. The topic files below hold additional source records. References quoted by an archive are identified as such. |
| All | Check 22, 23, 24 and 25 Dec before use | done | [Common audit](data/market_dates.csv) plus [capacity](data/t02_marks.csv), [equity support](data/t03_marks.csv), [oil and yields](data/t04_sources.csv), [ranks](data/t05_dates.csv), [forecasts](data/t06_dates.csv), [gas](data/t08_sources.csv) and [India](data/t09_sources.csv). |
| All | Last close and recency | partial | Some series end before 24 Dec. The clock table below and individual source files distinguish the observation dates from the report date. |
| All | Missing marks | done | Explicit unresolved blanks invalidate the affected return or state. A non-session is excluded only on a documented clock. Absent records can still be indistinguishable from holidays in a source without a calendar. |
| All | FX bar dating | done | ECB dates use same-date EUR legs, H.10 its publication series’ observation date, dealer bars the completed minute or NY close. Yahoo hourly labels are bar starts. No unadjusted Yahoo daily FX bar is assumed to be the New York close. |
| All | C12 definitions | done | [Adapted code](code/states.py) and the publication calendar from ba4d863e9534369c48c5da76053eee7df9c95d18. Per-market availability and deviations are recorded below. |
| All | 31 Dec boundary | done | Split legs use the last actual close on or before 31 Dec. Where a calculation is restricted to same-year paths, no year-crossing total enters it. A pre-year-end leg can be zero when the entry itself is the last December close. [Prior-price and US 2y legs](data/pre_event_turns.csv) record the source file, one-based data row excluding headers, field, session count and both marks. Additional topic files cover formation and outcome windows on their own clocks. |
| All | Event windows and reference counts | done | The tables name the prior mark and horizons. Detailed files give dates, counts or dated row keys. Longer shock windows are background, not caused by the event. Comparisons include eligible event dates unless otherwise specified. |
| All | Thin groups | done | THIN for the highlighted groups of ten or fewer, with dates and one-sided binomial reference chances in the topic notes or split files. Overlap, non-independence and selection limit interpretation. |
| All | Reader outputs | done | Eight ranked observations, ten sections with tables and one chart each, ten digest entries, three written rules, topic checks and sources wanted. |

## By request

| Topic | Item | Status | Evidence or limitation |
|---|---|---|---|
| 1 | Weekend inventory 2005–25 Dec 2026 | partial | 78 sourced weekends. First report time and exhaustive coverage cannot be guaranteed. Christmas week pending. |
| 1 | Brent and WTI open, +60 min, Monday and next settlement | partial | Daily close proxies plus Wednesday. Exchange-labelled hourly marks only from late 2024, often different opens. Separate [minute quote check](detail/t01_quotes.md) for 2005–25. ICE screen and expired named contracts incomplete. |
| 1 | Christmas starting marks and generic contract identification | done | [February and March price matches](detail/t01_delivery.csv) compare hourly and daily CL and BZ through 24 Dec. No Sunday outcome observed. |
| 1 | Percentage kept and cost of waiting | done | Signed gap at H1 and each close, half-gap retention, extension versus giveback at H1 and 09:00 Singapore with like-clock bases in [tables](detail/t01_tables.md). |
| 1 | Second-side corroboration and physical interruption | partial | 25 uncertain confirmations and 55 unresolved flow outcomes kept separate. |
| 1 | Prior week, OVX and last two December weeks | done | Weekly signs, prior 252-close OVX threshold with one-session lag check, 18–31 Dec. Unknown values stay out of both sides. |
| 1 | Seven Asian market comparisons | partial | Each has first-hour and Monday observations. Some series have only two years of intraday data and different local hours. |
| 1 | C12 pre-event splits | partial | 5/21, trend, US two-year, RV, available TFF. FX uses ECB reference crosses. No direct oil leveraged-fund TFF. |
| 1 | Five nearest past setups | done | Five for each of nine instruments, with dates and outcomes. |
| 1 | Base rates and thin dates | done | Eligible weekends with additional identical-gap controls. Dates and directional chance in [splits](detail/t01_splits.csv). |
| 1 | Chart | done | [Friday to reopening, Monday, Tuesday and waiting](charts/t01.png). |
| 2 | Every official capacity step, 2015–18 | partial | [Ledger](data/t02_sources.csv) includes central and provincial work reports, official statements, targets and enforcement. First publication clocks and local actions are incomplete. |
| 2 | 2021 power curbs | partial | Four power directives or responses plus associated energy and steel measures. Provincial dispatch notices missing. |
| 2 | 2024–26 solar, battery, lithium, polysilicon, steel | partial | [Additional dated reports](data/t02_wire_sources.csv) cover targeted steel, PV, storage and battery actions. No verified lithium-specific order. [Scope and sources wanted](detail/t02_notes.md). |
| 2 | Additional official announcements and sensitivity | done | [Expanded tables](detail/t02_expanded_tables.md) cover 145 official reports. [Separate context](data/t02_expanded_context.csv) isolates two association statements and a mine maintenance report. |
| 2 | Words, quotas, shutdowns, rules and fade | done | [Groups](detail/t02_tables.md) separate policy types. [Fade rates](data/t02_fades.csv) include initial direction, matched priors, periods and timing sensitivity. One direct shutdown report. |
| 2 | Product futures and producer shares | partial | [Marks](data/t02_marks.csv) cover all products plus seven stocks. Main contracts roll, GFEX starts late, no usable thermal coal after 2022. |
| 2 | CSI 300 and AUDUSD | done | Mainland closes and 17:00 New York marks. [Sources and clocks](data/t02_marks.csv). |
| 2 | D0, +1 and +2 tables | done | [All eligible instruments](detail/t02_tables.md) with [event paths](data/t02_paths.csv) and [date sensitivity](data/t02_timing_stats.csv). D0 can lag initial disclosure. |
| 2 | +60 background and year-turn legs | done | [Two legs](data/t02_turns.csv) for each crossing. Incomplete windows blank. +60 not caused by the event. |
| 2 | Prior week, month, 50/200, 2y, RV and CFTC | done | [State and group counts](data/t02_stats.csv) include published AUD TFF. No directly matching Chinese TFF. |
| 2 | Nearest five and subsequent moves | partial | [Five per active asset](data/t02_nearest.csv), no defensible current thermal-coal state. |
| 2 | Comparable bases and THIN dates and chance | done | [Counts, medians and sign tails](data/t02_stats.csv) and [matched D0 sign cuts](data/t02_fades.csv). |
| 2 | Checks for 22–25 Dec and end dates | done | [Daily checks](data/t02_marks.csv) include market clocks and zero-volume exclusions. |
| 2 | Chart | done | [Initial gain fades](charts/t02.png) against all positive sessions. |
| 3 | Every dated Huijin statement and purchase, 2015–26 | partial | [Dated reports](data/t03_sources.csv) include three ETF interventions and retrospective disclosures. Missing early bank and ETF purchases, trading times and amounts. |
| 3 | PBoC equity support facilities and operations | partial | Terms, quota changes, swap tenders, first and third operations and conditional refinancing included. Second operation date unconfirmed. [Sources wanted](detail/t03_notes.md). |
| 3 | Regulator statements and actions | partial | CSRC headlines, rules and speeches plus related official mandates. Sparse pre-2024 coverage and incomplete first-release times. |
| 3 | Words versus cash, endorsement without new money | done | [Separate groups](detail/t03_tables.md) for endorsements, general statements, regulations, terms, allocations, ETF buying and retrospective disclosures. [Narrow and recent samples](data/t03_recent.csv). |
| 3 | CSI 300, HSCEI, USDCNH at D0, +1, +2 | done | [Cumulative returns](data/t03_paths.csv) and [timing alternative](data/t03_timing_paths.csv). [Pending announcements](data/t03_pending.csv) have no completed mark. |
| 3 | Prior index month | done | [Both indices](data/t03_matched.csv), 21 sessions through the latest index close on or before the asset’s pre-event close date. Same condition on ordinary dates. |
| 3 | Prior week, month, 50/200, 2y, RV and CFTC | done | [Group splits and bases](data/t03_stats.csv). No directly corresponding leveraged-fund TFF series identified. |
| 3 | Nearest five and subsequent moves | done | [Five complete paths for each asset](data/t03_nearest.csv) against [current states](data/t03_target.csv). |
| 3 | Comparable bases and THIN dates and chance | done | [Matched table](data/t03_matched.csv) includes dates and directional binomial tails for up to ten complete paths. |
| 3 | Checks for 22–25 Dec and clocks | done | [Marks](data/t03_marks.csv) include dates and sources. CSI through 25 Dec, HSCEI, USDCNH and US 2y through 24 Dec. |
| 3 | Year-end crossings | done | [Separate return legs](data/t03_turns.csv) for all 15 primary crossings. |
| 3 | Chart | done | [CSI 300 by event and prior month](charts/t03.png). |
| 4 | WTI, US 10y, 10y breakeven, 60-session standardized changes | partial | [History](data/t04_sources.csv) covers nominal 1990–24 Dec 2026. Treasury real yields allow BE from 2003. Missing WTI marks censor windows. |
| 4 | One case per episode | done | [Triggers](data/t04_episodes.csv) cross 1.5, rearm at 0.75 and require over 60 joint sessions between selections. 63 nominal and 34 BE. |
| 4 | D0, +1, +2 and price changes | done | [Short windows](data/t04_short.csv) compare pre-close to trigger, then trigger to +1 and +2. |
| 4 | Closure by +20 and +60, oil or yield contribution | done | [Paths](data/t04_paths.csv) use first full crossing at frozen scale. Incomplete windows stay out. |
| 4 | Year-turn legs | done | [Forward paths](data/t04_paths.csv) and [formation](data/t04_formation.csv) split at the last joint close on or before 31 Dec. Second-leg closure requires an open gap. |
| 4 | Supply versus demand | done | [Odds](data/t04_odds.csv) split by WTI versus S&P sign over the five joint sessions ending at the trigger, a proxy only. |
| 4 | Linked 2y, BE, CAD, NOK and energy shares, first mover | done | [Timing](data/t04_leaders.csv) and [dates](data/t04_leaders_by_date.csv) use seven complete markets, first daily half-SD move. XLE proxies shares. |
| 4 | Seven regime flags and post-2015 layer changes | done | [Layer counts](detail/t04_extra.md) and [odds](data/t04_odds.csv) give same-sample sequences, one-at-a-time splits, 2016 onward. Missing MOVE excludes affected windows. |
| 4 | Prior week, month, 50/200 trend, US 2y, RV, CFTC | done | [Pre-close splits](data/t04_odds.csv) use C12 logic, TFF 043602 where published. No direct leveraged-funds category on WTI or cash BE. |
| 4 | Nearest five prior setups and subsequent path | done | [Nearest](data/t04_nearest.csv) ranks separately by asset as of 24 Dec and the prior close of the most recent respective trigger. |
| 4 | Base rates, thin counts, dates and chance | done | All eligible dates and all wide dates beside episode frequencies. [Odds](data/t04_odds.csv) give thin closure dates and illustrative binomial tails. |
| 4 | 22–25 Dec series checks, provenance, stale ends | done | [Audit](data/t04_sources.csv), [receipts](data/t04_receipts.csv) and [holes](data/t04_holes.csv). ECB supplements lagged H.10. |
| 4 | Chart and latest 12-session reconciliation | done | [Chart](charts/t04.png) and [daily bridge](data/t04_december.csv) separate new market moves, start-date shift and rescaling. |
| 5 | G10 currencies and Asian currencies, 1995–2026 | partial | Nine G10 currencies versus USD and ten Asian currencies. The euro, IDR and PHP enter with the ECB archive. Fed/ECB fix dates and TWD’s final hourly marks are in [sources](data/t05_dates.csv). |
| 5 | Twenty share indices | partial | All 20 ranked currently, 12–20 eligible historically. [Dated observations](data/t05_windows.csv) retain lost baskets. Official TWSE and an NSE archive restore missing closes. |
| 5 | Twelve commodities | partial | All 12 ranked currently. Early futures include deferred contracts, with 10–12 eligible names in December. Calendar returns include contract rolls. |
| 5 | Ten-year yields in eight countries | partial | Eight histories with different start dates, mixes of par, benchmark and fitted yields. UK ended 17 Dec and AU 16 Dec, both excluded from current ranks. |
| 5 | Calendar-year ranking and top versus bottom thirds by asset class | done | [Annual ranks](data/t05_windows.csv) use the last local December marks. Equal-weight thirds are fixed before the outcome check. |
| 5 | First 5 and first 20 January sessions | partial | [Legs](data/t05_legs.csv) show exact 5/20 subsequent local closes. Where fewer than 20 sessions fit in January, explicit strict and capped variants sit alongside the February spill. |
| 5 | Size of annual move | done | [Layers](data/t05_layers.csv) compare above/below the class median absolute move at formation. |
| 5 | Distance to 52-week extreme | partial | [Layers](data/t05_layers.csv) split near the relevant 252-session extreme, unknown with an unresolved blank. |
| 5 | Direction in December | done | [December alignment](data/t05_layers.csv) uses the prior month’s final close through year-end, with separate June controls. |
| 5 | S&P, DXY, 10y, curve level and change, VIX and MOVE | partial | [All seven flags](data/t05_regime.csv) measured separately. Complete observations for 165 previous turns. No exact current match. |
| 5 | June-end comparison | done | July 1995–2026 starts use the identical layers after the prior 12 months, shown in [two year-turn legs](data/t05_windows.csv). |
| 5 | Provisional 2026 ranking and 22–25 Dec check | partial | [Current list](data/t05_current.csv) ranks 57 of 59 using 23–25 Dec. Two stale yields excluded. The final 31 Dec ranks and subsequent January returns remain unknown. |
| 5 | Pre-event week, month, 50/200-day trend, 2y and volatility | done | [C12 splits](data/t05_pre.csv) by side and class with n and distinct years, using US 2y and bp changes for yields. |
| 5 | Pre-event leveraged funds | partial | [CFTC codes](data/t05_dates.csv) for 12 directly related markets. No invented substitute for other markets. |
| 5 | Nearest five | partial | [Five matches](data/t05_nearest.csv) for each of 57 timely assets, separately for December and June, all matched on at least three blocks. |
| 5 | Comparable bases and THIN cases | done | [Layer file](data/t05_layers.csv) includes the same filter at all month-ends, the same season without filters and all turns. Small cells carry dates and one-sided independent-draw reference probabilities. [Dated THIN example and chance](detail/t05_extra.md). |
| 5 | Seasonal mechanism | done | [US tax-loss evidence](https://www.nber.org/papers/w6616) is narrow. Other mechanisms remain unknown. |
| 5 | Chart | done | [Twenty-index reversal comparison](charts/t05.png) includes 5 and 20 local closes, both DXY states, January, July and all turns. |
| 6 | Dated December polls and published outlooks, 2005–26 | partial | [47 records](data/t06_sources.csv) including exclusions. Ten numeric year-end pair-years, two prospective. Coverage is discontinuous and includes public secondary transcriptions. |
| 6 | EURUSD, USDJPY, USDCNY, USDKRW, USDINR | partial | Numeric year-end levels for these five, including one KRW call for 2027. The published USDJPY median covers forecasts since mid-November. |
| 6 | GBPUSD and AUDUSD | partial | [BoE December GBPUSD polls](data/t06_surveys.csv) cover 2022–26, with end-2023 specified then a one-year horizon. Separate RBA AUDUSD survey is November for the December quarter, 2005–26 except 2009. No qualifying December AUD terminal target. |
| 6 | Next-year medians and directional agreement | partial | Published BoE median, quartiles and n, USDJPY median and range, four-house EURUSD median interval and agreement. Exact BoE and USDJPY side counts unavailable. RBA full agreement against current spot follows from its published low. |
| 6 | January, Q1, full-year spot and December split | done | [154 pair-years](data/t06_turns.csv) including 147 January and Q1 results each, 140 completed years. No partial-year substitution. [First legs](data/t06_sources.csv) when the exact issue day is known. |
| 6 | Did calls miss more often in January? | partial | [Matched samples](data/t06_grades.csv) separate five complete numeric cases from broader polls. [Central-bank survey comparisons](data/t06_survey_grades.csv) distinguish horizons. No comprehensive seven-pair poll history. THIN dates and chance references in the grades. January story unknown. |
| 6 | Pre-turn prices, vol, yield and positioning | done | [Each split with n](data/t06_pre.csv) for calendar turns and available calls, plus BoE and RBA splits. CFTC TFF for EUR, GBP, AUD and JPY. No onshore CNY, INR or KRW series in that archive. |
| 6 | Nearest five, base rates, chart and mark audit | done | [35 historical matches](data/t06_nearest.csv) on December spot states. [Chart](charts/t06.png) includes direction-weighted [baselines](data/t06_grades.csv). [ECB mark audit](data/t06_dates.csv) through 24 Dec. |
| 7 | Dated manufacturing prints and consensus since 2012 | done | [180 dates](data/t07_calendar.csv) to Nov 2026 from ForexFactoryScraper, plus the 31 Dec calendar entry in the text. Earlier expanding history starts in 2009. |
| 7 | Services and forecast | partial | The 180 official non-manufacturing prints include construction. 105 have forecasts from Mar 2018. No pure services survey. |
| 7 | Surprise and own prior standard deviation | done | Actual less same-vendor forecast, standardized on earlier observations only after 12 prior surprises. No z-score for unforecast releases. |
| 7 | AUDUSD and USDCNH at 30 and 60 min and on the close | partial | [Pre-minute endpoints and daily fallback](detail/t07_marks.csv). Missing pre-tick, stale quotes and market closures remain unknown. |
| 7 | HSCEI, copper and ore intraday | partial | Short Shanghai and Dalian intraday archives, opening proxies for Hong Kong, limited COMEX minutes, no matching CME ore intraday. |
| 7 | Five markets on release date, D0 and next session | done | [Window tables](detail/t07_tables.md) for both surveys, both local and US metals, cutoff two calendar days after publication. |
| 7 | 30–31 Dec, and manufacturing beats below vs above 50 | done | Each indicator and venue shown with n. Actual exactly 50 excluded from the two threshold groups. [Paired copper](detail/t07_copper.csv) also requires matching closing dates. |
| 7 | Pre-event state splits | done | [C12 splits](detail/t07_splits.csv), including disclosed AUD TFF, no assumed proxies for the other series. |
| 7 | Nearest five | done | [Five per survey and instrument](detail/t07_nearest.csv), scored forecasts and observed D0 and next close, provisional as of 24–25 Dec. |
| 7 | Ordinary releases, base and thin cells | done | Counts, signed and absolute medians vs ordinary and all. THIN counts, dates and directional reference probabilities in split file. |
| 7 | Year-end legs | done | December boundary and separate legs in marks and split comparisons for crossing paths. |
| 7 | Chart | done | [Beat thresholds versus ordinary and all releases](charts/t07.png). |
| 8 | Advance supply ends and dated evidence | partial | [Ledger](data/t08_events.csv) has 13 advance cases, policy dates, controls and context. Maintenance and bilateral notice coverage incomplete. |
| 8 | Ukraine 2009, 2020, 2025 | done | [Event table](detail/t08_tape.md) separates domestic cutoff and transit halt, renewal control, and 2025 loss. |
| 8 | Yamal dates | partial | EIA dates the transit and supply expiries. Flow drop, Polish delivery cutoff and sanctions report separate. Exact reversal date unverified. |
| 8 | Nord Stream steps | partial | June, July, August and September covered. Two July steps lack prior timestamps. |
| 8 | EU Russian gas and LNG deadlines | partial | [Scope](detail/t08_extra.md) cites EIA for 1 Jan 2027. Earlier short-term and later pipeline stages use a secondary chronology. |
| 8 | Confirm official LNG contract classes and later exceptions | partial | Official EIA confirms all Russian LNG imports. EU legal text unavailable for contract conditions, exceptions or private expiry. |
| 8 | Front and seasonal curve, D0, +1, +2 | partial | [Moves](data/t08_paths.csv) give rolling and fixed tenors. 13 advance front reactions and 11 spread reactions. Spread history ends 12 Nov. |
| 8 | −20 and −5 through +5, year-turn legs | done | [Table](detail/t08_tape.md) and [paths](data/t08_paths.csv) give both legs separately with dates and session counts. Blank paths marked. |
| 8 | Fill versus same-day five-year mean | partial | [Storage](data/t08_storage.csv) EU18 from 2015 through 21 Dec. Earlier five-year comparisons unavailable. |
| 8 | Pre-event week, month, 50/200, 2y, RV, CFTC | done | [Splits](data/t08_splits.csv) use each asset's prior close. No direct leveraged-funds TFF series identified. |
| 8 | Five nearest with outcomes | done | [Nearest](data/t08_nearest.csv) to 24 Dec front and 12 Nov archived curve observations separately. |
| 8 | Bases and thin observations | done | [Counts](data/t08_splits.csv) include state-matched bases, medians, thin dates and tails. |
| 8 | Data check and chart | done | [Checks](data/t08_sources.csv) and [chart](charts/t08.png) flag missing strips and late series. |
| 9 | Budget table, 2005–26 | done | [All 26](detail/t09_tape.md) include four pairs of interim and post-election speeches. Two dated sources per budget. |
| 9 | First January close to eve | partial | [Paths](data/t09_paths.csv) show 26 Nifty and yield moves, 21 USDINR and 19 India VIX. Initial or intervening blanks stay unknown. |
| 9 | D0, +1, +2 and individual days | partial | All 26 for Nifty, Indian 10y and ECB USDINR. VIX starts Mar 2008, leaving 22 complete cases. Different venue clocks. |
| 9 | Election year split | done | [Splits](data/t09_splits.csv) distinguish eight election-year dates in four cycles, interim and July separately. |
| 9 | Prior-month foreign flow split | done | [Ledger](data/t09_budgets.csv) supplies NSDL-attributed total and equity FPI on every prior calendar month. Publication timing unverified. |
| 9 | Above or below published borrowing forecast | partial | One comparable FY25 gross annual pair, below. No verified above case. [Exclusions](detail/t09_extra.md) include ambiguous gross/net basis. |
| 9 | Official 2027 date | not done | Indian government pages unavailable. 1 Feb is only a planning assumption in a public secondary calendar. |
| 9 | Pre-event week, month, 50/200, US 2y, realised volatility, CFTC | done | [States](data/t09_states.csv) and [legs](data/t09_formation.csv) use the prior close. No matching leveraged-funds contract in TFF. |
| 9 | Five nearest and outcomes | done | [Five per market](data/t09_nearest.csv) using 24 Dec proxies. January eve unobserved. |
| 9 | Base rates and thin dates | done | [All counts](data/t09_splits.csv) include same-window and state bases, thin dates, illustrative binomial chances and a February calendar control. |
| 9 | Latest series and holes | done | [Checks](data/t09_sources.csv) cover 22–25 Dec. Market marks end 24 Dec and monthly flows Nov. [VIX source sensitivity](data/t09_vix_alternative_summary.csv) retains 1/22. |
| 9 | Chart and mechanism | done | [VIX chart](charts/t09.png) separates January background from the announcement. Event premium is plausible. January story unknown. |
| 10 | Coalition breaks, resignations and lost majorities since 2008 | partial | [20 dated items](data/t10_events.csv), seven federal shocks pooled. Planned succession, unverified claims, royal, cabinet and opposition exits separate. Intermediate withdrawals and first public times incomplete. |
| 10 | 21–25 Dec developments | done | [Seven timestamps](data/t10_updates.csv) separate withdrawal, continued majority reports, ministerial letters and the PM’s statement. |
| 10 | USDMYR, SGDMYR, CNHMYR at D0, +1, +2 | partial | [Paths](data/t10_paths.csv) at the first responsive ECB date and two subsequent dates. Approximate CNH synchronization. The 2008 event predates offshore quotes. |
| 10 | KLCI and MGS ten-year at D0, +1, +2 | partial | Seven local equity paths and six bond paths. MGS ends 16 Dec, stale by eight days. Missing 14 Dec and all later unknowns retained. |
| 10 | Dollar vs Malaysia | done | [Log decomposition](data/t10_decomposition.csv) against G10, SGD and CNH, 63-return beta where observable, and [17:00 MYT check](data/t10_local_hour.csv). Accounting residuals include other regional news. |
| 10 | C12 pre-event price, 2y and RV splits | partial | [Splits](data/t10_splits.csv) on the seven government events. Missing MGS dates prevent some states. No direct leveraged-funds series identified. |
| 10 | Nearest five | partial | [Five each](data/t10_nearest.csv) for FX and KLCI, as of 24 Dec and before 21 Dec. Insufficient blocks for MGS. |
| 10 | Bases, THIN dates and timing check | done | Both unconditional and matched-state bases, independent binomial tail and calendar alternates. [Case table](detail/t10_extra.md). |
| 10 | Chart | done | [Dollar vs SGD/CNH from the prior mark through +2](charts/t10.png) with all-date counts. |

## Cutoff and date conventions

- **Oil.** Daily CL and BZ, OVX, gold and Treasury futures through 24 Dec. Nikkei through 25 Dec, KOSPI through 24 Dec. Monday-session daily open and Sunday New York hourly marks are different observations. The [older quote experiment](detail/t01_quotes.md) ends by December 2025. The 25 Dec 2026 tanker report is pending because the holiday preceded the reopening.
- **China.** Mainland cash and active domestic futures through 25 Dec where listed. Hong Kong, US futures and dealer NY marks through 24 Dec. Chinese night sessions are assigned to the trading date. Zero-volume thermal coal and suspensions do not create live readings. The 31 Dec PMI forecast comes from a calendar dated 26 Dec. No release value is assumed.
- **Rates and ranks.** US Treasury par rates and WTI through 24 Dec. German and Swedish yields end on 23 Dec. UK par is stale by 7 days and Australian F2 by 8 days relative to 24 Dec. Both are omitted from the current ranking. [Local final dates](data/t05_current.csv) range from 23 to 25 Dec for timely constituents.
- **FX forecasts.** Same-date ECB reference crosses through 24 Dec. A 2026 year-end or 2027 forecast with no realised endpoint cannot enter a full-year score.
- **Gas.** The full curve ends 12 Nov, stale by 42 days versus 24 Dec. December named contracts through 24 Dec are separate. The EU18 storage series ends 21 Dec, stale by 3 days. The US EIA statement is dated 21 Dec.
- **India.** Budget responses use local sessions including the special weekend cash markets. FX is the ECB reference date. The secondary date for 2027 is provisional. January flows, the future budget and borrowing forecasts are unobserved at this cutoff.
- **Malaysia.** KLCI and FX through 24 Dec. The MGS sheet ends 16 Dec, stale by 8 days. CNH is marked at 14:00 Berlin for the ECB-based comparison and at 17:00 Kuala Lumpur for the local check. The political updates run through 25 Dec.

## Sources wanted

| Topic | Missing evidence and effect |
|---|---|
| 1 | [Weekend sources](detail/oil_sources.md) and [market clocks](detail/t01_tables.md). First wire and exchange prints, uninterrupted same-contract history, second-side and throughput records. Cboe OVX 403, FRED graph 503, Dukascopy timeouts or 503, expired Yahoo contracts 404. The 15 Sep 2019 WTI day file returned 503 and was excluded from the minute comparison. |
| 2 | [Official releases](detail/t02_notes.md) with first-publication time, precise provincial dispatch orders, lithium orders, enforcement and tradable product contracts. |
| 3 | [Huijin, PBoC and CSRC records](detail/t03_notes.md) with operation dates and amounts, first wires and execution evidence, including earlier stabilisation days. |
| 4 | [Curve details](detail/t04_extra.md). Pre-2003 daily inflation pricing, longer complete MOVE history and unresolved WTI observations. FRED graph requests returned 503. |
| 5 | [Ranking gaps](detail/t05_extra.md). Later BoE and RBA closes, consistent global yields and unresolved index marks. RBA F17 returned 404. Stooq requested browser verification. |
| 6 | [Forecast evidence](detail/t06_extra.md). Original vintage Reuters panels, missing house forecasts and respondent distributions. A single house cannot establish consensus. |
| 7 | [Release clocks](detail/t07_tables.md). Standalone services consensus, Hong Kong opening auction and longer metals minute history. TIO had no usable intraday timestamps and FEF lacked a usable series. |
| 8 | [Official scope](detail/t08_extra.md). EU implementing text and exceptions, operator notices, flows and complete ICE/GIE histories. EU legal hosts were outside the allowlist. EIA confirms the aggregate Russian LNG import cutoff. |
| 9 | Original Finance Ministry or Parliament announcement for the 2027 budget, a dated series of comparable gross borrowing forecasts and matching local closing records. Indian government hosts were outside the allowlist. |
| 10 | [Federal episode evidence](detail/t10_extra.md). Dated party withdrawals and parliamentary support letters, unbroken BNM benchmark records and authenticated Bursa clocks. Direct Malaysian government sources were outside the allowlist. |
