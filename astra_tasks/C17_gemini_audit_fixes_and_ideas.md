TASK C17 (CODEX): FIX THE CONFIRMED BUGS AND BUILD THE TOP 10 IDEAS FROM THE GEMINI CARBON TAB AUDIT (19 DEC 2026).

Runs in Codex cloud, environment "Claudemacrotrades", Persistent mode. Written 19 Dec 2026 by the PM's supervisor (Claude), who
verified each item below against main and will review, Codex-review and merge what you deliver. The PM chose "fixes + top 10 ideas".
Public data only; never type a price, date or result from memory; keep every script. Seed 20261219.

Each item names file:line on main at a3eb415c (lines may have moved a little). Re-read the code and confirm the defect before fixing.
If you find an item is not a real defect, say so with the trace and skip it; do not force a change.

PART A — TIME-CRITICAL (do first, one PR: astra/c17-urgent; must land before 1 Jan 2027)
A1 Seasonality: seasonality/alignment.py TABLES end in 2026 for CNY/HKD/CNH/IDR/INR/TWD and supported() returns start<=year<=end, so
   month-end alignment switches off on 1 Jan 2027. Add 2027 holiday tables from official exchange/central-bank calendars (cite each URL
   in a comment), and make an unsupported year visible on the tab (label), never silent.
A2 Milton Berg: miltonberg/components.py ~line 70 ema = ad.ewm(span=10, adjust=False).mean() carries the Feb-2020 EMA across the NaN
   breadth gap (Mar 2020 - 15 Dec 2026), so ema.rolling(10).min() <= 0.40 can fire a false Zweig thrust now. Restart the EMA after any
   gap (no carry across NaN runs; require 10 fresh sessions). Same check for every other rolling/ewm breadth component.
A3 Milton Berg: miltonberg/build.py ~line 30 requires the WSJ diary stamp hour >= 16, rejecting the 24 Dec 2026 13:00 ET early close.
   Use the NYSE session close for that date (exchange_calendars XNYS).
A4 CFTC: since 14 Dec 2026 the COT is twice weekly (Monday positions released Wed, Wednesday positions Fri; see .github/workflows/cftc.yml
   header). cftc_live/build.py ~line 378 (chg from consecutive rows feeding Flow z) and cftc_live/attention.py ~lines 42 and 66 (_flip,
   net_change) mix 5-day and 2-day legs. Compare like with like (Mon vs prior Mon, Wed vs prior Wed, or scale per business day), keep
   the pre-14-Dec weekly history correct, and label which leg a change refers to.
A5 YTD: site/ytd.js reconcile() (~line 132, after.d >= start) and ytdView() (~line 183). 1 Jan 2027 is a holiday; first 2027 NY close is
   Mon 4 Jan. Make sure carried trades read YTD 0 at the frozen 31 Dec mark (not "unpriced") until a 2027 mark exists. Add a test that
   simulates 1-5 Jan 2027. Do not change the freeze rules themselves.
A6 New-year rollovers: attention/catalyst_inputs.py ~194 ISO week 53 (2027-01-03 is ISO 2026-W53) indexes [week-1] into history arrays
   that may hold 52 weeks; scripts/trendlabels/trendlabels.py treasury() ~406 asks for the new year's Treasury CSV on 1 Jan before it
   exists; countries/fetch_all.py ~394 January UST prior-year splice skipped when the new-year CSV 404s or is empty; altdata/sources/tsa.py
   ~25 adds the just-ended year's archive page on 1 Jan UTC. Make each tolerate the new year (missing current-year file = use prior year,
   week 53 = blank not error). Test each with a frozen clock at 2027-01-01 and 2027-01-04.

PART B — CONFIRMED BUGS (one draft PR per tab group, branches astra/c17-<group>)
B1 technicals/attention.py ~344: publish() overwrites every row's stale_after with _expiry(), which returns the Friday date for any
   non-"D" frame, so 4H rows look fresh until Friday. Keep _h4_expiry for 4H rows.
B2 seasonality/build.py ~196-208: digest hits sorted by abs(median)/scale, so bp rows crowd the top 25. Rank on a unit-free measure
   (median / own dispersion or percentile) and keep the threshold column.
B3 seasonality/core.py ~165-180: weekly windows use s.at_or_before(prev, 4) slack 4, dropping weeks around Wed-Fri closures (LNY,
   Golden Week). Use the exchange calendar's previous session.
B4 analogs/fx.py ~90-120: backup cut to 730 days (~line 93) and the splice runs when (backup.index[0] - native.index[-1]).days > 14; a
   >7-day Dukascopy outage can let 730 days of Yahoo replace 20 years. Splice only the missing tail onto native history; fail closed if
   native is shorter than expected.
B5 countries/mod/fiscal.py ~37: Singapore "monthly_fiscal" parses Total Government Operating Revenue (receipts only). Rename the label on
   the tab to government operating revenue and show YoY (derive LEVEL_TRANSFORMS), or compute a real balance if the same table has
   expenditure. Add field, never silently change existing meaning: note the change in the PR.
B6 countries/mod/fd_auction.py ~68 uses the UTC date; site/countries.js ~329 blanks past values in the issuer's local day, so the morning
   after a JGB/NZGB/Taiwan auction "Next bond auction" goes unavailable. Use the issuer's local date (same zones as auctionZone in
   site/countries.js).
B7 countries/fetch_all.py ~76: 'month' in 'semimonthly' is True, so Mexico biweekly CPI 3m change matches the wrong quincena. Match
   semimonthly on (year, month, first/second half).
B8 countries/mod/asia36survey.py ~64: second rbi_ios block is `if`, not `elif`, and can overwrite BEI with the BAI q/q column. Make it
   elif and apply the same 'Change over previous' column rule. NOTE: other India policy/overnight lines are owned by another thread;
   touch only this survey parser.
B9 countries/derive.py ~214 _sa_mom: prior window is 60-71 months (dd.year >= d.year-5). Use exactly the trailing 60 months.
B10 hybrid/evolving.py ~189 and hybrid/scanner.py ~193,231: zero levels rejected for every series; allow 0 for rate series (JPY rates).
B11 asiaflows/build.py ~208-216 load_previous(): one unretried fetch, any error returns {} "starting fresh" and wipes carried state.
    Retry with backoff and fail closed (do not publish) if the previous file cannot be read.
B12 asiaflows/sources.py ~99: `if not any(v.values())` treats all-0.0 buckets as missing. Test for None only.
B13 drivers_live/build.py ~741-746 Dollar haven test: slope with intercept inside the truncated SPX<0 sample. Add a down-day beta that
    is not biased by truncation (e.g. full-sample regression with a down-day interaction term) beside the current number; label both.
B14 site/positioning.js ~46: only RT_UST10 maps to the SIFMA calendar (XSIF); map RT_UST2/5/30 too.
B15 site/altdata.js ~78-82: Korea 10/20-day customs (kr_exp10, kr_imp10, kr_exp20, kr_imp20) and Taiwan export orders show raw unit
    differences; show % YoY for these value series.
B16 altdata/core.py ~180-188, 213: prior() uses 52 x 7 days per year, drifting ~1.25 days a year in the 10-year week-of-year rank. Use
    the same ISO week (or nearest week end) in each earlier year.
B17 supabase/functions/_shared/parse.ts ~294 ideaDirection(): no sign flip for USD/CCY Yahoo proxies (JPY=X, KRW=X, INR=X, TWD=X,
    IDR=X, SGD=X, CAD=X, CHF=X, CNH=X), so "long JPY" on JPY=X scores the wrong way. Fix with tests
    (npx -y tsx --test supabase/functions/_shared/*.test.ts); call it out in the PR body (needs a dash-ingest deploy by Claude).
Out of scope: India RBI policy/MMO paths (countries/mod/rbi_live.py) — another thread owns them.

PART C — TOP 10 IDEAS (descriptive only; build after A and B; one draft PR per idea or per tab, branches astra/c17-idea-<n>)
C1 Real yield vs breakeven: US 10Y TIPS real yield (FRED DFII10), 10Y breakeven (T10YIE) and USD 5Y swap spread rows on Technicals; the
   same split in the Drivers dollar regime box; real/breakeven curves on History curves where public data exists (US, UK).
C2 Carry-adjusted FX: on the Trend FX barrier/one-touch board (site/trend.js ~886-979) add the carry drift (rate differential from public
   policy/OIS data already on the desk) and a drift-adjusted touch probability beside the zero-drift one. Same carry figure (R per week)
   as a field the Trades cards can show later (site only; no Supabase change in this task).
C3 CNH vs CNY: USDCNH beside capped onshore CNY=X in Drivers and Technicals, the CNH-CNY basis with own-history percentile, and the gap
   to the PBoC daily fixing if a public fixing source reaches the cloud (else UNFINISHED with reason).
C4 Crowded-squeeze flag: on Attention, mark rows where CFTC positioning is extreme (|z| >= 1.8 or pctl >= 90/<= 10) and the 4H/daily
   momentum turn or CTA flip runs against the crowd. Show the inputs; no buy/sell words.
C5 Vol: keep DTCC FX option prints currently discarded (vol/dtcc.py ~148, hybrid/dtcc_tape.py ~53) to publish 25-delta risk reversal and
   butterfly with own-history percentiles where print counts allow (show n); and event-implied move for FOMC/US CPI/BoJ/ECB from the
   1W vs 1M variance difference when an event sits inside 1W.
C6 CFTC: Treasury futures positioning in DV01 / 10y-equivalents instead of contracts (UST2/5/10/ULTRA10/BOND/ULTRA); a futures+options
   combined minus futures-only "options wedge" per category; a notional-weighted aggregate USD position split G10 vs EM.
C7 Regime split on Attention "After similar" (attention/forward.py) and on analog outcomes: calm/mid/stress by VIX and rate-vol tercile
   at the time of each past case, with n per bucket; plus per-analog MAE/MFE (worst and best excursion) in the analog drawer.
C8 Asia flows: Taiwan (TAIFEX) and Korea (KRX) foreign index-futures net positions next to cash equity flows; India NSDL FPI split
   secondary vs primary and debt FAR vs general; HKMA aggregate balance and 1M HIBOR-SOFR beside southbound. Skip any source that refuses
   cloud IPs (UNFINISHED with reason).
C9 Alt data: Korea Customs working-day-adjusted daily-average export YoY plus semiconductor and China/US splits from the same release;
   Japan Customs 10-day/20-day trade if published as machine-readable files.
C10 Health: a cross-tab NY-17:00 close consensus canary in scripts/desk_health.py (same asset's last close and date across Technicals,
   Hybrid, Vol, History, Drivers; flag disagreement) shown on the Health tab.

RULES (as C07)
- Every new number gets a comparison (own-history percentile, z, change vs 1w/1m) and its observation date; staleness visible.
- No raw vendor price series on public data branches (derived stats only). Add fields only; never rename existing published fields.
- If an item belongs in what the five digests read, add a compact dated line to scripts/deskpack/deskpack.py and scripts/bundle/.
- Up to 120 subagents; per group a builder, a tester and a red team (look-ahead, stale bar, wrong sign, wrong unit). Stop after 12 h
  wall clock or when done; commit as you go. Existing suites green before and after (pip holidays==0.111; jsdom for site tests).

DELIVERY
- Draft PRs only. Do NOT mark ready, merge, push to main or data branches, deploy, run SQL, change schedules, or ask for logins/keys.
  This repo is PUBLIC: no positions, book levels, keys or private data.
- Final message: (1) PR table (branch, items by id, tests, lines); (2) per item: fixed / built / partly / skipped with reason (including
  any item you judged not a real defect, with the trace); (3) anything in supabase/ needing deploy; (4) UNFINISHED list.
