# Next 2 days (Watch, first view)

The owner's ask of 26 December 2026, approved from a sample page the same evening (card, 22:01 SGT): which releases of the
next two or five days move markets, the up to three markets each one usually moves most over the following day, and what is
unusual in those markets now, even when it is too weak for the Attention list. It replaced the Potential trades view.

## The parts

| Part | What it is |
|---|---|
| `nextdays/study.json` | The study's result for 92 kinds of release: tier, usual local release time, calendar names, up to three markets with their evidence. Made once, on 26 December 2026. Sizes and counts only. |
| `nextdays/calendar.py` | One dated list from six calendars, in the order of trust given at its top. |
| `nextdays/dates.csv` | Dates read by hand from the publisher, for the releases the calendars get wrong (ISM) or leave out (Fed minutes). |
| `nextdays/markets.py` | Daily closes of the markets, what is unusual now, and the season line. |
| `nextdays/build.py` | Writes `nextdays-data/nextdays.json`. Dates, moves and ratios only, never a price or yield level, because the branch is public. |
| `.github/workflows/nextdays.yml` | Started by the last step of `attention.yml` each morning, and by a schedule every few hours. About a minute. |
| `site/nextdays.js` | The page. `scripts/desk_health.py` watches the file: behind after 14 hours, a warning when a source is missing. |

Checks: `python -m pytest -q tests/test_nextdays.py`, `node --test tests/c11_attention.test.cjs`,
`node tests/nextdays_browser.cjs nextdays.json SHOTS` and `node tests/c11_attention_browser.cjs X X SHOTS attention`.

## What the page lists

- **Clear mover** and **Some reaction** are listed. Releases tested without a clear reaction sit in a closed fold with the
  smaller releases nobody tested. His words, 26 December 2026, 22:04 SGT: few events move markets, "and that is what should be
  in the watch".
- A release stays for six hours after its time, marked "already out".
- A date from our own rule and not from a calendar says "date estimated": Taiwan's exports, Korea's exports, Spain's flash CPI.
  When two calendars differ, the page names the other day.
- Indonesia, the Philippines, Malaysia, Singapore, Switzerland and Sweden come from the IMF's release calendars, read at every
  run; Korea, Thailand and India are checked against them. The IMF turns away parallel calls, so they go one at a time. It gives
  days and no times: a studied release takes its usual hour, a smaller one prints "time not given".
- Two and five days are business days (his words, 26 Dec 2026, 23:11 SGT): the trading day running now, if it is a business
  day, and the next ones, to the New York close of the last. Weekends, 25 December and 1 January are not counted; a
  holiday in one country is, and the page names the closed exchanges. The page prints the days it covers.
- Season counts from the event's own day: from the last close before it, over five sessions, whose dates are printed. It
  appears when at least 8 of 10 years went the same way, which one market in nine does by luck alone. Korean and Singapore
  yields and the Philippine index have no season history here.
- "By critical level" adds points: 3 within half an ordinary day of a 52-week extreme, 2 in the outer tenth of the range, 2 for
  RSI at or beyond 70 or 30, 2 for a move of 2.5σ or more (1 from 1.8σ; σ as on Movers, since 27 December 2026), 2 for a row on the Attention list, 1
  for sitting on the 200-day average (0.5 for the 50-day), 1 for the season. The highest of the release's markets counts. The
  weights are a judgment, not an estimate.

## The study

- Up to 24 trading hours from the last hourly price before the release, up or down, divided by the market's own ordinary
  day at the time. December 2024 to December 2026, 8 to 14 candidate markets per release chosen first by economic logic, 769
  pairs. The first four hours and daily closes from 2010 to 2024 are the second and third witness.
- The estimate shrinks toward an ordinary day (1.0) as far as the three witnesses are weak. A market is named from 1.05 up. Two
  markets whose weekly moves correlate above 0.75 are not named together.
- Tiers: clear, some and none count 19, 35 and 38 kinds. Which release matters is firm (the two periods correlate at 0.47); the
  order of its three markets is not (0.29 to 0.36 inside one release). It is the size of the move, never its direction.
- Critical levels: on the 21 biggest releases since 2010, moves were 11% larger near a 52-week extreme and 13% larger with RSI
  beyond 70 or 30, and the same on days without a release. Moving averages added nothing.

## Known gaps

- Bank of England two-year and RBA two-year yields are published a week late. The page prints the date of
  each close and how many of that market's own sessions it has missed; a local holiday is not counted. Implied volatility
  carries its own date and count.
- Shanghai's, Mumbai's and Singapore's holidays for the next year reach the library late in the year; until then the page says
  they are not known.
- `dates.csv` ends with May 2027 for the ISM and 30 December 2026 for the Fed minutes. ISM publishes its own calendar; the
  minutes come three weeks after each Fed decision. The study should be run again around December 2027.
