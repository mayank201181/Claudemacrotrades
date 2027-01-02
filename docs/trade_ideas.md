# Trades tab (trade ideas)

The tab is called **Trades** (owner, 30 Dec 2026, 16:40 SGT); its id stays `tradeideas`. The frozen old books are **Old trades** under Sources, Analytics, id `trades`, links unchanged.

Owner's ask, 30 Dec 2026 (15:21, 15:22 and 15:25 SGT). Fourth tab of the dashboard, live from 31 Dec 2026. Two models, Fable 5.2 (max)
and Neon, may put on any idea in any asset class. The old trade books stay frozen and are not connected to it.

## Rules (his)

- Two days to three months. Long or short cash with a stop and a take profit, or a bought call, put, call spread or put spread. No exotics.
- Any ratio of stop to target is fine, but expected value must be positive.
- The probability is a judgment. It is **never** worked out from the distances of stop and target.
- Entry at the live market price when the idea goes up, or an order at a level (1 Jan 2027, 09:32 SGT: "just enter it wherever the market is. There is no condition of first hour
  close"; "ideally the time should not be before one can see it on the dashboard"). Until then it was the close of the first hour. A model may change its mind any day; the card changes only then.
- Two rounds a day, Asia (on the page by 11:00 SGT) and New York (by 11:00 New York time). Only for convenience (1 Jan 2027): an idea may go up at any time. No compulsion: a round with no idea is a good round.
- Risk budget (30 Dec 2026, 15:40 SGT): each book has 50R for the year. 1R a trade as a rule, 0.5R for low and 2R for very high conviction; no number of
  trades to reach, none to stay under. Once a book has lost 25R net: 0.5R as a rule, 1R for high conviction, less than 0.5R for low.
- Portfolio construction (30 Dec 2026, 15:42 SGT): a model may add a hedge, also one that is not its view, when its ideas lean one way or before a big number.
  Never compulsory. A hedge needs a clear plan, and the model must look at it again after the number.
- Both books start empty on 31 Dec 2026 and count as 2027 from the first trade. A split into YTD and since inception comes only at the end of 2027.
- No order is ever sent to a broker.

## What the code does with them

- **Entry** (`entryAt`): the first live price whose own trade time is not before the moment the idea was stored, which is when the page can show it. The price is Yahoo's
  last trade with its time (`quote`), and only inside the venue's session. Futures reach us 10 to 20 minutes late, so the entry shows up that much later, with its true
  time; the card gives the time of posting, of the price and the delay. Indices, funds and currencies are requoted while shut, so their price must have moved
  since the first one read after the post. With no usable price for 3 hours the first full hourly close is taken.
  **Market shut when the idea goes up** (his words 1 Jan 2027, 10:33 SGT: "the first price may be very wide in terms of bid offer ... maybe use the close of the first minute"): it enters
  at the close of the first minute after the open (`opening`, from Yahoo's 1-minute bars of the day; a flat minute at the old price is a requote, not an opening). A lunch break or a holiday counts as
  shut too. Yahoo has no minutes for dated futures: there nothing of 18:00 New York (grains 20:00 and 09:30) counts, and the first price after that minute is used (`opensAt`), read every two
  minutes. The same for the legs of a spread. Currency prices of the feed begin on Monday at 08:00 SGT, and
  he is fine with that for G7 (10:40 SGT); after a weekend or holiday USDTWD, USDPHP and USDIDR wait for 09:00 and USDINR for 11:30 SGT (`HOME`; his words 10:38 and 10:40. Taiwan, the peso and the rupee
  agree with bank and market handbooks; the rupiah's hour is his alone, and no source was found for the baht and the ringgit, which enter at their first real minute). The won trades round the clock at home since July 2026. Already past its stop or target at that price = not entered (void), and
  for three days every `book` (`not_entered`) and `post` (`DECIDE`) asks the model to decide again (his words 10:34 SGT; `missed`). A request to close follows the same rule.
  Cron `dash-ideas-due` runs the job every two minutes, only while an idea waits or is asked to close.
- **Holidays** (his words 1 Jan 2027, 17:48 SGT: "Korea market isn't open today, so how did it enter it at 11:35? And it has to enter it when the market is trading, right?"): no price of a day on which
  the market is shut counts for anything, no entry, order, stop, target, close or current price (`shutAt`, at the top of `advance`). Each market goes by its own calendar: `closures.ts`, and `SHUT27` for
  what is missing there (London, Singapore, Jakarta, Sao Paulo, CME; Taiwan dollar, rupee, peso, baht, ringgit). S&P 500, Nasdaq 100 and US funds go by New York's calendar, options on them too, even when the
  future trades. Currencies dealt all over the world go by 1 January and 25 December only; so does the won, because Seoul deals it round the clock since 6 July 2026, Korean holidays
  included, except at weekends and on 1 January (Korea JoongAng Daily, 19 Jul 2026). The end of Ramadan and Eid al-Adha are expected dates for the peso. Extend `closures.ts` and `SHUT27` before 2028.
  Second net, for a closure no calendar knows: an opening or a live price needs at least three different minute closes within 20 minutes (`alive`). On 1 Jan the won showed 1,331.4, then 1,326.8 for hours.
- **Order**: `"order": { "when": "below", "level": 83.5, "until": "2027-01-08" }` enters only when the market trades there. Buy below or sell above fills at the level, buy above or
  sell below at the level or worse, an option at the market of that moment (`level` is the underlying's). Already there = at the market. A market that reopens beyond the level
  fills at the close of its first minute, because the level itself never traded; a level touched only inside that minute does not fill. Not reached by `until` (default: the last day) = void.
- **First part hour**: in the hour of the entry only the close counts for stop and target, because its high and low may be older than the entry.
- **Correction** (his words 1 Jan 2027, 09:34 SGT: "this is just a correction of a mistake"): `{ "n": 3, "do": "fix", "why": "what was wrong", "text": { "why": { "catalyst": "..." } } }` replaces words in `why`, `wrong`,
  `steps` or `links` in place. One small line on the card, nothing under Changes; the old text stays in `log`. A row with `s.by` was posted again under that number (only F2) and is not shown.
- **S&P 500 and Nasdaq 100 options outside New York hours** (his words 31 Dec 2026, 14:21 SGT: "So long as it is around there, I'm okay to accept it";
  "why doesn't it put on the trade based on futures"): the index level is the future (`fut` in `MARKETS`: ESH27, NQH27) less the median gap between
  the two at the last three cash closes (`overnight` in `ideas.ts`), so such an option enters at the live price, and is marked hourly, round the
  clock. The premium uses the last quoted volatility of the strikes, moved with VIX or VXN. State keeps `entry_est`, `last_est`, `exit_est`, and the page says
  "estimate". No estimate when the gap is missing, over 3%, or older than 5 days; none after the cash close of the expiry day. A cash idea on either
  index should name the future. When ESH27 and NQH27 end (17 Mar 2027), `fut` must move to June. Other options (ETFs) wait for New York.
- **Past cases of USDCNH and CNHJPY**: Yahoo has no long history of the offshore yuan, so the count uses the desk's own daily closes since June 2015 (`desk` in `MARKETS`, function `act: history`, key file of
  the rounds). Closes only: the ATR is 2.1 times the average daily change and levels are looked for 0.35 ATR nearer (`baseRate`). Price, ATR, entry and stop of a live idea are not affected.
- **Feed down**: an idea past its last day stays open and stale until prices for that day are in; flat requotes of a shut market are ignored.
- **Exit**: target when touched, stop on an hourly close (the exit rule of 23 Oct 2026), both in one hour counts as the stop; last day, 22:00 UTC;
  a target the market opens beyond is booked at the worse of that hour's open and close, never worse than the target (1 Jan 2027, as entry orders do; not for curves and ratios);
  or the first live price after the model asks to close. A stop may only be tightened. New levels count from the next hour.
- **R**: 1R = entry to the first stop, or the premium. Price only, no carry and no costs. A stop is booked at the actual hourly close, so it can lose more than 1R.
  Measured on two years of hourly bars, 30 Dec 2026: the close lies 0.13 ATR beyond the stop on average where trading goes round the clock, 0.3 ATR where a
  market shuts overnight (`overrun`). Expected value counts the stop at that loss (1.13R or 1.3R with a stop 1 ATR away), and so does "no edge" on the card.
  The rule itself is his (card of 23 Oct 2026: "Yes: TP touch, SL hourly close").
- **Curves**: `US2S5S`, `US2S10S`, `US5S10S`, `US2S30S`, `US5S30S`, `US10S30S`; long = steepener. Two Treasury futures at equal DV01, in basis points, set equal to the
  cash curve of 29 Dec 2026 (`CAL`). Against the cash curve the level was within about 1 bp over six weeks and 4 bp after ten, so calibrate again with new contracts.
- **One rule for prices** (30 Dec 2026): an hourly bar is used only if it was a real trade and its own hour is over (`usable`). `advance` filters once, so entry, mark, stop, target,
  close and volatility see nothing else. A currency that trades only part of the day (USDINR, USDMYR, USDBRL) gets daily sessions of its own usual length, so its ATR comes from its latest days.
- **Refused before it is stored** (`unpriceable`, also left off the sheet): fewer than 21 full days, daily prices behind the hourly ones, or fewer than 3 hours with real trades a day.
  On 30 Dec that was USDIDR (since 1 Jan 2027 booked once a day, next line), BUND and ZNM27. An idea still waiting after more than 3 weekdays says "no price for N days" in its row.
- **USDIDR, one price a day** (`once`, `onceADay`; his yes 1 Jan 2027, 21:23 SGT: "Entry, stop and target all count at the late-afternoon price, 16:00 to 18:00 SGT. A stop crossed earlier in the day is booked
  only at that price."). The market trades about 10:00 to 17:00 SGT; only Yahoo's feed is thin (the price moves in about 3 hours a day, old prices in between). Its last price of 16:00 to 18:00 was within 0.05% of the
  desk's other source on 24 of 24 days. Each day is one flat bar ending 18:00; a day without any movement is no price. Posted, or asked to close, after 16:00: the next trading day. An order fills at the first afternoon
  price at its level or beyond. ATR = 2.1 times the average daily change; a stop loses 0.5 ATR beyond its level on average (counted in the EV). Past cases from the desk's closes since June 2015 under the same rule.
  The card says "Booked once a day". Ratios with USDIDR are still refused, options too.
- **Ratios**: any two markets as `A/B`, equal money in each leg, both legs in their own currency; long = A over B. Not for Treasury futures (use a curve) and not for two
  markets whose hourly bars start at different minutes (a US index or share at half past, a future on the hour): such an idea is refused. For curves and ratios only hours in which both legs traded count, ATR is made from hourly closes, and the target needs an hourly close too.
- **Budget**: results count as booked, also beyond 1R. Open risk counts the way to the stop. A new idea is refused when net loss plus open risk would pass 50R, or when it is over 2R (1R once 25R are lost). Open risk = to the present stop.
- **Hedge**: may have a negative expected value; says what it covers, costs and saves. Once its `review` time has passed, every post answers DECIDE until a change
  is sent for it (`keep`, `close`, `stop`, `target`, `until`). The stats count hedges apart; the risk budget holds them.
- **ATR**: average true range of 20 full sessions before entry (FX on the 17:00 New York cut).
- **Past cases**: from every session since 2000, how often this stop or this target came first within the same number of sessions. Daily history has no hourly closes, so the
  stop is looked for `overrun` further out; on the last two years this gave the same shares as the live rule within 1 to 2 points on average, 3 at most (16 markets, 5 pairs of
  stop and target). For curves and ratios it uses daily closes, checked the same way on 12 pairs. Also counted: the same for
  days with the same trend, and for the same time of year. Shown on the card beside the model's own odds, with the number of cases that do not
  overlap, and beside what no edge gives (stop x average loss against target).
- **Options** need the quoted volatility of every strike, read from Interactive Brokers market data (delayed, middle), so the skew is real. The live job
  cannot reach that quote feed: between quotes it moves each strike's volatility with the market's Cboe index, so only SPX, NDX, EEM, FXI, EWZ, TLT, GLD
  and USO are possible. Without a quoted volatility an option idea is refused. Middle price, no dealing spread, European exercise.
- An idea that has no positive expected value, or is past its stop or target, at the entry hour is not entered, and the card says why.

## Parts

| Part | Where |
|---|---|
| Rules, list of markets, tests | `supabase/functions/_shared/ideas.ts`, `ideas.test.ts` |
| Live job, :12 and :42, every 2 minutes while something waits, and the upload door | `supabase/functions/dash-ideas` |
| Tables, read, schedule | `supabase/migrations/071_trade_ideas.sql`, `075_ideas_live_entry.sql` |
| Page | `site/ideas.js`, `tests/ideas_browser.cjs` |
| Comments (trial), shown in the Brief | `checkComment`, act `comment`, migrations 077 and 078, `site/comments.js`, `tests/comments_browser.cjs` |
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
    { "id": "short-xxxyyy-31dec", "size": 1, "bet": "Dollar up on ...", "market": "EURUSD", "side": "short", "until": "2027-01-29",
      "stop": { "atr": 1.5 }, "target": { "level": 1.0123 },
      "odds": { "target": 0.45, "stop": 0.40, "time": 0.15, "time_r": 0.1 }, "steps": ["Start: ...", "Plus 5: ...", "Minus 3: ..."],
      "why": { "fundamental": "", "catalyst": "", "trigger": "", "technical": "", "trend": "", "positioning": "", "priced": "", "seasonality": "", "options": "" },
      "wrong": "What would prove it wrong.", "links": [ { "t": "name", "u": "https://..." } ] },
    { "id": "fxi-callspread-31dec", "size": 0.5, "bet": "China policy", "market": "FXI", "side": "long", "until": "2027-02-19",
      "option": { "quoted_at": "2026-12-30T21:00:00Z",
                  "legs": [ { "cp": "call", "side": "buy", "level": 31, "iv": 0.207 }, { "cp": "call", "side": "sell", "level": 34, "iv": 0.203 } ],
                  "ends": [ { "p": 0.35, "pct": 94 }, { "p": 0.30, "pct": 101 }, { "p": 0.35, "pct": 110 } ] },
      "steps": [], "why": {}, "wrong": "", "links": [] } ] }
```

`market` is a code of the sheet, a curve (`US2S10S`) or a ratio (`NQH27/ESH27`). `stop` and `target` take `atr` (distance) or `level` (price). `time_r` is the average result in R when time runs out. `ends` are the prices the model
expects at expiry, in % of the entry price. A hedge adds `"hedge": { "covers": "", "cost": "", "saves": "", "review": "2027-01-13T14:00:00Z", "plan": "" }`. Leave out parts of `why` that say nothing. `id` is yours and never used twice. `size` is the risk in R. `bet`
names in a few words what the idea is really a bet on; the same words for the same bet, so that the stats can add them up.

## Comments in the Brief (since 2 Jan 2027)

Owner's idea, 2 Jan 2027, 18:01 SGT, and where it stands, 18:08 SGT: the last tab of the Brief (his words 2 Jan, 19:30), in which Fable 5.2 Max and Neon say every day what the past 24 hours mean for the macro markets and for their
own thinking. "If it impacts their trade, they may mention, they may not mention." "If it is just an excess of verbiage and of no use, then maybe we can stop it after 1 week". One sub-tab a model, newest first, days before the
newest closed. It does not come from the Opus page and shows also when no page is up.

- Twice a day on weekdays since 2 Jan 2027, 18:40 SGT (his words: "very useful ... morning 11, evening 11"): `daily` by 11:00 SGT, `evening` about 10:00 New York time, or by 10:30 when a figure comes at 10:00. When, what is read first and what it says: project file `trade_ideas/ORDER.md`.
- `round.ts night` also writes `dashboard.txt`, the tabs that move during the day (Asia flows, 4-hour technicals, attention).
- Posted with `round.ts comment --file=COMMENT.json --key=FILE` (`--dry=1` only checks). `book` gives a model its own last three comments, never the other's.
- COMMENT.json: `{ "model": "fable", "slot": "daily", "comment": { "short": "", "changed": "", "news": "", "macro": "", "watch": [ { "what": "level or event", "then": "what I would do" } ], "positions": [ { "n": [1, 3], "say": "" } ], "links": [ { "t": "", "u": "https://" } ] } }`.
  Only `short` is required; leave out every part that has nothing to say. `slot` may be left out for the comment of the day; the same slot on the same day replaces it.
- A second comment on a day with a big event: a slot of its own, such as `"evening"`.
- No question box and no answers here (his words, 18:11 SGT: "Only put the model says comments"); his questions stay in the project chat.
- Model `desk`: a study of the desk, with `title` and, if wanted, `table` (`head`, `rows`, `note`; texts). It gets a third sub-tab while there is one.
- To end the trial: head of `site/comments.js`.
