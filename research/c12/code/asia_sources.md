# Asia-Pacific scheduled rate decisions

Counts cover **1 Jan 2000 through 16 Dec 2026**, local announcement dates. Each meeting is counted once on the announcement date. All 92 hike dates and sizes in this subset agree with the [D03 ledger](https://github.com/mayank201181/Claudemacrotrades/blob/fec9c1401242a424afb595fbbfead5579ceaf48c/research/d03/code/t1_events.csv).

| Bank | Scheduled | Hikes | Holds | Cuts | No comparable bp |
|---|---:|---:|---:|---:|---:|
| BoJ | 321 | 9 | 191 | 4 | 117 |
| RBA | 288 | 41 | 215 | 32 | 0 |
| RBNZ | 204 | 42 | 129 | 33 | 0 |

[Historical evidence](asia_early.csv) covers 2000–08, including the [excluded dates](asia_exclusions.csv). [Source register](asia_sources.csv) gives 17 Dec 2026 UTC fetch times, URLs and SHA-256 digests. For 2009 onward use the [C03 dated ledger](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/events.csv), including its calendar warm-up years. Derive signed moves by differencing actual settings, starting from the December 2008 [BIS](https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+JP+XM+GB+AU+NZ+CA/all?startPeriod=1998-01-01&endPeriod=2026-12-16&detail=dataonly&format=csv) levels. Intermeeting changes update the baseline before they drop out. No static meeting frequency or inferred missing month enters the panel.

## RBA

- The [cash target table](https://www.rba.gov.au/statistics/cash-rate/) contains holds before monthly statements began. Through 5 Dec 2007 use the table date at **09:30 Sydney**. The [4 Dec minutes](https://www.rba.gov.au/monetary-policy/rba-board-minutes/2007/04122007.html) document the old expected announcement slot and the transition. Before Dec 2007 an unchanged rate typically meant no [media release](https://www.rba.gov.au/monetary-policy/int-rate-decisions/2007/).
- From [Feb 2008](https://www.rba.gov.au/monetary-policy/int-rate-decisions/2008/) use **14:30 Sydney** on the announcement date, one day before the table's effective date in this sample. All 2008 keys and times match the [IRD archive](https://raw.githubusercontent.com/Interest-Rate-Decision/central-bank-interest-rates/de549a3c5aaaf9f5611b1cd0d31aa8a09550f68a/data/decisions.csv), and the remaining dates match C03. Omit 19 Mar 2020, the emergency move.

## RBNZ

- [NZ OCR decision history](https://raw.githubusercontent.com/teosusnjak/OCR-Forecasting-Datasets/735132badce788e25ffba546f2c48833dbf40823/data/policy_rate_history.csv), country NZ and series `ocr_decision`, gives dates including holds. The series starts in Mar 1999 and covers the period through 8 Apr 2026. All pre-2009 levels match BIS on their local dates. The 19 Sep 2001 emergency cut is confirmed in the [Governor's 21 Nov 2001 speech, p. 1](https://www.bis.org/speeches/20011124-monetary-policy-interesting-times.pdf). Exclude it and the 16 Mar 2020 emergency. Two further observations in the OCR file, 23 Mar and 7 Apr 2020, have no scheduled OCR review in either C03 or IRD and are excluded.
- Use D03's **09:00 Auckland** assumption before 2008. IRD gives that clock throughout 2008. C03 supplies 09:00 through 8 Nov 2018 and **14:00** from 13 Feb 2019 for scheduled reviews. Keep 30 Jul 2009, present in the OCR file and C03 but absent in IRD. Prefer the C03 09:00 local clock to IRD's one-hour-later record on 12 Mar 2009.
- Across the stated calendar, 72 announcements fall **before** 17:00 on the previous NY date, 77 exactly at that close and 55 later. Exclude the tied close on both sides, so a tied review spans the prior eligible mark through the following NY close for day 0. Count +1 and +5 from day 0, always from the same pre-event base. See [window rules](../definitions.md). Early assumed times matter at this boundary.

## BoJ

- The [WorldCentralBanks archive](https://raw.githubusercontent.com/gtfintechlab/WorldCentralBanks/70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/bank_of_japan/bank_of_japan_metadata.json) supplies `end_date`, not the date the minutes appeared. Its scheduled dates match C03 in the 2009–Jul 2024 overlap. Use the final meeting time in the minutes as a **Tokyo announcement proxy** through 2008. The first pages for 27 Apr 2007 and 7 Mar 2008 required transcription from images. For 31 Oct 2008 the archive repeats the 14 Oct file. The 13 Jun 2008 minutes, Attachment 2, give the scheduled date. Use IRD's 04:30 UTC calendar stamp there. From 2009 use C03's archived clock. The minute of release can vary without moving a decision across the NY close.
- Omit the emergency accelerations of 18 Sep 2001, 14 Mar 2011 and 16 Mar 2020. In particular, the 28 Jun 2001 minutes scheduled 18–19 Sep and the 18 Sep minutes, section I, document moving the decision to day one. Omit 25 Mar 2003 (ad hoc), 18 and 29 Sep, 14 Oct and 2 Dec 2008, 1 Dec 2009, 10 May and 30 Aug 2010, 30 Nov 2011 and 22 May 2020 (unscheduled). The 30 Nov 2011 meeting appears only in the minutes archive. Keep 5 Feb 2004 and 5 Nov 2010, rescheduled in advance on 20 Jan 2004 and 28 Oct 2010. Dated minutes documenting the changes are in the register.
- BIS gives numeric early settings. The pre-Aug 2000 minutes maintain the zero-rate stance. Use D03's effective-zero base for the 11 Aug 2000 move. The 19 Mar 2001 switch to current-account balances through the 9 Mar 2006 return to interest targeting leaves **78 decisions without a comparable bp move**. From 5 Oct 2010 use the upper limit of the call-rate range. It stayed at 0.10% on that date despite the new 0–0.10% band. Keep **39 monetary-base decisions** from 4 Apr 2013 to 18 Dec 2015 without a bp move. Missing changes cannot generate surprises.
- The 29 Jan 2016 tiering announcement compares marginal remuneration of −0.10% to prior remuneration of +0.10% (minutes, negative-rate framework). The 19 Mar 2024 exit compares the upper rate of +0.10% to −0.10% per D03. These are proxies across instruments. A short-rate hold can coincide with a major change in purchases or yield-curve control.

## Reproduce

From `research/c12`, `python code/calendar_asia.py` replays the extract and the pinned C03 and D03 git objects to `work/asia.csv`. The optional `--check-public` requires `requests` and Poppler's `pdftotext`. It checks the raw hashes and the underlying calendars and re-extracts early meeting clocks except the image transcriptions and the October duplicate. Early Japanese minutes URLs use the metadata directory plus year and `original_document_name`. Files cached as `jpYYYY-MM-DD.txt` can contain PDFs. A revised live file can break a raw hash check without changing the frozen replay.

## Sources wanted

Official release timestamps for pre-2008 New Zealand and Japanese decisions, and contemporaneous evidence on the two unusual 2020 New Zealand dates, would reduce uncertainty. The BoJ and RBNZ websites are outside the download allowlist. RBA's 2000 board-minutes index and the 2008 annual report's `monetary-policy.html` path returned 404. The cash target table, dated minutes and decision archive were available directly.
