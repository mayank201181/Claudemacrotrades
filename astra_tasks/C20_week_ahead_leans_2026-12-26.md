# C20 Week-ahead leans: which side of consensus, 28 Dec 2026 to 1 Jan 2027 (Sat 26 Dec 2026)

Coordinating agent: at most 8 agents, hard stop 90 minutes. Public data only (environment allowlist plus `codex-inputs`), dated sources. No trade advice.
First of a weekly series: build the scoring as one reusable file that takes any release and its earlier inputs. The method is that of
`astra_tasks/C19_ism_surprise_lean_2026-12-26.md` (read it first; the ISM itself is done there, not here).

## The question
For each release below: does anything published EARLIER tell which side of CONSENSUS it will land on? Predict the surprise, not the level or the change. If
consensus already holds it, say so. No consensus history: use a dated alternative (survey median in news reports, or a simple seasonal forecast), label it, never
call it a consensus surprise.

## Releases, in order of priority (Singapore time; check each date and consensus)
1. Mon 28 Dec 07:50 Japan industrial production, Nov prelim (consensus 1.2, last -1.6). Inputs: METI's own forecast index and its past bias, exports, PMI, vehicle
   output. Also Japan retail sales, same time (2.4, last 3.7).
2. Thu 31 Dec 09:30 China official manufacturing PMI, Dec (49.5, last 49.4). Inputs: the month's published activity series (steel, blast furnaces, coal, ports,
   freight, car sales), the EPMI or other earlier surveys, holiday timing, same-month past surprises, Korea 20-day exports to China. Also the non-manufacturing PMI.
3. Wed 30 Dec 22:45 Chicago PMI, Dec (55.9, last 57.4). Inputs: Empire, Philadelphia, Richmond, Kansas City, Dallas (28 Dec), flash PMI, Boeing orders.
4. Thu 31 Dec 21:30 US initial jobless claims (190k, last 181k). Inputs: state data, holiday seasonal-factor errors in the same calendar weeks, ADP weekly.
5. Fri 1 Jan 08:00 Korea exports, Dec (last +100.2% y/y). Inputs: the first-10-day and first-20-day figures, working days, chip prices.
6. Thu 31 Dec 07:00 Korea CPI, Dec (last 2.7% y/y). Inputs: fuel, farm prices, the won, base effects.
7. Mon 28 Dec 18:30 India industrial production, Nov (5.5, last 13.2). Inputs: core-sector index, power, rail freight, festival timing.
8. Mon 28 Dec 22:30 Dallas Fed manufacturing; Mon 28 Dec 21:30 US goods trade balance (-148bn): only if time is left.

## Data
- First prints with consensus since 2007 (US, China, Japan, euro area, UK, Australia): ForexFactory archive
  https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv (no header: time UTC,
  currency, impact, event, actual, consensus, previous). It has no Korea or India.
- `codex-inputs` us_surveys/: US and non-US calendar extracts since about June 2026 (with coming consensus), regional Fed files (revised histories, label them).
- Only inputs out before the release, with the release time checked. Korea and India: official dated releases.

## Freeze first (`frozen.md` and code committed before any score)
At most three simple leans per release, signs and inputs written down with the reason BEFORE scoring, plus "same as last surprise" and "consensus is unbiased" as the
comparisons. Lean only beyond half of the model's own past standard deviation; else "no lean".

## Scoring
- Walk forward; first half and second half of the scored years apart; 2020-21 with and without; right sign count and total; error of consensus against consensus
  plus lean; big surprises (1 sd or more) on the leaned side against the wrong side; shuffled-surprise placebo with one 10% false-discovery cut across everything here.
- Thin but striking cases (even 3 of 3): list with dates, the count and how likely chance is. Label them; never tune on them.
- Market side, per release: the instrument that really moves (JPY and JGB futures; CNH, AUD, HSCEI and copper; US 10y and DXY; KRW and KOSPI; INR and Nifty). Median move
  in the first hour if dated intraday data exists, else that day's close, at most the next day, when the surprise was above, below and near consensus, beside
  ordinary days. Was the lean already in the price? Say "this release does not move markets" where that is the finding.
- Holiday liquidity: does the same release in the 24 Dec to 2 Jan window move markets more or less?

## Output
One draft PR on branch `astra/c20-week-ahead-20261226`, files only under `research/c20/`:
- `brief.md`: one row per release: time (Singapore), consensus with source and time, last, lean (above / below / none / not tested), probability, right n of N, what the
  market did when it was right and when it was wrong, already priced or not, what would flip it. Above the table: the two or three things an experienced macro trader
  would not have guessed, in plain sentences that stand alone. If there are none, say so.
- `verdict.md` with the evidence and why each rejected lean was rejected, `frozen.md`, `leans.json` (release, time_utc, consensus, lean, p, n, hits, grade, market,
  inputs, as_of), `codex_research.json` ({topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}), `completeness.md` (one row per item above: done / partial /
  not done and why), tables as CSV, `code/lean_engine.py` reusable for any release.
Grades: A beats consensus in both halves and survives the placebo; B one of these fails; C description only; D wrong way. Do NOT mark ready, merge, push to main or any
data branch, run SQL, or ask for any login or key.
