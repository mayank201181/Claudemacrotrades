# C47 · A live calendar of dated currency flows for the Watch tab (build, 27 December 2026)

Reader: a macro PM in Singapore who trades G10 and Asian currencies and options. His ask (27 Dec 2026): flows with a known
date belong on the page **even when they do not move the price**; the coming week matters most. This is a build, not a study.
C29 (branch `astra/c29-known-flows-20261227`, `research/c29/`) already collected 1,602 dated rows to 27 February 2027 and the
past reactions. Reuse its rows, code and sources; do not repeat its tests. Its result stands: no currency flow passed. So the
page never says that a flow will move a currency.

Public data only. No positions, levels held, account, secret or private feed. Read `AGENTS.md`, `docs/next2days.md`,
`nextdays/`, `site/nextdays.js` and `site/attention.js` first and follow their style.

## Where you may write
Branch `astra/c47-flow-calendar-20261227`, one draft PR. New files only: `flowcal/`, `.github/workflows/flowcal.yml`,
`site/flowcal.js`, `tests/test_flowcal.py`, `tests/flowcal_browser.cjs`, `docs/flowcal.md`. The only existing files you may
touch: `site/index.html` (one script line), `site/attention.js` (one more button beside "Next 2 days" and "Attention", and the
call that shows it), `site/style.css` (at its end, class names starting `fc-`), `AGENTS.md` (add `flowcal/` to the list of data
jobs). Leave `nextdays/`, `site/nextdays.js`, `site/asiaflows.js`, `site/moves*.js` and `site/app.js` alone: another thread works there
today. Do not mark the PR ready, do not merge, do not push elsewhere.

## 1 · What counts as a currency flow
A dated payment or forced trade in which money probably crosses a border, or a large official payment that changes the supply
of a currency. In: dividends of listed companies with foreign holders (KRW, TWD, JPY, IDR, THB, INR, CNH and HKD, AUD,
EUR, GBP), cash takeovers and stake sales across borders (closing or tender settlement day), IPO and block settlements with
foreign money, equity and bond index changes with an estimated passive flow, government and supranational bond redemptions
and coupons, large bond settlements where foreigners hold a known part, currency option expiries with a published size,
central bank swaps, dollar tenders and intervention settlements, tax days that make companies buy or sell a currency, month
and quarter end hedge adjustments, national pension fund hedge windows. Out: share buyback windows, lock-up ends,
commodity index rolls, bills that only roll over, and any domestic event without a cross-border part. Say what you left out.

## 2 · Each row
Local date and the Singapore date; currency; the event in one plain sentence a reader understands without jargon; who pays
whom; which way the money goes for that currency (buys it, sells it, or not known) and the reason in a few words; the amount in local
currency and dollars; the foreign part in dollars with its basis (stated by the company, exchange ownership data, press estimate, our
estimate, not known); that foreign part as a share of a normal day of trading in the currency (BIS 2025 survey, named, spot plus
forwards, one denominator for all); certain, expected or estimated date; first public date; the source link (company, exchange,
ministry or central bank; press only when nothing primary exists, and then say so); past cases of the same kind and size in that
currency from C29 (count, how often the currency went the way of the flow, typical size against an ordinary day), or "no past
case". Never a level of a price. When the amount or the foreign part is not published print "not published", never zero and never a guess
without the word "estimate".

Settlement matters: a dividend paid on day T to foreigners is usually converted on or after T. If the custom in a market is known
(KRW, TWD), say it with its source; otherwise leave the day of the exchange open.

## 3 · Order and page
Sub-tab "Money due" in Watch, with a switch: next 5 business days, next 4 weeks, all to the end of the data. Default: 5 business
days, New York close as in Next 2 days. Group by day. Inside a day, sort by foreign part against a normal trading day; rows without
a size come after, folded behind one line with their count. A row above 1% of a normal day carries a bar whose length is that
share, on one scale for the whole list, coloured by direction (buys, sells, not known), so that the large days are seen at a glance. Top of the page: at most
three lines naming the largest flows of the window, in full sentences. A tap opens the details: basis, past cases, source. One line at the
foot: what is not covered and the day each source was last read. Plain English, no abbreviations that are not explained, no
em-dashes, no arrows. Works at 390 px and 1280 px, light and dark, without sideways scrolling.

## 4 · It has to stay alive
`flowcal/build.py` runs in GitHub Actions twice a day (choose minutes away from other jobs; pin action versions and package
versions; permissions as in `nextdays.yml`) and publishes `flowcal.json` to a data-only branch `flowcal-data` with Vercel deployments off. No key, no login.
- Automatic sources first: exchange and depository files or open endpoints for dividends and payment dates (Korea's KIND or DART pages
  that need no key, Taiwan's TWSE and TDCC open data, Japan's exchange pages, HKEX, SGX, NSE and BSE, IDX, SET), treasury and debt office
  schedules, index provider notices, central bank operation calendars. Test each from a clean process and say which answered.
- What cannot be read by a program goes into `flowcal/dates.csv` with source, day read and who should look again when. A row whose
  date is more than 3 days past disappears. A hand row not checked for 30 days shows "last checked <day>".
- One failed source must not empty the page: keep the last good rows of that source for at most 7 days, marked with their age, and name the
  source at the foot. If the whole job fails the page says how old the file is. Never show old data as current.
- Forecast rows for companies that pay every year but have not announced: allowed only as "expected, not announced", with last year's
  date and amount, and never with a bar.
- Start from C29's rows but re-read the sources of every row dated 28 December 2026 to 31 January 2027 with a foreign part or an amount above
  $500m. Correct what is wrong and list the corrections. Known anchors to get right, each from a primary source if one exists: SK hynix
  (KRW, 29 December), Hyundai Motor (30 December), TSMC (7 January), US Treasury coupons and settlement of 31 December, Eurosystem dollar
  tender maturing 7 January. For the anchors give the source sentence that carries date and amount in `docs/flowcal.md`.
- Search further, in the local languages, for flows between 28 December and 31 January above $300m with a foreign part that C29 missed:
  Samsung's and Taiwan's year-end dividends, Japanese takeovers, Indian block sales, Chinese and Hong Kong offerings, cross-border closings at year end.
  Say how many searches you made and what stayed open.

## 5 · Checks
Python tests: a source that fails, a source that returns an empty page, a date moved by the publisher, two sources that differ, a holiday, the change of
year, amounts in thousands and millions, duplicate rows of one payment. Browser test with stubbed data at both widths with screenshots. Then run the
real build and compare 15 randomly drawn rows, plus all rows above 1%, with their sources by a second reader that did not write them; report how many were right and every error found.

## Output
The code, `flowcal.json` from a real run as `flowcal/sample/flowcal.json`, four screenshots under `flowcal/sample/`, `docs/flowcal.md` (parts, sources and
how each is read, anchors with their sentences, corrections, known gaps, what a person must do and when), and
`flowcal/completeness.md`: every numbered point above as done, partial or not done, with the reason. In the PR text: the ten largest flows from 28 December to
31 January, with date, currency, amount, foreign part, share of a normal day and source.
