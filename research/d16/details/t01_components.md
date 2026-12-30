# China PMI · reconciliation of the two order series

The additional records do not change the [203 reference months](t01_events.csv), the 136 directional pairs, the original [release-day scores](t01_hit.csv) or any price result. The [source log](t01_component_sources.csv) covers three 13-month NBS tables released 31 July 2020, 30 September 2024 and 30 April 2025 and four dated Chinese reports quoting the August–November 2020 export component. [Each observation](t01_component_audit.csv) either agrees with an existing value or fills a blank. New orders rise from 116 to 127 covered pairs, export orders from 105 to 127.

**January 2010 through November 2026 reference months.** Score the sign of actual less forecast at NBS publication against the sign for the subsequent same-month private final. Each row compares that rule with two constant guesses inside the same row. The split uses component levels, since component consensus histories are missing. Archived tables include previously published months and cannot establish what was available intraday.

| Level at NBS | Same sign | Always beat | Always miss |
|---|---:|---:|---:|
| New orders above 50 | 45/81 | 45/81 | 36/81 |
| New orders at 50 | 1/1 | 1/1 | 0/1 |
| New orders below 50 | 19/45 | 22/45 | 23/45 |
| Export orders above 50 | 16/33 | 17/33 | 16/33 |
| Export orders at 50 | 1/2 | 0/2 | 2/2 |
| Export orders below 50 | 48/92 | 51/92 | 41/92 |
| Covered pairs, either component | 65/127 | 68/127 | 59/127 |
| All eligible pairs | 69/136 | 70/136 | 66/136 |

The nine still missing are January 2013, 2015, 2016, 2017 and 2019, plus December 2020 through March 2021. The early workbook appears to repeat February data in some January slots. The 2024 archive also explains why relying on an unchecked transcription is risky. For August its table 1 shows 49.8 for production and 48.9 for new orders. The alternative file in the [initial receipts](t01_sources.csv) puts 49.8 in the new-orders column. We used the actual table label. [Full counts and dates](t01_component_hits.csv) · [Unchanged event and price study](t01.md).
