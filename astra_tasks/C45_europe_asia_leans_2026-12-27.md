# C45 Which side of consensus will the first week's inflation and Asian data land on? (Sun 27 Dec 2026)

Folder `research/c45/`, branch `astra/c45-europe-asia-leans-20261227`.

## Numbers (check each time and consensus)
Spanish flash CPI (Wed 30 Dec), Korean CPI (Thu 31 Dec), RatingDog China manufacturing PMI and Indonesian CPI (Mon 4 Jan), Philippine, Thai, Swiss, French and German flash CPI (Tue 5 Jan), Australian CPI and
euro area flash CPI, headline and core (Wed 6 Jan), Japanese wages (Thu 7 Jan), Canadian jobs (Fri 8 Jan).

## Inputs to test, each for the number it should lead
- Euro area flash CPI, headline and core: the surprises already printed that month in Spain, France, Germany, Italy, Belgium and the German states; pump prices (EU weekly oil bulletin), gas; selling-price
  expectations; last month's surprise; unrounded prior. Main question: once Germany, France and Spain are out, is anything left for the euro area number, or has consensus moved?
- German CPI: Spain and the German states (the states print the same day: how much of the national surprise do the first three give, and do Bund futures wait?). French CPI: Spain, energy tariffs.
- Spanish CPI: electricity spot prices, pump prices, base effects, last surprise. Swiss CPI: rents, electricity tariffs, the franc, last surprise.
- Australian CPI: the previous monthly prints, fuel, electricity rebates and their end dates, Melbourne Institute gauge, New Zealand's selected prices.
- Thai, Philippine, Indonesian and Korean CPI: fuel price decisions, food (rice, pork, vegetables) from official daily or weekly lists, central bank ranges published before the release (Bangko Sentral gives one each
  month: where in its range did the number land, and against consensus?), last surprise.
- RatingDog PMI: the official PMI of 31 December and its new orders, EPMI; which of the two PMIs surprises when the other already has?
- Japanese wages: Rengo and Keidanren bonus tallies, scheduled pay, sample-change months, working days. Canadian jobs: last surprise, the US report the same day, seasonal pattern of December.

## Also answer
- Fuel and base effects are known to everybody: which country's consensus still misses them, and in which direction?
- After the euro area's biggest countries all beat, did the euro area number beat, and did 2y Schatz yields still move?
- State the leans today, and what each release on the way (Spain 30 Dec, Germany and France 5 Jan) would change.

## Rules shared with C19 and C20 (read both prompts, then verdict.md on branches astra/c20-week-ahead-20261226 and astra/c22-cpi-gdp-lean-20261226)
- Reuse `research/c20/code/lean_engine.py`. At most 8 agents, hard stop 90 minutes. Public data only (environment allowlist plus `codex-inputs`), dated sources, no trade advice.
- Predict the SURPRISE against consensus, not the level or the change. Consensus may already hold every input: if so, say it plainly.
- First prints with consensus since 2007: ForexFactory archive
  https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv (no header: time UTC, currency,
  impact, event, actual, consensus, previous). Later months and coming consensus: `codex-inputs` us_surveys/nonus_calendar_tradingview_20261226.csv
  and the project calendar https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/nextdays-data/nextdays.json. Where a country has no consensus history (Korea, India, Thailand, Indonesia, Philippines), look for a dated one; if none, say so.
- Only inputs released before the number, each release time checked. Revised histories are labelled, with the result on first prints beside them.
- Freeze first: at most three simple leans per number, signs and reasons in `frozen.md`, code committed before any score. Lean only beyond half of the model's own past standard deviation.
- Walk forward from 2010; 2010-18 and 2019-26 apart; 2020-21 with and without; right count and total for above and below calls apart; compared with "consensus is unbiased", "always
  above", "always below" and "same as last surprise"; big surprises on the right and wrong side; shuffled placebo with one 10% false-discovery cut over everything.
- What STOPPED working is as useful as what works: C19 found regional surveys led the ISM surprise 30/44 to 2018 and 14/35 since. Report every such break with dates.
- Thin but striking cases (even 3 of 3): dates, count, how likely chance is. Label them; never tune on them.
- Market side: the currency against the dollar and against its peers, local 2y and 10y yields or futures: drift from the last input to just before the release, first 30 and 60 minutes, same close, at most
  the next session. Right calls against wrong calls, beside ordinary releases. Was the lean already in the price?
- Say what an experienced macro trader would NOT have guessed. A finding he would guess without the study is not a finding.
- Output as in C20, in the folder named below: `brief.md` (answer first, then one row per number: Singapore time, consensus with source and time, lean, probability, right n of N, market when right and
  wrong, what would flip it), `verdict.md`, `frozen.md`, `leans.json`, `codex_research.json`, `completeness.md` (one row per item of this prompt: done / partial / not done and why), tables as CSV,
  code with a script that updates the lean from a CSV of inputs. Grades A to D as in C20. One draft PR; do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for a login or key.
