# Laggard scan (14 Dec 2026)

Owner's ask: rates traders compare how far 1Y and 2Y OIS have moved across markets and ask why one (say the UK) has
lagged; in FX, when the dollar rallies broadly and a pair (say USDCNH) lags. Flags, not trades: each one is ARMED and
fires on a momentum turn (close through the 5-day average or the prior 5-day range), as in R85.

## Where it runs

- `drivers_live/laggard.py`, a step of the **Drivers live** GitHub job (dispatched at 06:07 SGT by the desk-jobs
  marker, also after the Asia close). Writes `laggards.json` to the `drivers-data` branch beside `drivers.json`. A failed
  scan keeps the previous file (shown with its build time; the pack calls it STALE after 30 hours).
- DTCC prints are kept in the Actions cache (`laggard-dtcc-*`), never in git. A cold cache rebuilds about 540 report
  days (about 5 minutes on 4 cores).
- Market pack section L prints the rows; rule **R90** (both books) turns LAGGARD rows into R85 ARMED lines and tests
  TRIGGERED ones. Drivers tab: section "Laggards: who has not followed the move".

## Method

- Rates: 1Y and 2Y fixed/float swap or OIS rates from DTCC's CFTC Part 43 cumulative rates reports: new, outright,
  spot-start (effective within 7 days), non-package trades with no spread, tenor within 8 days of 1 or 2 years, the
  day's median after dropping prints more than 25 bp from the raw median. Days with fewer than 3 prints pool the last
  3 report days. 20 markets: USD SOFR, EUR ESTR, GBP SONIA, JPY TONA, CHF SARON, CAD CORRA, AUD BBSW, NZD BKBM, SEK
  STIBOR, NOK NIBOR, SGD SORA, KRW CD, TWD TAIBOR, CNY repo, THB THOR, MYR KLIBOR, INR MIBOR, HKD HIBOR, MXN TIIE ON,
  ZAR ZARONIA.
- FX: 21 USD pairs at 17:00 New York (`drivers_live.build.yahoo`), signed + = USD up. USDCNH before June 2026 is
  USDCNY level-matched (Yahoo has no earlier CNH series there); used for beta and sd only.
- Peers: G10 rates against the other G10; Asia and EM rates against G10 + Asia; each pair against the other 20.
- Vol-adjusted (owner, 15 Dec 2026): every market's move is first divided by its own two-year realised sd at that
  horizon, so a calm market (USDSGD, JPY TONA) is judged against how far it usually moves and high-vol peers (ZAR,
  BRL, MXN) do not dominate the basket. Peer basket = equal-weight mean of the peers' vol-adjusted moves.
- Beta: slope of the market's vol-adjusted weekly (non-overlapping 5-session) changes on the vol-adjusted peer mean,
  two years, clipped 0 to 3 (own sd per basket unit; about the correlation times a ratio near 1).
- Expected = beta × vol-adjusted peer move × own sd (back in bp or %); residual = move − expected; z = the
  vol-adjusted residual ÷ its own two-year sd at that horizon. The "peers" figure printed is the plain peer average,
  for reading only. Base rates below were measured on the earlier raw-move basket (the flag lists overlap: same four
  laggards on 11 Dec data, plus INR MIBOR 2Y 3m).
- LAGGARD: |z| ≥ 1.5, peer move ≥ 1 sd, residual opposite to beta × peer. NEAR: z 1.0 to 1.5 (watch). THIN: a rates
  laggard with under 10 prints in 5 report days (watch, needs a second source). LEADER: ran ahead of peers.
- Trigger (close basis): catch-up up = close above MA5 or above the prior 5-day closing high; down = the mirror.
  TRIGGERED when the latest close crossed MA5 that way or broke the range.

## Checks (14 Dec 2026)

- DTCC medians vs Astra A2's independent build (USD SOFR and 9 Asia markets, Dec 2024 to Nov 2026): level differences
  0.0 bp median, median absolute 0.0 to 0.5 bp; 5-session change differences 0.1 to 1.9 bp (HKD worst).
- GBP SONIA vs the Bank of England OIS spot curve (1Y converted to annual): level median absolute 1.5 bp (1Y) and
  3.4 bp (2Y, zero vs par); change differences 2 to 3 bp. Other G10 rates use the same filter, not independently checked.
- Unit tests: `tests/test_laggard.py`.

## Base rates (in-sample, 14 Dec 2026; what it says honestly)

FX, 20 pairs, 2018-2026 (one flag per pair per horizon window):

| Horizon | n | Residual catch-up next h (sd) | Hit | Raw move in catch-up dir (sd) | MA5-trigger entry, next 10 sessions (sd) | All MA5 triggers |
|---|---|---|---|---|---|---|
| 1w | 512 | +0.13 | 55% | +0.12 | +0.07 (50%) | −0.01 |
| 1m | 220 | +0.04 | 56% | +0.08 | +0.16 (52%) | −0.01 |
| 3m | 82 | −0.01 | 45% | −0.14 | +0.16 (55%) | −0.01 |

t-statistics are at most about 1.9 before allowing for clustering (one dollar move flags several pairs the same day),
so none is reliable. Rates (DTCC, 2025-2026 only, one year after the beta window): 2Y 1w laggards' residuals reverted
strongly (+1.0 sd, 82%, n 39) but this is mostly print noise in a thin daily median reverting, not a tradable catch-up:
entries on the trigger made +0.06 sd over 10 sessions (43%, n 30). 1m rates laggards: n 15, nothing usable.
Earlier desk studies agree: Asia rates residuals vs USTs do not revert (A3, 0/93 cells); Asia FX residuals vs the broad
dollar and CNY do not revert (A4, 0/40).

So: a laggard is a reason to look and to arm, not a reason to raise p. It earns weight only inside an R85 stack, and
only when the peers' move has a reason that applies to the lagging market too (a lag with its own local cause, such as
a central bank priced differently, intervention or a managed currency, is not a catch-up case).

## Freshness (Codex P1, 14 Dec 2026)
Each row carries `obs_date` (its own last real observation) and `overdue_sessions` (weekdays between that date and the
last completed weekday session before the build's UTC date). More than 1 session behind turns any flag into `stale`
(`stale_flag` keeps the old one) and the trigger status into STALE, so a fresh build over a stopped source is never
ARMED. Market pack section L re-checks the same thing on its own clock and lists such rows as "STALE, not ARMED".
