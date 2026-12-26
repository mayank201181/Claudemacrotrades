# What a trader could have had on the calendar

**Watch the holes in Asian CPI and the BoJ.** Most advance national CPI calendars start in 2023–26. BoJ coverage is strongest from July 2006 through 2015 and intermittent thereafter. The Bank of England and US refunding auctions reach January and February 2000, respectively. Neither the date count nor the apparent sample length tells you how many appointments cleared three prior sessions at a particular venue.

The [advance calendar](schedule.csv) holds 4,339 publication spells including 73 withdrawals, 36 dates beyond the study cutoff and some notices with too little lead time. There are 2,767 documented announcements and 1,572 rule-based dates. The [historical comparison](schedule_archive.csv) has 9,697 event dates with blank notice fields. It is a separate retrospective benchmark. Historical releases and policy actions never supply missing announcement dates, resolve a conflict in the advance calendar or determine whether a rule survives.

## How to read the files

- The study cutoff is **24 December 2026**. Only dates public by then enter the forward list through January 2027. The live calendar includes Korean CPI at 08:00 Seoul and natural gas storage at 10:30 New York on 31 December. Germany, Switzerland and Thailand have CPI notices for 5 January. They enter only those markets' windows that reach that date. No January OPEC date was established by the cutoff.
- `known` is the date of a published notice, repository snapshot or dated operating convention. Treat the entire publication day as unavailable. A timestamped Git capture waits until after the later of its UTC and issuer-local dates. For republished historical documents use their printed issue, embargo or minutes publication date. The version date is often later than the earliest time a trader could have had the information.
- `retired` is the first excluded issuer day. Earlier forecasts retain the original notice. A withdrawn event can reappear with a new publication date. The planned 4 October 2013 payrolls date stays in the advance file. The delayed 22 October print is in the historical file. The Fed's 18 March 2020 appointment retires on 16 March. The [9 September 2022 BBC report](https://github.com/heresanurag/resonantBERT-mycopy-/blob/4893462f033c8057a4ac8d057440a5726b11040e/bbc_articles/articles/bbc_2022_12314.yaml) moves the BoE decision from 15 to 22 September.
- `verified` means a dated forward listing, including tentative vendor dates, press reports and transcriptions that identify an earlier publication. It does not certify the final event day, exact hour or an uninterrupted chain of amendments. `rule` means a date inferred from an established timetable. An effective close has no universal hour. MSCI uses the date directly on the local exchange. Its 12:00 UTC field is a placeholder.
- [Sessions](code/sessions.py) admits each non-MSCI event at the first planned tradable close strictly after the scheduled time, excluding exact ties. Eligibility also requires availability at the close three sessions before that event and a live notice at the forecast close. Each horizon is a yes/no flag even if several meetings land in it.
- [Coverage](schedule_coverage.csv) is in **event days**, inclusive. A dated positive can stand alone. A zero requires support across the full forecast window. `continuous` is continuous coverage of the specified source or rule, including short windows around isolated dated notices. Silence means no qualifying entry in those sources. It cannot establish the absence of other releases. Missing stretches stay missing. The archive uses the first and last dates of each retrospective series and can also contain gaps.
- Monitoring uses the [C14 issuer windows](../c14/calendar.md) for decisions, whole rule periods where the calendar exists, and the dated interval after a preceding release through its named successor. For isolated captures the builder caps support at 14 days before local listings, seven for gas and normally 31 for OPEC. Other caps follow the named source's forecast period in [the code](code/schedule_extra.py). These clips can overweight days near events. OPEC has wide gaps, especially in 2011–16. The upper bound of any table row below is not evidence of full coverage.

## Source map and clock choices

The [receipt ledger](schedule_sources.csv) identifies each public file, URL, retrieval time and SHA-256. A row's source prefix is its receipt key. A numeric suffix ordinarily names the CSV row counting the header, or a one-based JSON event. Brazil's date index uses the meeting number. WorldCentralBanks metadata uses year and zero-based index. C14 suffixes use [its own source map](../c14/calendar.md). The [ECB rule table](ecb_rule.csv) carries the other five pins. No price, view on a policy decision or actual economic value enters the advance list.

| Family | Evidence and treatment |
| --- | --- |
| US CPI and payrolls | 496 archived BLS releases from 2006, plus four October Employment Situation reports from 2002–05. Check the embargo header and extract the **next** named release, weekday and 08:30 New York time. The 24 October 2025 CPI issue has no usable next-release sentence. Supplement with [C14 US notices](../c14/calendar_data.md). Early coverage is intermittent until 2006. Funding lapses can leave stale promises or omitted dates. |
| Fed | [C14 dated Fed calendars and corrections](../c14/calendar_issuers.py), typically 14:15 New York before March 2013, 12:30 for the 2011–12 press meetings and [14:00 thereafter](https://www.federalreserve.gov/newsevents/pressreleases/monetary20130313a.htm). The first two study years lack dated advance proof. |
| BoE | 61 original WorldCentralBanks PDFs beginning with the December 1999 cover. Read the next meeting's last day and the cover publication date. Continue with [C14's UK minutes](../c14/calendar_boe.md), including its transition to same-day minutes, and dated calendar snapshots. Noon London. |
| ECB | Earlier specific appointments in prior press conferences. Five [QuantLib vintages](code/early_ecb.py) from 2009, 2011, 2014, 2015 and 2017 named future reserve maintenance starts. Take the preceding Thursday, rolling an official Hesse holiday back to the prior business day. Of 77 rule dates, 75 coincide with an archived decision. Keep both misses. From August 2022 use 45 contemporaneous [ECB calendar captures](https://github.com/luispfonseca/ecb-govc-calendar), including the February 2024 date moved to January. Frankfurt 13:45, then 14:15 from July 2022. |
| BoJ and RBA | [BoJ forward schedules](../c14/calendar_boj.md) and dated captures, with noon Tokyo as a proxy for a variable release. [RBA prior notices](../c14/calendar_issuers.py) and the first Tuesday board rule, February–December, through 2023. Use the Wednesday 09:30 announcement slot before February 2008, then 14:30 Sydney on decision day. Earlier no-change meetings need not have produced a statement. |
| China | August 2019 PBoC announcement 15, next statutory working day from the 20th, including mainland make-up weekends. Apply the rule from 17 August 2019 or the preceding year-end, whichever is later, capped at the cutoff. The fixing starts at 09:30 Shanghai. The January 2022 and July 2024 clock changes enter as 09:15 and 09:00 from the following month to avoid anticipating same-week changes. |
| Other central banks | [C14](../c14/calendar.md) includes BoC and [RBI notices](../c14/calendar_rbi.md). Brazil uses [Copom minutes](https://github.com/ajdavidl/corpus-atas-copom/tree/663ad0c2d38dd288f3c36b28788ebd20d339e767) 42–199 with publication dates and explicit references to the next decision. Where the first day is for presentations, use the stated following day. Philippine [Monetary Board highlights](https://github.com/gtfintechlab/WorldCentralBanks/tree/70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/central_bank_of_the_philippines) give the next meeting. Allow the four-week publication lag described in [Governor Tetangco's 8 July 2007 speech](https://github.com/sophia-jihye/Speech_Transcripts_of_Central_Bankers/blob/417ac9d9ce167780573d555508642dc9d8fc8a02/scraped_data/txt/r070716c.txt). Treat that lag as a rule. For 31 Swiss dates a [transcription](https://github.com/paulshorey/trading/tree/b168262331560160fd5a97065c9c9812f7a3c0a2/lib/strategy-core/src/strategy_core/reference/event_dates) names a preceding timestamped SNB schedule and clock. No Hong Kong policy-meeting proxy. |
| Local CPI and recent calendars | [C14](../c14/calendar.json), 819 additional captures selected by feed format from the C03 public manifest, issuer listings in the public Countries files, TradingView and Myfxbook calendar snapshots. Reject filled-in reports in prospective feeds. Exact national CPI titles, Australian monthly and quarterly readings, Swedish CPIF and CPI, euro-area flash HICP and German preliminary CPI. Exclude Tokyo CPI and identifiable finals of German and euro-area estimates. A new vendor listing may retire an older one, with earlier information preserved. Default local clocks in [schedule_core.py](code/schedule_core.py) approximate missing times. Timezone noise, rescheduled meetings and provisional releases can shift an event across a close. |
| OPEC | Ministerial, JMMC and OPEC+ voluntary producer meetings. 22 [EIA outlooks](https://www.eia.gov/outlooks/steo/outlook.php) give specific future dates from 1999. Add dated wire reports, calendar captures, and prior OPEC statements cited explicitly in the event-date transcriptions. Keep the original appointment where the later date differs. Use noon Vienna as a meeting-day proxy. Weekend meetings usually map to the same following trading day. |
| EIA gas | [9 May 2002 issue](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2002/05_09/) specifies Thursdays except certain federal-holiday weeks. Use ordinary 10:30 New York slots, excluding weeks with federal holidays and the 9 January 2025 closure unless separately listed. Preserve the day convention during the [temporary clock delay in 2008](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2008/12_18/). Dated overrides include 13 and 25 November 2026. The September schedule still named 24 December. The late notice records 23 December at noon. Do not promote that moved date to the three-session calendar. |
| MSCI | 76 [Geneva review notices](https://github.com/wndnjs681-ctrl/wndnjs681/tree/313af10e6090fc98bdecd66d7c242f2dbe43ab83/output/msci/reviews), February 2008 through November 2026. Use the announced effective **close**, excluding price cutoff and publication dates. Standard global quarterly cycle including the semiannual reviews. |
| Treasury | 108 [Treasury refunding statements](https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/quarterly-refunding-archives/official-remarks-on-quarterly-refunding-by-calendar-year). February, May, August and November operations only. Earlier notices list securities and dates in order. November 2001's HTML lacks the term list. Infer the second date for the 10y from the two-note order and the [advisory report](https://home.treasury.gov/system/files/221/rpt-2001-q4.pdf), flagged as a rule. No 30y auction from November 2001 until the semiannual restart in February 2006. Use 13:00 New York. |

## Support before venue filtering

Columns count publication versions by scheduled day. The last period includes any January 2027 forecasts in the file. Withdrawals are a subset. The archive column covers historical event dates only, including overlaps. An em dash means that the date-defined flow has no separate hindsight comparison.

| Event | Issuer | First | Last | 2000–18 | 2019 onward | Withdrawn | Archive |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| auction10 | US | 2000-02-09 | 2026-11-10 | 76 | 32 | 0 | — |
| auction30 | US | 2000-02-10 | 2026-11-12 | 57 | 32 | 0 | — |
| boe | GB | 2000-01-13 | 2026-12-17 | 219 | 65 | 1 | 282 |
| boj | JP | 2006-07-14 | 2027-01-22 | 135 | 19 | 4 | 322 |
| ecb | EU | 2001-01-04 | 2026-12-17 | 81 | 36 | 1 | 299 |
| eia_gas | US | 2002-05-16 | 2027-01-28 | 701 | 359 | 1 | 1042 |
| fed | US | 2002-01-30 | 2027-01-27 | 146 | 65 | 11 | 215 |
| lpr | CN | 2019-08-20 | 2027-01-20 | 0 | 90 | 0 | 89 |
| msci | XX | 2008-02-29 | 2026-11-30 | 44 | 32 | 0 | — |
| opec | XX | 2000-03-27 | 2026-11-29 | 22 | 54 | 4 | 172 |
| payrolls | US | 2002-11-01 | 2027-01-08 | 158 | 101 | 1 | 255 |
| rba | AU | 2000-02-02 | 2026-12-08 | 209 | 79 | 0 | 288 |
| us_cpi | US | 2006-02-22 | 2027-01-13 | 154 | 103 | 6 | 251 |
| local_cb | BR | 2000-01-19 | 2027-01-27 | 157 | 13 | 0 | 237 |
| local_cb | CA | 2001-01-23 | 2027-01-27 | 144 | 65 | 0 | 211 |
| local_cb | CH | 2010-06-17 | 2026-12-10 | 22 | 21 | 0 | 105 |
| local_cb | ID | 2012-01-12 | 2027-01-20 | 9 | 19 | 0 | 182 |
| local_cb | IN | 2007-07-31 | 2026-12-04 | 71 | 42 | 2 | 127 |
| local_cb | KR | 2014-10-15 | 2027-01-14 | 1 | 13 | 0 | 153 |
| local_cb | MX | 2025-02-06 | 2026-12-17 | 0 | 11 | 0 | 102 |
| local_cb | MY | 2015-09-11 | 2027-01-21 | 1 | 5 | 0 | 138 |
| local_cb | NO | 2020-11-05 | 2026-12-17 | 0 | 8 | 0 | 212 |
| local_cb | NZ | 2023-05-24 | 2026-12-09 | 0 | 20 | 1 | 205 |
| local_cb | PH | 2008-08-26 | 2026-12-17 | 84 | 42 | 0 | 230 |
| local_cb | SE | 2026-01-29 | 2026-06-17 | 0 | 4 | 0 | 178 |
| local_cb | SG | 2025-07-30 | 2025-07-30 | 0 | 1 | 0 | 57 |
| local_cb | TH | 2026-02-25 | 2026-12-23 | 0 | 4 | 0 | 206 |
| local_cb | TW | 2026-03-19 | 2026-12-17 | 0 | 3 | 0 | 50 |
| local_cb | ZA | 2025-01-30 | 2027-01-28 | 0 | 9 | 0 | 63 |
| local_cpi | AU | 2023-03-01 | 2027-01-27 | 0 | 41 | 5 | 105 |
| local_cpi | BR | 2025-02-07 | 2027-01-11 | 0 | 13 | 0 | 142 |
| local_cpi | CA | 2023-03-21 | 2027-01-18 | 0 | 38 | 4 | 240 |
| local_cpi | CH | 2023-05-05 | 2027-01-05 | 0 | 39 | 4 | 240 |
| local_cpi | CN | 2023-05-09 | 2027-01-09 | 0 | 41 | 8 | 240 |
| local_cpi | DE | 2023-03-30 | 2027-01-05 | 0 | 32 | 0 | 238 |
| local_cpi | EU | 2009-01-30 | 2027-01-06 | 15 | 37 | 1 | 217 |
| local_cpi | GB | 2023-03-22 | 2027-01-20 | 0 | 35 | 0 | 240 |
| local_cpi | HK | 2026-01-22 | 2026-07-21 | 0 | 7 | 0 | 140 |
| local_cpi | ID | 2025-02-03 | 2026-10-01 | 0 | 14 | 0 | 180 |
| local_cpi | IN | 2025-01-13 | 2027-01-12 | 0 | 16 | 0 | 178 |
| local_cpi | JP | 2023-03-24 | 2027-01-22 | 0 | 38 | 3 | 216 |
| local_cpi | KR | 2025-02-05 | 2026-12-31 | 0 | 16 | 0 | 192 |
| local_cpi | MX | 2025-01-09 | 2026-07-09 | 0 | 12 | 0 | 142 |
| local_cpi | MY | 2026-01-20 | 2027-01-19 | 0 | 8 | 0 | 145 |
| local_cpi | NO | 2026-02-10 | 2026-07-10 | 0 | 5 | 0 | 143 |
| local_cpi | NZ | 2023-07-20 | 2027-01-27 | 0 | 22 | 11 | 72 |
| local_cpi | PH | 2012-10-05 | 2026-12-04 | 7 | 6 | 0 | 181 |
| local_cpi | SE | 2026-02-06 | 2026-07-15 | 0 | 10 | 2 | 166 |
| local_cpi | SG | 2025-01-23 | 2027-01-25 | 0 | 16 | 0 | 145 |
| local_cpi | TH | 2026-02-05 | 2027-01-07 | 0 | 10 | 3 | 180 |
| local_cpi | TW | 2026-02-05 | 2027-01-08 | 0 | 7 | 0 | 142 |
| local_cpi | ZA | 2025-01-22 | 2027-01-20 | 0 | 16 | 0 | 142 |

The archive combines BLS release headers, C12 and C03 event classifications and release timestamps, central bank metadata, the dated Investing and Forex Factory records, OPEC release archives, and the [public input branch calendar](https://github.com/mayank201181/Claudemacrotrades/tree/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys). The 26 December input snapshot can only confirm historical dates through 24 December. The archive is broader and includes some surprise decisions and vendor date discrepancies.

## Replay

Use Python 3.12 with `requests`, `holidays` 0.110, timezone data and Poppler's `pdftotext`. From the checkout run the following with the study environment activated. Set `C24_WORK` to an external cache directory. The default is `/workspace/scratch/c24`. About 400 MB of public inputs are required only for regeneration.

```sh
python research/c24/code/schedule.py --fetch --check
python -m pytest -q research/c24/code/schedule_test.py
```

The first command fills missing cache entries, verifies source hashes, regenerates the ECB diagnostic and compares the three calendar tables byte for byte. Remove `--check` to write fresh tables from the same pins. A changed issuer page fails verification. The dated CSV files allow offline use of the frozen schedule without downloading those pages.
