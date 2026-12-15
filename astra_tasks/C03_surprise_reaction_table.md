# C03: Surprise-to-price reaction table (G10 + Asia), and what it implies for the next two weeks

You are the coordinating agent. Fan out to subagents (up to 120) by country or event family. Hard stop: 8 hours.

## Why
A desk trades the market's reaction to a data surprise, not the data number. We want, for every major release and
central-bank decision, how much front-end rates, FX and the equity index move per unit of surprise versus consensus,
whether that move fades or extends over the next days, how it depends on regime, and what that means for the events
due in the next 14 days. All five of the desk's digest writers will read the output, so it must be machine-readable.

## Prior work to reuse (read first)
- `astra_tasks/A15_event_reaction_database.md`: an earlier spec for a 2010-2026 event reaction database
  (event dates/times from official sources, first observation after the announcement, a 21:00 UTC close rule).
  Its database is not in the repo: rebuild what you need from public sources, following its timing rules.
- `research/c02/consensus/` on branch `astra/c02-uk-nowcast`: code and pinned public archives for historical consensus
  (Forex Factory scrapes, TradingView archive, FinancialJuice, Myfxbook snapshots). Reuse and extend to the
  events below. Keep its timestamp discipline: a consensus must be captured before the release where possible;
  record capture time, and report results separately for pre-release-timestamped quotes.

## Events (2012-01 to 2026-12, or as far as consensus exists)
- Data: US CPI (headline, core m/m), NFP, core PCE, retail sales, ISM manufacturing; euro area flash HICP; UK CPI,
  services CPI, regular pay, unemployment; Japan Tokyo and national CPI; Australia CPI (monthly and quarterly),
  employment change, unemployment; NZ CPI, unemployment; Canada CPI, employment; Korea CPI, exports; China CPI, PPI,
  official manufacturing PMI, trade; India CPI; Indonesia, Philippines, Thailand CPI; Taiwan exports.
- Central banks: Fed, ECB, BoE, BoJ, RBA, RBNZ, BoC, SNB, Norges, Riksbank, BoK, RBI, BI, BSP, BoT. Surprise =
  decision minus consensus (bp); also the press-conference/statement day as one event.

## Prices (public, daily; intraday only where a free official source exists)
Per country: 2y government yield (or the shortest liquid tenor available; state it), 10y yield, FX vs USD, main equity
index; plus DXY, VIX, Brent for every event. Use FRED/ALFRED, central banks, ECB SDW, Yahoo, stooq, MOF Japan, BoK etc.
on the allowlist. List blocked sources under "Sources wanted"; never work around a block.

## Measures
- Surprise in each event's own units and standardised by the trailing 3-year standard deviation of that event's
  surprises (known at the time).
- Reaction windows: event day (last close before -> first close after, per A15's timing rules), day +1, +5, +20.
- Per event type x asset: n, slope per 1 sd surprise (and per 0.1pp / 10bp), t-stat with HAC errors, R2, sign hit
  rate, asymmetry (positive vs negative surprises), and fade/extend: share and mean of the day+1..+5 move in the
  direction of the day-0 move.
- Regime splits: policy cycle (hiking / on hold / cutting, from the event country's policy rate path), VIX above/below
  its 252d median, and 2012-2019 vs 2020-2026. Report how the slope changed in the last 3 years.
- Cross-market spillover: US CPI/NFP/FOMC surprises onto every other country's 2y, FX and equity.

## Gates (descriptive slopes are not trades; the drift is)
1. Before scoring anything, commit definitions.md (events, sources, timing rules, surprise definitions, windows,
   regime definitions) and candidates.csv (every event x asset x window x regime cell you will test). Record their
   sha256 in manifest.json; never edit them afterwards.
2. Any "fade/extend" (day+1..+5 drift) claim is a candidate signal: in-sample 2012-2021, holdout 2022-2026 run once,
   last; BH across all drift cells; matched random-date placebo. Labels: TRADABLE DRIFT (holdout same sign, BH q<0.10,
   beats placebo), WATCH, NONE. Day-0 slopes are labelled DESCRIPTIVE.
3. Report every cell, not only the strong ones.

## Outputs
One draft PR on branch `astra/c03-reaction-table`, files only under `research/c03/`:
- `reaction_table.csv`: one row per event type x asset x window x regime with the measures above and the label.
- `upcoming.json`: every listed event in the 14 days from today with date/time (UTC), consensus if public, the 1-sd
  surprise size, the expected move per 1-sd surprise for each asset in the current regime, any TRADABLE DRIFT cell,
  and as_of. Plain fields, no prose, so a digest can quote it.
- `results.md`: first lines = the five most useful facts for a macro PM this fortnight (e.g. "a 1-sd UK services
  CPI surprise moved 2y gilts X bp in the current cutting cycle versus Y before"), then the per-country tables,
  regime changes, drift results, data limits, Sources wanted.
- `code/` that rebuilds everything from public sources, plus `refresh_upcoming.py` that regenerates `upcoming.json`
  alone in under 5 minutes (it will be re-run daily).
- `definitions.md`, `candidates.csv`, `manifest.json`, `checks.csv`.
- Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
