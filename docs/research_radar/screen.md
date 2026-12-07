# Research Radar screen

The owner's daily "Research Radar — <day> · N picks" email (his own Claude task, lands about 19:46 SGT) proposes
papers, datasets and repos. Since 7 Dec 2026 a daily task (about 20:07 SGT, Opus 5.5) reads that email and
recommends a pick in the project only when it would change our process. This file is what that run reads first.

## The bar

A pick is **ACT** only if all hold:
1. It touches something we run: a rule in force (STATUS "Rules in force", `supabase/rules/`), a gate or pricer
   input, a feed the Takeaways read, or a study verdict (STATUS "Open items", Astra rounds, `docs/research_radar/prior_research_all.csv`).
2. It is not already covered: same question answered by an Astra study, an earlier screen (table below) or a rule.
3. Its claim can be checked on our own data in a day or less, and the run checks it (or reads enough of the source
   to say why it cannot) before recommending. A pick with no testable edge is never ACT.
4. It would change a number, a gate, a pricer input or a rule, not just add context.

**LOOK** = relevant and new, but small, untestable now, or context only: logged, never posted.
**SKIP** = outside the book, already covered, or no edge. Template for an ACT read: the Goel (2026) Kalshi read of
7 Dec 2026 (R67): skeptical evidence check, own-data replication, then a narrow rule.

## What we already have (check before calling anything new)

- Event vol and releases: event library (`event_library/` in project files, R05), A5 event vol premium (FOMC rich
  2.2 vs 0.8 days, CPI/BoJ fair to cheap, not significant), A9/A15 CB timestamps and reaction DB, R11 FOMC presser
  (USMPD), R67 Kalshi ladder (Goel).
- Positioning and crowding: R02 positioning extremes, R09 crowd asymmetry, R25 extremes scanner (CFTC extremes all
  THIN), CFTC S3 v5 (sealed incomplete), Grok crowding check.
- FX flows and intervention: R16 KRW equity flows, A8 (flows do not lead FX), A27 Asia CB intervention (no touch
  haircut), A19 MoF, A20 PBoC fix, R37 dollar drivers, A4 Asia FX residuals (do not revert).
- Options and hybrids: fxopt pricer (QuantLib-checked), A13 touch calibration, A38 dual digitals (no OOS pricing
  edge, read Maleki), A39 path hybrids, A45 Vol tab, DTCC implied vol (A2, archived daily).
- Trend, reversal, regimes: R21 trend tags, A40 regime conditioning (worse than random), A47 reversal patterns (null),
  A50 trend portfolio, macro sleeve (base-rate p).
- Prediction markets: R12 odds feed, A6 calibration, R67.
- Costs: A33 execution costs; A28 year-end liquidity.

## Back-screen, 25 Oct to 7 Dec 2026 (41 emails, about 25 picks)

| Date | Pick | Verdict | Why |
|---|---|---|---|
| 21 Nov, 29 Nov, 5 Dec, 12 Nov | Breaking Parity (TFF dealers); Hadal pre-registered COT null; Crowded Carry (CFTC crowding does not predict G10 carry crashes); BIS Bulletin 124 | **ACT on R09** | R09 assumes a with-crowd card earns x0.75 when right and loses x1.5 when wrong. Own check (`scripts/research_radar/crowd.py`, `crowd2.py`): 14 CFTC futures (8 FX TFF lev funds, ES, NQ, UST10 TFF, WTI, gold, copper managed money) 2009-2026, 3-year percentile >= 90 / <= 10, next 20 and 40 sessions in the crowd's direction: win 49-50%, win/loss 0.97-1.11, 5th percentile no worse than unconditional (FX 40d: -5.85% vs -5.79%; non-FX 40d: -11.5% vs -12.8%). No asymmetry to price. Card to the owner 7 Dec. |
| 7 Dec | Goel, Kalshi dispersion | done | R67 (7 Dec). |
| 6 Dec | econfutures.com Kalshi distributions (Diercks-Katz-Wright) | LOOK | Same Kalshi ladders predmkt.py already pulls; no licence stated; useful as a backup source or to backfill the R67 review, not now. |
| 6 Dec | Kaebi, equity-vol curve inversion forecasts FX risk | LOOK | Own check (`vixfx.py`, VIX/VIX3M > 1, 2008-2026): next-week FX realised vol 3-12% higher after trailing RV and VIX level; only USDJPY's interval excludes zero; out-of-sample R2 gain 0.6% or less. Too small to move an option card; FX implied likely already prices it. |
| 7 Dec | NIFTY variance risk premium | SKIP | Not in the book; A18 covers APAC equity vol. |
| 30 Nov | central-bank-fx-vol (ECB overnight vol rich) | LOOK | Agrees with A5 (CB event vol rich, not cheap); we buy options, so it is a prior not a change; anonymous 3-day-old repo, 106 variants. |
| 5 Dec | faros-insights KOSPI-KRW correlation break | LOOK | Descriptive; A8 says flows do not lead KRW; mention at the R16 review (15 Dec). |
| 27 Nov | IMF WPFXI intervention dataset | SKIP | Monthly, multi-month lag, Asian rows mostly estimates; A27 already judged intervention. |
| 4 Nov, 29 Nov, 22 Nov | De Vries projection, rnproj, Maleki joint RN distribution | SKIP | Dual-digital pricing; A38 found no OOS pricing edge (Maleki read there). |
| 10 Nov, 3 Nov | Higgins double Heston barriers; regimelib | SKIP | Model-vs-model, no trading test; A40 regime lift worse than random. |
| 22 Nov | Following the Stars (carry*); 23 Nov Prospect theory FX | SKIP | Monthly cross-sectional FX factors; our books are dated-catalyst cards and a base-rate sleeve. |
| 22 Nov | Breaking Even with FX Vol (DB) | SKIP | Needs full surface history we do not have. |
| 21 Nov | openbb-cftc | SKIP | DTCC vol already archived daily (A2). |
| 2 Dec | MaRCo@BIS agentic econometrics | SKIP | Workflow template; Astra already works from tested code and logged choices. |
| 1 Nov | Japan Monetary Policy Database (JGB term premium, BoJ holdings) | LOOK | Context for JGB/USDJPY; quarterly, lagged, model estimates. |
| 31 Oct | USMPD (SF Fed) | done | Used in the R11 FOMC presser study. |
| 29 Oct | AI models remember markets | SKIP | Our cards are live and post-cutoff; no LLM backtests in use. |
| 27 Oct | Jawboning the Fed | SKIP | ~1bp per event, gone in 3 months; no free corpus. |
| 25 Oct | BIS WP 1383 offshore NDF transmission | SKIP | Flow data proprietary. |

The daily run appends its verdicts to project file `research_radar/screened.csv` (date, pick, verdict, reason).
