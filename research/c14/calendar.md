# What was on the calendar when the reading appeared?

**The strongest coverage is for scheduled decisions in the US, Australia,
Canada and the UK, and for US payrolls.** In many early windows the only
observable US data series is payrolls. There a negative for catalyst 2 means
no upcoming payrolls on the available schedule. It says nothing about
unobserved inflation releases. Most speeches and overseas data first become
observable in 2023. Neither arm of the comparison holds the calendar mix
constant. Use the support counts alongside [the conditional study](study.md).

## Dates and observations

The [frozen calendar](calendar.json) has 2,941 announcement versions. They
comprise 1,367 policy dates including 30 one-year Chinese loan prime rate
fixings, 203 speeches or testimonies by bank heads and 1,371 data releases.
These counts include 129 superseded versions. No outcome, price, surprise
or realized release date enters the calendar builder.

Each row of `dates` is [issuer, kind, known from, scheduled day, label, source,
retired from]. The first usable day is the calendar day **after** the dated
announcement or archive commit. For a date-only announcement this forgoes
the publication day. An old date stops counting on the first day the revision
is usable. For example, before the Fed's 15 March 2020 press conference
the 18 March meeting was still on the calendar. The 16 March scan removes
that meeting. No earlier scan anticipates the emergency action.

[The lookup](calendar_events.py) starts with the C13 observation's public
availability day, `known_date`. It retains the nearest item of each kind
strictly after the C13 entry and within ten [Attention weekdays](../../attention/score.py)
of `known_date`. A Friday release with a Monday entry cannot use a weekend
calendar update or a Monday event. Venue holidays are not removed. Dates
are issuer days except that a timed calendar item at or before the preceding
17:00 New York close uses the earlier New York day as its cutoff. The historical
scan omits same-day events with uncertain ordering. The live morning scan can
still identify future events on the same Singapore date.

[The instrument map](calendar_markets.py) counts both currencies of an FX
pair. It includes the Fed on USD pairs, US instruments, global risk baskets,
USD commodities, crypto and volatility. A country ETF follows its underlying
market. A Countries FX outcome includes the Fed as does an explicit USD FX
indicator. Other local outcomes use their local issuer. Each Hybrid leg has
its own calendar. The China label `LPR` is a policy fixing, with no assumption
that the PBoC held a meeting. Scheduled macro series are consumer prices
including core, HICP, CPIF and PCE, labour reports including payrolls and
JOLTS, wages and selected GDP releases. Ordinary surveys, producer prices,
minutes and trade balances cannot trigger these flags.

All 23,700 C13 map records resolve to at least one issuer code. Of these,
679 involve a country outside the calendar panel, mainly Hungary or Turkey.
Eleven have no issuer in the panel. A USD/HUF observation, for example,
can have a US event, but the unsupported Hungarian leg precludes a negative.

## Reading an absence

Each of the 1,212 `monitored` spans is [issuer, kind, first, last], inclusive.
One observed event is sufficient for a positive. A negative requires that all
relevant issuers were monitored for that kind and that no eligible item was
found. Otherwise the tag is unknown. Coverage on either side of a gap never
fills it. A prior statement that gives the next meeting supports monitoring
only through the eve of that meeting. A single article or isolated schedule
fragment contributes a dated positive only.

A rolling calendar contributes negatives only when it has a plausible future
listing for that country and the feed has a recognized title for that kind.
Coverage lasts at most seven days, ending earlier on the eve of its last
visible future item for that country. A dated positive survives even if the
monitoring period has elapsed. These rules measure what was visible in the
available sources. Some snapshots show fewer than ten days and some cover
only a subset of releases, so a negative can miss an unpublished or omitted
event. Publication-based sampling can also overweight days just before a
meeting. For counts on actual readings, use the study's `coverage.csv`.

The first three columns count announcement versions. The last four count
potential weekday observation dates through 16 December 2026, applying the
ten-day lookup for that issuer alone with entry on the observation date.
“1 yes” includes policy dates and speeches, “2 yes” covers data. “No” counts
only monitored weekdays without that trigger. These are calendar diagnostics,
before matching C13 readings or filtering for return availability.

| Issuer | Policy | Speeches | Releases | 1 yes | 1 no | 2 yes | 2 no |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AU | 292 | 23 | 100 | 2,959 | 4,182 | 556 | 140 |
| BR | 1 | 0 | 3 | 7 | 6 | 7 | 2 |
| CA | 208 | 10 | 118 | 2,101 | 4,483 | 619 | 72 |
| CH | 13 | 13 | 80 | 137 | 430 | 333 | 264 |
| CN | 30 | 0 | 88 | 212 | 290 | 400 | 244 |
| EA | 32 | 76 | 61 | 377 | 325 | 506 | 295 |
| GB | 223 | 46 | 133 | 2,278 | 2,091 | 412 | 238 |
| ID | 27 | 0 | 14 | 87 | 190 | 57 | 191 |
| IN | 113 | 0 | 16 | 1,052 | 3,076 | 78 | 227 |
| JP | 153 | 12 | 148 | 1,446 | 1,630 | 625 | 68 |
| KR | 12 | 0 | 33 | 66 | 279 | 146 | 147 |
| MX | 1 | 0 | 2 | 10 | 3 | 9 | 0 |
| MY | 0 | 0 | 3 | 0 | 13 | 9 | 0 |
| NO | 8 | 0 | 12 | 28 | 89 | 57 | 50 |
| NZ | 20 | 7 | 60 | 180 | 393 | 268 | 334 |
| PH | 5 | 0 | 13 | 27 | 88 | 35 | 82 |
| SE | 4 | 0 | 17 | 19 | 93 | 67 | 46 |
| SG | 0 | 0 | 1 | 0 | 0 | 6 | 3 |
| TH | 4 | 0 | 9 | 23 | 93 | 24 | 88 |
| TW | 3 | 0 | 15 | 18 | 94 | 57 | 51 |
| US | 218 | 16 | 442 | 2,112 | 4,661 | 2,782 | 1,923 |
| ZA | 0 | 0 | 3 | 0 | 13 | 7 | 2 |

The 13 monitored negatives for Malaysia and South Africa in the policy column
come from the Countries calendar covering December 2026. Its next listed
decisions fall beyond the replay horizon. Early ECB and most Southeast Asian
coverage is intermittent.

## Dated schedules

[Issuer dates](calendar_issuers.py) are transcriptions of explicit forward
notices or a published standing timetable. For each version use the final
scheduled meeting or announcement date stated in that notice.

- **US** covers 1999 and 2002–26. The `US` key suffix identifies the Fed
  release. See [1999](https://www.federalreserve.gov/boarddocs/press/general/1998/199809292/default.htm)
  and [2002](https://www.federalreserve.gov/boarddocs/press/general/2001/20010716/default.htm).
  For releases issued in 2002–05 substitute year and suffix in
  [the 2005 example](https://www.federalreserve.gov/boarddocs/press/monetary/2005/20050629/default.htm).
  From 2006 substitute the suffix after `monetary` in
  [the 2024 release](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240809a.htm).
  The `/2` key denotes the second calendar in that release.
  [Minutes published 30 August 2011](https://www.federalreserve.gov/monetarypolicy/fomcminutes20110809.htm)
  and the [15 March 2020 press conference](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20200315.pdf)
  are the other amendment sources. The
  [payrolls and US release notes](calendar_data.md) document 195 earlier
  Employment Situation notices and 139 dated schedule listings before deduplication.
- **Australia** uses the first Tuesday of February through December from
  the [1999 report](https://www.rba.gov.au/publications/annual-reports/rba/1999/rba-board.html)
  through 2023. This is the standing Board meeting date. Before
  [February 2008](https://www.rba.gov.au/media-releases/2007/mr-07-22.html)
  the release could follow the next day. For the later regime use the
  [2024](https://www.rba.gov.au/media-releases/2023/mr-23-18.html),
  [2025](https://www.rba.gov.au/media-releases/2024/mr-24-09.html) and
  [2026](https://www.rba.gov.au/media-releases/2025/mr-25-02.html) schedules.
- **Canada** uses a [dated statement corpus](https://github.com/colekorchinski/boc-sentiment/blob/ce727a21ab77972343b662401090ebbb401bdc28/boc_statements.csv).
  Each `CA` key gives the date of the preceding statement. Read its sentence
  beginning “next scheduled date” for the future announcement. The corpus
  includes the original statement URLs.
- **Euro area** keys beginning `EA` give the date of an earlier
  [policy press conference](https://github.com/HusseinKh90/ECB_PressConferences_Dataset/blob/44242beb4c927042fdfe39e62c816a313d93c765/ECB_PressConferences/full_press_conferences.csv).
  Eight future appointments are stated explicitly in meeting or regular
  press-conference notices. An isolated appointment supplies no absence evidence.
- [Bank of England minutes](calendar_boe.md), [Bank of Japan schedules](calendar_boj.md)
  and [RBI statements and minutes](calendar_rbi.md) have separate source notes.
  The earlier Indian `INddmmyy` keys refer to the same
  [statement collection](https://github.com/Ayushbhatnagar1/MPCSentimentAnalysis/tree/da38ab0650034af33d17a191d50875a8ce220e44/Moms).
  Use the date in the document for `070412.pdf` and `300712.pdf`
  (17 April and 31 July 2012). The final paragraphs announce the next
  quarterly and, where present, mid-quarter review dates.

## Calendar captures

Source suffixes after a colon give CSV record numbers with the header as
record one. C03 means the [frozen public research tree](https://github.com/mayank201181/Claudemacrotrades/tree/9d8052a742960f610468e3fbab950ae261984177/research/c03/code).

- `pin` refers to C03 `pre_pins.csv`. [The reader](calendar_snapshots.py)
  verifies the C03 code, title tables, 850 files and associated sidecars by
  SHA-256. It follows the documented C03 clocks, uses the Git revision as
  the conservative public timestamp and requires an upcoming item within
  45 days of the first usable day. Repositories created after the revision
  cannot qualify. An archived commit is evidence of a file revision. It cannot
  prove the repository was public at that time. In particular, later collection
  of an old dated statement relies on its original publication date.
- The scan needs a calendar item even when the survey is blank. It adds
  exact titles to the C03 list, rejects implausible local clocks, stops
  at workbook clock resets that could hide a missing day header and allows
  weekend data only for China. C03's reported print and market timestamps
  never validate a scheduled date. A later calendar may correct an earlier one.
  Distinct upcoming dates for the same monthly or quarterly label within
  13 calendar days, or a meeting within seven, are treated as competing
  versions. Speeches stay separate. A vendor cannot displace an issuer
  timetable. This proximity rule can miss distant changes or combine two
  genuinely separate releases. US shutdown changes to the October and
  December 2025 calendars are covered by regression tests.
- `poll` uses only reviewed C03 `published_polls.csv` locators that name a
  forthcoming date. `flash` denotes the 15 `published_schedule` entries of
  `flash_notices.csv`, excluding same-day and retrospective notices.
  `forward` uses non-provisional `calendar_schedule.csv` dates from 16 December
  after the 15 December C03 commit.
- `cb` and `countries` use the [policy calendar](../../countries/cb_meetings.csv)
  and [release calendar](../../countries/calendar.csv) as committed in
  `d2e50df9` and `9c492b1e`. The first usable dates are 30 November and
  4 December 2026. No observation later than 16 December is needed.
  The separately verified 2027 calendar lies beyond every observation's horizon.

## Rebuild the offline ledger

The conditional replay reads the checked-in schedule without network access.
For a separate source check, run from the repository root with Python 3.12,
an English month locale and an empty cache outside the checkout. The C03
command obtains the calendar files and verifies their hashes. Its survey CSV
is disposable. The C14 builder uses the pinned raw calendars and prior notices.

```sh
work=$(mktemp -d "$HOME/c14-calendar.XXXXXX")
mkdir "$work/code"
git fetch origin astra/c03-reaction-table
git archive 9d8052a742960f610468e3fbab950ae261984177:research/c03/code | tar -x -C "$work/code"
python "$work/code/prerelease.py" --cache "$work" --out "$work/quotes.csv"
curl --fail --silent --show-error "$(python -c 'from research.c14.calendar_issuers import BOC_URL; print(BOC_URL)')" -o "$work/canada.csv"
python -m research.c14.calendar_build "$work/code" "$work/pre/raw" "$work/canada.csv" --out "$work/calendar.json"
cmp "$work/calendar.json" research/c14/calendar.json
python -m pytest -q tests/test_c14_calendar*.py
```

## Sources wanted

Earlier public calendars, announcements of changes, historical speeches
and issuer release calendars naming future dates would improve coverage.
Direct access was blocked for BLS, BEA, OMB / White House, Federal Register,
US Department of Labor, Statistics Canada, ABS, ONS, Eurostat, IMF DSBB,
ECB, BoJ, BoE, BoC, RBNZ, SNB, Norges Bank, Riksbank, BNM, BoT, BoK, RBI,
BSP, BI, BCB, Banxico and the New York, Philadelphia and St Louis Feds.
InvestingLive, BBVA Research and Danske Research were also unavailable.
The attempted BIS calendar page was missing. Gaps remain, especially for
older local data and policy-calendar amendments.
