# Watch · Past releases

Open a tested name, Past releases or a market in Next 2 days. The name also works in the closed fold.
The sheet starts with all years and the markets in study order. Select a size for all six windows.
Select a date for the private History chart at the two actual closes. A share view never requests bars.

## Reading a row

- Dates and times are Singapore time. A date-only meeting keeps its meeting date and has no hourly result.
- The files hold 100 × the log change for prices; the page shows it as an ordinary percentage, like Movers. Yields use signed basis points. Positive means the quoted market rose.
- Before covers one and five sessions to the last close strictly before release, including a same-day close.
  For yields the close must precede the release by more than five minutes.
- Day 1 runs from that base to the first close at least 20 minutes after release. Two days uses the next
  close against the same base. A first close four or more days late is omitted. Local closures skip a session.
- Hourly windows start at the last bar ending at or before the release and end at the last completed bar
  through four or 24 trading hours. Skip Friday 22:00 to Sunday 22:00 UTC. Yields have daily closes only.
- Size divides the absolute move by the mean of 42 prior absolute moves of the same length, ending by
  the start of the move. Hourly controls use the same UTC minute. Without 42 or a positive mean, size is blank.
- The last column in the detail counts the share at least as large among up to 250 surrounding sessions,
  excluding this release kind. It needs 20 controls. Ties count here. A move exactly 1× is ordinary.
- The lead gives the median absolute day 1 move and median size on comparable dates. Largest ranks by size.
  Directional medians are signed. Up counts strictly positive moves among all observed moves in that group.
  Fewer than eight observations are marked “few cases”. Each window has its own denominator.
- An overlap names other tested releases, including payrolls, between these two day 1 closes. Nearly every date
  has one, so No other big release drops only the dates shared with another clear mover of `study.json` (19 kinds).
  A sparse sample can disappear entirely. These summaries describe past moves.

## Dates and figures

- The archive starts 1 Jan 2010 and runs through 25 Dec 2026 Singapore time. 16,380 issuer dates remain
  after checking the 15,851 supplied dates. Claims and crude stocks retain 260 each, starting 24 Nov and
  22 Dec 2021 respectively. There are 15,136 rows after these limits. Every market shows its own start.
- Sources include Forex Factory, TradingView, FXStreet, the Investing.com archive, public C03, C21, C22,
  C33 and C45 release tables, C14 meetings, and publisher notices. Pins and mappings are in `nextdays/history.py`.
- Surprise is actual less consensus on the same measure and scale. Exact decimal equality means in line.
  Previous can be revised and never supplies a poll. Auctions use bid-to-cover only. Policy changes use
  the last comparable target, including intervening off-cycle decisions in India, Thailand and the Philippines.
- Use monthly US core CPI and PCE, core PPI, retail ex autos, durables ex transport and first GDP. C21
  supplies payrolls in thousands. The December 2025 annual CPI release has no monthly comparison.
  C33 rates convert bp to percent. Chinese trade uses USD, loans CNY. Keep the Ifo rebase and PMI renames
  within their own print and poll. Australian monthly CPI starts Oct 2022. No quarterly trimmed series is spliced in.
- Exclude BoJ monetary-base announcements from rate comparisons. Flag regime changes at the BoJ, SNB,
  BI and BSP. MAS shows band changes. DGBAS workbooks restore Taiwan first prints. The CBC retains eighth points.
- Corrected Empire State to 15 Oct 2019, Taiwan CBC to 15 Dec 2022 and Chinese loans to 14 Dec 2026.
  Removed duplicate BI 8 Jul 2015, BoT 30 May 2023 and claims 24 Dec 2026. Restored missing surveys,
  meetings, governor speeches and Treasury dates. The German flash CPI end-of-day placeholder is replaced
  by the release clock, normally 14:00 Berlin. Two 2010 times are proxies. Missing spans are named on each sheet.
- 208 dates have only a day, including most OPEC meetings. The daily calculation uses the calendar time
  or the stated usual time. No poll is inferred for an unpriced decision or a speech.

## Market sources and limits

- Fed H.10 at 16:30 UTC, using CNY for daily CNH. The unpublished tail uses the actual 17:00 UTC Yahoo
  hourly bar. ECB references at 12:42 UTC supply IDR and PHP. Crosses require both legs. No Yahoo daily FX.
- Yahoo indices and fronts use the exchange date and the UTC clocks in `long.py`. Russell uses cash.
  Manila and Bangkok use the last hourly observation from Mar 2024 and Dec 2023. Hourly starts vary
  from late 2023 to Aug 2024. Two cleaning passes remove isolated bad bars. Reversals can flag “Check print”.
- Gold, copper, WTI and Brent omit the contract-switch step using `seasonality/moves_rolls.py`. A move
  consisting solely of that step is blank. The private chart still shows quoted prices.
- Treasury, ECB AAA, BoE nominal spot, Japan MoF, RBA F2, BoC, Riksbank, BoK and MAS supply yields.
  The last four use pinned public archives for the backfill. Australian 10Y and 2Y start May and Sep 2013.
  BoE and RBA releases can lag by a week. SG 2Y covers the last MAS event through 2 Dec 2026.

## Publication and checks

- `python -m nextdays.history --out out` follows the calendar build. It reads one snapshot of `nextdays-data`,
  validates each file, preserves completed rows and adds day 1 followed by day 2. A pending close gets up
  to 28 days. A failed carry visibly falls back to the committed history. A timeout retains the prior edition.
- Only event changes, ratios, shares, dates and published statistics leave the job. Breaks at quiet sessions
  prevent a continuous public path across files. The aggregate cap is 5 MB and the individual cap is 100 KB.
- `events_history/<KIND>.json` has market metadata, gzip row headers, a 34-byte columnar record per
  release and market, and all/clean summaries (clean means no other tested release at all). `unpack` decodes scaled moves, sizes, shares, flags and dates.
  Dense files use base85 for the compressed columns. Day 1 keeps 0.001% or 0.01 bp and 0.001× precision.
- `--freeze` rebuilds the committed archive. `--check-study` compares both clipped study ratios on the
  original and checked dates. The page uses the actual minute and uncapped sizes. The study’s tier is
  more stable than the ordering of the named markets.
