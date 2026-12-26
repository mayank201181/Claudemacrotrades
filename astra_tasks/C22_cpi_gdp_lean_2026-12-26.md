# C22 Which side of consensus will US CPI and GDP land on? (Sat 26 Dec 2026)

Folder `research/c22/`, branch `astra/c22-cpi-gdp-lean-20261226`.

## Numbers
December CPI, Wed 13 Jan 2027, 21:30 Singapore (check): headline and core m/m and y/y (last -0.1% and 0.2% m/m). December core PCE and advance Q4 GDP (about 28 Jan; check).

## Inputs to test, each for the number it should lead
- Core CPI: Cleveland Fed nowcast on the day before release MINUS consensus (`codex-inputs` us_surveys/cleveland_nowcast_*.json.gz hold daily nowcasts since 2013: use only the dated value); used-car
  wholesale prices with a lag; new rents with a long lag; ISM prices paid (both); regional prices paid and received; NFIB price plans; import prices; air fares; last month's surprise; UNROUNDED prior core.
- Headline: retail gasoline and its seasonal factor, food prices, Cleveland nowcast minus consensus.
- Season and calendar: is there a month in which core CPI beats consensus more often (January, first quarter)? What does the annual seasonal-factor revision do?
- Core PCE after CPI and PPI are out: does consensus still leave something?
- GDP: Atlanta Fed GDPNow last value minus consensus (gdpnow_history.xlsx, dated vintages), New York Fed nowcast, both by year. Which is biased, when, and does the market follow it?

## Also answer
- Rounding: how often is the surprise only a rounding matter, and do yields fade those by the close?
- When the Cleveland nowcast and consensus differ by 0.05 point or more, who was right, by year, and has it changed since 2021?
- Does a core CPI beat or miss tell which side core PCE then lands on against its own consensus?
- State the leans today with the current Cleveland nowcast, and what later inputs would flip them.

## Rules shared with C19 and C20 (read both prompts, then their verdict.md on branches astra/c19-ism-lean-20261226 and astra/c20-week-ahead-20261226)
- Reuse `research/c20/code/lean_engine.py`. At most 8 agents, hard stop 90 minutes. Public data only (environment allowlist plus `codex-inputs`), dated sources, no trade advice.
- Predict the SURPRISE against consensus, not the level or the change. Consensus may already hold every input: if so, say it plainly.
- First prints with consensus since 2007: ForexFactory archive
  https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv (no header: time UTC, currency,
  impact, event, actual, consensus, previous). Later months and coming consensus: `codex-inputs` us_surveys/us_calendar_tradingview_20261226.csv.
- Only inputs released before the number, each release time checked. Revised histories are labelled, with the result on first prints beside them.
- Freeze first: at most three simple leans per number, signs and reasons in `frozen.md`, code committed before any score. Lean only beyond half of the model's own past standard deviation.
- Walk forward from 2010; 2010-18 and 2019-26 apart; 2020-21 with and without; right count and total for above and below calls apart; compared with "consensus is unbiased", "always
  above", "always below" and "same as last surprise"; big surprises on the right and wrong side; shuffled placebo with one 10% false-discovery cut over everything.
- What STOPPED working is as useful as what works: C19 found regional surveys led the ISM surprise 30/44 to 2018 and 14/35 since. Report every such break with dates.
- Thin but striking cases (even 3 of 3): dates, count, how likely chance is. Label them; never tune on them.
- Market side: US 2y and 10y futures (and cash where dated), DXY, USDJPY, S&P 500: drift from the last input to just before the release, first 30 and 60 minutes, same close, at most the next
  session. Right calls against wrong calls, beside ordinary releases. Was the lean already in the price?
- Say what an experienced macro trader would NOT have guessed. A finding he would guess without the study is not a finding.
- Output as in C20, in the folder named below: `brief.md` (answer first, then one row per number: Singapore time, consensus with source and time, lean, probability, right n of N, market when right and
  wrong, what would flip it), `verdict.md`, `frozen.md`, `leans.json`, `codex_research.json`, `completeness.md` (one row per item of this prompt: done / partial / not done and why), tables as CSV,
  code with a script that updates the lean from a CSV of inputs. Grades A to D as in C20. One draft PR; do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for a login or key.
