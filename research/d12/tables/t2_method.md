# Japan · Dates, clocks and coverage

## Which budget?

- The [MoF budget page](https://www.mof.go.jp/policy/budget/budger_workflow/budget/fy2027/index.html) records Cabinet approval on 25 Dec 2026 (政府案閣議決定). [The full calendar](t2_calendar.csv) gives one initial plan for every FY from 2006 to 2027. December 2012 and December 2014 had no such initial plan. The releases came on 29 Jan 2013 and 14 Jan 2015. They appear separately as Deferred in the [event ledger](t2_events.csv). The January leg starting at the preceding year-end cannot be a reaction to those releases.
- The [MoF archive](https://www.mof.go.jp/jgbs/issuance_plan/history.htm) dates the full initial plan for the earlier years. [D10](https://github.com/mayank201181/Claudemacrotrades/blob/b02281d02cef6b4d55212afa5a958dc34f024bd7/research/d10/code/t08_announcements.csv) and the cited debt reports corroborate 2019–25 separately. The [2021 report](https://www.mof.go.jp/english/policy/jgbs/publication/debt_management_report/2021/esaimu2021-1-2.pdf) explicitly ties publication to Cabinet approval. A [dated Reuters headline](t2_calendar.csv) confirms 22 Dec 2017. The remaining 11 December observations through 2018 and both deferred dates are proxies. In December 2005–07 the by-maturity calendar appeared on 20 Dec, before the 24 Dec full plan, so the issuance mix was already public.
- [FY2027 detail](t2_fy27.csv) uses the [financing table](https://www.mof.go.jp/english/policy/jgbs/debt_management/plan/issuanceplan261225.pdf) and [by-issue table](https://www.mof.go.jp/english/policy/jgbs/debt_management/plan/calendar261225.pdf), both 25 Dec 2026. Unit is ¥tn. Calendar base is scheduled auctions over April–March. Relative to **initial** FY2026, 2y falls 2.4 and liquidity enhancement falls 1.8. Bills rise 4.0 and climate bonds rise 0.2. The total stays 168.5, up 1.9 versus FY2026 second supplementary. Household sales, non-price auction II and inter-year adjustments bridge scheduled to gross. No full-gross maturity allocation was supplied. Differences use displayed values, which can round.
- The [MoF history](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv) and [current curve](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv) are constant maturities at 15:00 Tokyo. [MoF posts at 09:30 the next business day](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm). Every Tokyo session from 6 Jan 2003 through 24 Dec 2026 matches the Japan holiday calendar excluding 31 Dec and 2–3 Jan. [22–25 Dec audit](t2_marks.csv) shows 2y, 10y and 30y yields and 30y less 10y in percentage points. The 25 Dec close was unavailable. All changes below use bp.

## Windows and split denominators

- Last Tokyo close strictly before the event → first close on or after its date (D0), then the next (+1) and following (+2) sessions, each measured from that same pre-close. Date-only events can include hours before an announcement. [The summary](t2_summary.csv) compares December plan windows with all December D0 dates in 2005–25 whose full windows stay in-year. Positive means yield up or curve steeper. Ties remain in the denominator. Each horizon has its own n.
- The 27 Dec 2024 plan is the only +2 crossing. From 26 to 30 Dec, 10y / 30y / slope changed **+0.8 / +2.1 / +1.3**. From 30 Dec to 6 Jan, **+3.4 / +2.2 / −1.2**. The former is pre_to_YE, the latter YE_to_D2, with its own comparison to all first January closes. No combined +2 enters the December table. [Deferred pre-event lookbacks](t2_turn.csv) show each side of their year turns.
- Background only, **not caused by the event**. Pre → last close by 31 Dec, compared with every 2–8-session window ending at year-end for all 21 years. These 147 comparisons overlap. Last close by 31 Dec → last by 15 Jan and separately → last by 31 Jan, compared with all 21 turns including both deferred years. Each December release uses the pre-budget state for both legs. Projected 2026 dates are 24 Dec pre, 25/28/29 Dec for D0/+1/+2, 30 Dec year-end and 15/29 Jan 2027 for the January cutoffs.
- [State splits](t2_splits.csv) use [C12](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/definitions.md) through each pre-close. The asset's 5/21-session yield or spread changes, 50/200-session mean flags, domestic 2y changes over 5/21 closes, and 20-session daily bp volatility divided by its previous 252-value median enter separately. Each row includes all events of that family on the same horizon. No leveraged-funds JGB contract appears in the CFTC financial futures files. [Five nearest](t2_nearest.csv) use equal-weight standardized block distances to the **24 Dec 2026** pre-close, separately by asset. No outcome affects distance. The [source log](t2_sources.csv) records URLs, UTC fetch times and hashes.

## The two 25 Dec 2026 clocks

[Two public dispatches](t2_current.csv) give distinct Tokyo clocks. The [Sina archive via Perps-news](https://github.com/asqw77918/Perps-news/blob/a378f32e7d7c94fbdfcbeca076e279ada6b26641/data/news.json) records the Cabinet approval at 09:18:35 JST and the BoJ’s Q1 reduction as planned at 17:01:11 JST. These bound public reporting, not the exact timing of the official releases. Against the MoF 15:00 fixing, budget pre is 24 Dec, with D0, +1 and +2 on 25, 28 and 29 Dec. For the reported BoJ cut the analogous provisional dates are 25 → 28, 29 and 30 Dec. The 25 Dec mark needed to start the latter path is missing. The news item gives no amount. The [public receipt](../code/t1_sources.csv) is keyed `q4`.

## BoJ purchase path

[BoJ Board member Junko Koeda, 15 Oct 2026, chart 19](https://www.bis.org/speeches/20261020-economic-activity-prices-and-monetary-policy-japan.pdf) reproduces the June 2026 plan. The [monthly amounts](t2_boj_path.csv) are approximate targets, including ¥2.1tn per month in Jan–Mar 2027. The stated ¥2tn per month starts in April. Implementation can change.

The [dated evidence](t2_boj_audit.csv) does not support a complete set of quarterly operations schedule cuts. The lower minimum reported on 31 Mar 2023 coincided with a higher maximum. Counting that as a fall in the monthly total would be misleading. The following are the **policy decision dates** for the path, distinct from later schedule publications. Rates changed on two of the three dates. Each cell is a single prior Tokyo close → D0 / +1 / +2 path in bp, with actual dates and pre-state in the [ledger](t2_events.csv). See [summary](t2_summary.csv) for corresponding all-session comparisons since 2016.

| Decision | 10y | 30y | 30y − 10y |
|---|---:|---:|---:|
| 31 Jul 2024 · plan and hike | +5.8 / +3.4 / −3.8 | +4.5 / +2.1 / −3.3 | −1.3 / −1.3 / +0.5 |
| 17 Jun 2025 · slower reductions | +2.1 / +0.2 / −3.8 | +2.4 / +2.0 / +0.9 | +0.3 / +1.8 / +4.7 |
| 16 Jun 2026 · path maintained through Q1, hike | +6.6 / +2.4 / +3.9 | +2.2 / −1.6 / +1.2 | −4.4 / −4.0 / −2.7 |

## Sources wanted

- Bank of Japan quarterly schedules of outright purchases of Japanese government bonds, 2016–Q1 2027, including publication clocks and planned amounts by maturity. The BoJ host is outside the allowlist.
- Cabinet records for the 13 unconfirmed dates through 2018. The [MoF historical budget links](https://www.mof.go.jp/policy/budget/budger_workflow/budget/index.html) point to the National Diet Library archive outside the allowlist.
- MoF 25 Dec 2026 constant-maturity curve when released. The current table ends 24 Dec.

Rebuild from research/d12 after sourcing code/env.sh with `python code/t2.py`. The loader uses [MoF tables](../code/t2_inputs.py), the public headline metadata archive and the D10 and C12 references above.
