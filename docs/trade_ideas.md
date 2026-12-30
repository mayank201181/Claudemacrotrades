# Trade ideas tab

Owner's ask, 30 Dec 2026 (15:21, 15:22 and 15:25 SGT). Fourth tab of the dashboard, live from 31 Dec 2026. Two models, Fable 5.2 (max)
and Neon, may put on any idea in any asset class. The old trade books stay frozen and are not connected to it.

## Rules (his)

- Two days to three months. Long or short cash with a stop and a take profit, or a bought call, put, call spread or put spread. No exotics.
- Any ratio of stop to target is fine, but expected value must be positive.
- The probability is a judgment. It is **never** worked out from the distances of stop and target.
- Entry is the close of the first hour of trading. A model may change its mind any day; the card changes only then.
- Two rounds a day, Asia (on the page by 11:00 SGT) and New York (by 11:00 New York time). No compulsion: a round with no idea is a good round.
- No order is ever sent to a broker.

## What the code does with them

- **Entry**: the close of the first full hour of trading that starts after the idea was posted. A market that is shut enters at its next open.
- **Exit**: target when touched, stop on an hourly close (the exit rule of 23 Oct 2026), both in one hour counts as the stop; last day, 22:00 UTC;
  or the first hourly close after the model asks to close. A stop may only be tightened. New levels count from the next hour.
- **R**: 1R = entry to the first stop, or the premium. Price only, no carry and no costs.
- **ATR**: average true range of 20 full sessions before entry (FX on the 17:00 New York cut).
- **Past cases**: from every session since 2000, how often this stop or this target came first within the same number of sessions; the same for
  days with the same trend, and for the same time of year. Shown on the card beside the model's own odds, with the number of cases that do not
  overlap, and beside stop / (stop + target), which is what no edge gives.
- **Options** are priced by the code from the market's Cboe volatility index (SPX, NDX, EEM, FXI, EWZ, TLT, GLD, USO), one volatility for all strikes.
  Free option quotes cannot be read (Cboe refuses programs), so these are model prices, not quotes; low strikes are too cheap in them.
- An idea that has no positive expected value, or is past its stop or target, at the entry hour is not entered, and the card says why.

## Parts

| Part | Where |
|---|---|
| Rules, list of markets, tests | `supabase/functions/_shared/ideas.ts`, `ideas.test.ts` |
| Live job, :12 and :42, and the upload door | `supabase/functions/dash-ideas` |
| Tables, read, schedule | `supabase/migrations/071_trade_ideas.sql` |
| Page | `site/ideas.js`, `tests/ideas_browser.cjs` |
| A round's sheet, odds, check and post | `scripts/trade_ideas/sheet.ts`, `round.ts` |
| Orders to the models, the key | project files `trade_ideas/` (private) |

Futures are dated contracts with a last day in `MARKETS`. **By mid February 2027 add the June contracts** (and May or later for energy and metals).

## ROUND.json

```json
{ "model": "fable", "round": "morning", "note": "One or two sentences: what you did and why, also when nothing.",
  "changes": [ { "n": 3, "do": "stop", "level": 1.0626, "why": "..." }, { "n": 4, "do": "close", "why": "..." },
               { "n": 5, "do": "target", "level": 101.2, "why": "...", "odds": { "target": 0.5, "stop": 0.3, "time": 0.2, "time_r": 0.1 } },
               { "n": 6, "do": "until", "until": "2027-02-26", "why": "..." } ],
  "ideas": [
    { "id": "short-xxxyyy-31dec", "market": "EURUSD", "side": "short", "until": "2027-01-29",
      "stop": { "atr": 1.5 }, "target": { "level": 1.0123 },
      "odds": { "target": 0.45, "stop": 0.40, "time": 0.15, "time_r": 0.1 }, "steps": ["Start: ...", "Plus 5: ...", "Minus 3: ..."],
      "why": { "fundamental": "", "catalyst": "", "trigger": "", "technical": "", "trend": "", "positioning": "", "priced": "", "seasonality": "", "options": "" },
      "wrong": "What would prove it wrong.", "links": [ { "t": "name", "u": "https://..." } ] },
    { "id": "fxi-callspread-31dec", "market": "FXI", "side": "long", "until": "2027-02-19",
      "option": { "legs": [ { "cp": "call", "side": "buy", "pct": 100 }, { "cp": "call", "side": "sell", "pct": 108 } ],
                  "ends": [ { "p": 0.35, "pct": 94 }, { "p": 0.30, "pct": 101 }, { "p": 0.35, "pct": 110 } ] },
      "steps": [], "why": {}, "wrong": "", "links": [] } ] }
```

`stop` and `target` take `atr` (distance) or `level` (price). `time_r` is the average result in R when time runs out. `ends` are the prices the model
expects at expiry, in % of the entry price. Leave out parts of `why` that say nothing. `id` is yours and never used twice.
