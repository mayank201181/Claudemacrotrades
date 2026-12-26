# C19 Which side of consensus will the ISM land on? (Sat 26 Dec 2026)

Coordinating agent: at most 8 agents, hard stop 90 minutes. Public data only (environment allowlist plus `codex-inputs`), dated sources. No
trade advice. First of a series: payrolls, unemployment and hourly earnings come next, then CPI and GDP. Build the code so they can reuse it.

## The question
Everyone knows yields fall on a weak ISM. What is useful is a lean BEFORE the number: do the regional surveys and other earlier data tell which side of
CONSENSUS ISM manufacturing and ISM services will land on? Economists see the same surveys, so consensus may already hold all of it. Predict the
SURPRISE (actual minus consensus), not the level or the change. If the inputs add nothing beyond consensus, that is the answer: say it plainly.

## Data
- First prints with consensus since 2007: ForexFactory archive
  https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv (no header: time UTC,
  currency, impact, event, actual, consensus, previous). It has ISM manufacturing, prices and services, Empire, Philadelphia, Richmond, Chicago PMI, flash
  PMIs, consumer confidence, Michigan, NFIB, claims, ADP, JOLTS, retail sales. Check a sample against a second source, and list bad rows.
- December 2026 values and coming consensus: `codex-inputs` us_surveys/us_calendar_tradingview_20261226.csv. Flash PMI actuals are blank there: look for a
  dated public source, else mark missing.
- Survey components (new orders, shipments, employment, delivery times, inventories): us_surveys/ files for New York, Philadelphia, Richmond and Dallas.
  These are REVISED histories: label every result that uses them, and show how much of it survives on first prints alone. Kansas City: any dated public file.
- Services: New York business leaders, Philadelphia nonmanufacturing, Richmond and Dallas services, flash services PMI, ISM manufacturing of the same month.
- Only what was out before the ISM release, with the release time checked for every input. When an input was not out in time that month, treat as missing.

## Freeze first (`frozen.md` and the code committed before any score is computed)
1. Four simple leans, no fitting beyond past means and standard deviations:
   a. mean standardised level of the available regional headlines, turned into an ISM-equivalent, minus consensus;
   b. mean standardised SURPRISE of the regionals against their own consensus;
   c. mean monthly CHANGE of the regionals minus the change that ISM consensus implies;
   d. an ISM-weighted composite built from the regionals' components (label: revised data), minus consensus.
2. One pooled model: ridge on the standardised inputs above plus last month's ISM surprise, consensus change, Chicago PMI and flash PMI, refit yearly on the past.
3. Lean = predicted surprise beyond half of its own past standard deviation; else "no lean".

## Scoring
- Walk forward from 2010, results for 2010-2018 and 2019-2026 apart, 2020-21 with and without. Compare with: consensus is unbiased (no lean), last month's
  surprise repeats, and always "above" or "below".
- For every lean: how often the sign was right (count and total), mean absolute error of consensus against consensus plus lean, how often a surprise of 1 sd or
  more came on the leaned side against the wrong side, and calibration of the stated probability.
- Which input carries it? Drop one at a time. When regionals disagree, does the lean fail? What if only two or three are out?
- Placebo: shuffle surprises within years, 10,000 draws, repeated across all leans and both ISMs; 10% false-discovery cut.
- Show thin but striking combinations too (for example all regionals below consensus in the same month): list every date and outcome with the count and how likely chance
  is, even at n = 3. Label them; never tune on them.

## Was it worth anything in markets?
- US 10y (cash or 10-year futures), 2y where dated, DXY, S&P 500. For months with a lean: the move from the last regional release (or Chicago PMI) to just before
  the ISM; the first 30 and 60 minutes; the same close. Reuse research/d12b/ sources (branch astra/d12b-confirm-20261226) and its clock checks.
- Was it already priced? Does the pre-release drift go the leaned way, and does a lean that is NOT yet in the price pay more?
- Asymmetry: how big is the move when the lean is right against when it is wrong? Mean and median payoff in bp per release from just before to 30 and 60 minutes later,
  against an ordinary release. DATA-RELEASE RULE: no window longer than two sessions.

## Today
- ISM manufacturing for December: Tue 5 Jan 2027, 23:00 Singapore. ISM services: check the date (Wed 6 or Thu 7 Jan). Consensus with source and time.
- Table of every input: latest value, against its own consensus, against last month, ISM-equivalent, already out or date still to come (Dallas 28 Dec, Chicago PMI 30
  Dec). State the lean now with its probability and history at the same information point, and what the remaining releases would have to show to flip it.
- `code/run_lean.py`: takes a CSV of the inputs and prints the updated lean, so it can be rerun after each release. Include the input CSV with blanks to fill.

## Output
One draft PR on branch `astra/c19-ism-lean-20261226`, files only under `research/c19/`: `verdict.md` (five-line answer first; for each finding one or two plain
sentences that stand alone and tell an experienced macro trader something beyond common sense; then the tables), `frozen.md`, `codex_research.json` (list of
{topic, headline, n, base_rate, caveat, assets, as_of, grade, why_rejected}), `completeness.md` (one row per item above: done / partial / not done and why), three
charts, tables as CSV, code. Grades: A beats consensus out of sample in both halves and survives the placebo; B one of these fails; C description only; D wrong way.
Prior research first: at most five sources on regional surveys and the ISM, including the Richmond Fed note of April 2024, one line each. Do NOT mark ready, merge, push to
main or any data branch, run SQL, or ask for any login or key.
