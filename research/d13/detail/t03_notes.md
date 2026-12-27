# Official support for Chinese shares

## What the latest reports say

- On 24 Dec 2026 at 18:00:12 Beijing, the archive recorded Pan and Wu discussing the role of Central Huijin and the two existing equity tools. No incremental allocation appeared in the headline. The CSI 300 had risen 0.80% over the 21 sessions to the 24 Dec close. It fell 0.68% to 25 Dec. USDCNH fell 0.42% from 23 to 24 Dec at 17:00 New York. Both are close-to-close moves, with other news in each window.
- The [release ledger](../data/t03_sources.csv) ends with reports at 18:14:50 and 19:30:00 Beijing on 25 Dec. The latter may repeat the 24 Dec meeting. The [venue map](../data/t03_map.csv) gives every report’s first eligible session. [Seven report and market combinations](../data/t03_pending.csv) await D0 marks. Shanghai's 25 Dec move precedes the two Friday evening reports.
- [Current state](../data/t03_target.csv) shows the 21-session move to the latest available close was +0.06% in the CSI 300 on 25 Dec and +4.93% in HSCEI on 24 Dec. Both were below their own 50- and 200-session means. These levels of the conditioning variables can change before the next statement.

## Scope and classification

The [113 archived reports](../data/t03_sources.csv) cover 2015 through 25 Dec 2026 unevenly. There are 12 in 2015, one each in 2016 and 2018, four in 2020, three in 2022, five in 2023, 36 in 2024, 22 in 2025 and 29 in 2026. Missing years reflect archive coverage. A repeat of an existing commitment can be a distinct statement. The ledger includes the PBoC, CSRC and Huijin plus related government decisions, public financing and other regulatory actions explicitly supporting shares.

| Class | Reports | What qualified |
|---|---:|---|
| words | 49 | General assurances or encouragement |
| formal | 25 | Praising or establishing a standing stabilisation mechanism, including conditional support without a reported draw |
| rules | 16 | Regulatory, tax, lending or participation measures |
| tools | 13 | New facility, terms, quota consolidation or tender |
| credit | 4 | Reported execution of financing or collateral swaps. The lending can precede any equity purchase |
| cash | 3 | Disclosed Huijin ETF intervention, including the February 2024 enlargement of its scope |
| disclosure | 3 | Retrospective changes in holdings, with trade dates unknown |

Use one observation per venue session. Where several reports map to D0, the order is cash, credit, tools, rules, formal, words, disclosure. [Paths](../data/t03_paths.csv) retain all IDs and groups even when another action takes priority. There are 87 CSI dates, 87 HSCEI dates and 86 USDCNH dates. The explicit Huijin cut requires a role endorsement on a formal date. It excludes the 6 Feb 2024 CSRC endorsement alongside ETF intervention, and the 7 May 2025 endorsement alongside changes to existing quotas. The [mixed-tools sensitivity](../data/t03_matched.csv) adds the latter. Institutional backing first appears as a separate CSI group in 2024. Broad calls to improve market stability can differ economically from a named, funded buyer.

## What changes the counts

All figures here measure the CSI 300 from the last close before the report to two sessions after D0, the first eligible close. A rise requires a strictly positive cumulative return. The all-session comparison is 1,504/2,910 from 2015 through 25 Dec 2026. THIN chances use the corresponding ordinary fraction and an independent binomial tail in the observed direction. They are illustrative. Clustered speeches and overlapping returns violate independence.

- **Explicit Huijin endorsement only.** THIN 3/5 rises versus 1,504/2,910, chance 53.2%. D0 dates were 8 Apr 2025, 5 Nov, 27 Nov, 14 Dec and 15 Dec 2026. All had a flat or down prior month, with a matched base of 727/1,420. The next explicit endorsement, D0 on 25 Dec, still lacks +2.
- **Broader backing.** In the [recent-period check](../data/t03_recent.csv), there were 6/18 rises versus 360/721 ordinary paths since 2024. Keeping the first statement and skipping the next two CSI sessions gives 4/14 against those same 360/721. Restricting both groups to 2026 gives 4/13 versus 97/236 before spacing. Under the alternative report clock there were 7/18 since 2015 versus 1,504/2,910.
- **Prior month positive.** THIN 0/4 rises versus 777/1,490, chance 5.2%. D0 dates were 22 Jul 2024, 11 Mar 2025, 13 Mar and 21 Dec 2026. The timing alternative gives THIN 1/3 versus 777/1,490, chance 46.8% on 22 Jul 2024, 12 Mar 2025 and 21 Dec 2026. D0 shifts change which dates have a positive prior month.
- **ETF intervention.** THIN 1/3 rises versus 1,504/2,910, chance 47.5% on 23 Oct 2023, 6 Feb 2024 and 7 Apr 2025. Dating these notices a day later gives THIN 3/3 versus 1,504/2,910, chance 13.8% on 24 Oct 2023, 7 Feb 2024 and 8 Apr 2025. The clock can put the sell-off that triggered the intervention inside the response window. The archive establishes public disclosure dates only.
- **Deployed loans or collateral swaps.** THIN 3/3 rises versus 1,504/2,910, chance 13.8% on 8 Jul 2015, 21 Oct 2024 and 3 Nov 2026. The first two PBoC share tools were announced amid broader stimulus. A positive market move cannot isolate the funding channel.

## Sources and clocks

Each source URL points to an archive checked for the dated text anchor. The attribution field preserves the original publisher’s link or identifier when available. It does not indicate direct access to those sites. Run `python code/t03_receipts.py` to verify the anchors and clock fields. The 50 timed reports have archive stamps. The other 63 are date-only.

- [CCTV](https://github.com/china-data/xwlb/tree/d57595ffd2d0ebe12912d8e157baff61424cf9d8) evening news uses the numbered segment in each dated JSON file. These are often recaps. T20241022.11 explicitly dates bank announcements to the previous day, which is recorded without a time.
- [Reuters headline archive](https://github.com/mike0sv/Reuters-full-data-set/tree/f364f74ff3ac1652f16ac9127405684d000230b7) uses the date suffix of the wire identifier. The archive file can be dated a day later. R identifies the file and one-based ASCII record. The verifier searches the raw bytes without deserialising the files.
- [ETF announcement list](https://github.com/zoeyzhu97/etf-monitor/blob/b98daec7aa91ef62fe65b45be7ad7a878d8d9fdd/report.html) provides dated summaries and Huijin links for the October 2023 and February 2024 interventions. The April 2025 intervention also has a China News Service headline.
- [Press and agency archive](https://github.com/qweeqw231/macro-news/tree/4a14431301aa3333d53ce1e81d0ba8ad97609578) contains PBoC, China News Service, Eastmoney, Wallstreetcn and Sina headlines. H and A identify zero-based records in the history and archive files. Retrospective agency and news-service records use the publication day only. Imputed noon times are ignored. Timestamped financial news uses Beijing time. The November 2026 report on Huijin’s mandate is dated to the 5 Nov publication despite a 3 Nov delivery date.

D0 uses the first eligible venue close on or after the report. A report at or after 15:00 Shanghai or 16:00 Hong Kong moves to the next session there. The Hong Kong close is taken as noon on 24 and 31 December. The New York 17:00 mark follows Beijing's same-date releases. The [alternate timing paths](../data/t03_timing_paths.csv) and [counts](../data/t03_timing_stats.csv) bring CCTV back to its calendar day and delay untimed reports by one calendar day for the two share indices. Both clocks can miss earlier public reporting.

[Source dates and 22–25 Dec checks](../data/t03_marks.csv) cover the CSI 300 through 25 Dec 2026 and HSCEI, USDCNH and US 2y through 24 Dec. The CSI series uses overlapping dated histories, HSCEI uses Yahoo Hong Kong dates, and USDCNH uses OANDA 17:00 New York openings labelled by the following day's completed close through September 2026. From 1 Oct it uses Yahoo’s hourly bar starting 16:00 New York. No Yahoo daily FX labels enter. An explicit missing mark voids any path crossing it. [Year-turn legs](../data/t03_turns.csv) split each primary crossing at the final venue close on or before 31 December, including zero first legs when the start is already that mark.

The [prior-month tables](t03_tables.md) use 21 index sessions ending on or before each asset's pre-event close date and compare the same sign on ordinary dates. [Other state splits](../data/t03_stats.csv) use the full ordinary-date base. Shared controls use 5- and 21-session returns and US 2y changes, positions relative to 50- and 200-session means, and 20-session realised volatility against its prior 252-session median. Use the latest available earlier US curve for Asian closes. No directly matching leveraged-fund TFF series was identified. [Five nearest paths per asset](../data/t03_nearest.csv) use the shared C12 distance with at least three observed state blocks and require known outcomes through +2.

Rebuild from the D13 directory with `python code/t03_study.py`, then `python code/t03_display.py`. The hand-classified source ledger is the input.

## Sources wanted

Complete dated Huijin, CSRC and PBoC archives, exchange and bank filings, execution or first-release times and quantities, especially early ETF and bank interventions and the 2023 bank purchases. Direct publisher pages and the complete official histories were unavailable within the permitted sources. The 31 Dec 2024 second swap tender appears in the ledger. Its later execution date could not be verified. Anonymous ETF flows and holdings snapshots alone cannot identify a Huijin purchase day.
