# C12 · Pre-event price action and FX reactions

[Two-page study](study.md) · [Print edition](study.pdf) · [Bank tables](tables.md) · [Similar setups](similar.md) · [CPI and labour](releases.md) · [Fixed definitions](definitions.md)

**17 Dec 2026 at 11:42:03 UTC.** This is a frozen pre-announcement snapshot. The last completed common New York close is **16 Dec at 17:00**. The setup dates are local announcement dates. BoE and ECB on 17 Dec, BoJ on 18 Dec and the following six dates use that same information cut. No later decision, partial bar, subsequent publication of a position or future price enters those setups. Where a public market archive records an observation date but lacks a publication timestamp, availability at the mark is an assumption. These are historical observations, subject to revision.

The [task at the base commit](https://github.com/mayank201181/Claudemacrotrades/blob/1f18fdf7f128b3f3c4661e33d9869f6696a3fedd/astra_tasks/C12_preevent_price_action_conditioning.md) was checked before use against SHA-256 `2d0b1384941864f795acf64b2056615501ee69a1ec8aa4e94ea743cd29ba3468`. [The first commit](https://github.com/mayank201181/Claudemacrotrades/commit/177dba8) contained definitions only. It preceded the outcome join. The dated event inventory and explicit cut supersede any relative reference to “today”.

## Read the results

| Question | View | Underlying data |
|---|---|---|
| Did an up week precede more reversals? | [Hikes and all decisions](charts/week.png) · [UK OIS dates](charts/boe.png) | [D03 reconciliation](code/d03_audit.csv) · [Prior-week cells](tables.md#hikes-and-surprises) |
| Which inputs separated outcomes? | [State gaps](charts/states.png) · [All banks and each bank](tables.md) | [All cells](splits.csv) · [In-sample Brier](code/fit.csv) · [Coefficients](code/coefficients.csv) |
| What happened on similar dates? | [Ten paths per meeting](similar.md) · [Distribution](charts/nearest.png) | [Neighbour ranks](nearest.csv) · [Snapshots](today.json) · [Setup inputs](code/setup_states.csv) |
| What about macro releases? | [24 series](charts/releases.png) · [Releases by prior week, surprise and clock](releases.md) | [All policy decisions and releases](events.csv) · [Native C03 verification](code/releases_sources.md) |

**Window.** Last 17:00 America/New_York mark strictly before → first strictly after (D0), or one / five observed sessions later, always from the same pre mark. Exclude a coincident mark. Daily DXY for the US. Separate native clocks in six additional C03 countries. A hit is a strictly negative simple return. Count zero returns in the denominator. Medians and extrema are signed percentages, not absolute moves. Full precision precedes display rounding.

**Coverage.** From 1 Jan 2000 through the cut, 1,816 scheduled decisions have all three FX outcomes and a pricing estimate. There are 227 hikes, 1,287 holds, 185 cuts and 117 BoJ decisions without a comparable rate change. For those 117 the policy basis is a proxy. Delivery and surprise remain blank. Weekly repricing covers 1,776 meetings. Government 2y changes cover 1,799 over five and 1,800 over 21 prints. Leveraged net covers 1,018, the percentile 992. The release ledger has 3,813 indicators at 3,009 country-times from 2012 through the C03 cutoff. Each indicator stays separate, including simultaneous ones. The C12 reaction counts for D0 / +1 / +5 are 3,801 / 3,801 / 3,797.

## How to read the files

- **[Events](events.csv).** One key `id` per decision or indicator. `date` is the local announcement date. `release_utc` supplies the timed event. `source`, `clock_note` and `decision_note` map to the public registers below. `pre_date` is the NY information cut. `ny_day0` gives the first strictly later NY cut. `roll_tie` identifies 77 RBNZ decisions falling on the NY close. The extra six markets may use an earlier `fx_pre_date`. Actual return endpoints are `fx_0_date`, `fx_1_date` and `fx_5_date`. Blank indicates unavailable or inapplicable.
- **FX state.** `fx_asset` is quoted as USD per home unit except DXY. `fx_pre`, `fx_mark`, early-feed lags and start dates identify the market window. `fx_5d_pct` is the prior five-observation move. `fx_5_pct` is the subsequent cumulative +5 reaction. The [definitions](definitions.md#pre-state-at-that-close) specify the 5/21/63 move z-scores, 50/200 means, 20-close sign, high/low distances, RV20 and DXY. A k-observation run-up is 100 × (pre price / price k observations earlier − 1). The volatility ratio uses the median of the preceding 252 estimates.
- **Front end.** `y2_5_bp` and `y2_21_bp` are domestic changes with both dates. `price_*` records the quote, basis and method. `priced_bp` is estimated tightening in bp. `repricing_bp` subtracts `priced_week_bp` under the same method. `surprise_bp` is delivery less price. `priced_share_pct` divides by realized delivery and is undefined for holds. All `d03_*` fields are replication-only. [Pricing notes](code/rates_sources.md) cover tenors, resets and fixing distortions.
- **CFTC.** `tff_code` is text, including leading zeros. `tff_date` is the position date and `tff_release` the first eligible NY date. `tff_net` and `tff_change` are contracts, `tff_pctile` is on 0–100. [Calendar and exceptions](code/tff_sources.md). No TFF assigned to the six extra markets.
- **Releases.** `release_surprise` is actual less survey in `release_unit`, with retrospective or missing forecasts flagged. `c03_*` preserves native log-% measures and UTC endpoints independently of the C12 simple returns. C03 has no GDP target. No policy price or weekly repricing is assigned to an indicator.
- **[Splits](splits.csv).** `scheduled` gives 480 bank and pooled comparisons, 20 states × 8 groups × 3 horizons. `release` compares only fields supported in each series. Each pair gives hits, rises, flats, n, median, both tails and their event IDs. Take the named side less its complement. Rank absolute hit and median gaps separately within population and horizon with ≥10 per side. Rounding at ten decimal places avoids false tie breaks. There is no outcome weighting or statistical significance filter.
- **Diagnostics.** Action, surprise and hike screens describe realized strata. `d03_70_expanded_fx` holds D03 selection fixed and completes the FX history. `d03_ois_gbpeur_70` keeps the GBP/USD classification but changes the +1 outcome to GBP/EUR. The additional, unranked `pre_17p5` illustration uses a fixed quarter-point denominator, independent of delivery. Its UK curve row uses the same BoE series as the 16 Dec mark. The [clock check](code/clock_audit.csv) also sits outside the primary ranks.
- **[Nearest](nearest.csv).** Nine setups × four scenarios × ten same-bank ranks. `past_id` joins the ledger. `dist_*` is the root mean square within each block. `distance` is the root mean square across included blocks. `matched_fields` counts observed inputs. `unknown` omits surprise. The other scenarios add the standardized sign of historical delivery less price. They can retain different signs. BoE and BoC have no exact zero surprises, so a zero coordinate adds the same penalty to every candidate. [Scenario table](similar.md#surprise-scenarios) shows actual sign counts.
- **[Today](today.json).** Nine objects. `nearest_hit_rate` is the fraction **0–1** falling at +1 among the ten unconditional neighbours. `pre_state` has no realized move or sign. Price dates and method warnings matter, particularly on the later, provisional dates. An unobserved candidate field costs one squared standardized unit. This can favour an old candidate over a badly matched observation. Six of the ten December BoE neighbours lack positioning. Ten nearby dates need not supply a comparable hike.

## Public sources and limitations

| Inputs | Dated evidence |
|---|---|
| Scheduled dates, delivered moves, exclusions | [BoE, ECB, Fed, BoC](code/west_sources.md) · [BoJ, RBA, RBNZ](code/asia_sources.md) · [Upcoming schedule, polls and overlapping releases](code/upcoming_sources.md) |
| FX and the two cited splits | [Broker, hourly and DXY feed pins](code/fx_sources.csv) · [Clocks and D03 replication](code/fx_sources.md) · [Independent early minute marks](code/early_sources.md) |
| Rates and positioning | [Pricing rules](code/rates_sources.md) · [Public rate receipts](code/rates_pins.csv) · [CFTC calendar](code/tff_calendar.csv) · [Publication rules](code/tff_sources.md) |
| Macro indicators, native reactions and extra markets | [C03 target selection and 72-cell check](code/releases_sources.md) · [Input pins](code/releases_inputs.csv) |

The scan is descriptive and in-sample. The same USD move can affect both state and outcome across banks. Event dates, release timestamps, central-bank communication and five-session windows can overlap. Bank mix and multiyear regimes matter. Early broker clocks are approximate. OIS, nearby futures and basis-adjusted term rates each capture different risks beyond the isolated decision. A sign near zero can reflect small fixing differences. [Fixed methods](definitions.md) and the untrimmed ledgers preserve those limitations.

## Sources wanted

- **Dates and clocks.** Earlier issuer timestamps, particularly the 09:00 Auckland convention, the BoJ date-only release time, two missing UKMPD clocks and early ECB times. BoJ and RBNZ issuer sites were outside the permitted domains. Some early RBA and BoE background pages returned 404. [Asia](code/asia_sources.md#sources-wanted) · [West](code/west_sources.md#sources-wanted) · [Upcoming](code/upcoming_sources.md#sources-wanted)
- **FX.** A documented 2002–04 winter close, exact 17:00 DXY and the claimant’s original 20 UK dates. Stooq GBP/USD returned 404 and the intrade.bar AUD archive range request 501. [FX](code/fx_sources.md#sources-wanted) · [Early requests](code/early_sources.md#sources-wanted)
- **Pricing.** Meeting-dated OIS strips and historical publication times, separate EONIA/€STR legs, expired ZQ contracts, more Japanese overnight data, a current AU government 2y print and remaining NZ government gaps. Stooq AU/NZ rates returned verification pages. Some Yahoo expired ZQ and individual ASX bond symbols returned 404. [Rates](code/rates_sources.md#sources-wanted)
- **Positions and macro.** First-publication TFF timestamps, earlier Asian 2y observations and a dated Thai 2y. ThaiBMA, BoT and AsianBondsOnline were outside the permitted domains. GDP would need a separate reaction series. [TFF](code/tff_sources.md#sources-wanted) · [C03](code/releases_sources.md#sources-wanted)

## Replay

Run from `research/c12/` with CPython 3.12, IANA time zones, and normal Python assertions. [Tested dependencies](code/requirements.txt) list the four analysis packages first. **The default replay is network-free.** It uses `events.csv` and `code/setup_states.csv`, regenerates splits, fits, neighbour scenarios, snapshots, tables and charts, then runs [calendar checks](code/check.py) and an [independent statistical replay](code/check_stats.py).

```sh
python code/rebuild.py
```

For a full source reconstruction the pinned D03 and C03 Git objects must be present. The following read-only fetch obtains the histories. Poppler `pdftotext` is needed for the early BoJ minutes. Source files and intermediate tables stay under ignored `work/`. Dated Git inputs are checked by revision or hash. Market series checks allow refreshed metadata where the dated observations still match. A changed archive can stop the source reconstruction. The checked-in ledger replay remains available.

```sh
git fetch --no-tags origin refs/pull/671/head refs/heads/astra/c03-reaction-table
git cat-file -e fec9c1401242a424afb595fbbfead5579ceaf48c^{commit}
git cat-file -e 9d8052a742960f610468e3fbab950ae261984177^{commit}
python code/rebuild.py --raw
```

For a fully populated cache use `python code/rebuild.py --raw --offline`. This also checks 857 weekly TFF reports, deletes later observations from the in-memory price replay, rebuilds the same-date clock audit and recomputes all FX features directly from dated slices. The rebuilt panel contains no future target outcomes. Independent checks re-solve all 96 logistic fits, verify 723 full-model coefficients and reproduce 2,254 comparisons, 360 distances and nine snapshots. The three compact study tables are checked against unrounded ledgers. Raw sources are unnecessary for `python code/check.py` and `python code/check_stats.py`.

For the optional two-page print rendering, use `python code/print_note.py` with ReportLab 4.4.4 and Liberation Sans installed. It renders the content of [study.md](study.md). The PDF links to the dated Git revision of the tables and source notes.
